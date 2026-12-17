#define GX9_HOST_TEST
#include <stdio.h>
#include <assert.h>
#include <string.h>
#include "gx9_hist.h"
int main(int argc,char **argv){
    assert(argc==3);
    u16 buf[(HIST_END-HIST_START)/2],orig[(HIST_END-HIST_START)/2];
    FILE *f=fopen(argv[1],"rb");assert(f);
    assert(!fseek(f,HIST_START-0x047f0000,SEEK_SET));
    assert(fread(orig,1,sizeof orig,f)==sizeof orig);fclose(f);
    memcpy(buf,orig,sizeof orig);
    for(unsigned j=0;j<HIST_N;j++){
        buf[hist_sites[j].off]^=1;
        assert(gx9_hist_apply(buf,1)<0);
        buf[hist_sites[j].off]^=1;
        assert(!memcmp(buf,orig,sizeof orig));
    }
    buf[1]^=1;assert(gx9_hist_apply(buf,1)<0);buf[1]^=1;
    assert(gx9_hist_apply(buf,1)==HIST_N && !gx9_hist_apply(buf,1));
    f=fopen(argv[2],"wb");assert(f);
    assert(fwrite(buf,1,sizeof buf,f)==sizeof buf);fclose(f);
    assert(gx9_hist_apply(buf,0)==HIST_N && !memcmp(buf,orig,sizeof orig));
    puts("PASS histogram signature, refusal, idempotence and complete restore");
}
