#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GX9 (DC-GX9 / DC-GX7MK3) 高码率 + 容器格式探测

用法（先让电脑/手机连上相机热点 GX9-xxxx）：

    两种跑法，二选一：
      A. 电脑直连相机热点 → 直接 python gx9_probe.py
      B. 手机连热点 + adb → 本脚本要跑在电脑上，此时用
         adb shell "curl ..." 手工发同样的请求（见文档 4.1.5）

    python gx9_probe.py                 # 只读：侦察菜单表 + 当前状态
    python gx9_probe.py --apply mp4     # 切常规 MP4（1080p 只有 28Mbps）
    python gx9_probe.py --apply mp4ed   # ✅ 已验证：MP4 + 1080p + 100Mbps
    python gx9_probe.py --apply sample  # 录 10 秒便于 ffprobe 核验
    python gx9_probe.py --restore       # 恢复机身自带 28Mbps

2026-12-05 实测结论（勿改）：
  · videoformat=mp4ed → 自动得到 mp4ed_50p_100mbps（MP4 + 1080p + 100Mbps）
  · 档位名里的 50p 不可信：ffprobe 实测实际输出 60000/1001 = 59.94fps
  · 位深 8bit（yuv420p），10bit 档位全部 enable=no 且下发被拒
  · mp4ed 下机身「录制质量」右侧档位列表会空白（只有当前项 enable=yes），不影响录制

设计原则（踩坑换来的，别改）：
  1. 每条请求间隔 >= 3 秒，快了相机彻底不响应
  2. 握手返回 ok_under_research_no_msg 是中间态，必须 getstate 拿到 ok 才算就绪
  3. ok 不代表生效，永远读回验证
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

CAM = "http://192.168.54.1/cam.cgi"
UUID = "4D454930-0100-1000-8001-020000025AD6"
DEVNAME = "iPhone"
GAP = 3.5          # 请求间隔（秒）
OUT = Path(__file__).resolve().parents[3] / "out"

ITEM_RE = re.compile(r"<item\b([^>]*)>", re.S)
ATTR_RE = re.compile(r'([\w:-]+)="([^"]*)"')


def log(*a):
    print(*a, flush=True)


def req(params: dict, timeout: int = 30) -> str:
    url = CAM + "?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def ping() -> bool:
    try:
        req({"mode": "getstate"}, timeout=6)
        return True
    except Exception:
        return False


def handshake() -> bool:
    """握手直到 getstate 返回 <result>ok</result>"""
    for i in range(1, 11):
        try:
            h = req({"mode": "accctrl", "type": "req_acc",
                     "value": UUID, "value2": DEVNAME})
        except Exception as e:
            log(f"    [{i}] 请求失败: {e}")
            time.sleep(GAP)
            continue
        log(f"    [{i}] {h.strip()[:90]}")
        if "err_user_refused" in h:
            log("  ✗ 相机拒绝了连接请求 —— 去相机屏幕按『是』")
            return False
        if h.startswith("ok"):
            time.sleep(GAP)
            try:
                s = req({"mode": "getstate"})
                if "<result>ok</result>" in s:
                    log("  ✓ 会话就绪")
                    return True
            except Exception:
                pass
            log("    握手 ok 但 getstate 未就绪，继续等")
        time.sleep(GAP)
    return False


def parse_menu(xml: str) -> dict:
    """从 allmenu 里提取每个 cmd_type 的合法 cmd_value 列表"""
    out: dict[str, list[str]] = {}
    for m in ITEM_RE.finditer(xml):
        attrs = dict(ATTR_RE.findall(m.group(1)))
        t, v = attrs.get("cmd_type"), attrs.get("cmd_value")
        if t and v:
            out.setdefault(t, [])
            if v not in out[t]:
                out[t].append(v)
    return out


def getsetting(name: str) -> str | None:
    try:
        s = req({"mode": "getsetting", "type": name})
    except Exception as e:
        return f"<请求失败 {e}>"
    m = re.search(rf'{name}="([^"]*)"', s)
    if m:
        return m.group(1)
    if "err_critical" in s:
        return "<err_critical: 无此项>"
    return s.strip()[:60]


