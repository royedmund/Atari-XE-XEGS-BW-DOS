#pragma once
/* Core 0 only; no open directory survives a request. Index is of eligible
 * entries, not raw FAT entries. No long names, paths, staging or directories. */
#include "ff.h"
#include "xfer_name.h"
#include <stdint.h>
#include <string.h>
#define XFER_DIR "0:/TRANSFER/"
#define PC_MIDI_DIR "0:/MIDI/"
#define XFER_LIST_LIMIT 1024u
static inline bool transfer_safe_name(const char *src,char out[13]){
    uint8_t raw[13]={0};size_t n=strlen(src);
    if(!n||n>12)return false;
    for(size_t i=0;i<n;i++){
        unsigned c=(uint8_t)src[i];
        raw[i]=(uint8_t)((c>='a'&&c<='z')?c-32:c);
    }
    return xfer_name(raw,out)&&strcmp(out,"SERPART.BAK");
}
/* Only canonical .MID names, never arbitrary paths. */
static inline bool pc_midi_name(const char *src,char out[13]){
    if(!transfer_safe_name(src,out))return false;
    const char *ext=strrchr(out,'.');
    return ext&&strcmp(ext,".MID")==0;
}
/* 0=entry, 1=end, 2=error/limit. Never mutate media. */
static inline unsigned transfer_area_entry(unsigned index,char name[13],uint32_t *size,bool midi){
    if(index>=XFER_LIST_LIMIT)return 2;
    DIR d; FILINFO f; FRESULT r=f_opendir(&d,midi?PC_MIDI_DIR:XFER_DIR);
    if(r!=FR_OK)return 2;
    unsigned status=1,n=0;
    while((r=f_readdir(&d,&f))==FR_OK&&f.fname[0]){
        char safe[13];
        if((f.fattrib&AM_DIR)||!(midi?pc_midi_name(f.fname,safe):transfer_safe_name(f.fname,safe)))continue;
        if(midi&&(f.fattrib&(AM_HID|AM_SYS)))continue;
        if(n++!=index)continue;
        memcpy(name,safe,13);*size=(uint32_t)f.fsize;status=0;break;
    }
    if(r!=FR_OK||f_closedir(&d)!=FR_OK)status=2;
    return status;
}

static inline unsigned transfer_entry(unsigned index,char name[13],uint32_t *size){
    return transfer_area_entry(index,name,size,false);
}
