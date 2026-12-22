# -*- coding: utf-8 -*-
"""使用说明窗口（分路线标签）与更新日志窗口。"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from . import assets, consts, releasenotes, route as route_mod
from .theme import (
    ACCENT, BG, CARD, CARD_BORDER, F_BODY, F_BODY_BOLD, F_SMALL, F_SMALL_BOLD,
    MUTED, RoundedButton, TEXT, TEXT2, set_text, text_with_scroll,
)


class _Modal(tk.Toplevel):
    def __init__(self, parent, title: str, geometry: str, minsize: tuple[int, int]):
        super().__init__(parent)
        self.title(title)
        self.geometry(geometry)
        self.minsize(*minsize)
        self.configure(bg=BG)
        self._closed = False
        try:
            self.transient(parent.winfo_toplevel())
        except tk.TclError:
            pass
        self.protocol("WM_DELETE_WINDOW", self._close)
        self.bind("<Escape>", lambda _e: self._close())

    def _close(self):
        self._closed = True
        try:
            self.grab_release()
        except tk.TclError:
            pass
        try:
            self.destroy()
        except tk.TclError:
            pass

    def show_modal(self):
        try:
            self.grab_set()
            self.focus_set()
            self.wait_window()
        except tk.TclError:
            pass


class HelpDialog(_Modal):
    """使用说明：顶部标签切换 NOVA Lite / NOVA Max 两条路线，默认选中程序当前路线。"""

    def __init__(self, parent, app_route):
        super().__init__(parent, "使用说明", "960x740", (720, 540))
        self.app_route = route_mod.normalize_route(app_route)

        self.route_label = tk.Label(self, text="", font=F_SMALL, fg=TEXT, bg=BG, anchor="w", justify="left")
        self.route_label.pack(fill="x", padx=24, pady=(12, 4))

        self.tabs = ttk.Notebook(self)
        self.tabs.pack(fill="both", expand=True, padx=18, pady=(4, 6))

        lite_page, self.lite_box = self._build_page("NOVA Lite 使用说明", "usage-lite.txt", "NOVA Lite 使用说明")
        max_page, self.max_box = self._build_page("NOVA Max 使用说明", "usage-max.txt", "NOVA Max 使用说明")
        self.tabs.add(lite_page, text="NOVA Lite 使用说明")
        self.tabs.add(max_page, text="NOVA Max 使用说明")
        self.tabs.select(1 if self.app_route == route_mod.MAX else 0)
        self.tabs.bind("<<NotebookTabChanged>>", lambda _e: self.update_banner())

        bottom = tk.Frame(self, bg=BG)
        bottom.pack(fill="x", padx=20, pady=(0, 12))
        self.changelog_btn = RoundedButton(bottom, "查看更新日志…", self._open_changelog,
                                           kind="secondary", height=38, width=160, font=F_BODY_BOLD)
        self.changelog_btn.pack(side="left")
        self.close_btn = RoundedButton(bottom, "关闭", self._close, kind="primary", height=38, width=120)
        self.close_btn.pack(side="right")
        tip = tk.Label(bottom, text="顶部标签可切换 NOVA Lite / NOVA Max 两条路线的说明。",
                       font=F_SMALL, fg=MUTED, bg=BG, anchor="w")
        tip.pack(side="left", fill="x", expand=True, padx=(12, 8))
        self.update_banner()

    def _build_page(self, title: str, res_name: str, fallback_title: str):
        page = tk.Frame(self.tabs, bg=BG)
        pad = tk.Frame(page, bg=BG)
        pad.pack(fill="both", expand=True, padx=20, pady=14)
        frame, box = text_with_scroll(pad, height=22, font=F_BODY, bg=CARD, wrap="word")
        frame.pack(fill="both", expand=True)
        try:
            text = assets.asset_bytes(res_name).decode("utf-8-sig", errors="replace")
        except Exception:  # noqa: BLE001
            text = fallback_title + "\n\n内置说明文件缺失，请重新下载完整的应用。"
        set_text(box, text)
        return page, box

    def _open_changelog(self):
        ChangelogDialog(self).show_modal()

    def update_banner(self):
        lite_view = self.tabs.index(self.tabs.select()) == 0
        same = (self.app_route == route_mod.LITE) == lite_view
        spec = route_mod.get(self.app_route)
        view_route = "NOVA Lite（本项目）" if lite_view else "NOVA Max（xwx-maker/nova 上游）"
        self.route_label.configure(
            text="程序当前路线：%s · %s\n正在查看：%s 使用说明%s" % (
                spec.label, spec.version, view_route,
                "（当前路线）" if same else "（另一条路线；切换标签不会改变程序当前路线）"))
        self.title("使用说明 · " + ("NOVA Lite" if lite_view else "NOVA Max") + ("（当前路线）" if same else ""))


class ChangelogDialog(_Modal):
    """更新日志窗口：左侧选择版本，右侧显示该版本更新说明。"""

    def __init__(self, parent):
        super().__init__(parent, "NOVA GX9 更新日志", "940x660", (700, 480))
        intro, entries = releasenotes.read_intro()
        self.entries = entries

        top = tk.Frame(self, bg=BG)
        top.pack(fill="x", padx=24, pady=(12, 4))
        header = tk.Label(top, text=(intro.replace("\n", " ") if intro else "选择左侧版本查看更新说明。"),
                          font=F_SMALL, fg=TEXT2, bg=BG, anchor="w", justify="left")
        header.pack(fill="x")

        center = tk.Frame(self, bg=BG)
        center.pack(fill="both", expand=True, padx=18, pady=(4, 6))
        left = tk.Frame(center, bg=BG)
        left.pack(side="left", fill="y", padx=(0, 8))
        self.listbox = tk.Listbox(
            left, width=32, font=F_BODY, bg=CARD, fg=TEXT, relief="flat", highlightthickness=1,
            highlightbackground=CARD_BORDER, activestyle="none", exportselection=False,
            selectbackground="#DCEFEB", selectforeground=TEXT, height=20)
        self.listbox.pack(fill="both", expand=True)
        right = tk.Frame(center, bg=BG)
        right.pack(side="left", fill="both", expand=True)
        frame, self.view = text_with_scroll(right, height=20, font=F_BODY, bg=CARD, wrap="word")
        frame.pack(fill="both", expand=True)

        for e in entries:
            self.listbox.insert("end", e["heading"])
        self.listbox.bind("<<ListboxSelect>>", lambda _e: self._show_selected())
        if entries:
            self.listbox.selection_set(0)
            self._show_selected()

        bottom = tk.Frame(self, bg=BG)
        bottom.pack(fill="x", padx=20, pady=(0, 12))
        tip = tk.Label(bottom, text="选择左侧版本查看对应更新说明。", font=F_SMALL, fg=MUTED, bg=BG, anchor="w")
        tip.pack(side="left", fill="x", expand=True)
        RoundedButton(bottom, "关闭", self._close, kind="primary", height=38, width=120).pack(side="right")

    def _show_selected(self):
        sel = self.listbox.curselection()
        if not sel:
            return
        idx = sel[0]
        if 0 <= idx < len(self.entries):
            set_text(self.view, self.entries[idx]["text"])
