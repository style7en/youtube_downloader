import os
import re
import threading
import customtkinter as ctk
from tkinter import filedialog

import config
import downloader

ctk.set_appearance_mode("system")
ctk.set_default_color_theme("blue")


class _GuiLogger:
    """yt-dlp logger 适配器：把 warning / error 转发到 GUI 日志区。"""

    _ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")

    def __init__(self, app):
        self._app = app

    def _clean(self, msg):
        return self._ANSI_RE.sub("", str(msg)).strip()

    def debug(self, msg):
        pass

    def info(self, msg):
        pass

    def warning(self, msg):
        clean = self._clean(msg)
        if not clean:
            return
        self._app.after(0, lambda: self._app._log(f"⚠ {clean}"))

    def error(self, msg):
        clean = self._clean(msg)
        if not clean:
            return
        self._app.after(0, lambda: self._app._log(f"✗ {clean}"))


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("YouTube 下载器")
        self.geometry("680x720")
        self.minsize(600, 640)

        cfg = config.load_config()
        self.output_dir = cfg["output_dir"]
        self._last_url = cfg["last_url"]
        cookies_val = cfg["cookies"]
        if cookies_val == "file" or (cookies_val is None and cfg.get("cookies_file")):
            cookies_val = "文件..."
        self.cookies_var = ctk.StringVar(value=cookies_val or "None")
        self.cookies_file_path = cfg.get("cookies_file")
        self.cookies_var.trace("w", self._on_cookies_mode_change)

        self.item_rows = []
        self.pause_event = threading.Event()
        self.pause_event.set()
        self.download_state = "idle"

        self.grid_columnconfigure(0, weight=1)
        self._build_ui()
        if not downloader.has_ffmpeg():
            self._log("⚠ 未检测到 ffmpeg：MP3 转换和高质量合并将不可用。")
        if not downloader.has_node():
            self._log("⚠ 未检测到 Node.js：解析/下载 YouTube 视频可能失败（YouTube 需 JS 运行时解算反爬虫挑战）。请安装 Node.js (≥ 22) 并加入 PATH 后重试。")
        if self._last_url:
            self.url_entry.insert(0, self._last_url)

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

        self.items_frame = ctk.CTkScrollableFrame(self, height=280, label_text="条目列表")
        self.items_frame.grid(row=row, column=0, sticky="ew", **pad)
        self.items_frame.grid_columnconfigure(0, weight=1)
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
        ctk.CTkLabel(opt_row, text="Cookies").pack(side="left", padx=(16, 8))
        self.cookies_menu = ctk.CTkOptionMenu(opt_row, variable=self.cookies_var,
                                               values=["None", "chrome", "edge", "firefox", "brave", "文件..."])
        self.cookies_menu.pack(side="left")
        row += 1

        cookies_file_row = ctk.CTkFrame(self)
        cookies_file_row.grid(row=row, column=0, sticky="ew", **pad)
        cookies_file_row.grid_columnconfigure(0, weight=1)
        self.cookies_file_btn = ctk.CTkButton(cookies_file_row, text="选择 cookies 文件", width=120,
                                                command=self._choose_cookies_file)
        self.cookies_file_btn.grid(row=0, column=0, sticky="w", padx=(0, 8))
        self.cookies_file_label = ctk.CTkLabel(cookies_file_row, text="", anchor="w")
        self.cookies_file_label.grid(row=0, column=1, sticky="ew")
        self._update_cookies_file_ui()
        row += 1

        folder_row = ctk.CTkFrame(self)
        folder_row.grid(row=row, column=0, sticky="ew", **pad)
        folder_row.grid_columnconfigure(0, weight=1)
        self.folder_label = ctk.CTkLabel(folder_row, text=self.output_dir, anchor="w")
        self.folder_label.grid(row=0, column=0, sticky="ew")
        ctk.CTkButton(folder_row, text="选择文件夹", width=100, command=self._choose_folder).grid(row=0, column=1)
        row += 1

        self.action_btn = ctk.CTkButton(self, text="开始下载", command=self._on_action_click, state="disabled")
        self.action_btn.grid(row=row, column=0, **pad)
        row += 1

        self.logbox = ctk.CTkTextbox(self, height=120)
        self.logbox.grid(row=row, column=0, sticky="ew", **pad)

    def _save_config(self):
        cookies_val = self.cookies_var.get()
        config.save_config({
            "last_url": self.url_entry.get().strip(),
            "output_dir": self.output_dir,
            "cookies": None if cookies_val == "None" else cookies_val,
            "cookies_file": self.cookies_file_path if cookies_val == "文件..." else None,
        })

    def _on_cookies_mode_change(self, *args):
        self._update_cookies_file_ui()
        self._save_config()

    def _update_cookies_file_ui(self):
        is_file_mode = self.cookies_var.get() == "文件..."
        state = "normal" if is_file_mode else "disabled"
        self.cookies_file_btn.configure(state=state)
        if is_file_mode and self.cookies_file_path:
            self.cookies_file_label.configure(text=f"已选择: {self.cookies_file_path}")
        elif is_file_mode:
            self.cookies_file_label.configure(text="请选择一个 cookies.txt 文件")
        else:
            self.cookies_file_label.configure(text="")

    def _choose_cookies_file(self):
        path = filedialog.askopenfilename(
            title="选择 cookies.txt 文件",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
        )
        if path:
            self.cookies_file_path = path
            self.cookies_file_label.configure(text=f"已选择: {path}")
            self._save_config()

    def _choose_folder(self):
        folder = filedialog.askdirectory(initialdir=self.output_dir)
        if folder:
            self.output_dir = folder
            self.folder_label.configure(text=folder)
            self._save_config()

    def _log(self, msg):
        self.logbox.insert("end", msg + "\n")
        self.logbox.see("end")

    def _clear_items(self):
        for child in self.items_frame.winfo_children():
            child.destroy()
        self.item_rows = []

    def _populate_items(self, items):
        self._clear_items()
        for item in items:
            row_frame = ctk.CTkFrame(self.items_frame, fg_color="transparent")
            row_frame.pack(fill="x", pady=2)
            row_frame.grid_columnconfigure(1, weight=1)
            var = ctk.BooleanVar(value=True)
            text = f"{item['title']} ({downloader.format_duration(item['duration'])})"
            cb = ctk.CTkCheckBox(row_frame, text="", variable=var, width=24)
            cb.grid(row=0, column=0, sticky="w", padx=(0, 4))

            track = ctk.CTkFrame(row_frame, height=28, fg_color="#BBBBBB", corner_radius=6)
            track.grid(row=0, column=1, sticky="ew")
            track.grid_propagate(False)

            fill = ctk.CTkFrame(track, fg_color="#1F6AA5", corner_radius=6)
            fill.place(relx=0, rely=0, relwidth=0, relheight=1)

            label = ctk.CTkLabel(track, text=f"{text} — 0%", text_color="white", fg_color="transparent", anchor="w")
            label.place(relx=0.01, rely=0.5, anchor="w")

            self.item_rows.append({"var": var, "track": track, "fill": fill, "label": label, "item": item, "text": text})
        if items:
            self.action_btn.configure(state="normal")

    def _select_all(self):
        for r in self.item_rows:
            r["var"].set(True)

    def _select_none(self):
        for r in self.item_rows:
            r["var"].set(False)

    def _start_parse(self):
        url = self.url_entry.get().strip()
        if not downloader.is_valid_url(url):
            self._log("✗ 请输入有效的 URL")
            return
        self.parse_btn.configure(state="disabled")
        self.action_btn.configure(state="disabled")
        self._clear_items()
        self._log("正在解析...")
        raw = self.cookies_var.get()
        cookies = None if raw == "None" else raw
        cookies_file = self.cookies_file_path if raw == "文件..." else None
        if cookies_file:
            cookies = None
        threading.Thread(target=self._run_parse, args=(url, cookies, cookies_file), daemon=True).start()

    def _run_parse(self, url, cookies, cookies_file):
        try:
            items = downloader.parse_url(url, cookies=cookies, cookies_file=cookies_file)
            self.after(0, lambda: self._populate_items(items))
            self.after(0, lambda: self._log(f"解析完成，共 {len(items)} 个条目"))
            self.after(0, self._save_config)
        except Exception as e:
            msg = str(e)
            self.after(0, lambda: self._log(f"✗ 解析失败: {msg}"))
            if cookies and "cookie" in msg.lower():
                self.after(0, lambda: self._log("💡 提示：Edge/Chrome 运行时 cookie 被锁定。请关闭浏览器后再试，或以管理员身份运行本程序，或选择 Cookies 文件方式（推荐）。"))
        finally:
            self.after(0, lambda: self.parse_btn.configure(state="normal"))

    def _find_row_by_url(self, url):
        if not url:
            return None
        for r in self.item_rows:
            if r["item"]["url"] == url:
                return r
        return None

    def _update_progress(self, row, frac):
        pct = int(frac * 100)
        row["fill"].place_configure(relwidth=frac)
        row["label"].configure(text=f"{row['text']} — {pct}%")

    def _set_progress_done(self, row):
        row["fill"].configure(fg_color="#2FA572")
        row["fill"].place_configure(relwidth=1)
        row["label"].configure(text=f"{row['text']} — 100%")

    def _reset_progress(self, row):
        row["fill"].configure(fg_color="#1F6AA5")
        row["fill"].place_configure(relwidth=0)
        row["label"].configure(text=f"{row['text']} — 0%")

    def _progress_hook(self, d):
        info = d.get("info_dict") or {}
        url = info.get("webpage_url") or info.get("original_url")
        row = self._find_row_by_url(url)
        if row is None:
            return
        if d["status"] == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            done = d.get("downloaded_bytes", 0)
            frac = (done / total) if total else 0
            self.after(0, lambda: self._update_progress(row, frac))

    def _on_item_done(self, url, ok, error):
        row = self._find_row_by_url(url)
        title = row["item"]["title"] if row else url
        if ok:
            if row is not None:
                self.after(0, lambda: self._set_progress_done(row))
            self.after(0, lambda: self._log(f"✓ 完成: {title}"))
        else:
            clean = _GuiLogger._ANSI_RE.sub("", error or "").strip() or "未知错误"
            self.after(0, lambda: self._log(f"✗ 失败: {title} — {clean}"))

    def _set_action_state(self, state):
        self.download_state = state
        if state == "idle":
            self.action_btn.configure(text="开始下载", state="normal" if self.item_rows else "disabled")
        elif state == "running":
            self.action_btn.configure(text="暂停", state="normal")
        elif state == "paused":
            self.action_btn.configure(text="继续", state="normal")

    def _on_action_click(self):
        if self.download_state == "idle":
            self._start_download()
        elif self.download_state == "running":
            self.pause_event.clear()
            self._set_action_state("paused")
            self._log("已暂停（正在下载的条目会跑完）")
        elif self.download_state == "paused":
            self.pause_event.set()
            self._set_action_state("running")
            self._log("已继续")

    def _start_download(self):
        urls = [r["item"]["url"] for r in self.item_rows if r["var"].get()]
        if not urls:
            self._log("✗ 请至少选择一个条目")
            return
        for r in self.item_rows:
            if r["var"].get():
                self._reset_progress(r)
        self.parse_btn.configure(state="disabled")
        self.pause_event.set()
        self._set_action_state("running")
        self._log("开始下载...")
        max_workers = int(self.workers_menu.get())
        raw = self.cookies_var.get()
        cookies = None if raw == "None" else raw
        cookies_file = self.cookies_file_path if raw == "文件..." else None
        if cookies_file:
            cookies = None
        threading.Thread(target=self._run_download, args=(urls, max_workers, cookies, cookies_file), daemon=True).start()

    def _run_download(self, urls, max_workers, cookies, cookies_file):
        try:
            downloader.download_parallel(
                urls,
                self.quality_menu.get(),
                self.output_dir,
                max_workers,
                self._progress_hook,
                pause_event=self.pause_event,
                cookies=cookies,
                cookies_file=cookies_file,
                item_callback=self._on_item_done,
                logger=_GuiLogger(self),
            )
            self.after(0, lambda: self._log("全部下载完成"))
        except Exception as e:
            msg = str(e)
            self.after(0, lambda: self._log(f"✗ 错误: {msg}"))
            if cookies and "cookie" in msg.lower():
                self.after(0, lambda: self._log("💡 提示：Edge/Chrome 运行时 cookie 被锁定。请关闭浏览器后再试，或以管理员身份运行本程序，或选择 Cookies 文件方式（推荐）。"))
        finally:
            self.after(0, lambda: self._set_action_state("idle"))
            self.after(0, lambda: self.parse_btn.configure(state="normal"))


def main():
    App().mainloop()


if __name__ == "__main__":
    main()
