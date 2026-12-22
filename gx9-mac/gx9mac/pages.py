# -*- coding: utf-8 -*-
"""向导各页面：开始 / 选卡 / 检查文件 / 备份 / 写入 / 首次安装三步 / LUT / 验收 / 完成 / 恢复原厂。"""

from __future__ import annotations

import os
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from . import assets, bootdownload, cardops, consts, fsutil, lut, payload, policy, route as route_mod, update
from .base import PageBase, TextViewDialog
from .safety import CardGuard, CardTx
from .state import InstallMode
from .theme import (
    ACCENT, BG, CARD, CARD_BORDER, DANGER, DANGER_BG, F_BODY, F_BODY_BOLD, F_H2,
    F_H3, F_SMALL, F_SMALL_BOLD, F_TIMER, F_TINY, INFO_BG, INFO_BORDER, INFO_TEXT,
    MUTED, NEUTRAL_BG, Pill, RoundedButton, RoundedPanel, SUCCESS, SUCCESS_BG,
    TEXT, TEXT2, WARN_TEXT,
)


def _short_hash(sha: str) -> str:
    return fsutil.short_hash(sha)


def _fmt(n) -> str:
    return fsutil.format_size(n)


def _is_apple_double(name: str) -> bool:
    return name.startswith("._") or name == ".DS_Store"


class AssetRow:
    def __init__(self, page: PageBase, name: str, desc: str, size_text="—", sha_text="—"):
        self.page = page
        self.panel = page.card(pady=(0, 8), inner_padx=14, inner_pady=10)
        p = self.panel.inner
        p.grid_columnconfigure(0, weight=1)
        left = tk.Frame(p, bg=CARD)
        left.grid(row=0, column=0, sticky="w")
        self.name = tk.Label(left, text=name, font=F_BODY_BOLD, fg=TEXT, bg=CARD, anchor="w")
        self.name.pack(fill="x")
        self.desc = tk.Label(left, text=desc, font=F_SMALL, fg=TEXT2, bg=CARD, anchor="w",
                             justify="left", wraplength=400)
        self.desc.pack(fill="x", pady=(2, 0))
        right = tk.Frame(p, bg=CARD)
        right.grid(row=0, column=1, sticky="e", padx=(10, 12))
        self.size = tk.Label(right, text=size_text, font=F_SMALL, fg=TEXT2, bg=CARD, anchor="e")
        self.size.pack(anchor="e")
        self.sha = tk.Label(right, text=sha_text, font=F_TINY, fg=MUTED, bg=CARD, anchor="e")
        self.sha.pack(anchor="e")
        self.pill = Pill(p, "检查中", True, bg=CARD)
        self.pill.grid(row=0, column=2, sticky="e")


# ================================================================== 开始

class StartPage(PageBase):
    PAGE_TITLE = "把 NOVA 装进你的相机"
    PAGE_SUBTITLE = "适用 DC-GX9 / GX7 Mark III（MC282）· 官方固件必须为 Ver. 1.5"
    HINT = "先选固件路线：NOVA Lite（本项目）或 NOVA Max（xwx-maker/nova 上游）；两条路线底包相同，只互换卡根运行文件。"

    def build(self):
        from .theme import OptionCard
        if fsutil.is_translocated():
            self.callout(
                "warn",
                "macOS 正在从临时只读位置运行这个应用（App Translocation），应用可能读不到分享包里的文件。"
                "请退出后把 App 拖到「应用程序」或分享包文件夹，并在终端执行："
                "xattr -dr com.apple.quarantine \"/路径/NOVA GX9 固件刷入助手.app\" 再打开。", pady=(0, 10))
        self.h2("选择固件路线")
        self.route_cards = {}
        routes = [
            (route_mod.LITE, "NOVA Lite（本项目 · 默认）",
             "NOVA Lite 移植版 + LUT 浮窗 v2；.cube 放 LUTS/；运行文件已内置，可自动识别本地/在线新版本。"),
            (route_mod.MAX, "NOVA Max（xwx-maker/nova 上游）",
             "上游 NOVA Max：控制中心/双面板/三边手势/构图线 + NOVALUTS.BIN；自动检测附近文件或联网获取最新版。"),
        ]
        for r, title, desc in routes:
            card = OptionCard(self.body, title, desc, lambda rr=r: self.pick_route(rr))
            card.pack(fill="x", pady=(0, 8))
            self.route_cards[r] = card
        self.muted("两条路线底包相同（引导固件 / EEPROM 步骤完全一致），只互换 SD 卡根的运行文件；以后也可以直接互换卡根文件切换。")

        self.preview_btn = self.btn(self.body, "预览全部界面（演示模式 · 不写卡）",
                                    self._on_preview, kind="secondary", width=340)
        self.preview_btn.pack(anchor="w", pady=(2, 4))
        self.muted("预览模式只模拟界面：不会访问 SD 卡、不会下载固件、不会刷写相机。")

        self.h2("你的相机之前安装过 NOVA 吗？")
        self.option_cards = {}
        options = [
            (InstallMode.FIRST_INSTALL, "从来没有装过（首次安装）",
             "从来没装过（原厂机身）。需要改相机设置并刷一次固件，有风险，约 30 分钟。"),
            (InstallMode.UPGRADE, "已经装过 NOVA",
             "开机长按 MENU/SET 能看到 NOVA GX9 菜单（以前装过）。只需写入 SD 卡，约 5 分钟。"),
            (InstallMode.PROBE, "我不确定",
             "先写入 SD 卡插回相机试一下：能进 NOVA 菜单说明装过；不能就从头安装。"),
            (InstallMode.RESTORE, "恢复原厂（卸载 NOVA）",
             "把相机恢复成原厂，并刷回松下官方 v1.5 固件。需要电脑里还留着自己相机的原厂备份。"),
        ]
        for mode, title, desc in options:
            card = OptionCard(self.body, title, desc, lambda m=mode: self.pick(m))
            card.pack(fill="x", pady=(0, 8))
            self.option_cards[mode] = card

        self.h2("开始前请确认")
        self.bullet("相机「设置 → 版本显示」显示 DC-GX9 / GX7 Mark III 和 Ver. 1.5；不是就先别继续。")
        self.bullet("电池满电；刷写时绝对不能断电、拔卡或按键。")
        self.bullet("把相机的 SD 卡用读卡器接到 Mac；卡里的照片先备份。")

        self.callout("warn",
                     "首次安装会修改相机并刷入修改版固件，属非官方操作，有变砖风险。请自行决定是否继续。")

        self.agree_var = tk.BooleanVar(value=bool(self.S.disclaimer))
        self.agree_cb = self.check(self.body, "我已经阅读并理解风险告知，自愿承担一切后果。",
                                   self.agree_var, on_change=self._on_agree)
        self.agree_cb.pack(fill="x", pady=(2, 4))
        self.link(self.body, "查看完整风险告知与回滚方法",
                  lambda: TextViewDialog.show(self, "风险告知与回滚方法", consts.DISCLAIMER))
        self.link(self.body, "关于本工具与致谢", lambda: self.app.show_tools(6))
        self.callout("info", "如果相机固件低于 1.5：先用官方 v1.5 升级后再使用本工具。")

    def _on_preview(self):
        if self.S.preview:
            messagebox.showinfo(
                "预览模式",
                "当前已经是预览模式：\n\n"
                "· 点「下一步」按顺序看完整流程\n"
                "· 也可以直接点左侧任意步骤\n"
                "· 在开始页可以切换 4 种安装流程\n\n"
                "本模式不会读写 SD 卡或刷写相机。关闭并重新打开程序可回到正常模式。",
                parent=self)
            return
        self.app.enter_preview()

    def _on_agree(self):
        self.S.disclaimer = bool(self.agree_var.get())

    def pick_route(self, route):
        self.app.set_route(route)
        for r, card in self.route_cards.items():
            card.set_selected(r == self.S.route)
        self.update_nav()

    def pick(self, mode: int):
        self.S.mode = mode
        for m, card in self.option_cards.items():
            card.set_selected(m == mode)
        self.app.refresh_flow_preview()
        self.update_nav()

    def on_enter(self):
        for r, card in self.route_cards.items():
            card.set_selected(r == self.S.route)
        for m, card in self.option_cards.items():
            card.set_selected(m == self.S.mode)
        self.agree_var.set(bool(self.S.disclaimer))
        if hasattr(self, "preview_btn"):
            try:
                self.preview_btn.configure(
                    text="当前已是预览模式（自由查看全部步骤）" if self.S.preview else "预览全部界面（演示模式 · 不写卡）")
            except tk.TclError:
                pass
        self.update_nav()

    @property
    def can_next(self) -> bool:
        return bool(self.S.disclaimer) and self.S.mode != InstallMode.UNSET

    @property
    def next_text(self) -> str:
        return "下一步：选择 SD 卡"


# ================================================================== 选择 SD 卡

class CardPage(PageBase):
    PAGE_TITLE = "选择相机的 SD 卡"
    PAGE_SUBTITLE = "请用读卡器把相机里的 SD 卡接到 Mac。不要选择电脑硬盘。"
    HINT = "本工具不会格式化 SD 卡，也不会删除你的照片。"

    def build(self):
        self._loading = False
        self.writable = False
        self.write_error = ""
        self.volumes: list = []
        self.text("插好读卡器后点「刷新磁盘列表」。下面只列出可移动的 FAT32 / exFAT SD 卡（挂载在 /Volumes 下）。")
        row = tk.Frame(self.body, bg=BG)
        row.pack(fill="x", pady=(0, 8))
        self.btn(row, "刷新磁盘列表", self.refresh_drives, kind="secondary").pack(side="left")

        list_frame = tk.Frame(self.body, bg=BG)
        list_frame.pack(fill="x", pady=(0, 4))
        self.listbox = tk.Listbox(
            list_frame, height=4, font=F_BODY, bg=CARD, fg=TEXT, relief="flat",
            highlightthickness=1, highlightbackground=CARD_BORDER, highlightcolor=ACCENT,
            activestyle="none", exportselection=False, selectbackground="#DCEFEB",
            selectforeground=TEXT, bd=0,
        )
        vsb = ttk.Scrollbar(list_frame, orient="vertical", command=self.listbox.yview)
        self.listbox.configure(yscrollcommand=vsb.set)
        self.listbox.pack(side="left", fill="x", expand=True)
        vsb.pack(side="right", fill="y")
        self.listbox.bind("<<ListboxSelect>>", self._on_select_event)

        self.hint_label = tk.Label(self.body, text="", font=F_SMALL, fg=MUTED, bg=BG, anchor="w", justify="left")
        self.hint_label.pack(fill="x", pady=(0, 6))
        self.detail = self.callout("neutral", "还没有选择磁盘。", pady=(0, 8))

        self.confirm_var = tk.BooleanVar(value=False)
        self.confirm_cb = self.check(self.body, "我确认这张卡就是相机里的存储卡，卡里的照片已经备份。", self.confirm_var)
        self.confirm_cb.pack(fill="x", pady=(0, 4))
        self.link(self.body, "没有看到我的卡？", self._show_help)

    def _show_help(self):
        TextViewDialog.show(
            self, "没有看到 SD 卡",
            "可以按下面的顺序检查：\n\n"
            "1. 读卡器是否插紧，换一个 USB / USB-C 口或转接头试试。\n"
            "2. 打开「访达」，在侧边栏看「位置」里是否出现了这张卡（也可以按 ⌘⇧G 输入 /Volumes 查看）。\n"
            "3. 本工具只接受 FAT32 / exFAT 的可移动 SD 卡；APFS、HFS+、NTFS 或电脑内置硬盘不会出现在列表里。\n"
            "4. 换一个读卡器或换一台电脑再试。\n"
            "5. 如果卡是写保护或只读，请检查读卡器/SD 卡上的写保护开关。\n\n"
            "注意：不要选择 Macintosh HD 等系统盘，也不要在「磁盘工具」里格式化这张卡。\n"
            "如果 macOS 弹出「无法识别此磁盘」，请先点「推出」后重新插卡，或换读卡器。")

    def on_enter(self):
        self.refresh_drives()

    def refresh_drives(self):
        self._loading = True
        try:
            if self.S.preview:
                if self.S.card is None:
                    self.S.card = self.app.make_preview_card()
                self.volumes = [self.S.card]
                self.listbox.delete(0, "end")
                self.listbox.insert("end", self.S.card.display())
                self.hint_label.configure(text="预览模式：已模拟插入 1 张 SD 卡（不会访问真实磁盘）。", fg=TEXT2)
                self.listbox.selection_set(0)
                self.listbox.activate(0)
            else:
                self.volumes = assets_volumes_list()
                self.listbox.delete(0, "end")
                for v in self.volumes:
                    self.listbox.insert("end", v.display())
                if not self.volumes:
                    self.hint_label.configure(text="没有检测到可移动 SD 卡。请插好读卡器后点「刷新磁盘列表」。", fg=DANGER)
                    self.S.card = None
                    self.detail.set("没有检测到 SD 卡。只接受 FAT32 / exFAT 的可移动卡（挂载在 /Volumes）。", "danger")
                    self.writable = False
                    self.confirm_var.set(False)
                    self.confirm_cb.configure(state="disabled")
                    self.update_nav()
                    return
                self.hint_label.configure(text="检测到 %d 张卡，请选择相机 SD 卡。" % len(self.volumes), fg=MUTED)
                idx = 0
                if self.S.card is not None:
                    for i, v in enumerate(self.volumes):
                        if v.root == self.S.card.root:
                            idx = i
                            break
                self.listbox.selection_set(idx)
                self.listbox.activate(idx)
        finally:
            self._loading = False
        self.select_drive(0 if self.S.preview and self.volumes else (self.listbox.curselection()[0] if self.listbox.curselection() else None))

    def _on_select_event(self, _e=None):
        if self._loading:
            return
        sel = self.listbox.curselection()
        self.select_drive(sel[0] if sel else None)

    def select_drive(self, idx):
        if idx is None or idx < 0 or idx >= len(self.volumes):
            self.S.card = None
            self.writable = False
            self.detail.set("还没有选择磁盘。", "neutral")
            self.confirm_var.set(False)
            self.confirm_cb.configure(state="disabled")
            self.update_nav()
            return
        v = self.volumes[idx]
        self.S.card = v
        if self.S.preview:
            self.writable = True
            self.write_error = ""
            names = "、".join(f.name for f in route_mod.get(self.S.route).files)
            self.detail.set(
                "挂载点：%s      卷标：%s\n文件系统：%s      总容量：%s      可用：%s\n"
                "检查通过（预览模拟：未向卡写入任何文件）\n卡根已有：%s、GX9CFG.BIN，LUTS 2 个"
                % (v.root, v.label, v.fs_type, _fmt(v.total), _fmt(v.free), names), "neutral")
            self.confirm_var.set(True)
            self.confirm_cb.configure(state="normal")
            self.update_nav()
            return
        ok, err = CardGuard.can_write(v.root)
        self.writable = ok
        self.write_error = err
        if not ok:
            self.detail.set("这张卡不能写入：" + err + "\n请选择相机的 SD 卡；不要选择系统盘或其他格式的磁盘。", "danger")
            self.confirm_var.set(False)
            self.confirm_cb.configure(state="disabled")
            self.update_nav()
            return
        old = cardops.scan_payload(v.root)
        luts = cardops.count_luts(v.root)
        space_ok = v.free > 5 * 1024 * 1024
        lines = [
            "挂载点：%s      卷标：%s" % (v.root, v.label or "（无）"),
            "文件系统：%s      总容量：%s      可用：%s" % (v.fs_type or "未知", _fmt(v.total), _fmt(v.free)),
            "写入前检查：通过（只读检查，未向卡写入任何文件）",
            ("卡根已有：" + "、".join(e.name for e in old) + (("，LUTS %d 个" % luts) if luts > 0 else ""))
            if old else "卡根尚未发现 NOVA 文件",
        ]
        if not space_ok:
            lines.append("可用空间不足 5 MB，无法继续。请先清理卡上文件或换一张卡。")
        self.detail.set("\n".join(lines), "neutral" if space_ok else "danger")
        self.confirm_var.set(False)
        self.confirm_cb.configure(state="normal" if space_ok else "disabled")
        self.update_nav()

    @property
    def can_next(self) -> bool:
        if self.S.card is None or not self.writable:
            return False
        if not self.confirm_var.get():
            return False
        return self.S.card.free > 5 * 1024 * 1024


def assets_volumes_list():
    from . import volumes
    return volumes.list_volumes()


# ================================================================== 检查文件

