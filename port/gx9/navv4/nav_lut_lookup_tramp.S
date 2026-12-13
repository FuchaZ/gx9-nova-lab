    @ nav_lut_lookup_tramp.S -- replaces the first 4 bytes of 0x8405056C(kind, idx).
    @
    @ WHY (2026-12-09): GX80's ip_tramp replaces "bl 0xf7024" -- the image LOOKUP -- so every take
    @ is edited.  0x8405056C is the GX9 lookup (address map §2.2).  The builder hook never ran
    @ (lutcalls=0 twice) and the kind=1 image slots read garbage, so this is the remaining candidate.
    @
    @ FIRST FLIGHT WITH THIS HOOK: the camera read the card and then POWERED ITSELF OFF.  One
    @ observation is not proof, so this build isolates the variable: the counter is written in
    @ ASSEMBLY with no call into C, no stack frame and no static state beyond one word.  If a shell
    @ this small still powers the camera off, the hook site itself is unusable; if it survives, the
    @ previous crash came from the C counter (re-entrancy / interrupt context), not from the hook.
    @
    @ The site is 4 bytes, halfword aligned:
    @     0x8405056C  cmp  r0,#9          ; 09 28
    @     0x8405056E  bhs  0x840505A2     ; xx d2   (16-bit conditional: rewritten as ldr+bx,
    @                                               because 58 MB is out of its reach)
    @ Replay = the cmp, then the same two targets the original would pick.
    .syntax unified
    .thumb
    .text

    .global nav_lut_lookup_hook
    .thumb_func
nav_lut_lookup_hook:
    push    {r2, r3, r12, lr}
    ldr     r12, lk_counter
    ldr     r2, [r12]
    adds    r2, #1
    str     r2, [r12]
    pop     {r2, r3, r12, lr}
    cmp     r0, #9                       @ the instruction we displaced
    bhs     1f
    ldr     r12, lookup_tbb              @ 0x84050570 | 1 : the tbb at the original site
    bx      r12
1:  ldr     r12, lookup_ge9              @ 0x840505A2 | 1 : kind >= 9 shares the kind=1 path
    bx      r12

    .align  2
lk_counter: .word g_lk_count
lookup_tbb: .word 0x84050571
lookup_ge9: .word 0x840505A3
