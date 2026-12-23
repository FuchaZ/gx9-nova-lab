# -*- coding: utf-8 -*-
"""主窗口：标题栏、步骤侧栏、页面容器、底部导航与启动时自动更新。"""

from __future__ import annotations

import sys
import threading
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk

from . import assets, consts, fsutil, payload, route as route_mod, update, volumes
from .state import AppState, InstallMode
from .theme import (
    ACCENT, ACCENT_DARK, ACCENT_LIGHT, BG, CARD, CARD_BORDER, F_BODY_BOLD, F_SMALL,
    F_SMALL_BOLD, F_STEP, F_TITLE, HEADER_SUB, HEADER_TOP, MUTED, RoundedButton,
    ScrollArea, TEXT2, configure_ttk, draw_round_rect,
)

PAGE_LABELS = {
    "start": "开始",
    "card": "选择 SD 卡",
    "assets": "检查文件",
    "backup": "备份旧文件",
    "eeprom": "备份 EEPROM",
    "policy": "解锁安全策略",
    "firmware": "刷写引导固件",
    "write": "写入运行卡",
    "lut": "自定义 LUT",
    "verify": "相机验收",
    "done": "完成",
    "restore": "恢复原厂",
}


def _page_classes():
    from . import pages
    return {
        "start": pages.StartPage,
        "card": pages.CardPage,
        "assets": pages.AssetsPage,
        "backup": pages.BackupPage,
        "eeprom": pages.EepromPage,
        "policy": pages.PolicyPage,
        "firmware": pages.FirmwarePage,
        "write": pages.WritePage,
        "lut": pages.LutPage,
        "verify": pages.VerifyPage,
        "done": pages.DonePage,
        "restore": pages.RestorePage,
    }