class AssetsPage(PageBase):
    PAGE_TITLE = "检查安装文件"
    PAGE_SUBTITLE = "NOVA Lite 的运行文件已内置；引导固件（约 98 MB）需要下载或放到程序旁边。"
    HINT = "第 3 步只会检查，不会写卡。"

    def build(self):
        self.embedded_ok = False
        self.boot_ok = False
        self.downloaded_busy = False
        self.max_busy = False
        self.text("安装需要的文件：")
        self.ldr_row = AssetRow(self, consts.LDR_NAME, "运行引导", "—", "？")
        self.ui_row = AssetRow(self, consts.UI_NAME, "界面与中文字库", "—", "？")
        self.luts_row = AssetRow(self, consts.LUTS_NAME, "内置胶卷 LUT 库（NOVA Max 需要）", "—", "？")
        self.policy_row = AssetRow(self, assets.policy_script_name(), "EEPROM 解锁脚本 · 内置", "—", "—")
        self.boot_row = AssetRow(self, consts.BOOT_NAME, "修改版引导固件 · 需自备（首次安装用）", "—", "？")

        row = tk.Frame(self.body, bg=BG)
        row.pack(fill="x", pady=(0, 8))
        self.btn(row, "重新检查", self.check_all, kind="secondary").pack(side="left", padx=(0, 8))
        self.btn(row, "手动选择引导固件…", self.pick_boot, kind="secondary").pack(side="left", padx=(0, 8))
        self.download_btn = self.btn(row, "一键下载引导固件（约 98 MB）", self.download_boot, kind="secondary")
        self.download_btn.pack(side="left")

        self.max_row = tk.Frame(self.body, bg=BG)
        self.max_row.pack(fill="x", pady=(0, 8))
        self.download_max_btn = self.btn(self.max_row, "下载最新 NOVA Max 运行文件（约 1.1 MB）",
                                         self.download_max, kind="secondary")
        self.download_max_btn.pack(side="left")

        self.note_label = tk.Label(self.body, text="", font=F_SMALL, fg=TEXT2, bg=BG,
                                   anchor="w", justify="left")
        self.note_label.pack(fill="x", pady=(0, 8))
        self.bind_wrap(self.note_label, 740)
        self.callout("info",
                     "首次安装需要修改版引导固件（约 98 MB）。点「一键下载引导固件」会自动下载并校验；"
                     "也可以把下载好的文件放到程序旁的「素材/引导固件-修改版」文件夹，或点「手动选择引导固件…」。"
                     "日版机身文件名用 GX7M3V15.bin。")
        self.link(self.body, "打开项目主页（需要联网）", lambda: fsutil.open_url(consts.PROJECT_URL))

    def on_enter(self):
        if not self.S.preview and not self.S.boot_firmware_path and self.S.mode == InstallMode.FIRST_INSTALL:
            found, _note = assets.find_boot_firmware()
            if found:
                self.S.boot_firmware_path = found
        self.check_all()
        self.app.update_header_version()

    def check_all(self):
        spec = route_mod.get(self.S.route)
        is_max = self.S.route == route_mod.MAX
        self.set_texts(
            subtitle=("NOVA Max 需要 GX9LDR.BIN、NOVAUI.BIN、NOVALUTS.BIN：放到程序附近目录会自动识别最新版本，也可从上游最新 Release 下载。"
                      if is_max else
                      "NOVA Lite 的运行文件已内置；把新版本 GX9LDR.BIN / NOVAUI.BIN 放到程序附近目录会自动识别并使用。"))
        if is_max:
            if not self.max_row.winfo_manager():
                self.max_row.pack(fill="x", pady=(0, 8), before=self.note_label)
        else:
            self.max_row.pack_forget()

        if self.S.preview:
            self.embedded_ok = True
            self._set_preview_payload_row(self.ldr_row, spec, consts.LDR_NAME, "运行引导")
            self._set_preview_payload_row(self.ui_row, spec, consts.UI_NAME, "界面与中文字库")
            if is_max:
                self._set_preview_payload_row(self.luts_row, spec, consts.LUTS_NAME, "内置胶卷 LUT 库")
            else:
                self._set_lite_luts_row()
            self._set_embedded_script(self.policy_row)
            self.boot_ok = True
            self.boot_row.size.configure(text=_fmt(consts.BOOT_SIZE))
            self.boot_row.sha.configure(text=_short_hash(consts.BOOT_SHA))
            self.boot_row.desc.configure(text="修改版引导固件 · 预览示例（%s）" % consts.BOOT_NAME)
            self.boot_row.pill.set("✓ 已找到", True)
            self.note_label.configure(text="所需文件已校验，可以继续。（预览模式：以上为演示数据，不会访问真实文件）", fg=SUCCESS)
            self.app.update_header_version()
            self.update_nav()
            return

        self.embedded_ok = True
        self.embedded_ok &= self._check_payload(self.ldr_row, payload.get_info(self.S.route, consts.LDR_NAME), "运行引导")
        self.embedded_ok &= self._check_payload(self.ui_row, payload.get_info(self.S.route, consts.UI_NAME), "界面与中文字库")
        if is_max:
            self.embedded_ok &= self._check_payload(self.luts_row, payload.get_info(self.S.route, consts.LUTS_NAME), "内置胶卷 LUT 库")
        else:
            self._set_lite_luts_row()
        payload_ok = self.embedded_ok
        self._set_embedded_script(self.policy_row)

        self.boot_ok = False
        path = self.S.boot_firmware_path
        if path and Path(path).is_file():
            kind = assets.classify_file(path)
            if kind == "boot":
                self.boot_ok = True
                self.boot_row.size.configure(text=_fmt(Path(path).stat().st_size))
                self.boot_row.sha.configure(text=_short_hash(consts.BOOT_SHA))
                self.boot_row.desc.configure(text="修改版引导固件 · " + self._short_path(path))
                self.boot_row.pill.set("✓ 已找到", True)
            elif kind == "official":
                self.boot_row.size.configure(text=_fmt(Path(path).stat().st_size))
                self.boot_row.sha.configure(text=_short_hash(consts.OFFICIAL_SHA))
                self.boot_row.desc.configure(text="这是官方原厂 v1.5 固件，不能当引导固件用")
                self.boot_row.pill.set("文件不对", False)
            else:
                self.boot_row.desc.configure(text="文件大小或哈希不对：" + self._short_path(path))
                self.boot_row.pill.set("校验失败", False)
        else:
            found, note = assets.find_boot_firmware()
            if found:
                self.S.boot_firmware_path = found
                self.boot_ok = True
                self.boot_row.size.configure(text=_fmt(Path(found).stat().st_size))
                self.boot_row.sha.configure(text=_short_hash(consts.BOOT_SHA))
                self.boot_row.desc.configure(text="修改版引导固件 · " + self._short_path(found))
                self.boot_row.pill.set("✓ 已找到", True)
            else:
                self.boot_row.size.configure(text="—")
                self.boot_row.sha.configure(text="—")
                self.boot_row.desc.configure(text="修改版引导固件 · 未找到（首次安装必需）")
                self.boot_row.pill.set("需要提供", False)
                self.note_label.configure(
                    text=note + " 请点「一键下载引导固件」，或把 GX9__V15.bin 放到程序旁「素材/引导固件-修改版」文件夹，或点「手动选择引导固件…」。",
                    fg=DANGER)

        if not payload_ok:
            self.note_label.configure(
                text="还没找到 NOVA Max 运行文件（GX9LDR.BIN / NOVAUI.BIN / NOVALUTS.BIN）。"
                     "点「下载最新 NOVA Max 运行文件」，或把三个文件放到程序旁/上级目录的文件夹（会自动识别最新版本）。",
                fg=DANGER)
        elif not self.boot_ok and self.S.mode != InstallMode.FIRST_INSTALL:
            self.boot_row.pill.set("可选", True, neutral=True)
            self.note_label.configure(text="已解锁机身升级不需要引导固件。", fg=TEXT2)
        elif self.boot_ok:
            self.note_label.configure(text="所需文件都已校验，可以继续。", fg=SUCCESS)
        elif not self.note_label.cget("text"):
            self.note_label.configure(text="首次安装还需要修改版引导固件（约 98 MB）。", fg=DANGER)
        self.app.update_header_version()
        self.update_nav()

    def _set_lite_luts_row(self):
        self.luts_row.size.configure(text="—")
        self.luts_row.sha.configure(text="—")
        self.luts_row.desc.configure(text="内置胶卷 LUT 库 · NOVA Lite 不需要（直接读取 LUTS/*.cube）")
        self.luts_row.pill.set("不需要", True, neutral=True)

    def _set_preview_payload_row(self, row: AssetRow, spec, name: str, label: str):
        f = spec.find_file(name)
        if f is None:
            return
        row.size.configure(text=_fmt(f.size))
        row.sha.configure(text=_short_hash(f.sha))
        row.desc.configure(text=label + " · 预览（演示）")
        row.pill.set("✓ 演示可用", True)

    def _short_path(self, path: str) -> str:
        try:
            base = str(fsutil.app_dir().resolve())
            p = str(Path(path).resolve())
            if p.startswith(base + os.sep):
                return "本目录/" + p[len(base) + 1:]
        except Exception:  # noqa: BLE001
            pass
        return fsutil.short_path(path, 56)

    def _check_payload(self, row: AssetRow, info, label: str) -> bool:
        try:
            if info is None:
                raise fsutil.ToolError("未知的运行文件")
            if not info.data:
                row.size.configure(text=_fmt(info.size))
                row.sha.configure(text=_short_hash(info.sha))
                row.desc.configure(text="%s · 未找到（%s）" % (label, info.source))
                row.pill.set("未找到", False)
                return False
            actual = fsutil.sha256_bytes(info.data)
            row.size.configure(text=_fmt(info.size))
            row.sha.configure(text=_short_hash(actual))
            ok = fsutil.equals_hash(actual, info.sha)
            row.desc.configure(text="%s · %s%s" % (label, info.source, (" · " + info.tag) if info.tag else ""))
            if not ok:
                pill = "校验失败"
            elif info.source == "内置":
                pill = "✓ 已内置"
            elif info.verified:
                pill = "✓ 已找到并校验"
            else:
                pill = "✓ 已找到（结构检查）"
            row.pill.set(pill, ok)
            return ok
        except Exception as ex:  # noqa: BLE001
            row.desc.configure(text=label + " · 读取失败")
            row.pill.set("读取失败", False)
            self.note_label.configure(text=str(ex), fg=DANGER)
            return False

    def _set_embedded_script(self, row: AssetRow):
        try:
            data = assets.policy_script_bytes()
            row.size.configure(text=_fmt(len(data)))
            row.sha.configure(text=_short_hash(fsutil.sha256_bytes(data)))
            row.pill.set("✓ 已内置", True)
        except Exception:  # noqa: BLE001
            row.pill.set("缺失", False)
            self.embedded_ok = False

    def pick_boot(self):
        if self.S.preview:
            self.note_label.configure(text="预览模式：已模拟选择引导固件并通过校验（不会打开文件选择器）。", fg=SUCCESS)
            self.update_nav()
            return
        fn = filedialog.askopenfilename(
            title="选择修改版引导固件（GX9__V15.bin / 日版 GX7M3V15.bin）", parent=self,
            filetypes=[("固件文件 (*.bin)", "*.bin"), ("所有文件", "*.*")])
        if not fn:
            return
        kind = assets.classify_file(fn)
        if kind == "boot":
            self.S.boot_firmware_path = fn
            self.check_all()
        elif kind == "official":
            messagebox.showwarning(
                "文件不对",
                "你选的是官方原厂 v1.5 固件（哈希 %s）。\n\n"
                "它只能用于“相机低于 1.5 时升级到 1.5”，不能当作引导固件刷写，否则安装不会生效。\n"
                "请选择来自 novax9 v0.1.0 的修改版引导固件（DC-GX9 为 GX9__V15.bin，日版 GX7 Mark III 为 GX7M3V15.bin，内容相同）。"
                % _short_hash(consts.OFFICIAL_SHA), parent=self)
        else:
            messagebox.showwarning(
                "校验失败",
                "这个文件的大小或 SHA-256 与预期不符，不能使用。\n\n预期：102,538,240 B，SHA-256 %s"
                % _short_hash(consts.BOOT_SHA), parent=self)

    def download_boot(self):
        if self.S.preview:
            self.note_label.configure(text="✓ 引导固件已下载并通过校验（预览模式：模拟结果，未联网）。", fg=SUCCESS)
            self.update_nav()
            return
        if self.downloaded_busy:
            return
        self.downloaded_busy = True
        self.download_btn.configure(state="disabled")
        self.note_label.configure(text="正在下载引导固件（约 98 MB），完成后会自动校验…", fg=TEXT2)

        def work():
            return bootdownload.download(lambda pct, nbytes: self.after(
                0, lambda: self._download_progress(pct, nbytes)))

        def runner():
            try:
                path = work()
            except Exception as ex:  # noqa: BLE001
                self.after(0, lambda: self._download_boot_done(None, ex))
                return
            self.after(0, lambda: self._download_boot_done(path, None))

        threading.Thread(target=runner, daemon=True).start()

    def _download_progress(self, pct, nbytes):
        try:
            if self.winfo_exists():
                self.note_label.configure(
                    text="正在下载引导固件… %d%%（%s）" % (pct, _fmt(nbytes)), fg=TEXT2)
        except tk.TclError:
            pass

    def _download_boot_done(self, path, err):
        self.downloaded_busy = False
        try:
            self.download_btn.configure(state="normal")
            if path:
                self.S.boot_firmware_path = path
                self.check_all()
                self.note_label.configure(text="✓ 引导固件已下载并通过校验：" + self._short_path(path), fg=SUCCESS)
            else:
                self.note_label.configure(text=str(err).replace("\n", " "), fg=DANGER)
                messagebox.showwarning("下载引导固件失败", str(err), parent=self)
            self.update_nav()
        except tk.TclError:
            pass

    def download_max(self):
        if self.S.preview:
            self.note_label.configure(text="✓ 已模拟下载 NOVA Max 运行文件并通过校验（预览模式：不联网、不写文件）。", fg=SUCCESS)
            self.update_nav()
            return
        if self.max_busy:
            return
        self.max_busy = True
        self.download_max_btn.configure(state="disabled")
        self.note_label.configure(text="正在从上游获取最新 NOVA Max 运行文件…", fg=TEXT2)

        def status(s):
            try:
                self.after(0, lambda: self.note_label.configure(text=s, fg=TEXT2))
            except (tk.TclError, RuntimeError):
                pass

        def runner():
            try:
                msg = update.download_max_payload(status)
            except Exception as ex:  # noqa: BLE001
                self.after(0, lambda: self._download_max_done(None, ex))
                return
            self.after(0, lambda: self._download_max_done(msg, None))

        threading.Thread(target=runner, daemon=True).start()

    def _download_max_done(self, msg, err):
        self.max_busy = False
        try:
            self.download_max_btn.configure(state="normal")
            if msg:
                self.check_all()
                self.note_label.configure(text="✓ " + msg.replace("\n", " "), fg=SUCCESS)
            else:
                self.note_label.configure(text=str(err).replace("\n", " "), fg=DANGER)
                messagebox.showwarning("下载 NOVA Max 运行文件失败", str(err), parent=self)
            self.update_nav()
        except tk.TclError:
            pass

    @property
    def can_next(self) -> bool:
        return bool(self.embedded_ok and (self.S.mode != InstallMode.FIRST_INSTALL or self.boot_ok))


# ================================================================== 备份旧文件

class BackupPage(PageBase):
    PAGE_TITLE = "备份卡上的旧文件"
    PAGE_SUBTITLE = "写卡前，先把会被替换或删除的文件备份到电脑。"
    HINT = "备份只读取 SD 卡，不会改动你的照片。"

    def build(self):
        self.text("下面的文件如果已经存在，会被本工具替换或清理。建议全部备份：")
        self.existing = self.callout("neutral", "正在检查…", pady=(0, 8))
        self.backup_luts_var = tk.BooleanVar(value=True)
        self.clean_legacy_var = tk.BooleanVar(value=True)
        self.check(self.body, "同时备份卡上的 LUTS 文件夹（不会删除）", self.backup_luts_var).pack(fill="x", pady=(0, 2))
        self.clean_cb = self.check(
            self.body, "备份完成后清理旧版遗留文件：" + "、".join(consts.LEGACY_FILES), self.clean_legacy_var)
        self.clean_cb.configure(fg=TEXT2)
        self.clean_cb.pack(fill="x", pady=(0, 8))
        self.backup_btn = self.btn(self.body, "备份到电脑", self.run_backup, kind="primary")
        self.backup_btn.pack(anchor="w", pady=(0, 8))
        self.result = self.callout("neutral", "尚未备份。", pady=(0, 8))
        self.callout("neutral",
                     "备份位置默认在「文稿/NOVA-GX9 备份」下，每次安装都会新建一个带时间戳的文件夹。GX9CFG.BIN（你的界面/水印设置）和 LUTS 会被保留。")

    def on_enter(self):
        self.scan_existing()

    def scan_existing(self):
        if self.S.preview:
            self.existing.set(
                "检测到以下文件（预览示例）：\nGX9LDR.BIN  %s   NOVAUI.BIN  %s\nGX9CFG.BIN 12.0 KB   LUTS/ 共 2 个 LUT 文件"
                % (_fmt(route_mod.get(self.S.route).files[0].size),
                   _fmt(route_mod.get(self.S.route).files[1].size)), "neutral")
            self.backup_btn.configure(state="normal")
            self.update_nav()
            return
        if self.S.card is None:
            self.existing.set("还没有选择 SD 卡，请回到第 2 步选择。", "danger")
            self.result.set("等待选择 SD 卡。", "neutral")
            self.update_nav()
            return
        files = cardops.scan_payload(self.S.card_root)
        legacy = cardops.scan_legacy(self.S.card_root)
        luts = cardops.count_luts(self.S.card_root)
        lines = []
        for e in files:
            lines.append("· %s   %s" % (e.name, _fmt(e.size)))
        for e in legacy:
            lines.append("· %s（旧版遗留）" % e.name)
        if luts > 0:
            lines.append("· LUTS/  共 %d 个 LUT 文件" % luts)
        if not lines:
            self.existing.set("卡根没有旧版 NOVA 文件，不需要备份。", "success")
            self.S.backup_done = True
            self.S.backup_skipped = True
            self.update_nav()
            return
        self.existing.set("检测到以下文件：\n" + "\n".join(lines), "neutral")
        self.update_nav()

    def run_backup(self):
        if self.S.preview:
            if not self.S.backup_dir:
                self.S.backup_dir = str(fsutil.documents_new() / "卡备份-预览")
            self.S.backup_done = True
            self.S.backup_skipped = False
            self.result.set("备份完成，共 4 项。\n已清理：NOVAHOLD.CFG、NOVAUI.CFG（预览模拟）\n备份位置：" + self.S.backup_dir, "success")
            self.update_nav()
            return
        if self.S.card is None:
            return
        if not self.S.backup_dir:
            self.S.backup_dir = str(fsutil.documents_new() / ("卡备份-" + fsutil.stamp()))
        try:
            copied, _manifest = cardops.backup(self.S.card_root, self.S.backup_dir, bool(self.backup_luts_var.get()))
            removed = []
            if self.clean_legacy_var.get():
                legacy = cardops.scan_legacy(self.S.card_root)
                if legacy:
                    tx = None
                    try:
                        tx = CardTx.begin(self.S.card_root, "清理旧版遗留文件")
                        for le in legacy:
                            if tx.delete(le.name):
                                removed.append(le.name)
                        tx.commit()
                        self.S.last_tx_dir = tx.dir
                    except Exception as ex:  # noqa: BLE001
                        errs = tx.rollback() if tx is not None else []
                        raise fsutil.ToolError(
                            "清理旧版文件失败：" + str(ex) +
                            ("（已自动回滚）" if not errs else "（回滚问题：" + "；".join(errs) + "）"))
            self.S.backup_done = True
            self.S.backup_skipped = False
            msg = "备份完成，共 %d 项。" % len(copied)
            if removed:
                msg += "\n已清理：" + "、".join(removed)
            msg += "\n备份位置：" + self.S.backup_dir
            self.result.set(msg, "success")
        except Exception as ex:  # noqa: BLE001
            self.result.set("备份失败：" + str(ex), "danger")
        finally:
            self.update_nav()

    @property
    def can_next(self) -> bool:
        return bool(self.S.backup_done)

    @property
    def next_text(self) -> str:
        if not self.S.backup_done:
            return "请先备份"
        if self.S.mode == InstallMode.RESTORE:
            return "下一步：恢复原厂"
        return "下一步：写入运行卡"


