# -*- coding: utf-8 -*-
"""gx9工具 图形界面（卡片式流程布局，参照步骤向导样式）。

设计原则：只读先行、一次一屏、危险动作不代劳、任何写卡先预览再输入确认词 GX9。
后台线程只做磁盘/哈希/外部脚本调用与日志写入；所有 Tk 更新经 queue 回到主线程。
"""

from __future__ import annotations

import os
import queue
import sys
import threading
import traceback
from pathlib import Path
from typing import Callable, Optional

from . import APP_NAME, TARGET_FIRMWARE, TARGET_MODEL, VERSION
from . import assets, card, guide, lut, policy, selftest, service, winvol
from .errors import Gx9ToolError, SafetyError
from .logutil import ToolLogger, default_backup_root
from .scan import scan_card

try:  # 允许在无图形环境导入本模块（CLI 不依赖 tkinter）
    import tkinter as tk
    import tkinter.font as _tkfont
    from tkinter import filedialog, messagebox, simpledialog, ttk

    _TK_IMPORT_ERROR = None
except Exception as _exc:  # pragma: no cover
    tk = None  # type: ignore[assignment]
    ttk = None  # type: ignore[assignment]
    _TK_IMPORT_ERROR = _exc


# --------------------------------------------------------------------------- 样式常量

BG = "#eef2f8"
CARD_BG = "#ffffff"
CARD_BORDER = "#d8e0ec"
SOFT_BG = "#f6f8fc"
SOFT_BORDER = "#e3e9f2"
TEXT = "#1f2937"
MUTED = "#5f6b7a"
BLUE = "#2f6fec"
BLUE_DARK = "#2457c5"
BLUE_SOFT = "#eaf1ff"
BROWN = "#a0522d"
BROWN_DARK = "#87431f"
GREEN = "#18794e"
RED = "#b42318"
AMBER = "#9a6700"
FONT_UI = "Microsoft YaHei UI"

PLACEHOLDER_CARD = "点击“查找存储卡”，按盘符、卷标和容量选择目标"

UPDATE_STEPS = (
    ("scan", "1 读取 SD 卡"),
    ("assets", "2 检查文件"),
    ("preview", "3 确认改动"),
    ("write", "4 备份并写入"),
    ("readback", "5 核对结果"),
)

# 一键安装流水线步骤（纯傻瓜模式：每步只做一个动作，自动推进）
PIPE_UPDATE_STEPS = (
    ("确认 SD 卡", "检查目标卡与文件"),
    ("写入运行文件", "自动备份、写入、核对"),
    ("冷启动验收", "相机上拔电池重启"),
)
PIPE_INSTALL_STEPS = (
    ("确认相机与 SD 卡", "机型 / 固件 / 满电 / 格式化"),
    ("相机导出原始数据", "服务菜单备份 EEPROM 到 SD 卡"),
    ("生成解锁文件并写入 SD 卡", "自动生成解锁版 GX9F + 三件套"),
    ("相机写回解锁状态", "服务菜单 SDALL→DSC(FORCE)，然后清理卡上数据"),
    ("写入修改版引导固件", "把 GX9__V15.bin 写到 SD 卡"),
    ("相机刷写 Ver 1.6", "只按回放键开机，等待约 2 分钟"),
    ("写入运行程序", "GX9LDR.BIN + NOVAUI.BIN（可选 LUT）"),
    ("冷启动并验收", "拔电池 30 秒后长按 MENU/SET"),
)

ASSET_ROWS = (
    ("GX9LDR.BIN", "主程序 GX9LDR.BIN"),
    ("NOVAUI.BIN", "界面文件 NOVAUI.BIN"),
    ("NOVALUTS.BIN", "内置 LUT（旧版需要）"),
    ("GX9__V15.bin", "引导固件 GX9__V15.bin"),
    ("LUTS_DIR", "LUT 文件夹（选填）"),
    (policy.POLICY_SCRIPT_NAME, "解锁脚本（首次安装用）"),
)

GUIDE_SHORT_TITLES = {
    1: "确认相机", 2: "备份数据", 3: "生成解锁文件",
    4: "相机写回", 5: "刷写固件", 6: "写入运行程序",
}

GUIDE_DESCS = {
    1: "确认相机型号是 DC-GX9 / GX7 Mark III，固件版本是 Ver. 1.5；电池满电；先在相机里格式化 SD 卡。",
    2: "把相机导出的 GX9F.TXT、GX9A.TXT、GX9U.TXT 三个文件备份到电脑，永久保存。",
    3: "用你的解锁脚本把 GX9F.TXT 里的一个字节改成解锁状态，然后把三个文件写回 SD 卡。",
    4: "在相机服务菜单里选择 ROM BACKUP → SDALL→DSC(FORCE)，把解锁状态写回相机；完成后由程序帮你删除 SD 卡上的三个文件。",
    5: "程序把 GX9__V15.bin 写入 SD 卡；你在相机上按住回放键开机，确认 Ver. 1.6 更新。刷写约 2 分钟，完成后删除 SD 卡上的固件文件。",
    6: "程序把 GX9LDR.BIN、NOVAUI.BIN 等写入 SD 卡并清理旧版遗留文件；拔掉电池约 30 秒再开机，长按 MENU/SET 进入 NOVA GX9。",
}

MODE_LABELS = {
    "upgrade": "已安装，可以更新",
    "first_install": "空卡，需要首次安装",
    "eeprom_step": "卡里有相机数据文件",
    "firmware_residue": "卡里有固件文件",
    "unfinished_transaction": "上次写卡没有完成",
    "unknown_runtime": "认不出主程序版本",
}

ROLE_LABELS = {
    "runtime": "主程序", "ui": "界面文件", "luts": "内置 LUT", "firmware": "固件文件",
    "eeprom": "相机数据文件", "legacy": "旧版遗留文件", "config": "相机设置",
    "marker": "写卡中断标记", "other": "其他文件",
}


# --------------------------------------------------------------------------- 小部件助手


def _font(size: int = 10, bold: bool = False) -> tuple:
    return (FONT_UI, size, "bold" if bold else "normal")


def _label(parent, text: str = "", size: int = 10, bold: bool = False, fg: str = TEXT, bg: str = BG,
           wraplength: int = 0, anchor: str = "w", justify: str = "left", **kw) -> "tk.Label":
    return tk.Label(parent, text=text, font=_font(size, bold), fg=fg, bg=bg, anchor=anchor,
                    justify=justify, wraplength=wraplength, **kw)


def _btn(parent, text: str, command, kind: str = "primary", small: bool = False) -> "tk.Button":
    """kind: primary（蓝底白字）/ danger（棕底白字）/ secondary（白底蓝字）/ link（文字链接）。"""
    if kind == "primary":
        kw = dict(bg=BLUE, fg="#ffffff", activebackground=BLUE_DARK, activeforeground="#ffffff",
                  disabledforeground="#eef3ff", relief="flat", bd=0, highlightthickness=0,
                  font=_font(9 if small else 10, True), padx=12 if small else 16, pady=5 if small else 9)
    elif kind == "danger":
        kw = dict(bg=BROWN, fg="#ffffff", activebackground=BROWN_DARK, activeforeground="#ffffff",
                  disabledforeground="#f7eee8", relief="flat", bd=0, highlightthickness=0,
                  font=_font(9 if small else 10, True), padx=12 if small else 16, pady=5 if small else 9)
    elif kind == "secondary":
        kw = dict(bg="#ffffff", fg=BLUE_DARK, activebackground=BLUE_SOFT, activeforeground=BLUE_DARK,
                  disabledforeground="#9aa6b5", relief="flat", bd=0, highlightthickness=1,
                  highlightbackground="#bfd0f2", highlightcolor="#bfd0f2",
                  font=_font(9 if small else 10), padx=10 if small else 14, pady=4 if small else 8)
    else:  # link
        kw = dict(bg=CARD_BG, fg=BLUE_DARK, activebackground=CARD_BG, activeforeground=BLUE,
                  relief="flat", bd=0, highlightthickness=0, font=_font(9), padx=2, pady=2)
    w = tk.Button(parent, text=text, command=command, cursor="hand2", **kw)
    if kind == "primary":
        w.bind("<Enter>", lambda e, b=w: b.configure(bg="#1E5BD8") if str(b.cget("state")) != "disabled" else None)
        w.bind("<Leave>", lambda e, b=w: b.configure(bg=BLUE) if str(b.cget("state")) != "disabled" else None)
    elif kind == "danger":
        w.bind("<Enter>", lambda e, b=w: b.configure(bg=BROWN_DARK) if str(b.cget("state")) != "disabled" else None)
        w.bind("<Leave>", lambda e, b=w: b.configure(bg=BROWN) if str(b.cget("state")) != "disabled" else None)
    elif kind == "secondary":
        w.bind("<Enter>", lambda e, b=w: b.configure(bg="#F1F6FF") if str(b.cget("state")) != "disabled" else None)
        w.bind("<Leave>", lambda e, b=w: b.configure(bg="#FFFFFF") if str(b.cget("state")) != "disabled" else None)
    return w


def _draw_round_rect(cv, x1: float, y1: float, x2: float, y2: float, r: float,
                     fill: str, outline: str = "", width: int = 1, tags=()) -> None:
    """在 Canvas 上画圆角矩形（smooth polygon，原生标准库，无第三方依赖）。"""
    r = max(0.0, min(float(r), (x2 - x1) / 2.0, (y2 - y1) / 2.0))
    pts = [
        x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
        x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
        x1, y2, x1, y2 - r, x1, y1 + r, x1, y1,
    ]
    cv.create_polygon(pts, smooth=True, splinesteps=36, fill=fill, outline=outline,
                      width=width, tags=tags)


class RoundedPanel(tk.Canvas):
    """圆角卡片容器：内容放进 ``.inner``，背景由 Canvas 绘制圆角矩形。"""

    def __init__(self, parent, *, fill: str = CARD_BG, outline: str = CARD_BORDER,
                 radius: int = 14, border: int = 1, padx: int = 10, pady: int = 8,
                 bg: Optional[str] = None):
        parent_bg = bg or parent.cget("bg")
        # 初始尺寸必须容纳内边距，否则 inner 起始在 Canvas 可见区域外永远不会触发 <Configure>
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

    def _inner_changed(self, _event=None) -> None:
        need_w = max(2, self.inner.winfo_reqwidth() + 2 * self._px)
        need_h = max(2, self.inner.winfo_reqheight() + 2 * self._py)
        try:
            if int(float(self.cget("height"))) != need_h:
                self.configure(height=need_h)
            if int(float(self.cget("width"))) != need_w:
                self.configure(width=need_w)
        except Exception:
            pass
        self._redraw()

    def _canvas_changed(self, event) -> None:
        try:
            self.itemconfigure(self._win, width=max(1, event.width - 2 * self._px))
        except Exception:
            pass
        self._redraw()

    def _redraw(self) -> None:
        w = self.winfo_width()
        h = self.winfo_height()
        if w <= 2 or h <= 2:
            return
        self.delete("bg")
        _draw_round_rect(self, 1, 1, w - 1, h - 1, self._radius, self._fill, self._outline,
                         self._border, tags="bg")
        self.tag_lower("bg")

    def set_colors(self, fill: Optional[str] = None, outline: Optional[str] = None,
                   border: Optional[int] = None) -> None:
        if fill is not None:
            self._fill = fill
            self.inner.configure(bg=fill)
        if outline is not None:
            self._outline = outline
        if border is not None:
            self._border = border
        self._redraw()


class RoundedButton(tk.Canvas):
    """圆角按钮（兼容常用 configure(text=/command=/state=/font=) 接口）。"""

    def __init__(self, parent, text: str, command, *, kind: str = "primary",
                 height: int = 36, radius: int = 10, font=None, bg: Optional[str] = None):
        parent_bg = bg or parent.cget("bg")
        super().__init__(parent, bg=parent_bg, highlightthickness=0, bd=0, height=height, width=40)
        self._text = text
        self._command = command
        self._kind = kind
        self._state = "normal"
        self._radius = radius
        self._font = font or _font(9, True)
        self._bg = parent_bg
        self._hover = False
        self._sync_width()
        self.configure(cursor="hand2")
        self.bind("<Configure>", lambda _e: self._draw())
        self.bind("<Button-1>", self._on_click)
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)

    def _sync_width(self) -> None:
        try:
            f = _tkfont.Font(root=self, font=self._font)
            tw = f.measure(self._text or "")
        except Exception:
            tw = len(self._text or "") * 12
        try:
            super().configure(width=max(44, tw + 30))
        except Exception:
            pass

    def _palette(self) -> tuple:
        if self._state == "disabled":
            return "#E2E8F0", "#E2E8F0", "#94A3B8"
        if self._kind == "primary":
            c = "#1D4ED8" if self._hover else BLUE
            return c, c, "#FFFFFF"
        if self._kind == "danger":
            c = "#7C2D12" if self._hover else BROWN
            return c, c, "#FFFFFF"
        if self._kind == "dark":
            c = "#2F4673" if self._hover else "#24365A"
            return c, "#3B5A8C", "#DCE8FF"
        return ("#F1F6FF" if self._hover else "#FFFFFF", "#BFD0F2", BLUE_DARK)

    def _draw(self) -> None:
        w = max(1, self.winfo_width())
        h = max(1, self.winfo_height())
        self.delete("all")
        fill, outline, fg = self._palette()
        _draw_round_rect(self, 0, 0, w, h, self._radius, fill, outline, 1)
        self.create_text(w // 2, h // 2, text=self._text, fill=fg, font=self._font,
                         anchor="center")

    def _on_click(self, _event) -> None:
        if self._state != "disabled" and callable(self._command):
            self._command()

    def _on_enter(self, _event) -> None:
        self._hover = True
        if self._state != "disabled":
            self._draw()

    def _on_leave(self, _event) -> None:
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
            except Exception:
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


def _rbtn(parent, text: str, command, kind: str = "primary", *, height: int = 36,
          radius: int = 10, font=None) -> RoundedButton:
    return RoundedButton(parent, text, command, kind=kind, height=height, radius=radius, font=font)


def _card(parent, bg: str = CARD_BG) -> "tk.Frame":
    return tk.Frame(parent, bg=bg, highlightbackground=CARD_BORDER, highlightthickness=1, bd=0)


def _card_body(card_frame, padx: int = 14, pady: int = 12) -> "tk.Frame":
    body = tk.Frame(card_frame, bg=CARD_BG)
    body.pack(fill="both", expand=True, padx=padx, pady=pady)
    return body


def _set_text(widget, text: str) -> None:
    widget.configure(state="normal")
    widget.delete("1.0", "end")
    widget.insert("1.0", text)
    widget.configure(state="disabled")


def _short_path(p: str, limit: int = 72) -> str:
    s = str(p or "")
    if len(s) <= limit:
        return s
    return "…" + s[-(limit - 1):]


def _fmt_size(n) -> str:
    if n is None:
        return "—"
    n = int(n)
    if n >= 1 << 20:
        return f"{n:,} B ({n / (1 << 20):.1f} MiB)"
    if n >= 1024:
        return f"{n:,} B ({n / 1024:.1f} KiB)"
    return f"{n:,} B"


def _scan_report_text(sc) -> str:
    lines = [sc.headline, ""]
    for h in sc.hints:
        lines.append(f"· {h}")
    lines.append("")
    lines.append("SD 卡上的文件：")
    for f in sc.files:
        lines.append(f"  {f.name}  {_fmt_size(f.size)}  {ROLE_LABELS.get(f.role, '文件')}")
    if sc.luts:
        lines.append("")
        lines.append(f"LUTS 文件夹：{len(sc.luts)} 个文件")
    return chr(10).join(lines)


# --------------------------------------------------------------------------- 滚动容器


class ScrollFrame(tk.Frame):
    """带垂直滚动条的页面容器：内容放在 ``inner`` 里。"""

    def __init__(self, parent, bg: str = BG):
        super().__init__(parent, bg=bg)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0)
        self.vbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.vbar.set)
        self.vbar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner = tk.Frame(self.canvas, bg=bg)
        self._win = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", self._on_inner_configure)
        self.canvas.bind("<Configure>", self._on_canvas_configure)

    def _on_inner_configure(self, _event=None) -> None:
        try:
            self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        except Exception:
            pass

    def _on_canvas_configure(self, event) -> None:
        try:
            self.canvas.itemconfigure(self._win, width=max(10, event.width))
        except Exception:
            pass


# --------------------------------------------------------------------------- 启动入口


def launch_gui(log_dir=None, quiet: bool = False) -> int:
    if tk is None:
        print(f"无法启动图形界面：{_TK_IMPORT_ERROR}（请改用命令行子命令，例如 --help）", file=sys.stderr)
        return 1
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    root = tk.Tk()
    app = Gx9ToolApp(root, log_dir=log_dir, quiet=quiet)
    try:
        root.mainloop()
    finally:
        app.shutdown()
    return 0


# --------------------------------------------------------------------------- 主应用


