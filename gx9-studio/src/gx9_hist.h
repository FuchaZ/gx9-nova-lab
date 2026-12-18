#pragma once
#include "../sdk/gx9.h"
/* Experimental native 64-bin histogram, GX9 1.5. No changes to shared
 * drawing code, frame buffers, horizontal bins or exposure calculations. */
#define HIST_START 0x048c2e68u
#define HIST_END 0x048c4350u
#define HIST_SIG 0x26d481adu
typedef struct { u16 off, before, after; } hist_site;
static const hist_site hist_sites[]={
    {(0x048c2e92u-HIST_START)/2,0x38fa,0x3881}, /* inverse Y span = H - 49 - 80 */
    {(0x048c3c0cu-HIST_START)/2,0x900c,0x2040}, /* keep width 128, set height 64 before storing it */
    {(0x048c3c0eu-HIST_START)/2,0x2040,0x900c}, /* registration height at sp+48, width at sp+40 unchanged */
    {(0x048c3d14u-HIST_START)/2,0x38fa,0x3881}, /* forward Y span matches inverse */
    {(0x048c3d3eu-HIST_START)/2,0x38c9,0x3850}, /* reserve 76 scaled rows and frame clearance */
    {(0x048c3e56u-HIST_START)/2,0x0180,0x0140}, /* vertical collision edge */
    {(0x048c3e5eu-HIST_START)/2,0x3886,0x3846}, /* height + 6 */
    {(0x048c3e84u-HIST_START)/2,0x0180,0x0140}, /* vertical collision edge */
    {(0x048c3e8cu-HIST_START)/2,0x3886,0x3846}, /* height + 6 */
    {(0x048c3eb2u-HIST_START)/2,0x0180,0x0140}, /* vertical collision edge */
    {(0x048c3ec0u-HIST_START)/2,0x3886,0x3846}, /* height + 6 */
    {(0x048c3fc2u-HIST_START)/2,0x0144,0x0124}, /* down arrow y + 36 */
    {(0x048c4006u-HIST_START)/2,0x3040,0x3020}, /* left arrow */
    {(0x048c404cu-HIST_START)/2,0x3040,0x3020}, /* right arrow */
    {(0x048c40b8u-HIST_START)/2,0x2040,0x2020}, /* frame, single scale */
    {(0x048c40ceu-HIST_START)/2,0x2040,0x2020}, /* frame, double scale */
    {(0x048c4294u-HIST_START)/2,0x2040,0x2020}, /* baseline, single scale */
    {(0x048c42a8u-HIST_START)/2,0x2080,0x2040}, /* baseline, double scale */
    {(0x048c42beu-HIST_START)/2,0x2c01,0x0840}, /* lsrs r0,r0,#1 after stock clamp to 64 */
    {(0x048c42c2u-HIST_START)/2,0xd005,0x1e60}, /* subs r0,r4,#1 after saving result in r8 */
    {(0x048c42c4u-HIST_START)/2,0x2c02,0x2801}, /* cmp r0,#1 */
    {(0x048c42c6u-HIST_START)/2,0xd003,0xd903}, /* bls 42d0 for modes 1 and 2, others double as before */
};
#define HIST_N (sizeof hist_sites/sizeof hist_sites[0])
static int gx9_hist_apply(volatile u16 *code,int enable){
    u32 sig=2166136261u,k=0;
    int before=0,after=0;
    for(u32 j=0;j<(HIST_END-HIST_START)/2;j++){
        u16 v=code[j];
        if(k<HIST_N && j==hist_sites[k].off){
            const hist_site *s=&hist_sites[k++];
            if(v==s->before)before++;else if(v==s->after)after++;else return -1;
            v=s->before;
        }
        sig=(sig^v)*16777619u;
    }
    if(k!=HIST_N || sig!=HIST_SIG || (before && after))return -1;
    if(enable ? after : before)return 0;
    for(k=0;k<HIST_N;k++){
        const hist_site *s=&hist_sites[k];
        code[s->off]=enable?s->after:s->before;
    }
    return HIST_N;
}
