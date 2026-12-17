"""Exercise only local arithmetic blocks. Never call camera drivers."""
import sys,struct
from pathlib import Path
from unicorn import Uc,UC_ARCH_ARM,UC_MODE_THUMB
from unicorn.arm_const import *
u=Uc(UC_ARCH_ARM,UC_MODE_THUMB)
u.ctl_set_cpu_model(UC_CPU_ARM_CORTEX_A7)
u.mem_map(0x48c2000,0x4000)
u.mem_write(0x48c2e68,Path(sys.argv[1]).read_bytes())
sp=0x48c5000
u.reg_write(UC_ARM_REG_SP,sp)
def run(a,b):
    u.emu_start(a|1,b,count=60)
    assert u.reg_read(UC_ARM_REG_PC)==b
def r(n):return u.reg_read(UC_ARM_REG_R0+n)
def w(n,v):u.reg_write(UC_ARM_REG_R0+n,v)
def put(k,v):u.mem_write(sp+k,struct.pack('<I',v))
run(0x48c3c08,0x48c3c16)
assert struct.unpack('<III',u.mem_read(sp+40,12))[::2]==(128,64)
for mode in [0,1,2,3]:
    for level in range(256):
        w(4,mode);w(0,level)
        run(0x48c42b8,0x48c42d0)
        assert r(8)==(min(64,level)//2)*(1 if mode in (1,2) else 2)
for H in [360,480,576]:
    w(0,H);run(0x48c3d14,0x48c3d18);span=r(7)
    w(0,H);run(0x48c2e92,0x48c2e98);assert r(8)==span==H-129
    w(0,H);run(0x48c3d3e,0x48c3d44)
    put(16,49)
    for n in range(116):
        w(7,span);w(9,n);run(0x48c3d8a,0x48c3d9a);run(0x48c3da8,0x48c3db6)
        y=r(5)
        assert y==min(49+n*span//114,H-80) and y+76+2<H,(H,n,y,r(7),r(9),r(0),u.mem_read(sp+32,4))
        w(10,y);w(6,49);w(4,100);w(5,sp+60);w(9,0);w(7,0);w(8,span)
        run(0x48c2ec0,0x48c2ede)
        assert 0<=min(n,114)-r(1)<=1
print("PASS Thumb: 1024 bin cases, 348 forward/inverse Y cases, registration size")
