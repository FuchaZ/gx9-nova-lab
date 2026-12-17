# -*- coding: utf-8 -*-
"""工具箱窗口（EEPROM 解锁 / 文件校验 / 原始脚本 / 备份恢复 / 自动更新）与 LUT 批量转换窗口。"""

from __future__ import annotations

import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from . import assets, consts, fsutil, lut, policy, update
from .safety import CardTx
from .theme import (
    ACCENT, BG, CARD, CARD_BORDER, DANGER, F_BODY, F_BODY_BOLD, F_H2, F_MONO,
    F_SMALL, F_SMALL_BOLD, F_TINY, MUTED, LinkLabel, RoundedButton, TEXT, TEXT2,
    SUCCESS, set_text, text_with_scroll,
)


class _ToplevelBase(tk.Toplevel):
    def __init__(self, parent, title, geometry, minsize):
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
        self.destroy()

    def show_modal(self):
        try:
            self.grab_set()
            self.focus_set()
            self.wait_window()
        except tk.TclError:
            pass


def _label(parent, text, font=F_BODY, fg=TEXT, bg=BG, **kw):
    return tk.Label(parent, text=text, font=font, fg=fg, bg=bg, anchor="w", justify="left", **kw)


# ================================================================== 工具箱

class ToolsDialog(_ToplevelBase):
    def __init__(self, app):
        super().__init__(app.root, "工具箱 · NOVA GX9", "920x680", (800, 580))
        self.app = app
        self.S = app.S
        self.latest = None
        self.txs: list[dict] = []
        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=14, pady=14)
        self.nb = nb
        self._build_lut_tab()
        self._build_policy_tab()
        self._build_hash_tab()
        self._build_script_tab()
        self._build_recovery_tab()
        self._build_update_tab()
        self._build_about_tab()

    def _tab(self, title):
        frame = tk.Frame(self.nb, bg=BG)
        self.nb.add(frame, text=title)
        return frame

    # ---------------------------------------------------------------- LUT 烘焙
    def _build_lut_tab(self):
        p = self._tab("LUT 烘焙")
        _label(p, "LUT 转换工具（cube → S5L，已集成独立版功能）", F_BODY_BOLD).pack(fill="x", padx=18, pady=(16, 6))
        d = _label(p, "选择 .cube 文件或文件夹；逐行修改机内名称（23 字节上限，重名自动 -2/-3）；"
                      "照片格调保留原标注 / 不标注 / 16 种指定；每批自动新建 S5L_日期_时间 输出目录并生成 N.S5L + S5L.TXT + MAP.TXT。只做本地转换，不写 SD 卡。",
                   F_SMALL, TEXT2, wraplength=820)
        d.pack(fill="x", padx=18, pady=(0, 12))
        RoundedButton(p, "打开 LUT 转换工具…", self._open_lut_batch, height=40, width=240).pack(anchor="w", padx=18, pady=(0, 12))
        tip = _label(p, "首次安装 / 已解锁升级流程中的「自定义 LUT」页面也支持命名、格调并直接写入 SD 卡（写前自动备份，失败自动回滚）。",
                     F_SMALL, TEXT2, wraplength=820)
        tip.pack(fill="x", padx=18)

    def _open_lut_batch(self):
        LutBatchDialog(self, self.app).show_modal()

    # ---------------------------------------------------------------- EEPROM 解锁
    def _build_policy_tab(self):
        p = self._tab("EEPROM 解锁")
        _label(p, "检查 GX9F.TXT，并把 policy 0x0000 改成 0x0001（只改磁盘上的副本）", F_BODY_BOLD).pack(fill="x", padx=18, pady=(16, 8))
        row = tk.Frame(p, bg=BG)
        row.pack(fill="x", padx=18, pady=(0, 8))
        self.policy_src = tk.StringVar()
        tk.Label(row, text="GX9F.TXT", font=F_SMALL, fg=TEXT2, bg=BG).pack(side="left", padx=(0, 8))
        ttk.Entry(row, textvariable=self.policy_src, font=F_BODY).pack(side="left", fill="x", expand=True, padx=(0, 8))
        RoundedButton(row, "浏览…", self._browse_policy, kind="secondary", height=34, width=84).pack(side="left")
        btns = tk.Frame(p, bg=BG)
        btns.pack(fill="x", padx=18, pady=(0, 10))
        RoundedButton(btns, "校验", self._verify_policy, kind="secondary", height=36, width=100).pack(side="left", padx=(0, 8))
        RoundedButton(btns, "生成解锁版…", self._emit_policy, height=36, width=150).pack(side="left")
        frame, self.policy_log = text_with_scroll(p, height=18, font=F_MONO)
        frame.pack(fill="both", expand=True, padx=18, pady=(0, 16))
        set_text(self.policy_log, "")

    def _browse_policy(self):
        fn = filedialog.askopenfilename(title="选择 GX9F.TXT", parent=self,
                                        filetypes=[("EEPROM 备份 (*.txt;*.TXT)", "*.txt;*.TXT"), ("所有文件", "*.*")])
        if fn:
            self.policy_src.set(fn)

    def _verify_policy(self):
        path = self.policy_src.get().strip()
        if not path or not Path(path).is_file():
            set_text(self.policy_log, "请先选择 GX9F.TXT。")
            return
        try:
            v = policy.verify(path)
            loc = policy.locate(path)
            lines = list(v["lines"])
            lines.append("")
            lines.extend(loc["lines"])
            if not loc["found"]:
                lines.append(loc["verdict"])
            set_text(self.policy_log, "\n".join(lines))
        except Exception as ex:  # noqa: BLE001
            set_text(self.policy_log, "出错：" + str(ex))

    def _emit_policy(self):
        path = self.policy_src.get().strip()
        if not path or not Path(path).is_file():
            set_text(self.policy_log, "请先选择 GX9F.TXT。")
            return
        dst = filedialog.asksaveasfilename(
            title="保存解锁版 GX9F.TXT", parent=self, initialfile="GX9F_解锁版.txt",
            defaultextension=".txt", filetypes=[("文本文件 (*.txt)", "*.txt"), ("所有文件", "*.*")])
        if not dst:
            return
        try:
            r = policy.emit_edited(path, dst)
            v = policy.verify(dst)
            set_text(self.policy_log, "\n".join(r["lines"]) + "\n\n" + "\n".join(v["lines"]))
        except Exception as ex:  # noqa: BLE001
            set_text(self.policy_log, "出错：" + str(ex))

    # ---------------------------------------------------------------- 文件校验
    def _build_hash_tab(self):
        p = self._tab("文件校验")
        _label(p, "计算任意文件的 SHA-256，用来核对固件和备份。", F_BODY_BOLD).pack(fill="x", padx=18, pady=(16, 8))
        row = tk.Frame(p, bg=BG)
        row.pack(fill="x", padx=18, pady=(0, 10))
        self.hash_src = tk.StringVar()
        ttk.Entry(row, textvariable=self.hash_src, font=F_BODY).pack(side="left", fill="x", expand=True, padx=(0, 8))
        RoundedButton(row, "浏览…", self._browse_hash, kind="secondary", height=34, width=84).pack(side="left")
        RoundedButton(p, "计算 SHA-256", self._calc_hash, height=38, width=160).pack(anchor="w", padx=18, pady=(0, 10))
        self.hash_result = _label(p, "选择文件后点「计算 SHA-256」。", F_SMALL, TEXT2, wraplength=820)
        self.hash_result.pack(fill="x", padx=18, pady=(0, 10))

    def _browse_hash(self):
        fn = filedialog.askopenfilename(title="选择要计算 SHA-256 的文件", parent=self)
        if fn:
            self.hash_src.set(fn)

    def _calc_hash(self):
        path = self.hash_src.get().strip()
        if not path or not Path(path).is_file():
            self.hash_result.configure(text="文件不存在。")
            return
        try:
            self.configure(cursor="watch")
            self.update_idletasks()
            sha = fsutil.sha256_file(path)
            size = Path(path).stat().st_size
            info = "文件：%s\n大小：%d 字节（%s）\n\nSHA-256：\n%s\n\n" % (
                path, size, fsutil.format_size(size), sha)
            if fsutil.equals_hash(sha, consts.LDR_SHA):
                info += "✓ 这是 GX9LDR.BIN 运行引导。"
            elif fsutil.equals_hash(sha, consts.UI_SHA):
                info += "✓ 这是 NOVAUI.BIN 界面文件。"
            elif fsutil.equals_hash(sha, consts.BOOT_SHA):
                info += "✓ 这是修改版引导固件（DC-GX9 用 GX9__V15.bin，日版 DC-GX7MK3 用 GX7M3V15.bin）。"
            elif fsutil.equals_hash(sha, consts.OFFICIAL_SHA):
                info += "✓ 这是官方原厂 v1.5 固件（不能当引导固件用）。"
            else:
                info += "未匹配已知文件。"
            self.hash_result.configure(text=info)
        except Exception as ex:  # noqa: BLE001
            self.hash_result.configure(text="出错：" + str(ex))
        finally:
            try:
                self.configure(cursor="")
            except tk.TclError:
                pass

    # ---------------------------------------------------------------- 原始脚本
    def _build_script_tab(self):
        p = self._tab("原始脚本")
        _label(p, "两个小程序已集成在应用里；这里可以查看和导出原始脚本。", F_BODY_BOLD).pack(fill="x", padx=18, pady=(16, 8))
        row = tk.Frame(p, bg=BG)
        row.pack(fill="x", padx=18, pady=(0, 8))
        self.script_choice = ttk.Combobox(row, state="readonly", font=F_SMALL, width=42,
                                          values=[self._policy_label(), consts.BAKE_SCRIPT_NAME + "（LUT 烘焙脚本）"])
        self.script_choice.current(0)
        self.script_choice.pack(side="left")
        self.script_choice.bind("<<ComboboxSelected>>", lambda _e: self._load_script())
        RoundedButton(row, "导出为 .py 文件…", self._export_script, kind="secondary", height=34, width=170).pack(side="right")
        frame, self.script_view = text_with_scroll(p, height=20, font=F_MONO, wrap="none")
        frame.pack(fill="both", expand=True, padx=18, pady=(0, 16))
        self._load_script()

    def _policy_label(self):
        return assets.policy_script_name() + "（EEPROM 解锁脚本）"

    def _script_bytes(self):
        if self.script_choice.current() == 0:
            return assets.policy_script_bytes(), assets.policy_script_name()
        return assets.asset_bytes(consts.BAKE_SCRIPT_NAME), consts.BAKE_SCRIPT_NAME

    def _load_script(self):
        try:
            data, _name = self._script_bytes()
            set_text(self.script_view, data.decode("utf-8", errors="replace"))
        except Exception as ex:  # noqa: BLE001
            set_text(self.script_view, "读取失败：" + str(ex))

    def _export_script(self):
        try:
            data, name = self._script_bytes()
        except Exception as ex:  # noqa: BLE001
            messagebox.showerror("错误", str(ex), parent=self)
            return
        dst = filedialog.asksaveasfilename(title="导出脚本", parent=self, initialfile=name,
                                           defaultextension=".py", filetypes=[("Python 脚本 (*.py)", "*.py"), ("所有文件", "*.*")])
        if not dst:
            return
        try:
            Path(dst).write_bytes(data)
            messagebox.showinfo("完成", "已导出：" + dst, parent=self)
        except Exception as ex:  # noqa: BLE001
            messagebox.showerror("错误", str(ex), parent=self)

    # ---------------------------------------------------------------- 备份 / 恢复
    def _build_recovery_tab(self):
        p = self._tab("备份 / 恢复")
        _label(p, "写卡自动备份与恢复（恢复前会再次自动备份当前卡内容）", F_BODY_BOLD).pack(fill="x", padx=18, pady=(14, 4))
        tip = _label(
            p,
            "每次写入/删除 SD 卡文件前，工具都会自动把旧文件备份到「文稿/NOVA-GX9 备份/自动备份」。"
            "选择一条记录可恢复到该次写卡前状态；只能恢复到同一张卷身份的 SD 卡。",
            F_SMALL, TEXT2, wraplength=820)
        tip.pack(fill="x", padx=18, pady=(0, 8))
        frame = tk.Frame(p, bg=BG)
        frame.pack(fill="both", expand=True, padx=18, pady=(0, 8))
        self.tx_list = tk.Listbox(frame, font=F_SMALL, bg=CARD, fg=TEXT, relief="flat", highlightthickness=1,
                                  highlightbackground=CARD_BORDER, activestyle="none", exportselection=False,
                                  selectbackground="#DCEFEB", selectforeground=TEXT, height=10)
        vsb = ttk.Scrollbar(frame, orient="vertical", command=self.tx_list.yview)
        self.tx_list.configure(yscrollcommand=vsb.set)
        self.tx_list.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        self.tx_list.bind("<<ListboxSelect>>", lambda _e: self._show_tx_detail())
        self.tx_detail = _label(p, "", F_SMALL, TEXT2, wraplength=820)
        self.tx_detail.pack(fill="x", padx=18, pady=(0, 8))
        btns = tk.Frame(p, bg=BG)
        btns.pack(fill="x", padx=18, pady=(0, 14))
        RoundedButton(btns, "刷新列表", self._refresh_tx, kind="secondary", height=36, width=104).pack(side="left", padx=(0, 8))
        RoundedButton(btns, "恢复选中备份到 SD 卡…", self._restore_tx, height=36, width=220).pack(side="left", padx=(0, 8))
        RoundedButton(btns, "打开备份文件夹", self._open_tx_folder, kind="secondary", height=36, width=148).pack(side="left")
        self._refresh_tx()

    def _refresh_tx(self):
        self.txs = CardTx.list_all()
        self.tx_list.delete(0, "end")
        state_names = {"committed": "已完成", "rolledback": "已回滚", "open": "未完成（可恢复）",
                       "rollback_failed": "回滚失败"}
        for ti in self.txs:
            st = state_names.get(ti["state"], ti["state"])
            self.tx_list.insert("end", "%s  [%s]  %s  ·  %d 项  ·  %s" % (
                ti["created"], st, ti["purpose"], ti["entry_count"], ti["root"]))
        if not self.txs:
            self.tx_detail.configure(text="还没有自动备份记录。")
        else:
            self.tx_detail.configure(text="共 %d 条记录。" % len(self.txs))

    def _selected_tx(self):
        sel = self.tx_list.curselection()
        if not sel:
            return None
        idx = sel[0]
        return self.txs[idx] if 0 <= idx < len(self.txs) else None

    def _show_tx_detail(self):
        ti = self._selected_tx()
        if ti is None:
            return
        self.tx_detail.configure(
            text="时间：%s　用途：%s　状态：%s\n备份目录：%s\n卷：%s  标识 %s  %s　改动项：%d"
                 % (ti["created"], ti["purpose"], ti["state"], ti["dir"], ti["fmt"],
                    ti["uuid"] or ti["device"] or "—", fsutil.format_size(ti["total"]), ti["entry_count"]))

    def _restore_tx(self):
        ti = self._selected_tx()
        if ti is None:
            messagebox.showinfo("未选择", "请先在列表里选择一条备份记录。", parent=self)
            return
        if self.S.card is None:
            messagebox.showwarning("未选择 SD 卡", "请先在主界面第 2 步选择相机 SD 卡。", parent=self)
            return
        if not messagebox.askyesno(
                "确认恢复写卡前",
                "将把 SD 卡恢复到这次写卡前：%s · %s\n目标卡：%s\n\n恢复前会先自动备份当前卡上的相关文件。确定继续吗？"
                % (ti["created"], ti["purpose"], self.S.card_root), parent=self):
            return
        try:
            self.configure(cursor="watch")
            self.update_idletasks()
            ok, msg = CardTx.restore(ti["dir"], self.S.card_root)
            if ok:
                messagebox.showinfo("恢复完成", msg, parent=self)
            else:
                messagebox.showwarning("恢复未完成", msg, parent=self)
            self._refresh_tx()
        except Exception as ex:  # noqa: BLE001
            messagebox.showerror("恢复失败", "恢复失败：" + str(ex), parent=self)
        finally:
            try:
                self.configure(cursor="")
            except tk.TclError:
                pass

    def _open_tx_folder(self):
        try:
            fsutil.ensure_dir(CardTx.tx_root())
            fsutil.open_in_file_manager(CardTx.tx_root())
        except Exception as ex:  # noqa: BLE001
            messagebox.showerror("打开失败", str(ex), parent=self)

    # ---------------------------------------------------------------- 自动更新
    def _build_update_tab(self):
        p = self._tab("自动更新")
        self.update_current = _label(p, "", F_BODY_BOLD, wraplength=820)
        self.update_current.pack(fill="x", padx=18, pady=(14, 6))
        self._refresh_update_current()
        self.auto_update_var = tk.BooleanVar(value=assets.auto_check_enabled())
        cb = tk.Checkbutton(
            p, text="启动时自动检查并下载最新运行卡载荷（需要联网）", variable=self.auto_update_var,
            onvalue=True, offvalue=False, command=self._toggle_auto_update, font=F_SMALL, fg=TEXT,
            bg=BG, activebackground=BG, selectcolor=CARD, highlightthickness=0, bd=0, anchor="w")
        cb.pack(fill="x", padx=18, pady=(0, 6))
        hint = _label(p,
                      "更新来源：GitHub 仓库 FuchaZ/gx9-nova-lab 的最新 Release。只下载 GX9LDR.BIN / NOVAUI.BIN 并用 Release SHA-256 校验，"
                      "校验不过不会启用；不会替换本应用，也不会自动下载 102 MB 引导固件。",
                      F_SMALL, TEXT2, wraplength=820)
        hint.pack(fill="x", padx=18, pady=(0, 10))
        btns = tk.Frame(p, bg=BG)
        btns.pack(fill="x", padx=18, pady=(0, 10))
        self.check_btn = RoundedButton(btns, "检查最新 Release", self._check_update, height=36, width=160)
        self.check_btn.pack(side="left", padx=(0, 8))
        self.dl_btn = RoundedButton(btns, "下载并校验最新运行文件", self._download_update, kind="secondary", height=36, width=210)
        self.dl_btn.configure(state="disabled")
        self.dl_btn.pack(side="left", padx=(0, 8))
        RoundedButton(btns, "打开更新目录", self._open_update_dir, kind="secondary", height=36, width=130).pack(side="left")
        frame, self.update_log = text_with_scroll(p, height=14, font=F_MONO)
        frame.pack(fill="both", expand=True, padx=18, pady=(0, 16))
        set_text(self.update_log, "点击「检查最新 Release」开始。当前程序 v%s，内置载荷 %s。"
                 % (consts.APP_VERSION, consts.EMBEDDED_RELEASE_TAG))

    def _refresh_update_current(self):
        try:
            ldr = assets.get_ldr_info()
            ui = assets.get_ui_info()
            self.update_current.configure(
                text="当前载荷：%s · %s\nGX9LDR.BIN  %s  %s　NOVAUI.BIN  %s  %s"
                     % (ldr.source, ldr.tag, fsutil.short_hash(ldr.sha), fsutil.format_size(ldr.size),
                        fsutil.short_hash(ui.sha), fsutil.format_size(ui.size)))
        except Exception as ex:  # noqa: BLE001
            self.update_current.configure(text="读取当前载荷失败：" + str(ex))

    def _toggle_auto_update(self):
        assets.set_auto_check_enabled(bool(self.auto_update_var.get()))

    def _append_update_log(self, text):
        if self._closed:
            return
        try:
            self.update_log.configure(state="normal")
            self.update_log.insert("end", text)
            self.update_log.see("end")
            self.update_log.configure(state="disabled")
        except tk.TclError:
            pass

    def _run_bg(self, work, on_ok, on_err):
        def runner():
            try:
                res = work()
            except Exception as ex:  # noqa: BLE001
                try:
                    self.after(0, lambda: self._safe_ui(on_err, ex))
                except (tk.TclError, RuntimeError):
                    pass
                return
            try:
                self.after(0, lambda: self._safe_ui(on_ok, res))
            except (tk.TclError, RuntimeError):
                pass
        threading.Thread(target=runner, daemon=True).start()

    def _safe_ui(self, fn, arg):
        if self._closed:
            return
        try:
            if self.winfo_exists():
                fn(arg)
        except tk.TclError:
            pass

    def _check_update(self):
        self.check_btn.configure(state="disabled")
        self.dl_btn.configure(state="disabled")
        set_text(self.update_log, "正在检查 GitHub 最新 Release …")
        self._run_bg(update.check_latest, self._check_done, self._check_failed)

    def _check_done(self, rel):
        self.latest = rel
        avail, detail = update.is_update_available(rel)
        lines = [
            "最新 Release：" + rel["tag"],
            "名称：" + rel["name"],
            "发布：" + rel["published_at"],
            "页面：" + rel["html_url"],
            "",
        ]
        for a in rel["assets"]:
            lines.append("  %s  %s%s" % (a["name"], fsutil.format_size(a["size"]),
                                          ("  " + fsutil.short_hash(a["sha"])) if a["sha"] else ""))
        lines.extend(["", detail])
        set_text(self.update_log, "\n".join(lines))
        self.check_btn.configure(state="normal")
        has_both = update.find_asset(rel, consts.LDR_NAME) is not None and update.find_asset(rel, consts.UI_NAME) is not None
        self.dl_btn.configure(state=("normal" if (avail and has_both) else "disabled"))

    def _check_failed(self, ex):
        set_text(self.update_log, "检查失败：%s\n请检查网络连接（GitHub API 可能需要代理/重试）。" % ex)
        self.check_btn.configure(state="normal")
        self.dl_btn.configure(state="disabled")

    def _download_update(self):
        if self.latest is None:
            return
        self.check_btn.configure(state="disabled")
        self.dl_btn.configure(state="disabled")
        self._append_update_log("\n开始下载并校验…\n")

        def status(s):
            try:
                self.after(0, lambda: self._append_update_log(s + "\n"))
            except (tk.TclError, RuntimeError):
                pass

        self._run_bg(lambda: update.download_payload(self.latest, status), self._download_done, self._download_failed)

    def _download_done(self, msg):
        self._append_update_log("\n" + msg + "\n")
        self._refresh_update_current()
        self.check_btn.configure(state="normal")

    def _download_failed(self, ex):
        self._append_update_log("\n更新失败：%s\n" % ex)
        self.check_btn.configure(state="normal")

    def _open_update_dir(self):
        try:
            root = assets.update_root()
            fsutil.ensure_dir(root)
            fsutil.open_in_file_manager(root)
        except Exception as ex:  # noqa: BLE001
            messagebox.showerror("打开失败", str(ex), parent=self)

    # ---------------------------------------------------------------- 关于
    def _build_about_tab(self):
        p = self._tab("关于")
        text = (
            "%s  v%s\n\n"
            "安装内容：%s\n"
            "适用机型：Panasonic Lumix DC-GX9 / GX7 Mark III（MC282），官方固件 Ver. 1.5\n\n"
            "本工具把 gx9-nova-lab 的安装流程做成了向导，并集成：\n"
            "· GX9LDR.BIN / NOVAUI.BIN（AGPL-3.0，来自 xwx-maker/nova nova-gx9 v15.0 与本项目修改）\n"
            "· %s（GPLv3，来自 hoangphi01/novax9 v0.1.0）\n"
            "· bake_s5l_gx9.py（AGPL-3.0，gx9-nova-lab）\n\n"
            "首次安装涉及 EEPROM 修改和修改版引导固件刷写，风险由使用者自行承担。"
            % (consts.APP_NAME, consts.APP_VERSION, consts.NOVA_VERSION, assets.policy_script_name())
        )
        lbl = _label(p, text, F_BODY, TEXT, wraplength=800)
        lbl.pack(fill="x", padx=18, pady=(18, 10))
        LinkLabel(p, consts.PROJECT_URL, lambda: fsutil.open_url(consts.PROJECT_URL), bg=BG, font=F_BODY).pack(
            anchor="w", padx=18, pady=(0, 12))


