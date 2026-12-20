#include <assert.h>
#include <stdio.h>
#include <string.h>
typedef int FIL;
typedef int FRESULT;
enum { FR_OK, FR_DISK_ERR, FR_EXIST=8, FR_DENIED=7, FA_WRITE=2, FA_CREATE_NEW=4 };
static unsigned calls,occupied;
static FRESULT failure;
static FRESULT f_open(FIL *f,const char *p,unsigned flags){
    assert(flags==(FA_WRITE|FA_CREATE_NEW));
    assert(strlen(p)<32 && strncmp(p,"0:/UPDATE/",10)==0);
    assert(strcmp(p,"0:/UPDATE/ATARISIO.UPD") && strcmp(p,"0:/UPDATE/SERPART.BAK"));
    *f=++calls;
    return calls<=occupied?FR_EXIST:failure;
}
#include "../firmware/update_stage.h"
int main(void){
    FIL f;
    char path[32];
    for(occupied=0;occupied<=4;occupied++){
        calls=0;
        assert(open_update_stage(&f,path)==(occupied==4?FR_EXIST:FR_OK));
        assert(calls==(occupied==4?4:occupied+1));
        if(!occupied)assert(!strcmp(path,"0:/UPDATE/SERPART.TMP"));
        if(occupied==1)assert(!strcmp(path,"0:/UPDATE/UPD00001.TMP"));
        if(occupied==3)assert(!strcmp(path,"0:/UPDATE/UPD00003.TMP"));
    }
    occupied=0;calls=0;failure=FR_DENIED;
    assert(open_update_stage(&f,path)==FR_DENIED && calls==1);
    occupied=1;calls=0;failure=FR_DISK_ERR;
    assert(open_update_stage(&f,path)==FR_DISK_ERR && calls==2);
    puts("PASS update stage collision and non-collision errors");
}
