#include <stdio.h>
#include <assert.h>
#include <string.h>
#include "../src/gx9_grade.c"
#include "../src/gx9_diffuse.h"
#include "../src/gx9_grain.c"
#include "../src/gx9_live.h"
#include "../src/gx9_burst.h"
int main(void) {
 capture_guard_t guard={0};
 assert(!gx9_capture_busy(&guard,0,1000,0));
 assert(!gx9_capture_busy(&guard,1,1005,0));
 assert(gx9_capture_busy(&guard,0,1200,0));
 assert(gx9_capture_busy(&guard,1,1205,0));
 assert(gx9_capture_busy(&guard,1,2100,0));
 assert(!gx9_capture_busy(&guard,1,4000,0));
 assert(gx9_capture_busy(&guard,1,6000,1));
 for(int l=0;l<=9;l++){
  int prev=0;
  for(int x=0;x<=16384;x++){
   int y=film_shoulder(x,l);
   assert(y>=prev&&y<=x);
   if(!l)assert(y==x);
   prev=y;
  }
 }
 i8 w[6]={0};
 for(int x=0;x<256;x++) for(int d=-9;d<=9;d++){
  int y=x,b=0,r=0;
  film_color(&y,&b,&r,d,w);
  assert(y==x&&!b&&!r);
 }
 u8 frame[100*108],uv[100*108];
 memset(frame,25,sizeof frame);memset(uv,128,sizeof uv);
 for(int j=30;j<70;j++) memset(frame+j*108+30,255,40);
 gx9_hdf(frame,100,100,108,9,0);
 assert(frame[50*108+29]>25&&frame[50*108+50]==255);
 for(int i=0;i<100;i++) assert(frame[i*108+100]==25);
 uv[48]=154;gx9_chroma_nr(uv,100,100,108);
 assert(uv[48]<154&&uv[49]==128);
 for(int i=1;i<=5;i++)gx9_hdf(frame,i,i,108,9,0);
 static u8 band[2][256*192];
 for(int level=1;level<=9;level++){
  memset(band[0],235,sizeof band[0]);
  memset(band[1],40,sizeof band[1]);
  memset(band[0]+256*191,85,256);
  memset(band[1],85,256);
  gx9_hdf(band[0],256,192,256,level,0);
  gx9_hdf(band[1],256,192,256,level,1);
  assert(!memcmp(band[0]+256*191,band[1],256));
  memset(band[1],40,sizeof band[1]);
  gx9_hdf(band[1],256,192,256,level,0);
  assert(band[1][0]==40);
 }
 puts("PASS HDF seam and next frame reset for all 9 levels");
 int lo=500,hi=0,n=0;
 /* Self-contained scene-EV validation spanning the valid bv/sv/av/tv range */
 for(int i=0;i<16;i++){
  int bv=-1024+i*256, sv=1024+(i%5)*256, av=512+(i%3)*128, tv=768+((i*3)%4)*128;
  int iso=100+i*320;
  gx9_live_exif_t ex={.av_ok=1,.tv_ok=1,.av_apex256=av,.tv_apex256=tv};
  int expect=(bv+sv-av-tv)*3+((bv+sv-av-tv)<0?-128:128);
  expect=expect/256; if(expect<-15)expect=-15; if(expect>15)expect=15;
  int ev=gx9_scene_ev(bv,sv,&ex,99);assert(ev==expect);
  /* invalid pairs must fail closed to fallback */
  ex.av_apex256=-9000; assert(gx9_scene_ev(bv,sv,&ex,42)==42);
  gx9_grain_exposure(ev,(u32)iso,1);
  if(grain_scale<lo)lo=grain_scale;if(grain_scale>hi)hi=grain_scale;n++;
 }
 assert(n==16&&hi>lo);
 /* Negative Sv (rel ISO100) is valid down to -512; out-of-range fails closed. */
 {
  gx9_live_exif_t ex={.av_ok=1,.tv_ok=1,.av_apex256=512,.tv_apex256=2048};
  assert(gx9_scene_ev(512+2048+512,-512,&ex,99)==0);
  assert(gx9_scene_ev(0,-512,&ex,99)==-15);
  assert(gx9_scene_ev(0,-513,&ex,99)==99);
 }
 gx9_grain_exposure(0,100,0); assert(grain_scale==100);
 printf("PASS shoulder, wheels neutral, HDF, chroma and %d synthetic EV samples, grain scale %d..%d\n",n,lo,hi);
}
