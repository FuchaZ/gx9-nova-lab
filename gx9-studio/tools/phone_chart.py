"""Generate a standalone phone reference from the same RGB constants used on camera."""
import re,sys,json
from pathlib import Path
s=Path('src/gx9_grade.c').read_text().split('const u8 g_cc24_rgb[24][3] = {')[1].split('};')[0]
rgb=[list(map(int,p)) for p in re.findall(r'\{\s*(\d+),\s*(\d+),\s*(\d+)\}',s)]
assert len(rgb)==24
Path(sys.argv[1]).write_text('''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="dark">
<title>NOVA GX9 · 手机对照色卡</title>
<style>
*{box-sizing:border-box}body{margin:auto;background:#0e1014;color:#f2f4f8;max-width:690px;font:16px/1.6 system-ui;padding:5vh 4vw}header,nav{display:flex;justify-content:space-between;align-items:center}b{color:#d7ad61;letter-spacing:.08em}small,p{color:#a6afbe}h1{font-size:24px;margin:.75em 0}section{background:#17191e;padding:4%;border-radius:14px}main,#gray{display:grid;grid-template-columns:repeat(6,1fr);gap:1.6%;aspect-ratio:372/214}button{font:inherit;color:inherit;background:#282d36;border:0;border-radius:6px;cursor:pointer;padding:.4em .85em}main button{border-radius:2px;padding:0}main button:focus-visible{outline:2px solid white}#gray{margin:5% 0;gap:0;grid-template-columns:repeat(16,1fr);aspect-ratio:368/24}output{font-variant-numeric:tabular-nums}nav{margin-top:16px}p{font-size:14px}summary{margin-top:20px}main.zoom button{display:none}main.zoom .on{display:block;grid-area:1/1/2/7;height:100%}main.zoom{grid-template-rows:100%}
</style>
<header><b>NOVA GX9</b><small>24 COLOR · sRGB</small></header>
<h1>手机对照色卡</h1><section><main id="patches"></main><div id="gray"></div><output id="readout" aria-live="polite"></output></section>
<nav><button id="prev">上一色</button><button id="show">放大</button><button id="next">下一色</button></nav>
<p>点击色块放大，再点一次返回。相机进入「工具 → 屏显校色」，按 SET 查看原色，按 DISP 放大同一编号。</p>
<details open><summary>如何对照</summary><p>关闭手机原彩、护眼、夜览和自动亮度。避开反光，让两块屏幕正对眼睛，先对齐白色亮度。</p><p>先看下方灰阶两端能否分辨，再看第 19–24 块是否偏色。最后用第 1、2 块检查肤色，用第 13–18 块检查饱和度。</p><p>RGB 是参考值。两块屏幕目测接近，仍然无法得出实际色差 ΔE。此页面离线运行。</p></details>
<script>
const rgb=RGBDATA,el=id=>document.getElementById(id),grid=el('patches');
let i=0,zoom=false;
function draw(){[...grid.children].forEach((b,j)=>b.classList.toggle('on',i===j));grid.classList.toggle('zoom',zoom);el('show').textContent=zoom?'全部':'放大';el('readout').textContent='#'+(i+1)+'　 RGB　'+rgb[i].join('  ')}
rgb.forEach((p,j)=>{const b=document.createElement('button');b.style.background='rgb('+p+')';b.ariaLabel='色块 '+(j+1);b.onclick=()=>{i=j;zoom=!zoom;draw()};grid.append(b)});
for(let j=0;j<16;j++){const b=document.createElement('div');b.style.background='rgb('+[j*17,j*17,j*17]+')';el('gray').append(b)}
el('prev').onclick=()=>{i=(i+23)%24;draw()};el('next').onclick=()=>{i=(i+1)%24;draw()};el('show').onclick=()=>{zoom=!zoom;draw()};draw()
</script></html>'''.replace('RGBDATA',json.dumps(rgb)))
