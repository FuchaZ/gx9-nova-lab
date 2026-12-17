#pragma once
/* Optional rescue list for filesystems returning short aliases only. */
static void gx9_index_read(void){
    void *f=fw_fopen("A:\\GX9LUT.TXT","r");
    if(!f)return;
    char name[56];u8 buf[128];u32 n=0;
    for(int block=0;block<12 && catalog_count<GX9_DIR_CAP;block++){
        u32 got=fw_fread(buf,sizeof(buf),f);
        if(!got || got>sizeof(buf))break;
        for(u32 j=0;j<got;j++){
            if(buf[j]=='\n'||buf[j]=='\r'){
                if(n && n<sizeof(name)){
                    name[n]=0;
                    gx9_probe_numbered(name,n);
                }
                n=0;
            }else if(n<sizeof(name))name[n++]=buf[j];
        }
    }
    fw_fclose(f);
}