# ================================================================== 写入运行卡

class WritePage(PageBase):
    PAGE_TITLE = "写入运行文件"
    PAGE_SUBTITLE = "把运行文件复制到 SD 卡根目录并核对。"
    HINT = "不要套文件夹：直接放到 SD 卡根目录。"

    def build(self):
        self.root_label = self.text("即将写入 SD 卡根目录（尚未选择 SD 卡）：")
        self.plan = {}
        self._add_file_plan(consts.LDR_NAME, "运行引导")
        self._add_file_plan(consts.UI_NAME, "界面与中文字库")
        self._add_file_plan(consts.LUTS_NAME, "内置胶卷 LUT 库")
        self.callout("info", "写入后会自动读回核对；失败会报错并自动回滚。")

        self.backup_row = tk.Frame(self.body, bg=BG)
        self.backup_row.pack(fill="x", pady=(0, 8))
        self.backup_state = tk.Label(self.backup_row, text="", font=F_SMALL, fg=WARN_TEXT, bg=BG,
                                     anchor="w", justify="left", wraplength=480)
        self.backup_state.pack(side="left", fill="x", expand=True)
        self.backup_btn = self.btn(self.backup_row, "先备份卡上旧文件", self.backup_inline, kind="secondary")

        self.confirm_var = tk.BooleanVar(value=False)
        self.check(self.body, "我确认卡里的照片已经备份，现在把运行文件写入这张卡。", self.confirm_var).pack(fill="x", pady=(0, 8))
        self.write_btn = self.btn(self.body, "写入并校验", self.run_write, kind="primary")
        self.write_btn.pack(anchor="w", pady=(0, 6))
        self.progress = ttk.Progressbar(self.body, mode="determinate", maximum=100)
        self.progress.pack(fill="x", pady=(0, 4))
        self.status = tk.Label(self.body, text="", font=F_SMALL, fg=TEXT2, bg=BG, anchor="w")
        self.status.pack(fill="x", pady=(0, 8))
        self.result = self.callout("neutral", "还没有写入。", pady=(0, 8))
        self.callout("warn",
                     "写完后：在访达里推出 SD 卡（或点菜单栏的推出按钮）→ 插回相机 → 拔掉电池约 30 秒再装回 → 开机。"
                     "GX9 的电源开关是软关机，不拔电池不生效。")

    def _add_file_plan(self, name, desc):
        panel = self.card(pady=(0, 8), inner_padx=14, inner_pady=10)
        p = panel.inner
        p.grid_columnconfigure(0, weight=1)
        left = tk.Frame(p, bg=CARD)
        left.grid(row=0, column=0, sticky="w")
        tk.Label(left, text=name, font=F_BODY_BOLD, fg=TEXT, bg=CARD, anchor="w").pack(fill="x")
        d = tk.Label(left, text=desc, font=F_SMALL, fg=TEXT2, bg=CARD, anchor="w")
        d.pack(fill="x", pady=(2, 0))
        right = tk.Frame(p, bg=CARD)
        right.grid(row=0, column=1, sticky="e", padx=(10, 0))
        s = tk.Label(right, text="", font=F_SMALL, fg=TEXT2, bg=CARD, anchor="e")
        s.pack(anchor="e")
        h = tk.Label(right, text="", font=F_TINY, fg=MUTED, bg=CARD, anchor="e")
        h.pack(anchor="e")
        self.plan[name] = {"desc": d, "size": s, "sha": h}

    def _refresh_plan(self):
        spec = route_mod.get(self.S.route)
        is_max = self.S.route == route_mod.MAX
        self.set_texts(
            subtitle=("把 GX9LDR.BIN、NOVAUI.BIN、NOVALUTS.BIN 复制到 SD 卡根目录并核对。"
                      if is_max else "把 GX9LDR.BIN 和 NOVAUI.BIN 复制到 SD 卡根目录并核对。"))
        if self.S.preview:
            for name, label in ((consts.LDR_NAME, "运行引导"), (consts.UI_NAME, "界面与中文字库"),
                                (consts.LUTS_NAME, "内置胶卷 LUT 库")):
                f = spec.find_file(name)
                row = self.plan[name]
                if f is None:
                    row["desc"].configure(text="内置胶卷 LUT 库 · NOVA Lite 不需要")
                    row["size"].configure(text="—")
                    row["sha"].configure(text="")
                else:
                    row["desc"].configure(text=label + " · 预览（演示）")
                    row["size"].configure(text=_fmt(f.size))
                    row["sha"].configure(text="SHA " + _short_hash(f.sha))
            return
        for name, label in ((consts.LDR_NAME, "运行引导"), (consts.UI_NAME, "界面与中文字库"),
                            (consts.LUTS_NAME, "内置胶卷 LUT 库")):
            row = self.plan[name]
            if name == consts.LUTS_NAME and not is_max:
                row["desc"].configure(text="内置胶卷 LUT 库 · NOVA Lite 不需要")
                row["size"].configure(text="—")
                row["sha"].configure(text="")
                continue
            info = payload.get_info(self.S.route, name)
            if info is None:
                continue
            row["desc"].configure(text="%s · %s · %s" % (label, info.source, info.tag))
            row["size"].configure(text=_fmt(info.size))
            row["sha"].configure(text="SHA " + _short_hash(info.sha))

    def _route_files_still_there(self) -> bool:
        spec = route_mod.get(self.S.route)
        for f in spec.files:
            p = fsutil.resolve_loose(self.S.card_root, f.name)
            if not p.is_file():
                return False
            info = payload.get_info(self.S.route, f.name)
            want = info.sha if (info and info.data) else f.sha
            try:
                if not fsutil.equals_hash(fsutil.sha256_file(p), want):
                    return False
            except OSError:
                return False
        return True

    def on_enter(self):
        self._refresh_plan()
        if self.S.preview:
            root = self.S.card.root if self.S.card else "/Volumes/LUMIX"
            self.root_label.configure(text="即将写入 SD 卡根目录（%s · 预览模式）：" % root)
            self.backup_state.configure(text="卡上旧文件已备份：" + (self.S.backup_dir or "（预览）"), fg=SUCCESS)
            self.backup_btn.pack_forget()
            self.confirm_var.set(True)
            self.write_btn.configure(state="normal")
            if self.S.runtime_written:
                names = "  ".join(f.name for f in route_mod.get(self.S.route).files)
                self.result.set("写入完成，已逐个读回校验（预览模式：模拟结果，未写卡）：\n" + names, "success")
            else:
                self.result.set("还没有写入。", "neutral")
            self.update_nav()
            return
        if self.S.card is None:
            self.root_label.configure(text="即将写入 SD 卡根目录（尚未选择 SD 卡）：")
            self.backup_state.configure(text="还没有选择 SD 卡，请回到第 2 步选择。", fg=DANGER)
            self.backup_btn.pack_forget()
            self.result.set("还没有选择 SD 卡。", "danger")
            self.update_nav()
            return
        self.root_label.configure(text="即将写入 SD 卡根目录（%s）：" % self.S.card_root)
        if self.S.runtime_written and not self._route_files_still_there():
            self.S.runtime_written = False
            self.S.written.clear()
        old = cardops.scan_payload(self.S.card_root)
        if not old:
            self.backup_state.configure(text="卡根没有旧版运行文件，会直接写入。", fg=TEXT2)
            self.backup_btn.pack_forget()
            self.S.backup_done = True
        elif self.S.backup_done:
            self.backup_state.configure(text="卡上旧文件已备份：" + (self.S.backup_dir or "（已备份）"), fg=SUCCESS)
            self.backup_btn.pack_forget()
        else:
            self.backup_state.configure(text="卡根已有 %d 个旧文件，写入前建议先备份。" % len(old), fg=WARN_TEXT)
            self.backup_btn.pack(side="right")
        if self.S.runtime_written:
            self.result.set("这张卡已经写入过运行文件。如需重新写入，勾选确认后再次点击「写入并校验」。", "success")
        else:
            self.result.set("还没有写入。", "neutral")
        self.update_nav()

    def backup_inline(self):
        if self.S.preview:
            if not self.S.backup_dir:
                self.S.backup_dir = str(fsutil.documents_new() / "卡备份-预览")
            self.S.backup_done = True
            self.backup_state.configure(text="已备份到：" + self.S.backup_dir + "（预览模拟）", fg=SUCCESS)
            self.backup_btn.pack_forget()
            self.update_nav()
            return
        if self.S.card is None:
            return
        try:
            if not self.S.backup_dir:
                self.S.backup_dir = str(fsutil.documents_new() / ("卡备份-" + fsutil.stamp()))
            cardops.backup(self.S.card_root, self.S.backup_dir, True)
            self.S.backup_done = True
            self.backup_state.configure(text="已备份到：" + self.S.backup_dir, fg=SUCCESS)
            self.backup_btn.pack_forget()
        except Exception as ex:  # noqa: BLE001
            self.backup_state.configure(text="备份失败：" + str(ex), fg=DANGER)
        self.update_nav()

    def run_write(self):
        if self.S.preview:
            self.S.runtime_written = True
            self.app.seed_written_for_route(self.S.card.root if self.S.card else "/Volumes/LUMIX")
            names = "  ".join(f.name for f in route_mod.get(self.S.route).files)
            self.result.set("写入完成，已逐个读回校验（预览模式：模拟结果，未写卡）：\n" + names, "success")
            self.status.configure(text="完成（预览模式）。")
            self.update_nav()
            return
        if self.S.card is None:
            return
        if not self.confirm_var.get():
            messagebox.showinfo("还没有确认", "请先勾选确认。", parent=self)
            return
        self.write_btn.configure(state="disabled")
        self.progress.configure(value=0)
        tx = None
        try:
            spec = route_mod.get(self.S.route)
            infos = []
            for f in spec.files:
                info = payload.get_info(self.S.route, f.name)
                if info is None or not info.data:
                    raise fsutil.ToolError("找不到 %s（%s），请回到「检查文件」页处理后再写入。"
                                           % (f.name, spec.label))
                infos.append(info)
            root = self.S.card_root
            tx = CardTx.begin(root, "写入运行卡")
            for i, info in enumerate(infos):
                self.status.configure(text="正在写入 " + info.name + "…")
                self.update_idletasks()
                tx.write_bytes(info.name, info.data)
                self.progress.configure(value=int((i + 1) * 100 / len(infos)))
                self.update_idletasks()
            removed_foreign = False
            if self.S.route == route_mod.LITE and tx.delete(consts.LUTS_NAME):
                removed_foreign = True
            tx.commit()
            self.S.last_tx_dir = tx.dir
            self.S.backup_done = True
            self.S.written.clear()
            for info in infos:
                self.S.add_written(str(Path(root) / info.name), info.sha, info.name, info.size)
            self.S.runtime_written = True
            msg = "写入完成，已读回校验 %d 个文件（%s）" % (len(infos), spec.label)
            if removed_foreign:
                msg += "；已清理旧路线的 NOVALUTS.BIN"
            msg += "\n写入前自动备份：" + tx.dir
            self.result.set(msg, "success")
            self.status.configure(text="完成。")
        except Exception as ex:  # noqa: BLE001
            rb = ""
            if tx is not None:
                errs = tx.rollback()
                rb = "\n已自动回滚到写入前状态。" if not errs else "\n回滚存在问题：" + "；".join(errs)
            self.result.set("写入失败：\n" + str(ex) + rb, "danger")
            self.status.configure(text="失败。")
        finally:
            self.write_btn.configure(state="normal")
            self.update_nav()

    @property
    def can_next(self) -> bool:
        return bool(self.S.runtime_written)

    @property
    def next_text(self) -> str:
        return "下一步：LUT（可选）"


# ================================================================== 首次安装：EEPROM 备份

class EepromPage(PageBase):
    PAGE_TITLE = "首次安装 1/3：备份相机 EEPROM"
    PAGE_SUBTITLE = "在相机上导出你自己这台相机的原厂备份；只读取，不会修改相机。"
    HINT = "只能使用你自己相机导出的备份，绝对不能用别人的。"

    def build(self):
        self.copied = False
        self.callout("warn",
                     "这一步要在相机上手动做。请确认：机身 DC-GX9 / DC-GX7MK3、固件 Ver. 1.5、电池满电；"
                     "SD 卡已在相机内格式化（会清空卡，请先备份照片）。")
        self.step_card("1", "关机，插卡，模式转盘拨到 P。")
        self.step_card("2", "同时按住 右方向键（WB）+ 回放键（▶）+ AF/AE LOCK 不放，再拨电源开关开机（黑屏正常）；"
                            "开机后松开按键 → 按 MENU/SET 打开服务菜单（第一屏是信息页，不是菜单）→ "
                            "翻到 扳手（设置）页最后一页（4/4）→ 选 ROM BACKUP → DSC→SD，等写入完成。")
        self.step_card("3", "关机取出 SD 卡，插回电脑（Mac），然后点下面的按钮。")
        self.muted("样图（相机屏幕）：左＝扳手页最后一页的 ROM BACKUP；右＝打开后的菜单（备份选 DSC→SD）。")
        self.demo_pair("demo-rom-backup-menu.png", "demo-rom-backup-submenu.png", 230,
                       "扳手页最后一页", "ROM BACKUP 菜单")
        self.btn(self.body, "检测并复制备份到电脑", self.detect, kind="primary").pack(anchor="w", pady=(4, 8))
        self.result = self.callout("neutral", "等待检测…", pady=(0, 8))
        self.confirm_var = tk.BooleanVar(value=False)
        self.check(self.body, "我确认 GX9F.TXT、GX9A.TXT、GX9U.TXT 已保存到电脑（以后恢复原厂只用这份）。",
                   self.confirm_var, on_change=self._on_confirm).pack(fill="x", pady=(0, 6))
        self.callout("info",
                     "工具会自动把这三个文件复制到「文稿/NOVA-GX9 备份/EEPROM母版-时间」。"
                     "请永久保留，以后恢复原厂只用它。")

    def _on_confirm(self):
        self.S.eeprom_copied = bool(self.confirm_var.get())

    def on_enter(self):
        if self.S.preview:
            if not self.S.master_dir:
                self.S.master_dir = str(fsutil.documents_new() / "EEPROM母版-预览")
            self.copied = True
            self.S.eeprom_copied = True
            self.confirm_var.set(True)
            self.result.set(
                "已复制到：%s\n\nGX9F.TXT   ✓ 正常\nGX9A.TXT   ✓ 正常\nGX9U.TXT   ✓ 正常\n\n"
                "原厂备份状态：正常（原厂）\n（预览模式：以上为模拟结果，未读取或写入真实文件）" % self.S.master_dir,
                "success")
            self.update_nav()
            return
        self.copied = bool(self.S.eeprom_copied)
        self.confirm_var.set(self.copied)
        self.update_nav()

    def detect(self):
        if self.S.preview:
            self.on_enter()
            return
        if self.S.card is None:
            self.result.set("请先选择 SD 卡。", "danger")
            return
        found = cardops.find_eeprom_files(self.S.card_root)
        names = [p.name for p in found]
        required = [consts.EEPROM_F_FILE, consts.EEPROM_A_FILE, consts.EEPROM_U_FILE]
        missing = [r for r in required if r not in names]
        if missing:
            self.result.set(
                "没有找到：%s\n\n请确认已在服务菜单 ROM BACKUP 里选过 DSC→SD，且卡根能看到这三个文件。\n"
                "若相机提示“读取错误，请检查此卡”，检查卡是否正常，别反复尝试。" % "、".join(missing),
                "danger")
            self._set_copied(False)
            self.update_nav()
            return
        try:
            if not self.S.master_dir:
                self.S.master_dir = str(fsutil.documents_new() / ("EEPROM母版-" + fsutil.stamp()))
            master = fsutil.ensure_dir(self.S.master_dir)
            lines = []
            all_ok = True
            for p in found:
                dst = master / p.name
                sha = fsutil.copy_verify(p, dst)
                v = policy.verify(dst)
                if not v["ok"]:
                    all_ok = False
                lines.append("%s   %s   %s…   %s" % (
                    p.name, _fmt(dst.stat().st_size), sha[:16],
                    "✓ 正常" if v["ok"] else "✗ 需要检查"))
            loc = policy.locate(master / consts.EEPROM_F_FILE)
            lines.append("")
            if loc["found"]:
                lines.append("原厂备份状态：" + (
                    "正常（原厂）" if loc["policy_byte"] == 0 else
                    ("已解锁过（0x0001）" if loc["policy_byte"] == 1 else "0x%02x" % loc["policy_byte"])))
            else:
                lines.append("未定位到 policy word")
                lines.append(loc["verdict"])
            if not loc["found"] or not all_ok:
                self.result.set(
                    "已复制到：%s\n\n%s\n\n这个备份看起来不完整，先不要继续。请确认相机导出的是完整备份。"
                    % (self.S.master_dir, "\n".join(lines)), "danger")
                self._set_copied(False)
            else:
                self.result.set("已复制到：%s\n\n%s" % (self.S.master_dir, "\n".join(lines)), "success")
                self._set_copied(True)
        except Exception as ex:  # noqa: BLE001
            self.result.set("检测失败：" + str(ex), "danger")
            self._set_copied(False)
        finally:
            self.update_nav()

    def _set_copied(self, ok: bool):
        self.copied = ok
        self.S.eeprom_copied = ok
        self.confirm_var.set(ok)

    @property
    def can_next(self) -> bool:
        return bool(self.copied and self.confirm_var.get())


