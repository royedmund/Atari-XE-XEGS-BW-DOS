#pragma once
/* The caller already checked the package, previous backup and sync lease.
 * Never truncate or remove a file left by an earlier session. Keep the
 * successful name for DATA, ABORT, timeout cleanup and final rename. */
static inline FRESULT open_update_stage(FIL *stage, char path[32]){
    static const char *const paths[]={
        "0:/UPDATE/SERPART.TMP", "0:/UPDATE/UPD00001.TMP",
        "0:/UPDATE/UPD00002.TMP", "0:/UPDATE/UPD00003.TMP"
    };
    for(unsigned i=0;i<sizeof paths/sizeof paths[0];i++){
        strcpy(path,paths[i]);
        FRESULT result=f_open(stage,path,FA_WRITE|FA_CREATE_NEW);
        if(result!=FR_EXIST)return result;
    }
    return FR_EXIST;
}