def setsetting(name: str, value: str) -> str:
    try:
        s = req({"mode": "setsetting", "type": name, "value": value})
    except Exception as e:
        return f"<请求失败 {e}>"
    return s.strip()[:80]


def camcmd(value: str) -> str:
    """下发 camcmd（recmode / playmode / video_recstart / video_recstop）"""
    try:
        s = req({"mode": "camcmd", "value": value})
    except Exception as e:
        return f"<请求失败 {e}>"
    m = re.search(r"<result>([^<]*)</result>", s)
    return m.group(1) if m else s.strip()[:60]


def dump_menu() -> dict:
    """抓 allmenu，落盘，并返回解析结果"""
    log("==> 读取完整菜单定义 (getinfo&type=allmenu) ...")
    try:
        xml = req({"mode": "getinfo", "type": "allmenu"}, timeout=120)
    except Exception as e:
        log(f"  ⚠ allmenu 读取失败: {e}")
        return {}
    OUT.mkdir(exist_ok=True)
    path = OUT / "gx9_allmenu.xml"
    path.write_text(xml, encoding="utf-8")
    log(f"  已保存 {path} ({len(xml)} 字节)")
    return parse_menu(xml)


def is_4k(v: str) -> bool:
    """档位 ID 里的 4K 标记。GX9 未实测 ID 写法，宁可宽松一点判断。"""
    return "_4k" in v.lower()


def show_values(menu: dict) -> None:
    for key in ("videoquality", "videoformat", "videoquality_filter"):
        vals = menu.get(key) or []
        log(f"\n  [{key}] 共 {len(vals)} 个合法值")
        for v in vals:
            log(f"      {v}")

    # 原厂 MP4 4K 本来就是 100Mbps，所以这一组必定非空；
    # 真正要判的是 MP4 下 1080p 有没有高码率档位（见文档 3.1）。
    vq = menu.get("videoquality") or []
    hi = [v for v in vq if v.startswith("mp4") and "100mbps" in v]
    log(f"\n  [MP4 100Mbps 候选] 共 {len(hi)} 个（4K 原厂即有，1080p 才是未知项）")
    for v in hi:
        log(f"      {v}    <- {'4K' if is_4k(v) else '非4K(1080p?)'}")


