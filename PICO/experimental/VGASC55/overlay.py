"""Apply after the combined 0.7.30 VGA random playback overlay."""
from pathlib import Path
import shutil
here=Path(__file__).resolve().parent
root=here.parents[1]/'firmware'
shutil.copyfile(here/'sc55_setup.h',root/'sc55_setup.h')
def rep(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b)
# Default UI policy is source channel 1 reserved for the Yamaha.
# Legacy MULTI and the underlying route_reset() remain unchanged.
p=root/'multi.h';s=p.read_text()
s=rep(s,'static bool route_cycle(unsigned c){','static inline void route_launch_default(void){route_reset();route_config[0]=ROUTE_EMT;}\nstatic bool route_cycle(unsigned c){')
p.write_text(s)
p=root/'sd_player.c';s=p.read_text()
s=rep(s,'if(op==0){route_reset();return true;}','if(op==0){route_launch_default();return true;}')
p.write_text(s)
p=root/'sio_update_main.c';s=p.read_text()
s=rep(s,'static atomic_uint usb_state = ATOMIC_VAR_INIT(USB_WAIT);','''static atomic_uint usb_state = ATOMIC_VAR_INIT(USB_WAIT);
#ifdef ATARI_SD_PLAYER
#include "sc55_setup.h"
static atomic_uint sc55_state;
static bool sc55_packet(uint8_t cin,uint8_t a,uint8_t b,uint8_t c,void *ctx){
    (void)ctx;return otg_send(cin,a,b,c,false);
}
static void sc55_delay(unsigned ms,void *ctx){(void)ctx;sleep_ms(ms);}
#endif''')
# Do not mix a scale with SC-55 setup.
s=rep(s,'static unsigned request_scale(void) {','''static unsigned request_scale(void) {
#ifdef ATARI_SD_PLAYER
    if(sc55_busy(atomic_load(&sc55_state)))return USB_WAIT;
#endif''')
s=rep(s,'        usb_set(USB_WAIT);\n#ifdef ATARI_MIDIMON\n        atomic_store','''        usb_set(USB_WAIT);
#ifdef ATARI_SD_PLAYER
        sc55_reconnect(&sc55_state);
#endif
#ifdef ATARI_MIDIMON
        atomic_store''')
s=rep(s,'                if (usb_status()==USB_PLAYING) {','''#ifdef ATARI_SD_PLAYER
                if (atomic_load(&sc55_state)==SC55_PENDING && usb_status()!=USB_PLAYING) {
                    if(!sc55_service(&sc55_state,sc55_packet,sc55_delay,NULL)){
                        usb_set(USB_ERROR);break;
                    }
                    continue;
                }
#endif
                if (usb_status()==USB_PLAYING) {''')
s=rep(s,'    if(usb_status()==USB_PLAYING\n#ifdef ATARI_MIDIMON','''    if(usb_status()==USB_PLAYING
#ifdef ATARI_SD_PLAYER
       || sc55_busy(atomic_load(&sc55_state))
#endif
#ifdef ATARI_MIDIMON''')
# Draw only on core 0, even when the Atari client is idle on its keyboard loop.
s=rep(s,'            mp_service();\n            if(!gpio_get(CMD_PIN))break;','''            mp_service();
            if(!gpio_get(CMD_PIN))break;
            vg_sc55_setup(atomic_load(&sc55_state));''')
# Cancel an unsent request on a DOS or non-MIDI transition.
s=rep(s,'        if(frame[0]!=MIDI_DEVICE || !midi_command(frame[1]))vg_close();','''        if(frame[0]!=MIDI_DEVICE || !midi_command(frame[1])){
#ifdef ATARI_SD_PLAYER
            atomic_store(&sc55_state,SC55_NONE);
#endif
            vg_close();
        }''')
