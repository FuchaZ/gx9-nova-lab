# -*- coding: utf-8 -*-
"""工具箱窗口（EEPROM 解锁 / 文件校验 / 原始脚本 / 备份恢复 / 自动更新 / 更新日志 / 关于）。"""

from __future__ import annotations

import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from . import assets, consts, fsutil, policy, payload, releasenotes, route as route_mod, update
from .helpdialogs import ChangelogDialog
from .safety import CardTx
from .theme import (
    ACCENT, BG, CARD, CARD_BORDER, DANGER, F_BODY, F_BODY_BOLD, F_MONO,
    F_SMALL, F_SMALL_BOLD, F_TINY, LinkLabel, MUTED, RoundedButton, TEXT, TEXT2,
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


def _label(parent, text, font=F_BODY, fg=TEXT, bg=BG, **kw):
    return tk.Label(parent, text=text, font=font, fg=fg, bg=bg, anchor="w", justify="left", **kw)


class ToolsDialog(_ToplevelBase):
    def __init__(self, app, initial_tab: int = 0):
        super().__init__(app.root, "工具箱 · NOVA GX9", "940x720", (820, 600))
        self.app = app
        self.S = app.S
        self.latest = None
        self.latest_route = route_mod.LITE
        self.txs: list[dict] = []
        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=14, pady=14)
        self.nb = nb
        self._build_policy_tab()
        self._build_hash_tab()
        self._build_script_tab()
        self._build_recovery_tab()
        self._build_update_tab()
        self._build_changelog_tab()
        self._build_about_tab()
        if 0 <= initial_tab < len(nb.tabs()):
            nb.select(initial_tab)

    def _tab(self, title):
        frame = tk.Frame(self.nb, bg=BG)
        self.nb.add(frame, text=title)
        return frame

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
            desc = route_mod.describe_hash(sha)
            if desc:
                info += "✓ 这是 " + desc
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
        _label(p, "EEPROM 解锁脚本已集成在应用里；这里可以查看和导出原始脚本。", F_BODY_BOLD).pack(fill="x", padx=18, pady=(16, 8))
        row = tk.Frame(p, bg=BG)
        row.pack(fill="x", padx=18, pady=(0, 8))
        _label(row, assets.policy_script_name() + "（EEPROM 解锁脚本）", F_SMALL, TEXT2).pack(side="left")
        RoundedButton(row, "导出为 .py 文件…", self._export_script, kind="secondary", height=34, width=170).pack(side="right")
        frame, self.script_view = text_with_scroll(p, height=20, font=F_MONO, wrap="none")
        frame.pack(fill="both", expand=True, padx=18, pady=(0, 16))
        try:
            set_text(self.script_view, assets.policy_script_bytes().decode("utf-8", errors="replace"))
        except Exception as ex:  # noqa: BLE001
            set_text(self.script_view, "读取失败：" + str(ex))

    def _export_script(self):
        try:
            data = assets.policy_script_bytes()
            name = assets.policy_script_name()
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
        self.update_current.pack(fill="x", padx=18, pady=(12, 4))
        self._refresh_update_current()

        row = tk.Frame(p, bg=BG)
        row.pack(fill="x", padx=18, pady=(2, 4))
        tk.Label(row, text="更新路线：", font=F_SMALL, fg=TEXT2, bg=BG).pack(side="left")
        self.route_box = ttk.Combobox(row, state="readonly", width=30, font=F_SMALL,
                                      values=["NOVA Lite（本项目）", "NOVA Max（上游 xwx-maker/nova）"])
        self.route_box.current(1 if self.S.route == route_mod.MAX else 0)
        self.route_box.pack(side="left", padx=(4, 0))
        self.route_box.bind("<<ComboboxSelected>>", self._on_route_change)

        self.auto_update_var = tk.BooleanVar(value=assets.auto_check_enabled())
        cb = tk.Checkbutton(
            p, text="启动时自动检查并下载两条路线的最新运行卡载荷（需要联网）", variable=self.auto_update_var,
            onvalue=True, offvalue=False, command=self._toggle_auto_update, font=F_SMALL, fg=TEXT,
            bg=BG, activebackground=BG, selectcolor=CARD, highlightthickness=0, bd=0, anchor="w")
        cb.pack(fill="x", padx=18, pady=(0, 4))
        hint = _label(p,
                      "只更新运行卡载荷（Lite：GX9LDR.BIN / NOVAUI.BIN；Max：再加 NOVALUTS.BIN），不替换应用，也不下载引导固件。"
                      "也可以把新版本文件放到程序旁/上级目录的文件夹，工具会自动识别最高版本。",
                      F_SMALL, TEXT2, wraplength=820)
        hint.pack(fill="x", padx=18, pady=(0, 8))
        btns = tk.Frame(p, bg=BG)
        btns.pack(fill="x", padx=18, pady=(0, 8))
        self.check_btn = RoundedButton(btns, "检查最新 Release", self._check_update, height=36, width=170)
        self.check_btn.pack(side="left", padx=(0, 8))
        self.dl_btn = RoundedButton(btns, "下载并校验最新运行文件", self._download_update, kind="secondary", height=36, width=230)
        self.dl_btn.configure(state="disabled")
        self.dl_btn.pack(side="left", padx=(0, 8))
        RoundedButton(btns, "打开更新目录", self._open_update_dir, kind="secondary", height=36, width=140).pack(side="left")
        frame, self.update_log = text_with_scroll(p, height=14, font=F_MONO)
        frame.pack(fill="both", expand=True, padx=18, pady=(0, 14))
        set_text(self.update_log,
                 "选择路线后点击「检查最新 Release」；启动时自动更新可勾选上方选项。\n"
                 "当前程序 v%s，NOVA Lite 内置载荷 %s；NOVA Max 会自动检测附近文件或从上游最新 Release 获取。"
                 % (consts.APP_VERSION, consts.EMBEDDED_RELEASE_TAG))

    def _on_route_change(self, _e=None):
        self.latest = None
        self.dl_btn.configure(state="disabled")

    def _refresh_update_current(self):
        try:
            ldr = payload.get_info(route_mod.LITE, consts.LDR_NAME)
            ui = payload.get_info(route_mod.LITE, consts.UI_NAME)
            lite = route_mod.get(route_mod.LITE)
            max_spec = route_mod.get(route_mod.MAX)
            self.update_current.configure(
                text="NOVA Lite：%s · %s（LDR %s / UI %s，LUT 上限 %d）\nNOVA Max：%s（LUT 上限 %d）" % (
                    ldr.source, ldr.tag, fsutil.short_hash(ldr.sha), fsutil.short_hash(ui.sha),
                    lite.lut_limit, payload.max_status_text(), max_spec.lut_limit))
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
        route = route_mod.MAX if self.route_box.current() == 1 else route_mod.LITE
        self.check_btn.configure(state="disabled")
        self.dl_btn.configure(state="disabled")
        set_text(self.update_log, "正在检查 GitHub 最新 Release …")

        def work():
            rel = update.check_latest(route)
            avail, detail = update.is_update_available(route, rel)
            return route, rel, avail, detail

        self._run_bg(work, self._check_done, self._check_failed)

    def _check_done(self, res):
        route, rel, avail, detail = res
        self.latest = rel
        self.latest_route = route
        lines = [
            "更新路线：" + route_mod.get(route).label,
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
        has_all = all(update.find_asset(rel, f.name) is not None for f in route_mod.get(route).files)
        self.dl_btn.configure(state=("normal" if (avail and has_all) else "disabled"))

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
        route = self.latest_route
        rel = self.latest

        def status(s):
            try:
                self.after(0, lambda: self._append_update_log(s + "\n"))
            except (tk.TclError, RuntimeError):
                pass

        self._run_bg(lambda: update.download_payload(route, rel, status), self._download_done, self._download_failed)

    def _download_done(self, msg):
        self._append_update_log("\n" + msg + "\n")
        self._refresh_update_current()
        self.check_btn.configure(state="normal")
        try:
            self.app.update_header_version()
        except Exception:  # noqa: BLE001
            pass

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

    # ---------------------------------------------------------------- 更新日志
    def _build_changelog_tab(self):
        p = self._tab("更新日志")
        intro, entries = releasenotes.read_intro()
        intro_lbl = _label(p, intro if intro else "选择版本查看该版本的更新说明。", F_SMALL, TEXT2, wraplength=860)
        intro_lbl.pack(fill="x", padx=18, pady=(12, 6))

        center = tk.Frame(p, bg=BG)
        center.pack(fill="both", expand=True, padx=18, pady=(0, 8))
        self.changelog_list = tk.Listbox(
            center, width=30, font=F_BODY, bg=CARD, fg=TEXT, relief="flat", highlightthickness=1,
            highlightbackground=CARD_BORDER, activestyle="none", exportselection=False,
            selectbackground="#DCEFEB", selectforeground=TEXT, height=18)
        self.changelog_list.pack(side="left", fill="y", padx=(0, 10))
        frame, self.changelog_view = text_with_scroll(center, height=18, font=F_BODY, bg=CARD, wrap="word")
        frame.pack(side="left", fill="both", expand=True)
        self._changelog_entries = entries
        for e in entries:
            self.changelog_list.insert("end", e["heading"])
        self.changelog_list.bind("<<ListboxSelect>>", lambda _e: self._show_changelog())
        if entries:
            self.changelog_list.selection_set(0)
            self._show_changelog()
        row = tk.Frame(p, bg=BG)
        row.pack(fill="x", padx=18, pady=(0, 12))
        RoundedButton(row, "在独立窗口打开…", self._open_changelog, kind="secondary", height=36, width=190).pack(side="left")
        _label(row, "NOVA Lite / NOVA Max 两条路线均可从本地目录或在线 Release 更新。",
               F_SMALL, MUTED).pack(side="left", padx=(12, 0))

    def _show_changelog(self):
        sel = self.changelog_list.curselection()
        if not sel:
            return
        idx = sel[0]
        if 0 <= idx < len(self._changelog_entries):
            set_text(self.changelog_view, self._changelog_entries[idx]["text"])

    def _open_changelog(self):
        ChangelogDialog(self).show_modal()

    # ---------------------------------------------------------------- 关于
    def _build_about_tab(self):
        p = self._tab("关于")
        lite = route_mod.get(route_mod.LITE)
        max_spec = route_mod.get(route_mod.MAX)
        text = (
            "%s  v%s\n\n"
            "可选两条固件路线（底包相同，只互换 SD 卡根运行文件）：\n"
            "· NOVA Lite（本项目）：%s\n"
            "  GX9LDR.BIN / NOVAUI.BIN（AGPL-3.0，内置并支持本地/在线更新）\n"
            "· NOVA Max（上游 xwx-maker/nova）：%s\n"
            "  GX9LDR.BIN / NOVAUI.BIN / NOVALUTS.BIN（AGPL-3.0，支持本地目录自动检测或从上游最新 Release 下载）\n"
            "适用机型：Panasonic Lumix DC-GX9 / GX7 Mark III（MC282），官方固件 Ver. 1.5\n\n"
            "GitHub 项目地址：\n"
            "· 本项目（FuchaZ）：%s\n"
            "· 上游项目（xwx-maker/nova）：%s\n"
            "特别感谢：@JQK 对本工具源码的贡献！\n\n"
            "另集成：gx9_setpolicy.py（GPLv3，来自 hoangphi01/novax9 v0.1.0）\n"
            "首次安装涉及 EEPROM 修改和修改版引导固件刷写，风险由使用者自行承担。"
            % (consts.APP_NAME, consts.APP_VERSION, lite.version, max_spec.version,
               consts.PROJECT_URL, consts.MAX_PROJECT_URL)
        )
        _label(p, text, F_BODY, TEXT, wraplength=840).pack(fill="x", padx=20, pady=(20, 12))
        LinkLabel(p, consts.PROJECT_URL, lambda: fsutil.open_url(consts.PROJECT_URL),
                  bg=BG, font=F_BODY).pack(anchor="w", padx=20, pady=(0, 6))
        LinkLabel(p, consts.MAX_PROJECT_URL, lambda: fsutil.open_url(consts.MAX_PROJECT_URL),
                  bg=BG, font=F_BODY).pack(anchor="w", padx=20, pady=(0, 8))
        tk.Label(p, text="特别感谢：@JQK 的工具源码贡献", font=F_BODY_BOLD, fg=ACCENT, bg=BG,
                 anchor="w").pack(fill="x", padx=20, pady=(0, 10))
        RoundedButton(p, "查看各版本更新日志", self._open_changelog, kind="secondary",
                      height=38, width=220).pack(anchor="w", padx=20, pady=(0, 12))