# ================================================================== 首次安装：解锁安全策略

class PolicyPage(PageBase):
    PAGE_TITLE = "首次安装 2/3：解锁安全策略"
    PAGE_SUBTITLE = "先点 ① 自动准备解锁版并写入 SD 卡，再去相机写回一次，回来点 ②。"
    HINT = "三个文件必须同时在卡根，缺一不可。"

    def build(self):
        self.verified = False
        self.emitted = False
        self.on_card = False
        self.removed = False
        self.callout("warn", "只改备份文件里的 1 处，其他内容不变。文件不完整会导致失败，请严格按顺序操作。")

        self.prep_label = tk.Label(self.body, text="", font=F_SMALL, fg=TEXT2, bg=BG, anchor="w", justify="left")
        self.prep_btn = self.btn(self.body, "① 检查、生成解锁版并写入 SD 卡根", self.prepare_and_write,
                                 kind="primary", width=340)
        self._add_block("准备解锁文件", "依次完成：检查 GX9F.TXT → 生成解锁版 → 写入卡根三个文件。",
                        self.prep_btn, self.prep_label)

        self.callout("info",
                     "在电脑上：点 ① 写入解锁版三件套 → 在访达里推出 SD 卡再拔卡。\n"
                     "在相机上：关机插卡（转盘拨到 P）→ 按住 右方向键（WB）+ 回放键（▶）+ AF/AE LOCK 不放，再拨电源开关开机（黑屏正常）→ "
                     "松手后按 MENU/SET 打开服务菜单 → 扳手（设置）页最后一页（4/4）→ ROM BACKUP → SDALL→DSC(FORCE) → 等完成 → 关机取卡"
                     "（出现“请关闭相机，然后重新打开”属正常）。\n"
                     "回到电脑：插卡后点 ② 删除卡上三个文件。不要选 SDALL→DSC(ID CHECK)；其他菜单不要点；相机写回完成前不要点 ②。")
        self.muted("样图（相机屏幕）：左＝扳手页最后一页的 ROM BACKUP；右＝打开后的菜单（写回选 SDALL→DSC(FORCE)）。")
        self.demo_pair("demo-rom-backup-menu.png", "demo-rom-backup-submenu.png", 230,
                       "扳手页最后一页", "ROM BACKUP 菜单")

        self.clean_label = tk.Label(self.body, text="", font=F_SMALL, fg=TEXT2, bg=BG, anchor="w", justify="left")
        self.clean_btn = self.btn(self.body, "② 我已写回，删除卡上的三个文件", self.delete_three,
                                  kind="secondary", width=300)
        self._add_block("清理卡根", "相机写回完成并关机取卡后，再删卡根这三个文件（电脑母版保留）。",
                        self.clean_btn, self.clean_label)

        self.result = self.callout("info", "按顺序完成 ① ②。", pady=(0, 8))
        self.callout("danger",
                     "写回时不要断电或拔卡；不要改用“只按住回放键（▶）开机”（那是下一步刷固件）。"
                     "若相机提示“读取错误，请检查此卡”：确认 GX9F.TXT / GX9A.TXT / GX9U.TXT 三件套都在卡根、"
                     "已点过 ①、写卡后已安全推出，且没有提前点 ②。")

    def _add_block(self, title, desc, button, status):
        panel = self.card(pady=(0, 8))
        p = panel.inner
        tk.Label(p, text=title, font=F_BODY_BOLD, fg=TEXT, bg=CARD, anchor="w").pack(fill="x")
        dl = tk.Label(p, text=desc, font=F_SMALL, fg=TEXT2, bg=CARD, anchor="w", justify="left", wraplength=700)
        dl.pack(fill="x", pady=(2, 6))
        self.bind_wrap(dl, 700)
        button.pack(anchor="w", pady=(0, 4))
        status.pack(fill="x")
        self.bind_wrap(status, 700)

    def _show(self, text, ok: bool):
        self.result.set(text, "success" if ok else "danger")

    def prepare_and_write(self):
        if self.S.master_dir == "":
            self._show("请先完成上一页「备份相机 EEPROM」。", False)
            return
        src = Path(self.S.master_dir) / consts.EEPROM_F_FILE
        if not src.is_file():
            self._show("找不到母版目录里的 GX9F.TXT。", False)
            return
        if self.S.card is None:
            self._show("没有选择 SD 卡。", False)
            return
        self.prep_btn.configure(state="disabled")
        tx = None
        try:
            v = policy.verify(src)
            loc = policy.locate(src)
            if not v["ok"]:
                self._show("结构校验没有通过：\n" + "\n".join(v["lines"]), False)
                self.prep_btn.configure(state="normal")
                return
            if not loc["found"]:
                self._show("备份检查没通过，请重新导出备份。\n\n" + loc["verdict"], False)
                self.prep_btn.configure(state="normal")
                return
            self.verified = True
            self.S.policy_verified = True
            already_unlocked = loc["policy_byte"] == 1
            dst_dir = fsutil.ensure_dir(Path(self.S.master_dir) / "解锁版")
            dst = dst_dir / consts.EEPROM_F_FILE
            r = policy.emit_edited(src, dst)
            v2 = policy.verify(dst)
            if not v2["ok"]:
                self._show("解锁版校验没有通过，已停止写卡：\n" + "\n".join(v2["lines"]), False)
                self.prep_btn.configure(state="normal")
                return
            self.emitted = True
            self.S.policy_emitted = True
            orig_a = Path(self.S.master_dir) / consts.EEPROM_A_FILE
            orig_u = Path(self.S.master_dir) / consts.EEPROM_U_FILE
            tx = CardTx.begin(self.S.card_root, "写入解锁三件套")
            tx.write_file(consts.EEPROM_F_FILE, dst)
            tx.write_file(consts.EEPROM_A_FILE, orig_a)
            tx.write_file(consts.EEPROM_U_FILE, orig_u)
            tx.commit()
            self.S.last_tx_dir = tx.dir
            self.on_card = True
            self.S.policy_on_card = True
            change_text = "（无需改动）" if r["changed_bytes"] == 0 else "（已修改 %d 字节）" % r["changed_bytes"]
            self.prep_label.configure(
                text=("✓ 备份之前已解锁过" if already_unlocked else "✓ 已检查并生成解锁版") + change_text +
                     "，三个文件已写入 SD 卡根并核对（自动备份：%s）" % tx.dir, fg=SUCCESS)
            self.prep_btn.configure(state="disabled")
            self.clean_btn.configure(state="normal")
            self._show("✓ 已生成解锁版并写入卡根三个文件（自动备份：%s）。\n"
                       "请在访达里推出 SD 卡并拔卡，按上方步骤去相机写回；相机完成后关机取卡，回电脑插卡再点 ②。" % tx.dir, True)
            self.update_nav()
        except Exception as ex:  # noqa: BLE001
            rb = ""
            if tx is not None:
                errs = tx.rollback()
                rb = "\n已自动回滚写入前的卡内容。" if not errs else "\n回滚存在问题：" + "；".join(errs)
            self.prep_btn.configure(state="normal")
            self._show("准备失败：\n" + str(ex) + rb, False)

    def delete_three(self):
        if not self.on_card:
            self._show("还没有把三件套写入 SD 卡。请先点 ①。", False)
            return
        if not messagebox.askyesno(
                "确认删除卡上三件套",
                "请确认：相机已完成 ROM BACKUP → SDALL→DSC(FORCE) 写回，并已关机取卡。\n"
                "如果还没在相机上执行写回，请不要删除！\n\n"
                "现在删除卡根 GX9F.TXT、GX9A.TXT、GX9U.TXT（电脑母版不受影响）。继续吗？",
                parent=self):
            return
        tx = None
        try:
            tx = CardTx.begin(self.S.card_root, "删除 EEPROM 三件套")
            for n in (consts.EEPROM_F_FILE, consts.EEPROM_A_FILE, consts.EEPROM_U_FILE):
                tx.delete(n)
            tx.commit()
            self.S.last_tx_dir = tx.dir
            self.removed = True
            self.S.policy_removed = True
            self.clean_label.configure(
                text="✓ 已删除卡上三个文件（电脑母版保留在 %s）" % self.S.master_dir, fg=SUCCESS)
            self.clean_btn.configure(state="disabled")
            self._show("卡上三个文件已删除。可以继续下一步刷写引导固件。", True)
            self.update_nav()
        except Exception as ex:  # noqa: BLE001
            rb = ""
            if tx is not None:
                errs = tx.rollback()
                rb = "\n已自动回滚。" if not errs else "\n回滚存在问题：" + "；".join(errs)
            self._show("删除失败：" + str(ex) + rb, False)

    def on_enter(self):
        self.prep_label.configure(text="", fg=TEXT2)
        self.clean_label.configure(text="", fg=TEXT2)
        if self.S.preview:
            self.verified = self.emitted = self.on_card = self.removed = True
            self.S.policy_verified = self.S.policy_emitted = True
            self.S.policy_on_card = self.S.policy_removed = True
            if not self.S.master_dir:
                self.S.master_dir = str(fsutil.documents_new() / "EEPROM母版-预览")
            self.prep_btn.configure(state="disabled")
            self.clean_btn.configure(state="disabled")
            self.prep_label.configure(text="✓ 已检查、生成解锁版并写入 SD 卡根（预览）", fg=SUCCESS)
            self.clean_label.configure(text="✓ 已删除卡上三个文件（预览）", fg=SUCCESS)
            self.result.set("预览模式：以上为演示状态，未读写真实文件。", "success")
            self.update_nav()
            return
        if self.S.policy_verified:
            self.verified = True
        if self.S.policy_emitted:
            self.emitted = True
        if self.S.policy_on_card:
            self.on_card = True
        if self.S.policy_removed:
            self.removed = True
        self.prep_btn.configure(state=("disabled" if (self.on_card and self.emitted) else "normal"))
        self.clean_btn.configure(state=("normal" if (self.on_card and not self.removed) else "disabled"))
        if self.on_card and self.emitted:
            self.prep_label.configure(
                text="✓ 解锁版已生成，卡上三件套已清理" if self.removed else "✓ 解锁版已生成，卡根三件套已就绪", fg=SUCCESS)
        elif self.verified:
            self.prep_label.configure(text="✓ 备份检查通过，可以点 ① 继续", fg=SUCCESS)
        if self.removed:
            self.clean_label.configure(text="✓ 已删除卡上三个文件", fg=SUCCESS)
        self.update_nav()

    @property
    def can_next(self) -> bool:
        return bool(self.removed)

    @property
    def next_text(self) -> str:
        return "下一步：刷写引导固件" if self.removed else "请先完成写回与清理"


# ================================================================== 首次安装：刷写引导固件