# ================================================================== LUT 批量转换

class LutBatchDialog(_ToplevelBase):
    def __init__(self, parent, app=None):
        super().__init__(parent, "LUT 转换工具 · cube → S5L（集成版）", "960x760", (840, 640))
        self.app = app
        self.entries: list[dict] = []
        self._selected_idx = None
        self._build()

    def _build(self):
        bg = BG
        _label(self, "把 .cube 文件或文件夹加入下方列表，批量转换成相机可用的 17³ S5L 文件。\n"
                     "只做本地转换，不读写 SD 卡；支持机内名称、重名自动 -2/-3、照片格调与 MAP.TXT 对照表。",
               F_SMALL, TEXT2, wraplength=900).pack(fill="x", padx=18, pady=(12, 8))
        row = tk.Frame(self, bg=bg)
        row.pack(fill="x", padx=18, pady=(0, 8))
        RoundedButton(row, "添加 .cube 文件…", self._pick_files, kind="secondary", height=34, width=144).pack(side="left", padx=(0, 8))
        RoundedButton(row, "从文件夹导入…", self._pick_folder, kind="secondary", height=34, width=138).pack(side="left", padx=(0, 8))
        RoundedButton(row, "清空列表", self._clear, kind="secondary", height=34, width=96).pack(side="left")

        tree_frame = tk.Frame(self, bg=bg)
        tree_frame.pack(fill="both", expand=True, padx=18, pady=(0, 8))
        cols = ("file", "title", "style", "status")
        self.tree = ttk.Treeview(tree_frame, columns=cols, show="headings", height=7, selectmode="browse")
        for c, label, w in (("file", "文件", 230), ("title", "机内名称", 200),
                            ("style", "照片格调", 150), ("status", "状态", 250)):
            self.tree.heading(c, text=label)
            self.tree.column(c, width=w, anchor="w")
        self.tree.tag_configure("done", foreground=SUCCESS)
        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", lambda _e: self._load_selected_editor())

        edit_row = tk.Frame(self, bg=bg)
        edit_row.pack(fill="x", padx=18, pady=(0, 6))
        tk.Label(edit_row, text="选中项名称", font=F_SMALL, fg=TEXT2, bg=bg).pack(side="left")
        self.edit_title = ttk.Entry(edit_row, width=24, font=F_BODY)
        self.edit_title.pack(side="left", padx=(8, 12))
        tk.Label(edit_row, text="照片格调", font=F_SMALL, fg=TEXT2, bg=bg).pack(side="left")
        self.edit_style = ttk.Combobox(edit_row, values=lut.CHOICE_LABELS, state="readonly", width=14, font=F_SMALL)
        self.edit_style.current(0)
        self.edit_style.pack(side="left", padx=(8, 12))
        RoundedButton(edit_row, "应用到选中", self._apply_editor, kind="secondary", height=32).pack(side="left", padx=(0, 6))
        RoundedButton(edit_row, "恢复默认", self._reset_editor, kind="secondary", height=32).pack(side="left")

        out_row = tk.Frame(self, bg=bg)
        out_row.pack(fill="x", padx=18, pady=(0, 4))
        tk.Label(out_row, text="输出根目录", font=F_SMALL, fg=TEXT2, bg=bg).pack(side="left")
        self.out_root = tk.StringVar(value=str(fsutil.documents_new() / "LUT 输出"))
        ttk.Entry(out_row, textvariable=self.out_root, font=F_BODY, width=52).pack(side="left", fill="x", expand=True, padx=(8, 8))
        RoundedButton(out_row, "浏览…", self._pick_out_root, kind="secondary", height=32, width=68).pack(side="left", padx=(0, 10))
        tk.Label(out_row, text="起始槽位", font=F_SMALL, fg=TEXT2, bg=bg).pack(side="left")
        self.start_slot = tk.IntVar(value=1)
        tk.Spinbox(out_row, from_=1, to=64, width=4, textvariable=self.start_slot, font=F_BODY,
                   relief="flat", highlightthickness=1, highlightbackground=CARD_BORDER, bg=CARD,
                   justify="center").pack(side="left", padx=(6, 0))

        note = _label(self, "每批转换会在输出根目录下新建 S5L_日期_时间 子文件夹，内含 N.S5L、S5L.TXT 和 MAP.TXT；最多 64 个。",
                      F_TINY, MUTED, wraplength=900)
        note.pack(fill="x", padx=18, pady=(0, 6))

        action = tk.Frame(self, bg=bg)
        action.pack(fill="x", padx=18, pady=(0, 6))
        RoundedButton(action, "开始转换（生成 S5L + S5L.TXT + MAP.TXT）", self._convert_all,
                      height=38, width=360).pack(side="left")
        self.status = tk.Label(action, text="", font=F_SMALL, fg=TEXT2, bg=bg, anchor="w", justify="left")
        self.status.pack(side="left", fill="x", expand=True, padx=(12, 0))

        frame, self.log = text_with_scroll(self, height=8, font=F_MONO)
        frame.pack(fill="both", expand=True, padx=18, pady=(0, 14))
        set_text(self.log, "点「添加 .cube 文件…」或「从文件夹导入…」开始。\n")

    def _append_log(self, text):
        try:
            self.log.configure(state="normal")
            self.log.insert("end", text)
            self.log.see("end")
            self.log.configure(state="disabled")
        except tk.TclError:
            pass

    def _set_status(self, text, fg=TEXT2):
        self.status.configure(text=text, fg=fg)

    def _pick_files(self):
        files = filedialog.askopenfilenames(
            title="选择 .cube 文件（可多选）", parent=self,
            filetypes=[("3D LUT (*.cube)", "*.cube"), ("所有文件", "*.*")])
        if files:
            self._add_paths(list(files))

    def _pick_folder(self):
        folder = filedialog.askdirectory(title="选择包含 .cube 文件的文件夹", parent=self)
        if not folder:
            return
        try:
            files = sorted([p for p in Path(folder).iterdir()
                            if p.is_file() and p.suffix.lower() == ".cube"], key=lambda p: p.name.lower())
        except OSError as ex:
            messagebox.showwarning("无法读取文件夹", str(ex), parent=self)
            return
        self._add_paths([str(f) for f in files])

    def _pick_out_root(self):
        folder = filedialog.askdirectory(title="选择 LUT 输出根目录（每批会自动新建 S5L_日期_时间 子文件夹）", parent=self)
        if folder:
            self.out_root.set(folder)

    def _clear(self):
        self.entries.clear()
        self._selected_idx = None
        self._refresh_grid()

    def _add_paths(self, paths):
        added = 0
        errors = []
        existing = {lut.key(e["source"]) for e in self.entries}
        for p in paths:
            if len(self.entries) >= 64:
                errors.append("最多 64 个 LUT，其余文件已忽略。")
                break
            full = str(Path(p).resolve())
            if lut.key(full) in existing:
                continue
            try:
                cube = lut.read_cube(full)
                self.entries.append({
                    "source": full, "file_name": Path(full).name, "cube_size": cube.size,
                    "title_override": "", "style_choice": "AUTO", "title": "",
                    "style_code": 0, "style_text": "保留原标注（无）",
                    "slot": 0, "done": False, "status": "待转换", "output_size": 0, "sha": "",
                })
                existing.add(lut.key(full))
                added += 1
            except Exception as ex:  # noqa: BLE001
                errors.append("%s：%s" % (Path(full).name, ex))
        self._rebuild_plans_safe()
        self._refresh_grid()
        self._append_log("已加入 %d 个 .cube，共 %d 个。\n" % (added, len(self.entries)))
        if errors:
            self._append_log("\n".join(errors) + "\n")

    def _rebuild_plans_safe(self):
        try:
            self._rebuild_plans()
        except Exception as ex:  # noqa: BLE001
            self._set_status(str(ex), DANGER)

    def _rebuild_plans(self):
        if not self.entries:
            return
        paths = [e["source"] for e in self.entries]
        titles = {}
        styles = {}
        for e in self.entries:
            k = lut.key(e["source"])
            if e["title_override"]:
                titles[k] = e["title_override"]
            styles[k] = e["style_choice"]
        plans = lut.build_plans(paths, titles, styles)
        for i, e in enumerate(self.entries):
            if i >= len(plans):
                break
            e["title"] = plans[i]["title"]
            e["style_code"] = plans[i]["style_code"]
            e["style_text"] = lut.style_display(e["style_choice"], e["style_code"])

    def _refresh_grid(self):
        try:
            current = self.tree.selection()
            sel = int(current[0]) if current else self._selected_idx
        except (ValueError, tk.TclError):
            sel = self._selected_idx
        self.tree.delete(*self.tree.get_children())
        for i, e in enumerate(self.entries):
            self.tree.insert("", "end", iid=str(i), tags=("done",) if e["done"] else (),
                             values=(e["file_name"], e["title"], e["style_text"], e["status"]))
        if self.entries:
            if sel is None or sel < 0 or sel >= len(self.entries):
                sel = 0
            try:
                self.tree.selection_set(str(sel))
                self._selected_idx = sel
            except tk.TclError:
                pass
        else:
            self._selected_idx = None
        self._load_selected_editor()
        if not self.entries:
            self._set_status("", TEXT2)
        else:
            self._set_status("已选 %d 个，点击下方「开始转换」。" % len(self.entries), TEXT2)

    def _selection_index(self):
        try:
            sel = self.tree.selection()
        except (AttributeError, tk.TclError):
            return None
        if not sel:
            return None
        try:
            idx = int(sel[0])
        except ValueError:
            return None
        return idx if 0 <= idx < len(self.entries) else None

    def _load_selected_editor(self):
        idx = self._selection_index()
        if idx is None:
            self.edit_title.configure(state="normal")
            self.edit_title.delete(0, "end")
            self.edit_title.configure(state="disabled")
            self.edit_style.configure(state="disabled")
            return
        e = self.entries[idx]
        self.edit_title.configure(state="normal")
        self.edit_title.delete(0, "end")
        self.edit_title.insert(0, e["title_override"] or e["title"])
        self.edit_style.configure(state="readonly")
        self.edit_style.current(lut.choice_index(e["style_choice"]))

    def _apply_editor(self):
        idx = self._selection_index()
        if idx is None:
            self._set_status("请先在列表里选择一个 LUT。", MUTED)
            return
        e = self.entries[idx]
        title = (self.edit_title.get() or "").strip()
        style_idx = self.edit_style.current()
        style = lut.CHOICE_VALUES[style_idx] if 0 <= style_idx < len(lut.CHOICE_VALUES) else "AUTO"
        old_title, old_style = e["title_override"], e["style_choice"]
        e["title_override"] = title
        e["style_choice"] = style
        try:
            self._rebuild_plans()
            self._append_log("已更新：%s → 机内名称「%s」，格调 %s\n" % (e["file_name"], e["title"], e["style_text"]))
            self._set_status("已更新 %s / %s" % (e["title"], e["style_text"]), SUCCESS)
        except Exception as ex:  # noqa: BLE001
            e["title_override"], e["style_choice"] = old_title, old_style
            self._set_status(str(ex), DANGER)
        self._selected_idx = idx
        self._refresh_grid()

    def _reset_editor(self):
        idx = self._selection_index()
        if idx is None:
            return
        self.entries[idx]["title_override"] = ""
        self.entries[idx]["style_choice"] = "AUTO"
        self._rebuild_plans_safe()
        self._selected_idx = idx
        self._refresh_grid()

    @staticmethod
    def _unique_batch_dir(root: Path) -> Path:
        stamp = "S5L_" + time.strftime("%Y%m%d_%H%M%S")
        d = root / stamp
        n = 2
        while d.exists():
            d = root / (stamp + "_%d" % n)
            n += 1
        return d

    def _convert_all(self):
        if not self.entries:
            messagebox.showinfo("没有文件", "请先添加 .cube 文件（点「添加 .cube 文件…」或「从文件夹导入…」）。", parent=self)
            return
        batch_dir = None
        try:
            self._rebuild_plans()
            try:
                start = int(self.start_slot.get())
            except (tk.TclError, ValueError):
                start = 1
            if start < 1 or start + len(self.entries) - 1 > 64:
                raise fsutil.ToolError("起始槽位 %d 加 %d 个文件超出 1..64 范围。" % (start, len(self.entries)))
            root_s = (self.out_root.get() or "").strip()
            if not root_s:
                root_s = str(fsutil.documents_new() / "LUT 输出")
                self.out_root.set(root_s)
            root = fsutil.ensure_dir(root_s)
            batch_dir = self._unique_batch_dir(root)
            batch_dir.mkdir(parents=True, exist_ok=True)
            manifest = ["# LUTS manifest (1..64.S5L; generated by NOVA GX9 安装助手)"]
            map_lines = ["S5L 文件\t机内名称\t照片格调\t源文件"]
            slot = start
            ok = 0
            for e in self.entries:
                cube = lut.read_cube(e["source"])
                blob = lut.make_s5l(cube, e["title"], 17, e["style_code"])
                if len(blob) != consts.S5L17_SIZE:
                    raise fsutil.ToolError("输出大小异常：" + str(len(blob)))
                out_file = batch_dir / ("%d.S5L" % slot)
                out_file.write_bytes(blob)
                info = lut.inspect_s5l(out_file)
                if not info["ok"]:
                    raise fsutil.ToolError("写入后检查失败：" + info["text"])
                sha = fsutil.sha256_bytes(blob)
                e["slot"] = slot
                e["done"] = True
                e["output_size"] = len(blob)
                e["sha"] = sha
                e["status"] = "✓ %d.S5L  %s" % (slot, fsutil.short_hash(sha))
                manifest.append("%d.S5L\t%s" % (slot, e["title"]))
                map_lines.append("%d.S5L\t%s\t%s\t%s" % (
                    slot, e["title"], lut.style_name_for_map(e["style_code"]), e["source"]))
                self._append_log("%s  →  %d.S5L  （17³，%d B，名称：%s，格调：%s）\n" % (
                    e["source"], slot, len(blob), e["title"], lut.style_name_for_map(e["style_code"])))
                slot += 1
                ok += 1
            (batch_dir / "S5L.TXT").write_text("\r\n".join(manifest) + "\r\n", encoding="utf-8")
            (batch_dir / "MAP.TXT").write_text("\r\n".join(map_lines) + "\r\n", encoding="utf-8")
            self._append_log("\n完成：%d 个 LUT → %s\n包含 N.S5L、S5L.TXT、MAP.TXT。\n" % (ok, batch_dir))
            self._set_status("转换完成：%d 个 → %s" % (ok, batch_dir), SUCCESS)
            self._refresh_grid()
        except Exception as ex:  # noqa: BLE001
            if batch_dir is not None and batch_dir.exists():
                try:
                    import shutil
                    shutil.rmtree(batch_dir, ignore_errors=True)
                except OSError:
                    pass
            self._append_log("\n出错：%s\n" % ex)
            self._set_status("未完成：%s" % ex, DANGER)
