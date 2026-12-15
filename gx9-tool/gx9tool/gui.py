# -*- coding: utf-8 -*-
"""tkinter 图形界面（gx9工具 初版）。

设计原则：只读先行、一次一屏、危险动作不代劳、任何写卡先预览再输入确认词 GX9。
后台线程只做磁盘/哈希/外部脚本调用与日志写入；所有 Tk 更新经 queue 回到主线程。
"""

from __future__ import annotations

import os
import queue
import shutil
import sys
import threading
import traceback
from pathlib import Path
from typing import Callable, Optional

from . import APP_NAME, APP_TITLE, TARGET_FIRMWARE, TARGET_MODEL, VERSION
from . import assets, card, guide, lut, policy, service, usb_driver, winvol
from .errors import ConfirmationError, Gx9ToolError, SafetyError
from .logutil import ToolLogger, default_backup_root, default_data_dir

try:  # 允许在无图形环境导入本模块（CLI 不依赖 tkinter）
    import tkinter as tk
    from tkinter import filedialog, messagebox, simpledialog, ttk
    from tkinter.scrolledtext import ScrolledText
    _TK_IMPORT_ERROR = None
except Exception as _exc:  # pragma: no cover
    tk = None  # type: ignore[assignment]
    ttk = None  # type: ignore[assignment]
    _TK_IMPORT_ERROR = _exc


def _fmt_size(n) -> str:
    if n is None:
        return "—"
    n = int(n)
    if n >= 1 << 20:
        return f"{n:,} B ({n / (1 << 20):.1f} MiB)"
    if n >= 1024:
        return f"{n:,} B ({n / 1024:.1f} KiB)"
    return f"{n:,} B"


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