class FirmwarePage(PageBase):
    PAGE_TITLE = "首次安装 3/3：刷写修改版引导固件"
    PAGE_SUBTITLE = "这是风险最高的一步。满电、插卡、只按回放键开机，约 2 分钟不能断电。"
    HINT = "刷写期间严禁断电、关机、拔卡或按键。"

    def build(self):
        self.copied = False
        self.done = False
        self.callout("danger", "刷写时断电或拔卡可能变砖。请确认电池满电，并已接受这个风险。")
        model_row = tk.Frame(self.body, bg=BG)
        model_row.pack(fill="x", pady=(0, 6))
        tk.Label(model_row, text="相机机型（看「设置 → 版本显示」）", font=F_SMALL, fg=TEXT2, bg=BG).pack(side="left")
        self.model_box = ttk.Combobox(
            model_row, values=["DC-GX9（默认，非日版）", "DC-GX7MK3（日版 GX7 Mark III）"],
            state="readonly", width=30, font=F_SMALL)
        self.model_box.current(0)
        self.model_box.pack(side="left", padx=(8, 0))
        self.model_box.bind("<<ComboboxSelected>>", self._on_model_change)
        self.firmware_state = tk.Label(self.body, text="", font=F_SMALL, fg=TEXT2, bg=BG,
                                       anchor="w", justify="left")
        self.firmware_state.pack(fill="x", pady=(0, 6))
        self.bind_wrap(self.firmware_state, 740)

        row = tk.Frame(self.body, bg=BG)
        row.pack(fill="x", pady=(0, 8))
        self.copy_btn = self.btn(row, "复制并校验到 SD 卡根", self.copy_firmware, kind="primary")
        self.copy_btn.pack(side="left", padx=(0, 8))
        self.btn(row, "重新查找文件", lambda: self.find_firmware(True), kind="secondary").pack(side="left", padx=(0, 8))
        self.dl_btn = self.btn(row, "下载引导固件（约 98 MB）", self.download_firmware, kind="secondary")
        self.dl_btn.pack(side="left", padx=(0, 8))
        self.pick_btn = self.btn(row, "选择文件…", self.pick_firmware, kind="secondary")
        self.pick_btn.pack(side="left")

        self.full_battery_var = tk.BooleanVar(value=False)
        self.no_other_var = tk.BooleanVar(value=False)
        self.check(self.body, "电池已经满电，并且明白刷写期间不能断电。", self.full_battery_var).pack(fill="x", pady=(0, 2))
        self.check(self.body, "我确认卡根没有其他固件文件（运行文件 GX9LDR.BIN、NOVAUI.BIN、NOVALUTS.BIN 和 GX9CFG.BIN 除外）。",
                   self.no_other_var).pack(fill="x", pady=(0, 8))
        self.callout("info",
                     "复制完成后按下面 3 步在相机上刷写。刷完后「版本显示」仍显示 Ver. 1.5 是正常的。"
                     "若进度约 25% 弹出“请关闭相机，然后重新打开”，照做重启即可（不是失败）。")
        self.step_card("1", "确认电池满电；卡根只保留本工具写入的固件（GX9LDR.BIN、NOVAUI.BIN、NOVALUTS.BIN、GX9CFG.BIN 可以保留）。"
                            "在访达里推出 SD 卡，插回相机，关机。")
        self.step_card("2", "只按住 回放键（▶）不放，再拨电源开关开机；出现 Ver. 1.6 更新提示时按确认，"
                            "等约 2 分钟（期间不要断电、关机、拔卡或按键），相机会自动重启。")
        self.step_card("3", "相机重启回到取景界面后，关机取卡插回电脑，点下面「我已完成刷写，删除卡根固件」。")
        self.done_btn = self.btn(self.body, "我已完成刷写，删除卡根固件", self.finish_firmware, kind="primary", width=290)
        self.done_btn.pack(anchor="w", pady=(0, 8))

    def on_enter(self):
        if self.S.preview:
            self.done = self.copied = True
            self.full_battery_var.set(True)
            self.no_other_var.set(True)
            self.model_box.current(1 if self.S.japan_model else 0)
            self.model_box.configure(state="disabled")
            self.firmware_state.configure(text="✓ 引导固件已刷写，卡根已清理。（预览模式：以上为模拟状态）", fg=SUCCESS)
            self.copy_btn.configure(state="disabled")
            self.dl_btn.configure(state="disabled")
            self.pick_btn.configure(state="disabled")
            self.done_btn.configure(state="disabled")
            self.update_nav()
            return
        self.full_battery_var.set(False)
        self.no_other_var.set(False)
        self.done = bool(self.S.firmware_flashed)
        self.copied = bool(self.S.firmware_copied)
        self.model_box.current(1 if self.S.japan_model else 0)
        self.model_box.configure(state=("disabled" if self.done else "readonly"))
        self.copy_btn.configure(state="normal")
        self.dl_btn.configure(state="normal")
        self.pick_btn.configure(state="normal")
        if self.done:
            self.firmware_state.configure(text="✓ 引导固件已刷写，卡根已清理。", fg=SUCCESS)
            self.done_btn.configure(state="disabled")
        else:
            self.done_btn.configure(state="normal")
            self.find_firmware(False)
        self.update_nav()

    def _on_model_change(self, _e=None):
        self.S.japan_model = (self.model_box.current() == 1)
        if not self.done:
            self.find_firmware(False)
        self.update_nav()

    def find_firmware(self, show_message: bool):
        if self.S.preview:
            return
        path = self.S.boot_firmware_path
        if not path or not Path(path).is_file():
            found, note = assets.find_boot_firmware()
            if found:
                self.S.boot_firmware_path = found
                path = found
            elif show_message:
                messagebox.showwarning(
                    "没有找到引导固件",
                    note + "\n\n请把它放到应用旁边的「素材/引导固件-修改版」文件夹，或点「下载引导固件」「选择文件…」。",
                    parent=self)
        target = consts.boot_name(self.S.japan_model)
        if path and Path(path).is_file():
            size = Path(path).stat().st_size
            self.firmware_state.configure(
                text="引导固件：%s\n写入卡根文件名：%s%s\n大小 %s，SHA-256 %s" % (
                    path, target, "（日版机型，由工具自动改名）" if self.S.japan_model else "",
                    _fmt(size), _short_hash(consts.BOOT_SHA)), fg=TEXT2)
            self.copy_btn.configure(state="normal")
        else:
            self.firmware_state.configure(text="没有找到修改版引导固件。", fg=DANGER)
            self.copy_btn.configure(state="disabled")

    def pick_firmware(self):
        if self.S.preview:
            return
        fn = filedialog.askopenfilename(
            title="选择修改版引导固件（GX9__V15.bin / 日版 GX7M3V15.bin）", parent=self,
            filetypes=[("固件文件 (*.bin)", "*.bin"), ("所有文件", "*.*")])
        if not fn:
            return
        kind = assets.classify_file(fn)
        if kind == "boot":
            self.S.boot_firmware_path = fn
            self.copied = False
            self.S.firmware_copied = False
            self.find_firmware(False)
            self.update_nav()
        elif kind == "official":
            messagebox.showwarning("文件不对", "你选的是官方原厂 v1.5 固件，不是修改版引导固件，不能用于安装。", parent=self)
        else:
            messagebox.showwarning("校验失败", "这个文件不是修改版引导固件（校验不符），不能使用。", parent=self)

    def download_firmware(self):
        if self.S.preview:
            return
        self.dl_btn.configure(state="disabled")
        self.pick_btn.configure(state="disabled")
        self.firmware_state.configure(text="正在下载引导固件（约 98 MB），完成后会自动校验…", fg=TEXT2)

        def prog(pct, nbytes):
            try:
                self.after(0, lambda: self.firmware_state.configure(
                    text="正在下载引导固件… %d%%（%s）" % (pct, _fmt(nbytes)), fg=TEXT2))
            except (tk.TclError, RuntimeError):
                pass

        def runner():
            try:
                path = bootdownload.download(prog)
            except Exception as ex:  # noqa: BLE001
                self.after(0, lambda: self._download_done(None, ex))
                return
            self.after(0, lambda: self._download_done(path, None))

        threading.Thread(target=runner, daemon=True).start()

    def _download_done(self, path, err):
        try:
            self.dl_btn.configure(state="normal")
            self.pick_btn.configure(state="normal")
            if path:
                self.S.boot_firmware_path = path
                self.copied = False
                self.S.firmware_copied = False
                self.find_firmware(False)
                self.firmware_state.configure(text="✓ 已下载并通过校验。\n" + self.firmware_state.cget("text"), fg=SUCCESS)
                self.update_nav()
            else:
                self.firmware_state.configure(text=str(err).replace("\n", " "), fg=DANGER)
                messagebox.showwarning("下载引导固件失败", str(err), parent=self)
        except tk.TclError:
            pass

    def copy_firmware(self):
        if self.S.preview:
            messagebox.showinfo("预览模式", "预览模式：不会向 SD 卡写入任何文件。", parent=self)
            return
        if self.S.card is None:
            return
        if not self.full_battery_var.get() or not self.no_other_var.get():
            messagebox.showinfo("还没有确认", "请先勾选上面的两个确认项。", parent=self)
            return
        boot = self.S.boot_firmware_path
        if not boot or not Path(boot).is_file():
            return
        target = consts.boot_name(self.S.japan_model)
        self.copy_btn.configure(state="disabled")
        try:
            others = []
            root_p = Path(self.S.card_root)
            for p in root_p.iterdir():
                if not p.is_file() or not p.name.lower().endswith(".bin"):
                    continue
                name = p.name
                if _is_apple_double(name):
                    continue
                if name.lower() in (target.lower(), consts.LDR_NAME.lower(), consts.UI_NAME.lower(),
                                    consts.LUTS_NAME.lower(), "gx9cfg.bin"):
                    continue
                others.append(name)
            if others:
                messagebox.showwarning(
                    "卡根不干净",
                    "卡根还有其他固件文件：\n%s\n\n请先备份并删除它们，卡根只能保留 %s 一个固件文件。"
                    % ("、".join(others), target), parent=self)
                return
            if assets.classify_file(boot) != "boot":
                messagebox.showwarning("文件不对", "这个文件的哈希不是修改版引导固件，已停止。", parent=self)
                return
            dst = root_p / target
            tx = None
            try:
                tx = CardTx.begin(self.S.card_root, "写入修改版引导固件")
                tx.write_file(target, boot)
                tx.commit()
                self.S.last_tx_dir = tx.dir
            except Exception as tex:  # noqa: BLE001
                errs = tx.rollback() if tx is not None else []
                raise fsutil.ToolError(str(tex) + ("（已自动回滚）" if not errs else "（回滚问题：" + "；".join(errs) + "）"))
            self.copied = True
            self.S.firmware_copied = True
            self.S.firmware_target_name = target
            sha = fsutil.sha256_file(dst)
            self.firmware_state.configure(
                text="✓ 已复制到 %s\n文件名：%s\nSHA-256 %s（读回校验通过）；写入前自动备份：%s"
                     % (dst, target, _short_hash(sha), tx.dir), fg=SUCCESS)
            messagebox.showinfo(
                "下一步在相机上操作",
                "引导固件已写入卡根（文件名：%s）并校验通过。\n\n"
                "现在：在访达里推出 SD 卡 → 插回相机 → 关机 → 只按住回放键（▶）再拨电源开关 → "
                "出现 Ver.1.6 更新提示时按确认 → 等待约 2 分钟。" % target, parent=self)
        except Exception as ex:  # noqa: BLE001
            messagebox.showerror("错误", "复制失败：" + str(ex), parent=self)
        finally:
            self.copy_btn.configure(state="normal")
            self.update_nav()

    def finish_firmware(self):
        if self.S.preview:
            messagebox.showinfo("预览模式", "预览模式：不会修改卡根文件或刷写相机。", parent=self)
            return
        if not self.copied:
            messagebox.showinfo("请先复制", "还没有把引导固件复制到卡根。", parent=self)
            return
        target = self.S.firmware_target_name or consts.boot_name(self.S.japan_model)
        if not messagebox.askyesno(
                "确认刷写完成",
                "请确认：相机已自动重启回到取景界面，并且你已经把 SD 卡插回电脑。\n\n"
                "现在会删除卡根目录的 %s，避免下次开机重复刷写。\n\n确定已完成刷写吗？" % target, parent=self):
            return
        tx = None
        try:
            tx = CardTx.begin(self.S.card_root, "删除引导固件")
            tx.delete(target)
            tx.commit()
            self.S.last_tx_dir = tx.dir
            self.done = True
            self.S.firmware_flashed = True
            self.firmware_state.configure(
                text="✓ 刷写完成，已删除卡根 %s（版本显示仍为 1.5 是正常的）。" % target, fg=SUCCESS)
            self.done_btn.configure(state="disabled")
            self.model_box.configure(state="disabled")
            messagebox.showinfo("刷写完成", "完成。接下来继续写运行文件。", parent=self)
            self.update_nav()
        except Exception as ex:  # noqa: BLE001
            rb = ""
            if tx is not None:
                errs = tx.rollback()
                rb = "\n已自动回滚。" if not errs else "\n回滚存在问题：" + "；".join(errs)
            messagebox.showerror("错误", "删除失败：" + str(ex) + rb, parent=self)

    @property
    def can_next(self) -> bool:
        return bool(self.done)

    @property
    def next_text(self) -> str:
        return "下一步：写入运行卡" if self.done else "请先完成刷写"


# ================================================================== 自定义 LUT

