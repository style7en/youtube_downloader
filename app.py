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
        self.geometry("680x680")
        self.minsize(560, 600)
        self.output_dir = os.path.join(os.path.expanduser("~"), "Downloads")
        self.item_checks = []
        self.progress_rows = {}
        self.grid_columnconfigure(0, weight=1)
        self._build_ui()
        if not downloader.has_ffmpeg():
            self._log("⚠ 未检测到 ffmpeg：MP3 转换和高质量合并将不可用。")

    def _build_ui(self):
        pad = {"padx": 12, "pady": 4}
        row = 0

        ctk.CTkLabel(self, text="视频 / 播放列表 URL").grid(row=row, column=0, sticky="w", **pad)
        row += 1

        url_row = ctk.CTkFrame(self)
        url_row.grid(row=row, column=0, sticky="ew", **pad)
        url_row.grid_columnconfigure(0, weight=1)
        self.url_entry = ctk.CTkEntry(url_row)
        self.url_entry.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.parse_btn = ctk.CTkButton(url_row, text="解析", width=100, command=self._start_parse)
        self.parse_btn.grid(row=0, column=1)
        row += 1

        sel_row = ctk.CTkFrame(self)
        sel_row.grid(row=row, column=0, sticky="ew", **pad)
        ctk.CTkButton(sel_row, text="全选", width=80, command=self._select_all).pack(side="left", padx=(0, 8))
        ctk.CTkButton(sel_row, text="全不选", width=80, command=self._select_none).pack(side="left")
        row += 1

        self.items_frame = ctk.CTkScrollableFrame(self, height=200, label_text="条目列表")
        self.items_frame.grid(row=row, column=0, sticky="ew", **pad)
        row += 1

        opt_row = ctk.CTkFrame(self)
        opt_row.grid(row=row, column=0, sticky="ew", **pad)
        ctk.CTkLabel(opt_row, text="质量").pack(side="left", padx=(0, 8))
        self.quality_menu = ctk.CTkOptionMenu(opt_row, values=list(downloader.QUALITY_PRESETS.keys()))
        self.quality_menu.pack(side="left")
        ctk.CTkLabel(opt_row, text="并行数").pack(side="left", padx=(16, 8))
        self.workers_menu = ctk.CTkOptionMenu(opt_row, values=["1", "2", "3", "4", "5"])
        self.workers_menu.set("3")
        self.workers_menu.pack(side="left")
        row += 1

        folder_row = ctk.CTkFrame(self)
        folder_row.grid(row=row, column=0, sticky="ew", **pad)
        folder_row.grid_columnconfigure(0, weight=1)
        self.folder_label = ctk.CTkLabel(folder_row, text=self.output_dir, anchor="w")
        self.folder_label.grid(row=0, column=0, sticky="ew")
        ctk.CTkButton(folder_row, text="选择文件夹", width=100, command=self._choose_folder).grid(row=0, column=1)
        row += 1

        self.download_btn = ctk.CTkButton(self, text="下载选中项", command=self._start_download, state="disabled")
        self.download_btn.grid(row=row, column=0, **pad)
        row += 1

        self.progress_frame = ctk.CTkScrollableFrame(self, height=120, label_text="下载进度")
        self.progress_frame.grid(row=row, column=0, sticky="ew", **pad)
        self.progress_frame.grid_columnconfigure(0, weight=1)
        row += 1

        self.status = ctk.CTkLabel(self, text="就绪", anchor="w")
        self.status.grid(row=row, column=0, sticky="ew", **pad)
        row += 1

        self.logbox = ctk.CTkTextbox(self, height=100)
        self.logbox.grid(row=row, column=0, sticky="ew", **pad)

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

    def _clear_progress(self):
        for child in self.progress_frame.winfo_children():
            child.destroy()
        self.progress_rows = {}

    def _get_progress_row(self, name):
        if name not in self.progress_rows:
            label = ctk.CTkLabel(self.progress_frame, text=name, anchor="w")
            label.pack(fill="x", padx=4)
            bar = ctk.CTkProgressBar(self.progress_frame)
            bar.set(0)
            bar.pack(fill="x", padx=4, pady=(0, 6))
            self.progress_rows[name] = bar
        return self.progress_rows[name]

    def _progress_hook(self, d):
        name = os.path.basename(d.get("filename", ""))
        if not name:
            return
        if d["status"] == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            done = d.get("downloaded_bytes", 0)
            frac = (done / total) if total else 0
            self.after(0, lambda: self._get_progress_row(name).set(frac))
            self.after(0, lambda: self._set_status(f"下载中: {name}"))
        elif d["status"] == "finished":
            self.after(0, lambda: self._get_progress_row(name).set(1.0))
            self.after(0, lambda: self._log(f"✓ 完成: {name}"))

    def _start_download(self):
        urls = [item["url"] for var, item in self.item_checks if var.get()]
        if not urls:
            self._set_status("请至少选择一个条目")
            return
        self.download_btn.configure(state="disabled")
        self.parse_btn.configure(state="disabled")
        self._clear_progress()
        self._set_status("开始下载...")
        max_workers = int(self.workers_menu.get())
        threading.Thread(target=self._run_download, args=(urls, max_workers), daemon=True).start()

    def _run_download(self, urls, max_workers):
        try:
            downloader.download_parallel(
                urls,
                self.quality_menu.get(),
                self.output_dir,
                max_workers,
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
