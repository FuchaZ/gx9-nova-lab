# -*- coding: utf-8 -*-
"""向导页面基类与通用文本对话框。"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from . import assets
from .theme import (
    ACCENT, BG, CARD, CARD_BORDER, F_BODY, F_BODY_BOLD, F_H2, F_H3, F_SMALL,
    F_SMALL_BOLD, F_STEP, F_TINY, F_TITLE, LinkLabel, RoundedButton, RoundedPanel,
    ScrollArea, TEXT, TEXT2, MUTED, text_with_scroll, set_text,
)


class PageBase(tk.Frame):
    PAGE_TITLE = ""
    PAGE_SUBTITLE = ""
    HINT = ""

    def __init__(self, app):
        super().__init__(app.content_holder, bg=BG)
        self.app = app
        self.S = app.S
        self._wrap_labels: list[tk.Label] = []
        self._images: list[tk.PhotoImage] = []

        top = tk.Frame(self, bg=BG)
        top.pack(fill="x", padx=28, pady=(16, 0))
        self.step_label = tk.Label(top, text="", font=F_STEP, fg=ACCENT, bg=BG, anchor="w")
        self.step_label.pack(fill="x")
        self.title_label = tk.Label(top, text=self.PAGE_TITLE, font=F_TITLE, fg=TEXT, bg=BG, anchor="w")
        self.title_label.pack(fill="x", pady=(4, 0))
        self.subtitle_label = tk.Label(top, text=self.PAGE_SUBTITLE, font=F_BODY, fg=TEXT2, bg=BG,
                                       anchor="w", justify="left")
        self.subtitle_label.pack(fill="x", pady=(2, 0))
        self.bind("<Configure>", self._on_resize)

        self.area = ScrollArea(self, bg=BG)
        self.area.pack(fill="both", expand=True, padx=(28, 12), pady=(8, 8))
        self.body = self.area.inner
        self.body.bind("<Configure>", self._update_wraps, add="+")

        self.build()

    def _on_resize(self, event):
        try:
            self.subtitle_label.configure(wraplength=max(300, event.width - 60))
        except tk.TclError:
            pass

    def _update_wraps(self, _event=None):
        w = max(240, self.body.winfo_width() - 20)
        for lbl in list(self._wrap_labels):
            try:
                if lbl.winfo_exists():
                    lbl.configure(wraplength=w)
            except tk.TclError:
                pass

    # ---- 子类实现 ----

    def build(self):
        pass

    def on_enter(self):
        pass

    @property
    def can_next(self) -> bool:
        return True

    @property
    def next_text(self) -> str:
        return "下一步"

    # ---- 通用小部件 ----

    def set_step(self, text: str):
        self.step_label.configure(text=text)

    def set_texts(self, title=None, subtitle=None, hint=None):
        if title is not None:
            self.PAGE_TITLE = title
            try:
                self.title_label.configure(text=title)
            except tk.TclError:
                pass
        if subtitle is not None:
            self.PAGE_SUBTITLE = subtitle
            try:
                self.subtitle_label.configure(text=subtitle)
            except tk.TclError:
                pass
        if hint is not None:
            self.HINT = hint
            try:
                self.app.hint_label.configure(text=hint)
            except (AttributeError, tk.TclError):
                pass

    def scroll_top(self):
        self.area.scroll_top()

    def update_nav(self):
        self.app.update_nav()

    def add(self, widget, pady=(0, 10), padx=0):
        widget.pack(fill="x", padx=padx, pady=pady)
        return widget

    def text(self, text, font=F_BODY, fg=TEXT, pady=(0, 8), padx=0):
        lbl = tk.Label(self.body, text=text, font=font, fg=fg, bg=BG, anchor="w", justify="left")
        self._wrap_labels.append(lbl)
        lbl.pack(fill="x", padx=padx, pady=pady)
        return lbl

    def p(self, text, fg=TEXT2):
        return self.text(text, F_BODY, fg, pady=(0, 8))

    def h2(self, text):
        return self.text(text, F_H2, TEXT, pady=(10, 6))

    def muted(self, text):
        return self.text(text, F_TINY, MUTED, pady=(0, 8))

    def bullet(self, text):
        lbl = tk.Label(self.body, text="•  " + text, font=F_BODY, fg=TEXT2, bg=BG,
                       anchor="w", justify="left")
        self._wrap_labels.append(lbl)
        lbl.pack(fill="x", padx=10, pady=(0, 5))
        return lbl

    def card(self, pady=(0, 10), padx=0, fill=CARD, outline=CARD_BORDER, radius=12, border=1,
             inner_padx=14, inner_pady=12):
        panel = RoundedPanel(self.body, fill=fill, outline=outline, radius=radius, border=border,
                             padx=inner_padx, pady=inner_pady)
        panel.pack(fill="x", padx=padx, pady=pady)
        return panel

    def callout(self, kind="info", text="", pady=(0, 10)):
        from .theme import Callout
        c = Callout(self.body, kind, text)
        c.pack(fill="x", pady=pady)
        return c

    def check(self, parent, text, var, on_change=None, *, wraplength=None):
        def _changed():
            if callable(on_change):
                on_change()
            self.update_nav()
        cb = tk.Checkbutton(
            parent, text=text, variable=var, onvalue=True, offvalue=False, command=_changed,
            font=F_SMALL, fg=TEXT, bg=parent.cget("bg"), activebackground=parent.cget("bg"),
            activeforeground=TEXT, selectcolor=CARD, highlightthickness=0, bd=0,
            anchor="w", justify="left",
            wraplength=wraplength if wraplength else 740,
        )
        return cb

    def btn(self, parent, text, command, kind="primary", *, width=None, height=38):
        return RoundedButton(parent, text, command, kind=kind, height=height, width=width)

    def link(self, parent, text, command):
        lbl = LinkLabel(parent, text, command, bg=parent.cget("bg"))
        lbl.pack(fill="x", anchor="w", pady=(2, 8))
        return lbl

    def step_card(self, num, text):
        panel = self.card(pady=(0, 8))
        row = tk.Frame(panel.inner, bg=CARD)
        row.pack(fill="x")
        tk.Label(row, text=str(num), font=F_H3, fg=ACCENT, bg=CARD, width=3, anchor="nw").pack(side="left", anchor="n")
        lbl = tk.Label(row, text=text, font=F_BODY, fg=TEXT, bg=CARD, anchor="w", justify="left",
                       wraplength=660)
        lbl.pack(side="left", fill="x", expand=True)
        self.bind_wrap(lbl, 660)
        return panel

    def key_card(self, title, desc):
        panel = self.card(pady=(0, 8))
        tk.Label(panel.inner, text=title, font=F_BODY_BOLD, fg=TEXT, bg=CARD, anchor="w").pack(fill="x")
        lbl = tk.Label(panel.inner, text=desc, font=F_SMALL, fg=TEXT2, bg=CARD, anchor="w",
                       justify="left", wraplength=680)
        lbl.pack(fill="x", pady=(3, 0))
        self.bind_wrap(lbl, 680)
        return panel

    def demo_pair(self, left_name: str, right_name: str, height: int = 230,
                  left_caption: str = "", right_caption: str = ""):
        """显示相机屏幕样图（res 下 PNG，按高度缩小）。缺少图片时静默跳过。"""
        try:
            left = tk.PhotoImage(file=str(assets.asset_path(left_name)))
            right = tk.PhotoImage(file=str(assets.asset_path(right_name)))
            scale = max(1, int(round(left.height() / float(height))))
            if scale > 1:
                left = left.subsample(scale, scale)
                right = right.subsample(scale, scale)
            self._images.extend([left, right])
            row = tk.Frame(self.body, bg=BG)
            row.pack(fill="x", pady=(0, 8))
            for i, (img, cap) in enumerate(((left, left_caption), (right, right_caption))):
                box = tk.Frame(row, bg=BG)
                box.pack(side="left", padx=(0, 14 if i == 0 else 0), anchor="n")
                tk.Label(box, image=img, bg=BG, bd=1, relief="solid").pack()
                if cap:
                    tk.Label(box, text=cap, font=F_TINY, fg=MUTED, bg=BG).pack(anchor="w", pady=(3, 0))
            return row
        except Exception:  # noqa: BLE001
            return None

    def bind_wrap(self, widget, initial=720):
        widget.configure(wraplength=initial)
        self._wrap_labels.append(widget)


# ------------------------------------------------------------------ 文本对话框

class TextViewDialog(tk.Toplevel):
    def __init__(self, parent, title, text):
        super().__init__(parent)
        self.title(title)
        self.geometry("780x600")
        self.minsize(560, 420)
        self.configure(bg=BG)
        try:
            self.transient(parent.winfo_toplevel())
        except tk.TclError:
            pass
        wrap = tk.Frame(self, bg=BG)
        wrap.pack(fill="both", expand=True, padx=18, pady=(16, 10))
        frame, txt = text_with_scroll(wrap, height=18, font=F_BODY, bg=CARD, wrap="word")
        frame.pack(fill="both", expand=True)
        set_text(txt, text)
        btns = tk.Frame(self, bg=BG)
        btns.pack(fill="x", padx=18, pady=(0, 14))
        btn = RoundedButton(btns, "关闭", self.destroy, kind="primary", height=36, width=110)
        btn.pack(side="right")
        try:
            self.grab_set()
        except tk.TclError:
            pass
        self.bind("<Escape>", lambda _e: self.destroy())

    @staticmethod
    def show(parent, title, text):
        dlg = TextViewDialog(parent, title, text)
        try:
            dlg.wait_window()
        except tk.TclError:
            pass
