#pragma once
#include "../sdk/gx9.h"
#define GX9_PATH_SIZE 64u
#define GX9_DIR_CAP 64u
/* MC282 0151. 03f9bf9c copies the full path (13..75), a truncated
 * 8.3 leaf at 0..11 and attributes at 88. Both 03f9c08c and 03f9c2cc
 * dispatch this record. Never do I/O while the directory lock is held. */
typedef struct {
    const char *pattern;
    u16 flags,limit;
    u32 reserved;
    int (*callback)(const u8 *,u32 *);
    u32 user;
} gx9_find_args;
#ifndef GX9_HOST_TEST
_Static_assert(sizeof(gx9_find_args)==20,"GX9 directory ABI");
#endif
FW(int, gx9_volume,0x04179b28u,int,void **);
FW(int, gx9_find,0x041796d0u,void *,gx9_find_args *,int *,void *,int *,u32,int *);
FW(int, gx9_find_end,0x0417984au,int,int);
FW(void *, gx9_opendir,0x040ebf14u,const char *);
FW(int, gx9_closedir,0x040ebfd0u,void *);
FW(int, gx9_exfat_next,0x03feff88u,void *,u8 *);
FW(int, gx9_dir_valid,0x04177beeu,void *,int);
FW(int, gx9_sem_lock,0x041b1dacu,u32);
FW(int, gx9_sem_unlock,0x041b4c74u,u32);
static char g_cube_paths[GX9_DIR_CAP][GX9_PATH_SIZE];
static u32 catalog_count;
static u8 ascii_fold(u8 c){return c>='A'&&c<='Z'?c+32:c;}
static int path_order(const char *a,const char *b){
    while(*a && ascii_fold(*a)==ascii_fold(*b)){a++;b++;}
    return (int)ascii_fold(*a)-(int)ascii_fold(*b);
}
static int gx9_catalog_add(const char *name,u32 n){
    if(n<5 || n+8>=GX9_PATH_SIZE || name[0]=='.' || catalog_count>=GX9_DIR_CAP)return 0;
    u32 k=n-(ascii_fold(name[n-1])=='e');
    if(name[k-4]!='.'||ascii_fold(name[k-3])!='c'||ascii_fold(name[k-2])!='u'||ascii_fold(name[k-1])!='b')return 0;
    for(u32 j=0;j<n;j++)if((u8)name[j]<32 || name[j]=='/'||name[j]=='\\'||name[j]==':')return 0;
    for(u32 i=0;i<catalog_count;i++)if(!path_order(g_cube_paths[i]+8,name))return 0;
    char *p=g_cube_paths[catalog_count++];
    for(u32 j=0;j<8;j++)p[j]="A:\\LUTS\\"[j];
    for(u32 j=0;j<n;j++)p[8+j]=name[j];
    p[8+n]=0;return 1;
}
static void gx9_probe_numbered(const char *name,u32 n){
    if(!gx9_catalog_add(name,n))return;
    void *f=fw_fopen(g_cube_paths[catalog_count-1],"r");
    if(f)fw_fclose(f);else catalog_count--;
}
static void gx9_sort_catalog(void){
    for(u32 i=1;i<catalog_count;i++){
        for(u32 k=i;k>0 && path_order(g_cube_paths[k-1],g_cube_paths[k])>0;k--){
            for(u32 j=0;j<GX9_PATH_SIZE;j++){
                char t=g_cube_paths[k][j];
                g_cube_paths[k][j]=g_cube_paths[k-1][j];g_cube_paths[k-1][j]=t;
            }
        }
    }
}
static u32 catalog_visits;
static int gx9_collect(const u8 *entry,u32 *ctx){
    (void)ctx;
    if(!entry || ++catalog_visits>512 || catalog_count>=GX9_DIR_CAP)return 0;
    if(entry[88]&0x1e)return 1;
    const char *p=(const char*)entry+13;
    u32 i=0,b=0;
    while(i<63 && p[i]){if(p[i]=='\\'||p[i]=='/')b=i+1;i++;}
    if(i<63 && i>b)gx9_catalog_add(p+b,i-b);

    return catalog_count<GX9_DIR_CAP;
}
static int gx9_collect_raw(const u8 *raw){
    if(!raw || catalog_count>=GX9_DIR_CAP)return 0;
    u16 attr=(u16)raw[0x210u]|((u16)raw[0x211u]<<8);
    if(attr&0x1eu)return 1;
    const char *p=(const char*)raw;
    u32 i=0,b=0;
    while(i<512u && p[i]){if(p[i]=='\\'||p[i]=='/')b=i+1u;i++;}
    if(i<512u && i>b)gx9_catalog_add(p+b,i-b);
    return catalog_count<GX9_DIR_CAP;
}
static int gx9_read_directory(void){
    catalog_count=0;
#ifndef GX9_HOST_TEST
    if(*(volatile u16*)GX9_VERSION_WORD_ADDR!=0x151 ||
       *(volatile u32*)0x04179b28u!=0x4301f24au ||
       *(volatile u32*)0x041796d0u!=0x4fffe92du ||
       *(volatile u16*)0x0417984au!=0xb57cu ||
       *(volatile u32*)0x03f9bf9cu!=0x223fb570u)return -1;
#endif
    void *volume=0;
    if(gx9_volume(0,&volume)||!volume)return -1;
#ifndef GX9_HOST_TEST
    /* exFAT (fs_type == 16 at vol+0xef4): Panasonic's gx9_find (0x03fe222a)
     * strictly rejects >8.3 names, dropping every .cube (4-char ext) and LFN.
     * Read exFAT entries directly via opendir + 0x03feff88 + closedir instead. */
    if(*(const volatile u16*)((const u8*)volume+0xef4u)==16u &&
       *(volatile u32*)0x040ebf14u==0xb096b570u &&
       *(volatile u32*)0x040ebfd0u==0x2400b570u &&
       *(volatile u32*)0x03feff88u==0x4ff3e92du &&
       *(volatile u32*)0x04177beeu==0x0004b5f0u &&
       *(volatile u32*)0x041b1dacu==0x2801b510u &&
       *(volatile u32*)0x041b4c74u==0x2801b510u){
        void *dir=gx9_opendir("A:\\LUTS");
        if(!dir)return 0;
        if(gx9_dir_valid(dir,1)==0){
            void *drv_info=*(void *const *)((const u8*)dir+0x610u);
            if(drv_info){
                u16 drv=*(const volatile u16*)drv_info;
                if(drv<2u){
                    u32 raw_words[576u/4u];
                    for(u32 visits=0;visits<512u && catalog_count<GX9_DIR_CAP;visits++){
                        if((gx9_sem_lock((u32)drv+0xd7u)&0xffffu)!=0u)break;
                        int rc=gx9_exfat_next(dir,(u8*)raw_words);
                        gx9_sem_unlock((u32)drv+0xd7u);
                        if(rc!=0)break;
                        gx9_collect_raw((const u8*)raw_words);
                    }
                }
            }
        }
        gx9_closedir(dir);
        return (int)catalog_count;
    }
#endif
    /* Callback-only traversal (FAT32 fallback). Zero length selects the
     * firmware's unbounded mode, so impose a separate visit budget in the callback. */
    static const char *const patterns[]={"\\LUTS\\*","\\LUTS\\*.*"};
    for(int pass=0;pass<2 && !catalog_count;pass++){
        int h=0,h2=0,count=0;
        catalog_visits=0;
        gx9_find_args a={patterns[pass],3,0,0,gx9_collect,0};
        int rc=gx9_find(volume,&a,&h,0,&count,0,&h2);
        gx9_find_end(h,h2);
        if(rc && rc!=0xa508 && !catalog_count && pass)return -1;
    }
    return (int)catalog_count;
}
