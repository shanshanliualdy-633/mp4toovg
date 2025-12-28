import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import subprocess
import os
import sys
import threading
import json
import re

# Try to get the ffmpeg executable from imageio_ffmpeg
try:
    import imageio_ffmpeg
    FFMPEG_BINARY = imageio_ffmpeg.get_ffmpeg_exe()
except ImportError:
    FFMPEG_BINARY = "ffmpeg"  # Fallback to system ffmpeg if module not found

class VideoConverterApp:
    def __init__(self, root):
        self.root = root
        self.root.title("MP4 转 OGV 转换器")
        self.root.geometry("600x400")
        
        # Style
        style = ttk.Style()
        style.configure("TButton", padding=6)
        style.configure("TLabel", padding=6)

        # Variables
        self.file_paths = []
        
        # UI Components
        self.create_widgets()

    def create_widgets(self):
        # Header
        header_frame = ttk.Frame(self.root)
        header_frame.pack(fill=tk.X, padx=10, pady=10)
        
        lbl_instruction = ttk.Label(header_frame, text="选择 MP4 文件转换成 OGV 格式 (保持原分辨率和帧率)", font=("Arial", 12))
        lbl_instruction.pack(side=tk.LEFT)

        # File List Area
        list_frame = ttk.Frame(self.root)
        list_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        self.listbox = tk.Listbox(list_frame, selectmode=tk.EXTENDED)
        self.listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.listbox.yview)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.listbox.config(yscrollcommand=scrollbar.set)

        # Buttons
        btn_frame = ttk.Frame(self.root)
        btn_frame.pack(fill=tk.X, padx=10, pady=10)
        
        btn_add = ttk.Button(btn_frame, text="添加文件", command=self.add_files)
        btn_add.pack(side=tk.LEFT, padx=5)
        
        btn_clear = ttk.Button(btn_frame, text="清空列表", command=self.clear_list)
        btn_clear.pack(side=tk.LEFT, padx=5)
        
        self.btn_convert = ttk.Button(btn_frame, text="开始转换", command=self.start_conversion_thread)
        self.btn_convert.pack(side=tk.RIGHT, padx=5)

        # Progress
        progress_frame = ttk.Frame(self.root)
        progress_frame.pack(fill=tk.X, padx=10, pady=(0, 10))
        
        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(progress_frame, variable=self.progress_var, maximum=100)
        self.progress_bar.pack(fill=tk.X)
        
        self.status_label = ttk.Label(progress_frame, text="准备就绪")
        self.status_label.pack(anchor=tk.W)

    def add_files(self):
        files = filedialog.askopenfilenames(
            title="选择视频文件",
            filetypes=[("MP4 Files", "*.mp4"), ("All Files", "*.*")]
        )
        for f in files:
            if f not in self.file_paths:
                self.file_paths.append(f)
                self.listbox.insert(tk.END, f)

    def clear_list(self):
        self.file_paths = []
        self.listbox.delete(0, tk.END)

    def start_conversion_thread(self):
        if not self.file_paths:
            messagebox.showwarning("提示", "请先添加要转换的文件")
            return
        
        self.btn_convert.config(state=tk.DISABLED)
        thread = threading.Thread(target=self.convert_files)
        thread.start()

    def get_video_info(self, file_path):
        """Extract width, height, and fps using ffprobe layout via ffmpeg binary call usually, 
           but since we only have imageio-ffmpeg which is just ffmpeg, we rely on ffmpeg output parsing."""
        # Using ffmpeg to dump info
        cmd = [FFMPEG_BINARY, "-i", file_path]
        process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        stdout, stderr = process.communicate()
        
        # We search in stderr because ffmpeg prints info there
        # Pattern for Stream #0:0... Video: ... 1920x1080 [SAR 1:1 DAR 16:9], 30 fps
        # This is a bit brittle but avoids extra dependencies like ffprobe
        
        info = {}
        
        # Match resolution
        res_match = re.search(r'Stream.*Video.*, (\d+)x(\d+)[,\s]', stderr)
        if res_match:
            info['width'] = res_match.group(1)
            info['height'] = res_match.group(2)
            
        # Match FPS
        fps_match = re.search(r'(\d+(?:\.\d+)?) fps', stderr)
        if fps_match:
            info['fps'] = fps_match.group(1)
            
        return info

    def convert_files(self):
        total_files = len(self.file_paths)
        
        for index, input_path in enumerate(self.file_paths):
            self.root.after(0, self.update_status, f"正在转换 ({index+1}/{total_files}): {os.path.basename(input_path)}", 0)
            
            output_path = os.path.splitext(input_path)[0] + ".ogv"
            
            # Get info to ensure we keep resolution/fps explicitly if needed, or let ffmpeg handle auto (usually auto is fine but user emphasized it)
            # Default ffmpeg behavior preserves resolution. FPS is also usually preserved unless filter changes it.
            # We will force it just in case logic is needed, but for now standard command is safer:
            
            # Command: ffmpeg -i input.mp4 -c:v libtheora -q:v 7 -c:a libvorbis -q:a 4 output.ogv
            # -q:v 7 is high quality (scale 0-10)
            # -q:a 4 is decent audio quality
            
            cmd = [
                FFMPEG_BINARY, "-y",
                "-i", input_path,
                "-c:v", "libtheora", "-q:v", "7",
                "-c:a", "libvorbis", "-q:a", "4",
                output_path
            ]
            
            try:
                # Run conversion
                # startupinfo to hide console window on Windows, irrelevant on Mac but harmless
                startupinfo = None
                if os.name == 'nt':
                    startupinfo = subprocess.STARTUPINFO()
                    startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW

                process = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE, 
                    stderr=subprocess.PIPE,
                    universal_newlines=True,
                    startupinfo=startupinfo
                )
                
                # Wait for finish
                stdout, stderr = process.communicate()
                
                if process.returncode != 0:
                    print(f"Error converting {input_path}:\n{stderr}")
                    self.root.after(0, messagebox.showerror, "错误", f"文件转换失败: {os.path.basename(input_path)}\n\n{stderr[-200:]}")
                    
            except Exception as e:
                self.root.after(0, messagebox.showerror, "异常", f"发生错误: {str(e)}")

            # Update progress
            progress = ((index + 1) / total_files) * 100
            self.root.after(0, self.update_progress, progress)

        self.root.after(0, self.update_status, "所有转换完成！", 100)
        self.root.after(0, lambda: self.btn_convert.config(state=tk.NORMAL))
        self.root.after(0, messagebox.showinfo, "完成", "所有视频转换已完成")

    def update_status(self, text, value):
        self.status_label.config(text=text)
        if value is not None:
            self.progress_var.set(value)

    def update_progress(self, value):
        self.progress_var.set(value)

if __name__ == "__main__":
    root = tk.Tk()
    app = VideoConverterApp(root)
    root.mainloop()
