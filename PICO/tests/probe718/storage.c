// Run with a native C compiler against the selected firmware headers.
// FatFs and one boot sector per drive are in memory. No hardware required.
#include <assert.h>
#include <stdint.h>
#include <stdbool.h>
#include <string.h>
#include <stdio.h>
#define ATARI_PICOHD 1
#define ATARI_HD_EXPERIMENTAL_WRITE 1
#include "pc_sync_state.h"
typedef unsigned UINT,FSIZE_t,FRESULT;
typedef struct {unsigned pos;} FIL;
typedef struct {unsigned fattrib;} FILINFO;
enum {FR_OK,FR_NO_PATH,FR_NO_FILE,FR_EXIST,AM_DIR,FA_READ};
static FIL hard_image;
static unsigned char disk[5][128],journal[148+524];
static int pending,armed,interrupt_sync;
typedef struct {bool mounted,writable; FIL *file; struct geometry {unsigned sectors,sector_size;} geom; unsigned base;} disk_unit;
static disk_unit units[5];
static disk_unit *get_unit(unsigned u){assert(u>=1&&u<=4);return &units[u];}
static unsigned hd_le32(const uint8_t *p){uint32_t v;memcpy(&v,p,4);return v;}
static void put(uint8_t *p,uint32_t v){memcpy(p,&v,4);}
static bool atr_sector(struct geometry *g,unsigned s,uint64_t *pos,uint16_t *len){
    assert(g->sector_size==256&&s==1);*pos=0;*len=128;return true;
}
static bool read_sector(disk_unit *d,FSIZE_t pos,uint8_t *p,uint16_t n){
    assert(pos==d->base&&n==128);memcpy(p,disk[pos],n);return true;
}
static bool sio_disk_read_pc(unsigned u,unsigned s,uint8_t *p,uint16_t *len){
    assert(s==1);*len=128;return read_sector(get_unit(u),u,p,128);
}
static unsigned f_lseek(FIL *f,unsigned p){f->pos=p;return 0;}
static unsigned f_write(FIL *f,const void *p,unsigned n,UINT *done){
    assert(f==&hard_image&&armed&&f->pos>=2&&f->pos<=4&&n==128);
    memcpy(disk[f->pos],p,n);*done=n;return 0;
}
static unsigned f_sync(FIL *f){assert(f==&hard_image);return interrupt_sync;}
static unsigned f_stat(const char *p,FILINFO *i){
    i->fattrib=0;
    if(!strcmp(p,"0:/TEMP")){i->fattrib=AM_DIR;return 0;}
    if(!strcmp(p,"0:/TEMP/HDWRITE.PND")&&pending)return 0;
    if(!strcmp(p,"0:/TEMP/HDWRITE.JRN")&&armed)return 0;
    return FR_NO_FILE;
}
static unsigned f_open(FIL *f,const char *p,unsigned m){FILINFO i;assert(m==FA_READ);f->pos=0;return f_stat(p,&i);}
static unsigned f_close(FIL *f){(void)f;return 0;}
static unsigned f_size(FIL *f){(void)f;return sizeof journal;}
static unsigned f_read(FIL *f,void *p,unsigned n,UINT *done){
    assert(f->pos+n<=sizeof journal);memcpy(p,journal+f->pos,n);f->pos+=n;*done=n;return 0;
}
static unsigned f_mkdir(const char *p){(void)p;return 0;}
static unsigned f_rename(const char *a,const char *b){
    assert(pending&&!armed&&strstr(a,".PND")&&strstr(b,".JRN"));pending=0;armed=1;return 0;
}
static unsigned f_unlink(const char *p){assert(armed&&strstr(p,".JRN"));armed=0;return 0;}
#include "hd_transaction.h"
static void stage(unsigned u){
    memset(journal,0,sizeof journal);
    memcpy(journal,u==2?"PHDJ0572":u==3?"PHDJ0573":"PHDJ051",8);
    put(journal+8,65535);put(journal+12,1);memcpy(journal+16,disk[u],128);
    put(journal+144,hd_crc(journal,144));
    uint8_t *r=journal+148;r[0]=1;r[2]=128;
    memcpy(r+12,disk[u],128);memcpy(r+268,disk[u],128);r[268+38]++;
    put(r+4,hd_crc(r+12,128));put(r+8,hd_crc(r+268,128));pending=1;
}
int main(void){
    for(unsigned u=1;u<=4;u++){
        units[u]=(disk_unit){true,true,&hard_image,{65535,256},u};
        disk[u][7]=128;disk[u][32]=32;
    }
    assert(!hd_target(1)&&!hd_target(5)&&!sio_disk_patch_prepare(1));
    assert(!hd_raw_write(1,1,disk[1],128));
    for(unsigned u=2;u<=4;u++){
        assert(sio_disk_patch_prepare(u));stage(u);
        assert(!hd_patch(HD_PENDING,0,1)&&!hd_patch(HD_PENDING,0,u==2?3:2));
        assert(sio_disk_patch_apply_pending()&&!armed&&!pending&&disk[u][38]==1);
        stage(u);interrupt_sync=1;
        assert(!sio_disk_patch_apply_pending()&&armed&&!pending&&disk[u][38]==2);
        interrupt_sync=0;hd_recovery_fault=false; // reboot
        assert(hd_boot_recover()&&hd_boot_result==2&&!armed&&disk[u][38]==1);
    }
    assert(!disk[1][38]);stage(4);journal[144]^=1;
    assert(!hd_boot_recover()&&hd_recovery_fault&&pending&&!armed&&disk[4][38]==1);
    pc_sync_state s={0};
    assert(!pcs_arm(&s,false,0)&&pcs_arm(&s,true,1)&&pcs_locked(&s));
    assert(!pcs_request(&s,true,10000001)&&!pcs_request(&s,false,5));
    pcs_poll(&s,10000002,true);assert(pcs_request(&s,true,10000003));
    assert(!pcs_cancel(&s,true));pcs_poll(&s,10000004,true);assert(s.state==PCS_APPLYING);
    pcs_complete(&s,true);assert(pcs_release(&s)&&!pcs_locked(&s));
    puts("PASS D1 refusal, D2-D4 apply and interrupted rollback, bad CRC, sync lifecycle");
}
