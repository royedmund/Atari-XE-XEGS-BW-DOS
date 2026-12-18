"""Test the actual read-only disk diagnostic functions with mocked FatFs."""
from pathlib import Path
import subprocess
src=(Path(__file__).resolve().parents[1]/'firmware'/'sio_disk.c').read_text()
funcs=src[src.index('static uint8_t last_read_error;'):src.index('bool sio_disk_geometry')]
test=r'''
#include <assert.h>
#include <stdint.h>
#include <stdbool.h>
typedef unsigned FRESULT,UINT,FSIZE_t;
enum { FR_OK, FR_DISK_ERR };
typedef struct {int geom;void *file;unsigned base;bool mounted;} disk_unit;
static disk_unit drive={.base=123,.mounted=true};
static unsigned seeks,reads,seek_error,read_error,short_read;
static disk_unit *get_unit(unsigned n){assert(n==1);return &drive;}
static bool atr_sector(int *g,unsigned n,uint64_t *pos,uint16_t *len){
    assert(n==1||n==8);*pos=16+(n-1)*128;*len=128;return true;
}
static FRESULT f_lseek(void *f,FSIZE_t p){assert(p==512);seeks++;return seek_error;}
static FRESULT f_read(void *f,uint8_t *p,unsigned len,UINT *n){
    assert(len==512);reads++;*n=short_read?511:512;return read_error;
}
'''+funcs+r'''
int main(void){
    assert(sio_disk_probe_d1()==0&&seeks==1&&reads==1);
    seek_error=1;assert(sio_disk_probe_d1()==0x41&&reads==1&&sio_disk_last_read_error()==0x41);
    seek_error=0;read_error=1;assert(sio_disk_probe_d1()==0x81&&sio_disk_last_read_error()==0x81);
    read_error=0;short_read=1;assert(sio_disk_probe_d1()==0xfc);
    uint8_t buf[512];assert(!read_sector(&drive,512,buf,512));
    short_read=0;assert(sio_disk_probe_d1()==0&&sio_disk_last_read_error()==0xfc);
    drive.mounted=false;unsigned s=seeks;assert(sio_disk_probe_d1()==0xfd&&seeks==s);
}
'''
import tempfile
with tempfile.TemporaryDirectory() as td:
    exe=Path(td)/'test'
    subprocess.run(['cc','-std=c11','-fsanitize=undefined','-x','c','-','-o',str(exe)],input=test,text=True,check=True)
    subprocess.run([str(exe)],check=True)
