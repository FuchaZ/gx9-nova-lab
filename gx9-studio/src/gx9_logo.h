#pragma once
/* Wordmark on a 540:112 grid, plus the raised red L badge. */
static inline int gx9_logo_sample(int x,int y)
{
    int a=x-507,b=y-32;
    if(a*a+b*b<=31*31) {
        if((x>=498&&x<=504&&y>=12&&y<=47)||(y>=42&&y<=47&&x>=498&&x<524))return 0;
        return 2;
    }
    if(x<0||y>=112||y<18)return 0;
    if(x<90)return x<21||y>=97;
    if(y<40)return 0;
    if(x>=100&&x<198){
        int k=x<149?x-100:197-x;
        if(y>=96&&k<16&&(16-k)*(16-k)+(96-y)*(96-y)>256)return 0;
        return k<18||y>=98;
    }
    if(x>=215&&x<327){
        int k=x<271?x-215:326-x;
        if(k<17)return 1;
        int d=5*(y-40)-8*k;
        return d>=-135 && d<=4;
    }
    if(x>=346&&x<364)return 1;
    if(x>=377&&x<480){
        int u=x-377, v=y-40;
        int t=10*(u<52?u:102-u)-11*(v<36?v:71-v);
        return t>=0&&t<=228;
    }
    return 0;
}
