from pathlib import Path
s=Path('src/gx9_ldr.c').read_text()
a=s.index('        /* Physical front changes values.')
e=s.index('        int adj = lr + dial;',a)+len('        int adj = lr + dial;')
b=s.index('if(g_ui.page==UI_PAGE_STUDIO){',e)+len('if(g_ui.page==UI_PAGE_STUDIO){')
c0=s.index('        } else if(g_ui.page==UI_PAGE_COLOR){',b)
d=s.index('        /* === Page 0:',c0)
c=c0+len('        } else if(g_ui.page==UI_PAGE_COLOR){')
Path('out/route.c').write_text('''#define GX9_HOST_TEST 1
#include "gx9_ui.h"
#include "gx9_live.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
static gx9_ui_state_t g_ui;gx9_effects_t gx9_fx;
#define DIRTY_FULL 1
#define gx9_mark_recipe_edited() ((void)0)
static int clamp_i(int a,int lo,int hi){return a<lo?lo:a>hi?hi:a;}
static void palette_enter(u32 r){(void)r;}
static int route(int fdial,int rdial){
 int lr=0,ud=0,dirty=0,btn_del=0,btn_afae=0,btn_set=0;
'''+s[a:e]+'''
 if (g_ui.page == UI_PAGE_STUDIO) {'''+s[b:c0]+'''} else if (g_ui.page == UI_PAGE_COLOR) {'''+s[c:d]+'''}
 return 100*ud+adj;
}
static void test_decode(void){
 u8 e[0x54],orig[0x54];
 memset(e,0xaf,sizeof e);
 e[0x3d]=1;e[0x3f]=0xff;e[0x40]=2;
 memcpy(orig,e,sizeof e);
 int f=0,r=0;
 gx9_read_dials(e,&f,&r);
 assert(f==2&&r==-1);
 for(unsigned i=3;i<16;i+=4)orig[i]&=~12u;
 orig[0x3d]=orig[0x3f]=orig[0x40]=0;
 for(unsigned i=0x10;i<=0x1c;i+=4)orig[i]=0xa0;
 assert(!memcmp(e,orig,sizeof e));
 memset(e,0,sizeof e);e[0x3d]=5;
 gx9_read_dials(e,&f,&r);
 assert(f==5&&r==0&&e[0x3d]==0);
}
int main(void){
 test_decode();
 for(int i=-1;i<=1;i+=2){
  g_ui.page=UI_PAGE_FINETUNE;
  assert(route(i,0)==i&&route(0,i)==100*i);
  g_ui.page=UI_PAGE_ADJUST;
  assert(route(i,0)==i&&route(0,i)==100*i);
  g_ui.page=UI_PAGE_HOME;g_ui.home_focus=0;
  assert(route(0,i)==0&&g_ui.home_focus==(u32)(i>0?1:HOME_FOCUS_COUNT-1));
  g_ui.home_focus=0;
  route(0,-i);assert(g_ui.home_focus==(u32)(i>0?HOME_FOCUS_COUNT-1:1));
  g_ui.page=UI_PAGE_COLOR;
  for(int k=0;k<3;k++){
   g_ui.fx_row=k;int idx=FX_WHEEL+2*k;
   gx9_fx.value[idx]=gx9_fx.value[idx+1]=0;
   route(i,0);assert(gx9_fx.value[idx]==i&&gx9_fx.value[idx+1]==0);
   route(-i,0);route(0,i);assert(gx9_fx.value[idx]==0&&gx9_fx.value[idx+1]==i);
   route(0,-i);
  }
 }
 puts("PASS menu row/value, home focus, three grading axes and dial decode clearing");
}
''')
