/* Included by sio_disk.c. D4 cold-boot transaction, core 0 only.
 * Pending patch must match every original sector. Rename to armed journal
 * BEFORE any mutation. Armed journal at boot means interrupted apply:
 * roll back, never replay forward. Invalid journal blocks mounting.
 */
#ifdef ATARI_PICOHD
#define HD_PENDING "0:/UPDATE/HDWRITE.PND"
#define HD_ARMED "0:/UPDATE/HDWRITE.JRN"
#define HD_LIMIT 512u
#define HD_HDR 148u
#define HD_REC 524u
static bool hd_recovery_fault;
static uint32_t hd_crc(const uint8_t *p,unsigned n){
    uint32_t c=~0u;while(n--){c^=*p++;for(unsigned i=0;i<8;i++)c=(c>>1)^((c&1)?0xedb88320u:0);}return ~c;
}
static bool hd_read(FIL *f,void *p,UINT n){
    UINT done=0;return f_read(f,p,n,&done)==FR_OK&&done==n;
}
static bool hd_target(void){
    disk_unit *d=get_unit(4);return d&&d->mounted&&d->writable&&d->file==&hard_image&&d->geom.sector_size==256;
}
static bool hd_raw_write(unsigned sec,const uint8_t *p,uint16_t len){
    disk_unit *d=get_unit(4);uint64_t pos;uint16_t need;uint8_t verify[256];UINT n=0;
    if(!hd_target()||sec==2||sec==3||!atr_sector(&d->geom,sec,&pos,&need)||need!=len)return false;
    pos+=d->base;
    return f_lseek(d->file,(FSIZE_t)pos)==FR_OK&&f_write(d->file,p,len,&n)==FR_OK&&n==len&&
           f_sync(d->file)==FR_OK&&read_sector(d,(FSIZE_t)pos,verify,len)&&!memcmp(p,verify,len);
}
static bool hd_record_ok(const uint8_t *r){
    unsigned sec=r[0]|((unsigned)r[1]<<8),len=r[2]|((unsigned)r[3]<<8);
    disk_unit *d=get_unit(4);
    if(sec<1||sec>d->geom.sectors||sec==2||sec==3||len!=(sec==1?128:256)||
        hd_le32(r+4)!=hd_crc(r+12,len)||hd_le32(r+8)!=hd_crc(r+268,len))return false;
    if(sec==1)for(unsigned i=0;i<128;i++)
        if(!((i>=13&&i<=14)||(i>=18&&i<=21)||i==38)&&r[12+i]!=r[268+i])return false;
    return true;
}
/* Full preflight before writes; mode 0=verify only, 1=apply, 2=rollback.
 * Torn sector not equal to either recorded version => fail closed.
 */
static bool hd_patch(const char *path,unsigned mode){
    if(!hd_target())return false;
    FIL j;uint8_t h[HD_HDR],r[HD_REC],cur[256];uint16_t len;
    if(f_open(&j,path,FA_READ)!=FR_OK)return false;
    bool ok=false;unsigned count=0;uint16_t seen[HD_LIMIT];bool boot_record=false;
    if(!hd_read(&j,h,sizeof h)||memcmp(h,"PHDJ051",8)||hd_le32(h+8)!=get_unit(4)->geom.sectors||
       hd_le32(h+144)!=hd_crc(h,144))goto done;
    count=hd_le32(h+12);
    if(!count||count>HD_LIMIT||f_size(&j)!=HD_HDR+(FSIZE_t)count*HD_REC||
       !sio_disk_read_pc(4,1,cur,&len)||len!=128||h[16+7]!=0x80||h[16+32]!=0x20)goto done;
    if(mode!=2&&memcmp(cur,h+16,128))goto done;
    if(mode==2&&(memcmp(cur+22,h+16+22,8)||cur[39]!=h[16+39]||memcmp(cur,h+16,9)))goto done;
    for(unsigned i=0;i<count;i++){
        if(!hd_read(&j,r,sizeof r)||!hd_record_ok(r))goto done;
        unsigned sec=r[0]|((unsigned)r[1]<<8),n=r[2]|((unsigned)r[3]<<8);
        for(unsigned k=0;k<i;k++)if(seen[k]==sec)goto done;
        seen[i]=(uint16_t)sec;
        if(sec==1){if(memcmp(r+12,h+16,128))goto done;boot_record=true;}
        if(!sio_disk_read_pc(4,sec,cur,&len)||len!=n||
           (memcmp(cur,r+12,n)&&(mode!=2||memcmp(cur,r+268,n))))goto done;
    }
    if(!boot_record)goto done;
    if(mode){
        if(f_lseek(&j,HD_HDR)!=FR_OK)goto done;
        for(unsigned i=0;i<count;i++){
            if(!hd_read(&j,r,sizeof r)||!hd_record_ok(r)||
               !hd_raw_write(seen[i],r+(mode==1?268:12),(uint16_t)(r[2]|((unsigned)r[3]<<8))))goto done;
        }
    }
    ok=true;
done:
    if(f_close(&j)!=FR_OK)ok=false;
    return ok;
}
static int hd_exists(const char *p){
    FILINFO i;FRESULT r=f_stat(p,&i);
    if(r==FR_NO_FILE||r==FR_NO_PATH)return 0;
    return r==FR_OK&&!(i.fattrib&AM_DIR)?1:-1;
}
bool sio_disk_patch_available(void){
#ifdef ATARI_HD_EXPERIMENTAL_WRITE
    return !hd_recovery_fault&&hd_target()&&hd_exists(HD_PENDING)==0&&hd_exists(HD_ARMED)==0;
#else
    return false;
#endif
}
bool sio_disk_patch_validate(const char *p){return sio_disk_patch_available()&&hd_patch(p,0);}
bool sio_disk_patch_fault(void){return hd_recovery_fault;}
static bool hd_boot_recover(void){
    int pending=hd_exists(HD_PENDING),armed=hd_exists(HD_ARMED);
    if(pending<0||armed<0||(pending&&armed))goto bad;
    if(armed){
        if(!hd_patch(HD_ARMED,2)||f_unlink(HD_ARMED)!=FR_OK)goto bad;
        return true;
    }
    if(!pending)return true;
#ifdef ATARI_HD_EXPERIMENTAL_WRITE
    if(!hd_patch(HD_PENDING,0)||f_rename(HD_PENDING,HD_ARMED)!=FR_OK||
       !hd_patch(HD_ARMED,1)||f_unlink(HD_ARMED)!=FR_OK)goto bad;
    return true;
#else
    goto bad;
#endif
bad:
    hd_recovery_fault=true;return false;
}
#else
static bool hd_boot_recover(void){return true;}
bool sio_disk_patch_available(void){return false;}
bool sio_disk_patch_validate(const char *p){(void)p;return false;}
bool sio_disk_patch_fault(void){return false;}
#endif
