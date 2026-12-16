# -*- coding: utf-8 -*-
"""EEPROM 解锁脚本的 Python 移植（只读分析 + 只改 4 个 ASCII 字符的候选写入）。

与 gx9-win/src/Core/PolicyTool.cs 行为一致：读取相机导出的 ROM-BACKUP EEPROM dump，
定位 policy word（flash 0x03f1801a，FIX 区域内索引 0xc00d），将其 0x0000 改为 0x0001。
"""

from __future__ import annotations

import re
from pathlib import Path

from .fsutil import ToolError

POLICY_FLASH = 0x03F1801A
POLICY_AREA = "FIX"
FIX_BASE = 0x03F00000

AREA_CODES = {0x10: "UPDATE", 0x20: "FIX ADJUST", 0x21: "ADJUST", 0x22: "FIX", 0x40: "UNKNOWN"}
AREA_BASE = {
    "UPDATE": 0x03EA0000,
    "FIX": 0x03F00000,
    "FIX ADJUST": 0x03F00000,
    "ADJUST": 0x03EE0000,
}

_ROW_RE = re.compile(r"^H([0-9A-Fa-f]{1,4})\s+((?:[0-9A-Fa-f]{4},){1,16})\s*$")
_WORD_RE = re.compile(r"[0-9A-Fa-f]{4}")
_AREA_RE = re.compile(r"#@1:([0-9A-Fa-f]{2}).*AREA\s*:\s*([A-Z ]+)")
_TYPE_RE = re.compile(r"#@2:.*TYPE\s*:\s*(\w+)")
_START_RE = re.compile(r"#@3:.*START ADDRESS\s*:\s*0x([0-9A-Fa-f]+)")
_SIZE_RE = re.compile(r"#@4:.*DATA\s+SIZE\s*:\s*0x([0-9A-Fa-f]+)")


class Dump:
    def __init__(self, path: str | Path):
        self.path = str(path)
        self.raw = Path(path).read_bytes()
        self.text = self.raw.decode("utf-8", errors="replace")
        self.area_code = -1
        self.area_name = "?"
        self.type = "?"
        self.start = 0
        self.size = -1
        self.words: dict[int, int] = {}
        self.rows = 0
        self.structural_ok = True
        self.notes: list[str] = []
        self._parse()

    def _parse(self) -> None:
        lines = self.text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        for ln in lines:
            s = ln.strip()
            if s.startswith("#"):
                m = _AREA_RE.search(s)
                if m:
                    self.area_code = int(m.group(1), 16)
                    self.area_name = AREA_CODES.get(self.area_code, m.group(2).strip())
                m = _TYPE_RE.search(s)
                if m:
                    self.type = m.group(1)
                m = _START_RE.search(s)
                if m:
                    self.start = int(m.group(1), 16)
                m = _SIZE_RE.search(s)
                if m:
                    self.size = int(m.group(1), 16)
                continue
            rm = _ROW_RE.match(s)
            if rm:
                row_index = int(rm.group(1), 16)
                words = _WORD_RE.findall(rm.group(2))
                for c, w in enumerate(words):
                    self.words[row_index * 16 + c] = int(w, 16)
                self.rows += 1
        if self.rows == 0:
            self.structural_ok = False
            self.notes.append("未找到 H<row> 格式的数据行，已改用连续 token 扫描（文件格式与预期不同）")
            flat: list[int] = []
            for ln in lines:
                st = ln.strip()
                if st.startswith("#") or st.startswith("L"):
                    continue
                for m in _WORD_RE.finditer(ln):
                    flat.append(int(m.group(0), 16))
            for i, v in enumerate(flat):
                self.words[self.start + i] = v
        if self.size >= 0 and len(self.words) != self.size:
            self.notes.append("解析字数 %d != 文件声明 DATA SIZE %d" % (len(self.words), self.size))

    @property
    def flash_base(self) -> int:
        return AREA_BASE.get(self.area_name, 0)

    @property
    def has_base(self) -> bool:
        return self.area_name in AREA_BASE

    def min_index(self):
        return min(self.words) if self.words else None

    def max_index(self):
        return max(self.words) if self.words else None

    def covers(self, flash_addr: int):
        """返回 (word_index, byte_selector) 或 None。"""
        if not self.has_base:
            return None
        off = flash_addr - self.flash_base
        if off < 0:
            return None
        widx = off >> 1
        if widx not in self.words:
            return None
        return (widx, off & 1)

    def byte_value(self, flash_addr: int):
        hit = self.covers(flash_addr)
        if hit is None:
            return None
        w = self.words[hit[0]]
        return (w & 0xFF) if hit[1] == 0 else ((w >> 8) & 0xFF)

    def policy_word(self):
        hit = self.covers(POLICY_FLASH)
        return self.words[hit[0]] if hit else None

    def is_dense(self) -> bool:
        lo, hi = self.min_index(), self.max_index()
        if lo is None or hi is None:
            return False
        return (hi - lo + 1) == len(self.words)

    def verify_ok(self) -> bool:
        return self.structural_ok and not any("!=" in n for n in self.notes)

    def summary(self) -> str:
        lines = ["文件：" + self.path]
        if self.area_code >= 0:
            lines.append("区域：%s（代码 0x%02x）" % (self.area_name, self.area_code))
        else:
            lines.append("区域：" + self.area_name)
        lines.append("类型：" + self.type)
        if self.size >= 0:
            lines.append("起始 / 大小：0x%x / 0x%x 字（声明）" % (self.start, self.size))
        else:
            lines.append("起始：0x%x 字" % self.start)
        lines.append("解析字数：%d（= %d 字节）" % (len(self.words), len(self.words) * 2))
        return "\n".join(lines)


