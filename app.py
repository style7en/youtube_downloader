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
        self.geometry("680x640")
        self.output_dir = os.path.join(os.path.expanduser("~"), "Downloads")
        self.item_checks = []
        self._build_ui()
        if not downloader.has_ffmpeg():
            self._log("⚠ 未检测到 ffmpeg：MP3 转换和高质量合并将不可用。")

    def _build_ui(self):
        pad = {"padx": 12, "pady": 6}

        ctk.CTkLabel(self, text="视频 / 播放列表 URL").pack(anchor="w", **pad)
        url_row = ctk.CTkFrame(self)
        url_row.pack(fill="x", **pad)
        self.url_entry = ctk.CTkEntry(url_row, width=520)
        self.url_entry.pack(side="left")
        self.parse_btn = ctk.CTkButton(url_row, text="解析", width=100, command=self._start_parse)
        self.parse_btn.pack(side="right")

        sel_row = ctk.CTkFrame(self)
        sel_row.pack(fill="x", **pad)
        ctk.CTkButton(sel_row, text="全选", width=80, command=self._select_all).pack(side="left", padx=(0, 8))
        ctk.CTkButton(sel_row, text="全不选", width=80, command=self._select_none).pack(side="left")

        self.items_frame = ctk.CTkScrollableFrame(self, width=640, height=240, label_text="条目列表")
        self.items_frame.pack(**pad)

        opt_row = ctk.CTkFrame(self)
        opt_row.pack(fill="x", **pad)
        ctk.CTkLabel(opt_row, text="质量").pack(side="left", padx=(0, 8))
        self.quality_menu = ctk.CTkOptionMenu(opt_row, values=list(downloader.QUALITY_PRESETS.keys()))
        self.quality_menu.pack(side="left")

        folder_row = ctk.CTkFrame(self)
        folder_row.pack(fill="x", **pad)
        self.folder_label = ctk.CTkLabel(folder_row, text=self.output_dir)
        self.folder_label.pack(side="left")
        ctk.CTkButton(folder_row, text="选择文件夹", width=100, command=self._choose_folder).pack(side="right")

        self.download_btn = ctk.CTkButton(self, text="下载选中项", command=self._start_download, state="disabled")
        self.download_btn.pack(**pad)

        self.progress = ctk.CTkProgressBar(self, width=640)
        self.progress.set(0)
        self.progress.pack(**pad)

        self.status = ctk.CTkLabel(self, text="就绪")
        self.status.pack(anchor="w", **pad)

        self.logbox = ctk.CTkTextbox(self, width=640, height=120)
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

    def _clear_items(self):
        for child in self.items_frame.winfo_children():
            child.destroy()
        self.item_checks = []

    def _populate_items(self, items):
        self._clear_items()
        for item in items:
            var = ctk.BooleanVar(value=True)
            text = f"{item['title']} ({downloader.format_duration(item['duration'])})"
            cb = ctk.CTkCheckBox(self.items_frame, text=text, variable=var)
            cb.pack(anchor="w", pady=2)
            self.item_checks.append((var, item))
        if items:
            self.download_btn.configure(state="normal")

    def _select_all(self):
        for var, _ in self.item_checks:
            var.set(True)

    def _select_none(self):
        for var, _ in self.item_checks:
            var.set(False)

    def _start_parse(self):
        url = self.url_entry.get().strip()
        if not downloader.is_valid_url(url):
            self._set_status("请输入有效的 URL")
            return
        self.parse_btn.configure(state="disabled")
        self.download_btn.configure(state="disabled")
        self._clear_items()
        self._set_status("正在解析...")
        threading.Thread(target=self._run_parse, args=(url,), daemon=True).start()

    def _run_parse(self, url):
        try:
            items = downloader.parse_url(url)
            self.after(0, lambda: self._populate_items(items))
            self.after(0, lambda: self._set_status(f"解析完成，共 {len(items)} 个条目"))
        except Exception as e:
            msg = str(e)
            self.after(0, lambda: self._set_status(f"解析失败: {msg}"))
            self.after(0, lambda: self._log(f"✗ 解析失败: {msg}"))
        finally:
            self.after(0, lambda: self.parse_btn.configure(state="normal"))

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
        urls = [item["url"] for var, item in self.item_checks if var.get()]
        if not urls:
            self._set_status("请至少选择一个条目")
            return
        self.download_btn.configure(state="disabled")
        self.parse_btn.configure(state="disabled")
        self.progress.set(0)
        self._set_status("开始下载...")
        threading.Thread(target=self._run_download, args=(urls,), daemon=True).start()

    def _run_download(self, urls):
        try:
            downloader.download(
                urls,
                self.quality_menu.get(),
                self.output_dir,
                self._progress_hook,
            )
            self.after(0, lambda: self._set_status("全部下载完成"))
        except Exception as e:
            msg = str(e)
            self.after(0, lambda: self._set_status(f"错误: {msg}"))
            self.after(0, lambda: self._log(f"✗ 错误: {msg}"))
        finally:
            self.after(0, lambda: self.download_btn.configure(state="normal"))
            self.after(0, lambda: self.parse_btn.configure(state="normal"))


def main():
    App().mainloop()


if __name__ == "__main__":
    main()