# Start setup only after accepting the new MULTI screen, not when launching ordinary music.
s=rep(s,'                if(!vg_control(frame[3],frame[2])){send_byte(0x45);continue;}','''#ifdef ATARI_MIDIMON
                if(frame[3]==250&&(frame[2]==87||frame[2]==89)&&piano_busy()){
                    send_byte(0x45);continue;
                }
#endif
                if(!vg_control(frame[3],frame[2])){send_byte(0x45);continue;}
                if(frame[3]==250)
                    atomic_store(&sc55_state,vg_multi_active()?SC55_PENDING:SC55_NONE);
                else if(frame[3]==251)atomic_store(&sc55_state,SC55_NONE);
                vg_sc55_setup(atomic_load(&sc55_state));''')
# The client may browse and load a track while the setup runs. Mask ready
# until both messages have been sent; guard the actual start command too.
s=rep(s,'            r[7]=(uint8_t)usb_status();\n            bool active=r[4]==MP_PLAYING;','''            r[7]=(uint8_t)usb_status();
            if(vg_multi_active()){
                unsigned setup=atomic_load(&sc55_state);
                if(sc55_busy(setup)&&(r[7]==USB_READY||r[7]==USB_DONE))r[7]=USB_WAIT;
                if(setup==SC55_FAILED)r[7]=USB_ERROR;
            }
            bool active=r[4]==MP_PLAYING;''')
s=rep(s,'                if((expected==USB_READY||expected==USB_DONE)&&mp_start_multi','''                unsigned setup=atomic_load(&sc55_state);
                if((expected==USB_READY||expected==USB_DONE)&&
                   sc55_can_play(setup,aux>=84&&aux<=87)&&mp_start_multi''')
# Legacy P aux80..83 and regular VGAMUSIC are not changed.
# While actively transmitting, refuse firmware writes and competing live/GAIA requests.
s=rep(s,'                unsigned gates=(fw_busy()?GG_FW:0)|','''                unsigned gates=(fw_busy()?GG_FW:0)|
#ifdef ATARI_SD_PLAYER
                    (sc55_busy(atomic_load(&sc55_state))?GG_PLAY:0)|
#endif
                    ''')
s=rep(s,'            if ((frame[1]==0x47 && usb_status()==USB_PLAYING) || !fw_command','''            if ((frame[1]==0x47 && (usb_status()==USB_PLAYING
#ifdef ATARI_SD_PLAYER
                || atomic_load(&sc55_state)==SC55_SENDING
#endif
                )) || !fw_command''')
s=rep(s,'if(frame[3]||op>4||fw_busy()||(op>=3 && (usb_status()==USB_PLAYING ||','''if(frame[3]||op>4||fw_busy()||(op>=3 && (usb_status()==USB_PLAYING ||
#ifdef ATARI_SD_PLAYER
                sc55_busy(atomic_load(&sc55_state))||
#endif
                ''')
p.write_text(s)
# Show transport result distinctly from actual SC-55 confirmation. Keep top path.
p=root/'wifi/player.inc';s=p.read_text()
s=rep(s,'static unsigned count_v, page_v, selected_v;','static unsigned count_v, page_v, selected_v, sc55_drawn=255;')
s=rep(s,'static void track_v(unsigned i,bool selected){','''void vg_sc55_setup(unsigned state){
    if(!jukebox||!multi_view||state==sc55_drawn)return;
    static const char *const labels[]={"","SC-55 CH 1/10: PENDING",
        "SC-55 CH 1/10: SENDING","SC-55 CH 1/10 OFF: SENT","SC-55 SETUP FAILED"};
    sc55_drawn=state;
    text_v(1,49,31,MUSIC_STATUS,state<sizeof labels/sizeof labels[0]?labels[state]:"");
}
static void track_v(unsigned i,bool selected){''')
s=rep(s,'    text_v(1,0,80,MUSIC_STATUS,"");','    sc55_drawn=255;\n    text_v(1,0,80,MUSIC_STATUS,"");')
s=rep(s,'        jukebox=true;multi_view=','        sc55_drawn=255;\n        jukebox=true;multi_view=')
s=rep(s,'0.7.30','0.7.31');p.write_text(s)
p=root/'wifi/vga.h';p.write_text(p.read_text()+'\nvoid vg_sc55_setup(unsigned state);\n')
p=root/'wifi/vga.c';p.write_text(rep(p.read_text(),'0.7.30','0.7.31'))