def apply_plan(mode: str, menu: dict) -> None:
    mate = "mov_50p_100mbps"

    if mode == "mp4":
        # 原厂 MP4 4K 就是 100Mbps，所以候选里大概率包含 _4k。
        # 用户不在意 50p/60p，所以这里只按「分辨率」筛：优先 1080p，
        # 退而求其次才用 4K（4K 是原厂固有档位，不是本次目标）。
        vq = menu.get("videoquality") or []
        all100 = [v for v in vq if v.startswith("mp4") and "100mbps" in v]
        hd100 = [v for v in all100 if not is_4k(v)]
        target = (hd100 or all100 or [None])[0]

        log("\n==> 步骤 1: 切视频格式为 MP4")
        log(f"    videoformat <- mp4  结果: {setsetting('videoformat', 'mp4')}")
        time.sleep(GAP)
        log(f"    读回 videoformat = {getsetting('videoformat')}")

        if not target:
            log("\n==> 步骤 2: 菜单里没有 mp4_*_100mbps 档位，中止")
            return
        time.sleep(GAP)
        kind = "4K 100Mbps（原厂固有，非本次目标）" if is_4k(target) else "1080p 高码率"
        log(f"\n==> 步骤 2: 下发 MP4 档位 {target}  [{kind}]")
        log(f"    videoquality <- {target}  结果: {setsetting('videoquality', target)}")
        time.sleep(GAP)
        log(f"    读回 videoquality = {getsetting('videoquality')}")
        if all100 and not hd100:
            log("    提示：MP4 100Mbps 只有 4K 档位，1080p 高码率需走 mp4ed 或不可得")

    elif mode == "mp4ed":
        # 2026-12-05 实测结论：只设 videoformat=mp4ed 就够了，
        # 相机会自己把 videoquality 变成 mp4ed_50p_100mbps。
        # 千万不要再往下发 mov_* —— 那会把 videoformat 踢回 mov。
        log("\n==> 步骤 1: 切 '可编辑格式' (mp4ed) —— 这是唯一验证可行的路径")
        log(f"    videoformat <- mp4ed  结果: {setsetting('videoformat', 'mp4ed')}")
        time.sleep(GAP)
        fmt = getsetting("videoformat")
        vq = getsetting("videoquality")
        log(f"    读回 videoformat  = {fmt}")
        time.sleep(GAP)
        log(f"    读回 videoquality = {vq}")

        if fmt != "mp4ed":
            log("  ✗ mp4ed 没生效，中止")
            return
        if vq and "mp4ed_50p_100mbps" not in vq:
            log(f"  ⚠ 档位不是预期的 mp4ed_50p_100mbps，实为 {vq}，请复核")
        else:
            log("  ✓ 已进入 MP4 + 1080p + 100Mbps 形态")
            log("    注意：档位名里的 50p 不可信，实际输出 59.94fps（见文档 3.1）")

        if not camcmd("recmode"):
            log("  ⚠ 切拍摄模式失败")
        time.sleep(GAP)

    elif mode == "sample":
        # 录一小段并提示去核验落盘文件
        if not camcmd("recmode"):
            log("  ⚠ 切拍摄模式失败")
        time.sleep(GAP)
        log("\n==> 录 10 秒 ...")
        log(f"    video_recstart: {camcmd('video_recstart')}")
        time.sleep(10)
        log(f"    video_recstop : {camcmd('video_recstop')}")
        time.sleep(GAP)
        log("  下一步：拔卡插读卡器，对该文件跑 ffprobe 核对")
        log("    ffprobe -v error -select_streams v:0 -show_entries "
            "stream=codec_name,width,height,pix_fmt,r_frame_rate,avg_frame_rate,bit_rate "
            "-show_entries format=format_name,bit_rate -of default=noprint_wrappers=1 <file>")

    elif mode == "restore":
        log("\n==> 恢复机身自带 50p 28Mbps（MOV 档位，格式必须同步设为 mov）")
        log(f"    videoformat <- mov  结果: {setsetting('videoformat', 'mov')}")
        time.sleep(GAP)
        log(f"    videoquality <- mov_50p_28mbps  结果: {setsetting('videoquality', 'mov_50p_28mbps')}")
        time.sleep(GAP)
        log(f"    读回 videoformat  = {getsetting('videoformat')}")
        time.sleep(GAP)
        log(f"    读回 videoquality = {getsetting('videoquality')}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--apply", choices=["mp4", "mp4ed", "sample", "restore"],
                    help="执行写操作；不给则只读")
    args = ap.parse_args()

    log("==> 检查相机连通性 ...")
    if not ping():
        log("  ✗ 连不上 192.168.54.1")
        log("    1) 相机开机且停在『遥控拍摄 / Control With Smartphone』")
        log("    2) 电脑/手机已连相机热点（开放网络，无密码）")
        log("    3) 关掉系统『自动切换网络』，否则 20 秒后被抢回去")
        return 1
    log("  ✓ 网关可达")

    log("\n==> 握手 ...")
    if not handshake():
        log("  ✗ 握手失败。关机重开，等 10 秒再试。")
        return 1

    log("\n==> 当前状态")
    # photostyle 不是合法设置项名（err_critical）；Photo Style 用 colormode
    for k in ("videoformat", "videoquality", "colormode"):
        log(f"    {k:<14}= {getsetting(k)}")
        time.sleep(GAP)

    menu = dump_menu()

    if menu:
        show_values(menu)
    else:
        log("\n  ⚠ 拿不到菜单表，只能盲试")

    if args.apply:
        apply_plan(args.apply, menu)
        log("\n==> 收尾：读回确认")
        time.sleep(GAP)
        log(f"    videoformat  = {getsetting('videoformat')}")
        time.sleep(GAP)
        log(f"    videoquality = {getsetting('videoquality')}")
        log("\n  下一步：录 5 秒，检查文件扩展名和码率（ffprobe 或属性）")
    else:
        log("\n  只读完成，未做任何修改。加 --apply mp4 才会写。")

    return 0


if __name__ == "__main__":
    sys.exit(main())
