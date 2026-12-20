"""Apply in a disposable combined VGA728 firmware checkout."""
from pathlib import Path
import shutil
here=Path(__file__).resolve().parent
root=here.parents[1]/'firmware'
shutil.copyfile(here/'route.h',root/'route.h')
shutil.copyfile(here/'multi_view.inc',root/'wifi/multi_view.inc')
def replace(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b)
p=root/'multi.h'
s=p.read_text()
s=replace(s,'#include <string.h>','#include <string.h>\n#include <stdatomic.h>\n#include "route.h"')
s=replace(s,'static int owner;', '''static int owner;
/* Configured on the SIO core while stopped; copied on the playback core
 * after the start handoff. Per-source live snapshots are atomic. */
static uint8_t route_config[16],route_policy[16];
static atomic_uint route_live[16];
static bool custom_route;
static int preferred;
static void route_clear_live(void){
    for(unsigned i=0;i<16;i++)atomic_store(&route_live[i],0xffff);
}
static void route_reset(void){memset(route_config,0,sizeof route_config);route_clear_live();}
static bool route_cycle(unsigned c){
    if(c>=16||c==9)return false; // D controls RD-6 separately.
    unsigned p=(route_config[c]+1)&3;
    if(p==ROUTE_EMT)
        for(unsigned i=0;i<16;i++)if(route_config[i]==ROUTE_EMT)route_config[i]=ROUTE_AUTO;
    route_config[c]=p;
    return true;
}
static void route_view(RouteView out[16],bool active){
    for(unsigned i=0;i<16;i++){
        unsigned v=active?atomic_load(&route_live[i]):0xffff;
        out[i]=(RouteView){route_config[i],v&255,(v>>8)&255};
    }
}
''')
s=replace(s,'    mode_multi=mode;', '''    custom_route=mode>=3;
    mode_multi=custom_route?mode-2:mode;
    preferred=-1;
    memset(route_policy,0,sizeof route_policy);
    if(custom_route){
        memcpy(route_policy,route_config,sizeof route_policy);
        for(unsigned i=0;i<16;i++)if(route_policy[i]==ROUTE_EMT)preferred=i;
    }
    route_clear_live();''')
s=replace(s,'    if(patch>=0 && owner<0){','''    if(patch>=0 && owner<0 && route_policy[i]!=ROUTE_SC55 &&
       (preferred<0||preferred==(int)i)){''')
s=replace(s,'static bool multi_send(uint8_t s,uint8_t a,uint8_t b){','static bool multi_send_inner(uint8_t s,uint8_t a,uint8_t b){')
s=replace(s,'#endif','''static bool route_suppresses(uint8_t s,uint8_t a){
    unsigned i=s&15;
    return custom_route&&(route_policy[i]==ROUTE_MUTE||
        (i==9&&((s&240)==128||(s&240)==144)&&rd_note(a)<0));
}
static bool multi_send(uint8_t s,uint8_t a,uint8_t b){
    unsigned i=s&15;
    if(route_suppresses(s,a))return true;
    bool ok=multi_send_inner(s,a,b);
    if(ok&&custom_route){
        if(i==9){
            if((s&240)==144&&b&&rd_note(a)>=0)atomic_store(&route_live[i],0xff09);
        }else{
            MultiPart *p=&parts[i];
            unsigned patch=p->dest==0?(unsigned)emt_patch(p->program):p->program;
            atomic_store(&route_live[i],p->dest==255?0xffff:p->dest|(patch<<8));
        }
    }
    return ok;
}
#endif''')
p.write_text(s)
p=root/'sd_player.h';s=p.read_text()
s=replace(s,'bool mp_start_multi(bool muted,unsigned mode);','''bool mp_start_multi(bool muted,unsigned mode);
#include "route.h"
bool mp_route_edit(unsigned op,unsigned channel);
void mp_route_view(RouteView out[16]);''')
p.write_text(s)
p=root/'sd_player.c';s=p.read_text()
s=replace(s,'    if(mode>2)return false;','    if(mode>4)return false;')
s=replace(s,'    atomic_store(&routing,mode);','    route_clear_live();\n    atomic_store(&routing,mode);')
s=replace(s,'static atomic_uint routing;', '''static atomic_uint routing;
bool mp_route_edit(unsigned op,unsigned channel){
    if(!idle_player())return false;
    if(op==0){route_reset();return true;}
    if(op==1)return route_cycle(channel);
    return false;
}
void mp_route_view(RouteView out[16]){
    route_view(out,mp_state()==MP_PLAYING&&atomic_load(&routing)>=3);
}''')
s=replace(s,'    bool ok=mode_multi?multi_send(s,a,b):otg_send(s>>4,s,a,b,false);','''    if(mode_multi&&route_suppresses(s,a))return true;
    bool ok=mode_multi?multi_send(s,a,b):otg_send(s>>4,s,a,b,false);''')
