# -*- coding: utf-8 -*-
"""界面主题、字体、圆角控件与通用小部件（Tkinter / ttk，跨平台）。"""

from __future__ import annotations

import sys
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk

# ---------------------------------------------------------------- 颜色（对齐 gx9-win 主题）

HEADER_TOP = "#0D2A33"
HEADER_BOTTOM = "#174E58"
HEADER_TEXT = "#FFFFFF"
HEADER_SUB = "#B9D5D1"
ACCENT = "#147D74"
ACCENT_DARK = "#0D635C"
ACCENT_LIGHT = "#E8F4F2"
GOLD = "#E8B04B"
BG = "#F3F5F9"
CARD = "#FFFFFF"
CARD_BORDER = "#E2E8F0"
TEXT = "#1B2A33"
TEXT2 = "#40525E"
MUTED = "#687A86"
SUCCESS = "#0F766E"
SUCCESS_BG = "#E8F7F1"
SUCCESS_BORDER = "#B2E3D8"
DANGER = "#B42318"
DANGER_BG = "#FDECEA"
DANGER_BORDER = "#F4BDB8"
WARN_BG = "#FFF7E6"
WARN_BORDER = "#F5D085"
WARN_TEXT = "#925E0C"
INFO_BG = "#EBF4FC"
INFO_BORDER = "#B0CFEC"
INFO_TEXT = "#235789"
NEUTRAL_BG = "#F8FAFC"

_CALL_OUT = {
    "info": (INFO_BG, INFO_BORDER, INFO_TEXT),
    "warn": (WARN_BG, WARN_BORDER, WARN_TEXT),
    "danger": (DANGER_BG, DANGER_BORDER, DANGER),
    "success": (SUCCESS_BG, SUCCESS_BORDER, SUCCESS),
    "neutral": (NEUTRAL_BG, CARD_BORDER, TEXT2),
}


def _pick_family() -> str:
    if sys.platform == "darwin":
        return "PingFang SC"
    if sys.platform.startswith("win"):
        return "Microsoft YaHei UI"
    return "Noto Sans CJK SC"


FAMILY = _pick_family()
MONO_FAMILY = "Menlo" if sys.platform == "darwin" else ("Consolas" if sys.platform.startswith("win") else "DejaVu Sans Mono")

F_TINY = (FAMILY, 9)
F_SMALL = (FAMILY, 9)
F_SMALL_BOLD = (FAMILY, 9, "bold")
F_BODY = (FAMILY, 10)
F_BODY_BOLD = (FAMILY, 10, "bold")
F_H2 = (FAMILY, 12, "bold")
F_H3 = (FAMILY, 11, "bold")
F_TITLE = (FAMILY, 19, "bold")
F_STEP = (FAMILY, 9, "bold")
F_BTN = (FAMILY, 10, "bold")
F_MONO = (MONO_FAMILY, 10)
F_TIMER = (FAMILY, 17, "bold")


def configure_ttk(root: tk.Tk) -> None:
    """统一使用 clam 主题，避免 macOS 深色模式下原生控件与浅色页面冲突。"""
    try:
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure(".", background=BG, foreground=TEXT, font=F_BODY)
        style.configure("TFrame", background=BG)
        style.configure("TLabel", background=BG, foreground=TEXT, font=F_BODY)
        style.configure("TSeparator", background=CARD_BORDER)
        style.configure("Treeview", background=CARD, fieldbackground=CARD, foreground=TEXT,
                        rowheight=26, font=F_BODY, borderwidth=0, relief="flat")
        style.configure("Treeview.Heading", background=NEUTRAL_BG, foreground=TEXT2,
                        font=F_SMALL_BOLD, relief="flat", padding=(6, 5))
        style.map("Treeview", background=[("selected", "#DCEFEB")], foreground=[("selected", TEXT)])
        style.map("Treeview.Heading", background=[("active", "#EEF2F6")])
        style.configure("TNotebook", background=BG, borderwidth=0)
        style.configure("TNotebook.Tab", background="#E9EEF4", foreground=TEXT2,
                        padding=(14, 7), font=F_SMALL_BOLD)
        style.map("TNotebook.Tab", background=[("selected", CARD)], foreground=[("selected", ACCENT)])
        style.configure("TCombobox", fieldbackground=CARD, background=CARD, foreground=TEXT, arrowcolor=TEXT2)
        style.map("TCombobox", fieldbackground=[("readonly", CARD)], selectbackground=[("readonly", CARD)])
        style.configure("TEntry", fieldbackground=CARD, foreground=TEXT)
        style.configure("TScrollbar", background="#CBD5E1", troughcolor=BG, borderwidth=0, arrowsize=12)
        style.configure("TProgressbar", background=ACCENT, troughcolor="#E2E8F0", borderwidth=0, thickness=8)
    except tk.TclError:
        pass