class LutPage(PageBase):
    PAGE_TITLE = "自定义 LUT（可选）"
    PAGE_SUBTITLE = "把 .cube 文件复制到 SD 卡的 LUTS/ 文件夹；没有可直接跳过。"
    HINT = "这一步可以跳过；已写入的 LUT 不会被覆盖。"

    def build(self):
        self.entries: list[dict] = []
        self.occupied: list[int] = []
        self.auto_lut_tried = False
        self._selected_idx = None
        self._last_route = None

        self.occupancy = tk.Label(self.body, text="正在读取卡上的 LUT…", font=F_SMALL, fg=TEXT2, bg=BG, anchor="w")
        self.occupancy.pack(fill="x", pady=(0, 6))

        row = tk.Frame(self.body, bg=BG)
        row.pack(fill="x", pady=(0, 6))
        self.btn(row, "添加 .cube 文件…", self.add_files, kind="secondary").pack(side="left", padx=(0, 8))
        self.btn(row, "从文件夹导入…", self.add_folder, kind="secondary").pack(side="left", padx=(0, 8))
        self.btn(row, "清空列表", self.clear_entries, kind="secondary").pack(side="left", padx=(0, 10))
        tk.Label(row, text="只支持纯 3D .cube（2–65）", font=F_SMALL, fg=MUTED, bg=BG).pack(side="left")

        self.slot_row = tk.Frame(self.body, bg=BG)
        self.slot_row.pack(fill="x", pady=(0, 6))
        tk.Label(self.slot_row, text="起始槽位", font=F_SMALL, fg=TEXT2, bg=BG).pack(side="left")
        self.start_slot = tk.IntVar(value=1)
        self.slot_spin = tk.Spinbox(self.slot_row, from_=1, to=96, width=5, textvariable=self.start_slot,
                                    font=F_BODY, relief="flat", highlightthickness=1,
                                    highlightbackground=CARD_BORDER, bg=CARD, fg=TEXT,
                                    command=self.assign_slots, justify="center")
        self.slot_spin.pack(side="left", padx=(8, 8))
        self.slot_spin.bind("<FocusOut>", lambda _e: self.assign_slots())
        self.slot_spin.bind("<Return>", lambda _e: self.assign_slots())
        tk.Label(self.slot_row, text="（会自动跳过已占用的槽位）", font=F_SMALL, fg=MUTED, bg=BG).pack(side="left")

        self.edit_row = tk.Frame(self.body, bg=BG)
        self.edit_row.pack(fill="x", pady=(0, 6))
        tk.Label(self.edit_row, text="选中项机内名称", font=F_SMALL, fg=TEXT2, bg=BG).pack(side="left")
        self.edit_title = ttk.Entry(self.edit_row, width=22, font=F_BODY)
        self.edit_title.pack(side="left", padx=(8, 12))
        self.btn(self.edit_row, "应用到选中", self.apply_editor, kind="secondary", height=32).pack(side="left", padx=(0, 6))
        self.btn(self.edit_row, "恢复默认", self.reset_editor, kind="secondary", height=32).pack(side="left")

        tree_frame = tk.Frame(self.body, bg=BG)
        tree_frame.pack(fill="x", pady=(0, 8))
        cols = ("file", "title", "slot", "status")
        self.tree = ttk.Treeview(tree_frame, columns=cols, show="headings", height=8, selectmode="browse")
        for c, label, w in (("file", "文件", 200), ("title", "机内名称", 200),
                            ("slot", "槽位", 70), ("status", "状态", 240)):
            self.tree.heading(c, text=label)
            self.tree.column(c, width=w, anchor="w" if c != "slot" else "center",
                             stretch=(c in ("file", "title", "status")))
        self.tree.tag_configure("done", foreground=SUCCESS)
        self.tree.tag_configure("err", foreground=DANGER)
        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="x", expand=True)
        vsb.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", lambda _e: self.load_selected_editor())
        self.tree.bind("<Double-1>", lambda _e: self.edit_title.focus_set())

        self.write_btn = self.btn(self.body, "写入 SD 卡（直接复制 .cube）", self.write_all, kind="primary")
        self.write_btn.pack(anchor="w", pady=(2, 6))
        self.status = tk.Label(self.body, text="", font=F_SMALL, fg=TEXT2, bg=BG, anchor="w", justify="left")
        self.status.pack(fill="x", pady=(0, 6))
        self.bind_wrap(self.status, 740)
        self.callout("info",
                     "支持 3D .cube（推荐 9³，速度最快）；不支持 .vlt 或带 LUT_1D_SIZE 的文件，请先导出为纯 3D .cube。")
        self.muted_line = self.muted("机内名称最多 8 个汉字（约 25 字节），重名会自动加 -2/-3。旧的 .S5L 文件仍可读取。")

    @property
    def lut_limit(self) -> int:
        return route_mod.get(self.S.route).lut_limit

    @property
    def use_slots(self) -> bool:
        return self.S.route != route_mod.MAX

    def apply_route_ui(self):
        is_max = self.S.route == route_mod.MAX
        self.set_texts(
            subtitle=("把 .cube 直接放进 SD 卡的 LUTS/ 文件夹（最多 24 个，保留原文件名）；没有可直接跳过。"
                      if is_max else
                      "把 .cube 文件复制到 SD 卡的 LUTS/ 文件夹（最多 %d 个）；没有可直接跳过。" % self.lut_limit),
            hint=("这一步可以跳过；NOVA Max 直接读取原文件名，可在相机内用 Fn1 重命名。"
                  if is_max else "这一步可以跳过；已写入的 LUT 不会被覆盖。"))
        if is_max:
            self.slot_row.pack_forget()
            self.edit_row.pack_forget()
        else:
            if not self.slot_row.winfo_manager():
                self.slot_row.pack(fill="x", pady=(0, 6), before=self.tree.master)
            if not self.edit_row.winfo_manager():
                self.edit_row.pack(fill="x", pady=(0, 6), before=self.tree.master)
        self.slot_spin.configure(to=self.lut_limit)
        try:
            if int(self.start_slot.get()) > self.lut_limit:
                self.start_slot.set(self.lut_limit)
        except (tk.TclError, ValueError):
            self.start_slot.set(1)
        self.muted_line.configure(
            text=("NOVA Max 保留原文件名写入；最多 24 个，可在相机内用 Fn1 重命名。"
                  if is_max else
                  "机内名称最多 8 个汉字（约 25 字节），重名会自动加 -2/-3。旧的 .S5L 文件仍可读取。"))
        self.tree.heading("title", text="名称（按文件名）" if is_max else "机内名称")
        self.tree.heading("slot", text="写入方式" if is_max else "槽位")

    def on_enter(self):
        if self._last_route != self.S.route:
            self._last_route = self.S.route
            self.entries.clear()
            self.occupied.clear()
            self.status.configure(text="")
        self.apply_route_ui()
        if self.S.preview:
            if not self.entries:
                self._add_preview_entry("Kodak 2383.cube", "Kodak 2383", 1)
                self._add_preview_entry("Portra 400.cube", "Portra 400", 2)
                self._set_status("预览模式：已放入 2 个示例 LUT（不会读取或写入真实文件）。", TEXT2)
            self.reload_occupancy()
            self.update_nav()
            return
        if not self.auto_lut_tried and not self.entries:
            self.auto_lut_tried = True
            folder = assets.find_lut_folder()
            if folder:
                try:
                    files = sorted([p for p in Path(folder).iterdir()
                                    if p.is_file() and p.suffix.lower() == ".cube"],
                                   key=lambda p: p.name.lower())
                except OSError:
                    files = []
                if files:
                    self.add_paths([str(f) for f in files])
                    self._set_status(
                        "已找到程序旁分享包里的 %d 个 .cube，已加入列表；不需要可点「清空列表」。" % len(self.entries),
                        TEXT2)
        self.reload_occupancy()

    def _add_preview_entry(self, file_name, title, slot):
        self.entries.append({
            "source": "preview/" + file_name, "file_name": file_name, "cube_size": 9,
            "title_override": "", "title": title, "slot": slot, "done": True,
            "status": "✓ 已写入 %s.cube（预览）" % slot if self.use_slots else "✓ 已写入 %s（预览）" % file_name,
            "output_size": 4096, "sha": "preview",
        })

    def reload_occupancy(self):
        if self.S.preview:
            self.occupied = [e["slot"] for e in self.entries if e["slot"] > 0] if self.use_slots else []
            if self.use_slots:
                first = 1
                while first in self.occupied and first <= self.lut_limit:
                    first += 1
                self.start_slot.set(min(first, self.lut_limit))
            else:
                self.start_slot.set(1)
            self.occupancy.configure(
                text="卡上已有 %d / %d 个 LUT（预览示例）" % (len(self.entries), self.lut_limit), fg=TEXT2)
            self.assign_slots()
            self.refresh_grid()
            return
        if self.S.card is None:
            self.occupancy.configure(text="尚未选择 SD 卡。", fg=TEXT2)
            return
        if self.use_slots:
            cubes, s5l = cardops.lut_counts(self.S.card_root)
            self.occupied = cardops.occupied_slots(self.S.card_root)
            total = cubes + s5l
            if total == 0:
                self.occupancy.configure(text="卡上 LUTS/ 目录为空（0 / %d）。" % self.lut_limit, fg=TEXT2)
            else:
                self.occupancy.configure(
                    text="卡上已有 %d / %d 个 LUT%s" % (
                        total, self.lut_limit,
                        ("（已占用编号：" + ",".join(str(i) for i in self.occupied) + "）") if self.occupied else ""),
                    fg=TEXT2)
            first = 1
            while first in self.occupied and first <= self.lut_limit:
                first += 1
            self.start_slot.set(min(first, self.lut_limit))
        else:
            cubes, _s5l = cardops.lut_counts(self.S.card_root)
            self.occupied = []
            self.occupancy.configure(
                text=("卡上 LUTS/ 目录为空（0 / %d）。" % self.lut_limit) if cubes == 0 else
                ("卡上已有 %d / %d 个 .cube LUT（NOVA Max 保留原文件名）" % (cubes, self.lut_limit)),
                fg=TEXT2)
            self.start_slot.set(1)
        self.assign_slots()
        self.refresh_grid()

    def _set_status(self, text, fg=TEXT2):
        self.status.configure(text=text, fg=fg)

    def add_files(self):
        files = filedialog.askopenfilenames(
            title="选择 .cube 文件（可多选）", parent=self,
            filetypes=[("3D LUT (*.cube)", "*.cube"), ("所有文件", "*.*")])
        if files:
            self.add_paths(list(files))

    def add_folder(self):
        folder = filedialog.askdirectory(title="选择包含 .cube 文件的文件夹", parent=self)
        if not folder:
            return
        try:
            files = sorted([p for p in Path(folder).iterdir()
                            if p.is_file() and p.suffix.lower() == ".cube"],
                           key=lambda p: p.name.lower())
        except OSError as ex:
            messagebox.showwarning("无法读取文件夹", str(ex), parent=self)
            return
        self.add_paths([str(f) for f in files])

    def add_paths(self, paths):
        added = 0
        errors = []
        existing = {lut.key(e["source"]) for e in self.entries}
        limit = self.lut_limit
        for p in paths:
            if len(self.entries) >= limit:
                errors.append("最多 %d 个 LUT，其余文件已忽略。" % limit)
                break
            if lut.key(p) in existing:
                continue
            try:
                cube = lut.read_cube(p)
                fn = Path(p).name
                if not self.use_slots:
                    if not lut.is_valid_card_name(fn):
                        raise fsutil.ToolError("文件名不能直接写入 SD 卡（需以 .cube/.CUB 结尾、不超过 55 字节且不含特殊字符）。")
                    if any(e["file_name"].lower() == fn.lower() for e in self.entries):
                        raise fsutil.ToolError("列表里已有同名文件（NOVA Max 按原文件名写入）。")
                self.entries.append({
                    "source": str(Path(p).resolve()), "file_name": fn,
                    "cube_size": cube.size, "title_override": "",
                    "title": "", "slot": 0, "done": False, "status": "待写入",
                    "output_size": 0, "sha": "",
                })
                existing.add(lut.key(p))
                added += 1
            except Exception as ex:  # noqa: BLE001
                errors.append("%s：%s" % (Path(p).name, ex))
        self.rebuild_plans_safe()
        self.assign_slots()
        self.refresh_grid()
        if errors:
            messagebox.showwarning("部分文件没有添加", "\n".join(errors), parent=self)
        if added == 0 and not errors:
            self._set_status("没有添加文件。")

    def rebuild_plans_safe(self):
        try:
            self.rebuild_plans()
        except Exception as ex:  # noqa: BLE001
            self._set_status(str(ex), DANGER)

    def rebuild_plans(self):
        if not self.use_slots:
            for e in self.entries:
                e["title"] = Path(e["file_name"]).stem
            return
        if self.S.preview:
            for e in self.entries:
                e["title"] = (e["title_override"] or Path(e["file_name"]).stem.replace("_", " "))
            return
        if not self.entries:
            return
        paths = [e["source"] for e in self.entries]
        titles = {}
        for e in self.entries:
            k = lut.key(e["source"])
            if e["title_override"]:
                titles[k] = e["title_override"]
        plans = lut.build_plans(paths, titles)
        for i, e in enumerate(self.entries):
            if i >= len(plans):
                break
            e["title"] = plans[i]["title"]

    def assign_slots(self):
        if not self.use_slots:
            for e in self.entries:
                e["slot"] = 0
            self.refresh_grid()
            return
        try:
            slot = int(self.start_slot.get())
        except (tk.TclError, ValueError):
            slot = 1
        if slot < 1:
            slot = 1
        for e in self.entries:
            if e["done"]:
                continue
            while slot in self.occupied:
                slot += 1
            if slot > self.lut_limit:
                e["slot"] = 0
                continue
            e["slot"] = slot
            slot += 1
        self.refresh_grid()

    def clear_entries(self):
        self.entries.clear()
        self._selected_idx = None
        self.refresh_grid()
        self.update_nav()

    def refresh_grid(self):
        if getattr(self, "tree", None) is None:
            return
        sel = self._selected_idx
        try:
            current = self.tree.selection()
            if current:
                sel = int(current[0])
        except (ValueError, tk.TclError):
            pass
        self.tree.delete(*self.tree.get_children())
        for i, e in enumerate(self.entries):
            tag = "done" if e["done"] else ("err" if (self.use_slots and e["slot"] == 0) else "")
            slot_text = ("原名" if not self.use_slots else (str(e["slot"]) if e["slot"] > 0 else "无空位"))
            self.tree.insert("", "end", iid=str(i), tags=(tag,), values=(
                e["file_name"], e["title"], slot_text, e["status"]))
        if self.entries:
            if sel is None or sel < 0 or sel >= len(self.entries):
                sel = 0
            try:
                self.tree.selection_set(str(sel))
                self.tree.see(str(sel))
            except tk.TclError:
                pass
            self._selected_idx = sel
        else:
            self._selected_idx = None
        self.load_selected_editor()

    def load_selected_editor(self):
        idx = self._selection_index()
        if idx is None:
            self.edit_title.configure(state="normal")
            self.edit_title.delete(0, "end")
            self.edit_title.configure(state="disabled")
            return
        e = self.entries[idx]
        self.edit_title.configure(state="normal")
        self.edit_title.delete(0, "end")
        self.edit_title.insert(0, e["title_override"] or e["title"])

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

    def apply_editor(self):
        idx = self._selection_index()
        if idx is None:
            self._set_status("请先在列表里选择一个 LUT。", WARN_TEXT)
            return
        e = self.entries[idx]
        title = (self.edit_title.get() or "").strip()
        old_title = e["title_override"]
        e["title_override"] = title
        try:
            self.rebuild_plans()
            self._set_status("已更新：%s → 机内名称「%s」" % (e["file_name"], e["title"]), SUCCESS)
        except Exception as ex:  # noqa: BLE001
            e["title_override"] = old_title
            self._set_status(str(ex), DANGER)
        self._selected_idx = idx
        self.refresh_grid()

    def reset_editor(self):
        idx = self._selection_index()
        if idx is None:
            return
        self.entries[idx]["title_override"] = ""
        self.rebuild_plans_safe()
        self._selected_idx = idx
        self.refresh_grid()

    def write_all(self):
        slots = self.use_slots
        if self.S.preview:
            ok = 0
            for e in self.entries:
                if slots and e["slot"] <= 0:
                    e["status"] = "失败：无空位（预览）"
                    continue
                e["done"] = True
                e["status"] = ("✓ 已写入 %d.cube（预览）" % e["slot"]) if slots else ("✓ 已写入 %s（预览）" % e["file_name"])
                e["output_size"] = 4096
                e["sha"] = "preview"
                ok += 1
            self._set_status("完成：成功 %d 个（预览模式：模拟结果，未向 SD 卡写入）。" % ok, SUCCESS)
            self.refresh_grid()
            self.update_nav()
            return
        if self.S.card is None:
            messagebox.showwarning("缺少 SD 卡", "请先选择 SD 卡。", parent=self)
            return
        if not self.entries:
            messagebox.showinfo("没有 LUT", "列表是空的。点「添加 .cube 文件」选择 LUT，或直接点下一步跳过。", parent=self)
            return
        try:
            self.rebuild_plans()
        except Exception as ex:  # noqa: BLE001
            messagebox.showwarning("名称错误", str(ex), parent=self)
            return
        todo = [e for e in self.entries if not e["done"]]
        if not todo:
            self._set_status("所有 LUT 都已经写入。")
            return
        if slots:
            invalid = sum(1 for e in self.entries if e["slot"] == 0)
            if invalid > 0:
                messagebox.showwarning(
                    "位置不足",
                    "有 %d 个文件没有位置（已满 %d 个），请减少文件或调整起始编号。" % (invalid, self.lut_limit),
                    parent=self)
                return
        else:
            names = {n.lower() for n in cardops.list_lut_names(self.S.card_root)}
            names |= {e["file_name"].lower() for e in self.entries}
            if len(names) > self.lut_limit:
                messagebox.showwarning(
                    "数量超过上限",
                    "LUTS/ 最多 %d 个 .cube（现有和待写入合计 %d 个）。请减少文件或先删除卡上部分 LUT。"
                    % (self.lut_limit, len(names)), parent=self)
                return
        self.write_btn.configure(state="disabled")
        ok = 0
        tx = None
        try:
            tx = CardTx.begin(self.S.card_root, "写入自定义 LUT")
            for e in todo:
                try:
                    src_data = Path(e["source"]).read_bytes()
                    if slots:
                        self._set_status("正在写入 %s → %d.cube …" % (e["file_name"], e["slot"]), TEXT2)
                        self.update_idletasks()
                        data = lut.with_title(src_data, e["title"])
                        fn = "%d.cube" % e["slot"]
                        tx.write_bytes("LUTS/" + fn, data)
                        card_path = Path(self.S.card_root) / "LUTS" / fn
                        info = lut.read_cube(card_path)
                        want_title = lut.expected_title(e["title"])
                        if info.title != want_title:
                            raise fsutil.ToolError('写入后读回的名称不一致："%s"（应为 "%s"）' % (info.title, want_title))
                    else:
                        self._set_status("正在写入 %s …" % e["file_name"], TEXT2)
                        self.update_idletasks()
                        fn = e["file_name"]
                        if not lut.is_valid_card_name(fn):
                            raise fsutil.ToolError("文件名不符合 SD 卡规则：" + fn)
                        data = src_data
                        tx.write_bytes("LUTS/" + fn, data)
                        card_path = Path(self.S.card_root) / "LUTS" / fn
                        info = lut.read_cube(card_path)
                        if info.size <= 0:
                            raise fsutil.ToolError("写入后读回失败：" + fn)
                        if not fsutil.equals_hash(fsutil.sha256_file(card_path), fsutil.sha256_bytes(data)):
                            raise fsutil.ToolError("写入后校验不一致：" + fn)
                    e["done"] = True
                    e["status"] = "✓ 已写入 " + fn
                    e["output_size"] = len(data)
                    e["sha"] = fsutil.sha256_bytes(data)
                    self.S.luts = [x for x in self.S.luts if x.get("output_path", "").lower() != str(card_path).lower()]
                    self.S.luts.append({
                        "name": e["file_name"], "slot": e["slot"] if slots else 0,
                        "title": e["title"], "output_path": str(card_path),
                        "sha": e["sha"], "size": len(data),
                    })
                    ok += 1
                except Exception as ex:  # noqa: BLE001
                    e["status"] = "失败：" + str(ex)
                self.refresh_grid()
                self.update_idletasks()
            if ok > 0:
                tx.commit()
                self.S.last_tx_dir = tx.dir
            else:
                tx.rollback()
            self._set_status(
                "完成：成功 %d 个，失败 %d 个。%s" % (
                    ok, len(todo) - ok, (" 已自动备份到：" + tx.dir) if ok > 0 else ""),
                SUCCESS if ok == len(todo) else DANGER)
            self.reload_occupancy()
        except Exception as ex:  # noqa: BLE001
            rb = ""
            if tx is not None:
                errs = tx.rollback()
                rb = "\n已自动回滚本次 LUT 写入。" if not errs else "\n回滚存在问题：" + "；".join(errs)
            self._set_status("写入异常：" + str(ex) + rb, DANGER)
            self.reload_occupancy()
        finally:
            self.write_btn.configure(state="normal")
            self.refresh_grid()

    @property
    def next_text(self) -> str:
        return "下一步：相机验收" if self.entries else "跳过 LUT，下一步"


# ================================================================== 相机验收

class VerifyPage(PageBase):
    PAGE_TITLE = "在相机上验收"
    PAGE_SUBTITLE = "写卡完成后，按下面的顺序在相机上确认。"
    HINT = "长按 MENU/SET 约 0.5 秒进菜单；长按 AF/AE 约 0.6 秒唤出 LUT 浮窗。"

    def build(self):
        self.text("1. 在访达里推出 SD 卡（或点菜单栏推出按钮），插回相机。")
        self.text("2. 拔掉电池约 30 秒，再装回电池开机（冷启动，GX9 的电源开关是软关机）。")
        self.text("3. 取景画面出现约 1 秒后，做下面三个测试：")
        self.k1 = self.key_card("长按 MENU/SET 0.5 秒以上", "屏幕应出现 NOVA GX9 菜单（不是原厂菜单）。")
        self.k2 = self.key_card("长按 AF/AE 0.6 秒以上", "应唤出 LUT 浮窗：上下/拨盘选 LUT，左右调强度，SET 应用并收起。")
        self.k3 = self.key_card("打开「显示 → 极简取景 HUD」", "极简 HUD 可以正常开关。")
        self.k1_labels = self._key_labels(self.k1)
        self.k2_labels = self._key_labels(self.k2)
        self.k3_labels = self._key_labels(self.k3)

        self.h2("核对结果")
        self.menu_var = tk.BooleanVar(value=bool(self.S.verify_menu))
        self.lut_var = tk.BooleanVar(value=bool(self.S.verify_lut))
        self.hud_var = tk.BooleanVar(value=bool(self.S.verify_hud))
        self.menu_cb = self.check(self.body, "我能进入 NOVA GX9 菜单", self.menu_var,
                                  on_change=lambda: setattr(self.S, "verify_menu", bool(self.menu_var.get())))
        self.menu_cb.pack(fill="x", pady=(0, 2))
        self.lut_cb = self.check(self.body, "我能唤出 LUT 浮窗", self.lut_var,
                                 on_change=lambda: setattr(self.S, "verify_lut", bool(self.lut_var.get())))
        self.lut_cb.pack(fill="x", pady=(0, 2))
        self.hud_cb = self.check(self.body, "极简 HUD 开关正常", self.hud_var,
                                 on_change=lambda: setattr(self.S, "verify_hud", bool(self.hud_var.get())))
        self.hud_cb.pack(fill="x", pady=(0, 8))

        self.switch_holder = tk.Frame(self.body, bg=BG)
        self.switch_holder.pack(fill="x", pady=(0, 6))
        self.switch_btn = self.btn(self.switch_holder, "没进入 NOVA 菜单 → 转到首次安装",
                                   self._switch_first, kind="primary")
        self.link(self.body, "菜单/界面没出现，先排查这些", self._show_troubleshoot)
        self.callout("info", "如果卡上已经装好并验收通过，点「下一步」查看完成清单。")

    @staticmethod
    def _key_labels(card):
        labels = []
        for child in card.inner.winfo_children():
            labels.append(child)
        return labels

    def _switch_first(self):
        if messagebox.askyesno(
                "转到首次安装",
                "如果刚才没有看到 NOVA GX9 菜单，说明机身未解锁。\n\n"
                "接下来会进入首次安装流程：需要相机工程菜单备份 EEPROM、修改 policy、刷写修改版引导固件。\n"
                "已经写入的运行文件不会浪费，会保留在卡上。\n\n要转到首次安装吗？", parent=self):
            self.app.switch_to_first_install()

    def _show_troubleshoot(self):
        need = ("1. 卡根有 GX9LDR.BIN、NOVAUI.BIN 和 NOVALUTS.BIN（不是套在文件夹里）。\n"
                if self.S.route == route_mod.MAX else
                "1. 卡根有 GX9LDR.BIN 和 NOVAUI.BIN（不是套在文件夹里）。\n")
        TextViewDialog.show(
            self, "排查清单",
            "按顺序检查，不要急着重刷：\n\n" + need +
            "2. 真的冷启动了：拔电池约 30 秒，不是只关电源开关。\n"
            "3. 卡根没有旧版文件（NOVAHOLD.CFG、NOVAUI.CFG、GX9BOOT.RUN 等）。\n"
            "4. 开机时没有按住 DISP（按住会跳过 NOVA）。\n"
            "5. 换一张卡，或在相机里格式化卡（先备份照片）后只放这套运行文件。")

    def apply_route_ui(self):
        is_max = self.S.route == route_mod.MAX
        if is_max:
            self.set_texts(hint="长按 MENU/SET 约 0.5 秒进主菜单；长按 DISP 打开双面板；主菜单「拍摄辅助」可选构图线。")
            t1, d1 = "长按 MENU/SET 0.5 秒以上", "屏幕应出现 NOVA GX9 主菜单（质感/胶卷架/个性化/拍摄辅助/调整/系统 6 张卡片）。"
            t2, d2 = "长按 DISP 约 0.5 秒", "应同时出现左侧胶片列表与右侧控制中心（双面板）；三边手势可跟手操作。"
            t3, d3 = "打开「拍摄辅助 → 构图线」", "可选关闭/三分法/4×4/对角线/黄金分割，取景画面出现对应构图线。"
            texts = ("我能进入 NOVA GX9 主菜单", "双面板 / 控制中心正常", "构图线 / 拍摄辅助正常")
        else:
            self.set_texts(hint="长按 MENU/SET 约 0.5 秒进菜单；长按 AF/AE 约 0.6 秒唤出 LUT 浮窗。")
            t1, d1 = "长按 MENU/SET 0.5 秒以上", "屏幕应出现 NOVA GX9 菜单（不是原厂菜单）。"
            t2, d2 = "长按 AF/AE 0.6 秒以上", "应唤出 LUT 浮窗：上下/拨盘选 LUT，左右调强度，SET 应用并收起。"
            t3, d3 = "打开「显示 → 极简取景 HUD」", "极简 HUD 可以正常开关。"
            texts = ("我能进入 NOVA GX9 菜单", "我能唤出 LUT 浮窗", "极简 HUD 开关正常")
        for labels, t, d in ((self.k1_labels, t1, d1), (self.k2_labels, t2, d2), (self.k3_labels, t3, d3)):
            if len(labels) >= 2:
                labels[0].configure(text=t)
                labels[1].configure(text=d)
        for cb, txt in zip((self.menu_cb, self.lut_cb, self.hud_cb), texts):
            cb.configure(text=txt)

    def on_enter(self):
        self.apply_route_ui()
        self.menu_var.set(bool(self.S.verify_menu))
        self.lut_var.set(bool(self.S.verify_lut))
        self.hud_var.set(bool(self.S.verify_hud))
        if self.S.mode != InstallMode.FIRST_INSTALL:
            if not self.switch_btn.winfo_manager():
                self.switch_btn.pack(anchor="w")
        else:
            self.switch_btn.pack_forget()
        self.update_nav()


