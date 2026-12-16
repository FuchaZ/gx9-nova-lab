# -*- coding: utf-8 -*-
"""Windows service 模式 USB（04DA:2370）驱动状态检测与 Zadig 安装编排。

边界（务必注意）：
  * 本模块**只做** PnP 只读查询（PowerShell ``Get-PnpDevice``）与启动本地 Zadig；
    不向相机发送任何 USB 命令、不写相机 RAM/EEPROM、不猜造任何 S5 地址或 opcode。
  * 主流程（升级/首次安装/刷固件）**不需要** USB 驱动；只有仓库 ``usb/`` 的 service mode
    只读核对工具需要 ``04DA:2370`` + WinUSB。
  * 不把 Zadig 二进制纳入仓库（``tools/zadig/`` 已被 .gitignore 排除）。本地来源优先级：
    显式路径 → 环境变量 ``GX9TOOL_ZADIG`` → 项目 ``tools/zadig/zadig.exe`` → 用户缓存
    ``%LOCALAPPDATA%\\gx9tool\\drivers\\zadig.exe``；启动前必须展示路径与 SHA-256 并取得确认。
  * 可选下载：只接受 https 来源 + 调用方提供的 SHA-256（或 ``zadig_sources.json`` 清单），
    校验通过才写入用户缓存；不内置任何未核实的下载地址/哈希，不静默安装未知驱动。
  * 启动 Zadig 后由用户在 Zadig 窗口里选 ``04DA:2370`` → ``WinUSB`` → 安装；工具轮询 PnP
    状态直到变为 ``ready`` 或超时。Zadig 是否有可靠命令行开关未在本项目文档中确认，故不猜用。
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import subprocess
import sys
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

from .errors import ConfirmationError, Gx9ToolError, SafetyError
from .logutil import NullLogger, default_data_dir, redact

__all__ = [
    "VID",
    "SERVICE_PID",
    "NORMAL_PID",
    "DriverStatus",
    "ZadigCandidate",
    "DriverInstallResult",
    "parse_pnp_json",
    "classify_devices",
    "detect_usb_driver",
    "find_zadig",
    "find_service_inf",
    "load_zadig_manifest",
    "download_zadig",
    "driver_steps",
    "install_driver_via_zadig",
    "format_driver_status",
]

VID = 0x04DA
SERVICE_PID = 0x2370
NORMAL_PID = 0x2372
_MATCH_TOKEN = "VID_04DA&PID_2370"

# 只读 PowerShell：枚举当前在线的 04DA:2370，读取 Status/ProblemCode/Service。
# 不返回 InstanceId（不含序列号/端口路径），不写任何东西。
_PS_SCRIPT = "\n".join([
    "$ErrorActionPreference = 'SilentlyContinue'",
    "try { [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false } catch {}",
    "$d = @(Get-PnpDevice -PresentOnly | Where-Object { $_.InstanceId -match 'VID_04DA&PID_2370' })",
    "if ($d.Count -eq 0) { Write-Output '[]'; exit 0 }",
    "$out = foreach ($x in $d) {",
    "  $pc = $null; $svc = ''",
    "  try { $pc = (Get-PnpDeviceProperty -InstanceId $x.InstanceId -KeyName 'DEVPKEY_Device_ProblemCode' -ErrorAction SilentlyContinue).Data } catch {}",
    "  try { $svc = [string](Get-PnpDeviceProperty -InstanceId $x.InstanceId -KeyName 'DEVPKEY_Device_Service' -ErrorAction SilentlyContinue).Data } catch {}",
    "  [pscustomobject]@{ Status = [string]$x.Status; Class = [string]$x.Class; FriendlyName = [string]$x.FriendlyName; ProblemCode = $pc; Service = $svc }",
    "}",
    "ConvertTo-Json -InputObject @($out) -Compress",
])


@dataclass
class DriverStatus:
    code: str                  # unsupported|absent|multiple|ready|missing_driver|other_driver|device_error|unknown
    headline: str
    detail: str = ""
    device_count: int = 0
    service: str = ""
    problem_code: Optional[int] = None
    hints: list[str] = field(default_factory=list)
    can_install: bool = False

    @property
    def is_ready(self) -> bool:
        return self.code == "ready"

    def to_dict(self) -> dict:
        return {
            "code": self.code, "headline": self.headline, "detail": self.detail,
            "device_count": self.device_count, "service": self.service,
            "problem_code": self.problem_code, "hints": list(self.hints),
            "can_install": self.can_install,
        }


@dataclass
class ZadigCandidate:
    path: Path
    source: str
    size: int
    sha256: str

    def to_dict(self) -> dict:
        return {"path": str(self.path), "source": self.source, "size": self.size, "sha256": self.sha256}


@dataclass
class DriverInstallResult:
    ok: bool
    code: str
    message: str
    status: Optional[DriverStatus] = None
    launched: bool = False
    zadig_sha256: str = ""
    waited_seconds: float = 0.0

    def to_dict(self) -> dict:
        return {
            "ok": self.ok, "code": self.code, "message": self.message,
            "status": self.status.to_dict() if self.status else None,
            "launched": self.launched, "zadig_sha256": self.zadig_sha256,
            "waited_seconds": self.waited_seconds,
        }


# --------------------------------------------------------------------------- PnP 检测


def _default_runner(cmd: list[str], timeout: int) -> tuple[int, str, str]:
    proc = subprocess.run(cmd, capture_output=True, timeout=timeout)
    return (proc.returncode,
            (proc.stdout or b"").decode("utf-8", errors="replace"),
            (proc.stderr or b"").decode("utf-8", errors="replace"))


def _powershell_exe() -> str:
    env = os.environ.get("GX9TOOL_POWERSHELL", "").strip()
    if env:
        return env
    return "powershell.exe"


def parse_pnp_json(text: str) -> list[dict]:
    """解析 PowerShell ``ConvertTo-Json`` 输出（空/单对象/数组）。只保留白名单字段。"""
    s = (text or "").strip()
    if not s:
        return []
    data = json.loads(s)
    if isinstance(data, dict):
        items = [data]
    elif isinstance(data, list):
        items = [x for x in data if isinstance(x, dict)]
    else:
        raise ValueError("pnp json 不是对象或数组")
    out: list[dict] = []
    for d in items:
        out.append({
            "Status": str(d.get("Status") or ""),
            "Class": str(d.get("Class") or ""),
            "FriendlyName": str(d.get("FriendlyName") or "")[:80],
            "ProblemCode": d.get("ProblemCode"),
            "Service": str(d.get("Service") or ""),
        })
    return out


def _to_int_or_none(v) -> Optional[int]:
    if v is None or isinstance(v, bool):
        return None
    try:
        return int(str(v).strip())
    except (TypeError, ValueError):
        return None


def classify_devices(devices: list[dict]) -> DriverStatus:
    """把设备列表归为 8 类状态之一（人话文案 + 可操作下一步）。"""
    n = len(devices)
    if n == 0:
        return DriverStatus(
            code="absent", headline="没有检测到相机（04DA:2370）",
            detail="电脑上没有发现处于 service mode 的相机。", device_count=0,
            hints=[
                "如果要使用这个功能：先关机、拔掉电池等 10 秒以上；装回电池，按住 右方向键（WB/→）+ 回放键（▶）+ AF/AE LOCK 不放，再拨电源开关开机。",
                "然后用 USB 线把相机连到电脑。service mode 大约 4 分钟后会自动关机。",
                "只是更新 SD 卡或首次安装的话，不需要连接相机，也不用管这个页面。",
            ],
        )
    if n > 1:
        return DriverStatus(code="multiple", headline=f"发现了 {n} 台相机，请只连接一台",
                            detail="电脑上同时连接了多台处于 service mode 的相机。", device_count=n,
                            hints=["只保留一台相机连接到电脑，然后重新检查。"])
    d = devices[0]
    st = str(d.get("Status", "")).strip()
    svc = str(d.get("Service", "")).strip()
    pc = _to_int_or_none(d.get("ProblemCode"))
    svc_l = svc.lower()
    st_u = st.upper()
    if svc_l == "winusb":
        if st_u == "OK" and pc in (0, None):
            return DriverStatus(
                code="ready", headline="相机已连接，驱动正常（04DA:2370）",
                detail="已经找到相机，WinUSB 驱动也装好了。", device_count=1, service=svc, problem_code=pc,
                hints=["现在可以使用 usb/ 文件夹里的只读检查工具；本程序不会自动连接相机。"],
            )
        return DriverStatus(
            code="device_error", headline="相机已连接，但状态异常",
            detail=f"Windows 报告设备状态异常（状态 {st or '未知'}，问题代码 {pc if pc is not None else '未知'}）。",
            device_count=1, service=svc, problem_code=pc,
            hints=["重新插拔 USB 线，或者换一个 USB 口；还不行就重启相机再试。"],
        )
    if svc_l == "usbccgp":
        return DriverStatus(
            code="other_driver", headline="相机用的是系统复合驱动，不是 WinUSB",
            detail="Windows 现在把相机当作复合设备（usbccgp）管理。",
            device_count=1, service=svc, problem_code=pc,
            hints=["不要盲目替换驱动；先确认相机处于 service mode（04DA:2370）后再重新检查。",
                   "如果确认需要安装 WinUSB，可以在 Zadig 里只对 04DA:2370 这个设备替换驱动。"],
        )
    if pc == 28 or svc_l in ("", "unknown") or st_u != "OK":
        return DriverStatus(
            code="missing_driver", headline="检测到相机（04DA:2370），但还没装 WinUSB 驱动",
            detail="Windows 已经发现相机，只是驱动还没有装好。",
            device_count=1, service=svc, problem_code=pc, can_install=True,
            hints=[
                "点“安装 WinUSB 驱动（启动 Zadig）…”，程序会先显示 Zadig 的位置和 SHA-256，确认后启动它。",
                "在 Zadig 窗口里：Options → List All Devices → 选择 04DA:2370（不要选错设备）→ 目标驱动选 WinUSB → 点 Install/Replace Driver。",
                "装好后程序会自动检查，状态变成“相机已连接”就成功了。",
            ],
        )
    return DriverStatus(
        code="other_driver", headline=f"相机现在用的是别的驱动：{svc or '未知'}",
        detail="这个驱动不是 WinUSB。", device_count=1, service=svc, problem_code=pc,
        hints=["不要盲目替换驱动。请先确认设备是 04DA:2370，再用 Zadig 改成 WinUSB。"],
    )


def detect_usb_driver(runner: Optional[Callable[..., tuple[int, str, str]]] = None,
                      platform: Optional[str] = None, timeout: int = 25) -> DriverStatus:
    """只读检测 service 模式 USB 设备与驱动绑定状态。"""
    plat = os.name if platform is None else platform
    if plat != "nt":
        return DriverStatus(
            code="unsupported", headline="当前系统不是 Windows，无法检查驱动状态",
            detail="驱动检查只支持 Windows。更新 SD 卡和首次安装都不依赖这里的驱动。",
            hints=["在 Windows 10/11 上运行本程序，可以检查相机并安装 WinUSB 驱动。"],
        )
    run = runner or _default_runner
    cmd = [_powershell_exe(), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
           "-WindowStyle", "Hidden", "-Command", _PS_SCRIPT]
    try:
        rc, out, err = run(cmd, timeout)
    except Exception as exc:
        return DriverStatus(code="unknown", headline="无法检查驱动状态（PowerShell 没有正常运行）",
                            detail=redact(f"{exc.__class__.__name__}: {exc}")[:300],
                            hints=["请确认系统里有 Windows PowerShell，或者稍后重试。"])
    if rc != 0:
        detail = redact((err or out or "").strip())[:300]
        return DriverStatus(code="unknown", headline="检查驱动状态失败",
                            detail=detail, hints=["请确认系统里有 Windows PowerShell；也可以重启程序后再试。"])
    try:
        devices = parse_pnp_json(out)
    except Exception as exc:
        return DriverStatus(code="unknown", headline="读取检测结果失败",
                            detail=redact(f"{exc.__class__.__name__}: {exc}；输出片段：{(out or '')[:120]}"),
                            hints=["请重试；如果一直失败，请确认系统里的 Windows PowerShell 能正常使用。"])
    return classify_devices(devices)


# --------------------------------------------------------------------------- Zadig 来源与下载


def _repo_root() -> Path:
    from . import paths
    return paths.repo_root()


def _sha256_and_size(path: Path) -> tuple[str, int]:
    h = hashlib.sha256()
    size = 0
    with open(path, "rb") as fh:
        while True:
            chunk = fh.read(1 << 20)
            if not chunk:
                break
            h.update(chunk)
            size += len(chunk)
    return h.hexdigest(), size


def find_zadig(repo_root: Optional[str | Path] = None, explicit: Optional[str | Path] = None,
               env: Optional[dict] = None, cache_dir: Optional[str | Path] = None) -> Optional[ZadigCandidate]:
    """按优先级查找本地 Zadig。返回路径/来源/大小/SHA-256（不判断是否“可信”，由用户确认）。"""
    env = os.environ if env is None else env
    repo = Path(repo_root) if repo_root else _repo_root()
    cache = Path(cache_dir) if cache_dir else default_data_dir() / "drivers"
    items: list[tuple[Optional[Path], str]] = []
    if explicit:
        p = Path(explicit)
        if not p.is_file():
            raise Gx9ToolError(f"找不到这个 Zadig 文件：{p}")
        items.append((p, "你填写的位置"))
    else:
        env_p = (env.get("GX9TOOL_ZADIG") or "").strip()
        if env_p:
            items.append((Path(env_p), "环境变量 GX9TOOL_ZADIG 指定的位置"))
        items.append((repo / "tools" / "zadig" / "zadig.exe", "程序旁边的 tools/zadig 文件夹"))
        items.append((cache / "zadig.exe", "以前下载并校验过的 Zadig"))
    for p, src in items:
        if p is not None and p.is_file():
            digest, size = _sha256_and_size(p)
            return ZadigCandidate(path=p, source=src, size=size, sha256=digest)
    return None


def find_service_inf(repo_root: Optional[str | Path] = None) -> Optional[Path]:
    """项目本地 ``tools/zadig/gx9service.inf``（inbox WinUSB INF；初版只提示，不自动安装）。"""
    repo = Path(repo_root) if repo_root else _repo_root()
    p = repo / "tools" / "zadig" / "gx9service.inf"
    return p if p.is_file() else None


_SHA_RE = re.compile(r"^[0-9a-fA-F]{64}$")


def load_zadig_manifest(path: str | Path) -> list[dict]:
    """读取 Zadig 下载来源清单（用户/组织自备；不随仓库内置任何未核实来源）。

    格式::

        {"sources": [
            {"url": "https://example.org/zadig.exe", "sha256": "<64 hex>",
             "size": 5334088, "note": "来源与许可说明"}
        ]}
    """
    p = Path(path)
    if not p.is_file():
        raise Gx9ToolError(f"找不到 Zadig 下载清单：{p}")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except Exception as exc:
        raise Gx9ToolError(f"Zadig 下载清单格式不对：{exc}") from exc
    srcs = data.get("sources") if isinstance(data, dict) else data
    if not isinstance(srcs, list) or not srcs:
        raise Gx9ToolError("Zadig 下载清单是空的，或者格式不对")
    out: list[dict] = []
    for i, s in enumerate(srcs):
        if not isinstance(s, dict):
            raise Gx9ToolError(f"来源 #{i + 1} 不是对象")
        url = str(s.get("url") or "").strip()
        sha = str(s.get("sha256") or "").strip().lower()
        if not url.lower().startswith("https://"):
            raise Gx9ToolError(f"来源 #{i + 1} 的 URL 必须是 https://")
        if not _SHA_RE.match(sha):
            raise Gx9ToolError(f"来源 #{i + 1} 缺少合法的 SHA-256（64 位十六进制）")
        size = s.get("size")
        if size is not None:
            size = _to_int_or_none(size)
            if size is None or size <= 0:
                raise Gx9ToolError(f"来源 #{i + 1} 的 size 不合法")
        out.append({"url": url, "sha256": sha, "size": size, "note": str(s.get("note") or "")[:200]})
    return out


def _https_opener(url: str, timeout: int = 30):
    if not url.lower().startswith("https://"):
        raise SafetyError("只允许从 https:// 来源下载驱动工具")
    req = urllib.request.Request(url, headers={"User-Agent": "gx9tool/0.1"})
    resp = urllib.request.urlopen(req, timeout=timeout)  # noqa: S310 —— 已强制 https
    final = resp.geturl() if hasattr(resp, "geturl") else url
    if not str(final).lower().startswith("https://"):
        resp.close()
        raise SafetyError("下载被重定向到非 https 地址，已中止")
    return resp


def download_zadig(url: str, sha256: str, *, dest_dir: Optional[str | Path] = None,
                   confirmed: bool = False, expected_size: Optional[int] = None,
                   opener: Optional[Callable[[str], object]] = None,
                   max_bytes: int = 32 * 1024 * 1024) -> ZadigCandidate:
    """下载 Zadig 到用户缓存：必须确认、只接受 https、流式计算 SHA-256，匹配才落盘。"""
    if confirmed is not True:
        raise ConfirmationError("下载前需要你确认（还没有下载任何文件）")
    u = str(url or "").strip()
    digest_want = str(sha256 or "").strip().lower()
    if not u.lower().startswith("https://"):
        raise SafetyError("只能从 https:// 开头的安全地址下载 Zadig")
    if not _SHA_RE.match(digest_want):
        raise SafetyError("下载清单里缺少正确的 SHA-256，为了安全不下载。")
    dest = Path(dest_dir) if dest_dir else default_data_dir() / "drivers"
    dest.mkdir(parents=True, exist_ok=True)
    part = dest / "zadig.exe.part"
    final = dest / "zadig.exe"
    h = hashlib.sha256()
    size = 0
    try:
        try:
            resp = (opener or _https_opener)(u)
        except Exception as exc:
            raise Gx9ToolError(f"下载失败：{exc}") from exc
        try:
            with open(part, "wb") as fo:
                while True:
                    chunk = resp.read(1 << 20)  # type: ignore[attr-defined]
                    if not chunk:
                        break
                    if isinstance(chunk, str):
                        chunk = chunk.encode("utf-8")
                    size += len(chunk)
                    if size > max_bytes:
                        raise SafetyError("下载的文件太大，已中止。")
                    h.update(chunk)
                    fo.write(chunk)
                fo.flush()
                os.fsync(fo.fileno())
        finally:
            close = getattr(resp, "close", None)
            if callable(close):
                try:
                    close()
                except Exception:
                    pass
        digest = h.hexdigest()
        if expected_size is not None and size != expected_size:
            raise SafetyError("下载的文件大小不对，已删除。")
        if digest != digest_want:
            raise SafetyError("下载的文件校验值不对，已删除。")
        os.replace(part, final)
        return ZadigCandidate(path=final, source=f"下载：{u}", size=size, sha256=digest)
    finally:
        try:
            if part.exists():
                part.unlink()
        except OSError:
            pass


# --------------------------------------------------------------------------- 安装编排


def driver_steps(status: DriverStatus, zadig: Optional[ZadigCandidate] = None) -> list[str]:
    steps = list(status.hints)
    if zadig is not None:
        steps.append(f"将使用本地 Zadig：{zadig.path}（{zadig.size:,} B，SHA-256 {zadig.sha256[:16]}…，来源：{zadig.source}）")
    steps.append("也可手动：运行 Zadig → Options → List All Devices → 选 04DA:2370 → WinUSB → Install/Replace Driver。")
    return steps


def install_driver_via_zadig(
    status: DriverStatus,
    zadig_path: str | Path,
    *,
    confirmed: bool,
    expected_sha256: Optional[str] = None,
    probe: Optional[Callable[[], DriverStatus]] = None,
    launcher: Optional[Callable[[Path], object]] = None,
    sleep_fn: Callable[[float], None] = None,
    wait_seconds: float = 180.0,
    poll_interval: float = 2.0,
    logger=None,
) -> DriverInstallResult:
    """启动本地 Zadig 并轮询 ``04DA:2370`` 直到 WinUSB 就绪或超时。

    * ``confirmed`` 必须为 ``True``；
    * 只允许从 ``missing_driver`` 状态发起（``ready`` 直接返回；其他状态拒绝自动启动）；
    * 不执行任何静默安装命令——只启动用户确认过的 Zadig 可执行文件并等待用户在界面里操作；
    * 测试可注入 ``launcher`` / ``probe`` / ``sleep_fn``，不会真的启动 Zadig。
    """
    log = logger or NullLogger()
    if confirmed is not True:
        raise ConfirmationError("启动驱动安装前需要你确认")
    if status.code == "ready":
        return DriverInstallResult(ok=True, code="already_ready", message="WinUSB 驱动已就绪，无需安装",
                                   status=status, launched=False)
    if status.code != "missing_driver":
        raise SafetyError(f"当前状态不适合启动 Zadig 安装：{status.headline}")
    zp = Path(zadig_path)
    if not zp.is_file():
        raise Gx9ToolError(f"找不到 Zadig：{zp}")
    digest, size = _sha256_and_size(zp)
    if expected_sha256 and digest != expected_sha256.strip().lower():
        raise SafetyError(
            "Zadig 的校验值和填写的不一样，已停止启动。"
        )
    launch = launcher or (lambda p: subprocess.Popen([str(p)]))
    probe_fn = probe or (lambda: detect_usb_driver())
    sleeper = sleep_fn or (lambda s: __import__("time").sleep(s))
    try:
        launch(zp)
    except Exception as exc:
        msg = f"无法启动 Zadig：{exc}"
        log.error(msg)
        return DriverInstallResult(ok=False, code="launch_failed", message=msg, status=status,
                                   launched=False, zadig_sha256=digest)
    log.info(f"已启动本地 Zadig：{zp}（{size:,} B，SHA-256 {digest[:16]}…）；等待用户在界面中安装 WinUSB")
    interval = max(float(poll_interval), 0.05)
    attempts = max(1, int(math.floor(max(0.0, float(wait_seconds)) / interval)) + 1)
    last = status
    for i in range(attempts):
        try:
            last = probe_fn()
        except Exception as exc:  # 探测失败不终止，记录后继续轮询
            log.warn(f"轮询驱动状态失败：{exc}")
        if last.code == "ready":
            waited = i * interval
            log.info(f"驱动就绪：{last.headline}（等待约 {waited:.0f}s）")
            return DriverInstallResult(ok=True, code="ready", message="WinUSB 驱动已就绪（04DA:2370）",
                                       status=last, launched=True, zadig_sha256=digest, waited_seconds=waited)
        if i < attempts - 1:
            sleeper(interval)
    waited = (attempts - 1) * interval
    msg = f"等了约 {waited:.0f} 秒还没有装好（当前状态：{last.headline}）。请检查 Zadig 窗口是否还开着，装好后再点一次检查。"
    log.warn(msg)
    return DriverInstallResult(ok=False, code="timeout", message=msg, status=last, launched=True,
                               zadig_sha256=digest, waited_seconds=waited)


def format_driver_status(st: DriverStatus) -> str:
    lines = [f"[{st.code}] {st.headline}"]
    if st.detail:
        lines.append(f"  {st.detail}")
    for h in st.hints:
        lines.append(f"  · {h}")
    return "\n".join(lines)