class Gx9ToolApp:
    def __init__(self, root, log_dir=None, quiet: bool = False):
        self.root = root
        self._q: "queue.Queue[tuple]" = queue.Queue()
        self.busy = False
        self.closed = False
        self.target: Optional[card.VolumeTarget] = None
        self.volumes: list[winvol.VolumeInfo] = []
        self.last_scan = None
        self.zadig_candidate: Optional[usb_driver.ZadigCandidate] = None
        self.session = guide.GuideSession()

        self.root.title(f"{APP_TITLE} v{VERSION}")
        self.root.geometry("1100x820")
        self.root.minsize(980, 700)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        if quiet:
            self.logger = _NullLoggerBridge(sink=self._log_sink)
        else:
            self.logger = ToolLogger(log_dir=Path(log_dir) if log_dir else None, sink=self._log_sink)

        self._build_style()
        self._build_banner()
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill="both", expand=True, padx=8, pady=(4, 4))
        self._build_deploy_tab()
        self._build_guide_tab()
        self._build_recovery_tab()
        self._build_usb_tab()
        self._build_log_tab()
        self._build_statusbar()

        self._load_assets_into_vars(service.guess_default_assets())
        self.refresh_volumes(initial=True)
        self.refresh_guide_view()
        self._set_status(f"{APP_NAME} v{VERSION} 已就绪（只读优先；不会自动写卡）")
        self.root.after(120, self._poll_queue)

    # ------------------------------------------------------------------ 基础设施

    def _build_style(self) -> None:
        style = ttk.Style(self.root)
        try:
            if "vista" in style.theme_names():
                style.theme_use("vista")
        except Exception:
            pass
        style.configure("Danger.TLabel", foreground="#a40000")
        style.configure("Ok.TLabel", foreground="#0a6b0a")
        style.configure("Warn.TLabel", foreground="#8a5a00")
        style.configure("Head.TLabel", font=("Microsoft YaHei UI", 10, "bold"))
        style.configure("Title.TLabel", font=("Microsoft YaHei UI", 11, "bold"))

    def _build_banner(self) -> None:
        f = ttk.Frame(self.root)
        f.pack(fill="x", padx=10, pady=(8, 0))
        ttk.Label(
            f, style="Danger.TLabel", wraplength=1060, justify="left",
            text=f"仅适用于 {TARGET_MODEL} · {TARGET_FIRMWARE}。本工具不格式化卡、不删除照片、不自动刷写固件/EEPROM、"
                 "不自动安装驱动；写卡前先备份、写后读回校验、失败自动回滚。",
        ).pack(fill="x")

    def _build_statusbar(self) -> None:
        bar = ttk.Frame(self.root)
        bar.pack(fill="x", padx=8, pady=(0, 6))
        self.status_var = tk.StringVar(value="")
        ttk.Label(bar, textvariable=self.status_var, anchor="w").pack(side="left", fill="x", expand=True)
        self.backup_label_var = tk.StringVar()
        self._update_backup_label()
        ttk.Label(bar, textvariable=self.backup_label_var, anchor="e").pack(side="right")

    def _update_backup_label(self) -> None:
        self.backup_label_var.set(f"备份目录：{default_backup_root()}（可用 GX9TOOL_BACKUP_ROOT 覆盖）")

    def _set_status(self, msg: str) -> None:
        self.status_var.set(msg[:240])

    def _log_sink(self, level: str, line: str) -> None:
        self._q.put(("log", (level, line)))

    def _poll_queue(self) -> None:
        if self.closed:
            return
        try:
            for _ in range(200):
                try:
                    kind, payload = self._q.get_nowait()
                except queue.Empty:
                    break
                if kind == "log":
                    level, line = payload
                    self._append_log(level, line)
                    self._set_status(line)
                elif kind == "call":
                    fn, arg = payload
                    try:
                        fn(arg)
                    except Exception:
                        traceback.print_exc()
                elif kind == "error":
                    self.busy = False
                    self._set_status("出错")
                    messagebox.showerror("出错了", str(payload), parent=self.root)
        finally:
            if not self.closed:
                self.root.after(120, self._poll_queue)

    def run_bg(self, desc: str, fn: Callable[[], object], on_ok: Callable[[object], None],
               on_err: Optional[Callable[[Exception], None]] = None) -> None:
        if self.busy:
            messagebox.showinfo("请稍候", "上一个操作还在进行中，请等待完成。", parent=self.root)
            return
        self.busy = True
        self._set_status(f"正在{desc}…")

        def worker():
            try:
                res = fn()
            except Exception as exc:  # noqa: BLE001 —— 交回主线程展示
                def handle(exc=exc):
                    self.busy = False
                    if on_err is not None:
                        try:
                            on_err(exc)
                        except Exception:
                            messagebox.showerror("出错了", str(exc), parent=self.root)
                    else:
                        self._set_status("操作失败")
                        messagebox.showerror("操作失败", str(exc), parent=self.root)
                self._q.put(("call", (handle, None)))
                return

            def handle(res=res):
                self.busy = False
                self._set_status("完成")
                try:
                    on_ok(res)
                except Exception:
                    traceback.print_exc()
            self._q.put(("call", (handle, None)))

        threading.Thread(target=worker, daemon=True).start()

    def _on_close(self) -> None:
        if self.busy:
            if not messagebox.askyesno("操作进行中", "仍有操作在进行，确定退出吗？（写卡中途请勿退出）", parent=self.root):
                return
        self._on_close_now()

    def _on_close_now(self) -> None:
        self.closed = True
        try:
            self.root.destroy()
        except Exception:
            pass

    def shutdown(self) -> None:
        try:
            self.logger.close()
        except Exception:
            pass

    # ------------------------------------------------------------------ 通用确认框

    def _confirm_write_dialog(self, title: str, lines: list[str], *, checkbox_text: str = "我已核对目标卡与上述内容",
                              ok_text: str = "确认执行") -> bool:
        """危险操作确认框：必须勾选 + 输入确认词 GX9。"""
        dlg = tk.Toplevel(self.root)
        dlg.title(title)
        dlg.transient(self.root)
        dlg.grab_set()
        dlg.resizable(True, True)
        frm = ttk.Frame(dlg, padding=14)
        frm.pack(fill="both", expand=True)
        ttk.Label(frm, text=title, style="Title.TLabel").pack(anchor="w", pady=(0, 6))
        txt = tk.Text(frm, height=min(18, max(6, len(lines) + 2)), width=96, wrap="word")
        txt.pack(fill="both", expand=True)
        txt.insert("1.0", "\n".join(lines))
        txt.configure(state="disabled")
        chk_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(frm, text=checkbox_text, variable=chk_var).pack(anchor="w", pady=(8, 2))
        row = ttk.Frame(frm)
        row.pack(fill="x", pady=(2, 6))
        ttk.Label(row, text="请输入确认词 GX9：").pack(side="left")
        ent_var = tk.StringVar()
        ent = ttk.Entry(row, textvariable=ent_var, width=12)
        ent.pack(side="left", padx=6)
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

        btns = ttk.Frame(frm)
        btns.pack(fill="x")
        ttk.Button(btns, text="取消", command=dlg.destroy).pack(side="right")
        ttk.Button(btns, text=ok_text, command=on_ok).pack(side="right", padx=6)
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

    def _confirm_word_simple(self, title: str, lines: list[str], ok_text: str = "确认") -> bool:
        return self._confirm_write_dialog(title, lines, checkbox_text="我已阅读并确认上述内容", ok_text=ok_text)

    # ================================================================== ① 部署标签页

    def _build_deploy_tab(self) -> None:
        self.deploy_tab = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(self.deploy_tab, text="① 部署（SD 卡）")

        # --- 卡选择 ---
        cf = ttk.LabelFrame(self.deploy_tab, text="SD 卡（只列出可移动磁盘 D:–Z:，FAT32/exFAT）", padding=6)
        cf.pack(fill="x")
        row = ttk.Frame(cf)
        row.pack(fill="x")
        ttk.Label(row, text="目标卡：").pack(side="left")
        self.card_var = tk.StringVar()
        self.card_combo = ttk.Combobox(row, textvariable=self.card_var, state="readonly", width=58)
        self.card_combo.pack(side="left", padx=(4, 4))
        self.card_combo.bind("<<ComboboxSelected>>", lambda _e: self._on_card_selected())
        ttk.Button(row, text="刷新磁盘", command=self.refresh_volumes).pack(side="left")
        ttk.Button(row, text="扫描卡状态（只读）", command=self.scan_current_card).pack(side="left", padx=4)
        ttk.Label(row, text="卷标/文件系统/剩余空间/序列号写前写中写后都会复核").pack(side="left", padx=8)
        self.vol_var = tk.StringVar(value="（未选择 SD 卡）")
        ttk.Label(cf, textvariable=self.vol_var, wraplength=1040, justify="left").pack(anchor="w", pady=(4, 0))

        # --- 扫描结果 ---
        sf = ttk.LabelFrame(self.deploy_tab, text="卡状态（只读扫描）", padding=4)
        sf.pack(fill="x", pady=(6, 0))
        self.scan_text = tk.Text(sf, height=8, wrap="word")
        self.scan_text.pack(fill="x")
        self.scan_text.insert("1.0", "选择一张 SD 卡后点击“扫描卡状态（只读）”。不会写卡、不连相机。\n")
        self.scan_text.configure(state="disabled")

        # --- 资产 ---
        af = ttk.LabelFrame(self.deploy_tab, text="资产校验（只记录哈希锚点，不随工具分发二进制）", padding=6)
        af.pack(fill="x", pady=(6, 0))
        top = ttk.Frame(af)
        top.pack(fill="x")
        ttk.Label(top, text="资产目录：", width=10).pack(side="left")
        self.assets_dir_var = tk.StringVar()
        ttk.Entry(top, textvariable=self.assets_dir_var).pack(side="left", fill="x", expand=True, padx=4)
        ttk.Button(top, text="浏览…", command=self._browse_assets_dir).pack(side="left")
        ttk.Button(top, text="探测仓库默认", command=self._reset_default_assets).pack(side="left", padx=3)
        ttk.Button(top, text="校验资产（只读）", command=self.verify_assets_clicked).pack(side="left", padx=3)

        self.asset_vars: dict[str, tk.StringVar] = {}
        self.asset_status_vars: dict[str, tk.StringVar] = {}
        self.asset_status_labels: dict[str, ttk.Label] = {}
        rows = [
            ("GX9LDR.BIN", "GX9LDR.BIN 主程序：", "file"),
            ("NOVAUI.BIN", "NOVAUI.BIN（必需）：", "file"),
            ("NOVALUTS.BIN", "NOVALUTS.BIN（可选）：", "file"),
            ("GX9__V15.bin", "引导固件 GX9__V15.bin：", "file"),
            ("LUTS_DIR", "预烘焙 LUTS 目录（可选）：", "dir"),
            (policy.POLICY_SCRIPT_NAME, f"{policy.POLICY_SCRIPT_NAME}（用户自备）：", "file"),
        ]
        for key, label, kind in rows:
            r = ttk.Frame(af)
            r.pack(fill="x", pady=1)
            ttk.Label(r, text=label, width=24).pack(side="left")
            v = tk.StringVar()
            self.asset_vars[key] = v
            ttk.Entry(r, textvariable=v).pack(side="left", fill="x", expand=True, padx=4)
            ttk.Button(r, text="浏览…", command=lambda k=key, kd=kind: self._browse_asset(k, kd)).pack(side="left")
            sv = tk.StringVar(value="未校验")
            self.asset_status_vars[key] = sv
            lbl = ttk.Label(r, textvariable=sv, width=44, anchor="w")
            lbl.pack(side="left", padx=(6, 0))
            self.asset_status_labels[key] = lbl

        # --- 操作 ---
        of = ttk.LabelFrame(self.deploy_tab, text="操作（全部先预览清单，再输入确认词 GX9；写前自动备份，写后读回，失败自动回滚）", padding=6)
        of.pack(fill="x", pady=(6, 0))
        row1 = ttk.Frame(of)
        row1.pack(fill="x")
        ttk.Button(row1, text="预览并写入运行卡（升级）…", command=self.upgrade_flow).pack(side="left")
        self.clean_legacy_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(row1, text="同时清理旧 navv 文件（先备份）", variable=self.clean_legacy_var).pack(side="left", padx=8)
        self.prebaked_luts_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(row1, text="写入预烘焙 LUTS 目录", variable=self.prebaked_luts_var).pack(side="left", padx=4)
        row2 = ttk.Frame(of)
        row2.pack(fill="x", pady=(6, 0))
        ttk.Button(row2, text="只清理旧 navv 文件…", command=self.clean_legacy_flow).pack(side="left")
        ttk.Button(row2, text="烘焙并写入 LUT（.cube → S5L）…", command=self.lut_flow).pack(side="left", padx=6)
        ttk.Button(row2, text="恢复到最近一次写卡前…", command=self.restore_latest_flow).pack(side="left", padx=6)
        ttk.Button(row2, text="打开备份目录", command=self._open_backup_dir).pack(side="right")
        ttk.Label(of, style="Warn.TLabel", wraplength=1040, justify="left",
                  text="写入后：安全弹出 SD 卡 → 插回相机 → 拔掉电池约 30 秒再装回开机（冷启动）→ "
                       "取景约 1 秒后长按 MENU/SET ≥ 0.5 秒；LUT 浮窗长按 AF/AE ≥ 0.6 秒。").pack(anchor="w", pady=(6, 0))

    def _build_guide_tab(self) -> None:
        self.guide_tab = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(self.guide_tab, text="② 首次安装向导")

        intro = ttk.Label(
            self.guide_tab, wraplength=1040, justify="left",
            text="适用：原厂 DC-GX9 / GX7 Mark III（MC282）官方固件 v1.5（0x0151）。\n"
                 "工具只做文件准备、校验与事务写卡；相机工程菜单（ROM BACKUP DSC→SD / SD→DSC）与回放键刷写由你在相机上完成。"
                 "三件套 GX9F/GX9A/GX9U.TXT 是你这台机身唯一的校准数据：绝不能外传，也绝不能用别人的备份。",
        )
        intro.pack(fill="x")

        top = ttk.Frame(self.guide_tab)
        top.pack(fill="both", expand=True, pady=(6, 0))
        cols = ("no", "title", "status")
        self.guide_tree = ttk.Treeview(top, columns=cols, show="headings", height=6, selectmode="browse")
        self.guide_tree.heading("no", text="步骤")
        self.guide_tree.heading("title", text="标题")
        self.guide_tree.heading("status", text="状态")
        self.guide_tree.column("no", width=50, anchor="center")
        self.guide_tree.column("title", width=560)
        self.guide_tree.column("status", width=140, anchor="center")
        self.guide_tree.pack(side="top", fill="x")
        self.guide_tree.bind("<<TreeviewSelect>>", lambda _e: self._refresh_guide_detail())
        for s in guide.FIRST_INSTALL_STEPS:
            self.guide_tree.insert("", "end", iid=str(s["id"]), values=(s["id"], s["title"], ""))

        self.guide_detail = tk.Text(self.guide_tab, height=11, wrap="word")
        self.guide_detail.pack(fill="both", expand=True, pady=(6, 0))
        self.guide_detail.configure(state="disabled")

        bf = ttk.LabelFrame(self.guide_tab, text="步骤操作（会写卡的操作都会弹出确认框并要求输入 GX9；写到电脑母版的操作不需要确认词）", padding=6)
        bf.pack(fill="x", pady=(6, 0))
        r1 = ttk.Frame(bf); r1.pack(fill="x")
        ttk.Button(r1, text="第1步：我已核对（MC282 / Ver1.5 / 满电）", command=lambda: self._guide_mark(1, "用户确认：MC282 / 固件 Ver.1.5 / 电量充足")).pack(side="left")
        ttk.Button(r1, text="第2步：从卡备份 EEPROM 三件套到电脑母版", command=self.guide_step2_flow).pack(side="left", padx=6)
        r2 = ttk.Frame(bf); r2.pack(fill="x", pady=(5, 0))
        ttk.Button(r2, text="第3步：生成解锁版并写入卡根三件套…", command=self.guide_step3_flow).pack(side="left")
        ttk.Button(r2, text="第4步：我已完成 SD→DSC 写回 → 删除卡根三件套…", command=self.guide_step4_flow).pack(side="left", padx=6)
        r3 = ttk.Frame(bf); r3.pack(fill="x", pady=(5, 0))
        ttk.Button(r3, text="第5步：写入引导固件 GX9__V15.bin 到卡根…", command=self.guide_step5_write_flow).pack(side="left")
        ttk.Button(r3, text="第5步续：我已刷写完成 → 删除卡根 GX9__V15.bin…", command=self.guide_step5_done_flow).pack(side="left", padx=6)
        r4 = ttk.Frame(bf); r4.pack(fill="x", pady=(5, 0))
        ttk.Button(r4, text="第6步：预览并写入运行卡…", command=self.guide_step6_flow).pack(side="left")
        ttk.Button(r4, text="重置向导进度", command=self._guide_reset).pack(side="right")

    def _build_recovery_tab(self) -> None:
        self.recovery_tab = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(self.recovery_tab, text="③ 回滚 / 恢复")
        txt = tk.Text(self.recovery_tab, height=18, wrap="word")
        txt.pack(fill="both", expand=True)
        txt.insert("1.0", guide.ROLLBACK_GUIDE)
        txt.configure(state="disabled")
        f = ttk.LabelFrame(self.recovery_tab, text="工具能做的文件准备（相机上的写回/刷写仍由你操作）", padding=6)
        f.pack(fill="x", pady=(6, 0))
        r = ttk.Frame(f); r.pack(fill="x")
        ttk.Button(r, text="B：恢复到最近一次写卡前…", command=self.restore_latest_flow).pack(side="left")
        ttk.Button(r, text="C-1：准备原厂 EEPROM 写回三件套（用我自己的母版）…", command=self.recovery_trio_flow).pack(side="left", padx=6)
        ttk.Button(r, text="C-3：准备官方固件 v1.5 回滚包…", command=self.recovery_official_flow).pack(side="left", padx=6)
        ttk.Label(f, style="Warn.TLabel", wraplength=1040, justify="left",
                  text="详细决策树：docs/operations/rescue.md · 刷机：docs/operations/flash.md · "
                       "迁移清单：docs/operations/nova-gx9-migration.md。事故态三键不可靠，按 rescue.md 的顺序操作。").pack(anchor="w", pady=(6, 0))

    def _build_usb_tab(self) -> None:
        self.usb_tab = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(self.usb_tab, text="④ USB 驱动（service mode）")
        ttk.Label(
            self.usb_tab, wraplength=1040, justify="left",
            text="主流程（升级/首次安装/写运行卡）不需要 USB 驱动或连接相机。只有仓库 usb/ 的 service mode 只读核对工具需要 "
                 "Windows 为 04DA:2370 绑定 WinUSB。本工具只读查询 PnP 状态、启动你确认过的本地 Zadig 并轮询；"
                 "不会向相机发送 USB 命令，不会静默安装未知驱动。Zadig 二进制不纳入仓库。",
        ).pack(fill="x")
        top = ttk.Frame(self.usb_tab); top.pack(fill="x", pady=(6, 0))
        ttk.Button(top, text="检测 04DA:2370（只读 PnP）", command=self.usb_detect_flow).pack(side="left")
        self.usb_status_head = tk.StringVar(value="尚未检测")
        ttk.Label(top, textvariable=self.usb_status_head, style="Head.TLabel").pack(side="left", padx=10)
        self.usb_text = tk.Text(self.usb_tab, height=9, wrap="word")
        self.usb_text.pack(fill="x", pady=(4, 0))
        self.usb_text.insert("1.0", "点击“检测 04DA:2370（只读 PnP）”。正常 P 模式枚举为 04DA:2372；"
                                    "service mode（按住 AF/AE LOCK + PLAYBACK + → 开机）才枚举 04DA:2370。\n")
        self.usb_text.configure(state="disabled")

        zf = ttk.LabelFrame(self.usb_tab, text="本地 Zadig 来源（SHA-256 仅展示，是否信任由你决定；不入库）", padding=6)
        zf.pack(fill="x", pady=(8, 0))
        r1 = ttk.Frame(zf); r1.pack(fill="x")
        ttk.Label(r1, text="zadig.exe 路径：", width=14).pack(side="left")
        self.zadig_var = tk.StringVar()
        ttk.Entry(r1, textvariable=self.zadig_var).pack(side="left", fill="x", expand=True, padx=4)
        ttk.Button(r1, text="浏览…", command=self._browse_zadig).pack(side="left")
        ttk.Button(r1, text="查找本地 Zadig", command=self.usb_find_zadig_flow).pack(side="left", padx=4)
        self.zadig_info_var = tk.StringVar(value="未查找。优先级：上面填写的路径 → 环境变量 GX9TOOL_ZADIG → "
                                                 "项目 tools/zadig/zadig.exe → 用户缓存 drivers/zadig.exe")
        ttk.Label(zf, textvariable=self.zadig_info_var, wraplength=1040, justify="left").pack(anchor="w", pady=(4, 0))
        r2 = ttk.Frame(zf); r2.pack(fill="x", pady=(6, 0))
        ttk.Button(r2, text="一键安装驱动编排…（启动本地 Zadig + 轮询）", command=self.usb_install_flow).pack(side="left")
        ttk.Button(r2, text="从来源清单下载 Zadig 到用户缓存…", command=self.usb_download_flow).pack(side="left", padx=6)
        ttk.Label(
            zf, wraplength=1040, justify="left",
            text="手动步骤：运行 Zadig → Options → List All Devices → 选择 04DA:2370（只选这一个）→ 目标驱动 WinUSB → "
                 "Install/Replace Driver。若设备当前由 usbccgp 等其它驱动管理，请先确认不要误替换复合设备驱动。",
        ).pack(anchor="w", pady=(4, 0))

    def _build_log_tab(self) -> None:
        self.log_tab = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(self.log_tab, text="⑤ 日志")
        self.log_text = ScrolledText(self.log_tab, height=24, wrap="word")
        self.log_text.pack(fill="both", expand=True)
        self.log_text.configure(state="disabled")
        f = ttk.Frame(self.log_tab); f.pack(fill="x", pady=(6, 0))
        ttk.Button(f, text="复制日志到剪贴板", command=self._copy_log).pack(side="left")
        ttk.Button(f, text="清空显示", command=self._clear_log).pack(side="left", padx=6)
        ttk.Label(f, text=f"日志已脱敏（不记录 EEPROM/三件套内容）；文件：{getattr(self.logger, 'path', '—')}").pack(side="left", padx=8)

    def _append_log(self, level: str, line: str) -> None:
        try:
            self.log_text.configure(state="normal")
            self.log_text.insert("end", f"[{level}] {line}\n")
            # 控制文本长度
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

    def _clear_log(self) -> None:
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")

    # ------------------------------------------------------------------ 卡选择与扫描

    def refresh_volumes(self, initial: bool = False) -> None:
        try:
            vols = winvol.list_removable_drives()
        except Exception as exc:
            volumes = []
            if not initial:
                messagebox.showerror("枚举磁盘失败", str(exc), parent=self.root)
        else:
            volumes = vols
        self.volumes = volumes
        labels = []
        for v in volumes:
            ok = "" if v.fs_supported else " [文件系统不支持!]"
            labels.append(f"{v.drive}  {v.label or '(无卷标)'}  {v.fs_type or '?'}  "
                          f"剩余 {_fmt_size(v.free_bytes)} / {_fmt_size(v.total_bytes)}  序列号 {v.serial_text}{ok}")
        self.card_combo["values"] = labels
        if not volumes:
            self.card_var.set("")
            self.target = None
            self.vol_var.set("未发现可移动磁盘（D:–Z:）。请插好读卡器并刷新；只接受 FAT32/exFAT 的可移动盘。")
            if not initial:
                self._set_status("未发现可移动磁盘")
        elif initial:
            # 默认选第一张支持文件系统的卡
            idx = next((i for i, v in enumerate(volumes) if v.fs_supported), 0)
            self.card_combo.current(idx)
            self._on_card_selected()
        else:
            self._set_status(f"发现 {len(volumes)} 个可移动磁盘")

    def _selected_volume(self) -> Optional[winvol.VolumeInfo]:
        idx = self.card_combo.current()
        if idx < 0 or idx >= len(self.volumes):
            return None
        return self.volumes[idx]

    def _on_card_selected(self) -> None:
        v = self._selected_volume()
        if v is None:
            self.target = None
            return
        self.target = card.VolumeTarget(info=v, probe=winvol.probe_root)
        self.vol_var.set(
            f"目标卡：{v.drive}　卷标={v.label or '(无)'}　文件系统={v.fs_type}　容量={_fmt_size(v.total_bytes)}　"
            f"剩余={_fmt_size(v.free_bytes)}　卷序列号={v.serial_text}　"
            + ("可写（可移动盘 + 支持的文件系统）" if (v.is_removable and v.fs_supported) else "⚠ 不可写：仅接受 FAT32/exFAT 的可移动盘")
        )
        self._set_scan_text("已选择目标卡。点击“扫描卡状态（只读）”。")

    def _require_target(self) -> Optional[card.VolumeTarget]:
        if self.target is None:
            messagebox.showinfo("请先选择 SD 卡", "请在上方选择一张可移动磁盘（SD 卡），再执行该操作。", parent=self.root)
            return None
        if not (self.target.info.is_removable and self.target.info.fs_supported):
            messagebox.showwarning("目标卡不可写", "只接受 FAT32/exFAT 的可移动磁盘（D:–Z:）；当前卡不满足，已拒绝。", parent=self.root)
            return None
        return self.target

    def _set_scan_text(self, text: str) -> None:
        self.scan_text.configure(state="normal")
        self.scan_text.delete("1.0", "end")
        self.scan_text.insert("1.0", text)
        self.scan_text.configure(state="disabled")

    def scan_current_card(self) -> None:
        t = self._require_target()
        if t is None:
            return
        from .scan import scan_card
        info = t.info

        def job():
            return scan_card(info)

        def done(sc):
            self.last_scan = sc
            lines = [f"结论：{sc.headline}", ""]
            for h in sc.hints:
                lines.append(f"· {h}")
            lines.append("")
            lines.append("卡根文件：")
            for f in sc.files:
                sha = f"  sha256 {f.sha256[:16]}…" if f.sha256 else ""
                lines.append(f"  {f.name:<16} {_fmt_size(f.size):<22}{sha}  {f.detail}")
            if sc.luts:
                lines.append("")
                lines.append(f"LUTS/：{len(sc.luts)} 项（S5L {sc.flags.get('luts_s5l_count', 0)} 个，"
                             f"S5L.TXT={'有' if sc.flags.get('luts_manifest') else '无'})")
            lines.append("")
            lines.append("推荐动作：" + ", ".join(sc.recommended_actions or ["（无）"]))
            self._set_scan_text("\n".join(lines))
            self._set_status("扫描完成（只读）")

        self.run_bg("扫描 SD 卡（只读）", job, done)

    # ------------------------------------------------------------------ 资产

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
                self.asset_status_vars[k].set("未校验")
                self.asset_status_labels[k].configure(style="TLabel")

    def _reset_default_assets(self) -> None:
        self._load_assets_into_vars(service.guess_default_assets())
        self._set_status("已填入库内默认资产路径（如有）")

    def _browse_assets_dir(self) -> None:
        d = filedialog.askdirectory(title="选择统一资产目录（含 GX9LDR.BIN / NOVAUI.BIN / LUTS 等）", parent=self.root)
        if not d:
            return
        self.assets_dir_var.set(d)
        base = Path(d)
        for key, name, kind in (("GX9LDR.BIN", "GX9LDR.BIN", "file"), ("NOVAUI.BIN", "NOVAUI.BIN", "file"),
                                ("NOVALUTS.BIN", "NOVALUTS.BIN", "file"), ("GX9__V15.bin", "GX9__V15.bin", "file"),
                                ("LUTS_DIR", "LUTS", "dir")):
            p = base / name
            if (kind == "file" and p.is_file()) or (kind == "dir" and p.is_dir()):
                self.asset_vars[key].set(str(p))

    def _browse_asset(self, key: str, kind: str) -> None:
        if kind == "dir":
            p = filedialog.askdirectory(title=f"选择 {key}", parent=self.root)
        else:
            p = filedialog.askopenfilename(title=f"选择 {key}", parent=self.root)
        if p:
            self.asset_vars[key].set(p)

    def _current_assets(self) -> service.AssetPaths:
        def val(key: str) -> Optional[Path]:
            s = self.asset_vars[key].get().strip()
            return Path(s).expanduser() if s else None
        return service.AssetPaths(
            ldr=val("GX9LDR.BIN"), ui=val("NOVAUI.BIN"), luts=val("NOVALUTS.BIN"),
            bootfw=val("GX9__V15.bin"), luts_dir=val("LUTS_DIR"),
            policy_script=val(policy.POLICY_SCRIPT_NAME),
            official_fw=(service.guess_default_assets().official_fw),
        )

    def verify_assets_clicked(self) -> None:
        ap = self._current_assets()

        def job():
            return service.verify_assets(ap)

        def done(rep):
            for key, item in rep["items"].items():
                if key not in self.asset_vars:
                    continue
                st = item["status"]
                if st == "ok":
                    extra = ""
                    if key == "GX9__V15.bin" and item.get("kind") == "official":
                        extra = "（官方回滚包，不是引导固件）"
                    if key == policy.POLICY_SCRIPT_NAME and not item.get("label"):
                        extra = ""
                    txt = f"PASS · {_fmt_size(item.get('size'))} · {(item.get('sha256') or '')[:16]}…{extra}"
                    style = "Warn.TLabel" if (key == "GX9__V15.bin" and item.get("kind") == "official") else "Ok.TLabel"
                elif st == "unknown":
                    txt = f"未知哈希 · {_fmt_size(item.get('size'))} · {(item.get('sha256') or '')[:16]}…"
                    style = "Warn.TLabel"
                elif st == "missing" and key == "NOVALUTS.BIN":
                    txt = "可选（未提供；统一 S5L 构建不需要）"
                    style = "TLabel"
                elif st == "missing" and key in ("GX9__V15.bin", "LUTS_DIR", policy.POLICY_SCRIPT_NAME):
                    txt = "未提供（可选）"
                    style = "TLabel"
                else:
                    txt = f"缺失/不可读：{item.get('message', '')}"[:44]
                    style = "Danger.TLabel"
                self.asset_status_vars[key].set(txt)
                self.asset_status_labels[key].configure(style=style)
            self._set_status("资产校验完成：" + ("运行时资产可写卡" if rep["overall_runtime_ok"] else "运行时资产不完整或哈希不符"))
            if not rep["overall_runtime_ok"]:
                messagebox.showwarning(
                    "资产校验",
                    "运行时资产未通过锚点校验。\n\n" + service.asset_report_text(rep) +
                    "\n\n提示：GX9LDR.BIN 不在锚点表内时仍可在预览里二次确认后写入；NOVAUI.BIN 必须命中锚点。",
                    parent=self.root,
                )

        self.run_bg("校验资产（只读）", job, done)

    # ------------------------------------------------------------------ 写卡流程

    def _apply_plan_flow(self, title: str, plan: card.CardPlan, next_text: str = "",
                         on_success: Optional[Callable[[card.TransactionResult], None]] = None) -> None:
        preview = service.preview_plan(plan)
        if plan.is_noop:
            service.cleanup_plan(plan)
            messagebox.showinfo(title, "卡上内容已是最新，无需改动（未写卡）。\n\n" + "\n".join(plan.notes), parent=self.root)
            return
        lines: list[str] = []
        v = preview["volume"]
        lines.append(f"目标卡：{v['drive']}　卷标={v['label'] or '(无)'}　文件系统={v['fs_type']}　"
                     f"容量={_fmt_size(v['total_bytes'])}　剩余={_fmt_size(v['free_bytes'])}　序列号={v['serial']}")
        lines.append(f"备份目录：{default_backup_root()}")
        lines.append("")
        lines.append(f"计划改动（{len(preview['rows'])} 项）：")
        for r in preview["rows"]:
            sha = (r.get("sha256") or "")[:16]
            old = (r.get("old_sha256") or "")[:16]
            if r["operation"] == "删除":
                lines.append(f"  {r['operation']}  {r['rel']}  （旧文件 {_fmt_size(r.get('old_size'))} / {old}…）")
            else:
                rep = f"（替换旧文件 {_fmt_size(r.get('old_size'))} / {old}…）" if r.get("old_sha256") else ""
                lines.append(f"  {r['operation']}  {r['rel']}  {_fmt_size(r.get('size'))}  sha256 {sha}…  {rep}")
        if preview["notes"]:
            lines.append("")
            lines.append("备注：")
            lines.extend(f"  · {n}" for n in preview["notes"])
        if preview["warnings"]:
            lines.append("")
            lines.append("警告：")
            lines.extend(f"  ⚠ {w}" for w in preview["warnings"])
        if next_text:
            lines.append("")
            lines.append(next_text)
        if not self._confirm_write_dialog(title, lines, ok_text="确认写卡"):
            service.cleanup_plan(plan)
            self._set_status("已取消（SD 卡未改动）")
            return

        def job():
            try:
                return service.apply_plan(plan, confirmed=True, backup_root=default_backup_root(), logger=self.logger)
            finally:
                service.cleanup_plan(plan)

        def done(res: card.TransactionResult):
            self._show_result(title, res, next_text)
            self._refresh_after_write()
            if res.ok and on_success is not None:
                try:
                    on_success(res)
                except Exception:
                    traceback.print_exc()

        self.run_bg("写卡（备份 → 暂存 → 替换 → 读回）", job, done)

    def _refresh_after_write(self) -> None:
        if self.target is not None:
            self.scan_current_card()

    def upgrade_flow(self) -> None:
        t = self._require_target()
        if t is None:
            return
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
                self._apply_plan_flow(
                    "升级 / 写入运行卡", plan,
                    next_text="写卡完成后：安全弹出 SD 卡 → 插回相机 → 拔掉电池约 30 秒再装回开机（冷启动）→ "
                              "取景约 1 秒后长按 MENU/SET ≥ 0.5 秒；LUT 浮窗长按 AF/AE ≥ 0.6 秒。",
                )

            def on_err(exc: Exception) -> None:
                if (not allow_unknown and isinstance(exc, SafetyError)
                        and "不在已知哈希锚点表内" in str(exc)):
                    msg = (f"{exc}\n\n如果你确认这是你自己从源码构建的 GX9LDR.BIN，可以选择继续"
                           "（将写入未知构建并在日志中记录实际 SHA-256）。是否继续？")
                    if messagebox.askyesno("未知 GX9LDR.BIN 构建", msg, parent=self.root):
                        start(True)
                        return
                    self._set_status("已取消（SD 卡未改动）")
                    return
                messagebox.showerror("生成升级计划失败", str(exc), parent=self.root)

            self.run_bg("生成升级写卡计划（只读）", job, done, on_err)

        start(False)

    def clean_legacy_flow(self) -> None:
        t = self._require_target()
        if t is None:
            return

        def job():
            return service.build_clean_legacy_plan(t)

        def done(plan):
            self._apply_plan_flow("清理旧 navv 文件", plan,
                                  next_text="只删除旧 navv 路线残留文件；GX9CFG.BIN、LUTS/ 与用户照片不受影响。")

        self.run_bg("生成清理计划（只读）", job, done)

    def lut_flow(self) -> None:
        t = self._require_target()
        if t is None:
            return
        dlg = tk.Toplevel(self.root)
        dlg.title("烘焙并写入 LUT（.cube → S5L）")
        dlg.transient(self.root); dlg.grab_set()
        frm = ttk.Frame(dlg, padding=12); frm.pack(fill="both", expand=True)
        ttk.Label(frm, text="选择 .cube 目录；工具会调用 tools/bake_s5l_gx9.py --nova-slots 烘成 17³/33³ S5L，"
                            "校验 S5L1 头与 CRC 后事务写入卡根 LUTS/（1..64.S5L），并重建 S5L.TXT 清单。",
                  wraplength=720, justify="left").pack(anchor="w")
        dir_var = tk.StringVar()
        row = ttk.Frame(frm); row.pack(fill="x", pady=6)
        ttk.Label(row, text=".cube 目录：").pack(side="left")
        ttk.Entry(row, textvariable=dir_var).pack(side="left", fill="x", expand=True, padx=4)
        def pick():
            d = filedialog.askdirectory(title="选择 .cube 目录", parent=dlg)
            if d:
                dir_var.set(d)
        ttk.Button(row, text="浏览…", command=pick).pack(side="left")
        size_var = tk.StringVar(value="17")
        start_var = tk.StringVar(value="")
        over_var = tk.BooleanVar(value=False)
        r2 = ttk.Frame(frm); r2.pack(fill="x", pady=2)
        ttk.Label(r2, text="格点：").pack(side="left")
        ttk.Combobox(r2, textvariable=size_var, values=("17", "33"), width=5, state="readonly").pack(side="left", padx=4)
        ttk.Label(r2, text="起始槽位（留空=自动找第一段连续空闲槽；新 LUT 通常从 57 起）：").pack(side="left", padx=(8, 0))
        ttk.Entry(r2, textvariable=start_var, width=6).pack(side="left", padx=4)
        ttk.Checkbutton(frm, text="允许覆盖卡上已有的 LUT 槽位（会先备份旧文件）", variable=over_var).pack(anchor="w", pady=4)
        res = {"go": False}
        def on_preview():
            if not dir_var.get().strip():
                messagebox.showwarning("缺少目录", "请选择 .cube 目录。", parent=dlg); return
            s = start_var.get().strip()
            if s and not s.isdigit():
                messagebox.showwarning("槽位不合法", "起始槽位必须是 1..64 的数字，或留空自动选择。", parent=dlg); return
            res["go"] = True
            res["dir"] = dir_var.get().strip(); res["size"] = int(size_var.get())
            res["start"] = int(s) if s else None; res["overwrite"] = bool(over_var.get())
            dlg.destroy()
        btns = ttk.Frame(frm); btns.pack(fill="x", pady=(8, 0))
        ttk.Button(btns, text="取消", command=dlg.destroy).pack(side="right")
        ttk.Button(btns, text="预览写卡计划（只读）…", command=on_preview).pack(side="right", padx=6)
        self.root.wait_window(dlg)
        if not res["go"]:
            return
        try:
            plan = service.build_lut_plan(t, cubes_dir=res["dir"], size=res["size"], start=res["start"],
                                          overwrite=res["overwrite"], logger=self.logger)
        except Gx9ToolError as exc:
            messagebox.showerror("LUT 计划失败", str(exc), parent=self.root)
            return
        self._apply_plan_flow("写入 LUT（S5L）", plan, next_text="写入后在相机冷启动（拔电池约 30 秒）生效。")

    def restore_latest_flow(self) -> None:
        t = self._require_target()
        if t is None:
            return
        br = default_backup_root()
        bd = card.latest_backup_dir(br)
        if bd is None:
            messagebox.showinfo("没有备份", f"在 {br} 下没有找到任何写卡事务备份。", parent=self.root)
            return

        def job():
            return service.inspect_restore(bd, t)

        def done(insp):
            lines = [f"备份目录：{insp['backup_dir']}（tx={insp['tx_id']}，{insp['created_utc']}）",
                     f"卷身份匹配：{'是' if insp['volume_matches'] else '否（将拒绝执行）'}　"
                     f"未完成事务标记：{'有' if insp['marker_present'] else '无'}"]
            lines.extend(f"· {n}" for n in insp["notes"])
            lines.append("")
            lines.append(f"恢复动作（{len(insp['rows'])} 项）：")
            for r in insp["rows"]:
                sha = (r.get("sha256") or "")[:16]
                lines.append(f"  {r['operation']}  {r['rel']}  {_fmt_size(r.get('size'))}  sha256 {sha}…")
            lines.append("")
            lines.append("恢复本身也会先备份当前卡、写后读回、失败自动回滚。")
            if not insp["volume_matches"]:
                messagebox.showerror("备份不匹配", "该备份不属于当前这张卡（卷身份不一致），已拒绝恢复。", parent=self.root)
                return
            if not self._confirm_write_dialog("恢复到最近一次写卡前", lines, ok_text="确认恢复"):
                self._set_status("已取消恢复（SD 卡未改动）")
                return

            def job2():
                return service.restore_last(t, backup_root=br, backup_dir=bd, confirmed=True, logger=self.logger)

            def done2(res):
                self._show_result("恢复卡内容", res)
                self._refresh_after_write()

            self.run_bg("恢复卡内容（备份当前 → 写回 → 读回）", job2, done2)

        self.run_bg("读取最近备份（只读）", job, done)

    def _open_backup_dir(self) -> None:
        p = Path(default_backup_root())
        try:
            p.mkdir(parents=True, exist_ok=True)
            if os.name == "nt":
                os.startfile(str(p))  # type: ignore[attr-defined]
            else:
                self._set_status(f"备份目录：{p}")
        except Exception as exc:
            messagebox.showerror("打开失败", str(exc), parent=self.root)

    # ================================================================== ② 向导操作

    def refresh_guide_view(self) -> None:
        completed = set(int(x) for x in self.session.state.get("completed", []))
        for s in guide.FIRST_INSTALL_STEPS:
            status = "✔ 已完成" if s["id"] in completed else ("→ 当前步骤" if s["id"] == self.session.state.get("current_step") else "未完成")
            try:
                self.guide_tree.set(str(s["id"]), "status", status)
            except Exception:
                pass
        cur = str(min(int(self.session.state.get("current_step", 1)), len(guide.FIRST_INSTALL_STEPS)))
        try:
            sel = self.guide_tree.selection()
            if not sel:
                self.guide_tree.selection_set(cur)
                self.guide_tree.focus(cur)
        except Exception:
            pass
        self._refresh_guide_detail()

    def _selected_step(self) -> dict:
        sel = self.guide_tree.selection()
        sid = int(sel[0]) if sel else int(min(int(self.session.state.get("current_step", 1)), 6))
        return next((s for s in guide.FIRST_INSTALL_STEPS if s["id"] == sid), guide.FIRST_INSTALL_STEPS[0])

    def _refresh_guide_detail(self) -> None:
        s = self._selected_step()
        done = self.session.is_done(s["id"])
        lines = [
            f"第 {s['id']} 步 / 6：{s['title']}　{'[已完成]' if done else ''}",
            "",
            f"【工具会做什么】{s['tool']}",
            "",
            f"【你在相机/电脑上要做什么】{s['user']}",
            "",
            f"【完成判据】{s['done']}",
        ]
        if s.get("risk") == "danger":
            lines += ["", "⚠ 高风险：本工具不会自动写 EEPROM 或自动刷写固件；必须在相机上由你手动操作，并严格按步骤进行。"]
        ck = self.session.state.get("checkpoints", {}).get(str(s["id"]))
        if ck:
            lines += ["", f"检查点：已记录于 {ck.get('at')}　备注：{ck.get('note', '')}"]
        self.guide_detail.configure(state="normal")
        self.guide_detail.delete("1.0", "end")
        self.guide_detail.insert("1.0", "\n".join(lines))
        self.guide_detail.configure(state="disabled")

    def _guide_mark(self, step: int, note: str = "") -> None:
        self.session.mark_done(step, note)
        self.refresh_guide_view()
        self._set_status(f"已记录第 {step} 步完成（向导状态：{self.session.path}）")

    def _guide_reset(self) -> None:
        if messagebox.askyesno("重置向导进度", "确定清空本机向导进度记录吗？（不会改动 SD 卡或电脑备份）", parent=self.root):
            self.session.reset()
            self.refresh_guide_view()
            self._set_status("向导进度已重置")

    def guide_step2_flow(self) -> None:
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
            lines = [res["message"], "", f"电脑母版备份目录：{res['dir']}", ""]
            for f in res["files"]:
                lines.append(f"  {f['name']:<12} {_fmt_size(f['size'])}  sha256 {f['sha256'][:16]}…")
            lines += ["", "⚠ 这是你这台相机唯一的校准数据：请永久保存，不要外传，不要用别人的备份。"]
            messagebox.showinfo("EEPROM 母版备份完成", "\n".join(lines), parent=self.root)

        self.run_bg("读取卡根三件套并备份到电脑母版", job, done)

    def guide_step3_flow(self) -> None:
        t = self._require_target()
        if t is None:
            return
        md = self.session.state.get("master_dir") or ""
        if not md or not Path(md).is_dir():
            md = filedialog.askdirectory(title="选择电脑上的 EEPROM 母版备份目录（GX9F/A/U.TXT）", parent=self.root)
            if not md:
                return
            self.session.set_value("master_dir", md)
        ps = self.asset_vars[policy.POLICY_SCRIPT_NAME].get().strip()
        if not ps or not Path(ps).is_file():
            ps = filedialog.askopenfilename(title=f"选择 {policy.POLICY_SCRIPT_NAME}（用户自备）", parent=self.root)
            if not ps:
                return
            self.asset_vars[policy.POLICY_SCRIPT_NAME].set(ps)
        try:
            info = policy.script_info(ps)
        except Exception as exc:
            messagebox.showerror("policy 脚本不可用", str(exc), parent=self.root)
            return
        lines = [
            f"目标卡：{t.info.drive}　卷标={t.info.label or '(无)'}　序列号={t.info.serial_text}",
            f"母版目录：{md}",
            f"policy 脚本：{ps}",
            f"  脚本大小：{info['size']:,} B　SHA-256：{info['sha256']}",
            f"  来源状态：{info['label']}",
            "",
            "将执行：",
            "  1) 用 policy 脚本校验原厂母版 GX9F.TXT（policy 应为 0x0000）；",
            "  2) 生成解锁版候选 GX9F_policy1.txt（policy → 0x0001，只改 1 字节）并验证；",
            "  3) 事务写入卡根三件套：解锁版 GX9F.TXT + 原版 GX9A.TXT + 原版 GX9U.TXT（先备份卡上原文件，写后读回）。",
            "",
            "⚠ 三件套含本机唯一 EEPROM 校准数据，绝不能外传。",
        ]
        if not self._confirm_write_dialog("第3步：生成解锁版并写入卡根三件套", lines, ok_text="确认写入三件套"):
            self._set_status("已取消（SD 卡未改动）")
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
                msg += f"\n\n电脑端备份：{res['result'].get('backup_dir')}"
            if res.get("ok"):
                messagebox.showinfo("第3步完成", msg + "\n\n下一步：把卡插回相机，在工程菜单执行 ROM BACKUP → SD→DSC 写回 policy。", parent=self.root)
            else:
                messagebox.showwarning("第3步未完成", msg, parent=self.root)

        self.run_bg("生成解锁版三件套并写卡（先备份 → 读回）", job, done)

    def guide_step4_flow(self) -> None:
        if not messagebox.askyesno(
            "第4步：确认已写回",
            "请确认：你已经在相机工程菜单完成 ROM BACKUP → SD→DSC 写回，并且相机已关机取卡。\n\n"
            "如果还没有完成，请先点“否”去相机上操作。\n\n已经完成写回了吗？",
            parent=self.root,
        ):
            return
        self._guide_mark(4, "用户确认相机 SD→DSC 写回完成")
        if not messagebox.askyesno(
            "删除卡根三件套",
            "现在删除卡根 GX9F.TXT / GX9A.TXT / GX9U.TXT 吗？\n"
            "（电脑母版备份会永久保留；删除前工具还会再备份一份到电脑。也可以稍后手动删除。）",
            parent=self.root,
        ):
            messagebox.showinfo("请稍后手动删除", "请稍后手动删除卡根 GX9F.TXT / GX9A.TXT / GX9U.TXT（电脑母版永久保留）。", parent=self.root)
            return
        t = self._require_target()
        if t is None:
            return
        if not self._confirm_write_dialog(
            "删除卡根三件套",
            [f"目标卡：{t.info.drive}　序列号={t.info.serial_text}",
             "将删除卡根：GX9F.TXT、GX9A.TXT、GX9U.TXT（先备份到电脑，删后读回确认不存在）。",
             "电脑母版备份不受影响。"],
            ok_text="确认删除",
        ):
            return

        def job():
            return guide.delete_trio_from_card(t, confirmed=True, backup_root=default_backup_root(), logger=self.logger)

        def done(res):
            msg = res.get("message", "")
            if res.get("result"):
                msg += f"\n\n电脑端备份：{res['result'].get('backup_dir')}"
            messagebox.showinfo("删除卡根三件套", msg, parent=self.root)
            if res.get("ok"):
                self._set_status("卡根三件套已删除")
            self._refresh_after_write()

        self.run_bg("删除卡根三件套（先备份 → 读回）", job, done)

    def guide_step5_write_flow(self) -> None:
        t = self._require_target()
        if t is None:
            return
        fw = self.asset_vars["GX9__V15.bin"].get().strip()
        if not fw or not Path(fw).is_file():
            fw = filedialog.askopenfilename(title="选择修改版引导固件 GX9__V15.bin（e74d9bc9…）", parent=self.root)
            if not fw:
                return
            self.asset_vars["GX9__V15.bin"].set(fw)
        try:
            chk = assets.check_file("GX9__V15.bin", Path(fw))
        except Exception as exc:
            messagebox.showerror("固件校验失败", str(exc), parent=self.root)
            return
        lines = [
            f"目标卡：{t.info.drive}　卷标={t.info.label or '(无)'}　序列号={t.info.serial_text}",
            f"固件文件：{fw}",
            f"大小：{_fmt_size(chk.size)}　SHA-256：{chk.sha256 or '—'}",
            f"锚点匹配：{chk.anchor.label if chk.ok and chk.anchor else '未匹配（' + chk.message + '）'}",
            "",
            "将写入卡根 GX9__V15.bin（先备份卡上原文件，写后读回）。",
            "⚠ 这是刷机文件：本工具只写卡，不会自动刷写。写卡后请按步骤在相机上按住回放键 ▶ 开机确认 Ver. 1.6 更新；",
            "   刷写全程约 2 分钟，禁止断电/关机/拔卡/按键；完成后立刻删除卡根 GX9__V15.bin。",
        ]
        if not chk.ok or chk.anchor is None or chk.anchor.kind != "boot":
            messagebox.showerror("固件校验失败", "引导固件必须是修改版 GX9__V15.bin（e74d9bc9…，102,538,240 B）。\n\n" + chk.message, parent=self.root)
            return
        if not self._confirm_write_dialog("第5步：写入引导固件 GX9__V15.bin", lines, ok_text="确认写入固件包"):
            self._set_status("已取消（SD 卡未改动）")
            return

        def job():
            return guide.write_boot_firmware(t, fw, confirmed=True, backup_root=default_backup_root(), logger=self.logger)

        def done(res):
            msg = res.get("message", "")
            if res.get("result"):
                msg += f"\n\n电脑端备份：{res['result'].get('backup_dir')}"
            if res.get("ok"):
                messagebox.showinfo(
                    "固件包已写入卡根",
                    msg + "\n\n现在请在相机上操作：\n"
                          "1) 关机、满电插卡；\n"
                          "2) 按住回放键（▶）不放，再拨电源开关开机；\n"
                          "3) 屏幕提示 Ver. 1.6 更新 → 确认；等约 2 分钟（禁止断电/关机/拔卡/按键）；\n"
                          "4) 自动重启后（菜单版本仍显示 1.5，正常）关机取卡；\n"
                          "5) 回到本向导点“第5步续：我已刷写完成 → 删除卡根 GX9__V15.bin…”。",
                    parent=self.root,
                )
            else:
                messagebox.showwarning("写入固件包", msg, parent=self.root)
            self._refresh_after_write()

        self.run_bg("写入 GX9__V15.bin（先备份 → 读回）", job, done)

    def guide_step5_done_flow(self) -> None:
        if not messagebox.askyesno(
            "第5步续：确认刷写完成",
            "请确认：相机已弹出 Ver. 1.6 更新并确认，约 2 分钟进度条走完，相机已自动重启并且能正常开机。\n\n"
            "已经完成更新了吗？",
            parent=self.root,
        ):
            return
        self._guide_mark(5, "用户确认 Ver.1.6 更新完成")
        t = self._require_target()
        if t is None:
            return
        if messagebox.askyesno("删除卡根 GX9__V15.bin", "现在删除卡根 GX9__V15.bin 吗？（避免以后误触发更新提示；先备份到电脑）", parent=self.root):
            if not self._confirm_write_dialog(
                "删除卡根 GX9__V15.bin",
                [f"目标卡：{t.info.drive}　序列号={t.info.serial_text}",
                 "将删除卡根 GX9__V15.bin（仅当哈希是已知引导固件 e74d9bc9… 时才删除；先备份到电脑）。"],
                ok_text="确认删除",
            ):
                return

            def job():
                return guide.delete_boot_firmware(t, confirmed=True, backup_root=default_backup_root(), logger=self.logger)

            def done(res):
                messagebox.showinfo("删除 GX9__V15.bin", res.get("message", ""), parent=self.root)
                self._refresh_after_write()

            self.run_bg("删除刷写完成的固件包", job, done)
        else:
            messagebox.showinfo("请立刻手动删除", "请立刻手动删除卡根 GX9__V15.bin（避免以后误触发更新提示）。", parent=self.root)

    def guide_step6_flow(self) -> None:
        t = self._require_target()
        if t is None:
            return
        ap = self._current_assets()
        prebaked = bool(self.prebaked_luts_var.get())
        clean = bool(self.clean_legacy_var.get())

        def job():
            return service.build_upgrade_plan(t, ap, clean_legacy=clean,
                                              include_prebaked_luts=prebaked, allow_unknown_runtime=False,
                                              logger=self.logger)

        self.run_bg("生成运行卡写卡计划（只读）", job, self._guide6_apply)

    def _guide6_apply(self, plan: card.CardPlan) -> None:
        preview = service.preview_plan(plan)
        if plan.is_noop:
            service.cleanup_plan(plan)
            self._guide_mark(6, "运行卡已是最新（无需写入）")
            messagebox.showinfo("第6步", "卡上运行文件已是最新，无需写入。\n\n" + "\n".join(preview.get("notes", [])) +
                                "\n\n请插卡冷启动验证：拔电池约 30 秒再装回开机，长按 MENU/SET ≥ 0.5 秒。", parent=self.root)
            return

        def on_success(_res: card.TransactionResult) -> None:
            self._guide_mark(6, "运行卡已写入并读回校验 PASS（待冷启动验证）")
            messagebox.showinfo(
                "第6步：插入相机验证",
                "运行卡已写入并通过读回校验。\n\n插卡 → 拔掉电池约 30 秒 → 装回电池开机 → "
                "取景约 1 秒后长按 MENU/SET ≥ 0.5 秒进入 NOVA GX9；长按 AF/AE ≥ 0.6 秒唤出 LUT 浮窗。\n\n"
                "如果没看到菜单，请核对：文件在卡根、已清理旧 navv 文件、确实拔电池冷启动。",
                parent=self.root,
            )

        self._apply_plan_flow(
            "第6步：写入运行卡", plan,
            next_text="写卡完成后：安全弹出 SD 卡 → 插回相机 → 拔掉电池约 30 秒再装回开机（冷启动）→ "
                      "取景约 1 秒后长按 MENU/SET ≥ 0.5 秒进入 NOVA GX9；长按 AF/AE ≥ 0.6 秒唤出 LUT 浮窗。",
            on_success=on_success,
        )

    # ================================================================== ③ 回滚

    def recovery_trio_flow(self) -> None:
        t = self._require_target()
        if t is None:
            return
        md = self.session.state.get("master_dir") or ""
        if not md or not Path(md).is_dir():
            md = filedialog.askdirectory(title="选择你自己的原厂 EEPROM 母版备份目录（GX9F/A/U.TXT）", parent=self.root)
            if not md:
                return
            self.session.set_value("master_dir", md)
        ps = self.asset_vars[policy.POLICY_SCRIPT_NAME].get().strip() or None
        lines = [
            f"目标卡：{t.info.drive}　卷标={t.info.label or '(无)'}　序列号={t.info.serial_text}",
            f"母版目录：{md}",
            "",
            "将把母版目录里的 GX9F.TXT / GX9A.TXT / GX9U.TXT 写入卡根（先备份卡上现有文件，写后读回）。",
            "⚠ 只能使用你自己的原厂母版，绝不能使用别人的 EEPROM 备份！",
            "写卡后请把卡插回相机，在工程菜单 ROM BACKUP → SD→DSC 写回 EEPROM；完成后删除卡根三件套。",
        ]
        if ps:
            try:
                info = policy.script_info(ps)
                lines.append(f"policy 脚本将用于核对 GX9F.TXT policy=0x00：{ps}\n  SHA-256：{info['sha256']}")
            except Exception:
                ps = None
        if not self._confirm_write_dialog("准备原厂 EEPROM 写回三件套", lines, ok_text="确认写入三件套"):
            return

        def job():
            return guide.prepare_recovery_trio(t, md, confirmed=True, backup_root=default_backup_root(),
                                               policy_script=ps, logger=self.logger)

        def done(res):
            msg = res.get("message", "")
            if res.get("result"):
                msg += f"\n\n电脑端备份：{res['result'].get('backup_dir')}"
            if res.get("ok"):
                messagebox.showinfo("原厂写回三件套已准备", msg + "\n\n下一步：插卡进相机工程菜单 ROM BACKUP → SD→DSC 写回；"
                                    "完成后删除卡根 GX9F.TXT / GX9A.TXT / GX9U.TXT。", parent=self.root)
            else:
                messagebox.showwarning("准备原厂写回三件套", msg, parent=self.root)
            self._refresh_after_write()

        self.run_bg("写入原厂母版三件套（先备份 → 读回）", job, done)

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
            messagebox.showerror("官方固件校验失败", "必须是官方 v1.5 包 GX9__V15.bin（c08354c9…，102,538,240 B）。\n\n" + chk.message, parent=self.root)
            return
        lines = [
            f"目标卡：{t.info.drive}　卷标={t.info.label or '(无)'}　序列号={t.info.serial_text}",
            f"官方固件：{fw}",
            f"大小：{_fmt_size(chk.size)}　SHA-256：{chk.sha256}",
            f"锚点：{chk.anchor.label}",
            "",
            "将写入卡根 GX9__V15.bin（先备份，写后读回）。这是回滚官方 v1.5 的固件包；本工具不会自动刷写。",
            "⚠ 彻底恢复原厂请先完成原厂 EEPROM 母版写回（见 docs/operations/rescue.md）；刷写完成后立刻删除卡根 GX9__V15.bin。",
        ]
        if not self._confirm_write_dialog("准备官方固件 v1.5 回滚包", lines, ok_text="确认写入固件包"):
            return

        def job():
            return guide.prepare_official_firmware(t, fw, confirmed=True, backup_root=default_backup_root(),
                                                   logger=self.logger)

        def done(res):
            msg = res.get("message", "")
            if res.get("result"):
                msg += f"\n\n电脑端备份：{res['result'].get('backup_dir')}"
            if res.get("ok"):
                messagebox.showinfo("官方回滚包已写入", msg + "\n\n下一步：按住回放键 ▶ 开机确认更新（约 2 分钟，禁止断电/拔卡）；"
                                    "刷完立刻删除卡根 GX9__V15.bin。", parent=self.root)
            else:
                messagebox.showwarning("准备官方回滚包", msg, parent=self.root)
            self._refresh_after_write()

        self.run_bg("写入官方固件回滚包（先备份 → 读回）", job, done)

    # ================================================================== ④ USB 驱动

    def _show_usb_status(self, st: usb_driver.DriverStatus) -> None:
        self.usb_status_head.set(st.headline)
        lines = [f"[{st.code}] {st.headline}"]
        if st.detail:
            lines.append(st.detail)
        for h in st.hints:
            lines.append("· " + h)
        self.usb_text.configure(state="normal")
        self.usb_text.delete("1.0", "end")
        self.usb_text.insert("1.0", "\n".join(lines))
        self.usb_text.configure(state="disabled")

    def usb_detect_flow(self) -> None:
        self.run_bg("检测 04DA:2370（只读 PnP）", lambda: usb_driver.detect_usb_driver(),
                    lambda st: (self._show_usb_status(st), self._set_status("USB 状态检测完成（只读）")))

    def _browse_zadig(self) -> None:
        p = filedialog.askopenfilename(title="选择本地 zadig.exe", filetypes=[("可执行文件", "*.exe"), ("所有文件", "*.*")], parent=self.root)
        if p:
            self.zadig_var.set(p)

    def usb_find_zadig_flow(self) -> None:
        explicit = self.zadig_var.get().strip() or None

        def job():
            return usb_driver.find_zadig(repo_root=service.REPO_ROOT, explicit=explicit)

        def done(zc):
            self.zadig_candidate = zc
            if zc is None:
                self.zadig_info_var.set("未找到本地 Zadig。可放到 tools/zadig/zadig.exe（不入库）、设置环境变量 GX9TOOL_ZADIG、"
                                        "或“从来源清单下载 Zadig 到用户缓存…”。")
            else:
                self.zadig_var.set(str(zc.path))
                self.zadig_info_var.set(f"来源：{zc.source}　大小：{zc.size:,} B　SHA-256：{zc.sha256}")
                self._set_status("找到本地 Zadig（请自行核对来源与 SHA-256）")

        self.run_bg("查找本地 Zadig", job, done)

    def usb_install_flow(self) -> None:
        if self.busy:
            messagebox.showinfo("请稍候", "上一个操作还在进行中。", parent=self.root)
            return

        def job_status():
            st = usb_driver.detect_usb_driver()
            return st

        def after_status(st: usb_driver.DriverStatus):
            self._show_usb_status(st)
            if st.code == "ready":
                messagebox.showinfo("驱动已就绪", st.headline, parent=self.root)
                return
            if st.code != "missing_driver":
                messagebox.showwarning("当前状态不适合自动启动 Zadig",
                                       st.headline + "\n\n" + "\n".join(st.hints), parent=self.root)
                return
            explicit = self.zadig_var.get().strip() or None
            try:
                zc = usb_driver.find_zadig(repo_root=service.REPO_ROOT, explicit=explicit)
            except Gx9ToolError as exc:
                messagebox.showerror("Zadig 不可用", str(exc), parent=self.root)
                return
            if zc is None:
                messagebox.showinfo("未找到本地 Zadig",
                                    "请先提供本地 zadig.exe（填写路径并点“查找本地 Zadig”），或使用“从来源清单下载”。\n\n"
                                    "也可以按手动步骤操作：运行 Zadig → Options → List All Devices → 选 04DA:2370 → WinUSB → Install/Replace Driver。",
                                    parent=self.root)
                return
            lines = [
                f"本地 Zadig：{zc.path}",
                f"来源：{zc.source}",
                f"大小：{zc.size:,} B",
                f"SHA-256：{zc.sha256}",
                "",
                "工具将启动上面这个 Zadig 可执行文件（不会静默安装驱动、不会运行未知二进制）。",
                "启动后请你在 Zadig 窗口里操作：",
                "  1) Options → List All Devices（勾选）",
                "  2) 在设备下拉里只选择 04DA:2370（不要选错设备！）",
                "  3) 目标驱动选择 WinUSB → 点击 Install/Replace Driver",
                "  4) 安装完成后回到本窗口；工具会自动轮询 PnP 状态直到变为“已就绪”（最长约 180 秒）。",
                "",
                "⚠ 若设备当前由 usbccgp 等其它驱动管理，请先确认不要误替换复合设备驱动。",
            ]
            if not self._confirm_write_dialog("启动 Zadig 安装 WinUSB（自动编排）", lines,
                                              checkbox_text="我已核对 Zadig 路径与 SHA-256 并了解上述步骤",
                                              ok_text="确认启动 Zadig"):
                return

            def job_install():
                return usb_driver.install_driver_via_zadig(
                    st, zc.path, confirmed=True, wait_seconds=180.0, logger=self.logger,
                )

            def done(res: usb_driver.DriverInstallResult):
                if res.status is not None:
                    self._show_usb_status(res.status)
                if res.ok:
                    messagebox.showinfo("驱动安装编排完成", res.message, parent=self.root)
                else:
                    messagebox.showwarning("驱动安装编排未完成", res.message, parent=self.root)

            self.run_bg("等待你在 Zadig 里安装 WinUSB（轮询 PnP 状态）", job_install, done)

        self.run_bg("检测 04DA:2370 驱动状态（只读）", job_status, after_status)

    def usb_download_flow(self) -> None:
        mf = filedialog.askopenfilename(
            title="选择 Zadig 来源清单（zadig_sources.json：https URL + SHA-256）",
            filetypes=[("JSON", "*.json"), ("所有文件", "*.*")], parent=self.root,
        )
        if not mf:
            return
        try:
            sources = usb_driver.load_zadig_manifest(mf)
        except Exception as exc:
            messagebox.showerror("来源清单不可用", str(exc), parent=self.root)
            return
        listing = "\n".join(f"{i + 1}) {s['url']}\n   SHA-256: {s['sha256']}" + (f"\n   说明: {s['note']}" if s.get("note") else "")
                            for i, s in enumerate(sources))
        idx = simpledialog.askinteger("选择下载来源", "可用来源：\n\n" + listing + "\n\n输入要下载的来源序号：",
                                      minvalue=1, maxvalue=len(sources), parent=self.root)
        if not idx:
            return
        src = sources[idx - 1]
        lines = [f"来源 URL：{src['url']}", f"必须匹配的 SHA-256：{src['sha256']}"]
        if src.get("size"):
            lines.append(f"期望大小：{src['size']:,} B")
        if src.get("note"):
            lines.append(f"说明：{src['note']}")
        lines += ["", "将下载到用户缓存目录（不写入仓库）；SHA-256 不符会自动丢弃文件。",
                  "请确认你信任该来源与 Zadig 许可（Zadig/libwdi 为 GPLv3）。"]
        if not self._confirm_write_dialog("从 https 来源下载 Zadig", lines,
                                          checkbox_text="我已核对来源与 SHA-256，确认下载", ok_text="确认下载"):
            return

        def job():
            return usb_driver.download_zadig(src["url"], src["sha256"], dest_dir=None, confirmed=True,
                                             expected_size=src.get("size"))

        def done(cand: usb_driver.ZadigCandidate):
            self.zadig_var.set(str(cand.path))
            self.zadig_candidate = cand
            self.zadig_info_var.set(f"来源：{cand.source}　大小：{cand.size:,} B　SHA-256：{cand.sha256}")
            messagebox.showinfo("下载完成", f"已下载并通过 SHA-256 校验：\n{cand.path}\n{cand.size:,} B\n{cand.sha256}",
                                parent=self.root)

        self.run_bg("下载 Zadig 到用户缓存并校验 SHA-256", job, done)


class _NullLoggerBridge:
    """quiet 模式：不写日志文件，只把日志送到界面日志页。"""

    path = "（quiet 模式不写日志文件）"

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