# ================================================================== 完成

class DonePage(PageBase):
    PAGE_TITLE = "安装完成"
    PAGE_SUBTITLE = "核对写入结果和相机状态，然后保存报告。"
    HINT = "建议把完成报告和备份文件夹一起保存好。"

    def build(self):
        panel = self.card(pady=(0, 10), inner_padx=16, inner_pady=14)
        self.summary = tk.Label(panel.inner, text="", font=F_SMALL, fg=TEXT2, bg=CARD,
                                anchor="w", justify="left", wraplength=700)
        self.summary.pack(fill="x")
        self.bind_wrap(self.summary, 700)

        row = tk.Frame(self.body, bg=BG)
        row.pack(fill="x", pady=(0, 8))
        self.btn(row, "保存完成报告", self.save_report, kind="primary").pack(side="left", padx=(0, 8))
        self.btn(row, "打开 SD 卡", self._open_card, kind="secondary").pack(side="left", padx=(0, 8))
        self.btn(row, "打开备份文件夹", self._open_backup, kind="secondary").pack(side="left", padx=(0, 8))
        self.btn(row, "回滚方法", self._show_rollback, kind="secondary").pack(side="left")
        self.warn = self.callout(
            "neutral",
            "后续添加 LUT：把新的 .cube 放进卡根 LUTS/ 目录（任意文件名，最多 96 个），或用本工具「自定义 LUT」页写入；不需要转换。换 LUT 不需要重新刷机。")

    def apply_route_ui(self):
        if self.S.route == route_mod.MAX:
            self.warn.set("后续添加 LUT：把 .cube 放进卡根 LUTS/（最多 24 个，保留原文件名），或在相机内用 Fn1 重命名；换 LUT 不需要重新刷机。", "neutral")
        else:
            self.warn.set("后续添加 LUT：把新的 .cube 放进卡根 LUTS/ 目录（任意文件名，最多 96 个），或用本工具「自定义 LUT」页写入；不需要转换。换 LUT 不需要重新刷机。", "neutral")

    def on_enter(self):
        self.apply_route_ui()
        self.summary.configure(text=self.summary_text())

    def summary_text(self) -> str:
        lines = []
        spec = route_mod.get(self.S.route)
        mode_label = (InstallMode.LABELS.get(self.S.mode, "未选择")
                      if self.S.mode != InstallMode.FIRST_INSTALL else "首次安装（原厂未解锁机身）")
        if self.S.mode == InstallMode.PROBE:
            mode_label = "安全探测（按已解锁处理）"
        lines.append("安装方式：" + mode_label)
        lines.append("固件路线：%s · %s" % (spec.label, spec.version))
        if self.S.card is not None:
            lines.append("SD 卡：%s  %s" % (self.S.card.root, self.S.card.label))
        else:
            lines.append("SD 卡：未选择")
        if self.S.written:
            lines.append("写入的运行文件：")
            for w in self.S.written:
                lines.append("  · %s   %s   %s" % (w["name"], _fmt(w["size"]), w["sha"]))
        else:
            lines.append("写入的运行文件：未记录")
        lines.append("自定义 LUT：" + (("%d 个已写入卡根 LUTS/" % len(self.S.luts)) if self.S.luts else "未写入（可选）"))
        if self.S.mode == InstallMode.FIRST_INSTALL:
            lines.append("EEPROM 备份：" + ("已复制到电脑母版目录" if self.S.eeprom_copied else "未完成"))
            lines.append("policy 解锁：" + ("已完成（0x0001）" if self.S.policy_removed
                                            else ("卡上三件套已写入，等待相机写回" if self.S.policy_on_card else "未完成")))
            lines.append("引导固件：" + ("已刷写，卡根已清理" if self.S.firmware_flashed else "未完成"))
        verify = []
        if self.S.route == route_mod.MAX:
            if self.S.verify_menu:
                verify.append("NOVA 主菜单正常")
            if self.S.verify_lut:
                verify.append("双面板/控制中心正常")
            if self.S.verify_hud:
                verify.append("构图线/拍摄辅助正常")
        else:
            if self.S.verify_menu:
                verify.append("NOVA 菜单正常")
            if self.S.verify_lut:
                verify.append("LUT 浮窗正常")
            if self.S.verify_hud:
                verify.append("HUD 正常")
        lines.append("相机验收：" + ("  ".join(verify) if verify else "未标记（可回到验收页勾选）"))
        lines.append("备份位置：" + (self.S.backup_dir or "无（卡上没有旧文件）"))
        if self.S.preview:
            lines.append("（当前为预览模式：以上内容均为演示数据）")
        return "\n".join(lines)

    @staticmethod
    def rollback_text() -> str:
        return (
            "回滚与救砖：\n\n"
            "· 临时回原厂：拔掉 SD 卡，或开机时按住 DISP 约 1 秒。\n"
            "· 恢复旧卡文件：把备份的旧运行文件（GX9LDR.BIN / NOVAUI.BIN / NOVALUTS.BIN / GX9CFG.BIN）复制回卡根，拔电池约 30 秒后开机。\n"
            "· 彻底恢复原厂：用你自己电脑里的原厂 EEPROM 备份写回，并刷回官方 v1.5 固件（可用开始页「恢复原厂」）。\n"
            "· 出现黑屏、反复重启或连续咔哒异响：立刻同时拔出电池和 SD 卡，停止操作后再排查。\n"
            "· 不要使用别人的 EEPROM 备份。")

    def save_report(self):
        if self.S.preview:
            messagebox.showinfo("预览模式", "预览模式不会保存报告文件。", parent=self)
            return
        try:
            d = Path(self.S.backup_dir) if self.S.backup_dir else fsutil.documents_new()
            fsutil.ensure_dir(d)
            path = d / ("NOVA-GX9-安装报告-" + fsutil.stamp() + ".txt")
            spec = route_mod.get(self.S.route)
            text = ("NOVA GX9 固件刷入助手（macOS）· 完成报告\n"
                    "时间：%s\n工具版本：%s\n路线：%s · %s  %s\n\n%s\n\n%s"
                    % (time.strftime("%Y-%m-%d %H:%M:%S"), consts.APP_VERSION,
                       spec.label, spec.version, spec.project_url, self.summary_text(), self.rollback_text()))
            path.write_text(text, encoding="utf-8-sig")
            self.S.report_path = str(path)
            messagebox.showinfo("保存成功", "报告已保存：\n" + str(path), parent=self)
            fsutil.open_in_file_manager(path)
        except Exception as ex:  # noqa: BLE001
            messagebox.showerror("错误", "保存失败：" + str(ex), parent=self)

    def _open_card(self):
        if self.S.preview:
            messagebox.showinfo("预览模式", "预览模式：不打开真实 SD 卡文件夹。", parent=self)
            return
        if self.S.card is not None:
            fsutil.open_in_file_manager(self.S.card.root)

    def _open_backup(self):
        if self.S.preview:
            messagebox.showinfo("预览模式", "预览模式：不打开真实备份文件夹。", parent=self)
            return
        if self.S.backup_dir:
            fsutil.open_in_file_manager(self.S.backup_dir)
        else:
            messagebox.showinfo("没有备份文件夹", "这次没有备份旧文件（卡上没有旧版 NOVA 文件）。", parent=self)

    def _show_rollback(self):
        TextViewDialog.show(self, "回滚与救砖", self.rollback_text())

    @property
    def next_text(self) -> str:
        return "完成并退出"


# ================================================================== 恢复原厂

