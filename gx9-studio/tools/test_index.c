#define GX9_HOST_TEST
#include <stdio.h>
#include <string.h>
#include <assert.h>
#include "gx9_catalog.h"
#include "gx9_index.h"
static const char *dir;
void *fw_fopen(const char *path,const char *mode){
    if(!strcmp(path,"A:\\GX9LUT.TXT"))return fopen("out/GX9LUT.TXT",mode);
    assert(!strncmp(path,"A:\\LUTS\\",8));
    char p[512];snprintf(p,sizeof p,"%s/%s",dir,path+8);return fopen(p,mode);
}
int fw_fclose(void *f){return fclose(f);}
u32 fw_fread(void *p,u32 n,void *f){return fread(p,1,n,f);}
int main(int argc,char **argv){
    assert(argc==2);dir=argv[1];
    gx9_index_read();gx9_index_read();gx9_sort_catalog();
    assert(catalog_count==3);
    for(int i=0;i<3;i++)puts(g_cube_paths[i]);
}
