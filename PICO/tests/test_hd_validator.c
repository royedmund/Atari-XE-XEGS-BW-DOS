/* Compile the production transaction validator against an emulated FatFs.
 * This exercises C/Python wire compatibility, not physical SD durability. */
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include "atr.h"
#include "picohd.h"
typedef unsigned UINT;
typedef unsigned long FSIZE_t;
typedef int FRESULT;
typedef struct {FILE *fp;} FIL;
typedef struct {unsigned fattrib;} FILINFO;
enum {FR_OK,FR_NO_FILE,FR_NO_PATH,FR_EXIST,FR_ERROR};
#define AM_DIR 16
#define FA_READ 1
static const char *local(const char *p){return !strncmp(p,"0:/",3)?p+3:p;}
static FRESULT f_open(FIL *f,const char *p,int mode){(void)mode;f->fp=fopen(local(p),"rb");return f->fp?FR_OK:FR_NO_FILE;}
static FRESULT f_close(FIL *f){return fclose(f->fp)?FR_ERROR:FR_OK;}
static FRESULT f_read(FIL *f,void *p,UINT n,UINT *done){*done=(UINT)fread(p,1,n,f->fp);return ferror(f->fp)?FR_ERROR:FR_OK;}
static FRESULT f_write(FIL *f,const void *p,UINT n,UINT *done){*done=(UINT)fwrite(p,1,n,f->fp);return ferror(f->fp)?FR_ERROR:FR_OK;}
static FRESULT f_sync(FIL *f){return fflush(f->fp)?FR_ERROR:FR_OK;}
static FRESULT f_lseek(FIL *f,FSIZE_t pos){return fseek(f->fp,(long)pos,SEEK_SET)?FR_ERROR:FR_OK;}
static FSIZE_t f_size(FIL *f){long pos=ftell(f->fp);assert(!fseek(f->fp,0,SEEK_END));long n=ftell(f->fp);assert(!fseek(f->fp,pos,SEEK_SET));return (FSIZE_t)n;}
static FRESULT f_stat(const char *p,FILINFO *i){struct stat s;if(stat(local(p),&s))return FR_NO_FILE;i->fattrib=S_ISDIR(s.st_mode)?AM_DIR:0;return FR_OK;}
static FRESULT f_mkdir(const char *p){return mkdir(local(p),0700)?FR_EXIST:FR_OK;}
static FRESULT f_unlink(const char *p){return remove(local(p))?FR_ERROR:FR_OK;}
static FRESULT f_rename(const char *a,const char *b){return rename(local(a),local(b))?FR_ERROR:FR_OK;}
typedef struct {FIL *file;uint64_t base;atr_geometry geom;bool mounted,writable;} disk_unit;
static FIL hard_image;
static disk_unit units[4];
#define d4 units[3]
static disk_unit *get_unit(unsigned n){return n>=1&&n<=4?&units[n-1]:NULL;}
static bool read_sector(disk_unit *d,FSIZE_t pos,uint8_t *p,uint16_t len){UINT got=0;return f_lseek(d->file,pos)==FR_OK&&f_read(d->file,p,len,&got)==FR_OK&&got==len;}
static bool sio_disk_read_pc(unsigned unit,uint32_t sector,uint8_t *data,uint16_t *length){
    disk_unit *d=get_unit(unit);uint64_t pos;
    return d&&atr_sector(&d->geom,sector,&pos,length)&&read_sector(d,(FSIZE_t)(d->base+pos),data,*length);
}
#define ATARI_PICOHD 1
#define ATARI_HD_EXPERIMENTAL_WRITE 1
#define ATARI_HD_ROLLBACK_TEST 1
#include "hd_transaction.h"
int main(void){
    uint8_t boot[128]={0},old[256]={0},new[256],got[256];uint16_t len;
    boot[7]=0x80;boot[32]=0x20;boot[39]=0x42;
    memset(new,'X',sizeof new);
    hard_image.fp=tmpfile();assert(hard_image.fp);
    d4=(disk_unit){.file=&hard_image,.geom={.sectors=64,.sector_size=256},.mounted=true,.writable=true};
    /* Create a canonical-sized test ATR in the mock backing file. */
    const unsigned extent=16+384+61*256;
    for(unsigned i=0;i<4*extent;i++)assert(fputc(0,hard_image.fp)!=EOF);
    for(unsigned unit=1;unit<=3;unit++){
        units[unit-1]=d4;units[unit-1].base=unit*extent;
        if(unit!=1)assert(hd_raw_write(unit,1,boot,128));
    }
    units[0].writable=false;
    assert(hd_raw_write(4,1,boot,128));assert(hd_raw_write(4,4,old,256));
    assert(hd_patch("valid.pnd",0,4));assert(!strcmp(hd_detail,"OK"));
    assert(!hd_patch("bad.pnd",0,4));assert(!strcmp(hd_detail,"HEADER_CRC"));
    assert(!hd_patch("badrec.pnd",0,4));assert(!strcmp(hd_detail,"RECORD_INVALID"));
    old[0]=9;assert(hd_raw_write(4,4,old,256));
    assert(!hd_patch("valid.pnd",0,4));assert(!strcmp(hd_detail,"STALE_SECTOR"));
    old[0]=0;assert(hd_raw_write(4,4,old,256));
    assert(sio_disk_patch_prepare(4));
    /* Simulate a successful cold-boot apply. */
    assert(!rename("valid.pnd","TEMP/HDWRITE.PND"));
    assert(hd_boot_recover());assert(sio_disk_patch_result()==1);
    assert(sio_disk_read_pc(4,4,got,&len)&&len==256&&!memcmp(got,new,256));
    /* Reintroduce the armed journal as if power failed during apply. */
    assert(!rename("rollback.pnd","TEMP/HDWRITE.JRN"));
    assert(hd_boot_recover());assert(sio_disk_patch_result()==2);
    assert(sio_disk_read_pc(4,4,got,&len)&&!memcmp(got,old,256));
    assert(sio_disk_read_pc(4,1,got,&len)&&len==128&&!memcmp(got,boot,128));
    /* Exercise actual fault-injection path with a mixed old/new disk.
     * Reuse valid fixture by copying the original rollback journal before
     * the earlier rollback removes it (fixture added by Python harness). */
    assert(!rename("testarm.pnd","TEMP/HDWRITE.PND"));
    assert(sio_disk_patch_arm_test());
    assert(hd_exists(HD_ARMED)==1&&hd_exists(HD_PENDING)==0);
    assert(sio_disk_read_pc(4,1,got,&len)&&memcmp(got,boot,128));
    assert(sio_disk_read_pc(4,4,got,&len)&&!memcmp(got,old,256));
    assert(hd_boot_recover());assert(sio_disk_patch_result()==2);
    assert(sio_disk_read_pc(4,1,got,&len)&&!memcmp(got,boot,128));
    assert(hd_exists(HD_ARMED)==0);
    assert(!sio_disk_patch_drive_available(1)&&!sio_disk_patch_drive_available(8));
    assert(!hd_raw_write(1,1,boot,128));
    assert(!sio_disk_patch_prepare(1));
    for(unsigned unit=2;unit<=3;unit++){
        char apply[32],rollback[32];
        snprintf(apply,sizeof apply,"d%u-apply.pnd",unit);
        snprintf(rollback,sizeof rollback,"d%u-rollback.pnd",unit);
        assert(sio_disk_patch_drive_available(unit));
        assert(!sio_disk_patch_validate(apply,4));
        assert(!sio_disk_patch_validate(apply,unit==2?3:2));
        assert(sio_disk_patch_validate(apply,unit));
        assert(!rename(apply,"TEMP/HDWRITE.PND"));
        assert(hd_boot_recover()&&sio_disk_patch_result()==1);
        for(unsigned other=2;other<=4;other++){
            assert(sio_disk_read_pc(other,4,got,&len)&&len==256);
            assert(!memcmp(got,other==unit?new:old,256));
        }
        assert(!rename(rollback,"TEMP/HDWRITE.JRN"));
        assert(hd_boot_recover()&&sio_disk_patch_result()==2);
        for(unsigned other=2;other<=4;other++){
            assert(sio_disk_read_pc(other,4,got,&len)&&!memcmp(got,old,256));
            assert(sio_disk_read_pc(other,1,got,&len)&&!memcmp(got,boot,128));
        }
    }
    assert(!sio_disk_patch_fault());assert(!fclose(hard_image.fp));
    puts("Production C validator: patch, stale/corrupt rejection, apply and rollback PASS");
    return 0;
}