p.write_text(s)
p=root/'wifi/vga.h';s=p.read_text();p.write_text(s+'''
#include "../route.h"
bool vg_multi_active(void);
void vg_multi_routes(const RouteView routes[16]);
''')
p=root/'wifi/player.inc';s=p.read_text()
s=replace(s,'static bool jukebox;','static bool jukebox,multi_view;')
s=replace(s,'void vg_close(void){','#include "multi_view.inc"\nvoid vg_close(void){')
s=replace(s,'if(jukebox){vga_stop();jukebox=false;}','if(jukebox){vga_stop();jukebox=false;multi_view=false;}')
s=replace(s,'if(op==250 && value==86){','if(op==250 && (value==86||value==87)){')
s=replace(s,'        jukebox=true;count_v=0;','        jukebox=true;multi_view=value==87;count_v=0;')
s=replace(s,'        banner(0,"PICO / VGAPLAY","MIDI JUKEBOX");','        banner(0,multi_view?"PICO / VGAMULTI":"PICO / VGAPLAY","MIDI JUKEBOX");')
s=replace(s,'        return true;\n    }\n    if(!jukebox)return false;', '''        if(multi_view)multi_layout();
        return true;
    }
    if(!jukebox)return false;
    if(multi_view){
        if(op==254&&value<sizeof states_v/sizeof states_v[0]){
            multi_live=value==6;multi_dirty=true;
        }
        if(op==249){
            if(value<32){route_selected=value&15;multi_dirty=true;}
            else if(value!=32)return false;
            return true;
        }
        if(op==253){multi_flags=value;multi_options();multi_dirty=true;return true;}
        if(op==255){
            if(value<1||value>2)return false;
            multi_mode=value;multi_options();return true;
        }
    }''')
s=replace(s,'PICO 2 W  0.7.28','PICO 2 W  0.7.29')
# Shared music-only palette: white on blue title/path/selection/footer,
# blue section labels, and unchanged semantic green/yellow/red indicators.
s=replace(s,'static unsigned count_v, page_v, selected_v;', 'static unsigned count_v, page_v, selected_v;\nenum { MUSIC_BLUE=4, MUSIC_STATUS=7|(4<<3) };')
s=replace(s,'unsigned ink=selected?6*8:7;', 'unsigned ink=selected?MUSIC_STATUS:7;')
s=replace(s,'selected?ink:6,num','selected?ink:MUSIC_BLUE,num')
s=replace(s,'text_v(1,2,48,7,path);','text_v(1,0,80,MUSIC_STATUS,"");\n    text_v(1,2,76,MUSIC_STATUS,path);')
s=replace(s,'banner(0,multi_view?', 'banner_coloured(0,multi_view?')
s=replace(s,'"MIDI JUKEBOX");','"MIDI JUKEBOX",7,4);\n        line(1,MUSIC_STATUS,"",false);')
# Replace cyan section titles/clock with blue (not ANSI terminal colours).
s=s.replace(',6,',',MUSIC_BLUE,')
s=replace(s,'line(29,MUSIC_BLUE,','line(29,MUSIC_STATUS,')
s=replace(s,'0.7.29",true);','0.7.29",false);')
p.write_text(s)
p=root/'wifi/vga.c';s=p.read_text()
s=replace(s,'static void banner(unsigned row,const char *left,const char *right){','static void banner_coloured(unsigned row,const char *left,const char *right,unsigned fg,unsigned bg){')
s=replace(s,'if(bits&(1u<<k))word|=63u<<shift;', 'unsigned c=bits&(1u<<k)?fg:bg;\n                word|=(c|(c<<3))<<shift;')
s=replace(s,'static void pattern(void){','static void banner(unsigned row,const char *left,const char *right){banner_coloured(row,left,right,7,0); }\nstatic void pattern(void){')
p.write_text(replace(s,'0.7.28','0.7.29'))
p=root/'sio_update_main.c';s=p.read_text()
s=replace(s,'            if(frame[3]>=250){','''            if(frame[3]==249){
                // Route screen operations only while stopped; channel 10 has D.
                unsigned value=frame[2];
                if(!vg_multi_active()||usb_status()==USB_PLAYING||
                   mp_state()==MP_PLAYING||mp_state()==MP_LOADING||fw_busy()||
                   (value>=16&&value<32&&!mp_route_edit(1,value&15))||
                   (value==32&&!mp_route_edit(0,0))||!vg_control(249,value)){
                    command_reject(early_ack);continue;
                }
                memset(reply,0,sizeof reply);memcpy(reply,"META",4);
                reply[4]=249;reply[5]=value;
                RouteView routes[16];mp_route_view(routes);
                command_ack(early_ack);sleep_us(1000);send_byte(0x43);sleep_us(1000);
                send_bytes(reply,sizeof reply);send_byte(checksum(reply,sizeof reply));
                vg_multi_routes(routes);
                continue;
            }
            if(frame[3]>=250){''')
s=replace(s,'                if(!vg_control(frame[3],frame[2])){send_byte(0x45);continue;}','''                if(frame[3]==250&&frame[2]==87&&
                   (usb_status()==USB_PLAYING||fw_busy()||!mp_route_edit(0,0))){
                    send_byte(0x45);continue;
                }
                if(!vg_control(frame[3],frame[2])){send_byte(0x45);continue;}''')
s=replace(s,'                send_bytes(reply,sizeof reply);send_byte(checksum(reply,sizeof reply));continue;\n            }\n            if(frame[3]||frame[2]<1', '''                send_bytes(reply,sizeof reply);send_byte(checksum(reply,sizeof reply));
                if(vg_multi_active()){
                    RouteView routes[16];mp_route_view(routes);vg_multi_routes(routes);
                }
                continue;
            }
            if(frame[3]||frame[2]<1''')
s=replace(s,'            if((active && now>=clock_due)||r[4]==MP_DONE){','''            if(vg_multi_active()){
                RouteView routes[16];mp_route_view(routes);vg_multi_routes(routes);
            }
            if((active && now>=clock_due)||r[4]==MP_DONE){''')
s=replace(s,'(aux>=80&&aux<=83)','(aux>=80&&aux<=83)||(aux>=84&&aux<=87&&vg_multi_active())')
p.write_text(s)