def make_font(widget, spec):
    """把 (family,size[,weight]) 元组转换成 tkfont.Font，支持 underline 等扩展。"""
    if isinstance(spec, tkfont.Font):
        return spec
    family, size = spec[0], spec[1]
    weight = spec[2] if len(spec) > 2 else "normal"
    return tkfont.Font(root=widget, family=family, size=size, weight=weight)


def draw_round_rect(cv, x1, y1, x2, y2, r, fill, outline="", width=1, tags=()):
    r = max(0.0, min(float(r), (x2 - x1) / 2.0, (y2 - y1) / 2.0))
    pts = [
        x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
        x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
        x1, y2, x1, y2 - r, x1, y1 + r, x1, y1,
    ]
    cv.create_polygon(pts, smooth=True, splinesteps=36, fill=fill, outline=outline, width=width, tags=tags)


class RoundedPanel(tk.Canvas):
    """圆角卡片容器：内容放进 `.inner`，背景由 Canvas 绘制圆角矩形。"""

    def __init__(self, parent, *, fill=CARD, outline=CARD_BORDER, radius=12, border=1,
                 padx=14, pady=12, bg=None):
        parent_bg = bg or parent.cget("bg")
        super().__init__(parent, bg=parent_bg, highlightthickness=0, bd=0,
                         width=max(20, padx * 2 + 4), height=max(20, pady * 2 + 4))
        self._fill = fill
        self._outline = outline
        self._radius = radius
        self._border = border
        self._px = padx
        self._py = pady
        self._parent_bg = parent_bg
        self.inner = tk.Frame(self, bg=fill)
        self._win = self.create_window(padx, pady, anchor="nw", window=self.inner)
        self.inner.bind("<Configure>", self._inner_changed)
        self.bind("<Configure>", self._canvas_changed)

    def _inner_changed(self, _e=None):
        need_w = max(2, self.inner.winfo_reqwidth() + 2 * self._px)
        need_h = max(2, self.inner.winfo_reqheight() + 2 * self._py)
        try:
            if int(float(self.cget("height"))) != need_h:
                self.configure(height=need_h)
            if int(float(self.cget("width"))) != need_w:
                self.configure(width=need_w)
        except tk.TclError:
            pass
        self._redraw()

    def _canvas_changed(self, event):
        try:
            self.itemconfigure(self._win, width=max(1, event.width - 2 * self._px))
        except tk.TclError:
            pass
        self._redraw()

    def _redraw(self):
        w = self.winfo_width()
        h = self.winfo_height()
        if w <= 2 or h <= 2:
            return
        self.delete("bg")
        draw_round_rect(self, 1, 1, w - 1, h - 1, self._radius, self._fill, self._outline,
                        self._border, tags="bg")
        self.tag_lower("bg")

    def set_colors(self, fill=None, outline=None, border=None):
        if fill is not None:
            self._fill = fill
            self.inner.configure(bg=fill)
        if outline is not None:
            self._outline = outline
        if border is not None:
            self._border = border
        self._redraw()


