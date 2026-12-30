    @ nav_lut_tramp.S -- replaces "bl 0x841BA9EC" at 0x841BAFC0 (the IP builder call).
    @
    @ Contract (see nav_lut_img.c): the hook keeps the builder's r0 (the struct pointer), calls the
    @ real builder through a register branch (0x841BA9EC is ~2 GB away from the payload, so a plain
    @ BL cannot reach it), and then hands the struct pointer to nav_lut_after_build(), which does
    @ the image lookup and the section write.
    @
    @ Only r4 and lr need saving: AAPCS says the builder preserves r4-r11, and the function that
    @ holds the replaced bl (0x841BAFA6) does not look at r0-r3 after it (it pops and tail-calls
    @ 0x840DAD78), so the builder's return registers may be clobbered here.
    .syntax unified
    .thumb
    .text

    .global nav_lut_push_hook
    .thumb_func
nav_lut_push_hook:
    push    {r4, lr}
    mov     r4, r0                      @ struct pointer, needed again after the builder
    ldr     r12, ip_builder
    blx     r12                         @ the firmware's own builder: rebuilds image + clears 0x14E4
    mov     r0, r4
    bl      nav_lut_after_build         @ image = lookup(1, *(struct+0xd8+0x2e8)); nav_lut_apply(image)
    pop     {r4, pc}

    .align  2
ip_builder:
    .word   0x841BA9ED                  @ Thumb bit set for blx