class StepSidebar(tk.Canvas):
    def __init__(self, parent, app):
        super().__init__(parent, width=252, bg=CARD, highlightthickness=0, bd=0)
        self.app = app
        self.labels: list[str] = []
        self.current = 0
        self.item_h = 44
        self.top = 22
        self.bind("<Button-1>", self._on_click)
        self.bind("<Configure>", lambda _e: self._draw())

    def set_items(self, labels, current):
        self.labels = list(labels)
        self.current = current
        need_h = self.top + self.item_h * len(self.labels) + 24
        try:
            self.configure(height=max(200, need_h))
        except tk.TclError:
            pass
        self._draw()

    def _on_click(self, event):
        if not self.labels:
            return
        idx = int((event.y - self.top) // self.item_h)
        if event.y < self.top or idx < 0 or idx >= len(self.labels):
            return
        if self.app.S.preview or idx <= self.current:
            self.app.go(idx)

    def _draw(self):
        self.delete("all")
        w = 252
        h = max(self.winfo_height(), self.top + self.item_h * len(self.labels) + 24)
        self.create_line(w - 1, 0, w - 1, h, fill=CARD_BORDER)
        for i, label in enumerate(self.labels):
            y = self.top + i * self.item_h
            cy = y + self.item_h // 2
            if i == self.current:
                draw_round_rect(self, 12, y + 4, w - 14, y + self.item_h - 4, 10,
                                fill=ACCENT_LIGHT, outline="", width=0)
            cx = 36
            r = 13
            if i < self.current:
                self.create_oval(cx - r, cy - r, cx + r, cy + r, fill=ACCENT_LIGHT, outline="#BFE0DB")
                self.create_text(cx, cy, text="✓", fill=ACCENT, font=F_SMALL_BOLD)
                fg = TEXT2
                f = F_SMALL
            elif i == self.current:
                self.create_oval(cx - r, cy - r, cx + r, cy + r, fill=ACCENT, outline=ACCENT)
                self.create_text(cx, cy, text=str(i + 1), fill="#FFFFFF", font=F_SMALL_BOLD)
                fg = ACCENT_DARK
                f = F_BODY_BOLD
            else:
                self.create_oval(cx - r, cy - r, cx + r, cy + r, fill="#EEF2F6", outline="#E2E8F0")
                self.create_text(cx, cy, text=str(i + 1), fill=MUTED, font=F_SMALL_BOLD)
                fg = TEXT2
                f = F_SMALL
            self.create_text(60, cy, text=label, fill=fg, font=f, anchor="w")
            if i < len(self.labels) - 1:
                line_color = "#BFE0DB" if i < self.current else "#E2E8F0"
                self.create_line(cx, y + self.item_h - 3, cx, y + self.item_h + 3, fill=line_color, width=2)


class AssistantApp(tk.Tk):
    def __init__(self, auto_update=True):
        super().__init__()
        self.root = self
        self.S = AppState()
        self.pages: dict[str, tk.Frame] = {}
        self.page_classes = _page_classes()
        self.flow: list[str] = []
        self.index = -1
        self.current_key: str | None = None
        self._auto_update_started = False

        self.title("%s v%s" % (consts.APP_NAME, consts.APP_VERSION))
        self.geometry("1140x720")
        self.minsize(1000, 640)
        self.configure(bg=BG)
        configure_ttk(self)

        self._build_shell()
        self._bind_mousewheel()
        self.build_flow()
        self.update_header_version()
        self.go(0)
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        if auto_update:
            self.after(500, self.start_auto_update)

    # ---------------------------------------------------------------- 外壳
    def _build_shell(self):
        header = tk.Frame(self, bg=HEADER_TOP, height=66)
        header.pack(side="top", fill="x")
        header.pack_propagate(False)
        left = tk.Frame(header, bg=HEADER_TOP)
        left.pack(side="left", padx=(24, 0), pady=(10, 0), anchor="n")
        tk.Label(left, text=consts.APP_NAME, font=(F_TITLE[0], 16, "bold"), fg="#FFFFFF",
                 bg=HEADER_TOP, anchor="w").pack(anchor="w")
        self.header_sub = tk.Label(left, text="", font=F_SMALL, fg=HEADER_SUB, bg=HEADER_TOP, anchor="w")
        self.header_sub.pack(anchor="w")

        right = tk.Frame(header, bg=HEADER_TOP)
        right.pack(side="right", padx=20, pady=14)
        RoundedButton(right, "工具箱", self.show_tools, kind="dark", height=34, width=96,
                      font=F_SMALL_BOLD, bg=HEADER_TOP).pack(side="right", padx=(0, 0))
        RoundedButton(right, "使用说明", self.show_help, kind="dark", height=34, width=104,
                      font=F_SMALL_BOLD, bg=HEADER_TOP).pack(side="right", padx=(8, 0))

        footer = tk.Frame(self, bg=CARD)
        footer.pack(side="bottom", fill="x")
        tk.Frame(footer, bg=CARD_BORDER, height=1).pack(fill="x")
        fbody = tk.Frame(footer, bg=CARD, height=62)
        fbody.pack(fill="x")
        fbody.pack_propagate(False)
        self.hint_label = tk.Label(fbody, text="", font=F_SMALL, fg=MUTED, bg=CARD,
                                   anchor="w", justify="left")
        self.hint_label.pack(side="left", fill="x", expand=True, padx=(24, 12))
        self.next_btn = RoundedButton(fbody, "下一步", self.next_clicked, kind="primary", height=40, min_width=150)
        self.next_btn.pack(side="right", padx=(8, 20), pady=11)
        self.prev_btn = RoundedButton(fbody, "上一步", self.prev_clicked, kind="secondary", height=40, width=100)
        self.prev_btn.pack(side="right", padx=(0, 0), pady=11)

        main = tk.Frame(self, bg=BG)
        main.pack(side="top", fill="both", expand=True)
        self.sidebar = StepSidebar(main, self)
        self.sidebar.pack(side="left", fill="y")
        self.content_holder = tk.Frame(main, bg=BG)
        self.content_holder.pack(side="left", fill="both", expand=True)

    def update_header_version(self):
        try:
            spec = route_mod.get()
            tag = (" · " + spec.tag) if spec.tag else ""
            opts = "  ·  含内置胶卷库" if self.S.include_luts else ""
            text = "v%s  ·  %s%s%s  ·  macOS" % (consts.APP_VERSION, spec.label, tag, opts)
            if self.S.preview:
                text += "  ·  预览模式（不写卡）"
            self.header_sub.configure(text=text)
            self.title("%s v%s · %s" % (consts.APP_NAME, consts.APP_VERSION, spec.label))
        except tk.TclError:
            pass

    def _bind_mousewheel(self):
        self.bind_all("<MouseWheel>", self._on_mousewheel)
        if sys.platform.startswith("linux"):
            self.bind_all("<Button-4>", lambda e: self._scroll_event(e, -1))
            self.bind_all("<Button-5>", lambda e: self._scroll_event(e, 1))

    def _scroll_event(self, event, units):
        w = self.winfo_containing(event.x_root, event.y_root)
        if w is None:
            return None
        cur = w
        while cur is not None:
            if isinstance(cur, ScrollArea):
                cur.canvas.yview_scroll(units, "units")
                return "break"
            cur = getattr(cur, "master", None)
        return None

    def _on_mousewheel(self, event):
        w = self.winfo_containing(event.x_root, event.y_root)
        if w is None:
            return None
        if isinstance(w, (tk.Text, ttk.Treeview, tk.Listbox, tk.Spinbox, ttk.Combobox)):
            return None
        cur = w
        while cur is not None:
            if isinstance(cur, ScrollArea):
                cur.scroll_wheel(event)
                return "break"
            cur = getattr(cur, "master", None)
        return None

    # ---------------------------------------------------------------- 流程
    def build_flow(self):
        flow = ["start", "card"]
        if self.S.mode == InstallMode.RESTORE:
            flow += ["backup", "restore"]
        else:
            flow += ["assets"]
            if self.S.mode == InstallMode.FIRST_INSTALL:
                flow += ["eeprom", "policy", "firmware"]
            else:
                flow += ["backup"]
            flow += ["write", "lut", "verify", "done"]
        self.flow = flow
        if self.current_key == "start" and hasattr(self, "pages") and "start" in self.pages:
            self._refresh_sidebar_preview()

    def _refresh_sidebar_preview(self):
        labels = [PAGE_LABELS[k] for k in self.flow]
        try:
            self.sidebar.set_items(labels, 0)
            page = self.pages.get("start")
            if page is not None:
                page.set_step("STEP 1 / %d   ·   开始" % len(self.flow))
        except tk.TclError:
            pass

    def refresh_flow_preview(self):
        self.build_flow()
        self._refresh_sidebar_preview()
        self.update_nav()

    def go(self, i):
        if i < 0 or i >= len(self.flow):
            return
        self.index = i
        key = self.flow[i]
        self.current_key = key
        page = self.pages.get(key)
        if page is None:
            cls = self.page_classes[key]
            page = cls(self)
            self.pages[key] = page
        for p in self.pages.values():
            try:
                p.pack_forget()
            except tk.TclError:
                pass
        page.pack(fill="both", expand=True)
        page.set_step("STEP %d / %d   ·   %s" % (i + 1, len(self.flow), PAGE_LABELS[key]))
        self.sidebar.set_items([PAGE_LABELS[k] for k in self.flow], i)
        page.on_enter()
        page.scroll_top()
        self.update_nav()

    def update_nav(self):
        if self.current_key is None:
            return
        page = self.pages.get(self.current_key)
        if page is None:
            return
        is_done = self.current_key == "done"
        can = bool(self.S.preview or page.can_next or is_done)
        text = page.next_text
        if self.S.preview and text.startswith("请"):
            text = "下一步（预览）"
        self.next_btn.configure(state=("normal" if can else "disabled"), text=text)
        self.prev_btn.configure(state=("normal" if self.index > 0 else "disabled"))
        self.hint_label.configure(
            text="预览模式：所有步骤可直接查看，不会读写 SD 卡或刷写相机" if self.S.preview else (page.HINT or ""))

    def next_clicked(self):
        if self.index < 0 or self.index >= len(self.flow):
            return
        key = self.flow[self.index]
        page = self.pages.get(key)
        if page is None:
            return
        if not self.S.preview and not page.can_next and key != "done":
            return
        if key == "start":
            self.build_flow()
            self.go(1)
            return
        if self.index == len(self.flow) - 1:
            if self.S.preview:
                messagebox.showinfo(
                    "预览完成",
                    "预览到这里结束：这是流程的最后一步。\n\n"
                    "可以点左侧任意步骤回看，或关闭窗口退出预览模式。", parent=self)
                return
            self._on_close()
            return
        self.go(self.index + 1)

    def prev_clicked(self):
        if self.index > 0:
            self.go(self.index - 1)

    def switch_to_first_install(self):
        self.S.mode = InstallMode.FIRST_INSTALL
        self.build_flow()
        i = self.flow.index("eeprom") if "eeprom" in self.flow else 0
        self.go(i)

    # ---------------------------------------------------------------- 安装选项 / 预览

    def _preview_luts(self):
        base = route_mod.get().slot_base(self.S.include_luts)
        return [
            {"name": "Kodak 2383.cube", "slot": base, "title": "Kodak 2383",
             "output_path": "/Volumes/LUMIX/LUTS/%d.cube" % base, "sha": "preview", "size": 4096},
            {"name": "Portra400.cube", "slot": base + 1, "title": "Portra400",
             "output_path": "/Volumes/LUMIX/LUTS/%d.cube" % (base + 1), "sha": "preview", "size": 4096},
        ]

    def set_include_luts(self, value):
        value = bool(value)
        if bool(self.S.include_luts) == value:
            return
        self.S.include_luts = value
        self.S.runtime_written = False
        self.S.written.clear()
        self.S.luts.clear()
        self.S.verify_menu = False
        self.S.verify_lut = False
        self.S.verify_hud = False
        if self.S.preview:
            self.S.runtime_written = True
            self.seed_written(self.S.card.root if self.S.card else "/Volumes/LUMIX")
            self.S.luts = self._preview_luts()
            self.S.verify_menu = True
            self.S.verify_lut = True
            self.S.verify_hud = True
        self.update_header_version()

    def seed_written(self, root: str):
        self.S.written.clear()
        spec = route_mod.get()
        files = list(spec.files)
        if self.S.include_luts and spec.luts is not None:
            files.append(spec.luts)
        for f in files:
            self.S.add_written(str(Path(root) / f.name), f.sha, f.name, f.size)

    @staticmethod
    def make_preview_card() -> volumes.VolumeInfo:
        return volumes.VolumeInfo(
            root="/Volumes/LUMIX", label="LUMIX", fs_type="EXFAT", uuid="PREVIEW-CARD",
            total=64 * 1024 * 1024 * 1024, free=30 * 1024 * 1024 * 1024,
            removable=True, device="disk99s1", bus="USB")

    def enter_preview(self):
        self.S.preview = True
        self.S.disclaimer = True
        if self.S.mode == InstallMode.UNSET:
            self.S.mode = InstallMode.UPGRADE
        self.S.card = self.make_preview_card()
        if not self.S.backup_dir:
            self.S.backup_dir = str(fsutil.documents_new() / "卡备份-预览")
        if not self.S.master_dir:
            self.S.master_dir = str(fsutil.documents_new() / "EEPROM母版-预览")
        self.S.backup_done = True
        self.S.backup_skipped = False
        self.S.eeprom_copied = True
        self.S.policy_verified = True
        self.S.policy_emitted = True
        self.S.policy_on_card = True
        self.S.policy_removed = True
        self.S.firmware_copied = True
        self.S.firmware_flashed = True
        self.S.firmware_target_name = consts.boot_name(self.S.japan_model)
        self.S.runtime_written = True
        self.seed_written(self.S.card.root)
        self.S.luts = self._preview_luts()
        self.S.verify_menu = True
        self.S.verify_lut = True
        self.S.verify_hud = True
        self.update_header_version()
        self.build_flow()
        self.go(0)

    def preview_select_mode(self, mode):
        self.S.mode = mode
        self.build_flow()
        self.go(0)

    def preview_select_include_luts(self, value):
        self.set_include_luts(value)
        self.build_flow()
        self.go(0)

    # ---------------------------------------------------------------- 弹窗 / 帮助

    def show_tools(self, initial_tab: int = 0):
        from .dialogs import ToolsDialog
        ToolsDialog(self, initial_tab=initial_tab).show_modal()

    def show_help(self):
        from .helpdialogs import HelpDialog
        HelpDialog(self).show_modal()

    def show_changelog(self):
        from .helpdialogs import ChangelogDialog
        ChangelogDialog(self).show_modal()

    # ---------------------------------------------------------------- 自动更新

    def start_auto_update(self):
        if self._auto_update_started:
            return
        self._auto_update_started = True
        if self.S.preview or not assets.auto_check_enabled():
            return

        def worker():
            msgs: list[str] = []
            try:
                rel = update.check_latest()
                avail, _detail = update.is_update_available(rel)
                if avail:
                    msgs.append(update.download_payload(rel, None))
            except Exception:  # noqa: BLE001
                pass
            if not msgs:
                return
            try:
                self.after(0, lambda: self._auto_update_done(msgs))
            except (RuntimeError, tk.TclError):
                pass

        threading.Thread(target=worker, daemon=True).start()

    def _auto_update_done(self, msgs):
        try:
            if self.winfo_exists():
                self.update_header_version()
                messagebox.showinfo("自动更新完成", "已自动下载并校验最新运行卡载荷。\n\n" + "\n\n".join(msgs),
                                    parent=self)
        except tk.TclError:
            pass

    def _on_close(self):
        try:
            self.destroy()
        except tk.TclError:
            pass


def run_gui(preview: bool = False) -> int:
    try:
        app = AssistantApp(auto_update=True)
    except tk.TclError as ex:
        print("无法打开图形界面：%s" % ex)
        return 1
    if preview:
        app.enter_preview()
    try:
        app.lift()
        app.attributes("-topmost", True)
        app.after(250, lambda: app.attributes("-topmost", False))
    except tk.TclError:
        pass
    app.mainloop()
    return 0
