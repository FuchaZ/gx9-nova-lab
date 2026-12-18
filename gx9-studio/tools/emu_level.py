"""Offline only. Pass postboot1.bin and a fresh test_level output slice.
Execute both original level functions with external graphics/viewport APIs stubbed.
Requires unicorn 2.x. No camera or display memory is accessed.
"""
import struct, sys, itertools
from pathlib import Path
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_HOOK_CODE
from unicorn.arm_const import (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2,
    UC_ARM_REG_R3, UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_PC, UC_CPU_ARM_CORTEX_A7)

base=0x047f0000
original=Path(sys.argv[1]).read_bytes()
edited=Path(sys.argv[2]).read_bytes()
assert len(edited)==0x48a58d2-0x48a4fd4
state,display=struct.unpack_from('<II',original,0x48a5654-base)
stack=0x1010000
stop=0x1000000
rect,line,icon,companion=0x48cf9b4,0x48cfda4,0x48d0f02,0x48cfd62
def machine(patched):
    u=Uc(UC_ARCH_ARM,UC_MODE_THUMB)
    u.ctl_set_cpu_model(UC_CPU_ARM_CORTEX_A7)
    u.mem_map(base,0x500000)
    u.mem_write(base,original)
    if patched:u.mem_write(0x48a4fd4,edited)
    u.mem_map(0x7fd0000,0x10000)
    u.mem_map(stop,0x10000)
    def stub(cpu,a,size,data):
        args=tuple(cpu.reg_read(r) for r in (UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3))
        extra=struct.unpack('<II',cpu.mem_read(cpu.reg_read(UC_ARM_REG_SP),8))
        if a==0x48c5980:cpu.mem_write(args[2],struct.pack('<4H',0,720,0,480))
        if a in (rect,line,icon,companion):calls.append((a,args,extra))
        cpu.reg_write(UC_ARM_REG_R0,{0x48a5258:1,0x48d3e6a:720,0x48d2be4:200,
            0x48d2e66:268,0x48cfed6:wide,0x48e1826:mirror}.get(a,0))
        cpu.reg_write(UC_ARM_REG_PC,cpu.reg_read(UC_ARM_REG_LR))
    for a in (0x48a5258,0x48afa38,0x48c5980,rect,line,icon,companion,0x48cfed6,0x48d2be4,
              0x48d2e66,0x48d372e,0x48d3e6a,0x48e1826,0x491a3e4,0x491a500,0x491a556,
              0x491a5e0,0x491a61c,0x491a668):
        u.hook_add(UC_HOOK_CODE,stub,begin=a,end=a)
    def run(ori,roll,pitch):
        global calls
        calls=[]
        u.mem_write(state+0x7c9,struct.pack('<Bhh',ori,roll,pitch))
        u.mem_write(display,b'\x10')
        u.reg_write(UC_ARM_REG_SP,stack)
        u.reg_write(UC_ARM_REG_LR,stop|1)
        u.emu_start(0x48a535d,stop,count=200000)
        assert u.reg_read(UC_ARM_REG_PC)==stop and u.reg_read(UC_ARM_REG_SP)==stack
        return calls
    return run
before,after=machine(False),machine(True)
n=0
for (ori,offset),wide,mirror,angle,pitch in itertools.product(
    [(1,0),(3,1800),(6,900),(8,-900)],(0,1),(0,1),(-410,-100,0,120,430),(-120,0,75)):
    roll=offset+angle
    if roll>1800:roll-=3600
    a=before(ori,roll,pitch)
    b=after(ori,roll,pitch)
    assert len([c for c in a if c[0]==icon and c[2][0]==230])==1
    assert len([c for c in a if c[0]==rect and c[2][0]==230])==2
    keep=[c for c in a if c[0] not in (icon,companion) and c[2][0]!=230]
    assert len(a)==len(keep)+4 and b==keep,(ori,roll,pitch,len(a),len(b))
    assert {236,7 if angle==0 else 6} <= {c[2][0] for c in b}
    n+=1
print('PASS',n,'ARM comparisons: background glyph pair and two E6 rectangles skipped, remaining draw calls identical')