def locate(path: str | Path) -> dict:
    d = Dump(path)
    lines: list[str] = []
    r = {
        "found": False, "file": str(path), "area": "", "word_index": 0,
        "word_value": 0, "policy_byte": -1, "verdict": "", "lines": lines,
    }
    hit = d.covers(POLICY_FLASH)
    if hit is not None:
        r["found"] = True
        r["area"] = d.area_name
        r["word_index"] = hit[0]
        r["word_value"] = d.words[hit[0]]
        b = d.byte_value(POLICY_FLASH)
        r["policy_byte"] = b if b is not None else -1
        lines.append("在 %s 中找到 policy word" % Path(path).name)
        lines.append("区域：%s" % d.area_name)
        lines.append("word 索引：0x%x（值 0x%x）" % (hit[0], d.words[hit[0]]))
        if b == 0:
            verdict = "（原厂，强制 ECDSA 签名）"
        elif b == 1:
            verdict = "（1 = 接受未签名固件）"
        else:
            verdict = "（异常值）"
        lines.append("policy 字节：0x%02x %s" % (b if b is not None else -1, verdict))
        r["verdict"] = "已定位 policy word。"
    else:
        lines.append("没有在 %s 中找到 policy word。" % Path(path).name)
        hi = d.max_index()
        if d.has_base and hi is not None:
            end = d.flash_base + hi * 2 + 2
            if POLICY_FLASH >= end and d.area_name in ("FIX", "FIX ADJUST"):
                lines.append("%s 只覆盖到 0x%08x，policy 0x%08x 在它之后 0x%x 字节处，未被覆盖。"
                             % (d.area_name, end, POLICY_FLASH, POLICY_FLASH - end))
        r["verdict"] = "policy word 不在这些备份文件覆盖范围内，无法通过它们修改。请检查 GX9F.TXT 的 DATA SIZE（按「字」计）是否小于 0xc00e。"
    return r


def verify(path: str | Path) -> dict:
    d = Dump(path)
    lines = [
        "文件：" + str(path),
        "结构：" + ("H<row> 格式，共 %d 行" % d.rows if d.rows > 0 else "非标准（连续扫描）"),
        "解析字数：%d%s" % (len(d.words), ("，声明 %d" % d.size) if d.size >= 0 else ""),
        "索引连续：" + ("是" if d.is_dense() else "否（有空洞）"),
    ]
    for n in d.notes:
        lines.append("提示：" + n)
    lines.append("此文件类型没有校验和，完整性只依赖结构。")
    ok = d.verify_ok()
    lines.append("校验结果：" + ("通过" if ok else "需要检查（见上方提示）"))
    return {"ok": ok, "lines": lines}


def _index_of(haystack: bytes, needle: bytes) -> int:
    return haystack.find(needle)