class RoundedButton(tk.Canvas):
    """圆角按钮（支持 text / command / state / 固定宽度 / 自动宽度）。"""

    def __init__(self, parent, text, command, *, kind="primary", height=38, radius=9,
                 font=None, bg=None, width=None, min_width=76, padx=18):
        parent_bg = bg or parent.cget("bg")
        super().__init__(parent, bg=parent_bg, highlightthickness=0, bd=0, height=height, width=width or 40)
        self._text = text
        self._command = command
        self._kind = kind
        self._state = "normal"
        self._radius = radius
        self._font = font or F_BTN
        self._bg = parent_bg
        self._hover = False
        self._fixed_width = width
        self._min_width = min_width
        self._padx = padx
        self._sync_width()
        self.configure(cursor="hand2")
        self.bind("<Configure>", lambda _e: self._draw())
        self.bind("<Button-1>", self._on_click)
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)

    def _sync_width(self):
        if self._fixed_width is not None:
            w = self._fixed_width
        else:
            try:
                f = tkfont.Font(root=self, font=self._font)
                tw = f.measure(self._text or "")
            except tk.TclError:
                tw = len(self._text or "") * 12
            w = max(self._min_width, tw + 2 * self._padx)
        try:
            super().configure(width=w)
        except tk.TclError:
            pass

    def _palette(self):
        if self._state == "disabled":
            return "#E2E8F0", "#E2E8F0", "#94A3B8"
        if self._kind == "primary":
            c = ACCENT_DARK if self._hover else ACCENT
            return c, c, "#FFFFFF"
        if self._kind == "danger":
            c = "#8F1B12" if self._hover else DANGER
            return c, c, "#FFFFFF"
        if self._kind == "dark":
            return ("#31506B" if self._hover else "#223D57"), "#3B5A8C", "#DCE8FF"
        if self._kind == "gold":
            c = "#D9A23F" if self._hover else GOLD
            return c, c, "#3B2A08"
        return ("#F1F5F9" if self._hover else "#FFFFFF", "#CBD5E1", TEXT2)

    def _draw(self):
        w = max(1, self.winfo_width())
        h = max(1, self.winfo_height())
        self.delete("all")
        fill, outline, fg = self._palette()
        draw_round_rect(self, 0, 0, w, h, self._radius, fill, outline, 1)
        self.create_text(w // 2, h // 2, text=self._text, fill=fg, font=self._font, anchor="center")

    def _on_click(self, _e=None):
        if self._state != "disabled" and callable(self._command):
            self._command()

    def _on_enter(self, _e=None):
        self._hover = True
        if self._state != "disabled":
            self._draw()

    def _on_leave(self, _e=None):
        self._hover = False
        self._draw()

    def configure(self, **kw):
        redraw = False
        if "text" in kw:
            self._text = kw.pop("text")
            self._sync_width()
            redraw = True
        if "command" in kw:
            self._command = kw.pop("command")
        if "state" in kw:
            self._state = str(kw.pop("state"))
            try:
                super().configure(cursor=("arrow" if self._state == "disabled" else "hand2"))
            except tk.TclError:
                pass
            redraw = True
        if "font" in kw:
            self._font = kw.pop("font")
            self._sync_width()
            redraw = True
        if "bg" in kw:
            self._bg = kw.pop("bg")
            super().configure(bg=self._bg)
            redraw = True
        kw.pop("pady", None)
        if kw:
            super().configure(**kw)
        if redraw:
            self._draw()
        return self

    config = configure

    def cget(self, key):
        if key == "state":
            return self._state
        if key == "text":
            return self._text
        if key == "bg":
            return self._bg
        return super().cget(key)


class Callout(RoundedPanel):
    """圆角提示卡（info / warn / danger / success / neutral），支持动态改文案与颜色。"""

    def __init__(self, parent, kind="info", text="", *, fill=None, outline=None, radius=10,
                 padx=14, pady=10, font=None, bg=None):
        f, o, fg = _CALL_OUT.get(kind, _CALL_OUT["info"])
        if fill:
            f = fill
        if outline:
            o = outline
        super().__init__(parent, fill=f, outline=o, radius=radius, border=1, padx=padx, pady=pady, bg=bg)
        self._kind = kind
        self._font = font or F_SMALL
        self._label = tk.Label(self.inner, text=text, font=self._font, fg=fg, bg=f,
                               anchor="w", justify="left")
        self._label.pack(fill="x")
        self.bind("<Configure>", self._wrap_event)

    def _wrap_event(self, event):
        try:
            self._label.configure(wraplength=max(120, event.width - 2 * self._px - 8))
        except tk.TclError:
            pass
        self._redraw()

    def set(self, text, kind=None, *, fill=None, outline=None, fg=None):
        if kind is not None:
            self._kind = kind
            f, o, c = _CALL_OUT.get(kind, _CALL_OUT["info"])
            if fill:
                f = fill
            if outline:
                o = outline
            self._label.configure(fg=fg or c)
            self.set_colors(fill=f, outline=o)
        elif fill or outline or fg:
            self.set_colors(fill=fill, outline=outline)
            if fg:
                self._label.configure(fg=fg)
        self._label.configure(text=text)
        self._redraw()

    @property
    def label(self):
        return self._label


class OptionCard(RoundedPanel):
    """可选择的圆角选项卡（开始页三种安装方式）。"""

    def __init__(self, parent, title, desc, command, *, selected=False):
        super().__init__(parent, fill=CARD, outline=CARD_BORDER, radius=12, border=1, padx=16, pady=12)
        self._command = command
        self._selected = False
        self._title = title
        self._title_lbl = tk.Label(self.inner, text=title, font=F_BODY_BOLD, fg=TEXT, bg=CARD, anchor="w")
        self._title_lbl.pack(fill="x")
        self._desc_lbl = tk.Label(self.inner, text=desc, font=F_SMALL, fg=TEXT2, bg=CARD,
                                  anchor="w", justify="left")
        self._desc_lbl.pack(fill="x", pady=(3, 0))
        self.bind("<Configure>", self._wrap_event)
        for w in (self, self.inner, self._title_lbl, self._desc_lbl):
            w.bind("<Button-1>", self._click)
            try:
                w.configure(cursor="hand2")
            except tk.TclError:
                pass
        self.set_selected(selected)

    def _wrap_event(self, event):
        try:
            self._desc_lbl.configure(wraplength=max(160, event.width - 2 * self._px - 8))
        except tk.TclError:
            pass
        self._redraw()

    def _click(self, _e=None):
        if callable(self._command):
            self._command()

    def set_selected(self, value: bool):
        self._selected = bool(value)
        fill = "#F0F9F7" if value else CARD
        outline = ACCENT if value else CARD_BORDER
        border = 2 if value else 1
        self.set_colors(fill=fill, outline=outline, border=border)
        for w in (self._title_lbl, self._desc_lbl):
            w.configure(bg=fill)
        self._title_lbl.configure(fg=ACCENT if value else TEXT,
                                  text=("●  " if value else "○  ") + self._title)


class LinkLabel(tk.Label):
    def __init__(self, parent, text, command, *, bg=None, font=None):
        parent_bg = bg or parent.cget("bg")
        self._font = make_font(parent, font or F_SMALL)
        self._font.configure(underline=True)
        super().__init__(parent, text=text, font=self._font, fg=ACCENT, bg=parent_bg,
                         cursor="hand2", anchor="w")
        self._command = command
        self.bind("<Button-1>", lambda _e: command() if callable(command) else None)
        self.bind("<Enter>", lambda _e: self.configure(fg=ACCENT_DARK))
        self.bind("<Leave>", lambda _e: self.configure(fg=ACCENT))


class Pill(tk.Label):
    def __init__(self, parent, text="", ok=True, *, bg=None):
        parent_bg = bg or parent.cget("bg")
        super().__init__(parent, text=text, font=F_SMALL_BOLD, padx=9, pady=3,
                         bg=SUCCESS_BG if ok else DANGER_BG, fg=SUCCESS if ok else DANGER)
        self._parent_bg = parent_bg

    def set(self, text, ok=True, *, neutral=False):
        if neutral:
            bg_c, fg_c = "#F1F5F9", TEXT2
        else:
            bg_c, fg_c = (SUCCESS_BG, SUCCESS) if ok else (DANGER_BG, DANGER)
        self.configure(text=text, bg=bg_c, fg=fg_c)


class ScrollArea(tk.Frame):
    """可滚动页面容器：内容放进 `.inner`；滚动条按需显示。"""

    def __init__(self, parent, bg=BG):
        super().__init__(parent, bg=bg)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0)
        self.vsb = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self._on_scroll)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)
        self._vsb_shown = False
        self.inner = tk.Frame(self.canvas, bg=bg)
        self._win = self.canvas.create_window(0, 0, anchor="nw", window=self.inner)
        self.inner.bind("<Configure>", self._inner_changed)
        self.canvas.bind("<Configure>", self._canvas_changed)
        self._canvas_w = 0

    def _inner_changed(self, _e=None):
        try:
            self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        except tk.TclError:
            pass

    def _canvas_changed(self, event):
        self._canvas_w = event.width
        try:
            self.canvas.itemconfigure(self._win, width=max(1, event.width))
        except tk.TclError:
            pass

    def _on_scroll(self, first, last):
        try:
            f, l = float(first), float(last)
        except ValueError:
            return
        need = f > 0.0 or l < 1.0
        if need and not self._vsb_shown:
            self.vsb.grid(row=0, column=1, sticky="ns")
            self._vsb_shown = True
        elif not need and self._vsb_shown:
            self.vsb.grid_remove()
            self._vsb_shown = False
        self.vsb.set(first, last)

    def scroll_wheel(self, event):
        delta = getattr(event, "delta", 0)
        if delta == 0:
            return
        if sys.platform == "darwin":
            units = -int(delta)
        else:
            units = -int(delta / 120)
        if units == 0:
            units = -1 if delta > 0 else 1
        try:
            self.canvas.yview_scroll(units, "units")
        except tk.TclError:
            pass

    def scroll_top(self):
        try:
            self.canvas.yview_moveto(0.0)
        except tk.TclError:
            pass

    def scroll_bottom(self):
        try:
            self.canvas.yview_moveto(1.0)
        except tk.TclError:
            pass


