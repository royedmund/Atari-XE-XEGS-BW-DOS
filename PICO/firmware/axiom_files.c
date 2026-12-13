#include "axiom_files.h"
#include "axiom_smf.h"
#include "ff.h"
#include <stdio.h>
#include <string.h>
/* Reserved temporary names. Never remove pre-existing recovery files. */
#define TEMP "0:/MIDI/AXSAVE.TMP"
#define BACKUP "0:/MIDI/AXSAVE.BAK"
static uint8_t bytes[AXSMF_MAX];
static axiom_seq scratch;
unsigned axfile_open(axiom_seq *q,const char *path){
    FIL f;UINT got=0;
    if(f_open(&f,path,FA_READ)!=FR_OK)return AXF_IO;
    FSIZE_t n=f_size(&f);
    if(!n||n>sizeof bytes){f_close(&f);return AXF_FORMAT;}
    FRESULT rc=f_read(&f,bytes,(UINT)n,&got),closed=f_close(&f);
    if(rc!=FR_OK||closed!=FR_OK||got!=n)return AXF_IO;
    if(!axsmf_decode(&scratch,bytes,got))return AXF_FORMAT;
    scratch.loop=q->loop;*q=scratch;return AXF_OK;
}
unsigned axfile_save(axiom_seq *q,char path[24],bool overwrite){
    FILINFO info;FIL f;UINT done=0;
#if FF_USE_LFN
    char full[sizeof info.fname+8];
#else
    char full[24];
#endif
    const char *dest=path;
    if(q->state!=AX_READY||!q->count)return AXF_EMPTY;
    size_t n=axsmf_encode(q,bytes,sizeof bytes);if(!n)return AXF_FORMAT;
    if(f_stat(TEMP,&info)!=FR_NO_FILE||f_stat(BACKUP,&info)!=FR_NO_FILE)return AXF_RECOVERY;
    if(overwrite){
        if(f_stat(path,&info)!=FR_OK||(info.fattrib&(AM_DIR|AM_RDO)))return AXF_NAME;
        if(strlen(info.fname)+9>sizeof full)return AXF_NAME;
        memcpy(full,"0:/MIDI/",8);strcpy(full+8,info.fname);dest=full;
    }else{
        bool found=false;
        for(unsigned i=1;i<=9999;i++){
            snprintf(path,24,"0:/MIDI/TAKE%04u.MID",i);
            FRESULT rc=f_stat(path,&info);
            if(rc==FR_NO_FILE){found=true;break;}
            if(rc!=FR_OK)return AXF_IO;
        }
        if(!found)return AXF_NAME;
    }
    if(f_open(&f,TEMP,FA_WRITE|FA_CREATE_NEW)!=FR_OK)return AXF_IO;
    FRESULT wr=f_write(&f,bytes,(UINT)n,&done);
    bool ok=wr==FR_OK&&done==n&&f_sync(&f)==FR_OK;
    if(f_close(&f)!=FR_OK)ok=false;
    if(!ok){return f_unlink(TEMP)==FR_OK?AXF_IO:AXF_RECOVERY;}
    if(overwrite&&f_rename(dest,BACKUP)!=FR_OK){
        return f_unlink(TEMP)==FR_OK?AXF_IO:AXF_RECOVERY;
    }
    if(f_rename(TEMP,dest)!=FR_OK){
        if(overwrite&&f_rename(BACKUP,dest)!=FR_OK)return AXF_RECOVERY;
        return f_unlink(TEMP)==FR_OK?AXF_IO:AXF_RECOVERY;
    }
    if(overwrite&&f_unlink(BACKUP)!=FR_OK)return AXF_RECOVERY;
    return AXF_OK;
}
