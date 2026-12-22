#define main gx9_host_suite
#include "test_host.c"
#undef main
int main(int argc,char **argv){
 assert(argc==2);
 u32 lut[729];char t[32]={0};
 int rc=gx9_cube_load_hw(argv[1],lut,0,t);
 printf("cube rc=%d title=%s\n",rc,t);assert(!rc);
 gx9_cal_t c={0};
 for(int i=0;i<24;i++){
  const u8 *p=g_cc24_rgb[i];u32 target=((u32)p[0]<<24)|(p[1]<<16)|(p[2]<<8)|255u;
  assert(cal_rgb(&c,p[0],p[1],p[2])==target);
  for(int j=0;j<15;j++){
   for(int n=-50;n<=50;n++){
    c.v[j]=n;c.original=1;assert(cal_rgb(&c,p[0],p[1],p[2])==target);
    c.original=0;assert((cal_rgb(&c,p[0],p[1],p[2])&255)==255);
   }
   cal_reset(&c);
  }
 }
 return 0;
}
