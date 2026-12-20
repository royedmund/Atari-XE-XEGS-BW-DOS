// Included by vga.c. The terminal and VGAPLAY own the framebuffer exclusively.
// Reuse the terminal's dirty-cell cache for the existing 64-entry directory.
#include <stdio.h>
static bool jukebox;
static unsigned count_v, page_v, selected_v;
static char *item_v(unsigned i) { return (char *)previous + 33*i; }

static void text_v(unsigned y,unsigned x,unsigned width,unsigned colour,const char *s){
    for(unsigned i=0;i<width && x+i<80;i++){
        unsigned c=*s?(unsigned char)*s++:32;
        cell(y,x+i,(c>=32&&c<=126)?c-32:31,colour);
    }
}
static void track_v(unsigned i,bool selected){
    unsigned y=5+i%14;
    char num[8];
    snprintf(num,sizeof num,"%02u",i+1);
    unsigned ink=selected?6*8:7;
    text_v(y,2,5,selected?ink:6,num);
    text_v(y,7,36,ink,item_v(i));
    text_v(y,43,2,ink,selected?"<":"");
}
static void pick_v(unsigned index){
    if(index>=count_v)return;
    unsigned page=index/14;
    if(page!=page_v){
        page_v=page;
        for(unsigned n=0;n<14;n++){
            unsigned i=14*page+n;
            if(i<count_v)track_v(i,i==index);
            else text_v(5+n,2,43,7,"");
        }
    }else if(index!=selected_v){
        if(selected_v<count_v)track_v(selected_v,false);
        track_v(index,true);
    }
    selected_v=index;
    text_v(21,3,36,7,item_v(index));
    char pos[16];
    snprintf(pos,sizeof pos,"%02u / %02u",index+1,count_v);
    text_v(3,34,11,6,pos);
}
void vg_directory(unsigned op,unsigned n,const uint8_t *r){
    if(!jukebox || (op!=2&&op!=3) || r[4] || n>64)return;
    if(n){
        memcpy(item_v(n-1),r+8,32);
        item_v(n-1)[32]=0;
        return;
    }
    count_v=r[5]>64?64:r[5];
    page_v=selected_v=255;
    char path[48];
    snprintf(path,sizeof path,"%s%.32s",r[7]&2?"/MIDI/":"",(const char *)r+8);
    text_v(1,2,48,7,path);
    text_v(3,2,31,6,op==3?"FOLDERS":"MIDI TRACKS");
    text_v(3,45,1,3,r[7]&1?"+":"");
    if(!count_v){
        for(unsigned y=5;y<=18;y++)text_v(y,2,43,7,"");
        text_v(3,34,11,6,"00 / 00");
        text_v(21,3,36,7,"");
    }
}
void vg_time(const uint8_t *r){
    if(!jukebox || r[14]>20)return;
    text_v(21,49,5,6,(const char *)r+4);
    text_v(21,57,5,7,(const char *)r+9);
    for(unsigned i=0;i<20;i++)cell(23,49+i,128,i<r[14]?2:4);
}
static const char *const states_v[]={
    "READY","CHOOSE FOLDER","NO MIDI FILES","NO FOLDERS","LOADING",
    "WAITING FOR USB","PLAYING","FINISHED","MIDI FORMAT ERR","FILE ERROR",
    "SIZE ERROR","USB ERROR","STOPPED","SIO / SD ERROR"
};
void vg_close(void){
    if(jukebox){vga_stop();jukebox=false;}
}
bool vg_control(unsigned op,unsigned value){
    if(op==250 && value==86){
        if(jukebox)vg_close();
        if(!vga_start(27))return false;
        jukebox=true;count_v=0;page_v=selected_v=255;
        memset(pixels,0,sizeof pixels);
        memset(previous,0,sizeof previous);
        banner(0,"PICO / VGAPLAY","MIDI JUKEBOX");
        line(3,6,"                                                 OUTPUT",false);
        line(5,7,"                                                 1  GAIA      2  SC-55",false);
        line(6,7,"                                                 3  FB-01     4  EMT-10",false);
        line(7,7,"                                                 5  GENERAL MIDI",false);
        text_v(10,49,25,6,"PLAYBACK OPTIONS");
        text_v(12,49,12,7,"R  RANDOM");
        text_v(13,49,12,7,"L  LOOP");
        text_v(14,49,14,7,"S  ERROR SKIP");
        text_v(15,49,12,7,"D  DRUMS");
        line(19,6,"   SELECTION                                     PLAY TIME  /  TOTAL",false);
        text_v(21,55,1,7,"/");
        line(26,6,"   P / RETURN  Play or open     SPACE  Stop     - / =  Previous / next",false);
        line(27,7,"   F  Tracks / folders          U  Parent       ESC    Exit to BW-DOS",false);
        line(29,6,"   ATARI  /  16-channel MIDI activity                         PICO 2 W  0.7.25",true);
        return true;
    }
    if(!jukebox)return false;
    switch(op){
        case 251:vg_close();break;
        case 252:pick_v(value);break;
        case 253:
            for(unsigned i=0;i<4;i++){
                bool on=((value>>i)&1)^(i==3);
                text_v(12+i,66,4,on?2:7,on?"ON":"OFF");
            }
            break;
        case 254:
            if(value>=sizeof states_v/sizeof states_v[0])return false;
            text_v(23,3,30,value==6?2:3,states_v[value]);
            if(value<=4||value==12){
                text_v(21,49,13,7,"--:-- / --:--");
                text_v(23,49,20,7,"");
            }
            break;
        case 255:{
            const char *names[]={"SELECT 1-5","GAIA SH-01","SC-55","FB-01","EMT-10"};
            text_v(8,49,25,3,value==8?"GENERAL MIDI":names[value<=4?value:0]);
            break;
        }
        default:return false;
    }
    return true;
}
