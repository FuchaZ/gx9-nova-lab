# usb · service mode 工具（⚠️ 会连接相机并写 RAM）

> 状态：**现行，慎用**（2026-12-23 从仓库根 `usb/` 整合到 `tools/usb/`）。
> 这里的脚本通过 USB 走 service mode；**会读写相机 RAM**，
> 不熟悉时只跑 [`../README.md`](../README.md) 的离线命令。

| 脚本 | 作用 |
|---|---|
| `gx9_usb_read.py` / `gx9_usb_read.py --list` | 找相机（`04da:2370`）与只读内存 |
| `gx9_chunk.py` / `gx9_recon.py` / `gx9_scan.py` / `gx9_blobscan.py` | 分块读、侦察、扫描 |
| `gx9_bank35.py` / `gx9_sbox_scan.py` | 特定 bank / sbox 扫描 |
| `gx9_gate_diag.py` / `gx9_gate_patch.py` / `gx9_gate_trace.py` | 更新/签名门闸诊断与追踪 |
| `gx9_pubkey.py` / `gx80_policy_probe.py` | 公钥 / policy 读取与探测 |
| `gx9_loader_probe.py` / `gx9_postflash_check.py` | loader 落地检查、刷后核对 |

依赖：`libusb-1.0.dll`。查找顺序 = 环境变量 `GX80_LIBUSB` → 系统 `find_library` → 裸文件名；
**不写死路径**（见 [`../../docs/project-map.md`](../../docs/project-map.md) §6）。
