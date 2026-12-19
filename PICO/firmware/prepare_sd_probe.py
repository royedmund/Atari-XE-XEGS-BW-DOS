"""Instrument the pinned pico_fatfs driver in the build directory only."""
from pathlib import Path
import sys, shutil

def prepare(src, dest):
    if src == dest or src in dest.parents:
        raise ValueError("Keep build output outside pico_fatfs")
    shutil.copytree(src, dest, dirs_exist_ok=True, ignore=shutil.ignore_patterns(".git"))
    def edit(path,*pairs):
        s=path.read_text(encoding='utf8')
        for old,new in pairs:
            if s.count(old)!=1:raise ValueError((path,old))
            s=s.replace(old,new)
        path.write_text(s,encoding='utf8')
    edit(dest/'tf_card.c',
         ('#include "diskio.h"','#include "diskio.h"\n#include <stdbool.h>\nuint8_t sd716_r1,sd716_token,sd716_select;\nLBA_t sd716_lba;bool sd716_valid,sd716_capture;'),
         ('if (!_select()) return 0xFF;', 'if (!_select()) {sd716_select=1; return 0xFF;}'),
         ('if(token != 0xFE)', 'sd716_token=token; if(token != 0xFE)'),
         ('    if (count == 1) {   /* Single sector read */','''    if(sd716_capture && count==1){
        sd716_lba=(CardType & CT_BLOCK)?sector:sector/512;
        sd716_valid=true;
    }
    if (count == 1) {   /* Single sector read */'''),
         ('if ((send_cmd(CMD17, sector) == 0)','if (((sd716_r1=send_cmd(CMD17, sector)) == 0)'))

if __name__ == "__main__":
    prepare(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