class RestorePage(PageBase):
    PAGE_TITLE = "恢复原厂（卸载 NOVA）"
    PAGE_SUBTITLE = "把相机恢复成原厂，并刷回松下官方 v1.5 固件。"
    HINT = "只能用自己的原厂备份；全程满电、不可中断。"

    def build(self):
        self.master_dir = ""
        self.master_ok = False
        self.three_on_card = False
        self.three_removed = False
        self.official_path = ""
        self.official_ok = False
        self.official_on_card = False
        self.official_done = False

        self.callout("warn",
                     "恢复原厂会修改相机并刷写官方固件，和首次安装一样有断电/变砖风险。请满电、按顺序操作；只能使用你自己相机导出的备份。")

        self.h2("第 1 步：选择你电脑上的原厂备份")
        self.p("首次安装时导出的原厂备份在「文稿/NOVA-GX9 备份/EEPROM母版-时间」文件夹（含 GX9F.TXT、GX9A.TXT、GX9U.TXT）。")
        self.master_path_label = tk.Label(self.body, text="尚未选择备份文件夹。", font=F_SMALL, fg=TEXT2, bg=BG,
                                          anchor="w", justify="left")
        self.master_path_label.pack(fill="x", pady=(0, 4))
        self.bind_wrap(self.master_path_label, 720)
        mrow = tk.Frame(self.body, bg=BG)
        mrow.pack(fill="x", pady=(0, 6))
        self.btn(mrow, "选择备份文件夹…", self.pick_master, kind="secondary").pack(side="left", padx=(0, 8))
        self.btn(mrow, "自动查找备份", self.auto_find_master, kind="secondary").pack(side="left")
        self.master_state = tk.Label(self.body, text="等待选择原厂备份。", font=F_SMALL, fg=TEXT2, bg=BG,
                                     anchor="w", justify="left")
        self.master_state.pack(fill="x", pady=(0, 4))
        self.bind_wrap(self.master_state, 720)

        self.h2("第 2 步：在相机上把原厂备份写回")
        self.write_btn = self.btn(self.body, "把原厂三个文件写入 SD 卡根", self.write_three, kind="primary")
        self.write_btn.pack(anchor="w", pady=(0, 6))
        self.write_state = tk.Label(self.body, text="", font=F_SMALL, fg=TEXT2, bg=BG, anchor="w", justify="left")
        self.write_state.pack(fill="x", pady=(0, 4))
        self.bind_wrap(self.write_state, 720)
        self.callout("info",
                     "在电脑上：点“把原厂三个文件写入 SD 卡根” → 在访达里推出 SD 卡再拔卡。\n"
                     "在相机上：关机插卡（转盘拨到 P）→ 按住 右方向键（WB）+ 回放键（▶）+ AF/AE LOCK 不放，再拨电源开关开机（黑屏正常）→ "
                     "松手后按 MENU/SET 打开服务菜单 → 扳手（设置）页最后一页（4/4）→ ROM BACKUP → SDALL→DSC(FORCE) → 等完成 → 关机取卡"
                     "（出现“请关闭相机，然后重新打开”属正常）。\n"
                     "回到电脑：插卡后点下面的“我已完成写回，删除卡上三个文件”。")
        self.muted("样图（相机屏幕）：左＝扳手页最后一页的 ROM BACKUP；右＝打开后的菜单（写回选 SDALL→DSC(FORCE)）。")
        self.demo_pair("demo-rom-backup-menu.png", "demo-rom-backup-submenu.png", 230,
                       "扳手页最后一页", "ROM BACKUP 菜单")
        self.callout("warn",
                     "不要用“只按住回放键（▶）开机”（那是第 3 步刷官方固件）。相机写回完成前不要删除三个文件。"
                     "若提示“读取错误，请检查此卡”，确认三件套都在卡根且已安全推出。")
        self.remove_three_btn = self.btn(self.body, "我已完成写回，删除卡上三个文件", self.remove_three,
                                         kind="secondary", width=300)
        self.remove_three_btn.pack(anchor="w", pady=(0, 8))

        self.h2("第 3 步：刷回松下官方 v1.5 固件")
        model_row = tk.Frame(self.body, bg=BG)
        model_row.pack(fill="x", pady=(0, 6))
        tk.Label(model_row, text="相机机型（看「设置 → 版本显示」）", font=F_SMALL, fg=TEXT2, bg=BG).pack(side="left")
        self.model_box = ttk.Combobox(model_row, values=["DC-GX9（默认，非日版）", "DC-GX7MK3（日版 GX7 Mark III）"],
                                      state="readonly", width=30, font=F_SMALL)
        self.model_box.current(0)
        self.model_box.pack(side="left", padx=(8, 0))
        self.model_box.bind("<<ComboboxSelected>>", self._on_model_change)
        self.p("需要松下官方原厂 v1.5 固件（不是修改版）。从松下官网下载后点「选择官方固件文件…」，或放到程序旁「素材/官方固件-v1.5-原厂」后点「自动查找官方固件」。")
        self.official_path_label = tk.Label(self.body, text="尚未找到官方固件。", font=F_SMALL, fg=TEXT2, bg=BG,
                                            anchor="w", justify="left")
        self.official_path_label.pack(fill="x", pady=(0, 4))
        self.bind_wrap(self.official_path_label, 720)
        frow = tk.Frame(self.body, bg=BG)
        frow.pack(fill="x", pady=(0, 6))
        self.btn(frow, "自动查找官方固件", self.auto_find_official, kind="secondary").pack(side="left", padx=(0, 8))
        self.btn(frow, "选择官方固件文件…", self.pick_official, kind="secondary").pack(side="left")
        self.official_state = tk.Label(self.body, text="等待选择官方固件。", font=F_SMALL, fg=TEXT2, bg=BG,
                                       anchor="w", justify="left")
        self.official_state.pack(fill="x", pady=(0, 4))
        self.bind_wrap(self.official_state, 720)
        self.copy_official_btn = self.btn(self.body, "复制官方固件到 SD 卡根", self.copy_official, kind="primary")
        self.copy_official_btn.pack(anchor="w", pady=(0, 6))
        self.callout("info",
                     "刷写官方固件：关机满电插卡 → 只按住 回放键（▶）不放再拨电源开关开机 → 提示更新时按确认 → "
                     "等约 2 分钟（约 25% 弹“请关闭相机，然后重新打开”属正常，照做）→ 自动重启后版本显示 Ver. 1.5。")
        self.remove_official_btn = self.btn(self.body, "我已完成刷写，删除卡根固件", self.remove_official,
                                            kind="secondary", width=300)
        self.remove_official_btn.pack(anchor="w", pady=(0, 8))
        self.finish_state = tk.Label(self.body, text="", font=F_SMALL, fg=TEXT2, bg=BG, anchor="w", justify="left")
        self.finish_state.pack(fill="x", pady=(0, 4))
        self.bind_wrap(self.finish_state, 720)

    def _on_model_change(self, _e=None):
        self.S.japan_model = (self.model_box.current() == 1)
        self.update_nav()

    def on_enter(self):
        self.model_box.current(1 if self.S.japan_model else 0)
        if self.S.preview:
            self._preview_set_master()
            self._preview_set_official()
            self.three_on_card = False
            self.three_removed = False
            self.official_on_card = False
            self.official_done = False
            self.write_btn.configure(state="normal")
            self.write_state.configure(text="预览模式：点第 2 步按钮可模拟写入（不会访问真实 SD 卡）。", fg=TEXT2)
            self.finish_state.configure(text="", fg=TEXT2)
            self.sync_buttons()
            return
        if self.master_dir:
            self.master_path_label.configure(text="备份文件夹：" + self.master_dir)
        if self.official_path:
            self.official_path_label.configure(text="官方固件：" + self.official_path)
        self.sync_buttons()

    def _preview_set_master(self):
        self.master_dir = str(fsutil.documents_new() / "EEPROM母版-预览")
        self.master_path_label.configure(text="备份文件夹：" + self.master_dir)
        self.master_ok = True
        self.master_state.configure(text="✓ 原厂备份校验通过（预览模式：模拟）。", fg=SUCCESS)

    def _preview_set_official(self):
        self.official_path = "素材/官方固件-v1.5-原厂/" + consts.BOOT_NAME
        self.official_path_label.configure(text="官方固件：" + self.official_path)
        self.official_ok = True
        self.official_on_card = False
        self.official_done = False
        self.official_state.configure(text="✓ 官方原厂 v1.5 固件校验通过（预览模式：模拟）。", fg=SUCCESS)

    def sync_buttons(self):
        self.remove_three_btn.configure(state=("normal" if (self.three_on_card and not self.three_removed) else "disabled"))
        self.copy_official_btn.configure(state=("normal" if (self.official_ok and not self.official_on_card) else "disabled"))
        self.remove_official_btn.configure(state=("normal" if (self.official_on_card and not self.official_done) else "disabled"))
        self.update_nav()

    @property
    def can_next(self) -> bool:
        return bool(self.three_removed and self.official_done)

    @property
    def next_text(self) -> str:
        return "完成并退出" if (self.three_removed and self.official_done) else "请先完成恢复原厂"

    # ---- 第 1 步
    @staticmethod
    def _find_master_dirs():
        out: list[Path] = []
        root = fsutil.documents_new()
        try:
            if not root.is_dir():
                return out
            for d in root.iterdir():
                if not d.is_dir() or not d.name.startswith("EEPROM母版-"):
                    continue
                if all((d / n).is_file() for n in (consts.EEPROM_F_FILE, consts.EEPROM_A_FILE, consts.EEPROM_U_FILE)):
                    out.append(d)
            out.sort(key=lambda p: p.stat().st_mtime, reverse=True)
        except OSError:
            pass
        return out

    @staticmethod
    def _validate_master(d: str) -> tuple[bool, str]:
        p = Path(d)
        f = p / consts.EEPROM_F_FILE
        if not f.is_file():
            return False, "缺少 GX9F.TXT。"
        if not (p / consts.EEPROM_A_FILE).is_file() or not (p / consts.EEPROM_U_FILE).is_file():
            return False, "缺少 GX9A.TXT 或 GX9U.TXT（三个文件缺一不可）。"
        try:
            v = policy.verify(f)
            if not v["ok"]:
                return False, "文件检查没通过：" + (v["lines"][-1] if v["lines"] else "格式不对")
            loc = policy.locate(f)
            if not loc["found"]:
                return False, "文件检查没通过：" + loc["verdict"]
            if loc["policy_byte"] != 0:
                return False, "这份备份不是原厂状态（是解锁版）。请选择最初导出的原厂备份。"
            return True, "原厂备份校验通过。"
        except Exception as ex:  # noqa: BLE001
            return False, "校验失败：" + str(ex)

    def pick_master(self):
        if self.S.preview:
            self._preview_set_master()
            self.sync_buttons()
            return
        d = filedialog.askdirectory(title="选择存放原厂备份（GX9F/GX9A/GX9U.TXT）的文件夹", parent=self)
        if not d:
            return
        self.set_master(d, True)

    def auto_find_master(self):
        if self.S.preview:
            self._preview_set_master()
            self.sync_buttons()
            return
        dirs = self._find_master_dirs()
        if not dirs:
            self.master_ok = False
            self.master_dir = ""
            self.master_path_label.configure(text="尚未选择备份文件夹。")
            self.master_state.configure(
                text="在「%s」下没有找到完整的原厂备份文件夹（需含 GX9F/GX9A/GX9U.TXT）。请点「选择备份文件夹…」手动选择。"
                     % fsutil.documents_new(), fg=DANGER)
            self.sync_buttons()
            return
        for d in dirs:
            if self._validate_master(str(d))[0]:
                self.set_master(str(d), False)
                return
        self.set_master(str(dirs[0]), False)

    def set_master(self, d: str, show_message: bool):
        self.master_dir = d
        self.master_path_label.configure(text="备份文件夹：" + d)
        ok, msg = self._validate_master(d)
        self.master_ok = ok
        self.master_state.configure(text=("✓ " if ok else "✗ ") + msg, fg=(SUCCESS if ok else DANGER))
        if not ok and show_message:
            messagebox.showwarning("原厂备份校验", msg, parent=self)
        self.sync_buttons()

    # ---- 第 2 步
    def write_three(self):
        if self.S.preview:
            self.three_on_card = True
            self.three_removed = False
            self.write_state.configure(text="✓ 已写入 SD 卡根并核对（预览模式：模拟结果，未写卡）", fg=SUCCESS)
            messagebox.showinfo(
                "下一步在相机上写回（预览）",
                "预览模式：已模拟写入原厂三个文件。\n\n"
                "接下来在相机上的真实步骤（仅作说明）：\n"
                "关机插卡（转盘拨到 P）→ 三键开机进 service mode → 按 MENU/SET 打开服务菜单 → "
                "扳手（设置）页最后一页 → ROM BACKUP → SDALL→DSC(FORCE) → 等完成 → 关机取卡。\n\n"
                "已模拟完成写回，可点「我已完成写回，删除卡上三个文件」。", parent=self)
            self.sync_buttons()
            return
        if not self.master_ok or not self.master_dir:
            messagebox.showwarning("缺少原厂备份", "请先在第 1 步选择原厂备份文件夹。", parent=self)
            return
        if self.S.card is None:
            messagebox.showwarning("缺少 SD 卡", "没有选择 SD 卡。", parent=self)
            return
        self.write_btn.configure(state="disabled")
        tx = None
        try:
            tx = CardTx.begin(self.S.card_root, "恢复原厂：写入原厂 EEPROM 三件套")
            tx.write_file(consts.EEPROM_F_FILE, str(Path(self.master_dir) / consts.EEPROM_F_FILE))
            tx.write_file(consts.EEPROM_A_FILE, str(Path(self.master_dir) / consts.EEPROM_A_FILE))
            tx.write_file(consts.EEPROM_U_FILE, str(Path(self.master_dir) / consts.EEPROM_U_FILE))
            tx.commit()
            self.S.last_tx_dir = tx.dir
            self.three_on_card = True
            self.three_removed = False
            self.write_state.configure(text="✓ 已写入 SD 卡根并核对（自动备份：%s）" % tx.dir, fg=SUCCESS)
            messagebox.showinfo(
                "下一步在相机上写回",
                "已写入 SD 卡根。现在去相机写回：\n"
                "1) 关机插卡，转盘拨到 P；\n"
                "2) 按住 右方向键（WB）+ 回放键（▶）+ AF/AE LOCK 不放，再拨电源开关开机；松开后按 MENU/SET 打开服务菜单；\n"
                "3) 翻到扳手（设置）页最后一页，选 ROM BACKUP；\n"
                "4) 选 SDALL→DSC(FORCE)，等完成（不要选 SDALL→DSC(ID CHECK)，它只校验、不写入）；\n"
                "5) 提示“请关闭相机，然后重新打开”属正常，照做；\n"
                "6) 关机取卡，插回电脑，点「我已完成写回，删除卡上三个文件」。", parent=self)
        except Exception as ex:  # noqa: BLE001
            rb = ""
            if tx is not None:
                errs = tx.rollback()
                rb = "\n已自动回滚写入前的卡内容。" if not errs else "\n回滚存在问题：" + "；".join(errs)
            self.write_state.configure(text="写入失败：" + str(ex) + rb, fg=DANGER)
            messagebox.showerror("错误", "写入失败：" + str(ex) + rb, parent=self)
        finally:
            self.write_btn.configure(state="normal")
            self.sync_buttons()

    def remove_three(self):
        if not self.three_on_card or self.S.card is None:
            return
        if self.S.preview:
            self.three_removed = True
            self.write_state.configure(
                text="✓ 已删除卡上三个文件（电脑母版保留在 %s）（预览模式：模拟）" % self.master_dir, fg=SUCCESS)
            messagebox.showinfo("完成（预览）", "预览模式：已模拟删除卡上三个文件。继续第 3 步刷回官方 v1.5 固件。", parent=self)
            self.sync_buttons()
            return
        if not messagebox.askyesno(
                "确认删除卡上三个文件",
                "请确认相机已完成 ROM BACKUP → SDALL→DSC(FORCE) 写回并已关机取卡（出现“请关闭相机，然后重新打开”属正常）。\n\n"
                "现在删除卡根 GX9F.TXT / GX9A.TXT / GX9U.TXT（电脑母版不受影响）。继续吗？", parent=self):
            return
        tx = None
        try:
            tx = CardTx.begin(self.S.card_root, "恢复原厂：删除 EEPROM 三件套")
            for n in (consts.EEPROM_F_FILE, consts.EEPROM_A_FILE, consts.EEPROM_U_FILE):
                tx.delete(n)
            tx.commit()
            self.S.last_tx_dir = tx.dir
            self.three_removed = True
            self.write_state.configure(
                text="✓ 已删除卡上三个文件（电脑母版保留在 %s）" % self.master_dir, fg=SUCCESS)
            messagebox.showinfo("完成", "卡上三个文件已删除。继续第 3 步：刷回官方 v1.5 固件。", parent=self)
        except Exception as ex:  # noqa: BLE001
            rb = ""
            if tx is not None:
                errs = tx.rollback()
                rb = "\n已自动回滚。" if not errs else "\n回滚存在问题：" + "；".join(errs)
            messagebox.showerror("错误", "删除失败：" + str(ex) + rb, parent=self)
        finally:
            self.sync_buttons()

    # ---- 第 3 步
    def auto_find_official(self):
        if self.S.preview:
            self._preview_set_official()
            self.sync_buttons()
            return
        found = assets.find_official_firmware()
        if not found:
            self.official_ok = False
            self.official_path = ""
            self.official_path_label.configure(text="尚未找到官方固件。")
            self.official_state.configure(
                text="没有在程序旁找到官方原厂 v1.5 固件。请从松下官网下载后点「选择官方固件文件…」。", fg=DANGER)
            self.sync_buttons()
            return
        self.set_official(found, False)

    def pick_official(self):
        if self.S.preview:
            self._preview_set_official()
            self.sync_buttons()
            return
        fn = filedialog.askopenfilename(
            title="选择松下官方原厂 v1.5 固件（非修改版）", parent=self,
            filetypes=[("固件文件 (*.bin)", "*.bin"), ("所有文件", "*.*")])
        if fn:
            self.set_official(fn, True)

    def set_official(self, path: str, show_message: bool):
        self.official_path = path
        self.official_path_label.configure(text="官方固件：" + path)
        kind = assets.classify_file(path)
        if kind == "official":
            self.official_ok = True
            self.official_state.configure(text="✓ 官方原厂 v1.5 固件校验通过。", fg=SUCCESS)
        else:
            self.official_ok = False
            if kind == "boot":
                msg = "✗ 这是修改版引导固件，不是官方固件；恢复原厂请选松下官方 v1.5 固件。"
            else:
                msg = "✗ 这个文件不是官方原厂 v1.5 固件。"
            self.official_state.configure(text=msg, fg=DANGER)
            if show_message:
                messagebox.showwarning("官方固件校验", msg, parent=self)
        self.sync_buttons()

    def copy_official(self):
        if self.S.preview:
            self.official_on_card = True
            self.official_state.configure(
                text="✓ 官方固件已写入卡根：%s（预览模式：模拟，未写卡）" % consts.boot_name(self.S.japan_model),
                fg=SUCCESS)
            messagebox.showinfo(
                "下一步在相机上刷回（预览）",
                "预览模式：已模拟把官方 v1.5 固件写入卡根。\n\n"
                "相机上实际步骤说明：关机满电插卡 → 只按住回放键（▶）开机 → 提示更新时确认 → "
                "约 2 分钟（约 25% 弹“请关闭相机，然后重新打开”属正常）→ 自动重启。\n\n"
                "已模拟完成刷写，可点「我已完成刷写，删除卡根固件」。", parent=self)
            self.sync_buttons()
            return
        if not self.official_ok or not self.official_path:
            messagebox.showwarning("缺少官方固件", "请先在第 3 步找到官方原厂 v1.5 固件。", parent=self)
            return
        if self.S.card is None:
            return
        self.copy_official_btn.configure(state="disabled")
        tx = None
        try:
            target = consts.boot_name(self.S.japan_model)
            others = []
            for p in Path(self.S.card_root).iterdir():
                if not p.is_file() or not p.name.lower().endswith(".bin"):
                    continue
                name = p.name
                if _is_apple_double(name):
                    continue
                if name.lower() in (target.lower(), consts.LDR_NAME.lower(), consts.UI_NAME.lower(),
                                    consts.LUTS_NAME.lower(), "gx9cfg.bin"):
                    continue
                others.append(name)
            if others:
                messagebox.showwarning(
                    "卡根不干净",
                    "卡根还有其他固件文件：\n%s\n\n请先备份并删除它们，卡根只能保留 %s 一个固件文件。"
                    % ("、".join(others), target), parent=self)
                return
            if assets.classify_file(self.official_path) != "official":
                raise fsutil.ToolError("官方固件校验未通过，已停止。")
            tx = CardTx.begin(self.S.card_root, "恢复原厂：写入官方 v1.5 固件")
            tx.write_file(target, self.official_path)
            tx.commit()
            self.S.last_tx_dir = tx.dir
            self.official_on_card = True
            self.official_state.configure(
                text="✓ 官方固件已写入卡根：%s（已核对；自动备份：%s）" % (target, tx.dir), fg=SUCCESS)
            messagebox.showinfo(
                "下一步在相机上刷回官方固件",
                "已写入卡根（%s）。现在在相机上刷回：\n"
                "1) 关机（电池满电），插回 SD 卡；\n"
                "2) 只按住 回放键（▶）不放，再拨电源开关开机（不要用工程菜单的按键组合）；\n"
                "3) 提示更新时按确认；\n"
                "4) 等约 2 分钟；若约 25% 弹“请关闭相机，然后重新打开”，属正常，照做；\n"
                "5) 全程不要断电、关机、拔卡或按键。重启后「版本显示」应为 Ver. 1.5；\n"
                "6) 关机取卡，插回电脑，点「我已完成刷写，删除卡根固件」。" % target, parent=self)
        except Exception as ex:  # noqa: BLE001
            rb = ""
            if tx is not None:
                errs = tx.rollback()
                rb = "\n已自动回滚。" if not errs else "\n回滚存在问题：" + "；".join(errs)
            self.official_state.configure(text="复制失败：" + str(ex) + rb, fg=DANGER)
            messagebox.showerror("错误", "复制失败：" + str(ex) + rb, parent=self)
        finally:
            self.sync_buttons()

    def remove_official(self):
        if not self.official_on_card or self.S.card is None:
            return
        target = consts.boot_name(self.S.japan_model)
        if self.S.preview:
            self.official_done = True
            self.official_state.configure(text="✓ 已删除卡根 %s（预览模式：模拟）" % target, fg=SUCCESS)
            self.finish_state.configure(
                text="✓ 恢复原厂完成。请拔掉 SD 卡重新开机，确认「设置 → 版本显示」为 Ver. 1.5。（预览模式：以上为模拟结果）",
                fg=SUCCESS)
            messagebox.showinfo("完成（预览）", "预览模式：已模拟完成恢复原厂。", parent=self)
            self.sync_buttons()
            return
        if not messagebox.askyesno(
                "确认刷写完成",
                "请确认相机已完成刷写并自动重启（「版本显示」应为 Ver. 1.5），并已关机取卡。\n\n"
                "现在删除卡根 %s，避免下次开机重复触发更新。继续吗？" % target, parent=self):
            return
        tx = None
        try:
            tx = CardTx.begin(self.S.card_root, "恢复原厂：删除官方固件")
            tx.delete(target)
            tx.commit()
            self.S.last_tx_dir = tx.dir
            self.official_done = True
            self.official_state.configure(text="✓ 已删除卡根 %s（自动备份：%s）" % (target, tx.dir), fg=SUCCESS)
            self.finish_state.configure(
                text="✓ 恢复原厂完成。请拔掉 SD 卡重新开机，确认「设置 → 版本显示」为 Ver. 1.5。"
                     "卡上残留的 GX9LDR.BIN / NOVAUI.BIN 已不会被加载，可手动删除。", fg=SUCCESS)
            messagebox.showinfo("完成", "恢复原厂完成。", parent=self)
        except Exception as ex:  # noqa: BLE001
            rb = ""
            if tx is not None:
                errs = tx.rollback()
                rb = "\n已自动回滚。" if not errs else "\n回滚存在问题：" + "；".join(errs)
            messagebox.showerror("错误", "删除失败：" + str(ex) + rb, parent=self)
        finally:
            self.sync_buttons()