class Gx9ToolApp:
    def __init__(self, root, log_dir=None, quiet: bool = False, session_path=None, auto_refresh: bool = True):
        self.root = root
        self._q: "queue.Queue[tuple]" = queue.Queue()
        self.busy = False
        self.closed = False
        self.auto_refresh = auto_refresh
        self.target: Optional[card.VolumeTarget] = None
        self.volumes: list[winvol.VolumeInfo] = []
        self.last_scan = None
        self.last_asset_report = None
        self.session = guide.GuideSession(session_path)
        self.guide_selected_step = min(int(self.session.state.get("current_step", 1) or 1), 6)
        self.cubes_dir_var = tk.StringVar()
        self.target_status_var = tk.StringVar(
            value="目标卡：尚未选择。请先在上方选择 SD 卡，或点「查找存储卡」。")
        self.pipe: dict = {"mode": None, "step": 0, "completed": [], "master_dir": None}
        saved_pipe = self.session.state.get("pipeline")
        if isinstance(saved_pipe, dict) and saved_pipe.get("mode") in ("update", "install"):
            self.pipe.update({
                "mode": saved_pipe.get("mode"),
                "step": int(saved_pipe.get("step", 0) or 0),
                "completed": [int(x) for x in saved_pipe.get("completed", []) if isinstance(x, (int, str)) and str(x).isdigit()],
                "master_dir": saved_pipe.get("master_dir"),
            })
        self.current_page = "pipeline"
        self.current_scroll: Optional[ScrollFrame] = None
        self.update_subtab = "upgrade"

        self.root.title(f"{APP_NAME} v{VERSION} — NOVA GX9 部署助手")
        self.root.geometry("1240x900")
        self.root.minsize(1080, 780)
        self.root.configure(bg=BG)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        if quiet:
            self.logger = _NullLoggerBridge(sink=self._log_sink)
        else:
            self.logger = ToolLogger(log_dir=Path(log_dir) if log_dir else None, sink=self._log_sink)

        self._build_style()
        self._build_layout()
        self._build_pages()

        self._load_assets_into_vars(self._initial_assets())
        self._refresh_selfcheck_cards_from_vars()
        self.refresh_volumes(initial=True)
        self.refresh_guide_view()
        self._show_page("pipeline")
        self._show_update_subtab("upgrade")

        self._append_log("信息", f"欢迎使用 {APP_NAME} v{VERSION}。点「一键安装」：选分享包文件夹 → 选 SD 卡 → 跟着当前步骤点按钮。")
        self._append_log("信息", "所有写卡都会先让你确认并自动备份，写完会核对，失败会自动还原；相机上的写回和刷机不会自动执行。")
        self._set_status("就绪 · 在「一键安装」里按步骤点击即可")
        self.root.bind_all("<MouseWheel>", self._on_mousewheel)
        self.root.after(120, self._poll_queue)
        self.root.after(180, self._init_sash)
        if self.auto_refresh:
            self.root.after(260, self._startup_async)

    # ------------------------------------------------------------------ 样式与骨架

    def _build_style(self) -> None:
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except Exception:
            pass
        try:
            style.configure("TCombobox", padding=4, fieldbackground="#ffffff", background="#ffffff",
                            bordercolor=CARD_BORDER, arrowcolor=MUTED, foreground=TEXT)
            style.map("TCombobox",
                      fieldbackground=[("readonly", "#ffffff")],
                      foreground=[("readonly", TEXT)],
                      selectbackground=[("readonly", "#ffffff")],
                      selectforeground=[("readonly", TEXT)])
            style.configure("Vertical.TScrollbar", gripcount=0, background="#c7d2e3", troughcolor=BG,
                            bordercolor=BG, lightcolor="#c7d2e3", darkcolor="#c7d2e3", arrowcolor=MUTED)
            style.configure("TProgressbar", troughcolor="#dfe6f0", background=BLUE, bordercolor=BG,
                            lightcolor=BLUE, darkcolor=BLUE)
            style.configure("Pipe.Horizontal.TProgressbar", troughcolor="#24344F", background="#38BDF8",
                            bordercolor="#24344F", lightcolor="#38BDF8", darkcolor="#38BDF8",
                            thickness=7)
        except Exception:
            pass
        try:
            self.root.option_add("*TCombobox*Listbox*Background", "#ffffff")
            self.root.option_add("*TCombobox*Listbox*Foreground", TEXT)
            self.root.option_add("*TCombobox*Listbox*selectBackground", BLUE_SOFT)
            self.root.option_add("*TCombobox*Listbox*selectForeground", TEXT)
        except Exception:
            pass

    def _build_layout(self) -> None:
        # 1) 顶部标题
        header = tk.Frame(self.root, bg=BG)
        header.pack(fill="x", padx=16, pady=(10, 4))
        tcol = tk.Frame(header, bg=BG)
        tcol.pack(side="left")
        _label(tcol, APP_NAME, 21, True, TEXT, BG).pack(anchor="w")
        _label(tcol, f"v{VERSION} · NOVA GX9 部署助手 · DC-GX9 / GX7 Mark III · 官方固件 v1.5",
               9, False, MUTED, BG).pack(anchor="w", pady=(1, 0))

        # 2) 顶部导航按钮
        nav = tk.Frame(self.root, bg=BG)
        nav.pack(fill="x", padx=16, pady=(5, 7))
        self.nav_buttons: dict[str, tk.Button] = {}
        for name, title in (
            ("pipeline", "一键安装"),
            ("update", "高级：更新 SD 卡"),
            ("first", "高级：首次安装"),
            ("recovery", "回滚与恢复"),
            ("help", "使用说明"),
            ("selfcheck", "高级：电脑自检"),
        ):
            b = tk.Button(nav, text=title, command=lambda n=name: self._show_page(n), cursor="hand2",
                          font=_font(9, True), relief="flat", bd=0, highlightthickness=1,
                          highlightbackground=CARD_BORDER, highlightcolor=CARD_BORDER,
                          padx=13, pady=6)
            b.pack(side="left", padx=(0, 6))
            self.nav_buttons[name] = b

        # 3) 目标存储卡行（圆角浅色工具条）
        tf = RoundedPanel(self.root, fill=CARD_BG, outline=CARD_BORDER, radius=12, padx=10, pady=5)
        tf.pack(fill="x", padx=16, pady=(0, 7))
        tfb = tf.inner
        _label(tfb, "🎯 目标 SD 卡", 9, True, BLUE_DARK, CARD_BG).pack(side="left", padx=(0, 10))
        self.card_var = tk.StringVar(value=PLACEHOLDER_CARD)
        self.card_combo = ttk.Combobox(tfb, textvariable=self.card_var, state="readonly", font=_font(9), height=14)
        self.card_combo.pack(side="left", fill="x", expand=True, padx=(0, 8), ipady=2)
        self.card_combo.bind("<<ComboboxSelected>>", self._on_card_selected)
        _rbtn(tfb, "查找存储卡", self.find_cards_clicked, "secondary", height=28, radius=8,
              font=_font(8, True)).pack(side="left")

        # 4) 主内容 + 底部日志（可拖动分隔条）
        self.paned = tk.PanedWindow(self.root, orient="vertical", bg=BG, sashwidth=6, sashrelief="flat",
                                    bd=0, sashpad=0, showhandle=False)
        self.paned.pack(fill="both", expand=True, padx=10, pady=(0, 2))
        self.page_host = tk.Frame(self.paned, bg=BG)
        self.pane_log = self._build_log_panel()
        self.paned.add(self.page_host, stretch="always", minsize=360)
        self.paned.add(self.pane_log, stretch="never", minsize=68, height=85)
        self.paned.forget(self.pane_log)
        self.log_panel_visible = False

        # 5) 底部状态栏 + 进度条
        bar = tk.Frame(self.root, bg=BG)
        bar.pack(fill="x", padx=16, pady=(0, 8))
        self.status_var = tk.StringVar(value="就绪 · 在「一键安装」里按步骤点击即可")
        _label(bar, textvariable=self.status_var, size=9, fg=MUTED, bg=BG).pack(side="left")
        self.progress = ttk.Progressbar(bar, mode="determinate", length=150, maximum=100)
        self.progress.pack(side="right")
        self.log_toggle_btn = _btn(bar, "显示操作日志", self._toggle_log_panel, "secondary", small=True)
        self.log_toggle_btn.pack(side="right", padx=(0, 10))

    def _init_sash(self) -> None:
        if self.closed or not getattr(self, "log_panel_visible", False):
            return
        try:
            h = self.paned.winfo_height()
            if h > 320:
                self.paned.sash_place(0, 0, h - 150)
        except Exception:
            pass

    def _toggle_log_panel(self) -> None:
        try:
            if getattr(self, "log_panel_visible", False):
                self.paned.forget(self.pane_log)
                self.log_panel_visible = False
                self.log_toggle_btn.configure(text="显示操作日志")
            else:
                self.paned.add(self.pane_log, stretch="never", minsize=100, height=150)
                self.log_panel_visible = True
                self.log_toggle_btn.configure(text="收起操作日志")
                self.paned.update_idletasks()
                h = self.paned.winfo_height()
                if h > 320:
                    self.paned.sash_place(0, 0, h - 150)
        except Exception:
            pass

    def _build_log_panel(self) -> "tk.Frame":
        panel = tk.Frame(self.paned, bg=BG)
        top = tk.Frame(panel, bg=BG)
        top.pack(fill="x")
        _label(top, "操作日志", 11, True, TEXT, BG).pack(side="left")
        _label(top, "拖动上方分隔条可调整高度", 9, False, MUTED, BG).pack(side="left", padx=(10, 0), pady=(4, 0))
        for text, cmd in (("复制日志", self._copy_log), ("查看日志", self._view_log_file),
                          ("打开备份", self._open_backup_dir)):
            _btn(top, text, cmd, "secondary", small=True).pack(side="right", padx=(6, 0))
        self.log_status_var = tk.StringVar(
            value="目标存储卡：尚未选择  |  一次只选一张目标存储卡  |  只接受 D:–Z: 可移动磁盘（FAT32/exFAT）")
        _label(panel, textvariable=self.log_status_var, size=9, fg=MUTED, bg=BG).pack(fill="x", pady=(5, 4))
        wrap = tk.Frame(panel, bg=CARD_BORDER)
        wrap.pack(fill="both", expand=True)
        self.log_text = tk.Text(wrap, height=5, bg="#ffffff", fg="#374151", font=_font(9), wrap="word",
                                relief="flat", bd=0, padx=8, pady=6, state="disabled")
        sb = ttk.Scrollbar(wrap, orient="vertical", command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.log_text.pack(side="left", fill="both", expand=True)
        return panel

    def _build_pages(self) -> None:
        builders = (
            ("pipeline", self._build_page_pipeline),
            ("selfcheck", self._build_page_selfcheck),
            ("update", self._build_page_update),
            ("first", self._build_page_first_install),
            ("recovery", self._build_page_recovery),
            ("help", self._build_page_help),
        )
        self.pages: dict[str, ScrollFrame] = {}
        for name, builder in builders:
            sf = ScrollFrame(self.page_host, bg=BG)
            builder(sf.inner)
            self.pages[name] = sf

    # ------------------------------------------------------------------ 通用小部件

    def _make_strip(self, parent, pady=(0, 10)) -> "tk.Frame":
        strip = tk.Frame(parent, bg="#e4ebf6", highlightbackground="#d3ddeb", highlightthickness=1)
        tk.Label(strip, textvariable=self.target_status_var, bg="#e4ebf6", fg="#334155", font=_font(10),
                 anchor="w", justify="left", padx=12, pady=9, wraplength=1060).pack(fill="x")
        strip.pack(fill="x", pady=pady)
        return strip

    def _make_stat_card(self, parent, title: str, value_var: "tk.StringVar", hint: str = "") -> "tk.Frame":
        card = tk.Frame(parent, bg=CARD_BG, highlightbackground=CARD_BORDER, highlightthickness=1)
        body = tk.Frame(card, bg=CARD_BG)
        body.pack(fill="both", expand=True, padx=12, pady=10)
        _label(body, title, 9, True, MUTED, CARD_BG).pack(anchor="w")
        lbl = _label(body, textvariable=value_var, size=10, bold=True, fg=TEXT, bg=CARD_BG, wraplength=225)
        lbl.pack(anchor="w", pady=(4, 2))
        if hint:
            _label(body, hint, 8, False, MUTED, CARD_BG, wraplength=225).pack(anchor="w")
        return card

    def _make_step_card(self, parent, title: str, key: str) -> "tk.Frame":
        card = tk.Frame(parent, bg=SOFT_BG, highlightbackground=SOFT_BORDER, highlightthickness=1)
        body = tk.Frame(card, bg=SOFT_BG)
        body.pack(fill="both", expand=True, padx=10, pady=8)
        _label(body, title, 9, True, TEXT, SOFT_BG, wraplength=150).pack(anchor="w")
        var = tk.StringVar(value="待开始")
        lbl = _label(body, textvariable=var, size=10, bold=True, fg=MUTED, bg=SOFT_BG, wraplength=150)
        lbl.pack(anchor="w", pady=(4, 0))
        self.step_vars[key] = var
        self.step_labels[key] = lbl
        return card

    # ------------------------------------------------------------------ 页面 0：一键安装（流水线）

    def _build_page_pipeline(self, p: "tk.Frame") -> None:
        # 未开始时的准备区（开始后整块隐藏，把空间全部让给流水线）
        self.pipe_setup_frame = tk.Frame(p, bg=BG)
        self.pipe_setup_frame.pack(fill="x")

        # 顶部圆角引导 banner
        hero = RoundedPanel(self.pipe_setup_frame, fill="#EAF2FF", outline="#C9DCFF",
                            radius=14, padx=14, pady=6)
        hero.pack(fill="x", pady=(0, 6))
        hero_body = hero.inner
        hero_left = tk.Frame(hero_body, bg="#EAF2FF")
        hero_left.pack(side="left", fill="x", expand=True)
        _label(hero_left, "一键安装 · 流水线向导", 17, True, "#102A5C", "#EAF2FF").pack(anchor="w")
        _label(hero_left, "先确认分享包文件，再选择相机情况；开始后上方显示 1 → 2 → 3 … 步骤轨道，"
                          "下面只显示当前步骤和大按钮。",
               8, False, "#44608F", "#EAF2FF", wraplength=900).pack(anchor="w", pady=(1, 0))
        hero_pill = RoundedPanel(hero_body, fill="#FFFFFF", outline="#C9DCFF", radius=10,
                                 padx=9, pady=3)
        hero_pill.pack(side="right", padx=(10, 0))
        tk.Label(hero_pill.inner, text="步骤自动保存 · 不会跳步", bg="#FFFFFF", fg=BLUE_DARK,
                 font=_font(8, True)).pack()

        # 准备 1：文件状态
        ac = RoundedPanel(self.pipe_setup_frame, fill=CARD_BG, outline=CARD_BORDER,
                          radius=14, padx=14, pady=7)
        ac.pack(fill="x", pady=(0, 6))
        abody = ac.inner

        head = tk.Frame(abody, bg=CARD_BG)
        head.pack(fill="x")
        _label(head, "① 准备文件 · 分享包自动检查", 11, True, TEXT, CARD_BG).pack(side="left")
        _rbtn(head, "选择分享包文件夹…", self._pipe_choose_share_folder, "primary",
              height=28, radius=8, font=_font(8, True)).pack(side="right")
        _rbtn(head, "修改文件…", self._open_asset_dialog, "secondary",
              height=28, radius=8, font=_font(8, True)).pack(side="right", padx=(0, 6))

        self.pipe_asset_banner = RoundedPanel(abody, fill="#F0FDF4", outline="#BBF7D0",
                                              radius=10, padx=10, pady=4)
        self.pipe_asset_banner.pack(fill="x", pady=(6, 4))
        self.pipe_asset_status_var = tk.StringVar(value="正在检查分享包文件…")
        self.pipe_asset_banner_label = tk.Label(
            self.pipe_asset_banner.inner, textvariable=self.pipe_asset_status_var, bg="#F0FDF4",
            fg=GREEN, font=_font(10, True), anchor="w", justify="left", wraplength=1010)
        self.pipe_asset_banner_label.pack(fill="x")

        chips_row = tk.Frame(abody, bg=CARD_BG)
        chips_row.pack(fill="x", pady=(0, 4))
        self.pipe_chip_vars: dict[str, tk.StringVar] = {}
        self.pipe_chip_labels: dict[str, tk.Label] = {}
        self.pipe_chip_frames: dict[str, tk.Frame] = {}
        for i, (key, title) in enumerate((("runtime", "运行文件"),
                                          ("install", "首次安装文件"),
                                          ("lut", "胶片 LUT"))):
            chips_row.grid_columnconfigure(i, weight=1, uniform="pipechip")
            chip = RoundedPanel(chips_row, fill=SOFT_BG, outline=SOFT_BORDER, radius=10,
                                padx=9, pady=4)
            chip.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 5, 0))
            _label(chip.inner, title, 8, False, MUTED, SOFT_BG).pack(anchor="w")
            sv = tk.StringVar(value="检查中…")
            sl = tk.Label(chip.inner, textvariable=sv, bg=SOFT_BG, fg=MUTED,
                          font=_font(9, True), anchor="w")
            sl.pack(anchor="w")
            self.pipe_chip_vars[key] = sv
            self.pipe_chip_labels[key] = sl
            self.pipe_chip_frames[key] = chip

        bottom_row = tk.Frame(abody, bg=CARD_BG)
        bottom_row.pack(fill="x", pady=(0, 1))
        self.pipe_lut_var = tk.BooleanVar(value=True)
        self.pipe_lut_cb = tk.Checkbutton(
            bottom_row, text="同时安装分享包里的胶片 LUT（可选）", variable=self.pipe_lut_var,
            bg=CARD_BG, activebackground=CARD_BG, selectcolor="#ffffff", highlightthickness=0,
            font=_font(9, True), fg=BLUE_DARK, cursor="hand2")
        self.pipe_lut_cb.pack(side="left")
        _btn(bottom_row, "打开图文教程 / 使用说明", self._open_readme, "link").pack(side="right")
        self.pipe_asset_detail_var = tk.StringVar(
            value="把 exe 放进「gx9nova所需文件分享」文件夹会自动找到全部文件；否则点「选择分享包文件夹…」。")
        _label(abody, textvariable=self.pipe_asset_detail_var, size=8, fg=MUTED, bg=CARD_BG,
               wraplength=1040).pack(anchor="w", pady=(2, 0))

        # 准备 2：选择相机情况（一号按钮 = 全新原厂机首次安装）
        bc = RoundedPanel(self.pipe_setup_frame, fill=CARD_BG, outline=CARD_BORDER,
                          radius=14, padx=14, pady=7)
        bc.pack(fill="x")
        bbody = bc.inner
        sec_head = tk.Frame(bbody, bg=CARD_BG)
        sec_head.pack(fill="x")
        _label(sec_head, "② 选择相机情况 · 从第 1 步开始流水线", 11, True, TEXT, CARD_BG).pack(side="left")
        _label(sec_head, "不确定选哪个？从没装过选左边一号按钮；装过 NOVA / novax9 选右边二号按钮。",
               8, False, MUTED, CARD_BG).pack(side="right")

        route_row = tk.Frame(bbody, bg=CARD_BG)
        route_row.pack(fill="x", pady=(6, 0))
        route_row.grid_columnconfigure(0, weight=1, uniform="piperoute")
        route_row.grid_columnconfigure(1, weight=1, uniform="piperoute")

        def _route_card(parent, accent: str, border: str, border_w: int, icon_text: str,
                        badge_text: str, badge_bg: str, badge_fg: str, title: str, desc: str,
                        flow_text: str, button_text: str, command, kind: str) -> RoundedPanel:
            panel = RoundedPanel(parent, fill=CARD_BG, outline=border, radius=14,
                                 border=border_w, padx=12, pady=7)
            body = panel.inner
            top = tk.Frame(body, bg=CARD_BG)
            top.pack(fill="x")
            ic = tk.Canvas(top, width=30, height=30, bg=CARD_BG, highlightthickness=0, bd=0)
            ic.pack(side="left", padx=(0, 8))
            ic.create_oval(2, 2, 28, 28, fill=accent, outline=accent)
            ic.create_text(15, 15, text=icon_text, fill="#ffffff", font=_font(11, True))
            tcol = tk.Frame(top, bg=CARD_BG)
            tcol.pack(side="left", fill="x", expand=True)
            _label(tcol, title, 12, True, TEXT, CARD_BG).pack(anchor="w")
            tk.Label(tcol, text=badge_text, bg=badge_bg, fg=badge_fg, font=_font(8, True),
                     padx=7, pady=1).pack(anchor="w", pady=(2, 0))
            _label(body, desc, 8, False, MUTED, CARD_BG, wraplength=470).pack(anchor="w", pady=(4, 0))
            flow = RoundedPanel(body, fill=SOFT_BG, outline=SOFT_BORDER, radius=9, padx=8, pady=4)
            flow.pack(fill="x", pady=(4, 6))
            _label(flow.inner, flow_text, 8, False, BLUE_DARK if kind == "primary" else MUTED,
                   SOFT_BG, wraplength=450, justify="left").pack(anchor="w")
            _rbtn(body, button_text, command, kind, height=34, radius=10,
                  font=_font(9, True)).pack(fill="x")
            return panel

        c1 = _route_card(
            route_row, BLUE, BLUE, 2, "1", "推荐 · 一号按钮", "#DBEAFE", BLUE_DARK,
            "全新原厂机 · 首次安装",
            "相机从没装过 NOVA GX9；8 步流水线，约 5–10 分钟（含相机上约 2 分钟刷写）。",
            "01 确认准备　02 导出数据　03 生成解锁　04 相机写回\n"
            "05 写引导固件　06 刷写固件　07 写运行程序　08 冷启动验收",
            "① 全新原厂机：从第 1 步开始（首次安装 · 8 步）",
            lambda: self._pipe_start("install"), "primary")
        c1.grid(row=0, column=0, sticky="nsew", padx=(0, 6))

        c2 = _route_card(
            route_row, "#64748B", CARD_BORDER, 1, "2", "快速 · 二号按钮", "#E2E8F0", "#334155",
            "已装过 NOVA · 只写 SD 卡",
            "相机以前装过 NOVA GX9 / 刷过 novax9；3 步流水线，约 1 分钟，不刷机。",
            "01 确认 SD 卡 → 02 写入运行文件（可选 LUT）→ 03 相机冷启动验收",
            "② 已装过 NOVA：从第 1 步开始（只写 SD 卡 · 3 步）",
            lambda: self._pipe_start("update"), "secondary")
        c2.grid(row=0, column=1, sticky="nsew", padx=(6, 0))

        # 流水线运行区（圆角深色状态头 + 横向步骤轨道 + 圆角当前步骤卡片）
        self.pipe_run_frame = tk.Frame(p, bg=BG)

        run_head = RoundedPanel(self.pipe_run_frame, fill="#15233F", outline="#243A61",
                                radius=16, padx=16, pady=8)
        run_head.pack(fill="x", pady=(0, 8))
        rhb = run_head.inner
        row_h = tk.Frame(rhb, bg="#15233F")
        row_h.pack(fill="x")
        self.pipe_run_title_var = tk.StringVar(value="")
        _label(row_h, textvariable=self.pipe_run_title_var, size=14, bold=True,
               fg="#FFFFFF", bg="#15233F").pack(side="left")
        right_h = tk.Frame(row_h, bg="#15233F")
        right_h.pack(side="right")
        self.pipe_stepper_count_var = tk.StringVar(value="")
        count_pill = RoundedPanel(right_h, fill="#24365A", outline="#35507D", radius=9,
                                  padx=8, pady=2)
        count_pill.pack(side="left", padx=(0, 6))
        tk.Label(count_pill.inner, textvariable=self.pipe_stepper_count_var, bg="#24365A",
                 fg="#BAE6FD", font=_font(8, True)).pack()
        _rbtn(right_h, "重新开始", self._pipe_restart, "dark", height=26, radius=8,
              font=_font(8, True)).pack(side="left")
        self.pipe_run_summary_var = tk.StringVar(value="")
        _label(rhb, textvariable=self.pipe_run_summary_var, size=8, fg="#B8C7E0", bg="#15233F",
               wraplength=1140).pack(anchor="w", pady=(2, 3))
        self.pipe_stepper_canvas = tk.Canvas(rhb, height=92, bg="#15233F", highlightthickness=0, bd=0)
        self.pipe_stepper_canvas.pack(fill="x", pady=(3, 2))
        self.pipe_stepper_canvas.bind("<Configure>", lambda _e: self._pipe_redraw_stepper())
        self.pipe_progress_canvas = tk.Canvas(rhb, height=8, bg="#15233F", highlightthickness=0, bd=0)
        self.pipe_progress_canvas.pack(fill="x", pady=(1, 0))
        self._pipe_progress_pct = 0.0
        self.pipe_progress_canvas.bind("<Configure>", lambda _e: self._pipe_draw_progress())

        right_card = RoundedPanel(self.pipe_run_frame, fill=CARD_BG, outline=BLUE,
                                  radius=16, border=2, padx=18, pady=11)
        right_card.pack(fill="x")
        self.pipe_step_card = right_card
        rb = right_card.inner
        krow = tk.Frame(rb, bg=CARD_BG)
        krow.pack(fill="x")
        self.pipe_kicker_badge = RoundedPanel(krow, fill="#E8F1FF", outline="#D6E6FF",
                                              radius=9, padx=8, pady=3)
        self.pipe_kicker_badge.pack(side="left")
        self.pipe_step_kicker_var = tk.StringVar(value="")
        self.pipe_kicker_label = tk.Label(
            self.pipe_kicker_badge.inner, textvariable=self.pipe_step_kicker_var, bg="#E8F1FF",
            fg=BLUE_DARK, font=_font(9, True))
        self.pipe_kicker_label.pack()
        self.pipe_step_title_var = tk.StringVar(value="")
        _label(rb, textvariable=self.pipe_step_title_var, size=17, bold=True, fg=TEXT,
               bg=CARD_BG, wraplength=1100).pack(anchor="w", pady=(5, 0))
        self.pipe_feedback_var = tk.StringVar(value="")
        self.pipe_feedback_label = _label(rb, textvariable=self.pipe_feedback_var, size=9, bold=True,
                                          fg=GREEN, bg=CARD_BG, wraplength=1100)
        self.pipe_feedback_label.pack(anchor="w", pady=(3, 0))
        body_panel = RoundedPanel(rb, fill="#F7F9FD", outline="#E6ECF5", radius=10,
                                  padx=11, pady=7)
        body_panel.pack(fill="x", pady=(6, 8))
        self.pipe_step_body_var = tk.StringVar(value="")
        self.pipe_step_body = _label(body_panel.inner, textvariable=self.pipe_step_body_var, size=9,
                                     fg=TEXT, bg="#F7F9FD", wraplength=1030, justify="left")
        self.pipe_step_body.pack(anchor="w")
        right_card.bind("<Configure>", lambda e: self.pipe_step_body.configure(
            wraplength=max(300, e.width - 80)), add="+")
        self.pipe_action_btn = _rbtn(rb, "下一步", lambda: None, "primary", height=42,
                                     radius=12, font=_font(10, True))
        self.pipe_action_btn.pack(fill="x")
        self.pipe_secondary_btn = _rbtn(rb, "", lambda: None, "secondary", height=30,
                                        radius=9, font=_font(8, True))
        self.pipe_secondary_btn.pack(anchor="w", pady=(5, 0))
        self.pipe_secondary_btn.pack_forget()
        _label(rb, "写卡前会先显示清单并自动备份到电脑；写完自动核对，失败自动还原。"
                   "相机上的服务菜单写回和刷机由你按提示手动操作，程序不会自动刷写。",
               8, False, MUTED, CARD_BG, wraplength=1100).pack(anchor="w", pady=(5, 0))
        self.pipe_start_frame = self.pipe_setup_frame

    # ------------------------------------------------------------------ 页面 1：电脑端自检

    def _build_page_selfcheck(self, p: "tk.Frame") -> None:
        _label(p, "电脑端自检", 20, True, TEXT, BG).pack(anchor="w", pady=(2, 0))
        _label(p, "先检查程序文件和目标存储卡，再开始写卡。这里只是检查，不会改动任何文件。"
                 "适用于 DC-GX9 / GX7 Mark III，官方固件 v1.5。",
               10, False, MUTED, BG, wraplength=1080).pack(anchor="w", pady=(4, 10))

        self.target_status_var.set("目标卡：尚未选择。请先点击“查找存储卡”，核对盘符、卷标与容量。")
        self._make_strip(p)

        row = tk.Frame(p, bg=BG)
        row.pack(fill="x", pady=(0, 10))
        _btn(row, "开始电脑端自检", self.run_selfcheck, "primary").pack(side="left")
        _btn(row, "修改文件…", self._open_asset_dialog, "secondary").pack(side="left", padx=8)
        _btn(row, "程序自检（不写卡）", self.selftest_flow, "secondary").pack(side="left")

        self.selfcheck_vars: dict[str, tk.StringVar] = {
            "env": tk.StringVar(value="尚未检查"),
            "assets": tk.StringVar(value="未检查"),
            "card": tk.StringVar(value="未选择 SD 卡"),
            "backup": tk.StringVar(value="尚未检查"),
        }
        self.selfcheck_labels: dict[str, tk.Label] = {}
        cards_row = tk.Frame(p, bg=BG)
        cards_row.pack(fill="x", pady=(0, 10))
        for i, (key, title, hint) in enumerate((
            ("env", "程序版本", "当前运行的程序版本"),
            ("assets", "文件检查", "确认程序文件完整"),
            ("card", "目标存储卡", "SD 卡里现在有什么"),
            ("backup", "最近备份", "写卡前自动备份到电脑"),
        )):
            card = self._make_stat_card(cards_row, title, self.selfcheck_vars[key], hint)
            card.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 8, 0))
            cards_row.grid_columnconfigure(i, weight=1, uniform="sc")
            self.selfcheck_labels[key] = card.winfo_children()[0].winfo_children()[1]

        # 资产来源
        ac = _card(p)
        ac.pack(fill="x", pady=(0, 10))
        abody = _card_body(ac, padx=14, pady=12)
        head = tk.Frame(abody, bg=CARD_BG)
        head.pack(fill="x", pady=(0, 6))
        _label(head, "要写入的程序文件（会自动核对）", 10, True, TEXT, CARD_BG).pack(side="left")
        _btn(head, "重新检查", self.verify_assets_clicked, "secondary", small=True).pack(side="right", padx=(6, 0))
        _btn(head, "修改文件…", self._open_asset_dialog, "secondary", small=True).pack(side="right")
        self.assets_dir_var = tk.StringVar()
        self.asset_vars: dict[str, tk.StringVar] = {k: tk.StringVar() for k, _ in ASSET_ROWS}
        self.asset_summary_vars: dict[str, tk.StringVar] = {}
        self.asset_summary_path_vars: dict[str, tk.StringVar] = {}
        self.asset_summary_labels: dict[str, tk.Label] = {}
        for key, title in ASSET_ROWS:
            r = tk.Frame(abody, bg=CARD_BG)
            r.pack(fill="x", pady=2)
            _label(r, title, 9, True, TEXT, CARD_BG, anchor="w", width=24).pack(side="left")
            st_var = tk.StringVar(value="未检查")
            self.asset_summary_vars[key] = st_var
            st_lbl = _label(r, textvariable=st_var, size=9, bold=True, fg=MUTED, bg=CARD_BG, anchor="w", width=36)
            st_lbl.pack(side="left")
            self.asset_summary_labels[key] = st_lbl
            path_var = tk.StringVar(value="")
            self.asset_summary_path_vars[key] = path_var
        self.asset_route_status_var = tk.StringVar(value="更新/只写卡：待检查　·　首次安装：待检查")
        _label(abody, textvariable=self.asset_route_status_var, size=9, bold=True, fg=BLUE_DARK,
               bg=CARD_BG, wraplength=1040).pack(anchor="w", pady=(8, 0))

        # 最近扫描
        sc_card = _card(p)
        sc_card.pack(fill="x", pady=(0, 10))
        sbody = _card_body(sc_card, padx=14, pady=12)
        _label(sbody, "SD 卡检查结果", 10, True, TEXT, CARD_BG).pack(anchor="w")
        self.scan_headline_var = tk.StringVar(value="还没有检查。选好 SD 卡后会自动检查，也可以点“开始电脑端自检”。")
        _label(sbody, textvariable=self.scan_headline_var, size=10, bold=True, fg=BLUE_DARK, bg=CARD_BG,
               wraplength=1040).pack(anchor="w", pady=(4, 6))
        self.scan_detail_text = tk.Text(sbody, height=6, bg=SOFT_BG, fg=TEXT, font=_font(9), wrap="word",
                                        relief="flat", bd=0, padx=8, pady=6, state="disabled")
        self.scan_detail_text.pack(fill="x")

        _label(p, "提示：本程序不会格式化 SD 卡，也不会删除照片或自动刷写相机。"
                  "GX9F.TXT / GX9A.TXT / GX9U.TXT 是你这台相机独有的数据，请勿外传，也不要用别人的备份。",
               9, False, MUTED, BG, wraplength=1080).pack(anchor="w", pady=(2, 12))

    # ------------------------------------------------------------------ 页面 2：运行卡更新

    def _build_page_update(self, p: "tk.Frame") -> None:
        _label(p, "更新 SD 卡", 20, True, TEXT, BG).pack(anchor="w", pady=(2, 0))
        _label(p, "适用于已经安装过 NOVA GX9 的相机（不需要重新刷机）：把新的程序文件写入 SD 卡。"
                  "写入前会先让你看改动清单，自动备份，写完后核对，失败会自动还原。",
               10, False, MUTED, BG, wraplength=1080).pack(anchor="w", pady=(4, 10))
        self._make_strip(p)

        # 次级标签按钮
        tabrow = tk.Frame(p, bg=BG)
        tabrow.pack(fill="x", pady=(0, 6))
        self.update_subtab_buttons: dict[str, tk.Button] = {}
        for name, title in (("upgrade", "更新运行程序"), ("lut", "管理 LUT"), ("cleanup", "清理与恢复")):
            b = tk.Button(tabrow, text=title, command=lambda n=name: self._show_update_subtab(n), cursor="hand2",
                          font=_font(10), relief="flat", bd=0, highlightthickness=0, padx=16, pady=7)
            b.pack(side="left", padx=(0, 4))
            self.update_subtab_buttons[name] = b
        self.update_subtab_host = tk.Frame(p, bg=BG)
        self.update_subtab_host.pack(fill="both", expand=True)
        self.update_subtabs: dict[str, tk.Frame] = {}
        for name, builder in (("upgrade", self._build_update_subtab_upgrade),
                              ("lut", self._build_update_subtab_lut),
                              ("cleanup", self._build_update_subtab_cleanup)):
            f = tk.Frame(self.update_subtab_host, bg=BG)
            builder(f)
            self.update_subtabs[name] = f

    def _build_update_subtab_upgrade(self, sub: "tk.Frame") -> None:
        card = _card(sub)
        card.pack(fill="x", pady=(0, 10))
        body = _card_body(card, padx=16, pady=14)
        self.step_vars: dict[str, tk.StringVar] = {}
        self.step_labels: dict[str, tk.Label] = {}

        _btn(body, "更新 SD 卡（先看改动，再确认写入）", self.upgrade_flow, "primary").pack(fill="x")
        opts = tk.Frame(body, bg=CARD_BG)
        opts.pack(fill="x", pady=(10, 6))
        self.clean_legacy_var = tk.BooleanVar(value=True)
        self.prebaked_luts_var = tk.BooleanVar(value=True)
        for text, var in (("同时清理旧版遗留文件（先备份）", self.clean_legacy_var),
                          ("同时写入已经选好的 LUT 文件夹", self.prebaked_luts_var)):
            tk.Checkbutton(opts, text=text, variable=var, bg=CARD_BG, activebackground=CARD_BG,
                           selectcolor="#ffffff", highlightthickness=0, font=_font(9), fg=TEXT).pack(side="left", padx=(0, 18))

        steps_row = tk.Frame(body, bg=CARD_BG)
        steps_row.pack(fill="x", pady=(6, 10))
        for i, (key, title) in enumerate(UPDATE_STEPS):
            sc = self._make_step_card(steps_row, title, key)
            sc.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 6, 0))
            steps_row.grid_columnconfigure(i, weight=1, uniform="step")

        row2 = tk.Frame(body, bg=CARD_BG)
        row2.pack(fill="x", pady=(0, 8))
        _btn(row2, "只清理旧版遗留文件…", self.clean_legacy_flow, "secondary", small=True).pack(side="left")
        _btn(row2, "恢复到最近一次写卡前…", self.restore_latest_flow, "secondary", small=True).pack(side="left", padx=8)

        _label(body, "写完后：安全弹出 SD 卡，插回相机，拔掉电池等约 30 秒再装回开机。进入取景画面约 1 秒后，"
                     "长按 MENU/SET 半秒以上进入 NOVA GX9；长按 AF/AE 约 0.6 秒打开 LUT 浮窗。",
               9, False, MUTED, CARD_BG, wraplength=1000).pack(anchor="w", pady=(2, 0))
        _label(body, "相机设置（GX9CFG.BIN）、其他 LUT 和卡上的照片都不会被改动。", 9, False, MUTED, CARD_BG).pack(
            anchor="w", pady=(2, 0))

    def _build_update_subtab_lut(self, sub: "tk.Frame") -> None:
        grid = tk.Frame(sub, bg=BG)
        grid.pack(fill="x")
        grid.grid_columnconfigure(0, weight=1, uniform="lutcol")
        grid.grid_columnconfigure(1, weight=1, uniform="lutcol")
        grid.grid_rowconfigure(0, weight=1)
        grid.grid_rowconfigure(1, weight=1)

        # 卡片 1：烘焙
        c1 = _card(grid)
        c1.grid(row=0, column=0, sticky="nsew", padx=(0, 5), pady=(0, 5))
        b1 = _card_body(c1, padx=16, pady=14)
        _label(b1, "添加自定义 LUT（.cube 文件）", 12, True, TEXT, CARD_BG).pack(anchor="w")
        _label(b1, "选择存放 .cube 文件的文件夹。程序会把它们转换成相机能用的 LUT 文件并写入 SD 卡的 LUTS 文件夹"
                   "（最多 64 个）。转换后会先检查，再让你确认写入。",
               9, False, MUTED, CARD_BG, wraplength=470).pack(anchor="w", pady=(6, 10))
        _btn(b1, "选择 .cube 文件夹…", self.lut_flow, "primary").pack(fill="x")
        _label(b1, "如果同一个位置已经有不同的 LUT，程序会先问你，不会直接覆盖。",
               9, False, MUTED, CARD_BG, wraplength=470).pack(anchor="w", pady=(8, 0))

        # 卡片 2：预烘焙 LUTS
        c2 = _card(grid)
        c2.grid(row=0, column=1, sticky="nsew", padx=(5, 0), pady=(0, 5))
        b2 = _card_body(c2, padx=16, pady=14)
        _label(b2, "写入已经转换好的 LUT 文件夹", 12, True, TEXT, CARD_BG).pack(anchor="w")
        _label(b2, "选择一个已经准备好的 LUTS 文件夹（里面有 1.S5L、2.S5L……）。程序会先检查每个文件，再写入 SD 卡；"
                   "已有的相同文件会跳过，不同的会先问你。",
               9, False, MUTED, CARD_BG, wraplength=470).pack(anchor="w", pady=(6, 10))
        _btn(b2, "选择 LUTS 文件夹…", self.write_prebaked_luts_flow, "primary").pack(fill="x")
        _label(b2, "“我的 LUT”列表来自 SD 卡的 LUTS 文件夹；这里用于写入或更新你自己准备好的 LUTS 文件夹。",
               9, False, MUTED, CARD_BG, wraplength=470).pack(anchor="w", pady=(8, 0))

        # 卡片 3：卡上状态
        c3 = _card(grid)
        c3.grid(row=1, column=0, sticky="nsew", padx=(0, 5), pady=(5, 0))
        b3 = _card_body(c3, padx=16, pady=14)
        _label(b3, "SD 卡上的 LUT", 12, True, TEXT, CARD_BG).pack(anchor="w")
        self.lut_count_var = tk.StringVar(value="还没有检查 SD 卡。选好卡后点“电脑端自检”，或点下面的按钮。")
        _label(b3, size=10, fg=MUTED, bg=CARD_BG, wraplength=470, textvariable=self.lut_count_var).pack(anchor="w", pady=(6, 10))
        _btn(b3, "检查 SD 卡", self.scan_current_card, "secondary").pack(anchor="w")

        # 卡片 4：说明
        c4 = _card(grid)
        c4.grid(row=1, column=1, sticky="nsew", padx=(5, 0), pady=(5, 0))
        b4 = _card_body(c4, padx=16, pady=14)
        _label(b4, "使用提示", 12, True, TEXT, CARD_BG).pack(anchor="w")
        for line in (
            "· 相机里的 LUT 都放在 SD 卡的 LUTS 文件夹（1.S5L ~ 64.S5L），最多 64 个，全部是自定义 LUT；新 LUT 会自动找空位。",
            "· 写入或更换 LUT 后，需要拔掉电池约 30 秒再开机才会生效。",
            "· 目前只支持 .cube 文件，不支持 .vlt 文件。",
            "· 写入前会让你确认，写入后自动核对；失败会自动还原。",
        ):
            _label(b4, line, 9, False, MUTED, CARD_BG, wraplength=470).pack(anchor="w", pady=1)

    def _build_update_subtab_cleanup(self, sub: "tk.Frame") -> None:
        grid = tk.Frame(sub, bg=BG)
        grid.pack(fill="x")
        grid.grid_columnconfigure(0, weight=1, uniform="cleancol")
        grid.grid_columnconfigure(1, weight=1, uniform="cleancol")

        c1 = _card(grid)
        c1.grid(row=0, column=0, sticky="nsew", padx=(0, 5), pady=(0, 5))
        b1 = _card_body(c1, padx=16, pady=14)
        _label(b1, "清理旧版遗留文件", 12, True, TEXT, CARD_BG).pack(anchor="w")
        _label(b1, "升级时会清理旧版程序留下的文件，清理前会先备份。相机设置（GX9CFG.BIN）和 LUT 不会受影响。",
               9, False, MUTED, CARD_BG, wraplength=470).pack(anchor="w", pady=(6, 10))
        _btn(b1, "查看并清理旧版遗留文件…", self.clean_legacy_flow, "primary").pack(fill="x")

        c2 = _card(grid)
        c2.grid(row=0, column=1, sticky="nsew", padx=(5, 0), pady=(0, 5))
        b2 = _card_body(c2, padx=16, pady=14)
        _label(b2, "恢复最近一次写卡前", 12, True, TEXT, CARD_BG).pack(anchor="w")
        _label(b2, "如果写卡后相机不正常，可以把 SD 卡恢复到上一次写卡之前。程序会先备份当前内容，再还原并核对。",
               9, False, MUTED, CARD_BG, wraplength=470).pack(anchor="w", pady=(6, 10))
        _btn(b2, "恢复到最近一次写卡前…", self.restore_latest_flow, "primary").pack(fill="x")

        c3 = _card(grid)
        c3.grid(row=1, column=0, sticky="nsew", padx=(0, 5), pady=(5, 0))
        b3 = _card_body(c3, padx=16, pady=14)
        _label(b3, "备份和日志在哪里", 12, True, TEXT, CARD_BG).pack(anchor="w")
        _label(b3, f"自动备份：{default_backup_root()}\n运行日志：{getattr(self.logger, 'path', '—')}",
               9, False, MUTED, CARD_BG, wraplength=470, justify="left").pack(anchor="w", pady=(6, 10))
        r = tk.Frame(b3, bg=CARD_BG)
        r.pack(anchor="w")
        _btn(r, "打开备份文件夹", self._open_backup_dir, "secondary", small=True).pack(side="left")
        _btn(r, "查看日志", self._view_log_file, "secondary", small=True).pack(side="left", padx=8)

        c4 = _card(grid)
        c4.grid(row=1, column=1, sticky="nsew", padx=(5, 0), pady=(5, 0))
        b4 = _card_body(c4, padx=16, pady=14)
        _label(b4, "小提示", 12, True, TEXT, CARD_BG).pack(anchor="w")
        for line in (
            "· 只能写入可移动磁盘（SD 卡、U 盘或读卡器），固定硬盘不会被写入。",
            "· 写入过程中不要拔卡或断电；写完先安全弹出，再插回相机。",
            "· 写入失败会自动还原到写入前的状态。",

        ):
            _label(b4, line, 9, False, MUTED, CARD_BG, wraplength=470).pack(anchor="w", pady=1)

    # ------------------------------------------------------------------ 页面 3：首次安装准备

    def _build_page_first_install(self, p: "tk.Frame") -> None:
        _label(p, "首次安装准备", 20, True, TEXT, BG).pack(anchor="w", pady=(2, 0))
        _label(p, "仅用于从未安装过 NOVA GX9 的相机（原厂固件 v1.5）。请按 01 到 06 的顺序操作："
                  "程序会帮你准备文件并写入 SD 卡；需要进相机菜单和刷写固件的步骤，必须由你在相机上手动完成。"
                  "GX9F.TXT / GX9A.TXT / GX9U.TXT 是你这台相机独有的数据，不要外传。",
               10, False, MUTED, BG, wraplength=1080).pack(anchor="w", pady=(4, 10))
        self._make_strip(p)

        self.master_dir_var = tk.StringVar(value="相机原始数据备份：尚未备份（第 02 步会自动备份）")
        mdrow = tk.Frame(p, bg=BG)
        mdrow.pack(fill="x", pady=(0, 8))
        _label(mdrow, textvariable=self.master_dir_var, size=9, fg=MUTED, bg=BG, anchor="w").pack(side="left")
        _btn(mdrow, "重新开始向导", self._guide_reset, "secondary", small=True).pack(side="right")

        grid = tk.Frame(p, bg=BG)
        grid.pack(fill="x", pady=(0, 10))
        for c in range(3):
            grid.grid_columnconfigure(c, weight=1, uniform="guidecol", minsize=300)
        self.guide_cards: dict[int, dict] = {}
        buttons_spec = {
            1: [("我已确认，标记完成", lambda: self._guide_mark(1, "用户确认：型号、固件 Ver.1.5、电量充足"), "primary")],
            2: [("备份这三个文件到电脑…", self.guide_step2_flow, "primary")],
            3: [("生成解锁文件并写入 SD 卡…", self.guide_step3_flow, "primary")],
            4: [("已写回相机 → 清理 SD 卡…", self.guide_step4_flow, "danger")],
            5: [("写入引导固件到 SD 卡…", self.guide_step5_write_flow, "primary"),
                ("已刷写完成 → 删除固件文件…", self.guide_step5_done_flow, "secondary")],
            6: [("预览并写入运行程序…", self.guide_step6_flow, "primary")],
        }
        for idx, step in enumerate(guide.FIRST_INSTALL_STEPS):
            sid = step["id"]
            r, c = divmod(idx, 3)
            cf = _card(grid)
            cf.grid(row=r, column=c, sticky="nsew", padx=(0 if c == 0 else 6, 6 if c < 2 else 0),
                     pady=(0 if r == 0 else 6, 6 if r == 0 else 0))
            body = _card_body(cf, padx=14, pady=12)
            head = tk.Frame(body, bg=CARD_BG)
            head.pack(fill="x")
            _label(head, f"{sid:02d}", 14, True, BLUE, CARD_BG).pack(side="left")
            _label(head, GUIDE_SHORT_TITLES.get(sid, step["title"]), 11, True, TEXT, CARD_BG,
                   wraplength=220).pack(side="left", padx=(8, 0))
            status_var = tk.StringVar(value="待开始")
            status_lbl = _label(head, textvariable=status_var, size=9, bold=True, fg=MUTED, bg=CARD_BG)
            status_lbl.pack(side="right")
            _label(body, GUIDE_DESCS.get(sid, step.get("tool", "")), 9, False, MUTED, CARD_BG,
                   wraplength=330).pack(anchor="w", pady=(8, 10))
            step_buttons = []
            for text, cmd, kind in buttons_spec.get(sid, []):
                b = _btn(body, text, cmd, kind, small=len(buttons_spec.get(sid, [])) > 1)
                b.pack(fill="x", pady=(0, 5))
                step_buttons.append(b)
            _btn(body, "查看详细步骤", lambda s=sid: self._select_guide_step(s), "link").pack(anchor="w", pady=(2, 0))
            self.guide_cards[sid] = {"frame": cf, "status_var": status_var, "status_label": status_lbl,
                                     "buttons": step_buttons}

        # 当前步骤完整指引
        dc = _card(p)
        dc.pack(fill="x", pady=(0, 10))
        dbody = _card_body(dc, padx=16, pady=14)
        self.guide_detail_title_var = tk.StringVar(value="详细步骤")
        _label(dbody, size=12, bold=True, fg=TEXT, bg=CARD_BG, textvariable=self.guide_detail_title_var).pack(anchor="w")
        self.guide_detail_text = tk.Text(dbody, height=8, bg=SOFT_BG, fg=TEXT, font=_font(9), wrap="word",
                                         relief="flat", bd=0, padx=10, pady=8, state="disabled")
        self.guide_detail_text.pack(fill="x", pady=(8, 0))
        _label(p, "注意：第 04 步写回和第 05 步刷写固件必须由你在相机上手动完成，程序不会自动刷写。"
                  "刷写过程中不要断电、拔卡或按键。",
               9, False, AMBER, BG, wraplength=1080).pack(anchor="w", pady=(2, 12))

    # ------------------------------------------------------------------ 页面 4：回滚与恢复

    def _build_page_recovery(self, p: "tk.Frame") -> None:
        _label(p, "回滚与恢复", 20, True, TEXT, BG).pack(anchor="w", pady=(2, 0))
        _label(p, "想停用 NOVA、还原 SD 卡，或彻底恢复原厂，可按下面的 A / B / C 来选。"
                  "相机菜单里的写回和固件刷写需要你自己操作，程序只帮你准备文件和检查。",
               10, False, MUTED, BG, wraplength=1080).pack(anchor="w", pady=(4, 10))
        self._make_strip(p)

        grid = tk.Frame(p, bg=BG)
        grid.pack(fill="x", pady=(0, 10))
        for c in range(3):
            grid.grid_columnconfigure(c, weight=1, uniform="recocol", minsize=300)

        cA = _card(grid); cA.grid(row=0, column=0, sticky="nsew", padx=(0, 6), pady=0)
        bA = _card_body(cA, padx=14, pady=12)
        _label(bA, "A · 临时停用（不写卡）", 12, True, TEXT, CARD_BG).pack(anchor="w")
        _label(bA, "拔掉 SD 卡，或者开机时按住 DISP 约 1 秒，相机就会像原厂一样启动。"
                   "也可以删除或改名 SD 卡上的 GX9LDR.BIN（先备份）。", 9, False, MUTED, CARD_BG, wraplength=310).pack(anchor="w", pady=(6, 0))

        cB = _card(grid); cB.grid(row=0, column=1, sticky="nsew", padx=3, pady=0)
        bB = _card_body(cB, padx=14, pady=12)
        _label(bB, "B · 还原 SD 卡", 12, True, TEXT, CARD_BG).pack(anchor="w")
        _label(bB, "用电脑里的自动备份，把 SD 卡恢复到上一次写卡之前。"
                   "程序会先核对备份和 SD 卡，防止还原错卡；还原前也会备份当前内容。", 9, False, MUTED, CARD_BG, wraplength=310).pack(anchor="w", pady=(6, 10))
        _btn(bB, "恢复到最近一次写卡前…", self.restore_latest_flow, "primary").pack(fill="x")

        cC = _card(grid); cC.grid(row=0, column=2, sticky="nsew", padx=(6, 0), pady=0)
        bC = _card_body(cC, padx=14, pady=12)
        _label(bC, "C · 彻底恢复原厂", 12, True, TEXT, CARD_BG).pack(anchor="w")
        _label(bC, "先把你自己备份的相机原始数据写回 SD 卡，在相机服务菜单选 ROM BACKUP → SDALL→DSC(FORCE) 写回；"
                   "然后刷回松下官方 v1.5 固件。注意：不要使用别人的备份文件。", 9, False, MUTED, CARD_BG, wraplength=310).pack(anchor="w", pady=(6, 10))
        _btn(bC, "准备相机原始数据写回文件…", self.recovery_trio_flow, "primary", small=True).pack(fill="x", pady=(0, 5))
        _btn(bC, "准备官方 v1.5 固件…", self.recovery_official_flow, "secondary", small=True).pack(fill="x")

        gc = _card(p)
        gc.pack(fill="x", pady=(0, 10))
        gb = _card_body(gc, padx=16, pady=14)
        _label(gb, "详细说明", 12, True, TEXT, CARD_BG).pack(anchor="w")
        gt = tk.Text(gb, height=12, bg=SOFT_BG, fg=TEXT, font=_font(9), wrap="word", relief="flat", bd=0,
                     padx=10, pady=8)
        gt.insert("1.0", guide.ROLLBACK_GUIDE)
        gt.configure(state="disabled")
        gt.pack(fill="x", pady=(8, 0))
        _label(p, "更详细的说明见 docs/operations/recovery.md（相机异常时按里面的顺序操作）。",
               9, False, MUTED, BG, wraplength=1080).pack(anchor="w", pady=(2, 12))

    # ------------------------------------------------------------------ 页面 5：使用说明

    def _build_page_help(self, p: "tk.Frame") -> None:
        _label(p, "使用说明", 20, True, TEXT, BG).pack(anchor="w", pady=(2, 0))
        _label(p, f"gx9工具 v{VERSION} · 适用于 DC-GX9 / GX7 Mark III（官方固件 v1.5）。"
                  "把 NOVA GX9 的文件写入 SD 卡、首次安装、LUT 和恢复原厂都在这一个程序里完成。",
               10, False, MUTED, BG, wraplength=1080).pack(anchor="w", pady=(4, 10))

        grid = tk.Frame(p, bg=BG)
        grid.pack(fill="x", pady=(0, 10))
        grid.grid_columnconfigure(0, weight=1, uniform="helpcol")
        grid.grid_columnconfigure(1, weight=1, uniform="helpcol")

        cards = [
            ("使用前注意", [
                "· 仅适用于 DC-GX9 / GX7 Mark III，官方固件 v1.5；不要用在别的相机上。",
                "· 程序只会向可移动 SD 卡写入需要的文件，不会格式化 SD 卡，也不会删除照片。",
                "· 不会自动刷写相机或改写相机里的数据；需要进相机菜单的操作都会提示你手动完成。",
                "· GX9F.TXT / GX9A.TXT / GX9U.TXT 是你这台相机独有的数据，不要外传，也不要用别人的备份。",
            ]),
            ("一键安装（推荐，日常只用这一页）", [
                "1) 把 exe 放进「gx9nova所需文件分享」文件夹，或打开后点「选择分享包文件夹…」自动导入。",
                "2) 把 SD 卡插进读卡器连电脑，在顶部「目标存储卡」选中它。",
                "3) 按你的相机情况点开始：装过 NOVA 就选「只写 SD 卡」；全新原厂机选「首次安装」。",
                "4) 之后只看页面上的「当前步骤」，照着文字提示操作相机，每个自动步骤只需点一个大按钮。",
                "5) 写卡前会显示清单让你点确认并自动备份；写完自动核对，失败自动还原。",
            ]),
            ("首次安装（8 步流水线）", [
                "01 确认相机是 DC-GX9 / GX7 Mark III、固件 Ver 1.5、电池满电、卡已格式化；",
                "02 相机服务菜单 ROM BACKUP → DSC→SD 导出数据，回电脑点按钮备份；",
                "03 点按钮自动生成解锁版 GX9F.TXT 并写入 SD 卡三件套；",
                "04 相机服务菜单 ROM BACKUP → SDALL→DSC(FORCE) 写回，回电脑点按钮清理三件套；",
                "05 点按钮把修改版引导固件写入 SD 卡；",
                "06 相机上按住回放键 ▶ 开机确认 Ver. 1.6 更新（约 2 分钟），回电脑点按钮删除固件；",
                "07 点按钮把运行程序（以及可选的分享包 LUT）写入 SD 卡；",
                "08 拔电池约 30 秒冷启动，长按 MENU/SET / AF/AE 验收。",
            ]),
            ("需要还原时", [
                "· 想暂时不用：拔掉 SD 卡，或者开机时按住 DISP 约 1 秒。",
                "· 想还原 SD 卡：到“回滚与恢复”点“恢复到最近一次写卡前…”。",
                "· 想彻底恢复原厂：准备你备份的相机原始数据，在相机服务菜单里写回，然后刷回官方 v1.5 固件。",
                "· 相机黑屏或反复重启：拔掉电池至少 2 分钟，再按 docs/operations/recovery.md 的步骤处理。",
            ]),
            ("备份和日志", [
                "· 每次写卡前，程序会自动把 SD 卡上将被替换的文件备份到电脑，可以在“更新 SD 卡 → 清理与恢复”里打开。",
                "· 运行日志会自动保存，遇到问题时可以点底部“查看日志”或“复制日志”发给维护者。",
                "· 日志不会记录你的相机校准数据或文件内容。",
            ]),
            ("没有进入 NOVA GX9？", [
                "· 确认文件放在 SD 卡最外层（不要在文件夹里）。",
                "· 确认已经清理旧版遗留文件（“清理与恢复”里可以一键清理）。",
                "· 确认是拔掉电池约 30 秒后重新开机，而不是只关机再开机。",
                "· 确认 SD 卡上有 GX9LDR.BIN 和 NOVAUI.BIN，旧版本还需要 NOVALUTS.BIN。",
                "· 仍无法解决时，把日志和 SD 卡文件列表发给维护者。",
            ]),
            ("关于程序", [
                f"· 当前版本 v{VERSION}，{'单文件版' if getattr(sys, 'frozen', False) else '源码版'}。",
                "· 也可以使用命令行完成同样的操作：运行 gx9_tool.py --help 查看说明。",
                "· 程序不会把固件、LUT 等文件打包在里面，这些文件需要你自己准备。",
            ]),
        ]
        for i, (title, lines) in enumerate(cards):
            r, c = divmod(i, 2)
            cf = _card(grid)
            cf.grid(row=r, column=c, sticky="nsew", padx=(0 if c == 0 else 5, 5 if c == 0 else 0), pady=(0, 10))
            body = _card_body(cf, padx=16, pady=14)
            _label(body, title, 12, True, TEXT, CARD_BG).pack(anchor="w")
            for line in lines:
                _label(body, line, 9, False, MUTED, CARD_BG, wraplength=490).pack(anchor="w", pady=2)

        row = tk.Frame(p, bg=BG)
        row.pack(fill="x", pady=(0, 12))
        _btn(row, "打开图文教程 / 使用说明", self._open_readme, "secondary").pack(side="left")
        _btn(row, "程序自检（不写卡）", self.selftest_flow, "secondary").pack(side="left", padx=8)

    # ------------------------------------------------------------------ 页面/子标签切换

    def _show_page(self, name: str) -> None:
        if name not in self.pages:
            return
        for key, sf in self.pages.items():
            if key == name:
                sf.pack(fill="both", expand=True)
            else:
                sf.pack_forget()
        self.current_page = name
        self.current_scroll = self.pages[name]
        for key, btn in self.nav_buttons.items():
            if key == name:
                btn.configure(bg=BLUE, fg="#ffffff", activebackground=BLUE_DARK, activeforeground="#ffffff")
            else:
                btn.configure(bg="#FFFFFF", fg="#51617A", activebackground=BLUE_SOFT, activeforeground=BLUE_DARK,
                              highlightbackground=CARD_BORDER)
        if name == "pipeline" and hasattr(self, "pipe_run_frame"):
            self._pipe_render()
            self._pipe_update_pipeline_asset_ui()

    def _show_update_subtab(self, name: str) -> None:
        if name not in getattr(self, "update_subtabs", {}):
            return
        for key, f in self.update_subtabs.items():
            if key == name:
                f.pack(fill="both", expand=True)
            else:
                f.pack_forget()
        self.update_subtab = name
        for key, btn in self.update_subtab_buttons.items():
            if key == name:
                btn.configure(bg="#ffffff", fg=BLUE_DARK, font=_font(10, True))
            else:
                btn.configure(bg="#e2e9f4", fg=TEXT, font=_font(10))

    def _on_mousewheel(self, event) -> None:
        sf = self.current_scroll
        if sf is None or self.busy:
            return
        try:
            w = self.root.winfo_containing(event.x_root, event.y_root)
        except Exception:
            return
        inside = False
        while w is not None:
            if w is sf.inner or w is sf.canvas:
                inside = True
                break
            w = getattr(w, "master", None)
        if not inside:
            return
        try:
            steps = -1 if event.delta > 0 else 1
            sf.canvas.yview_scroll(steps, "units")
        except Exception:
            pass

    # ------------------------------------------------------------------ 日志、队列、后台

    def _log_sink(self, level: str, line: str) -> None:
        self._q.put(("log", (level, line)))

    def _poll_queue(self) -> None:
        if self.closed:
            return
        try:
            for _ in range(300):
                try:
                    kind, payload = self._q.get_nowait()
                except queue.Empty:
                    break
                if kind == "log":
                    level, line = payload
                    self._append_log(level, line)
                elif kind == "call":
                    fn, arg = payload
                    try:
                        fn(arg)
                    except Exception:
                        traceback.print_exc()
                elif kind == "error":
                    self.busy = False
                    self._progress_stop()
                    self._set_status("出错")
                    messagebox.showerror("出错了", str(payload), parent=self.root)
        finally:
            if not self.closed:
                try:
                    self.root.after(120, self._poll_queue)
                except Exception:
                    pass

    def _append_log(self, level: str, line: str) -> None:
        try:
            self.log_text.configure(state="normal")
            self.log_text.insert("end", f"[{level}] {line}\n")
            if int(self.log_text.index("end-1c").split(".")[0]) > 3000:
                self.log_text.delete("1.0", "500.0")
            self.log_text.see("end")
            self.log_text.configure(state="disabled")
        except Exception:
            pass

    def _copy_log(self) -> None:
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(self.log_text.get("1.0", "end-1c"))
            self._set_status("日志已复制到剪贴板")
        except Exception as exc:
            messagebox.showerror("复制失败", str(exc), parent=self.root)

    def _view_log_file(self) -> None:
        p = getattr(self.logger, "path", None)
        try:
            if p and Path(str(p)).is_file():
                if hasattr(os, "startfile"):
                    os.startfile(str(p))  # type: ignore[attr-defined]
                else:
                    self._set_status(f"日志文件：{p}")
            else:
                messagebox.showinfo("日志文件", f"当前没有日志文件。\n{p or '（当前没有写日志文件）'}", parent=self.root)
        except Exception as exc:
            messagebox.showerror("打开日志失败", str(exc), parent=self.root)

    def _open_readme(self) -> None:
        cands = [
            service.REPO_ROOT / "gx9-tool" / "README.md",
            service.REPO_ROOT / "图文部署教程.html",
            Path(__file__).resolve().parent.parent / "README.md",
        ]
        if getattr(sys, "frozen", False):
            exe_dir = Path(sys.executable).resolve().parent
            cands = [exe_dir / "图文部署教程.html", exe_dir / "使用说明.txt",
                     exe_dir / "README.md", *cands]
            for par in list(exe_dir.parents)[:3]:
                cands.extend([par / "图文部署教程.html", par / "gx9-tool" / "README.md"])
        p = next((Path(c) for c in cands if Path(c).is_file()), None)
        try:
            if p is not None and hasattr(os, "startfile"):
                os.startfile(str(p))  # type: ignore[attr-defined]
            elif p is not None:
                self._set_status(f"使用说明：{p}")
            else:
                messagebox.showinfo("使用说明", "未找到说明文档；请查看分享包里的「使用说明.txt」或「图文部署教程.html」。",
                                    parent=self.root)
        except Exception as exc:
            messagebox.showerror("打开失败", str(exc), parent=self.root)

    def _set_status(self, msg: str) -> None:
        try:
            self.status_var.set(str(msg)[:260])
        except Exception:
            pass

    def _progress_start(self) -> None:
        try:
            self.progress.configure(mode="indeterminate")
            self.progress.start(12)
        except Exception:
            pass

    def _progress_stop(self) -> None:
        try:
            self.progress.stop()
            self.progress.configure(mode="determinate", value=0)
        except Exception:
            pass

    def run_bg(self, desc: str, fn: Callable[[], object], on_ok: Callable[[object], None],
               on_err: Optional[Callable[[Exception], None]] = None) -> None:
        if self.busy:
            messagebox.showinfo("请稍候", "上一个操作还在进行中，请等待完成。", parent=self.root)
            return
        self.busy = True
        self._progress_start()
        self._set_status(f"正在{desc}…")

        def worker():
            try:
                res = fn()
            except Exception as exc:  # noqa: BLE001 —— 交回主线程展示
                def handle_err(exc=exc):
                    self.busy = False
                    self._progress_stop()
                    if on_err is not None:
                        try:
                            on_err(exc)
                        except Exception:
                            traceback.print_exc()
                            messagebox.showerror("出错了", str(exc), parent=self.root)
                    else:
                        self._set_status("操作失败")
                        messagebox.showerror("操作失败", str(exc), parent=self.root)
                self._q.put(("call", (handle_err, None)))
                return

            def handle_ok(res=res):
                self.busy = False
                self._progress_stop()
                try:
                    on_ok(res)
                except Exception:
                    traceback.print_exc()
                    messagebox.showerror("界面更新出错", traceback.format_exc(limit=4), parent=self.root)
            self._q.put(("call", (handle_ok, None)))

        threading.Thread(target=worker, daemon=True).start()

    def _cancel_after(self) -> None:
        """取消所有挂起的 after 任务（避免窗口销毁后 Tcl 报 invalid command name）。"""
        try:
            pending = self.root.tk.call("after", "info")
            if isinstance(pending, str):
                pending = pending.split()
            for aid in pending:
                try:
                    self.root.after_cancel(str(aid))
                except Exception:
                    pass
        except Exception:
            pass

    def _on_close(self) -> None:
        if self.busy:
            if not messagebox.askyesno("操作进行中", "仍有操作在进行，确定退出吗？（写卡中途请勿退出）", parent=self.root):
                return
        self._on_close_now()

    def _on_close_now(self) -> None:
        self.closed = True
        self._cancel_after()
        try:
            self.root.unbind_all("<MouseWheel>")
        except Exception:
            pass
        try:
            self.root.destroy()
        except Exception:
            pass

    def shutdown(self) -> None:
        self.closed = True
        self._cancel_after()
        try:
            self.logger.close()
        except Exception:
            pass

    # ------------------------------------------------------------------ 确认框与结果展示

    def _confirm_write_dialog(self, title: str, lines: list[str], *,
                              checkbox_text: str = "我已核对上面的 SD 卡和文件清单",
                              ok_text: str = "确认") -> bool:
        """危险操作确认框：必须勾选 + 输入确认词 GX9。"""
        dlg = tk.Toplevel(self.root)
        dlg.title(title)
        dlg.configure(bg=BG)
        dlg.transient(self.root)
        dlg.grab_set()
        dlg.resizable(True, True)
        frm = tk.Frame(dlg, bg=BG)
        frm.pack(fill="both", expand=True, padx=16, pady=14)
        _label(frm, title, 13, True, TEXT, BG).pack(anchor="w", pady=(0, 8))
        txt = tk.Text(frm, height=min(20, max(7, len(lines) + 2)), width=96, wrap="word", bg="#ffffff", fg=TEXT,
                      font=_font(9), relief="solid", bd=1, padx=10, pady=8)
        txt.pack(fill="both", expand=True)
        txt.insert("1.0", "\n".join(lines))
        txt.configure(state="disabled")
        chk_var = tk.BooleanVar(value=False)
        tk.Checkbutton(frm, text=checkbox_text, variable=chk_var, bg=BG, activebackground=BG,
                       selectcolor="#ffffff", highlightthickness=0, font=_font(9), fg=TEXT).pack(anchor="w", pady=(10, 4))
        row = tk.Frame(frm, bg=BG)
        row.pack(fill="x", pady=(2, 8))
        _label(row, "请输入确认词 GX9：", 10, True, TEXT, BG).pack(side="left")
        ent_var = tk.StringVar()
        ent = tk.Entry(row, textvariable=ent_var, width=14, font=_font(11), relief="solid", bd=1)
        ent.pack(side="left", padx=8)
        ent.focus_set()
        result = {"ok": False}

        def on_ok():
            if not chk_var.get():
                messagebox.showwarning("尚未确认", f"请先勾选“{checkbox_text}”。", parent=dlg)
                return
            if ent_var.get().strip().upper() != "GX9":
                messagebox.showwarning("确认词不正确", "请输入 GX9（大写）以确认。", parent=dlg)
                return
            result["ok"] = True
            dlg.destroy()

        btns = tk.Frame(frm, bg=BG)
        btns.pack(fill="x")
        _btn(btns, "取消", dlg.destroy, "secondary").pack(side="right")
        _btn(btns, ok_text, on_ok, "primary").pack(side="right", padx=8)
        dlg.bind("<Return>", lambda _e: on_ok())
        dlg.bind("<Escape>", lambda _e: dlg.destroy())
        self.root.wait_window(dlg)
        return result["ok"]

    def _show_result(self, title: str, res: card.TransactionResult, extra: str = "") -> None:
        lines = [res.message]
        if res.backup_dir:
            lines.append(f"电脑端备份：{res.backup_dir}")
        if res.rollback_errors:
            lines.append("回滚问题：\n  " + "\n  ".join(res.rollback_errors))
        if extra:
            lines.append("")
            lines.append(extra)
        msg = "\n".join(lines)
        if res.ok:
            messagebox.showinfo(title, msg, parent=self.root)
        elif res.rolled_back or res.card_untouched:
            messagebox.showwarning(title, msg, parent=self.root)
        else:
            messagebox.showerror(title, msg, parent=self.root)

    # ------------------------------------------------------------------ 目标卡与扫描

    def _set_target_status(self, v: Optional[winvol.VolumeInfo], invalid: bool = False) -> None:
        if v is None:
            self.target_status_var.set("目标卡：尚未选择。请先点击“查找存储卡”，核对盘符、卷标与容量。")
            self.log_status_var.set("目标存储卡：尚未选择  |  一次只选一张目标存储卡  |  只接受 D:–Z: 可移动磁盘（FAT32/exFAT）")
        elif invalid:
            self.target_status_var.set(
                f"目标卡：{v.drive} 不可写（{v.fs_type or '未知文件系统'}）。只接受 FAT32/exFAT 的可移动磁盘（D:–Z:）。")
            self.log_status_var.set(f"目标存储卡：{v.drive} 不可写（{v.fs_type or '未知'}）")
        else:
            self.target_status_var.set(
                f"目标卡：{v.drive}（卷标 {v.label or '(无)'}，{v.fs_type}，剩余 {_fmt_size(v.free_bytes)}）。写卡前会再次核对卷身份。")
            self.log_status_var.set(
                f"目标存储卡：{v.drive} · 卷标 {v.label or '(无)'} · {v.fs_type} · 剩余 {_fmt_size(v.free_bytes)} · 序列号 {v.serial_text}")

    def refresh_volumes(self, initial: bool = False, auto_select: bool = False) -> None:
        try:
            vols = winvol.list_removable_drives()
        except Exception as exc:
            vols = []
            self.logger.warn(f"枚举可移动磁盘失败：{exc}")
        prev_drive = self.target.info.drive if self.target is not None else None
        self.volumes = vols
        labels = [PLACEHOLDER_CARD]
        for v in vols:
            mark = "" if v.fs_supported else "   [文件系统不支持，仅 FAT32/exFAT 可写]"
            labels.append(f"{v.drive}   {v.label or '(无卷标)'}   {v.fs_type or '?'}   "
                          f"剩余 {_fmt_size(v.free_bytes)} / {_fmt_size(v.total_bytes)}   序列号 {v.serial_text}{mark}")
        self.card_combo["values"] = labels
        idx = 0
        if prev_drive:
            for i, v in enumerate(vols, start=1):
                if v.drive.upper() == prev_drive.upper():
                    idx = i
                    break
        if auto_select and idx == 0:
            for i, v in enumerate(vols, start=1):
                if v.is_removable and v.fs_supported:
                    idx = i
                    break
        self.card_combo.current(idx)
        self._on_card_selected(silent=not auto_select)
        if auto_select and not vols:
            messagebox.showinfo("查找存储卡",
                                "未发现可移动磁盘（D:–Z:）。\n请插好读卡器或换一个 USB 口后再点“查找存储卡”。"
                                "只接受 FAT32/exFAT 的可移动盘。", parent=self.root)

    def find_cards_clicked(self) -> None:
        self.refresh_volumes(auto_select=True)
        if self.target is not None:
            self._set_status(f"已选择 SD 卡 {self.target.info.drive}，正在查看里面的文件…")
        else:
            self._set_status("没有找到可以写入的 SD 卡")

    def _on_card_selected(self, event=None, silent: bool = False) -> None:
        idx = self.card_combo.current()
        if idx <= 0 or idx > len(self.volumes):
            self.target = None
            self.last_scan = None
            self._set_target_status(None)
            self._refresh_selfcheck_cards_from_vars()
            self.scan_headline_var.set("还没有检查。选好 SD 卡后会自动检查，也可以点“开始电脑端自检”。")
            return
        v = self.volumes[idx - 1]
        if not (v.is_removable and v.fs_supported):
            self.target = None
            self.last_scan = None
            self._set_target_status(v, invalid=True)
            self._refresh_selfcheck_cards_from_vars()
            if not silent:
                messagebox.showwarning("目标卡不可写",
                                       f"{v.drive} 的文件系统为 {v.fs_type or '未知'}。\n只接受 D:–Z: 的 FAT32/exFAT 可移动磁盘。",
                                       parent=self.root)
            return
        self.target = card.VolumeTarget(info=v, probe=winvol.probe_root)
        self.last_scan = None
        self._set_target_status(v)
        self._refresh_selfcheck_cards_from_vars()
        self.logger.info(f"已选择目标卡 {v.drive}（卷标 {v.label or '(无)'}，{v.fs_type}，剩余 {_fmt_size(v.free_bytes)}）")
        if hasattr(self, "pipe_run_frame"):
            self._pipe_render()
        if not silent:
            self._scan_async()
        elif not self.auto_refresh:
            pass

    def _selected_volume(self) -> Optional[winvol.VolumeInfo]:
        idx = self.card_combo.current()
        if idx <= 0 or idx > len(self.volumes):
            return None
        return self.volumes[idx - 1]

    def _require_target(self) -> Optional[card.VolumeTarget]:
        if self.target is None:
            messagebox.showinfo("请先选择目标存储卡",
                                "请点击顶部“查找存储卡”，在下拉框中选择一张 FAT32/exFAT 的可移动磁盘（D:–Z:）后再执行该操作。",
                                parent=self.root)
            return None
        if not (self.target.info.is_removable and self.target.info.fs_supported):
            messagebox.showwarning("目标卡不可写", "只接受 FAT32/exFAT 的可移动磁盘（D:–Z:）；当前卡不满足，已拒绝。", parent=self.root)
            return None
        return self.target

    def _startup_async(self) -> None:
        if self.closed:
            return
        self._verify_assets_async()
        self._refresh_selfcheck_cards_from_vars()

    def _refresh_selfcheck_cards_from_vars(self) -> None:
        """刷新摘要卡片（程序版本 / 目标卡 / 最近备份）。"""
        if not hasattr(self, "selfcheck_vars"):
            return
        frozen = bool(getattr(sys, "frozen", False))
        self._set_selfcheck_card("env", f"{'单文件版' if frozen else '源码版'} · v{VERSION}", TEXT)
        if self.target is None:
            self._set_selfcheck_card("card", "未选择 SD 卡", MUTED)
        else:
            v = self.target.info
            self._set_selfcheck_card("card", f"{v.drive} · {v.fs_type}", BLUE_DARK)
        try:
            bd = card.latest_backup_dir(default_backup_root())
        except Exception:
            bd = None
        self._set_selfcheck_card("backup", "已有备份" if bd is not None else "还没有备份", TEXT if bd is not None else MUTED)

    def _set_selfcheck_card(self, key: str, text: str, fg: str = TEXT) -> None:
        if key in self.selfcheck_vars:
            self.selfcheck_vars[key].set(text)
        if key in self.selfcheck_labels:
            try:
                self.selfcheck_labels[key].configure(fg=fg)
            except Exception:
                pass

    def _apply_scan_result(self, sc) -> None:
        self.last_scan = sc
        self.scan_headline_var.set(sc.headline)
        _set_text(self.scan_detail_text, _scan_report_text(sc))
        mode = MODE_LABELS.get(sc.primary_mode, sc.primary_mode)
        fg = GREEN if sc.primary_mode == "upgrade" else (AMBER if sc.primary_mode in ("unknown_runtime", "unfinished_transaction", "firmware_residue") else BLUE_DARK)
        self._set_selfcheck_card("card", f"{sc.volume.drive}：{mode}", fg)
        n5 = sc.flags.get("luts_s5l_count", 0)
        ncube = sc.flags.get("luts_cube_count", 0)
        if hasattr(self, "lut_count_var"):
            self.lut_count_var.set(
                f"SD 卡上的 LUT：{n5} 个" + (f"（另有 {ncube} 个 .cube 文件）" if ncube else ""))
        if hasattr(self, "step_vars") and "scan" in self.step_vars:
            self._set_step("scan", "完成", "ok")
        if hasattr(self, "pipe_run_frame"):
            self._pipe_render()

    def _scan_async(self, on_done: Optional[Callable] = None) -> None:
        t = self.target
        if t is None:
            return
        info = t.info

        def worker():
            try:
                sc = scan_card(info)
                err = None
            except Exception as exc:  # noqa: BLE001
                sc = None
                err = exc

            def handle(_arg=None):
                if self.target is not t:
                    return
                if err is not None:
                    self.logger.warn(f"检查 SD 卡失败：{err}")
                    self._set_status("检查 SD 卡失败")
                    return
                self._apply_scan_result(sc)
                if on_done is not None:
                    on_done(sc)

            self._q.put(("call", (handle, None)))

        threading.Thread(target=worker, daemon=True).start()

    def scan_current_card(self, on_done: Optional[Callable] = None) -> None:
        t = self._require_target()
        if t is None:
            return

        def job():
            return scan_card(t.info)

        def done(sc):
            self._apply_scan_result(sc)
            self._set_status("SD 卡检查完成")
            if on_done is not None:
                on_done(sc)

        self.run_bg("检查 SD 卡", job, done)

    # ------------------------------------------------------------------ 电脑端自检

    def run_selfcheck(self) -> None:
        ap = self._current_assets()
        target = self.target

        def job():
            env = {
                "frozen": bool(getattr(sys, "frozen", False)),
                "python": sys.version.split()[0],
                "version": VERSION,
                "repo": str(service.REPO_ROOT),
                "backup": str(default_backup_root()),
                "log": str(getattr(self.logger, "path", "—")),
            }
            rep = service.verify_assets(ap)
            sc = None
            sc_err = None
            if target is not None:
                try:
                    sc = scan_card(target.info)
                except Exception as exc:  # noqa: BLE001
                    sc_err = str(exc)
            try:
                latest = card.latest_backup_dir(default_backup_root())
            except Exception:
                latest = None
            return {"env": env, "assets": rep, "scan": sc, "scan_err": sc_err, "latest": latest}

        def done(res):
            env = res["env"]
            self._apply_asset_report(res["assets"])
            if res["scan"] is not None:
                self._apply_scan_result(res["scan"])
            elif target is None:
                self.scan_headline_var.set("没有选择 SD 卡，已跳过检查。")
                self._set_text(self.scan_detail_text, "还没有选择 SD 卡。请点顶部“查找存储卡”，再运行自检。")
                self._set_selfcheck_card("card", "未选择 SD 卡", MUTED)
                self._set_step("scan", "跳过", "idle")
            elif res["scan_err"]:
                self.logger.warn(f"检查 SD 卡失败：{res['scan_err']}")
                self._set_step("scan", "失败", "err")
            latest = res["latest"]
            self._set_selfcheck_card("backup", "已有备份" if latest is not None else "还没有备份",
                                     TEXT if latest is not None else MUTED)
            self._set_selfcheck_card(
                "env", f"{'单文件版' if env['frozen'] else '源码版'} · v{env['version']}", TEXT)
            ok = res["assets"]["overall_runtime_ok"]
            self.logger.info(f"电脑端自检完成：{'程序文件检查通过' if ok else '程序文件不完整或有错误'}；"
                             f"SD 卡：{target.info.drive if target is not None else '未选择'}；"
                             f"备份位置：{env['backup']}")
            self._set_status("电脑端自检完成")

        self.run_bg("电脑端自检", job, done)

    def selftest_flow(self) -> None:
        def job():
            return selftest.run_selftest()

        def done(rep):
            failed = [s for s in rep["steps"] if not s["ok"]]
            if rep["ok"]:
                self.logger.info(f"程序自检：全部通过（{len(rep['steps'])} 项）")
                self._set_status("程序自检全部通过")
                messagebox.showinfo(
                    "离线自检",
                    f"程序自检全部通过（{len(rep['steps'])} 项）。\n\n"
                    "自检在临时文件夹里模拟完成：扫描、检查、写卡、备份还原、LUT 转换和向导状态。\n"
                    "没有碰真实 SD 卡、相机或网络。", parent=self.root)
            else:
                lines = "\n".join(f"[FAIL] {s['name']} — {s['detail']}" for s in failed[:12])
                self.logger.warn(f"程序自检有 {len(failed)} 项没有通过")
                self._set_status("程序自检没有通过")
                messagebox.showerror("程序自检没有通过", lines, parent=self.root)

        self.run_bg("离线自检（临时目录假卷）", job, done)

    # ------------------------------------------------------------------ 资产

    def _initial_assets(self) -> service.AssetPaths:
        """启动时探测资产：优先使用上次选择过的分享包文件夹，其次自动探测。"""
        saved_share = self.session.state.get("share_dir")
        if saved_share and Path(str(saved_share)).is_dir():
            try:
                share_ap = service.import_share_package(saved_share)
                if any((share_ap.ldr, share_ap.ui, share_ap.bootfw, share_ap.policy_script)):
                    return share_ap
            except Exception:
                pass
        return service.guess_default_assets()

    def _assets_from_vars(self, vars_map: dict[str, "tk.StringVar"]) -> service.AssetPaths:
        def val(key: str) -> Optional[Path]:
            s = vars_map[key].get().strip()
            return Path(s).expanduser() if s else None

        cubes_s = self.cubes_dir_var.get().strip() if hasattr(self, "cubes_dir_var") else ""
        official = None
        if hasattr(self, "asset_vars"):
            opt = self.session.state.get("official_fw")
            if opt and Path(str(opt)).is_file():
                official = Path(str(opt))
        if official is None:
            official = service.guess_default_assets().official_fw
        return service.AssetPaths(
            ldr=val("GX9LDR.BIN"), ui=val("NOVAUI.BIN"), luts=val("NOVALUTS.BIN"),
            bootfw=val("GX9__V15.bin"), luts_dir=val("LUTS_DIR"),
            policy_script=val(policy.POLICY_SCRIPT_NAME),
            official_fw=official,
            cubes_dir=Path(cubes_s).expanduser() if cubes_s else None,
        )

    def _current_assets(self) -> service.AssetPaths:
        return self._assets_from_vars(self.asset_vars)

    def _load_assets_into_vars(self, ap: service.AssetPaths) -> None:
        self.assets_dir_var.set("")
        mapping = {
            "GX9LDR.BIN": ap.ldr, "NOVAUI.BIN": ap.ui, "NOVALUTS.BIN": ap.luts,
            "GX9__V15.bin": ap.bootfw, "LUTS_DIR": ap.luts_dir,
            policy.POLICY_SCRIPT_NAME: ap.policy_script,
        }
        for k, v in mapping.items():
            if k in self.asset_vars:
                self.asset_vars[k].set(str(v) if v else "")
        if hasattr(self, "cubes_dir_var"):
            self.cubes_dir_var.set(str(ap.cubes_dir) if ap.cubes_dir else "")
        if ap.official_fw is not None:
            self.session.state["official_fw"] = str(ap.official_fw)
        self.refresh_asset_summary_unchecked()
        self._refresh_selfcheck_cards_from_vars()

    def refresh_asset_summary_unchecked(self) -> None:
        for key, _ in ASSET_ROWS:
            v = self.asset_vars[key].get().strip()
            self.asset_summary_path_vars[key].set(_short_path(v) if v else "未配置")
            fg = MUTED
            if key == "LUTS_DIR":
                if not v:
                    text, fg = "未配置（可选）", MUTED
                elif Path(v).is_dir():
                    try:
                        cnt = sum(1 for p in Path(v).iterdir()
                                  if p.is_file() and p.name.upper().endswith(".S5L"))
                    except OSError:
                        cnt = 0
                    text, fg = f"已选好 · {cnt} 个 LUT", GREEN if cnt else AMBER
                else:
                    text, fg = "文件夹不存在", RED
            elif key == "NOVALUTS.BIN" and not v:
                text, fg = "未选择（旧版需要）", MUTED
            elif key in ("GX9__V15.bin", policy.POLICY_SCRIPT_NAME) and not v:
                text, fg = "未选择（首次安装需选）", MUTED
            elif not v:
                text, fg = "未找到", RED
            else:
                text, fg = "未检查", MUTED
            self.asset_summary_vars[key].set(text)
            self.asset_summary_labels[key].configure(fg=fg)

    def _asset_status_from_item(self, key: str, item: dict) -> tuple[str, str]:
        st = item.get("status")
        if st == "ok":
            if key == "GX9__V15.bin" and item.get("kind") == "official":
                return "已核对（官方固件，用于恢复原厂）", AMBER
            return "已核对", GREEN
        if st == "unknown":
            return "不是已知版本，写入前会再确认", AMBER
        if st == "missing":
            if key == "NOVALUTS.BIN":
                return "未选择（旧版需要）", MUTED
            if key in ("GX9__V15.bin", policy.POLICY_SCRIPT_NAME):
                return "未选择（首次安装需选）", MUTED
            return "未找到", RED
        return "读不出来", RED

    def _apply_asset_report(self, rep: dict) -> None:
        self.last_asset_report = rep
        for key, item in (rep.get("items") or {}).items():
            if key not in self.asset_summary_vars:
                continue
            text, fg = self._asset_status_from_item(key, item)
            self.asset_summary_vars[key].set(text)
            self.asset_summary_labels[key].configure(fg=fg)
        # LUTS 目录状态（非哈希项）
        v = self.asset_vars.get("LUTS_DIR")
        if v is not None:
            self.refresh_asset_summary_unchecked_luts_only()
        ok = bool(rep.get("overall_runtime_ok"))
        self._set_selfcheck_card("assets", "通过" if ok else "未通过（看下面的文件列表）", GREEN if ok else RED)
        if hasattr(self, "step_vars") and "assets" in self.step_vars:
            self._set_step("assets", "通过" if ok else "未通过", "ok" if ok else "err")
        fi = rep.get("first_install") or {}
        if hasattr(self, "asset_route_status_var"):
            miss = []
            if not fi.get("bootfw_ok"):
                miss.append("修改版引导固件")
            if not fi.get("policy_ok"):
                miss.append("解锁脚本")
            fi_text = "已就绪" if fi.get("ready") else ("缺少：" + "、".join(miss) if miss else "未就绪")
            self.asset_route_status_var.set(
                f"更新/只写卡：{'已就绪' if ok else '缺少运行文件'}　·　首次安装：{fi_text}")
        if hasattr(self, "pipe_asset_status_var"):
            self._pipe_update_pipeline_asset_ui(rep)

    def refresh_asset_summary_unchecked_luts_only(self) -> None:
        v = self.asset_vars["LUTS_DIR"].get().strip()
        if not v:
            self.asset_summary_vars["LUTS_DIR"].set("未选择（选填）")
            self.asset_summary_labels["LUTS_DIR"].configure(fg=MUTED)
            return
        p = Path(v)
        if not p.is_dir():
            self.asset_summary_vars["LUTS_DIR"].set("文件夹不存在")
            self.asset_summary_labels["LUTS_DIR"].configure(fg=RED)
            return
        try:
            cnt = sum(1 for x in p.iterdir() if x.is_file() and x.name.upper().endswith(".S5L"))
        except OSError:
            cnt = 0
        self.asset_summary_vars["LUTS_DIR"].set(f"已选好 · {cnt} 个 LUT")
        self.asset_summary_labels["LUTS_DIR"].configure(fg=GREEN if cnt else AMBER)

    def _verify_assets_async(self, on_done: Optional[Callable] = None) -> None:
        ap = self._current_assets()

        def worker():
            try:
                rep = service.verify_assets(ap)
                err = None
            except Exception as exc:  # noqa: BLE001
                rep = None
                err = exc

            def handle(_arg=None):
                if err is not None:
                    self.logger.warn(f"程序文件检查失败：{err}")
                    return
                self._apply_asset_report(rep)
                if on_done is not None:
                    try:
                        on_done(rep)
                    except Exception:
                        traceback.print_exc()

            self._q.put(("call", (handle, None)))

        threading.Thread(target=worker, daemon=True).start()

    def verify_assets_clicked(self) -> None:
        def on_done(rep):
            if rep.get("overall_runtime_ok"):
                self._set_status("程序文件检查通过")
                self.logger.info("程序文件检查通过")
            else:
                self._set_status("程序文件检查没有通过")
                messagebox.showwarning(
                    "程序文件检查",
                    "程序文件没有通过检查。\n\n" + service.asset_report_text(rep) +
                    "\n\n提示：主程序如果是你自己编译的版本，写入前可以再确认；界面文件 NOVAUI.BIN 必须使用正确的文件。",
                    parent=self.root)

        self._set_status("正在检查程序文件…")
        self._verify_assets_async(on_done=on_done)

    def _open_asset_dialog(self) -> None:
        dlg = tk.Toplevel(self.root)
        dlg.title("程序文件位置")
        dlg.configure(bg=BG)
        dlg.transient(self.root)
        dlg.grab_set()
        dlg.geometry("1000x560")
        outer = tk.Frame(dlg, bg=BG)
        outer.pack(fill="both", expand=True, padx=14, pady=12)
        _label(outer, "程序文件位置", 14, True, TEXT, BG).pack(anchor="w")
        _label(outer, "选择程序文件所在的位置，程序会自动核对，防止用错文件。也可以直接选择存放这些文件的文件夹。",
               9, False, MUTED, BG, wraplength=950).pack(anchor="w", pady=(2, 8))

        vars_ = {k: tk.StringVar(value=v.get()) for k, v in self.asset_vars.items()}
        dir_var = tk.StringVar(value=self.assets_dir_var.get())
        drow = tk.Frame(outer, bg=BG)
        drow.pack(fill="x", pady=(0, 8))
        _label(drow, "整个文件夹", 10, True, TEXT, BG, width=11).pack(side="left")
        tk.Entry(drow, textvariable=dir_var, font=_font(9), relief="solid", bd=1).pack(side="left", fill="x", expand=True, padx=4)

        def pick_dir():
            d = filedialog.askdirectory(title="选择存放程序文件的文件夹", parent=dlg)
            if not d:
                return
            dir_var.set(d)
            base = Path(d)
            for key, name, kind in (("GX9LDR.BIN", "GX9LDR.BIN", "file"), ("NOVAUI.BIN", "NOVAUI.BIN", "file"),
                                    ("NOVALUTS.BIN", "NOVALUTS.BIN", "file"), ("GX9__V15.bin", "GX9__V15.bin", "file"),
                                    ("LUTS_DIR", "LUTS", "dir")):
                p = base / name
                if (kind == "file" and p.is_file()) or (kind == "dir" and p.is_dir()):
                    vars_[key].set(str(p))

        _btn(drow, "浏览…", pick_dir, "secondary", small=True).pack(side="left")

        status_vars: dict[str, tk.StringVar] = {}
        status_labels: dict[str, tk.Label] = {}
        label_titles = dict(ASSET_ROWS)
        for key, _title in ASSET_ROWS:
            r = tk.Frame(outer, bg=BG)
            r.pack(fill="x", pady=2)
            _label(r, label_titles.get(key, key), 9, True, TEXT, BG, width=23).pack(side="left")
            tk.Entry(r, textvariable=vars_[key], font=_font(9), relief="solid", bd=1).pack(side="left", fill="x", expand=True, padx=4)

            def make_browse(k=key):
                def browse():
                    if k == "LUTS_DIR":
                        p = filedialog.askdirectory(title="选择 LUTS 文件夹（里面有 1.S5L、2.S5L……）", parent=dlg)
                    else:
                        p = filedialog.askopenfilename(title=f"选择 {k}", parent=dlg)
                    if p:
                        vars_[k].set(p)
                return browse

            _btn(r, "浏览…", make_browse(), "secondary", small=True).pack(side="left")
            sv = tk.StringVar(value="未检查")
            status_vars[key] = sv
            sl = _label(r, textvariable=sv, size=9, bold=True, fg=MUTED, bg=BG, width=32)
            sl.pack(side="left", padx=(8, 0))
            status_labels[key] = sl

        def build_ap() -> service.AssetPaths:
            return self._assets_from_vars(vars_)

        def do_verify():
            try:
                rep = service.verify_assets(build_ap())
            except Exception as exc:  # noqa: BLE001
                messagebox.showerror("检查失败", str(exc), parent=dlg)
                return None
            for key, item in rep["items"].items():
                if key not in status_vars:
                    continue
                text, color = self._asset_status_from_item(key, item)
                status_vars[key].set(text)
                status_labels[key].configure(fg=color)
            # LUTS_DIR 状态
            lv = vars_["LUTS_DIR"].get().strip()
            if not lv:
                status_vars["LUTS_DIR"].set("未选择（选填）")
                status_labels["LUTS_DIR"].configure(fg=MUTED)
            elif Path(lv).is_dir():
                cnt = sum(1 for p in Path(lv).iterdir() if p.is_file() and p.name.upper().endswith(".S5L"))
                status_vars["LUTS_DIR"].set(f"已选好 · {cnt} 个 LUT")
                status_labels["LUTS_DIR"].configure(fg=GREEN if cnt else AMBER)
            else:
                status_vars["LUTS_DIR"].set("文件夹不存在")
                status_labels["LUTS_DIR"].configure(fg=RED)
            self._apply_asset_report(rep)
            self._set_status("程序文件检查完成：" + ("可以使用" if rep.get("overall_runtime_ok") else "有文件缺失或不对"))
            return rep

        bottom = tk.Frame(outer, bg=BG)
        bottom.pack(fill="x", pady=(12, 0))
        _btn(bottom, "检查这些文件", do_verify, "primary").pack(side="left")

        def reset_defaults():
            ap = service.guess_default_assets()
            dir_var.set("")
            for k, v in {
                "GX9LDR.BIN": ap.ldr, "NOVAUI.BIN": ap.ui, "NOVALUTS.BIN": ap.luts,
                "GX9__V15.bin": ap.bootfw, "LUTS_DIR": ap.luts_dir,
                policy.POLICY_SCRIPT_NAME: ap.policy_script,
            }.items():
                vars_[k].set(str(v) if v else "")
            do_verify()

        _btn(bottom, "恢复默认位置", reset_defaults, "secondary").pack(side="left", padx=8)

        def on_close():
            for k, v in vars_.items():
                self.asset_vars[k].set(v.get().strip())
            self.assets_dir_var.set(dir_var.get().strip())
            self.refresh_asset_summary_unchecked()
            self._verify_assets_async()
            dlg.destroy()

        _btn(bottom, "确定并关闭", on_close, "primary").pack(side="right")
        _btn(bottom, "取消", dlg.destroy, "secondary").pack(side="right", padx=8)
        dlg.bind("<Escape>", lambda _e: dlg.destroy())
        do_verify()

    # ------------------------------------------------------------------ 更新步骤状态

    def _set_step(self, key: str, text: str, tone: str = "idle") -> None:
        var = getattr(self, "step_vars", {}).get(key)
        lbl = getattr(self, "step_labels", {}).get(key)
        if var is None:
            return
        var.set(text)
        if lbl is not None:
            color = {"ok": GREEN, "run": BLUE, "err": RED, "warn": AMBER}.get(tone, MUTED)
            try:
                lbl.configure(fg=color)
            except Exception:
                pass

    def _reset_update_steps(self) -> None:
        for key, _ in UPDATE_STEPS:
            self._set_step(key, "待开始", "idle")

    # ------------------------------------------------------------------ 通用写卡流程

    def _apply_plan_flow(self, title: str, plan: card.CardPlan, next_text: str = "",
                         on_success: Optional[Callable[[card.TransactionResult], None]] = None,
                         on_cancel: Optional[Callable[[], None]] = None) -> None:
        preview = service.preview_plan(plan)
        if plan.is_noop:
            service.cleanup_plan(plan)
            self._set_step("preview", "无需改动", "ok")
            self._set_step("write", "跳过", "idle")
            self._set_step("readback", "—", "idle")
            messagebox.showinfo(title, "SD 卡上的内容已经是最新，不用改动（没有写卡）。\n\n" + "\n".join(plan.notes), parent=self.root)
            return
        lines: list[str] = []
        v = preview["volume"]
        lines.append(f"SD 卡：{v['drive']}（名称 {v['label'] or '无'}，格式 {v['fs_type']}，"
                     f"剩余 {_fmt_size(v['free_bytes'])}，序列号 {v['serial']}）")
        lines.append(f"写入前会自动备份到电脑：{default_backup_root()}")
        lines.append("")
        lines.append(f"将要做的改动（{len(preview['rows'])} 项）：")
        for r in preview["rows"]:
            sha = (r.get("sha256") or "")[:16]
            if r["operation"] == "删除":
                lines.append(f"  删除  {r['rel']}（原来的文件 {_fmt_size(r.get('old_size'))}）")
            else:
                rep = f"（替换原来的文件 {_fmt_size(r.get('old_size'))}）" if r.get("old_sha256") else ""
                lines.append(f"  {r['operation']}  {r['rel']}  {_fmt_size(r.get('size'))}  校验码 {sha}…  {rep}")
        if preview["notes"]:
            lines.append("")
            lines.append("说明：")
            lines.extend(f"  · {n}" for n in preview["notes"])
        if preview["warnings"]:
            lines.append("")
            lines.append("注意：")
            lines.extend(f"  ⚠ {w}" for w in preview["warnings"])
        if next_text:
            lines.append("")
            lines.append(next_text)
        self._set_step("preview", "待确认", "run")
        if not self._confirm_write_dialog(title, lines, ok_text="确认写卡"):
            service.cleanup_plan(plan)
            self._set_step("preview", "已取消", "warn")
            self._set_status("已取消（SD 卡没有改动）")
            if on_cancel is not None:
                on_cancel()
            return
        self._set_step("preview", "已确认", "ok")
        self._set_step("write", "进行中…", "run")
        self._set_step("readback", "等待", "idle")

        def job():
            try:
                return service.apply_plan(plan, confirmed=True, backup_root=default_backup_root(), logger=self.logger)
            finally:
                service.cleanup_plan(plan)

        def done(res: card.TransactionResult):
            if res.ok:
                self._set_step("write", f"已写入（{len(res.actions)} 项）", "ok")
                self._set_step("readback", "核对通过", "ok")
            elif res.card_untouched:
                self._set_step("write", "准备失败 · 未写入", "err")
                self._set_step("readback", "未执行", "idle")
            elif res.rolled_back:
                self._set_step("write", "失败 · 已自动还原", "err")
                self._set_step("readback", "未通过", "err")
            else:
                self._set_step("write", "失败", "err")
                self._set_step("readback", "没有还原成功", "err")
            self._show_result(title, res, next_text)
            self._refresh_after_write()
            if res.ok and on_success is not None:
                try:
                    on_success(res)
                except Exception:
                    traceback.print_exc()

        self.run_bg("写卡（先备份，再写入和核对）", job, done)

    def _refresh_after_write(self) -> None:
        if self.target is not None:
            self._scan_async()

    def upgrade_flow(self) -> None:
        t = self._require_target()
        if t is None:
            return
        self._show_page("update")
        self._show_update_subtab("upgrade")
        self._reset_update_steps()
        ap = self._current_assets()
        clean = bool(self.clean_legacy_var.get())
        prebaked = bool(self.prebaked_luts_var.get())
        target = t

        def start(allow_unknown: bool) -> None:
            def job():
                return service.build_upgrade_plan(
                    target, ap, clean_legacy=clean, include_prebaked_luts=prebaked,
                    allow_unknown_runtime=allow_unknown, logger=self.logger,
                )

            def done(plan):
                self._set_step("scan", "完成", "ok")
                self._set_step("assets", "通过", "ok")
                self._set_step("preview", "待确认", "run")
                self._apply_plan_flow(
                    "更新 SD 卡", plan,
                    next_text="写完后：安全弹出 SD 卡，插回相机，拔掉电池等约 30 秒再装回开机。"
                              "进入取景画面约 1 秒后，长按 MENU/SET 半秒以上进入 NOVA GX9；长按 AF/AE 约 0.6 秒打开 LUT 浮窗。",
                )

            def on_err(exc: Exception) -> None:
                if (not allow_unknown and isinstance(exc, SafetyError)
                        and "不在已知列表中" in str(exc)):
                    msg = (f"{exc}\n\n如果这是你自己编译的主程序，可以继续写入"
                           "（日志里会记下它的校验值）。是否继续？")
                    if messagebox.askyesno("认不出的主程序版本", msg, parent=self.root):
                        start(True)
                        return
                    self._set_step("preview", "已取消", "warn")
                    self._set_status("已取消（SD 卡没有改动）")
                    return
                self._set_step("preview", "失败", "err")
                messagebox.showerror("无法生成写卡计划", str(exc), parent=self.root)

            self.run_bg("检查文件并生成写卡计划", job, done, on_err)

        start(False)

    def clean_legacy_flow(self) -> None:
        t = self._require_target()
        if t is None:
            return

        def job():
            return service.build_clean_legacy_plan(t)

        def done(plan):
            self._apply_plan_flow("清理旧版遗留文件", plan,
                                  next_text="只删除旧版程序留下的文件；相机设置、LUT 和照片不会受影响。")

        self.run_bg("检查要清理的文件", job, done)

    def lut_flow(self) -> None:
        t = self._require_target()
        if t is None:
            return
        dlg = tk.Toplevel(self.root)
        dlg.title("添加自定义 LUT")
        dlg.configure(bg=BG)
        dlg.transient(self.root)
        dlg.grab_set()
        frm = tk.Frame(dlg, bg=BG)
        frm.pack(fill="both", expand=True, padx=16, pady=14)
        _label(frm, "添加自定义 LUT", 13, True, TEXT, BG).pack(anchor="w")
        _label(frm, "选择存放 .cube 文件的文件夹。程序会把它们转换成相机能用的 LUT 文件，"
                    "检查后写入 SD 卡的 LUTS 文件夹。",
               9, False, MUTED, BG, wraplength=720).pack(anchor="w", pady=(4, 8))
        dir_var = tk.StringVar()
        row = tk.Frame(frm, bg=BG)
        row.pack(fill="x", pady=6)
        _label(row, ".cube 文件夹：", 9, True, TEXT, BG).pack(side="left")
        tk.Entry(row, textvariable=dir_var, font=_font(9), relief="solid", bd=1).pack(side="left", fill="x", expand=True, padx=4)

        def pick():
            d = filedialog.askdirectory(title="选择存放 .cube 文件的文件夹", parent=dlg)
            if d:
                dir_var.set(d)

        _btn(row, "浏览…", pick, "secondary", small=True).pack(side="left")
        size_var = tk.StringVar(value="17")
        start_var = tk.StringVar(value="")
        over_var = tk.BooleanVar(value=False)
        r2 = tk.Frame(frm, bg=BG)
        r2.pack(fill="x", pady=4)
        _label(r2, "LUT 精度（一般保持 17）：", 9, True, TEXT, BG).pack(side="left")
        ttk.Combobox(r2, textvariable=size_var, values=("17", "33"), width=5, state="readonly",
                     font=_font(9)).pack(side="left", padx=4)
        _label(r2, "放到第几个（留空自动找空位）：", 9, True, TEXT, BG).pack(side="left", padx=(8, 0))
        tk.Entry(r2, textvariable=start_var, width=6, font=_font(9), relief="solid", bd=1).pack(side="left", padx=4)
        tk.Checkbutton(frm, text="允许替换已有的 LUT（会先备份旧文件）", variable=over_var, bg=BG,
                       activebackground=BG, selectcolor="#ffffff", highlightthickness=0, font=_font(9), fg=TEXT).pack(anchor="w", pady=4)
        res = {"go": False}

        def on_preview():
            if not dir_var.get().strip():
                messagebox.showwarning("还没有选择文件夹", "请选择存放 .cube 文件的文件夹。", parent=dlg)
                return
            s = start_var.get().strip()
            if s and not s.isdigit():
                messagebox.showwarning("位置不对", "请填 1 到 64 的数字，或者留空让程序自动选。", parent=dlg)
                return
            res["go"] = True
            res["dir"] = dir_var.get().strip()
            res["size"] = int(size_var.get())
            res["start"] = int(s) if s else None
            res["overwrite"] = bool(over_var.get())
            dlg.destroy()

        btns = tk.Frame(frm, bg=BG)
        btns.pack(fill="x", pady=(10, 0))
        _btn(btns, "取消", dlg.destroy, "secondary").pack(side="right")
        _btn(btns, "下一步：查看改动…", on_preview, "primary").pack(side="right", padx=8)
        dlg.bind("<Return>", lambda _e: on_preview())
        dlg.bind("<Escape>", lambda _e: dlg.destroy())
        self.root.wait_window(dlg)
        if not res["go"]:
            return
        try:
            plan = service.build_lut_plan(t, cubes_dir=res["dir"], size=res["size"], start=res["start"],
                                          overwrite=res["overwrite"], logger=self.logger)
        except Gx9ToolError as exc:
            if ("位置冲突" in str(exc) or "槽位冲突" in str(exc)) and not res["overwrite"]:
                if messagebox.askyesno("LUT 位置冲突", f"{exc}\n\n是否替换卡上已有的 LUT？（会先备份旧文件）", parent=self.root):
                    try:
                        plan = service.build_lut_plan(t, cubes_dir=res["dir"], size=res["size"], start=res["start"],
                                                      overwrite=True, logger=self.logger)
                    except Gx9ToolError as exc2:
                        messagebox.showerror("LUT 计划失败", str(exc2), parent=self.root)
                        return
                else:
                    return
            else:
                messagebox.showerror("无法生成 LUT 写卡计划", str(exc), parent=self.root)
                return
        self._show_page("update")
        self._show_update_subtab("lut")
        self._apply_plan_flow("添加自定义 LUT", plan, next_text="写入后拔掉电池约 30 秒再开机，LUT 才会生效。")

    def write_prebaked_luts_flow(self) -> None:
        t = self._require_target()
        if t is None:
            return
        ap = self._current_assets()
        initial = ""
        if ap.luts_dir and ap.luts_dir.is_dir():
            initial = str(ap.luts_dir)
        else:
            cand = service.guess_default_assets().luts_dir
            if cand and cand.is_dir():
                initial = str(cand)
        d = filedialog.askdirectory(title="选择 LUTS 文件夹（里面有 1.S5L、2.S5L……）",
                                    initialdir=initial if initial else None, parent=self.root)
        if not d:
            return

        def start(overwrite: bool) -> None:
            def job():
                return service.build_lut_plan(t, luts_dir=d, overwrite=overwrite, logger=self.logger)

            def done(plan):
                self._set_step("scan", "完成", "ok")
                self._set_step("assets", "通过", "ok")
                self._set_step("preview", "待确认", "run")
                self._apply_plan_flow("写入 LUT 文件夹", plan,
                                      next_text="写入后拔掉电池约 30 秒再开机，LUT 才会生效。")

            def on_err(exc: Exception) -> None:
                if isinstance(exc, SafetyError) and ("位置冲突" in str(exc) or "内容不同" in str(exc) or "槽位冲突" in str(exc)):
                    if not overwrite and messagebox.askyesno(
                            "LUT 位置冲突",
                            f"{exc}\n\n是否替换卡上已有的 LUT？（会先备份旧文件）",
                            parent=self.root):
                        start(True)
                        return
                    self._set_status("已取消（SD 卡没有改动）")
                    return
                messagebox.showerror("无法生成 LUT 写卡计划", str(exc), parent=self.root)

            self.run_bg("检查 LUT 文件并生成写卡计划", job, done, on_err)

        start(False)

    def restore_latest_flow(self) -> None:
        t = self._require_target()
        if t is None:
            return
        br = default_backup_root()
        bd = card.latest_backup_dir(br)
        if bd is None:
            messagebox.showinfo("还没有备份", f"在 {br} 里没有找到写卡前的自动备份。", parent=self.root)
            return

        def job():
            return service.inspect_restore(bd, t)

        def done(insp):
            created = insp.get("created_utc") or ""
            lines = [f"备份位置：{insp['backup_dir']}（{created}）",
                     f"是不是这张 SD 卡的备份：{'是' if insp['volume_matches'] else '不是（不能还原）'}　"
                     f"上次写卡有没有中断：{'有' if insp['marker_present'] else '没有'}"]
            lines.extend(f"· {n}" for n in insp["notes"])
            lines.append("")
            lines.append(f"将要还原的内容（{len(insp['rows'])} 项）：")
            for r in insp["rows"]:
                sha = (r.get("sha256") or "")[:16]
                lines.append(f"  {r['operation']}  {r['rel']}  {_fmt_size(r.get('size'))}  校验码 {sha}…")
            lines.append("")
            lines.append("还原前会先备份当前内容，还原后会核对；失败会自动还原。")
            if not insp["volume_matches"]:
                messagebox.showerror("备份不匹配", "这个备份不是当前这张 SD 卡的，不能用来还原。", parent=self.root)
                return
            if not self._confirm_write_dialog("恢复到最近一次写卡前", lines, ok_text="确认恢复"):
                self._set_status("已取消还原（SD 卡没有改动）")
                return

            def job2():
                return service.restore_last(t, backup_root=br, backup_dir=bd, confirmed=True, logger=self.logger)

            def done2(res):
                self._show_result("还原 SD 卡", res)
                self._refresh_after_write()

            self.run_bg("还原 SD 卡（先备份当前内容，再还原和核对）", job2, done2)

        self.run_bg("读取备份里的内容", job, done)

    def _open_backup_dir(self) -> None:
        p = Path(default_backup_root())
        try:
            p.mkdir(parents=True, exist_ok=True)
            if hasattr(os, "startfile"):
                os.startfile(str(p))  # type: ignore[attr-defined]
            else:
                self._set_status(f"备份文件夹：{p}")
        except Exception as exc:
            messagebox.showerror("打开失败", str(exc), parent=self.root)

    # ------------------------------------------------------------------ 首次安装向导

    def refresh_guide_view(self) -> None:
        if not hasattr(self, "guide_cards"):
            return
        completed = set(int(x) for x in self.session.state.get("completed", []))
        cur = int(self.session.state.get("current_step", 1) or 1)
        for sid, c in self.guide_cards.items():
            if sid in completed:
                text, fg = "✔ 已完成", GREEN
            elif sid == cur and cur <= 6:
                text, fg = "→ 当前步骤", BLUE
            else:
                text, fg = "待开始", MUTED
            locked = any(prev not in completed for prev in range(1, sid)) if sid > 1 else False
            if locked and sid not in completed:
                text, fg = "请先完成上一步", MUTED
            c["status_var"].set(text)
            c["status_label"].configure(fg=fg)
            for b in c.get("buttons", []):
                try:
                    b.configure(state=("disabled" if locked else "normal"))
                except Exception:
                    pass
            try:
                c["frame"].configure(highlightbackground=(BLUE if sid == self.guide_selected_step else CARD_BORDER))
            except Exception:
                pass
        master = self.session.state.get("master_dir") or "尚未备份（第 02 步会自动备份）"
        if hasattr(self, "master_dir_var"):
            self.master_dir_var.set(f"相机原始数据备份：{master}")
        self._refresh_guide_detail()

    def _select_guide_step(self, step_id: int) -> None:
        self.guide_selected_step = int(step_id)
        self.refresh_guide_view()

    def _refresh_guide_detail(self) -> None:
        if not hasattr(self, "guide_detail_text"):
            return
        s = next((x for x in guide.FIRST_INSTALL_STEPS if x["id"] == self.guide_selected_step),
                 guide.FIRST_INSTALL_STEPS[0])
        done = self.session.is_done(s["id"])
        lines = [
            f"第 {s['id']} 步 / 6：{s['title']}　{'（已完成）' if done else ''}",
            "",
            f"【程序会做什么】{s['tool']}",
            "",
            f"【你要做什么】{s['user']}",
            "",
            f"【做完后会看到】{s['done']}",
        ]
        if s.get("risk") == "danger":
            lines += ["", "⚠ 重要：这一步需要在相机上手动操作，请严格按步骤进行。程序不会自动刷写相机。"]
        ck = self.session.state.get("checkpoints", {}).get(str(s["id"]))
        if ck:
            lines += ["", f"完成时间：{ck.get('at')}　备注：{ck.get('note', '')}"]
        self.guide_detail_title_var.set(f"第 {s['id']} 步详细步骤 · {s['title']}")
        _set_text(self.guide_detail_text, "\n".join(lines))

    def _guide_mark(self, step: int, note: str = "") -> None:
        self.session.mark_done(step, note)
        nxt = int(self.session.state.get("current_step", step) or step)
        self.guide_selected_step = min(max(nxt, 1), 6)
        self.refresh_guide_view()
        self._set_status(f"已标记第 {step} 步完成")

    def _guide_reset(self) -> None:
        if messagebox.askyesno("重新开始向导", "确定清空向导进度吗？（不会改动 SD 卡，也不会删除电脑里的备份）", parent=self.root):
            self.session.reset()
            self.guide_selected_step = 1
            self.refresh_guide_view()
            self._set_status("向导已重新开始")

    def guide_step2_flow(self) -> None:
        self._show_page("first")
        self._select_guide_step(2)
        t = self._require_target()
        if t is None:
            return
        br = default_backup_root()

        def job():
            return guide.backup_eeprom_master(t.root, br, logger=self.logger)

        def done(res):
            self.session.set_value("master_dir", res["dir"])
            self.session.set_value("drive", t.info.drive)
            self._guide_mark(2, res["dir"])
            lines = [res["message"], "", f"已保存到电脑：{res['dir']}", ""]
            for f in res["files"]:
                lines.append(f"  {f['name']:<12} {_fmt_size(f['size'])}  校验码 {f['sha256'][:16]}…")
            lines += ["", "⚠ 这是你这台相机独有的数据：请永久保存，不要外传，也不要用别人的备份。"]
            messagebox.showinfo("相机数据备份完成", "\n".join(lines), parent=self.root)

        self.run_bg("读取三个数据文件并备份到电脑", job, done)

    def guide_step3_flow(self) -> None:
        self._show_page("first")
        self._select_guide_step(3)
        t = self._require_target()
        if t is None:
            return
        md = self.session.state.get("master_dir") or ""
        if not md or not Path(md).is_dir():
            md = filedialog.askdirectory(title="选择电脑里的相机原始数据备份文件夹（GX9F/A/U.TXT）", parent=self.root)
            if not md:
                return
            self.session.set_value("master_dir", md)
        ps = self.asset_vars[policy.POLICY_SCRIPT_NAME].get().strip()
        if not ps or not Path(ps).is_file():
            ps = filedialog.askopenfilename(title=f"选择解锁脚本 {policy.POLICY_SCRIPT_NAME}", parent=self.root)
            if not ps:
                return
            self.asset_vars[policy.POLICY_SCRIPT_NAME].set(ps)
        try:
            info = policy.script_info(ps)
        except Exception as exc:
            messagebox.showerror("解锁脚本不能用", str(exc), parent=self.root)
            return
        lines = [
            f"SD 卡：{t.info.drive}（名称 {t.info.label or '无'}，序列号 {t.info.serial_text}）",
            f"相机原始数据备份：{md}",
            f"解锁脚本：{ps}",
            f"  脚本大小：{info['size']:,} B　SHA-256：{info['sha256']}",
            f"  脚本说明：{info['label']}",
            "",
            "将要做的：",
            "  1) 检查你的原厂 GX9F.TXT；",
            "  2) 生成解锁版 GX9F.TXT；",
            "  3) 把解锁版 GX9F.TXT 和原版 GX9A.TXT、GX9U.TXT 写入 SD 卡（先备份，写完核对）。",
            "",
            "⚠ 这三个文件包含你这台相机独有的数据，不要外传。",
        ]
        if not self._confirm_write_dialog("第 3 步：生成解锁文件并写入 SD 卡", lines, ok_text="确认写入 SD 卡"):
            self._set_status("已取消（SD 卡没有改动）")
            return

        def job():
            return guide.prepare_unlocked_trio(t, md, ps, confirmed=True, backup_root=default_backup_root(),
                                               logger=self.logger)

        def done(res):
            if res.get("ok"):
                self.session.set_value("drive", t.info.drive)
                self._guide_mark(3, res.get("message", ""))
            msg = res.get("message", "")
            if res.get("result"):
                msg += f"\n\n已自动备份到电脑：{res['result'].get('backup_dir')}"
            if res.get("ok"):
                messagebox.showinfo("第 3 步完成", msg + "\n\n下一步：把 SD 卡插回相机，在服务菜单选 ROM BACKUP → SDALL→DSC(FORCE) 写回。", parent=self.root)
            else:
                messagebox.showwarning("第 3 步没有完成", msg, parent=self.root)

        self.run_bg("生成解锁文件并写入 SD 卡（先备份，再核对）", job, done)

    def guide_step4_flow(self) -> None:
        self._show_page("first")
        self._select_guide_step(4)
        if not messagebox.askyesno(
            "第 4 步：确认已经写回",
            "请确认：你已经在相机服务菜单完成 ROM BACKUP → SDALL→DSC(FORCE) 写回，并且相机已关机取卡。\n\n"
            "如果还没有完成，请先点“否”去相机上操作。已经完成写回了吗？",
            parent=self.root,
        ):
            return
        self._guide_mark(4, "用户确认相机 SDALL→DSC(FORCE) 写回完成")
        if not messagebox.askyesno(
            "删除 SD 卡上的三个文件",
            "现在删除 SD 卡上的 GX9F.TXT、GX9A.TXT、GX9U.TXT 吗？\n"
            "（电脑里的备份会保留；删除前程序还会再备份一份。也可以稍后自己删除。）",
            parent=self.root,
        ):
            messagebox.showinfo("请稍后手动删除", "请稍后手动删除 SD 卡上的 GX9F.TXT、GX9A.TXT、GX9U.TXT（电脑里的备份请保留）。", parent=self.root)
            return
        t = self._require_target()
        if t is None:
            return
        if not self._confirm_write_dialog(
            "删除 SD 卡上的三个文件",
            [f"SD 卡：{t.info.drive}（序列号 {t.info.serial_text}）",
             "将删除 SD 卡上的 GX9F.TXT、GX9A.TXT、GX9U.TXT（先备份，删除后会核对）。",
             "电脑里的备份不会受影响。"],
            ok_text="确认删除",
        ):
            return

        def job():
            return guide.delete_trio_from_card(t, confirmed=True, backup_root=default_backup_root(), logger=self.logger)

        def done(res):
            msg = res.get("message", "")
            if res.get("result"):
                msg += f"\n\n已自动备份到电脑：{res['result'].get('backup_dir')}"
            messagebox.showinfo("删除 SD 卡上的三个文件", msg, parent=self.root)
            if res.get("ok"):
                self._set_status("SD 卡上的三个数据文件已删除")
            self._refresh_after_write()

        self.run_bg("删除 SD 卡上的三个数据文件（先备份，再核对）", job, done)

    def guide_step5_write_flow(self) -> None:
        self._show_page("first")
        self._select_guide_step(5)
        t = self._require_target()
        if t is None:
            return
        fw = self.asset_vars["GX9__V15.bin"].get().strip()
        if not fw or not Path(fw).is_file():
            fw = filedialog.askopenfilename(title="选择引导固件 GX9__V15.bin", parent=self.root)
            if not fw:
                return
            self.asset_vars["GX9__V15.bin"].set(fw)
        try:
            chk = assets.check_file("GX9__V15.bin", Path(fw))
        except Exception as exc:
            messagebox.showerror("固件文件不对", str(exc), parent=self.root)
            return
        lines = [
            f"SD 卡：{t.info.drive}（名称 {t.info.label or '无'}，序列号 {t.info.serial_text}）",
            f"固件文件：{fw}",
            f"大小：{_fmt_size(chk.size)}　SHA-256：{chk.sha256 or '—'}",
            f"文件核对：{'通过' if chk.ok and chk.anchor else '没有通过'}",
            "",
            "将把引导固件写入 SD 卡（先备份，写完后核对）。",
            "⚠ 这是刷机用的文件：程序只负责写入 SD 卡，不会自动刷写。写卡后请在相机上按住回放键 ▶ 开机，确认 Ver. 1.6 更新；",
            "   刷写约 2 分钟，期间不要断电、关机、拔卡或按键；完成后立刻删除 SD 卡上的 GX9__V15.bin。",
        ]
        if not chk.ok or chk.anchor is None or chk.anchor.kind != "boot":
            messagebox.showerror("固件文件不对", "这个文件不是正确的引导固件（GX9__V15.bin，大小 102,538,240 B）。\n\n" + chk.message, parent=self.root)
            return
        if not self._confirm_write_dialog("第 5 步：写入引导固件", lines, ok_text="确认写入"):
            self._set_status("已取消（SD 卡没有改动）")
            return

        def job():
            return guide.write_boot_firmware(t, fw, confirmed=True, backup_root=default_backup_root(), logger=self.logger)

        def done(res):
            msg = res.get("message", "")
            if res.get("result"):
                msg += f"\n\n已自动备份到电脑：{res['result'].get('backup_dir')}"
            if res.get("ok"):
                messagebox.showinfo(
                    "引导固件已写入 SD 卡",
                    msg + "\n\n现在请在相机上操作：\n"
                          "1) 关机、满电插卡；\n"
                          "2) 按住回放键（▶）不放，再拨电源开关开机；\n"
                          "3) 屏幕提示 Ver. 1.6 更新 → 确认；等约 2 分钟（不要断电、拔卡或按键）；\n"
                          "4) 自动重启后（菜单版本仍显示 1.5，正常）关机取卡；\n"
                          "5) 回到这里点“已刷写完成 → 删除固件文件…”。",
                    parent=self.root,
                )
            else:
                messagebox.showwarning("写入固件文件", msg, parent=self.root)
            self._refresh_after_write()

        self.run_bg("写入引导固件（先备份，再核对）", job, done)

    def guide_step5_done_flow(self) -> None:
        self._show_page("first")
        self._select_guide_step(5)
        if not messagebox.askyesno(
            "第 5 步：确认刷写完成",
            "请确认：相机已弹出 Ver. 1.6 更新并确认，约 2 分钟进度条走完，相机已自动重启并且能正常开机。\n\n已经完成更新了吗？",
            parent=self.root,
        ):
            return
        self._guide_mark(5, "用户确认 Ver.1.6 更新完成")
        t = self._require_target()
        if t is None:
            return
        if messagebox.askyesno("删除固件文件", "现在删除 SD 卡上的 GX9__V15.bin 吗？（避免以后开机又提示更新；先备份到电脑）", parent=self.root):
            if not self._confirm_write_dialog(
                "删除 SD 卡上的固件文件",
                [f"SD 卡：{t.info.drive}（序列号 {t.info.serial_text}）",
                 "将删除 SD 卡上的 GX9__V15.bin（确认它是正确的引导固件才会删除；先备份到电脑）。"],
                ok_text="确认删除",
            ):
                return

            def job():
                return guide.delete_boot_firmware(t, confirmed=True, backup_root=default_backup_root(), logger=self.logger)

            def done(res):
                messagebox.showinfo("删除固件文件", res.get("message", ""), parent=self.root)
                self._refresh_after_write()

            self.run_bg("删除用完的固件文件", job, done)
        else:
            messagebox.showinfo("请立刻手动删除", "请立刻手动删除 SD 卡上的 GX9__V15.bin（避免以后开机又提示更新）。", parent=self.root)

    def guide_step6_flow(self) -> None:
        self._show_page("first")
        self._select_guide_step(6)
        t = self._require_target()
        if t is None:
            return
        ap = self._current_assets()
        prebaked = bool(self.prebaked_luts_var.get())
        clean = bool(self.clean_legacy_var.get())

        def job():
            return service.build_upgrade_plan(t, ap, clean_legacy=clean, include_prebaked_luts=prebaked,
                                              allow_unknown_runtime=False, logger=self.logger)

        def on_err(exc: Exception) -> None:
            messagebox.showerror("无法生成运行程序写卡计划", str(exc), parent=self.root)

        self.run_bg("检查文件并生成写卡计划", job, self._guide6_apply, on_err)

    def _guide6_apply(self, plan: card.CardPlan) -> None:
        preview = service.preview_plan(plan)
        if plan.is_noop:
            service.cleanup_plan(plan)
            self._guide_mark(6, "运行程序已经是最新（不用写入）")
            messagebox.showinfo("第 6 步", "SD 卡上的运行程序已经是最新，不用写入。\n\n" + "\n".join(preview.get("notes", [])) +
                                "\n\n请插卡验证：拔掉电池约 30 秒再装回开机，长按 MENU/SET 半秒以上。", parent=self.root)
            return

        def on_success(_res: card.TransactionResult) -> None:
            self._guide_mark(6, "运行程序已写入并核对通过（待开机验证）")
            messagebox.showinfo(
                "第 6 步：插入相机验证",
                "运行程序已写入，并且核对通过。\n\n插卡后拔掉电池约 30 秒，再装回电池开机。"
                "进入取景画面约 1 秒后，长按 MENU/SET 半秒以上进入 NOVA GX9；长按 AF/AE 约 0.6 秒打开 LUT 浮窗。\n\n"
                "如果没看到菜单，请检查：文件是否在 SD 卡最外层、是否清理了旧版遗留文件、是否真的拔掉电池等过 30 秒。",
                parent=self.root,
            )

        self._apply_plan_flow(
            "第 6 步：写入运行程序", plan,
            next_text="写完后：安全弹出 SD 卡，插回相机，拔掉电池等约 30 秒再装回开机。"
                      "进入取景画面约 1 秒后，长按 MENU/SET 半秒以上进入 NOVA GX9；长按 AF/AE 约 0.6 秒打开 LUT 浮窗。",
            on_success=on_success,
        )

    # ------------------------------------------------------------------ 回滚与恢复

    def recovery_trio_flow(self) -> None:
        t = self._require_target()
        if t is None:
            return
        md = self.session.state.get("master_dir") or ""
        if not md or not Path(md).is_dir():
            md = filedialog.askdirectory(title="选择电脑里的相机原始数据备份文件夹（GX9F/A/U.TXT）", parent=self.root)
            if not md:
                return
            self.session.set_value("master_dir", md)
        ps = self.asset_vars[policy.POLICY_SCRIPT_NAME].get().strip() or None
        lines = [
            f"SD 卡：{t.info.drive}（名称 {t.info.label or '无'}，序列号 {t.info.serial_text}）",
            f"相机原始数据备份：{md}",
            "",
            "将把你备份的 GX9F.TXT、GX9A.TXT、GX9U.TXT 写入 SD 卡（先备份现有文件，写完后核对）。",
            "⚠ 只能使用你自己的原厂备份，不要使用别人的备份文件！",
            "写卡后请把 SD 卡插回相机，在服务菜单选 ROM BACKUP → SDALL→DSC(FORCE) 写回；完成后删除 SD 卡上的三个数据文件。",
        ]
        if ps:
            try:
                info = policy.script_info(ps)
                lines.append(f"解锁脚本会用来确认 GX9F.TXT 是原厂状态：{ps}\n  SHA-256：{info['sha256']}")
            except Exception:
                ps = None
        if not self._confirm_write_dialog("第 C-1 步：准备相机原始数据写回文件", lines, ok_text="确认写入 SD 卡"):
            return

        def job():
            return guide.prepare_recovery_trio(t, md, confirmed=True, backup_root=default_backup_root(),
                                               policy_script=ps, logger=self.logger)

        def done(res):
            msg = res.get("message", "")
            if res.get("result"):
                msg += f"\n\n已自动备份到电脑：{res['result'].get('backup_dir')}"
            if res.get("ok"):
                messagebox.showinfo("相机原始数据写回文件已准备", msg + "\n\n下一步：把 SD 卡插回相机，在服务菜单选 ROM BACKUP → SDALL→DSC(FORCE) 写回；"
                                    "完成后删除 SD 卡上的三个数据文件。", parent=self.root)
            else:
                messagebox.showwarning("准备相机原始数据写回文件", msg, parent=self.root)
            self._refresh_after_write()

        self.run_bg("写入相机原始数据（先备份，再核对）", job, done)

    def recovery_official_flow(self) -> None:
        t = self._require_target()
        if t is None:
            return
        ap = service.guess_default_assets()
        fw = str(ap.official_fw) if ap.official_fw else ""
        if not fw or not Path(fw).is_file():
            fw = filedialog.askopenfilename(title="选择官方固件 v1.5（GX9__V15.bin，c08354c9…）", parent=self.root)
            if not fw:
                return
        chk = assets.check_file("GX9__V15.bin", Path(fw))
        if not chk.ok or chk.anchor is None or chk.anchor.kind != "official":
            messagebox.showerror("官方固件不对", "这个文件不是官方 v1.5 固件（GX9__V15.bin，大小 102,538,240 B）。\n\n" + chk.message, parent=self.root)
            return
        lines = [
            f"SD 卡：{t.info.drive}（名称 {t.info.label or '无'}，序列号 {t.info.serial_text}）",
            f"官方固件：{fw}",
            f"大小：{_fmt_size(chk.size)}　SHA-256：{chk.sha256}",
            "文件核对：通过",
            "",
            "将把官方固件写入 SD 卡（先备份，写完后核对）。这是用来恢复原厂的固件；程序不会自动刷写。",
            "⚠ 恢复原厂前请先写回你自己的相机原始数据（见 docs/operations/recovery.md）；完成后立刻删除 SD 卡上的 GX9__V15.bin。",
        ]
        if not self._confirm_write_dialog("第 C-3 步：准备官方 v1.5 固件", lines, ok_text="确认写入 SD 卡"):
            return

        def job():
            return guide.prepare_official_firmware(t, fw, confirmed=True, backup_root=default_backup_root(),
                                                   logger=self.logger)

        def done(res):
            msg = res.get("message", "")
            if res.get("result"):
                msg += f"\n\n已自动备份到电脑：{res['result'].get('backup_dir')}"
            if res.get("ok"):
                messagebox.showinfo("官方固件已写入", msg + "\n\n下一步：按住回放键 ▶ 开机并确认更新（约 2 分钟，不要断电或拔卡）；"
                                    "完成后立刻删除 SD 卡上的 GX9__V15.bin。", parent=self.root)
            else:
                messagebox.showwarning("准备官方固件", msg, parent=self.root)
            self._refresh_after_write()

        self.run_bg("写入官方固件（先备份，再核对）", job, done)


    # ------------------------------------------------------------------ 一键安装流水线方法

    def _pipe_save_state(self) -> None:
        d = {
            "mode": self.pipe.get("mode"),
            "step": int(self.pipe.get("step", 0)),
            "completed": [int(x) for x in self.pipe.get("completed", [])],
            "master_dir": self.pipe.get("master_dir"),
            "last_note": self.pipe.get("last_note", ""),
        }
        self.session.state["pipeline"] = d
        if d.get("master_dir"):
            self.session.state["master_dir"] = d["master_dir"]
        self.session.save()

    def _pipe_update_pipeline_asset_ui(self, rep: Optional[dict] = None) -> None:
        if not hasattr(self, "pipe_asset_status_var"):
            return
        rep = rep if rep is not None else getattr(self, "last_asset_report", None)
        if rep is None:
            self.pipe_asset_status_var.set("正在检查分享包文件…")
            if hasattr(self, "pipe_asset_banner"):
                if hasattr(self.pipe_asset_banner, "set_colors"):
                    self.pipe_asset_banner.set_colors(fill="#F8FAFC", outline="#E2E8F0")
                else:
                    self.pipe_asset_banner.configure(bg="#F8FAFC", highlightbackground="#E2E8F0")
                self.pipe_asset_banner_label.configure(bg="#F8FAFC", fg=MUTED)
            for key, sv in getattr(self, "pipe_chip_vars", {}).items():
                sv.set("检查中…")
                self.pipe_chip_labels[key].configure(fg=MUTED)
            return

        fi = rep.get("first_install") or {}
        runtime_ok = bool(rep.get("overall_runtime_ok"))
        boot_ok = bool(fi.get("bootfw_ok"))
        policy_ok = bool(fi.get("policy_ok"))
        install_ok = boot_ok and policy_ok
        items = rep.get("items") or {}
        cubes_s = rep.get("cubes_dir") or (self.cubes_dir_var.get().strip() if hasattr(self, "cubes_dir_var") else "")
        n_cube = 0
        if cubes_s and Path(cubes_s).is_dir():
            try:
                n_cube = sum(1 for x in Path(cubes_s).iterdir() if x.is_file() and x.suffix.lower() == ".cube")
            except OSError:
                n_cube = 0

        if runtime_ok and install_ok:
            title = "✅ 文件已就绪：更新 / 首次安装都可以直接开始"
            b_bg, b_border, b_fg = "#ECFDF3", "#A7E3BF", GREEN
        elif runtime_ok:
            title = "✅ 运行文件已就绪（选「首次安装」时还需补齐修改版引导固件和解锁脚本）"
            b_bg, b_border, b_fg = "#FFFBEB", "#F4D58A", AMBER
        else:
            title = "⚠ 还没有找到运行文件：请点右上角「选择分享包文件夹…」"
            b_bg, b_border, b_fg = "#FEF2F2", "#F4B4AE", RED
        self.pipe_asset_status_var.set(title)
        if hasattr(self, "pipe_asset_banner"):
            if hasattr(self.pipe_asset_banner, "set_colors"):
                self.pipe_asset_banner.set_colors(fill=b_bg, outline=b_border)
            else:
                self.pipe_asset_banner.configure(bg=b_bg, highlightbackground=b_border)
            self.pipe_asset_banner_label.configure(bg=b_bg, fg=b_fg)

        # 三个状态小块
        if hasattr(self, "pipe_chip_vars"):
            if runtime_ok:
                r_txt, r_fg = "已核对通过", GREEN
            else:
                miss = []
                if items.get("GX9LDR.BIN", {}).get("status") != "ok":
                    miss.append("GX9LDR.BIN")
                if items.get("NOVAUI.BIN", {}).get("status") != "ok":
                    miss.append("NOVAUI.BIN")
                r_txt, r_fg = ("缺少 " + "、".join(miss) if miss else "未通过"), RED
            if install_ok:
                i_txt, i_fg = "已核对通过", GREEN
            else:
                miss = []
                if not boot_ok:
                    if fi.get("bootfw_kind") == "official":
                        miss.append("引导固件选成了官方版")
                    else:
                        miss.append("修改版引导固件")
                if not policy_ok:
                    miss.append("解锁脚本")
                i_txt, i_fg = ("缺少：" + "、".join(miss) if miss else "未就绪"), AMBER
            if n_cube:
                l_txt, l_fg = f"找到 {n_cube} 个 .cube 文件", GREEN
            elif cubes_s:
                l_txt, l_fg = "文件夹里没有 .cube（可选）", MUTED
            else:
                l_txt, l_fg = "未找到（可选，不影响安装）", MUTED
            for key, txt, fg in (("runtime", r_txt, r_fg), ("install", i_txt, i_fg), ("lut", l_txt, l_fg)):
                self.pipe_chip_vars[key].set(txt)
                self.pipe_chip_labels[key].configure(fg=fg)

        source = (rep.get("paths") or {}).get("ldr") or ""
        if source:
            detail = f"文件来源：{_short_path(str(Path(source).parent), 72)}　·　胶片 LUT：{n_cube} 个 .cube"
        else:
            detail = (f"文件来源：未选择　·　胶片 LUT：{n_cube} 个 .cube"
                      if cubes_s else "把 exe 放进「gx9nova所需文件分享」文件夹会自动找到全部文件；否则点「选择分享包文件夹…」。")
        self.pipe_asset_detail_var.set(detail)

        if hasattr(self, "pipe_lut_cb"):
            prev_count = getattr(self, "_pipe_lut_last_count", None)
            if n_cube:
                self.pipe_lut_cb.configure(text=f"同时安装分享包里的胶片 LUT（{n_cube} 个 .cube）", state="normal")
                if prev_count == 0:
                    self.pipe_lut_var.set(True)
            else:
                self.pipe_lut_var.set(False)
                self.pipe_lut_cb.configure(text="同时安装分享包里的胶片 LUT（未找到 .cube 文件，跳过）",
                                           state="disabled")
            self._pipe_lut_last_count = n_cube

    def _pipe_verify_assets_now(self) -> Optional[dict]:
        ap = self._current_assets()
        try:
            rep = service.verify_assets(ap)
        except Exception as exc:
            messagebox.showerror("文件检查失败", str(exc), parent=self.root)
            return None
        self._apply_asset_report(rep)
        return rep

    def _pipe_choose_share_folder(self) -> bool:
        init = str(self.session.state.get("share_dir") or "") or None
        d = filedialog.askdirectory(title="选择「gx9nova所需文件分享」文件夹", initialdir=init, parent=self.root)
        if not d:
            return False
        try:
            share_ap = service.import_share_package(d)
        except Exception as exc:
            messagebox.showerror("读取分享包失败", str(exc), parent=self.root)
            return False
        if not any((share_ap.ldr, share_ap.ui, share_ap.bootfw, share_ap.policy_script)):
            messagebox.showwarning(
                "没有找到分享包文件",
                "这个文件夹里没有找到 GX9LDR.BIN、NOVAUI.BIN 或「首次安装-引导层」。\n"
                "请选择包含这些文件的「gx9nova所需文件分享」文件夹。", parent=self.root)
            return False
        ap = share_ap
        self._load_assets_into_vars(ap)
        self.session.set_value("share_dir", str(Path(d).resolve()))
        self._set_status("已读取分享包文件，正在核对…")
        rep = self._pipe_verify_assets_now()
        if rep is not None:
            self._set_status("分享包文件检查完成")
        return True

    def _pipe_missing_assets(self, mode: str, rep: dict) -> list[str]:
        missing: list[str] = []
        items = rep.get("items") or {}
        if not rep.get("overall_runtime_ok"):
            if items.get("GX9LDR.BIN", {}).get("status") != "ok":
                missing.append("主程序 GX9LDR.BIN")
            if items.get("NOVAUI.BIN", {}).get("status") != "ok":
                missing.append("界面文件 NOVAUI.BIN")
            if not missing:
                missing.append("运行文件（版本不对）")
        if mode == "install":
            fi = rep.get("first_install") or {}
            if not fi.get("bootfw_ok"):
                if fi.get("bootfw_kind") == "official":
                    missing.append("修改版引导固件（当前选成了官方固件，请换成「首次安装-引导层/GX9__V15.bin」）")
                else:
                    missing.append("修改版引导固件（首次安装-引导层/GX9__V15.bin）")
            if not fi.get("policy_ok"):
                missing.append(f"解锁脚本（首次安装-引导层/{policy.POLICY_SCRIPT_NAME}）")
        return missing

    def _pipe_ensure_assets(self, mode: str) -> Optional[dict]:
        rep = self._pipe_verify_assets_now()
        if rep is None:
            return None
        missing = self._pipe_missing_assets(mode, rep)
        if not missing:
            return rep
        if messagebox.askyesno(
                "还缺文件",
                "还没有找到：\n  · " + "\n  · ".join(missing) +
                "\n\n现在选择「gx9nova所需文件分享」文件夹自动导入吗？", parent=self.root):
            if self._pipe_choose_share_folder():
                rep = self._pipe_verify_assets_now()
                if rep is None:
                    return None
                missing = self._pipe_missing_assets(mode, rep)
                if not missing:
                    return rep
        messagebox.showwarning(
            "文件还不齐全",
            "还需要：\n  · " + "、".join(missing) +
            "\n\n请点页面上的「选择分享包文件夹…」自动导入，或点「修改文件…」手动指定。", parent=self.root)
        return None

    def _pipe_auto_select_card(self) -> None:
        """重新枚举可移动盘；如果只有一张可写 SD 卡就自动选中（不弹额外提示）。"""
        if self.target is not None and Path(self.target.root).is_dir():
            return
        try:
            self.refresh_volumes(auto_select=False)
            valid = [i for i, v in enumerate(self.volumes) if v.is_removable and v.fs_supported]
            if len(valid) == 1:
                self.card_combo.current(valid[0] + 1)
                self._on_card_selected(silent=True)
        except Exception:
            pass

    def _pipe_require_target(self) -> Optional[card.VolumeTarget]:
        if self.target is None or not Path(self.target.root).is_dir():
            self._pipe_auto_select_card()
        if self.target is None:
            messagebox.showinfo(
                "请先插好 SD 卡",
                "没有检测到可写的 SD 卡。\n请把 SD 卡插进读卡器并连到电脑，再点上方「查找存储卡」选择它。",
                parent=self.root)
            return None
        if not (self.target.info.is_removable and self.target.info.fs_supported):
            messagebox.showwarning("目标卡不可写", "只接受 FAT32 / exFAT 的可移动 SD 卡。", parent=self.root)
            return None
        try:
            self.target.reprobe()
        except SafetyError as exc:
            messagebox.showwarning("SD 卡状态变了", str(exc) + "\n请重新选择目标存储卡。", parent=self.root)
            self._pipe_auto_select_card()
            return None
        return self.target

    def _pipe_show_run(self, run: bool) -> None:
        if not hasattr(self, "pipe_run_frame"):
            return
        self.pipe_setup_frame.pack_forget()
        self.pipe_run_frame.pack_forget()
        if run:
            self.pipe_run_frame.pack(fill="x")
            try:
                self.pages["pipeline"].canvas.yview_moveto(0.0)
            except Exception:
                pass
        else:
            self.pipe_setup_frame.pack(fill="x")

    def _pipe_cube_count(self) -> int:
        ap = self._current_assets()
        if not ap.cubes_dir or not Path(ap.cubes_dir).is_dir():
            return 0
        try:
            return sum(1 for x in Path(ap.cubes_dir).iterdir() if x.is_file() and x.suffix.lower() == ".cube")
        except OSError:
            return 0

    def _pipe_target_desc(self) -> str:
        if self.target is None:
            return "未选择（请在上方「目标存储卡」下拉框选择 SD 卡）"
        v = self.target.info
        return f"{v.drive}（卷标 {v.label or '无'}，{v.fs_type}，剩余 {_fmt_size(v.free_bytes)}）"

    def _pipe_start(self, mode: str) -> None:
        if self.busy:
            messagebox.showinfo("请稍候", "上一个操作还在进行中，请等它完成。", parent=self.root)
            return
        if self.target is None or not Path(self.target.root).is_dir():
            self._pipe_auto_select_card()
        if self.target is None:
            messagebox.showinfo(
                "请先插好 SD 卡",
                "没有检测到可写的 SD 卡。\n把 SD 卡插进读卡器并连到电脑，再点上方「查找存储卡」选择它，然后再点开始。",
                parent=self.root)
            return
        rep = self._pipe_ensure_assets(mode)
        if rep is None:
            return
        old_master = self.pipe.get("master_dir") or self.session.state.get("master_dir")
        self.pipe = {
            "mode": mode, "step": 0, "completed": [],
            "master_dir": old_master if old_master and Path(str(old_master)).is_dir() else None,
            "last_note": "",
        }
        self._pipe_save_state()
        self._pipe_show_run(True)
        self._pipe_render()
        self._set_status("一键安装已开始：跟着当前步骤操作")

    def _pipe_render_progress(self, steps, completed: set[int], step: int) -> None:
        self._pipe_stepper_meta = (list(steps), set(completed), int(step))
        if hasattr(self, "pipe_stepper_count_var"):
            self.pipe_stepper_count_var.set(f"{len(completed & set(range(len(steps))))} / {len(steps)} 已完成")
        self._pipe_redraw_stepper()

    def _pipe_redraw_stepper(self) -> None:
        cv = getattr(self, "pipe_stepper_canvas", None)
        meta = getattr(self, "_pipe_stepper_meta", None)
        if cv is None or not meta:
            return
        steps, completed, step = meta
        n = len(steps)
        w = max(760, cv.winfo_width() or 1120)
        h = 92
        cv.delete("all")
        margin = 26
        col = (w - 2 * margin) / max(1, n)

        def _round_rect(x1, y1, x2, y2, r, fill, outline=""):
            pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
                   x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
                   x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
            cv.create_polygon(pts, smooth=True, fill=fill, outline=outline, width=1)

        if 0 <= step < n:
            x1 = margin + step * col + 4
            x2 = margin + (step + 1) * col - 4
            _round_rect(x1, 3, x2, h - 3, 12, "#1E3A5F", "#2D4E80")

        cy = 25
        for i in range(n - 1):
            cx1 = margin + (i + 0.5) * col
            cx2 = margin + (i + 1.5) * col
            line_col = "#22C55E" if i in completed else "#334155"
            cv.create_line(cx1 + 19, cy, cx2 - 19, cy, fill=line_col, width=3)

        for i, (title, _desc) in enumerate(steps):
            cx = margin + (i + 0.5) * col
            done = i in completed
            current = (i == step)
            r = 17 if current else 14
            if current:
                cv.create_oval(cx - r - 4, cy - r - 4, cx + r + 4, cy + r + 4,
                               outline="#60A5FA", width=2)
            fill = "#22C55E" if done else ("#3B82F6" if current else "#334155")
            outline = "#86EFAC" if done else ("#93C5FD" if current else "#4B5B73")
            cv.create_oval(cx - r, cy - r, cx + r, cy + r, fill=fill, outline=outline, width=2)
            cv.create_text(cx, cy, text=("✓" if done else str(i + 1)), fill="#FFFFFF",
                           font=_font(10 if current else 9, True))
            fg = "#FFFFFF" if current else ("#86EFAC" if done else "#94A3B8")
            cv.create_text(cx, 52, text=title, fill=fg, font=_font(8, current or done),
                           width=max(70, min(int(col) - 8, 175)), anchor="n", justify="center")

    def _pipe_done_content(self, mode: str) -> tuple[str, str]:
        if mode == "update":
            return ("🎉 更新完成！", "SD 卡已经写好，最后在相机上确认一下：\n\n"
                    "1. 安全弹出 SD 卡，插回相机。\n"
                    "2. 取出电池等约 30 秒，再装回电池开机。\n"
                    "3. 取景约 1 秒后：长按 MENU/SET 0.5 秒 → 出现 NOVA GX9 菜单。\n"
                    "4. 长按 AF/AE 0.6 秒 → 出现 LUT 浮窗。\n\n"
                    "想临时回原厂：拔掉 SD 卡，或开机时按住 DISP 约 1 秒。\n"
                    "如果长按 MENU/SET 没反应（还是原厂界面）：点「再安装一张 SD 卡」回到开始页，选「原厂机首次安装」。")
        return ("🎉 首次安装完成！", "所有步骤都已完成，相机现在可以使用 NOVA GX9：\n\n"
                "• 长按 MENU/SET 0.5 秒 → NOVA GX9 菜单\n"
                "• 长按 AF/AE 0.6 秒 → LUT 浮窗\n"
                "• 需要极简 HUD：NOVA 菜单 → 显示 → 极简取景 HUD\n\n"
                "想临时回原厂：拔掉 SD 卡，或开机时按住 DISP 约 1 秒。\n"
                "电脑里保留了相机原始数据备份和每次写卡前的备份，别删。")

    def _pipe_step_content(self, mode: str, step: int) -> dict:
        tdesc = self._pipe_target_desc()
        ncube = self._pipe_cube_count()
        if mode == "update":
            if step == 0:
                return {
                    "title": "确认 SD 卡",
                    "body": "目标存储卡：" + tdesc + "\n\n"
                            "1. 确认这张 SD 卡就是要装 NOVA 的卡（不是别的 U 盘/移动硬盘）。\n"
                            "2. 点击下方按钮：程序只读检查卡里的内容，不会改动任何文件。\n"
                            "3. 检查通过后会自动进入下一步。\n\n"
                            f"接下来将写入：GX9LDR.BIN + NOVAUI.BIN" +
                            (f"（并顺便安装 {ncube} 个 LUT）" if (self.pipe_lut_var.get() and ncube) else "") + "。",
                    "action_text": "检查 SD 卡并继续",
                    "action": "update_check",
                }
            if step == 1:
                return {
                    "title": "写入运行文件到 SD 卡",
                    "body": "点击下方按钮后，会先显示「将要写入 / 替换 / 删除的文件清单」，确认后程序会自动：\n\n"
                            "1. 把卡上将被覆盖的文件备份到电脑；\n"
                            "2. 写入新的 GX9LDR.BIN 和 NOVAUI.BIN" +
                            (f"（以及 {ncube} 个 LUT）" if (self.pipe_lut_var.get() and ncube) else "") + "；\n"
                            "3. 写完后自动逐个核对，失败会自动还原。\n\n"
                            "写入时不要拔卡、不要断开读卡器。",
                    "action_text": "查看清单并写入 SD 卡",
                    "action": "update_write",
                }
            return {
                "title": "相机冷启动验收",
                "body": "现在把卡插回相机，做最后几步：\n\n"
                        "1. 安全弹出 SD 卡（Windows 任务栏右下角「安全删除硬件」）。\n"
                        "2. 把 SD 卡插回相机。\n"
                        "3. 取出电池等约 30 秒，再装回电池开机（必须拔电池冷启动）。\n"
                        "4. 取景约 1 秒后，长按 MENU/SET 0.5 秒 → 看到 NOVA GX9 菜单 = 成功！\n"
                        "5. 长按 AF/AE 0.6 秒 → 看到 LUT 浮窗 = 成功！\n\n"
                        "如果长按 MENU/SET 没有任何反应（还是原厂界面）：说明这台相机还没解锁，"
                        "点下面「返回开始页」重新选「原厂机首次安装」。",
                "action_text": "✅ 我看到 NOVA 菜单了，完成",
                "action": "finish_update",
                "secondary": ("没看到菜单 / 返回开始页", lambda: self._pipe_show_run(False)),
            }
        # install mode
        if step == 0:
            return {
                "title": "确认相机与 SD 卡",
                "body": "目标存储卡：" + tdesc + "\n\n"
                        "开始前请逐项确认（必须同时满足）：\n"
                        "□ 相机是 Panasonic Lumix DC-GX9 / GX7 Mark III（MC282）\n"
                        "□ 相机菜单「设置 → 版本显示」显示 Ver. 1.5（低于 1.5 不要继续）\n"
                        "□ 电池满电（刷写固件全程不能断电）\n"
                        "□ 已把 SD 卡里的照片备份到电脑，并在相机里格式化过这张 SD 卡\n"
                        "□ 相机模式转盘拨到 P，SD 卡插在相机里，读卡器连好电脑\n\n"
                        "全部确认后点下面按钮，开始第 2 步。",
                "action_text": "我已确认，开始第 2 步",
                "action": "install_confirm",
            }
        if step == 1:
            return {
                "title": "在相机上导出原始数据",
                "body": "现在操作相机（跟着按一遍）：\n\n"
                        "1. 关机，插入 SD 卡，模式转盘拨到 P。\n"
                        "2. 同时按住 [右方向键 WB] + [回放键 ▶] + [AF/AE LOCK] 不放，再拨电源开关开机（进入 service mode，黑屏正常）。\n"
                        "3. 开机后松开所有按键，按 [MENU/SET] 打开服务菜单（第一屏是信息页，不是菜单）。\n"
                        "4. 翻到扳手（设置）页最后一页（4/4），选择「ROM BACKUP」。\n"
                        "5. 选择「DSC → SD」。\n"
                        "6. 等完成后关机，取出 SD 卡，插到电脑读卡器。\n\n"
                        "然后点下面按钮：程序会读取卡上的 GX9F.TXT / GX9A.TXT / GX9U.TXT，并永久备份到电脑。",
                "action_text": "已导出，读取并备份到电脑",
                "action": "install_backup_eeprom",
            }
        if step == 2:
            return {
                "title": "生成解锁文件并写入 SD 卡",
                "body": "程序会自动完成下面的文件操作，你只需要点按钮确认：\n\n"
                        "1. 检查你的原厂 GX9F.TXT（确认是未解锁状态 0x00）；\n"
                        "2. 生成解锁版 GX9F.TXT（只改 1 个字节）；\n"
                        "3. 把解锁版 GX9F.TXT + 原版 GX9A.TXT + 原版 GX9U.TXT 写入 SD 卡根目录。\n\n"
                        "写入前自动备份卡上原有文件；写入后自动核对，失败会自动还原。\n"
                        "这三个文件包含你这台相机独有的数据，不要外传。",
                "action_text": "生成解锁文件并写入 SD 卡",
                "action": "install_prepare_trio",
            }
        if step == 3:
            return {
                "title": "在相机上写回解锁状态",
                "body": "把 SD 卡插回相机，完成解锁写回：\n\n"
                        "1. 关机，插入 SD 卡，模式转盘拨到 P，电池满电。\n"
                        "2. 同时按住 [右方向键 WB] + [回放键 ▶] + [AF/AE LOCK] 不放，再拨电源开关开机（进入 service mode，黑屏正常）。\n"
                        "3. 开机后松开按键，按 [MENU/SET] 打开服务菜单（第一屏是信息页，不是菜单），翻到扳手（设置）页最后一页（4/4）。\n"
                        "4. 选择「ROM BACKUP」→「SDALL → DSC(FORCE)」（不要选只校验、不写入的「SDALL → DSC(ID CHECK)」），等待写回完成（不要断电/拔卡）。\n"
                        "5. 写回完成后关机，取出 SD 卡，插回电脑读卡器。\n\n"
                        "完成后点下面按钮：程序会先备份，再删除 SD 卡上的 GX9F.TXT / GX9A.TXT / GX9U.TXT"
                        "（电脑里的母版永久保留）。",
                "action_text": "已写回相机 → 清理 SD 卡并继续",
                "action": "install_delete_trio",
            }
        if step == 4:
            return {
                "title": "写入修改版引导固件",
                "body": "程序将把分享包里的修改版引导固件写入 SD 卡根目录：\n\n"
                        "• 首次安装-引导层/GX9__V15.bin\n\n"
                        "⚠ 必须是「首次安装-引导层」文件夹里的这个文件，不是「官方固件」文件夹里的原厂固件。\n"
                        "写入前自动备份，写完后自动核对；卡根其他 .bin 文件请先移走（程序会检查）。",
                "action_text": "写入引导固件到 SD 卡",
                "action": "install_write_boot",
            }
        if step == 5:
            return {
                "title": "在相机上刷写 Ver 1.6",
                "body": "现在在相机上刷写（约 2 分钟，务必照做）：\n\n"
                        "1. 确认相机已关机，电池满电，把 SD 卡插回相机（卡根只有 GX9__V15.bin）。\n"
                        "2. 只按住 [回放键 ▶] 不放，再拨电源开关开机（不要按其他键）。\n"
                        "3. 屏幕出现「Ver. 1.6」更新提示 → 按屏幕提示确认更新。\n"
                        "4. 等待进度条走完，期间不要断电、不要关机、不要拔卡、不要碰任何按键。\n"
                        "5. 相机会自动重启；重启后菜单「版本显示」仍显示 Ver. 1.5 是正常的。\n"
                        "6. 关机，取出 SD 卡，插回电脑读卡器。\n\n"
                        "确认已经刷写完成并正常重启后，点下面按钮：程序会删除卡上的 GX9__V15.bin，避免以后开机又弹更新提示。",
                "action_text": "刷写完成 → 删除固件文件并继续",
                "action": "install_delete_boot",
            }
        if step == 6:
            return {
                "title": "写入运行程序到 SD 卡",
                "body": "程序将把运行程序写入 SD 卡根目录：\n\n"
                        "• GX9LDR.BIN（NOVA 主程序）\n"
                        "• NOVAUI.BIN（界面文件）" +
                        (f"\n• 分享包里的 {ncube} 个胶片 LUT（放到 LUTS/ 文件夹）" if (self.pipe_lut_var.get() and ncube) else "") +
                        "\n\n点击下方按钮后先显示写入清单，确认后自动备份、写入并核对；失败会自动还原。",
                "action_text": "查看清单并写入运行程序",
                "action": "install_write_runtime",
            }
        return {
            "title": "冷启动并验收",
            "body": "最后几步：\n\n"
                    "1. 安全弹出 SD 卡，插回相机。\n"
                    "2. 取出电池等约 30 秒，再装回电池开机（必须拔电池冷启动）。\n"
                    "3. 取景约 1 秒后，长按 MENU/SET 0.5 秒 → 看到 NOVA GX9 菜单。\n"
                    "4. 长按 AF/AE 0.6 秒 → 看到 LUT 浮窗。\n"
                    "5. 需要极简 HUD：NOVA 菜单 → 显示 → 极简取景 HUD。\n\n"
                    "看到菜单和浮窗后，点下面按钮完成安装。没看到的话，先检查是否真的拔电池 30 秒冷启动、"
                    "卡根是否有 GX9LDR.BIN 和 NOVAUI.BIN。",
            "action_text": "✅ 我看到 NOVA 菜单了，完成安装",
            "action": "finish_install",
        }

    def _pipe_draw_progress(self) -> None:
        cv = getattr(self, "pipe_progress_canvas", None)
        if cv is None:
            return
        w = max(120, cv.winfo_width() or 1100)
        h = max(6, cv.winfo_height() or 8)
        cv.delete("all")
        _draw_round_rect(cv, 0, 0, w, h, h / 2.0, "#24344F", "", 1)
        pct = max(0.0, min(100.0, float(getattr(self, "_pipe_progress_pct", 0.0))))
        if pct > 0:
            fw = max(float(h), w * pct / 100.0)
            _draw_round_rect(cv, 0, 0, fw, h, h / 2.0, "#38BDF8", "", 1)

    def _pipe_render(self) -> None:
        if not hasattr(self, "pipe_run_frame"):
            return
        mode = self.pipe.get("mode")
        if not mode:
            self._pipe_show_run(False)
            return
        self._pipe_show_run(True)
        steps = PIPE_UPDATE_STEPS if mode == "update" else PIPE_INSTALL_STEPS
        completed = set(int(x) for x in self.pipe.get("completed", []))
        step = int(self.pipe.get("step", 0))
        self._pipe_render_progress(steps, completed, step)
        if hasattr(self, "pipe_progress_canvas"):
            self._pipe_progress_pct = min(100.0, 100.0 * len(completed) / max(1, len(steps)))
            self._pipe_draw_progress()
        if hasattr(self, "pipe_run_title_var"):
            self.pipe_run_title_var.set(
                "更新流水线 · 已解锁机只写 SD 卡" if mode == "update"
                else "安装流水线 · 全新原厂机首次安装")
        if hasattr(self, "pipe_run_summary_var"):
            rep = getattr(self, "last_asset_report", None) or {}
            fi = rep.get("first_install") or {}
            files_ok = bool(rep.get("overall_runtime_ok")) and (
                mode == "update" or bool(fi.get("ready")))
            cube_n = self._pipe_cube_count()
            lut_txt = (f"同时安装 LUT：{cube_n} 个" if (self.pipe_lut_var.get() and cube_n)
                       else "不安装 LUT")
            self.pipe_run_summary_var.set(
                f"分享包文件：{'✅ 就绪' if files_ok else '⚠ 待检查'}　·　"
                f"目标卡：{self._pipe_target_desc()}　·　{lut_txt}")
        secondary = None
        if step >= len(steps):
            kicker = f"全部完成 · 共 {len(steps)} 步"
            title, body = self._pipe_done_content(mode)
            action_text = "再安装一张 SD 卡（重新开始）"
            action = "restart_done"
        else:
            kicker = f"第 {step + 1} 步 / 共 {len(steps)} 步 · 当前步骤"
            info = self._pipe_step_content(mode, step)
            title, body = info["title"], info["body"]
            action_text, action = info["action_text"], info["action"]
            secondary = info.get("secondary")
        done_all = (step >= len(steps))
        if hasattr(self, "pipe_step_card"):
            if hasattr(self.pipe_step_card, "set_colors"):
                self.pipe_step_card.set_colors(outline=(GREEN if done_all else BLUE))
            else:
                self.pipe_step_card.configure(highlightbackground=(GREEN if done_all else BLUE))
        if hasattr(self, "pipe_kicker_badge"):
            kb = "#ECFDF3" if done_all else "#E8F1FF"
            kb_out = "#BBF7D0" if done_all else "#D6E6FF"
            if hasattr(self.pipe_kicker_badge, "set_colors"):
                self.pipe_kicker_badge.set_colors(fill=kb, outline=kb_out)
            else:
                self.pipe_kicker_badge.configure(bg=kb)
            self.pipe_kicker_label.configure(bg=kb, fg=(GREEN if done_all else BLUE_DARK))
        self.pipe_step_kicker_var.set(kicker)
        self.pipe_step_title_var.set(title)
        self.pipe_step_body_var.set(body)
        self.pipe_feedback_var.set(self.pipe.get("last_note") or "")
        self.pipe_feedback_label.configure(fg=(GREEN if done_all else BLUE_DARK))
        self.pipe_action_btn.configure(
            text=action_text,
            command=lambda k=action: self._pipe_dispatch(k),
            state=("disabled" if self.busy else "normal"),
        )
        if secondary:
            self.pipe_secondary_btn.configure(text=secondary[0], command=secondary[1], state="normal")
            self.pipe_secondary_btn.pack(anchor="w", pady=(6, 0))
        else:
            self.pipe_secondary_btn.pack_forget()

    def _pipe_mark_step(self, idx: int, note: str = "") -> None:
        comp = set(int(x) for x in self.pipe.get("completed", []))
        comp.add(int(idx))
        self.pipe["completed"] = sorted(comp)
        self.pipe["step"] = int(idx) + 1
        self.pipe["last_note"] = note
        self._pipe_save_state()
        self._pipe_render()

    def _pipe_run_bg(self, desc: str, fn: Callable[[], object], on_ok: Callable[[object], None]) -> None:
        def wrapped_ok(res):
            self.pipe_action_btn.configure(state="normal")
            on_ok(res)

        def on_err(exc: Exception):
            self._set_status("操作失败")
            messagebox.showerror("操作失败", str(exc), parent=self.root)
            self._pipe_render()

        self.pipe_action_btn.configure(state="disabled")
        self.run_bg(desc, fn, wrapped_ok, on_err)

    def _pipe_confirm(self, title: str, lines: list[str], ok_text: str = "确认继续") -> bool:
        dlg = tk.Toplevel(self.root)
        dlg.title(title)
        dlg.configure(bg=BG)
        dlg.transient(self.root)
        dlg.grab_set()
        dlg.geometry("900x620")
        frm = tk.Frame(dlg, bg=BG)
        frm.pack(fill="both", expand=True, padx=16, pady=14)
        _label(frm, title, 13, True, TEXT, BG).pack(anchor="w", pady=(0, 8))
        tf = tk.Frame(frm, bg="#ffffff", highlightbackground=CARD_BORDER, highlightthickness=1)
        tf.pack(fill="both", expand=True)
        txt = tk.Text(tf, height=18, width=88, wrap="word", bg="#ffffff", fg=TEXT,
                      font=_font(9), relief="flat", bd=0, padx=10, pady=8)
        sb = ttk.Scrollbar(tf, orient="vertical", command=txt.yview)
        txt.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        txt.pack(side="left", fill="both", expand=True)
        txt.insert("1.0", "\n".join(lines))
        txt.configure(state="disabled")
        _label(frm, "点击确认后才会开始；所有写卡都会先自动备份到电脑，写入后自动核对，失败自动还原。",
               8, False, MUTED, BG).pack(anchor="w", pady=(8, 6))
        result = {"ok": False}

        def on_ok():
            result["ok"] = True
            dlg.destroy()

        btns = tk.Frame(frm, bg=BG)
        btns.pack(fill="x")
        _btn(btns, "取消", dlg.destroy, "secondary").pack(side="right")
        _btn(btns, ok_text, on_ok, "primary").pack(side="right", padx=8)
        dlg.bind("<Escape>", lambda _e: dlg.destroy())
        self.root.wait_window(dlg)
        return result["ok"]

    def _pipe_plan_lines(self, label: str, plan: card.CardPlan) -> list[str]:
        pv = service.preview_plan(plan)
        out = [f"【{label}】"]
        if plan.is_noop:
            out.append("  已经是最新，无需改动。")
        else:
            for r in pv["rows"]:
                sha = (r.get("sha256") or "")[:16]
                if r["operation"] == "删除":
                    out.append(f"  删除  {r['rel']}（原文件 {_fmt_size(r.get('old_size'))}）")
                else:
                    out.append(f"  {r['operation']}  {r['rel']}  {_fmt_size(r.get('size'))}  校验码 {sha}…")
        for n in pv.get("notes", []):
            out.append("  · " + n)
        for w in pv.get("warnings", []):
            out.append("  ⚠ " + w)
        return out

    def _pipe_apply_plans(self, mode: str, step_idx: int,
                          upgrade_plan: card.CardPlan, lut_plan: Optional[card.CardPlan]) -> None:
        lines: list[str] = ["SD 卡：" + self._pipe_target_desc(), ""]
        lines += self._pipe_plan_lines("运行程序", upgrade_plan)
        if lut_plan is not None:
            lines.append("")
            lines += self._pipe_plan_lines("胶片 LUT", lut_plan)
        if upgrade_plan.is_noop and (lut_plan is None or lut_plan.is_noop):
            service.cleanup_plan(upgrade_plan)
            if lut_plan is not None:
                service.cleanup_plan(lut_plan)
            messagebox.showinfo("无需写入", "SD 卡上的文件已经是最新，不用改动。", parent=self.root)
            self._pipe_mark_step(step_idx, "文件已经是最新，无需写入")
            return
        if not self._pipe_confirm("确认写入 SD 卡", lines, ok_text="自动备份并写入"):
            service.cleanup_plan(upgrade_plan)
            if lut_plan is not None:
                service.cleanup_plan(lut_plan)
            return

        def job():
            out = {"ok": True, "message": "", "lines": []}
            try:
                for label, plan in (("运行程序", upgrade_plan), ("胶片 LUT", lut_plan)):
                    if plan is None:
                        continue
                    if plan.is_noop:
                        out["lines"].append(f"{label}：已经是最新，无需改动")
                        continue
                    res = service.apply_plan(plan, confirmed=True,
                                             backup_root=default_backup_root(), logger=self.logger)
                    if not res.ok:
                        out["ok"] = False
                        out["message"] = f"{label}写入失败：{res.message}"
                        return out
                    out["lines"].append(f"{label}：写入完成并核对通过（{len(res.actions)} 项）")
                return out
            finally:
                service.cleanup_plan(upgrade_plan)
                if lut_plan is not None:
                    service.cleanup_plan(lut_plan)

        def done(out):
            if not out.get("ok"):
                messagebox.showwarning("写入没有完成", out.get("message") or "写入失败，SD 卡已自动还原。",
                                       parent=self.root)
                self._pipe_render()
                return
            self._pipe_mark_step(step_idx, "；".join(out.get("lines", [])))

        self._pipe_run_bg("写入 SD 卡（先备份，再写入并核对）", job, done)

    def _pipe_write_runtime(self, mode: str) -> None:
        if self.busy:
            return
        t = self._pipe_require_target()
        if t is None:
            return
        ap = self._current_assets()
        step_idx = 1 if mode == "update" else 6
        with_luts = bool(self.pipe_lut_var.get() and ap.cubes_dir and Path(ap.cubes_dir).is_dir())

        def build(allow_unknown: bool) -> None:
            try:
                upgrade_plan = service.build_upgrade_plan(
                    t, ap, clean_legacy=True, include_prebaked_luts=False,
                    allow_unknown_runtime=allow_unknown, logger=self.logger)
            except SafetyError as exc:
                if not allow_unknown and "不在已知列表中" in str(exc):
                    if messagebox.askyesno("认不出的主程序版本",
                                           f"{exc}\n\n如果这是你自己编译的版本，可以继续写入。是否继续？",
                                           parent=self.root):
                        build(True)
                    return
                messagebox.showerror("无法生成写卡计划", str(exc), parent=self.root)
                return
            except Exception as exc:
                messagebox.showerror("无法生成写卡计划", str(exc), parent=self.root)
                return

            lut_plan = None
            if with_luts:
                try:
                    lut_plan = service.build_lut_plan(t, cubes_dir=ap.cubes_dir, size=17,
                                                      overwrite=False, logger=self.logger)
                except SafetyError as exc:
                    if "冲突" in str(exc):
                        if messagebox.askyesno("LUT 位置冲突",
                                               f"{exc}\n\n是否替换 SD 卡上已有的 LUT？（会先备份旧文件）",
                                               parent=self.root):
                            try:
                                lut_plan = service.build_lut_plan(t, cubes_dir=ap.cubes_dir, size=17,
                                                                  overwrite=True, logger=self.logger)
                            except Exception as exc2:
                                service.cleanup_plan(upgrade_plan)
                                messagebox.showerror("LUT 写入计划失败", str(exc2), parent=self.root)
                                return
                        # 不替换则只写运行程序，跳过 LUT
                    else:
                        service.cleanup_plan(upgrade_plan)
                        messagebox.showerror("LUT 写入计划失败", str(exc), parent=self.root)
                        return
                except Exception as exc:
                    service.cleanup_plan(upgrade_plan)
                    messagebox.showerror("LUT 写入计划失败", str(exc), parent=self.root)
                    return
            self._pipe_apply_plans(mode, step_idx, upgrade_plan, lut_plan)

        build(False)

    def _pipe_update_check(self) -> None:
        if self.busy:
            return
        t = self._pipe_require_target()
        if t is None:
            return

        def job():
            return scan_card(t.info)

        def done(sc):
            self._apply_scan_result(sc)
            if sc.primary_mode == "unfinished_transaction":
                messagebox.showwarning(
                    "SD 卡上有上次写卡没完成的标记",
                    "请先到「回滚与恢复」点「恢复到最近一次写卡前…」处理，再回来一键安装。", parent=self.root)
                self._pipe_render()
                return
            self._pipe_mark_step(0, f"SD 卡检查完成：{sc.headline}")

        self._pipe_run_bg("检查 SD 卡", job, done)

    def _pipe_install_backup_eeprom(self) -> None:
        if self.busy:
            return
        t = self._pipe_require_target()
        if t is None:
            return

        def job():
            return guide.backup_eeprom_master(t.root, default_backup_root(), logger=self.logger)

        def done(res):
            self.pipe["master_dir"] = res.get("dir")
            self._pipe_save_state()
            self._pipe_mark_step(1, f"原始数据已备份到电脑：{res.get('dir')}")

        try:
            self._pipe_run_bg("读取并备份相机原始数据", job, done)
        except Exception:
            self._pipe_render()
            raise

    def _pipe_install_prepare_trio(self) -> None:
        if self.busy:
            return
        t = self._pipe_require_target()
        if t is None:
            return
        md = self.pipe.get("master_dir") or self.session.state.get("master_dir") or ""
        if not md or not Path(str(md)).is_dir():
            md = filedialog.askdirectory(title="选择电脑里的相机原始数据备份文件夹", parent=self.root)
            if not md:
                return
            self.pipe["master_dir"] = md
            self._pipe_save_state()
        ps = self.asset_vars[policy.POLICY_SCRIPT_NAME].get().strip()
        if not ps or not Path(ps).is_file():
            ps = filedialog.askopenfilename(
                title=f"选择解锁脚本（首次安装-引导层/{policy.POLICY_SCRIPT_NAME}）", parent=self.root)
            if not ps:
                return
            self.asset_vars[policy.POLICY_SCRIPT_NAME].set(ps)
        lines = [
            "SD 卡：" + self._pipe_target_desc(),
            f"相机原始数据备份：{md}",
            f"解锁脚本：{ps}",
            "",
            "将执行：",
            "  1) 检查原厂 GX9F.TXT 并生成解锁版（只改 1 个字节）；",
            "  2) 把解锁版 GX9F.TXT + 原版 GX9A.TXT + 原版 GX9U.TXT 写入 SD 卡根目录；",
            "  3) 写入前自动备份，写完自动核对，失败自动还原。",
            "",
            "⚠ 这三个文件包含你这台相机独有的数据，不要外传。",
        ]
        if not self._pipe_confirm("生成解锁文件并写入 SD 卡", lines, ok_text="生成并写入 SD 卡"):
            self._pipe_render()
            return

        def job():
            return guide.prepare_unlocked_trio(t, md, ps, confirmed=True,
                                                backup_root=default_backup_root(), logger=self.logger)

        def done(res):
            if not res.get("ok"):
                messagebox.showwarning("第 3 步没有完成", res.get("message", "写入失败"), parent=self.root)
                self._pipe_render()
                return
            self._pipe_mark_step(2, res.get("message", "解锁版三件套已写入 SD 卡"))

        self._pipe_run_bg("生成解锁文件并写入 SD 卡", job, done)

    def _pipe_install_delete_trio(self) -> None:
        if self.busy:
            return
        t = self._pipe_require_target()
        if t is None:
            return
        lines = [
            "SD 卡：" + self._pipe_target_desc(),
            "",
            "请确认：你已经在相机服务菜单完成「ROM BACKUP → SDALL→DSC(FORCE)」写回，并且相机已关机取卡、把卡插回电脑。",
            "",
            "点确认后，程序会先备份，再删除 SD 卡上的 GX9F.TXT / GX9A.TXT / GX9U.TXT。",
            "电脑里的原始数据母版不会被删除。",
        ]
        if not self._pipe_confirm("确认已写回相机 → 清理卡上数据文件", lines, ok_text="已写回，删除并继续"):
            self._pipe_render()
            return

        def job():
            return guide.delete_trio_from_card(t, confirmed=True,
                                                backup_root=default_backup_root(), logger=self.logger)

        def done(res):
            if not res.get("ok"):
                messagebox.showwarning("清理没有完成", res.get("message", "删除失败"), parent=self.root)
                self._pipe_render()
                return
            self._pipe_mark_step(3, res.get("message", "SD 卡上的三件套已清理"))

        self._pipe_run_bg("清理 SD 卡上的三件套", job, done)

    def _pipe_install_write_boot(self) -> None:
        if self.busy:
            return
        t = self._pipe_require_target()
        if t is None:
            return
        fw = self.asset_vars["GX9__V15.bin"].get().strip()
        if not fw or not Path(fw).is_file():
            fw = filedialog.askopenfilename(
                title="选择修改版引导固件（首次安装-引导层/GX9__V15.bin）", parent=self.root)
            if not fw:
                return
            self.asset_vars["GX9__V15.bin"].set(fw)
        chk = assets.check_file("GX9__V15.bin", Path(fw))
        if not chk.ok or chk.anchor is None or chk.anchor.kind != "boot":
            messagebox.showerror(
                "引导固件不对",
                "这个文件不是修改版引导固件。\n请选择「首次安装-引导层/GX9__V15.bin」"
                "（不是「官方固件」文件夹里的那个）。\n\n" + chk.message, parent=self.root)
            return
        lines = [
            "SD 卡：" + self._pipe_target_desc(),
            f"引导固件：{fw}",
            f"大小：{_fmt_size(chk.size)}　SHA-256：{chk.sha256 or '—'}",
            "文件核对：通过（修改版引导固件）",
            "",
            "将把引导固件写入 SD 卡根目录（先备份，写完核对）。",
            "⚠ 写卡后请在相机上按住回放键 ▶ 开机，确认 Ver. 1.6 更新（约 2 分钟）；程序不会自动刷写相机。",
        ]
        if not self._pipe_confirm("第 5 步：写入修改版引导固件到 SD 卡", lines, ok_text="写入引导固件"):
            self._pipe_render()
            return

        def job():
            return guide.write_boot_firmware(t, fw, confirmed=True,
                                              backup_root=default_backup_root(), logger=self.logger)

        def done(res):
            if not res.get("ok"):
                messagebox.showwarning("引导固件写入没有完成", res.get("message", "写入失败"), parent=self.root)
                self._pipe_render()
                return
            self._pipe_mark_step(4, "修改版引导固件已写入 SD 卡，等待相机刷写")

        self._pipe_run_bg("写入修改版引导固件到 SD 卡", job, done)

    def _pipe_install_delete_boot(self) -> None:
        if self.busy:
            return
        t = self._pipe_require_target()
        if t is None:
            return
        lines = [
            "SD 卡：" + self._pipe_target_desc(),
            "",
            "请确认：你已经在相机上按住回放键 ▶ 开机，看到了 Ver. 1.6 更新提示并确认，"
            "进度条走完约 2 分钟，相机已自动重启并能正常开机。",
            "",
            "点确认后，程序会先备份，再删除 SD 卡上的 GX9__V15.bin（避免以后开机又提示更新）。",
            "（重启后菜单「版本显示」仍显示 Ver. 1.5 是正常的。）",
        ]
        if not self._pipe_confirm("确认已刷写完成 → 删除固件文件", lines, ok_text="已刷写完成，删除并继续"):
            self._pipe_render()
            return

        def job():
            return guide.delete_boot_firmware(t, confirmed=True,
                                               backup_root=default_backup_root(), logger=self.logger)

        def done(res):
            if not res.get("ok"):
                messagebox.showwarning("删除固件文件没有完成", res.get("message", "删除失败"), parent=self.root)
                self._pipe_render()
                return
            self._pipe_mark_step(5, "引导固件文件已删除，准备写入运行程序")

        self._pipe_run_bg("删除已经用完的固件文件", job, done)

    def _pipe_finish(self, idx: int, note: str) -> None:
        self._pipe_mark_step(idx, note)

    def _pipe_restart(self) -> None:
        if self.busy:
            messagebox.showinfo("请稍候", "上一个操作还在进行中，请等它完成。", parent=self.root)
            return
        if not messagebox.askyesno("重新开始",
                                   "确定清空当前安装进度、回到开始页面吗？\n不会改动 SD 卡，也不会删除电脑里的备份。",
                                   parent=self.root):
            return
        self.pipe = {"mode": None, "step": 0, "completed": [], "master_dir": None, "last_note": ""}
        self.session.state.pop("pipeline", None)
        self.session.save()
        self._pipe_show_run(False)
        self._pipe_render()
        self._set_status("已回到开始页面")

    def _pipe_dispatch(self, action: str) -> None:
        if action == "restart_done":
            self._pipe_restart()
            return
        mapping = {
            "update_check": self._pipe_update_check,
            "update_write": lambda: self._pipe_write_runtime("update"),
            "finish_update": lambda: self._pipe_finish(2, "更新完成，验收通过"),
            "install_confirm": lambda: self._pipe_mark_step(0, "已确认相机准备就绪"),
            "install_backup_eeprom": self._pipe_install_backup_eeprom,
            "install_prepare_trio": self._pipe_install_prepare_trio,
            "install_delete_trio": self._pipe_install_delete_trio,
            "install_write_boot": self._pipe_install_write_boot,
            "install_delete_boot": self._pipe_install_delete_boot,
            "install_write_runtime": lambda: self._pipe_write_runtime("install"),
            "finish_install": lambda: self._pipe_finish(7, "首次安装完成，验收通过"),
        }
        fn = mapping.get(action)
        if fn is not None:
            fn()


class _NullLoggerBridge:
    """quiet 模式：不写日志文件，只把日志送到界面日志页。"""

    path = "（当前没有写日志文件）"

    def __init__(self, sink=None):
        self._sink = sink

    def _emit(self, level: str, msg: str) -> None:
        if self._sink is not None:
            try:
                self._sink(level, msg)
            except Exception:
                pass

    def info(self, msg: str) -> None:
        self._emit("信息", msg)

    def warn(self, msg: str) -> None:
        self._emit("警告", msg)

    def error(self, msg: str) -> None:
        self._emit("错误", msg)

    def close(self) -> None:
        pass
