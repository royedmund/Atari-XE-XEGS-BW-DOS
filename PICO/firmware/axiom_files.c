#include "axiom_files.h"
#include "axiom_smf.h"
#include "ff.h"
#include <stdio.h>
#include <string.h>
/* Reserved temporary names. Never remove pre-existing recovery files. */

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
static unsigned save_take(axiom_seq *q,char path[24],bool overwrite,bool tutor){
    const char *temp=tutor?"0:/TUTOR/AXSAVE.TMP":"0:/MIDI/AXSAVE.TMP";
    const char *backup=tutor?"0:/TUTOR/AXSAVE.BAK":"0:/MIDI/AXSAVE.BAK";
    FILINFO info;FIL f;UINT done=0;
#if FF_USE_LFN
    char full[sizeof info.fname+8];
#else
    char full[24];
#endif
    const char *dest=path;
    if(q->state!=AX_READY||!q->count)return AXF_EMPTY;
    size_t n=axsmf_encode(q,bytes,sizeof bytes);if(!n)return AXF_FORMAT;
    if(f_stat(temp,&info)!=FR_NO_FILE||f_stat(backup,&info)!=FR_NO_FILE)return AXF_RECOVERY;
    if(overwrite){
        if(f_stat(path,&info)!=FR_OK||(info.fattrib&(AM_DIR|AM_RDO)))return AXF_NAME;
        if(strlen(info.fname)+9>sizeof full)return AXF_NAME;
        memcpy(full,"0:/MIDI/",8);strcpy(full+8,info.fname);dest=full;
    }else{
        bool found=false;
        for(unsigned i=1;i<=9999;i++){
            snprintf(path,24,"%sTAKE%04u.MID",tutor?"0:/TUTOR/":"0:/MIDI/",i);
            FRESULT rc=f_stat(path,&info);
            if(rc==FR_NO_FILE){found=true;break;}
            if(rc!=FR_OK)return AXF_IO;
        }
        if(!found)return AXF_NAME;
    }
    if(f_open(&f,temp,FA_WRITE|FA_CREATE_NEW)!=FR_OK)return AXF_IO;
    FRESULT wr=f_write(&f,bytes,(UINT)n,&done);
    bool ok=wr==FR_OK&&done==n&&f_sync(&f)==FR_OK;
    if(f_close(&f)!=FR_OK)ok=false;
    if(!ok){return f_unlink(temp)==FR_OK?AXF_IO:AXF_RECOVERY;}
    if(overwrite&&f_rename(dest,backup)!=FR_OK){
        return f_unlink(temp)==FR_OK?AXF_IO:AXF_RECOVERY;
    }
    if(f_rename(temp,dest)!=FR_OK){
        if(overwrite&&f_rename(backup,dest)!=FR_OK)return AXF_RECOVERY;
        return f_unlink(temp)==FR_OK?AXF_IO:AXF_RECOVERY;
    }
    if(overwrite&&f_unlink(backup)!=FR_OK)return AXF_RECOVERY;
    return AXF_OK;
}
unsigned axfile_save(axiom_seq *q,char path[24],bool overwrite){
    return save_take(q,path,overwrite,false);
}

/* Fixed lesson names avoid a directory scan and leave the MIDI snapshot intact. */
unsigned axfile_tutor(axiom_seq *q,unsigned op,unsigned index,char path[24]){
    if(op>=4 && op<=6 && index<=(op==6?4u:3u)){
        snprintf(path,24,"0:/TUTOR/CHD%c0%u.MID",(int)('A'+op-4),index);
    }else if(op==7 && !index){
        strcpy(path,"0:/TUTOR/PTDEMO.MID");
    }else if(op==8 && !index){
        return save_take(q,path,false,true);
    }else return AXF_NAME;
    return axfile_open(q,path);
}
