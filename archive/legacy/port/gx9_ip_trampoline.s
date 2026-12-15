@ GX9 图像管线 hook · trampoline
@
@ 用途：挂在 0x841BAFC0（原 bl 0x841BA9EC）上，在固件构建完 register image 之后、
@       送硬件之前，让 NOVA 改写 image 里的 LUT / tone / WB 字段。
@
@ ⚠️ 与 GX80 的契约**不同**（本项目实测，2026-12-06）：
@
@   GX80:  0xe6842  bl 0xf7024      ; 入参 r0=type, r1=index，返回 r0 = image
@          → ip_tramp 直接拿 r0 当 image
@
@   GX9:   0x841BAFC0  bl 0x841BA9EC ; 入参 r0 = **结构指针**（不是 type/index）
@          builder 内部自己算 image，且**返回时不设 r0**
@          → trampoline 必须自己取 image
@
@ image 的取法（与 builder 内部完全一致，见 0x841BA9EC）：
@
@   0x841BA9F0  add.w r4, r0, #0xd8      ; r4 = 结构 + 0xd8
@   0x841BA9FC  ldr.w r1, [r4, #0x2e8]   ; r1 = 索引
@   0x841BAA02  movs  r0, #1             ; kind = 1
@   0x841BAA04  bl    0x8405056c        ; → r0 = image 指针
@   0x841BAA20  movw  r2, #0x210c        ; image 大小
@   0x841BAA26  mov   r0, sb             ; dst = image
@   0x841BAA28  blx   0x841B4d0c        ; memcpy(image, src, 0x210c)
@
@ 所以 trampoline 用**同一个函数**再取一次指针即可（0x8405056C 是纯查表，无副作用）：
@   image = 0x8405056C(1, [[struct + 0xd8] + 0x2e8])
@
@ 调用现场（0x841BAFA6 函数体内，进入 hook 点时）：
@   r4 = 结构指针
@   r0 = r4（0x841BAFBE mov r0, r4）
@   r5, r6 = 其它缓冲，调用者之后还要用 → 必须原样恢复
@
@ 布局（基址 B）：
@   B+0x000   代码
@   B+0x0??   字面量：ip_edit 回调地址（NOVA 启动时写入）
@
@ ⛔ 2026-12-06 更正：**本文件已被 port/gx9_cube.c 的 C 版 gx9_ip_tramp() 取代**。
@    当前 GX9_auto.bin / GX9_cube.bin 里 0x84759000 处的字节由 tools/gx9_cbuild.py
@    编译那个 C 版生成，不是由 tools/gx9_tramp.py 从本文件生成。契约相同，但有两点不同：
@      - C 版直接内联调用 gx9_ip_edit()，**没有** ip_edit_cb 间接调用；
@        反汇编里 `ldr r1,[0x8475bde8] / cmp #0 / it eq / popeq {r4,r5,r7,pc}`
@        对应的是源码的 `if (!g_ready) return;`，不是「回调未注册」。
@      - 返回是 `pop.w {r4,r5,r7,lr}` 后 `b.w <lut3d_apply_packed>`（尾调用）。
@    本 .s 保留作设计记录；**别照它改字节**。

.syntax unified
.thumb

@ ============================================================================
@ 常量（GX9 运行时地址）
@ ============================================================================
.equ BUILDER,        0x841BA9EC      @ 原被替换的 builder
.equ GET_IMAGE,      0x8405056C      @ (kind, idx) -> 指针；kind=1 走 base+idx*0x210C
.equ STRUCT_FIELDS,  0x000000D8      @ 结构指针 + 0xd8 = 字段基址
.equ IMAGE_IDX_OFF,  0x000002E8      @ [字段基址 + 0x2e8] = image 索引
.equ IMAGE_KIND,     1               @ 与 builder 一致
.equ IMAGE_SIZE,     0x0000210C      @ 仅供文档参考，trampoline 不用

@ ============================================================================
@ 代码
@ ============================================================================
    .section .text
    .global gx9_ip_tramp
    .thumb_func
gx9_ip_tramp:
    @ 保存调用者要用的寄存器（r4/r5/r6 在 0x841BAFA6 后续仍被引用）
    push    {r4, r5, r6, lr}

    @ r5 = 结构指针（进入时 r4 就是它）
    mov     r5, r4

    @ 复现 builder 的 image 取法
    add.w   r4, r4, #0xd8           @ r4 = 结构 + 0xd8
    ldr.w   r1, [r4, #0x2e8]        @ r1 = image 索引
    movs    r0, #1                  @ kind = 1
    bl      GET_IMAGE               @ r0 = image 指针
    mov     r6, r0                  @ r6 = image（暂存）

    @ 调用原 builder（它会 memcpy 内容进 image）
    mov     r0, r5
    bl      BUILDER

    @ 让 NOVA 改写 image
    mov     r0, r6                  @ r0 = image
    movs    r1, #0                  @ r1 = type（GX9 无 type 概念，固定 0）
    ldr     r3, =ip_edit_cb
    ldr     r3, [r3]
    blx     r3

    @ 恢复并返回
    pop     {r4, r5, r6, pc}

    .align 2
ip_edit_cb:
    .word 0                         @ NOVA 启动时写入 ip_edit 的运行时地址（Thumb，带 bit0）
