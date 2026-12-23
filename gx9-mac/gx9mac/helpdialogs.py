# -*- coding: utf-8 -*-
"""单页使用说明窗口与更新日志窗口。"""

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
    """使用说明窗口：单一固件说明（NOVA GX9 v15.4 移植版 + 可选内置胶卷库）。"""

    def __init__(self, parent):
        super().__init__(parent, "使用说明 · NOVA GX9", "960x740", (720, 540))
        spec = route_mod.get()

        self.top_label = tk.Label(
            self,
            text="%s · %s%s" % (
                spec.label, spec.version,
                "  ·  已勾选内置胶卷库" if getattr(parent, "S", None) is not None and parent.S.include_luts else ""),
            font=F_SMALL, fg=TEXT, bg=BG, anchor="w", justify="left")
        self.top_label.pack(fill="x", padx=24, pady=(12, 4))

        pad = tk.Frame(self, bg=BG)
        pad.pack(fill="both", expand=True, padx=20, pady=(4, 6))
        frame, self.box = text_with_scroll(pad, height=22, font=F_BODY, bg=CARD, wrap="word")
        frame.pack(fill="both", expand=True)
        try:
            text = assets.asset_bytes("usage.txt").decode("utf-8-sig", errors="replace")
        except Exception:  # noqa: BLE001
            text = "NOVA GX9 使用说明\n\n内置说明文件缺失，请重新下载完整的应用。"
        set_text(self.box, text)

        bottom = tk.Frame(self, bg=BG)
        bottom.pack(fill="x", padx=20, pady=(0, 12))
        self.changelog_btn = RoundedButton(bottom, "查看更新日志…", self._open_changelog,
                                           kind="secondary", height=38, width=160, font=F_BODY_BOLD)
        self.changelog_btn.pack(side="left")
        self.close_btn = RoundedButton(bottom, "关闭", self._close, kind="primary", height=38, width=120)
        self.close_btn.pack(side="right")
        tip = tk.Label(bottom, text="Ctrl+C 可复制整段文字；底部可打开各版本更新日志。",
                       font=F_SMALL, fg=MUTED, bg=BG, anchor="w")
        tip.pack(side="left", fill="x", expand=True, padx=(12, 8))

    def _open_changelog(self):
        ChangelogDialog(self).show_modal()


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