def card(parent, *, fill=CARD, outline=CARD_BORDER, radius=12, border=1, padx=14, pady=12):
    """创建一个圆角卡片并返回其内容 Frame（调用方负责 pack/grid 这个 Frame 的 master 面板）。"""
    return RoundedPanel(parent, fill=fill, outline=outline, radius=radius, border=border,
                        padx=padx, pady=pady)


def text_with_scroll(parent, *, height=12, font=None, bg=CARD, wrap="word"):
    """返回 (外层 Frame, Text)：只读文本框 + 垂直滚动条。"""
    frame = tk.Frame(parent, bg=parent.cget("bg"))
    text = tk.Text(frame, height=height, width=40, wrap=wrap, font=font or F_MONO,
                   bg=bg, fg=TEXT, relief="flat", highlightthickness=1,
                   highlightbackground=CARD_BORDER, highlightcolor=CARD_BORDER,
                   insertbackground=TEXT, padx=8, pady=6)
    vsb = ttk.Scrollbar(frame, orient="vertical", command=text.yview)
    text.configure(yscrollcommand=vsb.set)
    text.grid(row=0, column=0, sticky="nsew")
    vsb.grid(row=0, column=1, sticky="ns")
    frame.grid_rowconfigure(0, weight=1)
    frame.grid_columnconfigure(0, weight=1)
    return frame, text


def set_text(widget: tk.Text, text: str) -> None:
    widget.configure(state="normal")
    widget.delete("1.0", "end")
    widget.insert("1.0", text)
    widget.configure(state="disabled")