def emit_edited(src: str | Path, dst: str | Path) -> dict:
    d = Dump(src)
    hit = d.covers(POLICY_FLASH)
    if hit is None:
        raise ToolError(
            "无法生成解锁版：policy word 不在这份文件的区域范围内。\n"
            "请确认 GX9F.TXT 是相机完整导出的 FIX 区域备份（DATA SIZE 至少 0xc00e 字）。"
        )
    widx = hit[0]
    old_value = d.words[widx]
    row = widx // 16
    col = widx % 16
    raw = d.raw
    base_pos = -1
    used_len = 0
    for tag in (("H%03x " % row).encode("ascii"), ("H%04x " % row).encode("ascii")):
        if raw.startswith(tag):
            base_pos = 0
            used_len = len(tag)
            break
        k = _index_of(raw, b"\n" + tag)
        if k >= 0:
            base_pos = k + 1
            used_len = len(tag)
            break
    if base_pos < 0:
        raise ToolError("无法生成解锁版：在文件中找不到 word 0x%x 所在的数据行（第 %x 行）。" % (widx, row))
    tok_pos = base_pos + used_len + col * 5
    if tok_pos + 4 > len(raw):
        raise ToolError("无法生成解锁版：计算出的 token 位置超出文件范围。")
    token = raw[tok_pos:tok_pos + 4].decode("ascii", errors="replace")
    if not re.match(r"^[0-9A-Fa-f]{4}$", token):
        raise ToolError(
            "无法生成解锁版：计算位置 0x%x 处的 token 是 \"%s\"，不是 4 位十六进制数，已中止。" % (tok_pos, token)
        )
    token_value = int(token, 16)
    if token_value != old_value:
        raise ToolError(
            "无法生成解锁版：token \"%s\"（0x%x）与解析出的字 0x%x 不一致，文件布局可能异常，已中止。"
            % (token, token_value, old_value)
        )
    edited = bytearray(raw)
    edited[tok_pos:tok_pos + 4] = b"0001"
    changed = sum(1 for a, b in zip(raw, edited) if a != b)
    Path(dst).parent.mkdir(parents=True, exist_ok=True)
    Path(dst).write_bytes(bytes(edited))

    check = Dump(dst)
    new_policy = check.byte_value(POLICY_FLASH)
    if len(edited) != len(raw):
        raise ToolError("内部错误：生成长度发生变化。")
    if new_policy != 1:
        raise ToolError("内部错误：修改后 policy 不是 0x0001。")
    if changed > 4:
        raise ToolError("内部错误：改动字节过多（%d）。" % changed)
    lines = [
        "policy word[0x%x]（第 H%03x 行，第 %d 列）：0x%04x → 0x0001" % (widx, row, col, old_value),
        "已生成：%s（只改了 %d 个字节，CRLF 和其他字节全部保留）" % (dst, changed),
        "重新读取：policy = 0x0001（接受未签名固件）",
    ]
    return {
        "word_index": widx, "old_value": old_value, "row": row, "col": col,
        "changed_bytes": changed, "output_path": str(dst), "lines": lines,
    }


def build_synthetic_fix_dump() -> bytes:
    """生成上游脚本自检用的合成 FIX dump（与 C# 版逐字节一致）。"""
    nwords = 0x10000
    words = [i & 0xFFFF for i in range(nwords)]
    words[0xC00D] = 0x0000
    parts: list[str] = []
    parts.append("###### EEPROM DATA INFORMATION ######\r\n")
    parts.append("#@1:22     : AREA          : FIX ONLY \r\n")
    parts.append("#@2:00     : TYPE          : ROM \r\n")
    parts.append("#@3:0000   : START ADDRESS : 0x0000h \r\n")
    parts.append("#@4:%05x  : DATA  SIZE    : 0x%05xh \r\n" % (nwords, nwords))
    parts.append("#####################################\r\n")
    parts.append("     ")
    for i in range(16):
        parts.append("L%x  " % i)
    parts.append("\r\n")
    for row in range(nwords // 16):
        parts.append("H%03x " % row)
        for c in range(16):
            parts.append("%04x," % words[row * 16 + c])
        parts.append("\r\n")
    return "".join(parts).encode("ascii")
