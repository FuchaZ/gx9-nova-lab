# -*- coding: utf-8 -*-
"""资产锚点表与 SHA-256 校验（只记录哈希，不随工具分发二进制）。

锚点来源（2026-12-15）：
  * 仓库 ``README.md`` §文件清单、``docs/status.md``、``docs/analysis/nova-gx9.md`` §3.1
  * ``docs/analysis/lut-float-nova-gx9.md`` §7.7（统一 S5L 模型构建 113,372 B / 0989925c…）
  * 引导/官方固件的完整 SHA-256 取自仓库本地文件实测（见 docs/operations/ 与 README）。

规则：
  * ``GX9LDR.BIN`` 允许表内任一已知构建；不在表内的构建默认拒绝写卡，需显式 ``allow_unknown_runtime``
    并展示实际 SHA-256 二次确认；
  * ``NOVAUI.BIN`` 必须命中锚点；
  * ``GX9__V15.bin`` 只接受引导固件锚点（e74d9bc9…）或官方固件锚点（c08354c9…），用途不同。
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Optional

__all__ = [
    "Anchor",
    "AssetCatalog",
    "AssetCheck",
    "DEFAULT_CATALOG",
    "BOOT_GUIDE_FW",
    "OFFICIAL_FW",
    "UNIFIED_LDR_ANCHOR",
    "sha256_file",
    "check_file",
    "check_set",
    "anchors_for",
    "find_anchor",
]

CANONICAL_KEYS = ("GX9LDR.BIN", "NOVAUI.BIN", "NOVALUTS.BIN", "GX9__V15.bin", "gx9_setpolicy.py")


@dataclass(frozen=True)
class Anchor:
    key: str                 # 规范文件名（卡根名或脚本名）
    sha256: str              # 完整 64 位十六进制（小写）
    size: int                # 字节
    label: str
    kind: str = "runtime"    # runtime | ui | luts | boot | official | policy
    verified_hw: bool = False
    requires_novaluts: bool = True
    note: str = ""


@dataclass(frozen=True)
class AssetCatalog:
    anchors: tuple[Anchor, ...]

    def anchors_for(self, key: str) -> tuple[Anchor, ...]:
        k = key.lower()
        return tuple(a for a in self.anchors if a.key.lower() == k)

    def find(self, key: str, size: int, digest: str) -> Optional[Anchor]:
        d = digest.lower()
        for a in self.anchors_for(key):
            if a.size == size and a.sha256.lower() == d:
                return a
        return None

    def by_sha(self, digest: str) -> Optional[Anchor]:
        d = digest.lower()
        for a in self.anchors:
            if a.sha256.lower() == d:
                return a
        return None


RUNTIME_ANCHORS: tuple[Anchor, ...] = (
    Anchor(
        key="GX9LDR.BIN",
        sha256="355bb137cf51589a68ec117d344a132dc36b2bb1b8147436dadae279d38f2a45",
        size=109884,
        label="v14.1 基座移植构建（355bb137…，feat/custom-lut-only，真机验证通过 2026-12-16）",
        kind="runtime",
        verified_hw=True,
        requires_novaluts=False,
        note="合并上游 nova-gx9-v14.1（720×52 DISP 预览条 / 极简 HUD / M 档测光 / 闪光灯与测光图标 / "
             "水平仪 RAM 补丁 / Q.MENU 识别；上游 Fn1 首页全屏预览按真机反馈不移植），保留 LUT 浮窗 v2、纯自定义 SD LUT、浮窗/HUD 2-bit+UTF-8 与"
             "水印中文回退；__image=0x04758000..0x04772d3c，__bss=0x04772d3c..0x047d9b44"
             "（距 0x047df000 余 21,692 B）。host 测试全部通过，真机验证通过 2026-12-16（用户：没问题）。",
    ),
    Anchor(
        key="GX9LDR.BIN",
        sha256="c55b8ddddd818b2f3c76a21e5336bb358c28ebf5f9655ee42515703ad2f6cbcd",
        size=106592,
        label="纯自定义 LUT + 浮窗/HUD 字体修复 + 水印中文回退构建（c55b8ddd…，feat/custom-lut-only，真机验证通过 2026-12-16）",
        kind="runtime",
        verified_hw=True,
        requires_novaluts=False,
        note="在 985690ae… 之上给 gx9_post.c 水印文字加 UTF-8 解码与 f0/f1 中文回退（Futura ASCII 路径不变，"
             "混排中文 LUT 名可正常显示）；配合 NOVAUI_M 601 汉字（fbc83da5…）。"
             "__bss_end=0x047dc708（距 0x047df000 余 10,488 B）。"
             "真机验证通过 2026-12-16（用户：测试通过；水印中文 LUT 名、浮窗与菜单正常）。",
    ),
    Anchor(
        key="GX9LDR.BIN",
        sha256="985690ae27bf4546babb3e89494f17abd5cba535c0859610ef4973fdd5bb2248",
        size=106256,
        label="纯自定义 LUT + 浮窗/HUD 2-bit 字库与 UTF-8 修复构建（985690ae…，feat/custom-lut-only，真机验证通过 2026-12-16）",
        kind="runtime",
        verified_hw=True,
        requires_novaluts=False,
        note="在 b8af53c4… 之上修复 gx9_float.c（浮窗文本支持 2-bit 字形 flags 与 UTF-8 解码）和 gx9_hud.c"
             "（同 2-bit/UTF-8；非 ASCII 片名改用 f0 按行高缩放）；配合 NOVAUI_M.BIN（MiSans 597 汉字）。"
             "旧 b8af53c4 在 2-bit 字库下浮窗文字碎裂且中文 LUT 名空白。",
    ),
    Anchor(
        key="GX9LDR.BIN",
        sha256="b8af53c414840fe10f7188165b772b36e76b7b661d5c15b9babb31e1ec192b2c",
        size=105108,
        label="纯自定义 LUT 模型构建（b8af53c4…，自维护分支 feat/custom-lut-only，未上机）",
        kind="runtime",
        verified_hw=False,
        requires_novaluts=False,
        note="NOVA GX9 v12.0 + LUT 浮窗 v2 + 纯自定义 SD LUT：A:\\LUTS\\1..64.S5L/.cube 全部为自定义 LUT，"
             "无内置 56 款/7 分类；不需要 NOVALUTS.BIN / GX9LUTS.BIN。旧 CFG 升级仅保留 prefs/wm。",
    ),
    Anchor(
        key="GX9LDR.BIN",
        sha256="1c1fb91e96f6589a3238755a425dfd054aa41f35eb98621ba63625ce8b048d5b",
        size=113404,
        label="统一 S5L LUT 模型构建（1c1fb91e…，17³ 大块读取修复；已写卡待上机）",
        kind="runtime",
        verified_hw=False,
        requires_novaluts=False,
        note="NOVA GX9 + LUT 浮窗 v2 + 统一 SD 卡 S5L（A:\\LUTS\\1..64.S5L）；自带 56 条以 S5L 放卡，"
             "NOVALUTS.BIN 仅作回退、可省略。修复旧 S5L 逐行小读触发看门狗导致浮窗自隐藏的问题",
    ),
    Anchor(
        key="GX9LDR.BIN",
        sha256="0989925cc38fd0a49a804d6e03707c51fa7f9c52ffe009cc57ceb8ccb239d261",
        size=113372,
        label="统一 S5L LUT 模型初版构建（0989925c…，首测浮窗切表自隐藏，已被 1c1fb91e 取代）",
        kind="runtime",
        verified_hw=False,
        requires_novaluts=False,
        note="统一 SD 卡 S5L 初版；如非特意保留请改用 1c1fb91e…（17³ 大块读取修复）。",
    ),
    Anchor(
        key="GX9LDR.BIN",
        sha256="8448c9ae5fbaaa18958f1adc3b53d6cf4e6e8ace93f5620df5c33bdadd693060",
        size=112176,
        label="LUT 浮窗 v2（8448c9ae…，真机验证通过）",
        kind="runtime",
        verified_hw=True,
        requires_novaluts=True,
        note="需要卡根 NOVALUTS.BIN；自定义 LUT 只读 .CUB/.cube",
    ),
    Anchor(
        key="GX9LDR.BIN",
        sha256="0092f0b0282bbe1996c80d94b70fd7e86a0fa000e77bf57305b21ad59ec6bd53",
        size=113356,
        label="LUT 浮窗 v2 + S5L 自定义 LUT（0092f0b0…，旧 16 槽离线构建，未上机）",
        kind="runtime",
        verified_hw=False,
        requires_novaluts=True,
        note="需要卡根 NOVALUTS.BIN；A:\\LUTS\\1..16.S5L 自定义槽",
    ),
    Anchor(
        key="GX9LDR.BIN",
        sha256="e3e71b60755095c5ef973d3c1f7265957f01b108436d02e90b148ecd9393b5fb",
        size=105868,
        label="NOVA GX9 v12.0 基础版（e3e71b60…）",
        kind="runtime",
        verified_hw=False,
        requires_novaluts=True,
        note="需要卡根 NOVALUTS.BIN；无 LUT 浮窗",
    ),
)

UI_ANCHORS: tuple[Anchor, ...] = (
    Anchor(
        key="NOVAUI.BIN",
        sha256="fbc83da59640c3ea04a3b99011102b31090c277ae18793c301a2a39fe6277427",
        size=254326,
        label="NOVAUI 精简版 M（MiSans 中文字库扩充，fbc83da5…；C + 全部汉字改 MiSans-Medium + 324 常用字共 601 汉字；真机验证通过 2026-12-16）",
        kind="ui",
        verified_hw=True,
        note="基于 C（6b6ae414…）用新版 rebuild_novaui_misans.py（--lut-dir + --update-extra-file）重建："
             "f0/f1/f2 全部汉字换 MiSans-Medium（3 套各 601 汉字），ASCII 与 13 个符号不变；"
             "新增 320 常用字补入本地 LUT 标题缺字 丽塔宝炮（+4），自检 PASS，"
             "配合水印中文回退固件 c55b8ddd…（ASCII 路径不变）。"
             "真机验证通过 2026-12-16（用户：测试通过）。",
    ),
    Anchor(
        key="NOVAUI.BIN",
        sha256="c0cd1728ea083137044ced63075be521732214fa564fc4ddf40c9a4a051dc89e",
        size=252979,
        label="NOVAUI 精简版 M（MiSans 中文字库，c0cd1728…；C + 全部汉字改 MiSans-Medium + 320 常用字共 597 汉字；真机验证通过 2026-12-16）",
        kind="ui",
        verified_hw=True,
        note="基于 C（6b6ae414…）重建：f0/f1/f2 全部汉字换 MiSans-Medium（3 套各 597 汉字），ASCII 与 13 个符号不变；"
             "新增 320 常用字（含 理/负）；sim_ui 与 2026-12-16 真机验证通过（浮窗与菜单中文显示正常），"
             "余量 70,605 B（NOVAUI_MAX_SZ 323,584）；已被 601 汉字版 fbc83da5… 取代（保留回退）。",
    ),
    Anchor(
        key="NOVAUI.BIN",
        sha256="6b6ae4149633706681987ae6697e17cd16f44bc750451806a50c2af6d2c58e23",
        size=137190,
        label="NOVAUI 精简版 C（6b6ae414…，A/B/C 三级中间版：去 12 罐 + 2-bit 字体 + 裁未用字形；保留回退）",
        kind="ui",
        note="从 209808f1… 重打包：A 去 12 胶卷罐（268,448 B）→ B 字体 4→2-bit（162,125 B）→ C 裁未用字形（137,190 B）；sim_ui 渲染验证通过",
    ),
    Anchor(
        key="NOVAUI.BIN",
        sha256="209808f15dab64291e34d51b4118f3987b35646f75873556fa4a70497a7849eb",
        size=321924,
        label="NOVA GX9 UI 资源（209808f1…，原版 13 罐 + 4-bit 字体）",
        kind="ui",
    ),
)

LUTS_ANCHORS: tuple[Anchor, ...] = (
    Anchor(
        key="NOVALUTS.BIN",
        sha256="bd14acf9eec5be24b6e6ba1f49c0d7b253ea66fe0b229aa640fe01d9875343a8",
        size=721120,
        label="内置 326 款 LUT 库（bd14acf9…）",
        kind="luts",
        note="统一 S5L 模型下仅作回退（可省略）；旧构建需要",
    ),
)

BOOT_ANCHORS: tuple[Anchor, ...] = (
    Anchor(
        key="GX9__V15.bin",
        sha256="e74d9bc906cd3903207fbefec05dc2f759d2cf3f8c65ae8a55c831ad836cc918",
        size=102538240,
        label="修改版持久化引导固件 GX9__V15.bin（Ver 1.6 / 0x0160）",
        kind="boot",
        note="来自 hoangphi01/novax9 v0.1.0 release（同 hash）；用户自备，仓库不随附",
    ),
)

OFFICIAL_ANCHORS: tuple[Anchor, ...] = (
    Anchor(
        key="GX9__V15.bin",
        sha256="c08354c91d083d74b274c4884ab4f06d3f72e47ea289ea80c9685f2292f5b801",
        size=102538240,
        label="松下官方固件 v1.5（c08354c9…）",
        kind="official",
        note="彻底回滚原厂时使用（见 docs/operations/recovery.md）；用户自备",
    ),
)

POLICY_ANCHORS: tuple[Anchor, ...] = (
    Anchor(
        key="gx9_setpolicy.py",
        sha256="0b182759bd1b56296fb77695715e70f9758ee7815784e357d936162028ed7f72",
        size=15743,
        label="novax9 v0.1.0 release 版 gx9_setpolicy.py（0b182759…）",
        kind="policy",
        note="仅记录已知参考哈希；用户自备的其他版本会显示实际 SHA-256",
    ),
)

BOOT_GUIDE_FW = BOOT_ANCHORS[0]
OFFICIAL_FW = OFFICIAL_ANCHORS[0]
UNIFIED_LDR_ANCHOR = RUNTIME_ANCHORS[0]

DEFAULT_CATALOG = AssetCatalog(
    anchors=RUNTIME_ANCHORS + UI_ANCHORS + LUTS_ANCHORS + BOOT_ANCHORS + OFFICIAL_ANCHORS + POLICY_ANCHORS
)


def anchors_for(key: str, catalog: AssetCatalog = DEFAULT_CATALOG) -> tuple[Anchor, ...]:
    return catalog.anchors_for(key)


def find_anchor(key: str, size: int, digest: str, catalog: AssetCatalog = DEFAULT_CATALOG) -> Optional[Anchor]:
    return catalog.find(key, size, digest)


def sha256_file(path: Path, chunk_size: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            chunk = fh.read(chunk_size)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


@dataclass
class AssetCheck:
    key: str
    path: Optional[Path]
    exists: bool = False
    size: Optional[int] = None
    sha256: Optional[str] = None
    status: str = "not_checked"   # ok | unknown | missing | unreadable | not_checked
    anchor: Optional[Anchor] = None
    message: str = ""

    @property
    def ok(self) -> bool:
        return self.status == "ok"

    @property
    def short_sha(self) -> str:
        return f"{self.sha256[:16]}…" if self.sha256 else "—"

    def to_dict(self) -> dict:
        return {
            "key": self.key,
            "path": str(self.path) if self.path else None,
            "exists": self.exists,
            "size": self.size,
            "sha256": self.sha256,
            "status": self.status,
            "label": self.anchor.label if self.anchor else None,
            "kind": self.anchor.kind if self.anchor else None,
            "requires_novaluts": self.anchor.requires_novaluts if self.anchor else None,
            "message": self.message,
        }


def check_file(key: str, path: Optional[Path], catalog: AssetCatalog = DEFAULT_CATALOG) -> AssetCheck:
    """校验一个资产文件。

    ``key`` 是规范文件名（见 ``CANONICAL_KEYS``）。文件存在且命中锚点 -> ``ok``；
    存在但不在锚点表 -> ``unknown``（仍带实际大小/哈希，由调用方决定是否允许）；
    缺失 -> ``missing``；读取失败 -> ``unreadable``。
    """
    p = Path(path) if path else None
    if p is None:
        return AssetCheck(key=key, path=None, status="missing", message="未提供文件")
    try:
        if not p.exists():
            return AssetCheck(key=key, path=p, exists=False, status="missing", message="文件不存在")
        if not p.is_file():
            return AssetCheck(key=key, path=p, exists=True, status="unreadable", message="不是普通文件")
        size = p.stat().st_size
        digest = sha256_file(p)
    except OSError as exc:
        return AssetCheck(key=key, path=p, exists=True, status="unreadable", message=f"读取失败：{exc}")
    anchor = catalog.find(key, size, digest)
    if anchor is not None:
        return AssetCheck(key=key, path=p, exists=True, size=size, sha256=digest, status="ok",
                          anchor=anchor, message=anchor.label)
    return AssetCheck(
        key=key, path=p, exists=True, size=size, sha256=digest, status="unknown",
        message=f"不是已知版本（实际 {size} B，SHA-256 {digest[:16]}…）",
    )


def check_set(paths: dict[str, Optional[Path]], catalog: AssetCatalog = DEFAULT_CATALOG) -> dict[str, AssetCheck]:
    """批量校验。``paths`` 的键是规范文件名。"""
    return {k: check_file(k, v, catalog) for k, v in paths.items()}
