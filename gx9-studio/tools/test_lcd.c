#define GX9_HOST_TEST
#define GX9_EXPERIMENT
#include <assert.h>
#include <stdio.h>
#include "gx9_lcd.h"
int lcd_values[5]={1,0,0,2,-2},lcd_output;
static int calls;
void gx9_monitor_set(u32 display,u32 id,u32 menu){
    assert(!display && id<5 && !lcd_output);
    int v=(int)menu-(id<3?6:10);
    assert(v>=-5 && v<=5);calls++;lcd_values[id]=v;
}
int main(void){
    gx9_cal_t c={0};lcd_output=1;
    assert(!lcd_control(&c,1) && !c.live && !calls);
    lcd_output=0;assert(lcd_control(&c,1) && c.live && !calls);
    for(int i=0;i<5;i++)c.v[i]=40;
    assert(lcd_control(&c,0) && calls==5 && lcd_values[3]==5);
    assert(cal_rgb(&c,5,10,15)==0x050a0fff);
    c.original=1;assert(lcd_control(&c,0) && lcd_values[4]==-2);
    c.original=0;assert(lcd_control(&c,0) && lcd_values[4]==2);
    lcd_output=1;assert(!lcd_control(&c,1) && c.live && calls==15);
    lcd_output=0;assert(lcd_control(&c,1) && !c.live && calls==20);
    for(int i=0;i<5;i++)assert(lcd_values[i]==c.initial[i]);
    assert(lcd_control(&c,1));lcd_values[0]=0;
    assert(!lcd_control(&c,0) && !c.live && calls==20);
    puts("PASS LCD mock: baseline, A/B, restore, bounds, output switch, external edits");
}
