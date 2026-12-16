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
from . import assets, card, guide, lut, policy, selftest, service, usb_driver, winvol
from .errors import Gx9ToolError, SafetyError
from .logutil import ToolLogger, default_backup_root
from .scan import scan_card

try:  # 允许在无图形环境导入本模块（CLI 不依赖 tkinter）
    import tkinter as tk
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
    4: "在相机工程菜单里选择 ROM BACKUP → SD→DSC，把解锁状态写回相机；完成后由程序帮你删除 SD 卡上的三个文件。",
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
    return tk.Button(parent, text=text, command=command, cursor="hand2", **kw)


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
        self.zadig_candidate: Optional[usb_driver.ZadigCandidate] = None
        self.session = guide.GuideSession(session_path)
        self.guide_selected_step = min(int(self.session.state.get("current_step", 1) or 1), 6)
        self.current_page = "selfcheck"
        self.current_scroll: Optional[ScrollFrame] = None
        self.update_subtab = "upgrade"

        self.root.title(f"{APP_NAME} v{VERSION} — NOVA GX9 部署助手")
        self.root.geometry("1180x870")
        self.root.minsize(1040, 740)
        self.root.configure(bg=BG)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        if quiet:
            self.logger = _NullLoggerBridge(sink=self._log_sink)
        else:
            self.logger = ToolLogger(log_dir=Path(log_dir) if log_dir else None, sink=self._log_sink)

        self._build_style()
        self._build_layout()
        self._build_pages()

        self._load_assets_into_vars(service.guess_default_assets())
        self._refresh_selfcheck_cards_from_vars()
        self.refresh_volumes(initial=True)
        self.refresh_guide_view()
        self._show_page("selfcheck")
        self._show_update_subtab("upgrade")

        self._append_log("信息", f"欢迎使用 {APP_NAME} v{VERSION}。先点“查找存储卡”选目标卡，再运行“电脑端自检”。")
        self._append_log("信息", "所有写卡都会先让你确认并自动备份，写完会核对，失败会自动还原；相机上的写回和刷机不会自动执行。")
        self._set_status("就绪 · 先运行电脑端自检")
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
        header.pack(fill="x", padx=16, pady=(12, 4))
        _label(header, APP_NAME, 24, True, TEXT, BG).pack(side="left")
        _label(header, f"v{VERSION} · NOVA GX9 部署助手", 10, False, MUTED, BG).pack(
            side="left", padx=(14, 0), pady=(12, 0))

        # 2) 顶部导航按钮
        nav = tk.Frame(self.root, bg=BG)
        nav.pack(fill="x", padx=16, pady=(4, 8))
        self.nav_buttons: dict[str, tk.Button] = {}
        for name, title in (
            ("selfcheck", "电脑端自检"),
            ("update", "更新 SD 卡"),
            ("first", "首次安装准备"),
            ("recovery", "回滚与恢复"),
            ("usb", "USB 驱动"),
            ("help", "使用说明"),
        ):
            b = tk.Button(nav, text=title, command=lambda n=name: self._show_page(n), cursor="hand2",
                          font=_font(10, True), relief="flat", bd=0, highlightthickness=0, padx=16, pady=7)
            b.pack(side="left", padx=(0, 8))
            self.nav_buttons[name] = b

        # 3) 目标存储卡行
        tf = tk.Frame(self.root, bg=BG)
        tf.pack(fill="x", padx=16, pady=(0, 8))
        _label(tf, "目标存储卡", 10, True, TEXT, BG).pack(side="left", padx=(0, 10))
        self.card_var = tk.StringVar(value=PLACEHOLDER_CARD)
        self.card_combo = ttk.Combobox(tf, textvariable=self.card_var, state="readonly", font=_font(10), height=14)
        self.card_combo.pack(side="left", fill="x", expand=True, padx=(0, 8), ipady=3)
        self.card_combo.bind("<<ComboboxSelected>>", self._on_card_selected)
        _btn(tf, "查找存储卡", self.find_cards_clicked, "secondary").pack(side="left")

        # 4) 主内容 + 底部日志（可拖动分隔条）
        self.paned = tk.PanedWindow(self.root, orient="vertical", bg=BG, sashwidth=6, sashrelief="flat",
                                    bd=0, sashpad=0, showhandle=False)
        self.paned.pack(fill="both", expand=True, padx=10, pady=(0, 2))
        self.page_host = tk.Frame(self.paned, bg=BG)
        self.pane_log = self._build_log_panel()
        self.paned.add(self.page_host, stretch="always", minsize=360)
        self.paned.add(self.pane_log, stretch="never", minsize=120, height=165)

        # 5) 底部状态栏 + 进度条
        bar = tk.Frame(self.root, bg=BG)
        bar.pack(fill="x", padx=16, pady=(0, 8))
        self.status_var = tk.StringVar(value="就绪 · 先运行电脑端自检")
        _label(bar, textvariable=self.status_var, size=9, fg=MUTED, bg=BG).pack(side="left")
        self.progress = ttk.Progressbar(bar, mode="determinate", length=150, maximum=100)
        self.progress.pack(side="right")

    def _init_sash(self) -> None:
        if self.closed:
            return
        try:
            h = self.paned.winfo_height()
            if h > 320:
                self.paned.sash_place(0, 0, h - 165)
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
            ("selfcheck", self._build_page_selfcheck),
            ("update", self._build_page_update),
            ("first", self._build_page_first_install),
            ("recovery", self._build_page_recovery),
            ("usb", self._build_page_usb),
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

    # ------------------------------------------------------------------ 页面 1：电脑端自检

    def _build_page_selfcheck(self, p: "tk.Frame") -> None:
        _label(p, "电脑端自检", 20, True, TEXT, BG).pack(anchor="w", pady=(2, 0))
        _label(p, "先检查程序文件和目标存储卡，再开始写卡。这里只是检查，不会改动任何文件。"
                 "适用于 DC-GX9 / GX7 Mark III，官方固件 v1.5。",
               10, False, MUTED, BG, wraplength=1080).pack(anchor="w", pady=(4, 10))

        self.target_status_var = tk.StringVar(
            value="目标卡：尚未选择。请先点击“查找存储卡”，核对盘符、卷标与容量。")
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
            for text, cmd, kind in buttons_spec.get(sid, []):
                b = _btn(body, text, cmd, kind, small=len(buttons_spec.get(sid, [])) > 1)
                b.pack(fill="x", pady=(0, 5))
            _btn(body, "查看详细步骤", lambda s=sid: self._select_guide_step(s), "link").pack(anchor="w", pady=(2, 0))
            self.guide_cards[sid] = {"frame": cf, "status_var": status_var, "status_label": status_lbl}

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
        _label(bC, "先把你自己备份的相机原始数据写回 SD 卡，在相机工程菜单选 ROM BACKUP → SD→DSC 写回；"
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

    # ------------------------------------------------------------------ 页面 5：USB 驱动

    def _build_page_usb(self, p: "tk.Frame") -> None:
        _label(p, "USB 驱动（高级功能）", 20, True, TEXT, BG).pack(anchor="w", pady=(2, 0))
        _label(p, "平时更新 SD 卡、首次安装都不需要这里，也不用把相机连到电脑。只有你要用 service mode 连接相机做高级读取时，"
                  "才需要给相机安装 WinUSB 驱动（用 Zadig）。程序只检查连接状态并帮你启动 Zadig，不会自己安装驱动，也不会修改相机数据。",
               10, False, MUTED, BG, wraplength=1080).pack(anchor="w", pady=(4, 10))

        grid = tk.Frame(p, bg=BG)
        grid.pack(fill="x", pady=(0, 10))
        grid.grid_columnconfigure(0, weight=1, uniform="usbcol")
        grid.grid_columnconfigure(1, weight=1, uniform="usbcol")

        # 左：设备状态
        c1 = _card(grid)
        c1.grid(row=0, column=0, sticky="nsew", padx=(0, 5), pady=0)
        b1 = _card_body(c1, padx=16, pady=14)
        head = tk.Frame(b1, bg=CARD_BG)
        head.pack(fill="x")
        _label(head, "相机连接状态", 12, True, TEXT, CARD_BG).pack(side="left")
        _btn(head, "检查相机是否已连接", self.usb_detect_flow, "secondary", small=True).pack(side="right")
        self.usb_status_head = tk.StringVar(value="尚未检查")
        _label(b1, size=11, bold=True, fg=BLUE_DARK, bg=CARD_BG, wraplength=500, textvariable=self.usb_status_head).pack(anchor="w", pady=(10, 6))
        self.usb_text = tk.Text(b1, height=7, bg=SOFT_BG, fg=TEXT, font=_font(9), wrap="word", relief="flat", bd=0,
                                padx=10, pady=8)
        self.usb_text.insert("1.0", "点上面的按钮检查相机。只有相机进入 service mode 才会被识别：关机、拔掉电池等 10 秒以上，")
        self.usb_text.insert("end", "装回电池，按住 右方向键（WB/→）+ 回放键（▶）+ AF/AE LOCK 不放，再拨电源开关开机，然后用 USB 线连到电脑。")
        self.usb_text.configure(state="disabled")
        self.usb_text.pack(fill="both", expand=True)

        # 右：Zadig 来源与安装编排
        c2 = _card(grid)
        c2.grid(row=0, column=1, sticky="nsew", padx=(5, 0), pady=0)
        b2 = _card_body(c2, padx=16, pady=14)
        _label(b2, "安装 WinUSB 驱动（Zadig）", 12, True, TEXT, CARD_BG).pack(anchor="w")
        _label(b2, "如果电脑上还没有 Zadig，可以把 zadig.exe 放到程序旁边的 tools/zadig 文件夹，或者在下面填写它的位置。",
               9, False, MUTED, CARD_BG, wraplength=500).pack(anchor="w", pady=(6, 8))
        zrow = tk.Frame(b2, bg=CARD_BG)
        zrow.pack(fill="x", pady=(0, 6))
        _label(zrow, "Zadig 程序：", 9, True, TEXT, CARD_BG).pack(side="left", padx=(0, 6))
        self.zadig_var = tk.StringVar()
        tk.Entry(zrow, textvariable=self.zadig_var, font=_font(9), relief="solid", bd=1).pack(side="left", fill="x", expand=True)
        _btn(zrow, "浏览…", self._browse_zadig, "secondary", small=True).pack(side="left", padx=(6, 0))
        self.zadig_info_var = tk.StringVar(value="尚未查找。")
        _label(b2, size=9, fg=MUTED, bg=CARD_BG, wraplength=500, textvariable=self.zadig_info_var).pack(anchor="w", pady=(0, 8))
        r = tk.Frame(b2, bg=CARD_BG)
        r.pack(fill="x", pady=(0, 6))
        _btn(r, "查找 Zadig", self.usb_find_zadig_flow, "secondary", small=True).pack(side="left")
        _btn(r, "从清单下载 Zadig…", self.usb_download_flow, "secondary", small=True).pack(side="left", padx=8)
        _btn(b2, "安装 WinUSB 驱动（启动 Zadig）…", self.usb_install_flow, "primary").pack(fill="x", pady=(2, 8))
        _label(b2, "手动操作也可以：打开 Zadig → Options → List All Devices → 只选相机（04DA:2370）→ 目标驱动选 WinUSB → "
                   "点 Install/Replace Driver。如果相机显示的是其它驱动，不要随便替换。",
               9, False, MUTED, CARD_BG, wraplength=500).pack(anchor="w")

        _label(p, "提示：这里只检查驱动并启动 Zadig，不会连接相机或修改相机里的内容。不知道这是什么功能的话，可以不用管这一页。",
               9, False, MUTED, BG, wraplength=1080).pack(anchor="w", pady=(2, 12))

    # ------------------------------------------------------------------ 页面 6：使用说明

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
            ("更新 SD 卡", [
                "1) 点顶部“查找存储卡”，选好 SD 卡。",
                "2) 在“电脑端自检”点“开始电脑端自检”，确认程序文件和 SD 卡都没问题。",
                "3) 到“更新 SD 卡”点蓝色按钮，看一遍改动清单，勾选确认并输入 GX9。",
                "4) 写完后安全弹出 SD 卡，插回相机。",
                "5) 拔掉电池约 30 秒再装回开机，取景约 1 秒后长按 MENU/SET 半秒以上进入 NOVA GX9；长按 AF/AE 约 0.6 秒打开 LUT 浮窗。",
            ]),
            ("首次安装（6 步）", [
                "01 确认相机型号和固件版本（Ver. 1.5），电池满电；",
                "02 在相机工程菜单 ROM BACKUP → DSC→SD 导出三个数据文件，再用程序备份到电脑；",
                "03 程序生成解锁文件并写回 SD 卡；",
                "04 在相机工程菜单 ROM BACKUP → SD→DSC 写回，完成后删除 SD 卡上的三个文件；",
                "05 程序写入引导固件；在相机上按住回放键 ▶ 开机确认 Ver. 1.6 更新（约 2 分钟），刷完删除 SD 卡上的固件文件；",
                "06 程序写入运行程序；拔掉电池约 30 秒再开机验证。",
            ]),
            ("需要还原时", [
                "· 想暂时不用：拔掉 SD 卡，或者开机时按住 DISP 约 1 秒。",
                "· 想还原 SD 卡：到“回滚与恢复”点“恢复到最近一次写卡前…”。",
                "· 想彻底恢复原厂：准备你备份的相机原始数据，在相机工程菜单里写回，然后刷回官方 v1.5 固件。",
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
                "· 程序不会把固件、LUT 或驱动打包在里面，这些文件需要你自己准备。",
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
        _btn(row, "打开使用说明文档", self._open_readme, "secondary").pack(side="left")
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
                btn.configure(bg="#e5ecf7", fg="#1f4fa8", activebackground=BLUE_SOFT, activeforeground=BLUE_DARK)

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
        p = service.REPO_ROOT / "gx9-tool" / "README.md"
        if not p.is_file():
            p = Path(__file__).resolve().parent.parent / "README.md"
        try:
            if p.is_file() and hasattr(os, "startfile"):
                os.startfile(str(p))  # type: ignore[attr-defined]
            elif p.is_file():
                self._set_status(f"使用说明：{p}")
            else:
                messagebox.showinfo("使用说明", "未找到 README.md；请查看仓库 gx9-tool/README.md。", parent=self.root)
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
                    "自检在临时文件夹里模拟完成：扫描、检查、写卡、备份还原、LUT 转换、驱动状态判断和向导状态。\n"
                    "没有碰真实 SD 卡、相机、驱动或网络。", parent=self.root)
            else:
                lines = "\n".join(f"[FAIL] {s['name']} — {s['detail']}" for s in failed[:12])
                self.logger.warn(f"程序自检有 {len(failed)} 项没有通过")
                self._set_status("程序自检没有通过")
                messagebox.showerror("程序自检没有通过", lines, parent=self.root)

        self.run_bg("离线自检（临时目录假卷）", job, done)

    # ------------------------------------------------------------------ 资产

    def _assets_from_vars(self, vars_map: dict[str, "tk.StringVar"]) -> service.AssetPaths:
        def val(key: str) -> Optional[Path]:
            s = vars_map[key].get().strip()
            return Path(s).expanduser() if s else None

        return service.AssetPaths(
            ldr=val("GX9LDR.BIN"), ui=val("NOVAUI.BIN"), luts=val("NOVALUTS.BIN"),
            bootfw=val("GX9__V15.bin"), luts_dir=val("LUTS_DIR"),
            policy_script=val(policy.POLICY_SCRIPT_NAME),
            official_fw=service.guess_default_assets().official_fw,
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
                text, fg = "未选择（选填）", MUTED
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
                return "未选择（选填）", MUTED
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
            c["status_var"].set(text)
            c["status_label"].configure(fg=fg)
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
                messagebox.showinfo("第 3 步完成", msg + "\n\n下一步：把 SD 卡插回相机，在工程菜单选 ROM BACKUP → SD→DSC 写回。", parent=self.root)
            else:
                messagebox.showwarning("第 3 步没有完成", msg, parent=self.root)

        self.run_bg("生成解锁文件并写入 SD 卡（先备份，再核对）", job, done)

    def guide_step4_flow(self) -> None:
        self._show_page("first")
        self._select_guide_step(4)
        if not messagebox.askyesno(
            "第 4 步：确认已经写回",
            "请确认：你已经在相机工程菜单完成 ROM BACKUP → SD→DSC 写回，并且相机已关机取卡。\n\n"
            "如果还没有完成，请先点“否”去相机上操作。已经完成写回了吗？",
            parent=self.root,
        ):
            return
        self._guide_mark(4, "用户确认相机 SD→DSC 写回完成")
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
            "写卡后请把 SD 卡插回相机，在工程菜单选 ROM BACKUP → SD→DSC 写回；完成后删除 SD 卡上的三个数据文件。",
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
                messagebox.showinfo("相机原始数据写回文件已准备", msg + "\n\n下一步：把 SD 卡插回相机，在工程菜单选 ROM BACKUP → SD→DSC 写回；"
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

    # ------------------------------------------------------------------ USB 驱动

    def _show_usb_status(self, st: usb_driver.DriverStatus) -> None:
        self.usb_status_head.set(st.headline)
        lines = [f"[{st.code}] {st.headline}"]
        if st.detail:
            lines.append(st.detail)
        for h in st.hints:
            lines.append("· " + h)
        _set_text(self.usb_text, "\n".join(lines))

    def usb_detect_flow(self) -> None:
        self.run_bg("检查相机（只读）", lambda: usb_driver.detect_usb_driver(),
                    lambda st: (self._show_usb_status(st), self._set_status("检查完成")))

    def _browse_zadig(self) -> None:
        p = filedialog.askopenfilename(title="选择本地 zadig.exe",
                                       filetypes=[("可执行文件", "*.exe"), ("所有文件", "*.*")], parent=self.root)
        if p:
            self.zadig_var.set(p)

    def usb_find_zadig_flow(self) -> None:
        explicit = self.zadig_var.get().strip() or None

        def job():
            return usb_driver.find_zadig(repo_root=service.REPO_ROOT, explicit=explicit)

        def done(zc):
            self.zadig_candidate = zc
            if zc is None:
                self.zadig_info_var.set("没有找到 Zadig。可以把 zadig.exe 放到程序旁边的 tools/zadig 文件夹，"
                                        "或者点“从清单下载 Zadig…”。")
                self._set_status("没有找到 Zadig")
            else:
                self.zadig_var.set(str(zc.path))
                self.zadig_info_var.set(f"来源：{zc.source}　大小：{zc.size:,} B　校验值：{zc.sha256}")
                self._set_status("找到 Zadig（请自行核对来源和校验值）")

        self.run_bg("查找 Zadig", job, done)

    def usb_install_flow(self) -> None:
        if self.busy:
            messagebox.showinfo("请稍候", "上一个操作还在进行中。", parent=self.root)
            return

        def after_status(st: usb_driver.DriverStatus):
            self._show_usb_status(st)
            if st.code == "ready":
                messagebox.showinfo("驱动已装好", st.headline, parent=self.root)
                return
            if st.code != "missing_driver":
                messagebox.showwarning("当前状态不适合启动 Zadig",
                                       st.headline + "\n\n" + "\n".join(st.hints), parent=self.root)
                return
            explicit = self.zadig_var.get().strip() or None
            try:
                zc = usb_driver.find_zadig(repo_root=service.REPO_ROOT, explicit=explicit)
            except Gx9ToolError as exc:
                messagebox.showerror("找不到 Zadig", str(exc), parent=self.root)
                return
            if zc is None:
                messagebox.showinfo("没有找到 Zadig",
                                    "请先填写 zadig.exe 的位置并点“查找 Zadig”，或者使用“从清单下载 Zadig…”。\n\n"
                                    "也可以按手动步骤操作：运行 Zadig → Options → List All Devices → 选 04DA:2370 → WinUSB → Install/Replace Driver。",
                                    parent=self.root)
                return
            lines = [
                f"本地 Zadig：{zc.path}",
                f"来源：{zc.source}",
                f"大小：{zc.size:,} B",
                f"SHA-256：{zc.sha256}",
                "",
                "程序会启动上面这个 Zadig，不会自己安装驱动。",
                "启动后请你在 Zadig 窗口里操作：",
                "  1) Options → List All Devices（勾选）",
                "  2) 在设备下拉里只选择 04DA:2370（不要选错设备！）",
                "  3) 目标驱动选择 WinUSB → 点击 Install/Replace Driver",
                "  4) 装好后回到本窗口；程序会自动检查，看到“相机已连接，驱动正常”就成功了（最多等约 3 分钟）。",
                "",
                "⚠ 如果相机现在用的是其它驱动，先确认不要替换错设备。",
            ]
            if not self._confirm_write_dialog("启动 Zadig 安装 WinUSB", lines,
                                              checkbox_text="我已核对上面的 Zadig 程序和校验值，并了解操作步骤",
                                              ok_text="确认启动 Zadig"):
                return

            def job_install():
                return usb_driver.install_driver_via_zadig(st, zc.path, confirmed=True, wait_seconds=180.0,
                                                           logger=self.logger)

            def done(res: usb_driver.DriverInstallResult):
                if res.status is not None:
                    self._show_usb_status(res.status)
                if res.ok:
                    messagebox.showinfo("驱动安装完成", res.message, parent=self.root)
                else:
                    messagebox.showwarning("驱动安装没有完成", res.message, parent=self.root)

            self.run_bg("等待你在 Zadig 里安装 WinUSB 驱动", job_install, done)

        self.run_bg("检查相机和驱动状态", lambda: usb_driver.detect_usb_driver(), after_status)

    def usb_download_flow(self) -> None:
        mf = filedialog.askopenfilename(
            title="选择 Zadig 下载清单（zadig_sources.json）",
            filetypes=[("JSON", "*.json"), ("所有文件", "*.*")], parent=self.root)
        if not mf:
            return
        try:
            sources = usb_driver.load_zadig_manifest(mf)
        except Exception as exc:
            messagebox.showerror("下载清单不可用", str(exc), parent=self.root)
            return
        listing = "\n".join(f"{i + 1}) {s['url']}\n   SHA-256: {s['sha256']}" + (f"\n   说明: {s['note']}" if s.get("note") else "")
                            for i, s in enumerate(sources))
        idx = simpledialog.askinteger("选择下载来源", "可用来源：\n\n" + listing + "\n\n输入要下载的来源序号：",
                                      minvalue=1, maxvalue=len(sources), parent=self.root)
        if not idx:
            return
        src = sources[idx - 1]
        lines = [f"下载地址：{src['url']}", f"文件校验值（SHA-256）：{src['sha256']}"]
        if src.get("size"):
            lines.append(f"期望大小：{src['size']:,} B")
        if src.get("note"):
            lines.append(f"说明：{src['note']}")
        lines += ["", "会下载到电脑的用户文件夹；如果校验值不符会自动删掉。",
                  "请确认你信任这个下载来源。"]
        if not self._confirm_write_dialog("下载 Zadig", lines,
                                          checkbox_text="我已确认来源可信，并核对过校验值", ok_text="确认下载"):
            return

        def job():
            return usb_driver.download_zadig(src["url"], src["sha256"], dest_dir=None, confirmed=True,
                                             expected_size=src.get("size"))

        def done(cand: usb_driver.ZadigCandidate):
            self.zadig_var.set(str(cand.path))
            self.zadig_candidate = cand
            self.zadig_info_var.set(f"来源：{cand.source}　大小：{cand.size:,} B　SHA-256：{cand.sha256}")
            messagebox.showinfo("下载完成", f"下载完成，校验通过：\n{cand.path}\n{cand.size:,} B\n{cand.sha256}",
                                parent=self.root)

        self.run_bg("下载 Zadig 并校验", job, done)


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
