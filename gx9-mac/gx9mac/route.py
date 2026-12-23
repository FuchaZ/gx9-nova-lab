# -*- coding: utf-8 -*-
"""固件路线：NOVA Lite（本项目分支）或 NOVA Max（上游 xwx-maker/nova）。

两条路线底包/引导固件/EEPROM 步骤相同，只互换卡根运行文件与 LUT 规则。
与 gx9-win/src/Core/Route.cs 对齐。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from . import consts

LITE = "lite"
MAX = "max"
ROUTES = (LITE, MAX)


def normalize_route(route) -> str:
    s = str(route or "").strip().lower()
    return MAX if "max" in s else LITE


@dataclass
class RouteFileSpec:
    name: str
    size: int
    sha: str
    desc: str


@dataclass
class RouteSpec:
    route: str
    id: str
    label: str
    short_name: str
    version: str
    tag: str
    project_url: str
    summary: str
    files: list[RouteFileSpec] = field(default_factory=list)
    lut_limit: int = 64
    embedded_payload: bool = True

    def find_file(self, name: str) -> RouteFileSpec | None:
        for f in self.files:
            if f.name.lower() == (name or "").lower():
                return f
        return None


MAX_TAG = "nova-gx9-v15.4"
MAX_DEFAULT_VERSION = "NOVA GX9 v15.4（xwx-maker/nova 上游版）"
MAX_PROJECT_URL = consts.MAX_PROJECT_URL
MAX_RELEASE_URL = "https://github.com/xwx-maker/nova/releases/tag/nova-gx9-v15.4"

MAX_LDR_SIZE = 148328
MAX_UI_SIZE = 219808
MAX_LUTS_SIZE = 721120
MAX_LDR_SHA = "56b8670f422eddf27c9f322bf298b7a2e85809fe6911912068a4d3d9f612a75f"
MAX_UI_SHA = "c6ecfb51e3cd3cd6ad8e8fb122149ba2cf3f4c58347c1fd7ae6a13dfcd40b5c7"
MAX_LUTS_SHA = "bd14acf9eec5be24b6e6ba1f49c0d7b253ea66fe0b229aa640fe01d9875343a8"


def _build_lite() -> RouteSpec:
    return RouteSpec(
        route=LITE,
        id="nova-lite",
        label="NOVA Lite",
        short_name="Lite",
        version=consts.NOVA_VERSION,
        tag=consts.EMBEDDED_RELEASE_TAG,
        project_url=consts.PROJECT_URL,
        summary="本项目分支：NOVA GX9 移植版 + LUT 浮窗 v2 + 直接 .cube 自定义 LUT；运行文件支持本地/在线更新。",
        files=[
            RouteFileSpec(consts.LDR_NAME, consts.LDR_SIZE, consts.LDR_SHA, "运行引导"),
            RouteFileSpec(consts.UI_NAME, consts.UI_SIZE, consts.UI_SHA, "界面与中文字库（2-bit 大字库 M）"),
        ],
        lut_limit=96,
        embedded_payload=True,
    )


def _build_max() -> RouteSpec:
    return RouteSpec(
        route=MAX,
        id="nova-max",
        label="NOVA Max",
        short_name="Max",
        version=MAX_DEFAULT_VERSION,
        tag=MAX_TAG,
        project_url=MAX_PROJECT_URL,
        summary="上游 nova-gx9：控制中心/双面板/三边手势/构图线，附带 NOVALUTS.BIN；支持本地目录/上游 Release 更新。",
        files=[
            RouteFileSpec(consts.LDR_NAME, MAX_LDR_SIZE, MAX_LDR_SHA, "运行引导"),
            RouteFileSpec(consts.UI_NAME, MAX_UI_SIZE, MAX_UI_SHA, "界面与中文字库（4-bit，含图标包）"),
            RouteFileSpec(consts.LUTS_NAME, MAX_LUTS_SIZE, MAX_LUTS_SHA, "内置胶卷 3D LUT 库"),
        ],
        lut_limit=24,
        embedded_payload=False,
    )


_LITE_SPEC = _build_lite()
_MAX_SPEC = _build_max()


def get(route) -> RouteSpec:
    return _MAX_SPEC if normalize_route(route) == MAX else _LITE_SPEC


def reset_defaults(route=None) -> None:
    """恢复内置默认版本信息（刷新载荷解析前调用）。"""
    routes = ROUTES if route is None else (normalize_route(route),)
    for r in routes:
        s = get(r)
        if r == MAX:
            s.version = MAX_DEFAULT_VERSION
            s.tag = MAX_TAG
            s.lut_limit = 24
        else:
            s.version = consts.NOVA_VERSION
            s.tag = consts.EMBEDDED_RELEASE_TAG
            s.lut_limit = 96


def set_effective(route, version: str = "", tag: str = "", lut_limit: int = 0) -> None:
    """把实际解析到的运行载荷版本/标签/LUT 上限同步给界面与写卡流程。"""
    s = get(route)
    if version:
        s.version = version
    if tag:
        s.tag = tag
    if lut_limit and lut_limit > 0:
        s.lut_limit = int(lut_limit)


def describe_hash(sha: str) -> str:
    """把已知 SHA-256 识别成路线/文件名说明；未知返回空串。"""
    if not sha:
        return ""
    low = sha.strip().lower()
    for spec in (_LITE_SPEC, _MAX_SPEC):
        for f in spec.files:
            if f.sha.lower() == low:
                return "%s 的 %s（%s，%s）" % (spec.label, f.name, f.desc, spec.tag)
    try:
        from . import payload
        for r in ROUTES:
            spec = get(r)
            for f in spec.files:
                pi = payload.get_info(r, f.name)
                if pi and pi.data and pi.sha.lower() == low:
                    return "%s 的 %s（%s，%s）" % (spec.label, f.name, f.desc, pi.tag)
    except Exception:  # noqa: BLE001
        pass
    return ""


def max_download_url(file_name: str) -> str:
    return "https://github.com/xwx-maker/nova/releases/download/%s/%s" % (MAX_TAG, file_name)


reset_defaults()
