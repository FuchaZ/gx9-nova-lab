#pragma once
#include "../sdk/gx9.h"
#define GRP_KEYS "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_"
typedef struct {
    u32 magic, shortcut;
    char name[4][13];
    u32 ids[4][24];
    u32 checksum;
} group_file;
typedef struct {
    group_file data;
    u8 row, action, editing, key, confirm, count, pos, member;
    u8 pane;          /* 0 = Left 4-category list, 1 = Right SD LUT checklist */
    u8 lut_row;       /* Selected SD LUT index in right checklist */
    u8 lut_scroll;    /* Scroll offset for right checklist */
    u8 lut_count;     /* Total SD LUTs available to assign (0..24) */
    char edit[13];
    const char *labels[24];
    u8 slots[24];
    const char *lut_names[24];
    u8 lut_in_grp[24];
    u8 grp_counts[4];
} group_view;
static inline u32 group_hash(const u8 *p,u32 n) {
    u32 h=2166136261u;
    while(n--)h=(h^*p++)*16777619u;
    return h?h:1;
}
static inline int group_has(const u32 *ids,u32 id){
    if(id)for(int k=0;k<24;k++)if(ids[k]==id)return k;
    return -1;
}
static inline int group_toggle(u32 *ids,u32 id){
    if(!id)return 0;
    int k=group_has(ids,id);
    if(k>=0){ids[k]=0;return 1;}
    for(k=0;k<24;k++)if(!ids[k]){ids[k]=id;return 1;}
    return 0;
}
static inline void group_erase(group_file *f,int row){
    f->name[row][0]=0;
    for(int j=0;j<24;j++)f->ids[row][j]=0;
    if(f->shortcut==(u32)row+1)f->shortcut=0;
}
static inline int group_valid(const group_file *f){
    if(f->magic!=0x31505247 || f->shortcut>4 || f->checksum!=group_hash((const u8*)f,sizeof(*f)-4))return 0;
    for(int j=0;j<4;j++)if(f->name[j][12])return 0;
    return 1;
}
