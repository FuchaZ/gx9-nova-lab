# -*- coding: utf-8 -*-
"""单一固件规格：NOVA GX9 v15.4 移植版（内置 96 槽自定义 LUT）。

SD 卡根始终写入 GX9LDR.BIN + NOVAUI.BIN；
可选写入内置胶卷库 NOVALUTS.BIN（56 款内置；不写入时自定义 LUT 最多 96 个，
写入时 56 内置 + 最多 40 个自定义，自定义槽位 57–96）。

与 gx9-win/src/Core/Route.cs 对齐。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from . import consts

ID = "nova-gx9"
LABEL = "NOVA GX9"
SHORT_NAME = "NOVA"
VERSION = consts.NOVA_VERSION
TAG = consts.EMBEDDED_RELEASE_TAG
PROJECT_URL = consts.PROJECT_URL
UPSTREAM_URL = consts.MAX_PROJECT_URL

LUT_LIMIT = 96
LUT_LIMIT_WITH_BUILTIN = 40
BUILTIN_LUT_COUNT = 56
SLOT_BASE_WITH_BUILTIN = BUILTIN_LUT_COUNT + 1
MAX_SLOT = 96


@dataclass
class RouteFileSpec:
    name: str
    size: int
    sha: str
    desc: str


@dataclass
class RouteSpec:
    id: str = ID
    label: str = LABEL
    short_name: str = SHORT_NAME
    version: str = VERSION
    tag: str = TAG
    project_url: str = PROJECT_URL
    upstream_url: str = UPSTREAM_URL
    summary: str = "NOVA GX9 v15.4 移植版：96 槽自定义 LUT、胶卷预览 + 控制中心、按键绑定、机内 17/9 位 LUT 一键转换、直接读取 .cube；可选内置 56 款胶卷库。"
    files: list[RouteFileSpec] = field(default_factory=list)
    luts: RouteFileSpec | None = None
    lut_limit: int = LUT_LIMIT
    lut_limit_with_builtin: int = LUT_LIMIT_WITH_BUILTIN
    builtin_lut_count: int = BUILTIN_LUT_COUNT
    embedded_payload: bool = True

    def find_file(self, name: str) -> RouteFileSpec | None:
        for f in self.files:
            if f.name.lower() == (name or "").lower():
                return f
        if self.luts is not None and self.luts.name.lower() == (name or "").lower():
            return self.luts
        return None

    def required_files(self) -> list[RouteFileSpec]:
        return list(self.files)

    def required_names(self) -> list[str]:
        return [f.name for f in self.files]

    def effective_lut_limit(self, include_luts: bool) -> int:
        return self.lut_limit_with_builtin if include_luts else self.lut_limit

    def slot_base(self, include_luts: bool) -> int:
        return SLOT_BASE_WITH_BUILTIN if include_luts else 1


MAX_LDR_SHA = consts.LDR_SHA
MAX_LUTS_SHA = consts.LUTS_SHA

_SPEC = RouteSpec(
    files=[
        RouteFileSpec(consts.LDR_NAME, consts.LDR_SIZE, consts.LDR_SHA,
                      "运行引导（v15.4 移植版 + 96 槽自定义 LUT）"),
        RouteFileSpec(consts.UI_NAME, consts.UI_SIZE, consts.UI_SHA,
                      "界面与中文字库（4-bit，519 字形）"),
    ],
    luts=RouteFileSpec(consts.LUTS_NAME, consts.LUTS_SIZE, consts.LUTS_SHA,
                       "内置胶卷 3D LUT 库（56 款，可选）"),
)


def get(route=None) -> RouteSpec:
    return _SPEC


def reset_defaults(route=None) -> None:
    s = _SPEC
    s.version = VERSION
    s.tag = TAG
    s.lut_limit = LUT_LIMIT
    s.lut_limit_with_builtin = LUT_LIMIT_WITH_BUILTIN


def set_effective(version: str = "", tag: str = "", lut_limit: int = 0, route=None) -> None:
    """把实际解析到的运行载荷版本/标签同步给界面与写卡流程。"""
    s = _SPEC
    if version:
        s.version = version
    if tag:
        s.tag = tag
    if lut_limit and lut_limit > 0:
        s.lut_limit = max(LUT_LIMIT, int(lut_limit))


def effective_lut_limit(include_luts: bool) -> int:
    return _SPEC.effective_lut_limit(bool(include_luts))


def describe_hash(sha: str) -> str:
    """把已知 SHA-256 识别成文件名说明；未知返回空串。"""
    if not sha:
        return ""
    low = sha.strip().lower()
    spec = _SPEC
    for f in spec.files:
        if f.sha.lower() == low:
            return "%s 的 %s（%s，%s）" % (spec.label, f.name, f.desc, spec.tag)
    if spec.luts is not None and spec.luts.sha.lower() == low:
        return "%s 的 %s（%s，可选内置胶卷库）" % (spec.label, spec.luts.name, spec.luts.desc)
    try:
        from . import payload
        for f in list(spec.files) + ([spec.luts] if spec.luts is not None else []):
            pi = payload.get_info(f.name)
            if pi and pi.data and pi.sha.lower() == low:
                return "%s 的 %s（%s，%s）" % (spec.label, f.name, f.desc, pi.tag)
    except Exception:  # noqa: BLE001
        pass
    return ""


reset_defaults()
