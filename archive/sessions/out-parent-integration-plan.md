# A / C 接入方案（合并用草稿）

> 只写方案，不改源码；等 `keyswallow.c/h` 与 `nav_camset.c/h` 定稿后应用。

## A · keyswallow（菜单期间吞键/吞触摸）

`port/gx9/navv4/navanav.c` 的三个接入点：

1. **安装**（`entry()`，`install()` 成功之后，约 1485 行 `st.verdict = V_HOOKED;` 之后）：
   ```c
   st.swallow = keyswallow_install();   /* 0 = armed; 非 0 = 未安装 */
   ```
   - 失败**不拒绝整次飞行**（菜单仍可用），只记日志 `swallow=0 swallowst=<code>`。
2. **释放**（`hook_swap()` 的 release 路径，`unhook()` 之前）：
   ```c
   keyswallow_disarm();
   unhook();
   ```
   - `FRAMES` / `HOLD` 到点自动释放、`BACK` 退出，都走同一路径。
3. **失败路径**（`entry()` 1502–1525 的 `rec_load` / 像素守卫 REFUSE）：
   在 `osd_off_disarm(1); unhook();` 旁边加 `keyswallow_disarm();`。

约束：

- `keyswallow_install()` / `disarm()` 必须**幂等**（重复调用无副作用）。
- 只在菜单持有显示期间 armed；非菜单期间一个字节都不改固件。
- 若 hook 分发器失败，回退到“不吞”而不是让相机输入失效。

## C · camset（值写进相机）

1. **确认写入**（`nav_confirm_edit()`，713 行）：
   ```c
   if (ui_page_index() == 0) {
       ... nav_store_commit(...)            /* 现有：页面 0 的四个 NOVA 设置 */
   } else {
       int v = ui_value_get(nav_edit_row);
       (void)nav_cs_write(ui_page_index(), nav_edit_row, v);
   }
   ```
   - 页面 0 仍走 `nav_store`，不碰相机设置。
   - 其他页面只写 `verified=1` 的字段；当前全部未验证，因此实际是 no-op。
2. **启动读取**（`entry()`，`ui_init()` 之后）：
   ```c
   for (p = 0; p < ui_page_count(); p++)
       for (r = 0; r < ui_row_count(p); r++)
           if (nav_cs_read(p, r, &v) == NAV_CS_OK) ui_value_set(r, v);
   ```
   - 只有 verified 字段会进 `FIELDS[]`，未验证的行不受影响。
3. **日志**：`camset=0/1`、`csw=`、`csst=`（最近状态码），便于真机判读。

## 构建脚本

`port/gx9/navv4/build_navv4_local.sh`（以及 `build_navv4.sh`）两处列表各加两个源文件：

```sh
clang $CF -fstack-usage -c nav_camset.c  -o "$OUT/nav_camset.o"
clang $CF -fstack-usage -c keyswallow.c  -o "$OUT/keyswallow.o"
...
ld.lld -T navanav.ld ... "$OUT/nav_camset.o" "$OUT/keyswallow.o" ...
```

## 测试

- `keyswallow`：unicorn 模拟“菜单 armed 时按键 → 分发器不被调用；disarmed 时原样调用”；幂等 install/disarm。
- `camset`：host 模拟 `p_peek16/p_poke16`，验证 read/write/范围/回读失败/未验证拒绝。
- 回归：`test_navv4_edit.py` / `test_navv4_store.py` / `test_navv4_pages.py` 必须继续全过
  （A/C 默认关闭时行为与 navv4 逐字节一致）。
