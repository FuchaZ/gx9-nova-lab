@ GX9 SD 卡 loader blob
@
@ 用途：挂在 0x83F7905E（原 bl 0x83F7BF94）上，开机时从卡读 a:\GX9LDR.BIN 并执行。
@       读完不做任何事就返回原函数，保持 updater 行为不变（失败即静默）。
@
@ 设计：完全照搬 NOVA 在 GX80 上验证过的 loader_v6_final.json 的结构，
@       只替换 GX9 的地址与文件名。
@
@ 布局（以 blob 基址 B = 0x84758000 为准）：
@   B+0x000   代码（约 0x60 字节）
@   B+0x060   "a:\GX9LDR.BIN\0\0\0"   16 字节
@   B+0x070   魔数 "GX9L"            4 字节
@   B+0x074   status 结构（32 字节，全 0 初值）
@
@ ⚠️ 本文件是手写汇编的**源码形式**，实际写入固件的字节由
@    tools/gx9_loader_blob.py 生成（无交叉编译器，逐指令编码）。

.syntax unified
.thumb

@ ============================================================================
@ 常量（GX9 运行时地址，见 GX9-地址表-v0.md §6.7 / §6.8.3）
@ ============================================================================
.equ FS_OPEN,            0x84209A2C      @ int fs_open(fs_file*, path, mode, access)
.equ FS_READ,            0x84209BEA      @ int fs_read(fs_file*, buf, len)
.equ FS_CLOSE,           0x84209BC0      @ int fs_close(fs_file*)
.equ DCACHE_CLEAN,       0x84326778      @ void (addr, len)  —— ARM 模式！不加 |1
.equ ICACHE_INVAL_ALL,   0x843269A0      @ void (void)       —— ARM 模式！不加 |1
.equ KEY_AFTER_HOOK,     0x84758000      @ blob 自身基址
.equ LOAD_ADDR,          0x84760000      @ 载荷加载地址（blob 区内部，留 32 KiB 给自身）
.equ READ_MAX,           0x00010000      @ 最多读 64 KiB
.equ ORIG_RETURN,        0x83F7BF94      @ 原被替换的函数（失败时直接返回它）

@ ============================================================================
@ 代码
@ ============================================================================
    .section .text
    .global gx9_loader
    .thumb_func
gx9_loader:
    @ --- 序言：保留调用者的 r0-r3（原 bl 的实参不能被破坏）---
    push    {r0, r1, r2, r3, r4, r5, r6, lr}
    sub     sp, #0x20                 @ fs_file（32 字节）放栈上

    ldr     r4, =status               @ r4 = &loader_status
    ldr     r6, =LOAD_ADDR            @ r6 = 载荷目标地址

    @ 尝试次数 +1（诊断用，不影响流程）
    ldr     r0, [r4, #0xc]
    adds    r0, #1
    str     r0, [r4, #0xc]

    @ ---- fs_open(f, "a:\GX9LDR.BIN", 2, 0) ----
    mov     r0, sp                    @ r0 = &fs_file
    adr     r1, pathname              @ r1 = 路径
    movs    r2, #2                    @ mode = 2（读）
    movs    r3, #0                    @ access = 0
    ldr     r5, =FS_OPEN
    blx     r5

    str     r0, [r4, #0]              @ status.open_rc = 返回值
    cbnz    r0, try_orig              @ 非 0 = 打开失败 -> 回家

    @ ---- fs_read(f, LOAD_ADDR, READ_MAX) ----
    mov     r0, sp
    mov     r1, r6
    ldr     r2, =READ_MAX
    ldr     r5, =FS_READ
    blx     r5

    str     r0, [r4, #4]              @ status.bytes_read
    mov     r5, r0                    @ r5 = 实际读到字节数

    @ ---- fs_close(f) ----
    mov     r0, sp
    ldr     r1, =FS_CLOSE
    blx     r1

    @ ---- 校验：至少 12 字节（8 字节头 + 4 字节魔数）----
    cmp     r5, #12
    blt     try_orig

    @ ---- 校验魔数 ----
    ldr     r0, [r6]                  @ 载荷前 4 字节
    ldr     r1, =0x4C395847           @ "GX9L" 小端
    cmp     r0, r1
    bne     try_orig

    @ ---- 刷缓存：载荷是刚读进来的数据，必须让 icache 看到 ----
    mov     r0, r6
    mov     r1, r5
    ldr     r2, =DCACHE_CLEAN
    blx     r2                        @ ARM 模式，直接 blx
    ldr     r2, =ICACHE_INVAL_ALL
    blx     r2

    @ ---- 跳转到载荷（跳过 8 字节头）----
    add.w   r1, r6, #8
    mov     r0, r4                    @ 载荷的实参 = &loader_status
    blx     r1

    str     r0, [r4, #8]              @ status.ret = 载荷返回值

    @ ---- 收尾 ----
    add     sp, #0x20
    pop     {r0, r1, r2, r3, r4, r5, r6, lr}
    ldr     r1, =ORIG_RETURN
    bx      r1                        @ 尾调用原函数（保持 updater 行为）

try_orig:
    add     sp, #0x20
    pop     {r0, r1, r2, r3, r4, r5, r6, lr}
    ldr     r1, =ORIG_RETURN
    bx      r1

    .align 2
pathname:
    .asciz "a:\\GX9LDR.BIN"
    .align 2
status:                               @ loader_status：8 个 u32
    .word 0, 0, 0, 0, 0, 0, 0, 0
