import os
import threading
import customtkinter as ctk
from tkinter import filedialog

import downloader

ctk.set_appearance_mode("system")
ctk.set_default_color_theme("blue")


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("YouTube 下载器")
        self.geometry("640x520")
        self.output_dir = os.path.join(os.path.expanduser("~"), "Downloads")
        self._build_ui()
        if not downloader.has_ffmpeg():
            self._log("⚠ 未检测到 ffmpeg：MP3 转换和高质量合并将不可用。")

    def _build_ui(self):
        pad = {"padx": 12, "pady": 6}

        ctk.CTkLabel(self, text="视频 / 播放列表 URL").pack(anchor="w", **pad)
        self.url_entry = ctk.CTkEntry(self, width=600)
        self.url_entry.pack(**pad)

        row = ctk.CTkFrame(self)
        row.pack(fill="x", **pad)
        ctk.CTkLabel(row, text="质量").pack(side="left", padx=(0, 8))
        self.quality_menu = ctk.CTkOptionMenu(row, values=list(downloader.QUALITY_PRESETS.keys()))
        self.quality_menu.pack(side="left")
        self.playlist_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(row, text="下载播放列表", variable=self.playlist_var).pack(side="left", padx=16)

        folder_row = ctk.CTkFrame(self)
        folder_row.pack(fill="x", **pad)
        self.folder_label = ctk.CTkLabel(folder_row, text=self.output_dir)
        self.folder_label.pack(side="left")
        ctk.CTkButton(folder_row, text="选择文件夹", width=100, command=self._choose_folder).pack(side="right")

        self.download_btn = ctk.CTkButton(self, text="下载", command=self._start_download)
        self.download_btn.pack(**pad)

        self.progress = ctk.CTkProgressBar(self, width=600)
        self.progress.set(0)
        self.progress.pack(**pad)

        self.status = ctk.CTkLabel(self, text="就绪")
        self.status.pack(anchor="w", **pad)

        self.logbox = ctk.CTkTextbox(self, width=600, height=180)
        self.logbox.pack(**pad)

    def _choose_folder(self):
        folder = filedialog.askdirectory(initialdir=self.output_dir)
        if folder:
            self.output_dir = folder
            self.folder_label.configure(text=folder)

    def _log(self, msg):
        self.logbox.insert("end", msg + "\n")
        self.logbox.see("end")

    def _set_status(self, msg):
        self.status.configure(text=msg)

    def _progress_hook(self, d):
        if d["status"] == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            done = d.get("downloaded_bytes", 0)
            if total:
                frac = done / total
                self.after(0, lambda: self.progress.set(frac))
            name = os.path.basename(d.get("filename", ""))
            self.after(0, lambda: self._set_status(f"下载中: {name}"))
        elif d["status"] == "finished":
            name = os.path.basename(d.get("filename", ""))
            self.after(0, lambda: self.progress.set(1.0))
            self.after(0, lambda: self._log(f"✓ 完成: {name}"))

    def _start_download(self):
        url = self.url_entry.get().strip()
        if not downloader.is_valid_url(url):
            self._set_status("请输入有效的 URL")
            return
        self.download_btn.configure(state="disabled")
        self.progress.set(0)
        self._set_status("开始下载...")
        thread = threading.Thread(target=self._run_download, args=(url,), daemon=True)
        thread.start()

    def _run_download(self, url):
        try:
            downloader.download(
                url,
                self.quality_menu.get(),
                self.output_dir,
                self.playlist_var.get(),
                self._progress_hook,
            )
            self.after(0, lambda: self._set_status("全部下载完成"))
        except Exception as e:
            msg = str(e)
            self.after(0, lambda: self._set_status(f"错误: {msg}"))
            self.after(0, lambda: self._log(f"✗ 错误: {msg}"))
        finally:
            self.after(0, lambda: self.download_btn.configure(state="normal"))


def main():
    App().mainloop()


if __name__ == "__main__":
    main()
