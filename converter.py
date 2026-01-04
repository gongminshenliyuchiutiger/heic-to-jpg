import tkinter as tk
from tkinter import filedialog, ttk, messagebox
import os
from pillow_heif import register_heif_opener
from PIL import Image
import threading
import datetime

# Register HEIC opener
register_heif_opener()

class HeicConverterApp:
    def __init__(self, root):
        self.root = root
        self.root.title("HEIC to JPG Converter")
        self.root.geometry("650x600")
        
        # Styles
        style = ttk.Style()
        style.configure("TButton", padding=6)
        style.configure("TLabel", padding=5)

        # Variables
        self.files_to_convert = []
        self.output_folder = tk.StringVar()
        self.naming_pattern = tk.StringVar(value="{name}")
        self.quality_var = tk.IntVar(value=90)
        self.status_var = tk.StringVar(value="等待開始...")
        self.is_converting = False

        self._init_ui()

    def _init_ui(self):
        # Footer attached to root, packed first (bottom) to take precedence
        footer = ttk.Label(self.root, text="Copyright © Liyuchiutiger Gongminshen", foreground="gray", font=("Arial", 8))
        footer.pack(side=tk.BOTTOM, pady=5)

        main_frame = ttk.Frame(self.root, padding="20")
        main_frame.pack(fill=tk.BOTH, expand=True)

        # 1. Source Selection
        src_frame = ttk.LabelFrame(main_frame, text="1. 選擇來源 (Source)", padding="10")
        src_frame.pack(fill=tk.X, pady=(0, 10))

        btn_files = ttk.Button(src_frame, text="選擇檔案 (Select Files)", command=self.select_files)
        btn_files.pack(side=tk.LEFT, padx=5)
        
        btn_folder = ttk.Button(src_frame, text="選擇資料夾 (Select Folder)", command=self.select_folder)
        btn_folder.pack(side=tk.LEFT, padx=5)

        self.lbl_source_count = ttk.Label(src_frame, text="已選擇: 0 個檔案")
        self.lbl_source_count.pack(side=tk.LEFT, padx=15)

        # 2. Output Selection
        out_frame = ttk.LabelFrame(main_frame, text="2. 輸出位置 (Output)", padding="10")
        out_frame.pack(fill=tk.X, pady=(0, 10))

        entry_out = ttk.Entry(out_frame, textvariable=self.output_folder)
        entry_out.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
        
        btn_out = ttk.Button(out_frame, text="瀏覽 (Browse)", command=self.select_output_folder)
        btn_out.pack(side=tk.RIGHT)

        # 3. Settings
        set_frame = ttk.LabelFrame(main_frame, text="3. 設定 (Settings)", padding="10")
        set_frame.pack(fill=tk.X, pady=(0, 10))

        # Renaming
        row0 = ttk.Frame(set_frame)
        row0.pack(fill=tk.X, pady=(0, 5))
        ttk.Label(row0, text="常用格式 (Presets):").pack(side=tk.LEFT)
        
        self.preset_map = {
            "{name}": "原檔名",
            "{name}_v1": "原檔名_v1",
            "img_{n:03d}": "自動編號 (img_001)",
            "{name}_{date}": "原檔名_日期",
            "{year}{month}{day}_{name}": "年月日_原檔名"
        }
        # Reverse map for display in combobox
        self.preset_display_map = {f"{v} ({k})": k for k, v in self.preset_map.items()}
        preset_values = list(self.preset_display_map.keys())
        
        self.combo_presets = ttk.Combobox(row0, values=preset_values, width=30, state="readonly")
        self.combo_presets.pack(side=tk.LEFT, padx=5)
        self.combo_presets.set("選擇快速範本 (Select Preset)")
        self.combo_presets.bind('<<ComboboxSelected>>', self.apply_preset)

        row1 = ttk.Frame(set_frame)
        row1.pack(fill=tk.X, pady=5)
        ttk.Label(row1, text="命名規則 (Pattern):").pack(side=tk.LEFT)
        
        # User free text entry
        self.entry_pattern = ttk.Entry(row1, textvariable=self.naming_pattern)
        self.entry_pattern.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)
        self.entry_pattern.bind('<KeyRelease>', self.update_preview)
        
        # Token Buttons
        row_tokens = ttk.Frame(set_frame)
        row_tokens.pack(fill=tk.X, pady=2)
        
        tokens = [
            ("原檔名 {name}", "{name}"),
            ("編號 {n}", "{n}"),
            ("3位編號 {n:03d}", "{n:03d}"),
            ("日期 {date}", "{date}"),
            ("時間 {time}", "{time}"),
        ]
        
        for text, token in tokens:
            btn = ttk.Button(row_tokens, text=text, command=lambda t=token: self.insert_token(t))
            btn.pack(side=tk.LEFT, padx=2)

        # Helper text for placeholders
        lbl_help = ttk.Label(set_frame, text="可用變數: {name}, {n}, {date}, {time}, {year}, {month}, {day}", foreground="#666666", font=("Arial", 8))
        lbl_help.pack(anchor=tk.W, padx=5, pady=(5, 0))

        # Preview Label
        self.lbl_preview = ttk.Label(set_frame, text="預覽: example.jpg", foreground="blue")
        self.lbl_preview.pack(anchor=tk.W, padx=5, pady=5) 

        # Quality
        row2 = ttk.Frame(set_frame)
        row2.pack(fill=tk.X, pady=5)
        ttk.Label(row2, text="JPG 品質:").pack(side=tk.LEFT)
        self.scale_quality = ttk.Scale(row2, from_=1, to=100, orient=tk.HORIZONTAL, variable=self.quality_var, command=self.update_quality_label)
        self.scale_quality.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)
        self.lbl_quality_val = ttk.Label(row2, text="90")
        self.lbl_quality_val.pack(side=tk.LEFT)

        # 4. Action
        act_frame = ttk.Frame(main_frame, padding="10")
        act_frame.pack(fill=tk.X, pady=(0, 10))

        self.btn_start = ttk.Button(act_frame, text="開始轉檔 (Start Conversion)", command=self.start_conversion)
        self.btn_start.pack(fill=tk.X, ipady=10)

        # Progress
        self.progress = ttk.Progressbar(main_frame, orient=tk.HORIZONTAL, mode='determinate')
        self.progress.pack(fill=tk.X, pady=(0, 5))
        
        self.lbl_status = ttk.Label(main_frame, textvariable=self.status_var, foreground="blue")
        self.lbl_status.pack()

        # Trigger initial preview
        self.update_preview()

    def insert_token(self, token):
        current_pos = self.entry_pattern.index(tk.INSERT)
        self.entry_pattern.insert(current_pos, token)
        self.update_preview()
        self.entry_pattern.focus()

    def apply_preset(self, event):
        selection = self.combo_presets.get()
        if selection in self.preset_display_map:
            pattern = self.preset_display_map[selection]
            self.naming_pattern.set(pattern)
            self.update_preview()

    def update_quality_label(self, val):
        self.lbl_quality_val.config(text=f"{int(float(val))}")

    def get_clean_pattern(self):
        # Just return the raw string from entry
        return self.naming_pattern.get()

    def update_preview(self, event=None):
        pattern = self.get_clean_pattern()
        try:
            # Mock data for preview
            now = datetime.datetime.now()
            mock_data = {
                "name": "example",
                "n": 1,
                "date": now.strftime("%Y%m%d"),
                "time": now.strftime("%H%M%S"),
                "year": now.strftime("%Y"),
                "month": now.strftime("%m"),
                "day": now.strftime("%d"),
                "hour": now.strftime("%H"),
                "minute": now.strftime("%M"),
                "second": now.strftime("%S")
            }
            
            # Simple replace mostly to handle custom patterns safely
            preview_name = pattern
            
            # First try direct format if user follows python string format
            try:
                preview_name = pattern.format(**mock_data)
            except:
                # Fallback manual replace for simple cases if format fails (e.g. unknown keys)
                for key, val in mock_data.items():
                    if f"{{{key}}}" in pattern:
                        preview_name = preview_name.replace(f"{{{key}}}", str(val))
                
                # Handle special {n:03d} case if format failed
                if "{n:" in pattern:
                    preview_name = pattern.replace("{name}", mock_data["name"]).replace("{date}", mock_data["date"])
                    # Very rough heuristic for preview only
                    if "03d" in pattern:
                        try:
                            preview_name = preview_name.replace("{n:03d}", "001")
                        except: pass
            
            if not preview_name.lower().endswith('.jpg'):
                preview_name += ".jpg"
            self.lbl_preview.config(text=f"預覽: {preview_name}")
        except:
             self.lbl_preview.config(text="預覽: (格式錯誤)")

    def select_files(self):
        files = filedialog.askopenfilenames(filetypes=[("HEIC Files", "*.heic;*.HEIC")])
        if files:
            self.files_to_convert = list(files)
            self.lbl_source_count.config(text=f"已選擇: {len(self.files_to_convert)} 個檔案")
            # Default output to Desktop
            if not self.output_folder.get():
                desktop = os.path.join(os.path.expanduser("~"), "Desktop")
                self.output_folder.set(desktop)

    def select_folder(self):
        folder = filedialog.askdirectory()
        if folder:
            files = [os.path.join(folder, f) for f in os.listdir(folder) if f.lower().endswith('.heic')]
            self.files_to_convert = files
            self.lbl_source_count.config(text=f"已選擇: {len(self.files_to_convert)} 個檔案")
            # Default to subfolder 'output'
            if not self.output_folder.get():
                out_path = os.path.join(folder, "output")
                self.output_folder.set(out_path)

    def select_output_folder(self):
        folder = filedialog.askdirectory()
        if folder:
            self.output_folder.set(folder)

    def start_conversion(self):
        if not self.files_to_convert:
            messagebox.showwarning("提示", "請先選擇檔案！")
            return
        if not self.output_folder.get():
            messagebox.showwarning("提示", "請選擇輸出資料夾！")
            return
        if self.is_converting:
            return

        self.is_converting = True
        self.btn_start.state(['disabled'])
        self.progress['maximum'] = len(self.files_to_convert)
        self.progress['value'] = 0
        
        thread = threading.Thread(target=self.run_conversion)
        thread.start()

    def run_conversion(self):
        out_dir = self.output_folder.get()
        pattern = self.get_clean_pattern() # Use cleaned pattern
        quality = self.quality_var.get()
        
        if not os.path.exists(out_dir):
            os.makedirs(out_dir)

        success_count = 0
        
        for i, file_path in enumerate(self.files_to_convert):
            try:
                self.status_var.set(f"正在轉檔 ({i+1}/{len(self.files_to_convert)}): {os.path.basename(file_path)}")
                
                # Get file info
                original_name = os.path.splitext(os.path.basename(file_path))[0]
                mtime = os.path.getmtime(file_path)
                dt = datetime.datetime.fromtimestamp(mtime)
                
                fmt_data = {
                    "name": original_name,
                    "n": i+1,
                    "date": dt.strftime("%Y%m%d"),
                    "time": dt.strftime("%H%M%S"),
                    "year": dt.strftime("%Y"),
                    "month": dt.strftime("%m"),
                    "day": dt.strftime("%d"),
                    "hour": dt.strftime("%H"),
                    "minute": dt.strftime("%M"),
                    "second": dt.strftime("%S")
                }
                
                # Format name
                new_name = pattern
                try:
                    new_name = pattern.format(**fmt_data)
                except:
                    # Fallback for safe substitution if format fails keyerrors or other
                    # We do a simpler replace for known keys to be safe
                    temp_name = pattern
                    for key, val in fmt_data.items():
                        temp_name = temp_name.replace(f"{{{key}}}", str(val))
                    # Handle {n:03d} specifically if simple replace was used
                    if "{n:03d}" in pattern:
                         # Re-try just formatting n if possible, or manual
                         try:
                             temp_name = temp_name.replace("{n:03d}", f"{i+1:03d}")
                         except:
                             pass
                    new_name = temp_name

                if not new_name.lower().endswith('.jpg'):
                    new_name += ".jpg"
                
                out_path = os.path.join(out_dir, new_name)
                
                # Convert
                image = Image.open(file_path)
                image.save(out_path, "JPEG", quality=quality)
                success_count += 1
                
            except Exception as e:
                print(f"Error converting {file_path}: {e}")
            
            # Update UI in main thread
            self.root.after(0, self.update_progress, i+1)

        self.root.after(0, self.finish_conversion, success_count)

    def update_progress(self, val):
        self.progress['value'] = val

    def finish_conversion(self, count):
        self.status_var.set(f"完成！成功轉檔 {count} 個檔案。")
        self.is_converting = False
        self.btn_start.state(['!disabled'])
        messagebox.showinfo("完成", f"作業結束\n成功: {count}\n失敗: {len(self.files_to_convert) - count}")

if __name__ == "__main__":
    root = tk.Tk()
    app = HeicConverterApp(root)
    root.mainloop()
