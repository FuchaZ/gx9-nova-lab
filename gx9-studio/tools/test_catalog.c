#define GX9_HOST_TEST
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "gx9_catalog.h"
#include "gx9_groups.h"
static int closes,fail,opens;
int gx9_volume(int drive,void **v){assert(!drive);*v=&closes;return 0;}
int gx9_find_end(int h,int h2){assert(h==3&&h2==4);closes++;return 0;}
void *fw_fopen(const char *path,const char *mode){
    assert(!strcmp(mode,"r"));return !strcmp(path,"A:\\LUTS\\16.CUB")?&opens:NULL;
}
int fw_fclose(void *p){assert(p==&opens);opens++;return 0;}
int gx9_find(void *v,gx9_find_args *a,int *h,void *buf,int *count,u32 arg,int *h2){
    assert(v==&closes && !buf && !arg && a->limit==0 && a->flags==3);
    assert(!strcmp(a->pattern,closes%2?"\\LUTS\\*.*":"\\LUTS\\*"));
    *h=3;*h2=4;
    if(fail || !(closes%2))return fail;
    const char *items[]={"Street 1.cUbE","A:\\LUTS\\street 1.cube","z.CUB","._tmp.cube","abc.txt","a.cube","foo.cube","dir.cube","1.CUB.cube","readme.cube.txt","no:C.cube"};
    for(unsigned i=0;i<sizeof(items)/sizeof(*items);i++){
        u8 e[96]={0};strcpy((char*)e+13,items[i]);
        if(i==6)e[88]=2;
        if(i==7)e[88]=16;
        assert(a->callback(e,NULL));(*count)++;
    }
    u8 e[96]={0};memset(e+13,'x',63);memcpy(e+71,".cube",5);
    assert(a->callback(e,NULL));
    return fail;
}
int main(void){
    fail=3;assert(gx9_read_directory()==-1 && catalog_count==0 && closes==2);
    fail=0;assert(gx9_read_directory()==4 && closes==4);
    for(int i=1;i<=16;i++){
        char s[18];snprintf(s,sizeof s,"%d.CUB.cube",i);gx9_probe_numbered(s,strlen(s));
        snprintf(s,sizeof s,"%d.CUB",i);gx9_probe_numbered(s,strlen(s));
    }
    gx9_sort_catalog();
    assert(opens==1 && catalog_count==5 && !strcmp(g_cube_paths[1]+8,"16.CUB") && !strcmp(g_cube_paths[3]+8,"Street 1.cUbE"));
    for(int i=1;i<90;i++){
        char s[16];snprintf(s,sizeof s,"File-%d.cube",i);gx9_catalog_add(s,strlen(s));
    }
    assert(catalog_count==GX9_DIR_CAP);
    assert(GX9_DIR_CAP==64);
    group_file f={.magic=0x31505247,.shortcut=1,.name={"FILM"}};
    for(u32 k=1;k<=24;k++)assert(group_toggle(f.ids[0],k));
    assert(!group_toggle(f.ids[0],25));assert(group_toggle(f.ids[0],4));
    assert(group_has(f.ids[0],4)<0);
    f.checksum=group_hash((u8*)&f,sizeof(f)-4);assert(group_valid(&f));
    group_erase(&f,0);assert(!f.shortcut && !f.name[0][0] && group_has(f.ids[0],3)<0 && !group_valid(&f));
    /* Test exFAT raw_rec collector with real SD card long filenames & AppleDouble files */
    catalog_count=0;
    const char *exfat_items[]={
        "\\LUTS\\._1.CUB.cube","\\LUTS\\1.CUB.cube","\\LUTS\\5207E V3.cube",
        "\\LUTS\\5219T V2 Plady.cube","\\LUTS\\CCV2-Plady.cube","\\LUTS\\CNV2-Plady.cube",
        "\\LUTS\\GR3-N-V3 Plady.cube","\\LUTS\\Gold200.cube","\\LUTS\\SUBDIR"
    };
    for(unsigned i=0;i<sizeof(exfat_items)/sizeof(*exfat_items);i++){
        u8 raw[576]={0};
        strcpy((char*)raw,exfat_items[i]);
        raw[0x210]=(i==8)?0x10u:0x20u;
        assert(gx9_collect_raw(raw));
    }
    assert(catalog_count==7);
    gx9_sort_catalog();
    assert(!strcmp(g_cube_paths[0],"A:\\LUTS\\1.CUB.cube"));
    assert(!strcmp(g_cube_paths[1],"A:\\LUTS\\5207E V3.cube"));
    assert(!strcmp(g_cube_paths[2],"A:\\LUTS\\5219T V2 Plady.cube"));
    assert(!strcmp(g_cube_paths[6],"A:\\LUTS\\GR3-N-V3 Plady.cube"));
    puts("PASS directory, exFAT raw_rec, numbered fallback, sorting, bounds, groups, checksum");
}
