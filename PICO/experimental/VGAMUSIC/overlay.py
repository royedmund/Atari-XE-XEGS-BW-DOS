"""Apply after the VGA726 overlay in a disposable checkout."""
from pathlib import Path
import shutil
root=Path(__file__).resolve().parents[2]/'firmware'
shutil.copyfile(Path(__file__).with_name('meters.h'),root/'meters.h')
p=root/'sio_update_main.c'
s=p.read_text()
def before(anchor,addition):
    global s
    assert s.count(anchor)==1,anchor
    s=s.replace(anchor,addition+anchor)
before('#include "vga.h"', '''#include "meters.h"
static MusicMeters music;
static uint64_t clock_due;
''')
before('        if(frame[1]==0x54 || frame[1]==0x56)', '''        /* V/27 is the compact VGAMUSIC poll. Legacy V and T stay unchanged. */
        if(frame[1]==0x56 && frame[2]==27 && !frame[3]){
            uint8_t r[24]={0};
            command_ack(early_ack);
            uint64_t now=time_us_64();
            mp_reply(r);
            memcpy(r,"VU16",4);
            r[7]=(uint8_t)usb_status();
            bool active=r[4]==MP_PLAYING;
            if(active){
                uint8_t raw[56];
                mp_peak_reply(raw);
                music_levels(&music,now,raw+8,r+8);
            }else memset(&music,0,sizeof music);
            sleep_us(1000);send_byte(0x43);sleep_us(1000);
            send_bytes(r,sizeof r);send_byte(checksum(r,sizeof r));
            if((active && now>=clock_due)||r[4]==MP_DONE){
                uint8_t meta[40];
                mp_metadata_reply(1,meta);
                vg_time(meta);
                clock_due=now+200000u;
            }
            continue;
        }
''')
anchor=next(line for line in s.splitlines(True) if '&&mp_start_multi(' in line)
s=s.replace(anchor,anchor+'                    memset(&music,0,sizeof music);clock_due=0;\n')
p.write_text(s)
for name in ('vga.c','player.inc'):
    p=root/'wifi'/name
    p.write_text(p.read_text().replace('0.7.26','0.7.27').replace('0.7.25','0.7.27').replace('0.7.24','0.7.27'))
