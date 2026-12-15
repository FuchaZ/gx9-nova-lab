# -*- coding: utf-8 -*-
"""包装外部 ``gx9_setpolicy.py``（用户自备，本工具不随附）。

只做：
  * ``--verify`` / ``--locate-policy`` / ``--emit-edited`` 的只读调用与结果解析；
  * 生成候选 ``GX9F_policy1.txt``（policy word 0xc00d: 0x0000 -> 0x0001，只改 1 字节）；
  * 输出只保留摘要行（policy/verify/VERDICT 等），绝不把 EEPROM 数据行写进日志或界面。

本工具**不会**把 TXT 写回相机 EEPROM——那一步是用户在相机工程菜单
``ROM BACKUP → SD→DSC`` 里手动完成，工具只给步骤与判据。
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from . import assets
from .errors import ExternalToolError, Gx9ToolError, SafetyError
from .logutil import redact, sanitize_eeprom_text

__all__ = [
    "POLICY_SCRIPT_NAME",
    "PolicyResult",
    "find_policy_script",
    "script_info",
    "sanitize_policy_output",
    "parse_policy_byte",
    "run_policy_script",
    "verify_dump",
    "locate_policy",
    "emit_edited",
    "prepare_unlocked_gx9f",
]

POLICY_SCRIPT_NAME = "gx9_setpolicy.py"

_POLICY_BYTE_RE = re.compile(r"policy\s+byte\s*:\s*(0x[0-9a-fA-F]+)")
_VERIFY_PASS_RE = re.compile(r"^\s*verify\s*:\s*PASS\s*$", re.MULTILINE)
_VERIFY_FAIL_RE = re.compile(r"^\s*verify\s*:\s*CHECK NOTES\s*$", re.MULTILINE)
_KEEP_KEYWORDS = (
    "policy byte", "verify", "PASS", "CHECK NOTES", "VERDICT", "structural",
    "words parsed", "indices dense", "NOTE", "area", "word index", "wrote candidate",
    "refusing", "WARNING", "selftest",
)
_DATA_LINE_RE = re.compile(r"^\s*H[0-9A-Fa-f]{1,4}\s")


@dataclass
class PolicyResult:
    ok: bool
    stage: str
    message: str
    policy_value: Optional[int] = None
    details: list[str] = field(default_factory=list)
    output_path: Optional[Path] = None
    script_sha256: Optional[str] = None
    script_known: Optional[bool] = None

    def to_dict(self) -> dict:
        return {
            "ok": self.ok, "stage": self.stage, "message": self.message,
            "policy_value": self.policy_value, "details": list(self.details),
            "output_path": str(self.output_path) if self.output_path else None,
            "script_sha256": self.script_sha256, "script_known": self.script_known,
        }


def sanitize_policy_output(text: str) -> list[str]:
    """只保留可公开的摘要行；丢弃所有 EEPROM 数据行与含路径的行。"""
    if not text:
        return []
    clean = sanitize_eeprom_text(text)
    out: list[str] = []
    for line in clean.splitlines():
        s = line.rstrip()
        if not s.strip():
            continue
        if _DATA_LINE_RE.match(s):
            continue
        if any(k in s for k in _KEEP_KEYWORDS):
            # 去掉可能出现的绝对路径/用户名
            s2 = re.sub(r"[A-Za-z]:[\\/][^\s]*", "<file>", s)
            s2 = re.sub(r"(?<![\w:])/(?:[^\s/]+/)+[^\s]*", "<file>", s2)
            out.append(redact(s2))
    return out


def find_policy_script(repo_root: str | Path, explicit: Optional[str | Path] = None) -> Optional[Path]:
    """按顺序查找 policy 脚本：显式参数 → 环境变量 → 兄弟工作树 → 本地 out/ → tools/。"""
    if explicit:
        p = Path(explicit)
        return p if p.is_file() else None
    env = os.environ.get("GX9TOOL_POLICY_SCRIPT", "").strip()
    if env:
        p = Path(env)
        if p.is_file():
            return p
    repo = Path(repo_root)
    candidates = [
        repo.parent / "gx9-nova-gx9" / "gx9-studio" / POLICY_SCRIPT_NAME,
        repo / "out" / "packages" / "nova-gx9" / POLICY_SCRIPT_NAME,
        repo / "tools" / POLICY_SCRIPT_NAME,
    ]
    for c in candidates:
        if c.is_file():
            return c
    return None


def script_info(script: str | Path, catalog: assets.AssetCatalog = assets.DEFAULT_CATALOG) -> dict:
    p = Path(script)
    if not p.is_file():
        raise SafetyError(f"policy 脚本不存在：{p}")
    size = p.stat().st_size
    digest = assets.sha256_file(p)
    anchor = catalog.find(POLICY_SCRIPT_NAME, size, digest)
    return {
        "path": str(p), "name": p.name, "size": size, "sha256": digest,
        "known": anchor is not None,
        "label": anchor.label if anchor else "未在已知参考哈希中（仍可使用，请确认来源可信）",
    }


def parse_policy_byte(text: str) -> Optional[int]:
    m = _POLICY_BYTE_RE.search(text or "")
    return int(m.group(1), 16) if m else None


def run_policy_script(script: str | Path, args: list[str], *, timeout: int = 240) -> tuple[int, str, str]:
    p = Path(script)
    if not p.is_file():
        raise SafetyError(f"policy 脚本不存在：{p}")
    cmd = [sys.executable, "-I", str(p), *args]
    try:
        proc = subprocess.run(
            cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=timeout, cwd=str(p.parent),
        )
    except subprocess.TimeoutExpired as exc:
        raise ExternalToolError(f"policy 脚本执行超时（>{timeout}s）", stage="policy") from exc
    except OSError as exc:
        raise ExternalToolError(f"无法运行 policy 脚本：{exc}", stage="policy") from exc
    return proc.returncode, proc.stdout or "", proc.stderr or ""


def verify_dump(script: str | Path, dump: str | Path, *, timeout: int = 240) -> PolicyResult:
    dump_p = Path(dump)
    if not dump_p.is_file():
        return PolicyResult(ok=False, stage="verify", message=f"EEPROM dump 不存在：{dump_p.name}")
    rc, out, err = run_policy_script(script, ["--verify", str(dump_p)], timeout=timeout)
    details = sanitize_policy_output(out)
    if err.strip():
        details += [redact(x) for x in sanitize_eeprom_text(err)[:400].splitlines() if x.strip()][:4]
    ok = rc == 0 and bool(_VERIFY_PASS_RE.search(out))
    msg = "结构校验 PASS" if ok else ("结构校验有备注（CHECK NOTES），请检查母版" if _VERIFY_FAIL_RE.search(out)
                                      else f"结构校验未通过（退出码 {rc}）")
    return PolicyResult(ok=ok, stage="verify", message=msg, details=details)


def locate_policy(script: str | Path, dump: str | Path, *, timeout: int = 240) -> PolicyResult:
    dump_p = Path(dump)
    if not dump_p.is_file():
        return PolicyResult(ok=False, stage="locate", message=f"EEPROM dump 不存在：{dump_p.name}")
    rc, out, err = run_policy_script(script, ["--locate-policy", str(dump_p)], timeout=timeout)
    val = parse_policy_byte(out)
    details = sanitize_policy_output(out)
    ok = rc == 0 and val is not None
    if val is None:
        msg = "未能定位 policy 字节（dump 可能未覆盖 0x03f1801a / FIX word 0xc00d）"
    else:
        desc = {0: "factory（强制 ECDSA）", 1: "accept unsigned（已解锁）"}.get(val, "unexpected")
        msg = f"policy byte = 0x{val:02x}（{desc}）"
    return PolicyResult(ok=ok, stage="locate", message=msg, policy_value=val, details=details)


def emit_edited(script: str | Path, src: str | Path, dst: str | Path, *, timeout: int = 240) -> PolicyResult:
    src_p = Path(src)
    dst_p = Path(dst)
    if not src_p.is_file():
        return PolicyResult(ok=False, stage="emit", message=f"源 dump 不存在：{src_p.name}")
    dst_p.parent.mkdir(parents=True, exist_ok=True)
    rc, out, err = run_policy_script(script, ["--emit-edited", str(src_p), str(dst_p)], timeout=timeout)
    details = sanitize_policy_output(out)
    if rc != 0 or not dst_p.is_file():
        details += [redact(x) for x in sanitize_eeprom_text(err)[:400].splitlines() if x.strip()][:4]
        return PolicyResult(ok=False, stage="emit", message=f"生成解锁版候选失败（退出码 {rc}）", details=details)
    v = verify_dump(script, dst_p, timeout=timeout)
    loc = locate_policy(script, dst_p, timeout=timeout)
    details += v.details + loc.details
    ok = v.ok and loc.ok and loc.policy_value == 1
    if not ok:
        msg = f"解锁版候选校验失败（policy={loc.policy_value!r}）"
    else:
        msg = "已生成解锁版候选：policy 0x0000 → 0x0001（仅候选文件，尚未写卡）"
    return PolicyResult(ok=ok, stage="emit", message=msg, policy_value=loc.policy_value,
                        details=details, output_path=dst_p)


def prepare_unlocked_gx9f(script: str | Path, master_gx9f: str | Path,
                          out_dir: str | Path) -> PolicyResult:
    """从用户自己的原厂 GX9F.TXT 母版生成解锁版候选 ``GX9F_policy1.txt``。

    * 原版 policy 必须是 0x0000（原厂）；已是 0x01 或无法定位 → 拒绝；
    * 输出只包含候选文件与哈希，不包含任何 TXT 内容。
    """
    info = script_info(script)
    script_p = Path(script)
    master = Path(master_gx9f)
    if not master.is_file():
        return PolicyResult(ok=False, stage="precheck", message=f"母版 GX9F.TXT 不存在：{master}",
                            script_sha256=info["sha256"], script_known=info["known"])
    loc0 = locate_policy(script_p, master)
    if not loc0.ok or loc0.policy_value is None:
        return PolicyResult(ok=False, stage="precheck",
                            message=f"无法在原厂母版中定位 policy 字节：{loc0.message}",
                            details=loc0.details, script_sha256=info["sha256"], script_known=info["known"])
    if loc0.policy_value != 0:
        return PolicyResult(ok=False, stage="precheck",
                            message=f"母版 policy 已是 0x{loc0.policy_value:02x}（应使用原厂母版 0x0000）；"
                                    "拒绝基于非原厂母版生成解锁版",
                            details=loc0.details, policy_value=loc0.policy_value,
                            script_sha256=info["sha256"], script_known=info["known"])
    v0 = verify_dump(script_p, master)
    if not v0.ok:
        return PolicyResult(ok=False, stage="precheck", message="原厂母版结构校验未通过：" + v0.message,
                            details=v0.details, policy_value=0,
                            script_sha256=info["sha256"], script_known=info["known"])
    out = Path(out_dir) / "GX9F_policy1.txt"
    res = emit_edited(script_p, master, out)
    res.script_sha256 = info["sha256"]
    res.script_known = info["known"]
    if res.ok:
        res.message = "已从原厂母版生成解锁版候选 GX9F_policy1.txt：policy 0x0000 → 0x0001（已验证）"
        res.details = (loc0.details + res.details)[:24]
    return res
