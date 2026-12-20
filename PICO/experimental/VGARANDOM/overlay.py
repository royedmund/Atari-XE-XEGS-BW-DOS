"""Apply after the combined VGAMULTI 0.7.29 overlay."""
from pathlib import Path
import shutil
here=Path(__file__).resolve().parent
root=here.parents[1]/'firmware'
shutil.copyfile(here/'random.inc',root/'random.inc')
def rep(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b)
p=root/'sd_player.c';s=p.read_text()
s=rep(s,'#define PATH_BYTES (sizeof(MIDI_ROOT)+2*NAME_BYTES)','#define DIR_BYTES 512\n#define PATH_BYTES (DIR_BYTES+NAME_BYTES+1)')
s=rep(s,'current[sizeof(MIDI_ROOT)+NAME_BYTES]','current[DIR_BYTES]')
s=rep(s,'static unsigned used_names,scan_error;','static unsigned used_names,scan_error;\nstatic char random_alias[NAME_BYTES];\nstatic void random_cancel(void);')
s=rep(s,'return it->shortname[0]?it->shortname:longnames+it->offset;','return it->shortname[0]?it->shortname:it->offset==UINT16_MAX?random_alias:longnames+it->offset;')
s=rep(s,'void mp_select(unsigned n){','void mp_select(unsigned n){\n    random_cancel();')
s=rep(s,'static bool choose_item(unsigned n,bool enhanced){','static bool choose_item(unsigned n,bool enhanced){\n    random_cancel();')
s=rep(s,'void mp_directory_refresh(void){root_scan(false);}','void mp_directory_refresh(void){random_cancel();root_scan(false);}')
s=rep(s,'void mp_browser_reply(unsigned op,unsigned n,uint8_t r[40]){','void mp_browser_reply(unsigned op,unsigned n,uint8_t r[40]){\n    random_cancel();')
s=rep(s,'void mp_load(void){','#include "random.inc"\nvoid mp_load(void){')
s=rep(s,'void mp_stop(void){','void mp_stop(void){\n    random_cancel();')
p.write_text(s)
p=root/'sd_player.h';s=p.read_text();p.write_text(s+'\nvoid mp_random_reply(unsigned op,uint8_t r[40]);\n')
p=root/'wifi/player.inc';s=p.read_text()
s=rep(s,'static bool jukebox,multi_view;','static bool jukebox,multi_view,tree_view;\nbool vg_tree_active(void){return jukebox&&tree_view;}')
s=rep(s,'(value==86||value==87)','(value>=86&&value<=89)')
s=rep(s,'multi_view=value==87;','multi_view=(value&1)!=0;tree_view=value>=88;')
s=rep(s,'multi_view=false;}','multi_view=false;tree_view=false;}')
s=rep(s,'"SIZE ERROR","USB ERROR","STOPPED","SIO / SD ERROR"','"SIZE ERROR","USB ERROR","STOPPED","SIO / SD ERROR","RANDOM: SEARCHING MIDI FOLDERS"')
s=rep(s,'if(value<=4||value==12)','if(value<=4||value==12||value==14)')
s=rep(s,'        if(multi_view)multi_layout();','        if(multi_view)multi_layout();\n        if(tree_view)text_v(27,2,75,7," F Tracks / folders   U Parent   R Random all MIDI folders   ESC Exit");')
p.write_text(rep(s,'0.7.29','0.7.30'))
p=root/'wifi/vga.h';p.write_text(p.read_text()+'\nbool vg_tree_active(void);\n')
p=root/'wifi/vga.c';p.write_text(rep(p.read_text(),'0.7.29','0.7.30'))
p=root/'sio_update_main.c';s=p.read_text()
s=rep(s,'frame[3]==250&&frame[2]==87','frame[3]==250&&(frame[2]==87||frame[2]==89)')
s=rep(s,'                if(!vg_control(frame[3],frame[2]))','                if((frame[3]==251||frame[3]==250)&&vg_tree_active()){uint8_t cancel[40];mp_random_reply(2,cancel);}\n                if(!vg_control(frame[3],frame[2]))')
s=rep(s,'            if(index>64||op>5||fw_busy()','            if(op==6){\n                if(index>2||!vg_tree_active()||fw_busy()||usb_status()==USB_PLAYING){command_reject(early_ack);continue;}\n                command_ack(early_ack);mp_random_reply(index,reply);\n                sleep_us(1000);send_byte(0x43);sleep_us(1000);\n                send_bytes(reply,sizeof reply);send_byte(checksum(reply,sizeof reply));continue;\n            }\n            if(index>64||op>5||fw_busy()')
p.write_text(s)
