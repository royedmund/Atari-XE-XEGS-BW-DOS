#include "console.h"
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
#include <stdio.h>

bool parse_settings(Settings *cfg,char *data){
    memset(cfg,0,sizeof *cfg);cfg->port=23;cfg->sync=cfg->sydney=true;
    strcpy(cfg->ntp,"au.pool.ntp.org");
    bool time_section=false;
    for(char *k=strtok(data,"\r\n");k;k=strtok(NULL,"\r\n")){
        if(*k=='['){time_section=!strcmp(k,"[TIME]");continue;}
        if(*k=='#'||*k==';')continue;
        char *v=strchr(k,'=');
        if(!v)return false;
        *v++=0;
#define FIELD(n,f) if(!strcmp(k,n)){if(strlen(v)>=sizeof cfg->f)return false;strcpy(cfg->f,v);continue;}
        FIELD("FTP_HOST",ftp)
        FIELD("FTP_PATH",path)
        FIELD("FTP_USER",user)
        FIELD("FTP_PASSWORD",pass)
        FIELD("SSID",ssid)
        FIELD("PASSWORD",password)
        FIELD("HOST",host)
        FIELD("NTP_SERVER",ntp)
#undef FIELD
        if(time_section&&!strcmp(k,"OFFSET")){
            const char *digits=v+(*v=='+'||*v=='-');
            if(cfg->fixed_offset||!*digits||strlen(digits)>2||
               strspn(digits,"0123456789")!=strlen(digits))return false;
            int hours=atoi(v);
            if(hours < -12 || hours > 14)return false;
            cfg->fixed_offset=true;
            cfg->offset_hours=hours;
        }
        if(!strcmp(k,"PORT")){
            char *end;
            unsigned long p=strtoul(v,&end,10);
            if(*end||!p||p>65535)return false;
            cfg->port=p;
        }
        if(!strcmp(k,"AUTO_SYNC"))cfg->sync=!strcmp(v,"YES");
        if(!strcmp(k,"FILE_MANAGER"))cfg->files=!strcmp(v,"YES");
        if(!strcmp(k,"WIRELESS_UPDATE"))cfg->updates=!strcmp(v,"YES");
        if(!strcmp(k,"TIMEZONE"))cfg->sydney=!strcmp(v,"Australia/Sydney");
    }
    return *cfg->ssid && strlen(cfg->password)>=8;
}

/* VT100/VT102-compatible state machine. 7-bit input, fixed physical geometry.
 * The same buffers serve the legacy WF1 console and the VGA terminal.
 * VGA owns the full 95 ASCII + 32 DEC graphics glyph repertoire. */
enum { TEXT, ESCAPE, CSI, CSI_IGNORE, STRING, STRING_ESC, CHARSET, HASH, ESC_INTERMEDIATE };
enum { ATTR_UNDERLINE=64, ATTR_BLINK=128 };
enum { ASCII_SET, DEC_SET, UK_SET };
static uint8_t screen[2400],sent[2400],attrs[2400];
static uint8_t x,y,fg,bg,rendition,inv,gset[2],shift;
static uint8_t esc,charset_slot,tn,verb,sub,option;
static unsigned param[16],idx,next;
static unsigned cols,rows,blocks,scrolls,top,bottom;
static uint64_t dirty;
static bool tabs[80],private_csi,wrap,visible,autowrap,origin,insert_mode;
static bool app_cursor,screen_reverse,newline_mode,vga_console,serial_console,conceal;
static bool newline_changed;
static struct {
    uint8_t x,y,fg,bg,rendition,inv,gset[2],shift;
    bool wrap,origin,autowrap,conceal;
} saved;
const uint8_t *console_attrs(void){return attrs;}
bool console_reverse(void){return screen_reverse;}
static uint64_t all_blocks(void){return (UINT64_C(1)<<blocks)-1;}
static unsigned clip(unsigned n,unsigned limit){return n>limit?limit:n;}
static unsigned at(void){return y*cols+x;}
// A WF1 payload is one 40-cell block. Track the transmitted cursor too.
static void mark(void){dirty|=UINT64_C(1)<<(at()/40);}
static uint8_t colour(void){return fg|(bg<<3)|rendition;}
static void clear_cells(unsigned start,unsigned n){
    if(!n)return;
    memset(screen+start,inv,n);
    memset(attrs+start,colour()&63,n);
    for(unsigned b=start/40;b<=(start+n-1)/40;b++)dirty|=UINT64_C(1)<<b;
}
static void save_cursor(void){
    saved.x=x;saved.y=y;saved.fg=fg;saved.bg=bg;
    saved.rendition=rendition;saved.inv=inv;saved.shift=shift;
    memcpy(saved.gset,gset,2);saved.wrap=wrap;saved.origin=origin;
    saved.autowrap=autowrap;saved.conceal=conceal;
}
static void restore_cursor(void){
    origin=saved.origin;autowrap=saved.autowrap;conceal=saved.conceal;
    x=clip(saved.x,cols-1);y=clip(saved.y,rows-1);
    if(origin){if(y<top)y=top;if(y>bottom)y=bottom;}
    fg=saved.fg;bg=saved.bg;rendition=saved.rendition;inv=saved.inv;
    shift=saved.shift;memcpy(gset,saved.gset,2);wrap=saved.wrap;
}
static void reset_terminal(void){
    x=y=fg=bg=inv=rendition=esc=next=scrolls=shift=0;fg=7;
    gset[0]=gset[1]=ASCII_SET;
    top=0;bottom=rows-1;visible=autowrap=true;
    wrap=origin=insert_mode=app_cursor=screen_reverse=conceal=false;
    newline_mode=false;newline_changed=false;
    for(unsigned i=0;i<80;i++)tabs[i]=i>0&&i%8==0;
    memset(attrs,7,sizeof attrs);memset(screen,0,sizeof screen);
    /* RIS may arrive after data was already sent to the Atari. Keep the
       previous image so the legacy packed protocol can clear it correctly. */
    dirty=all_blocks();
    save_cursor();
}
void console_start(bool wide){
    cols=wide?80:40;rows=wide?25:24;blocks=cols*rows/40;
    vga_console=serial_console=false;
    tn=verb=sub=option=0;
    memset(sent,0,sizeof sent);
    reset_terminal();
}
void console_size80(bool tall){
    console_start(true);
    if(tall){rows=30;blocks=60;}
    vga_console=true;reset_terminal();
}
void console_serial(bool wired){serial_console=wired;}
void console_reset(void){console_start(false);}
unsigned console_scrolls(void){unsigned n=scrolls;scrolls=0;return n;}
static void home(void){x=0;y=origin?top:0;wrap=false;}
static void scroll_region(unsigned first,unsigned last,unsigned n,bool down){
    unsigned height=last-first+1;
    n=clip(n,height);
    if(!n)return;
    unsigned start=first*cols,move=(height-n)*cols,shift_cells=n*cols;
    if(down){
        memmove(screen+start+shift_cells,screen+start,move);
        memmove(attrs+start+shift_cells,attrs+start,move);
        clear_cells(start,shift_cells);
    }else{
        memmove(screen+start,screen+start+shift_cells,move);
        memmove(attrs+start,attrs+start+shift_cells,move);
        clear_cells(start+move,shift_cells);
        if(!vga_console&&cols==80&&first==0&&last==rows-1){
            // Only full-screen upward scrolling can rotate Atari LMS rows.
            memmove(sent,sent+shift_cells,move);
            memset(sent+move,0,shift_cells);
            scrolls=clip(scrolls+n,rows);
        }
    }
    dirty=all_blocks();
}
static void lf(void){
    if(y==bottom)scroll_region(top,bottom,1,false);
    else if(y+1u<rows)y++;
    wrap=false;
}
static void ri(void){
    if(y==top)scroll_region(top,bottom,1,true);
    else if(y)y--;
    wrap=false;
}
static void vertical(unsigned n,bool down){
    unsigned first=0,last=rows-1;
    if(y>=top&&y<=bottom){first=top;last=bottom;}
    if(down)y=clip(y+n,last);
    else y-=clip(n,y-first);
}
static unsigned value(unsigned i,unsigned fallback){
    return i<=idx&&param[i]?param[i]:fallback;
}
static void move_chars(unsigned n,bool right){
    unsigned start=at(),remaining=cols-x;
    n=clip(n,remaining);
    if(right){
        memmove(screen+start+n,screen+start,remaining-n);
        memmove(attrs+start+n,attrs+start,remaining-n);
        clear_cells(start,n);
    }else{
        memmove(screen+start,screen+start+n,remaining-n);
        memmove(attrs+start,attrs+start+n,remaining-n);
        clear_cells(start+remaining-n,n);
    }
    dirty=all_blocks();
}
static void rendition_reset(void){fg=7;bg=inv=rendition=0;conceal=false;}
static void sgr(void){
    for(unsigned i=0;i<=idx;i++){
        unsigned v=param[i];
        if(!v)rendition_reset();
        else if(v==4)rendition|=ATTR_UNDERLINE;
        else if(v==5||v==6)rendition|=ATTR_BLINK;
        else if(v==7)inv=128;
        else if(v==8)conceal=true;
        else if(v==24)rendition&=~ATTR_UNDERLINE;
        else if(v==25)rendition&=~ATTR_BLINK;
        else if(v==27)inv=0;
        else if(v==28)conceal=false;
        else if(v==39)fg=7;
        else if(v==49)bg=0;
        else if(v>=30&&v<=37)fg=v-30;
        else if(v>=40&&v<=47)bg=v-40;
        else if(v>=90&&v<=97)fg=v-90;
        else if(v>=100&&v<=107)bg=v-100;
        else if((v==38||v==48)&&i<idx){
            // Consume unsupported extended colour parameters as one group.
            unsigned type=param[++i];
            i=clip(i+(type==2?3:type==5?1:0),idx);
        }
    }
}
static void reply(const char *s){telnet_out((const uint8_t *)s,(unsigned)strlen(s));}
static void cursor_report(void){
    char answer[20];unsigned r=y+1-(origin&&y>=top?top:0);
    int len=snprintf(answer,sizeof answer,"\033[%u;%uR",r,x+1u);
    if(len>0&&(unsigned)len<sizeof answer)telnet_out((const uint8_t *)answer,(unsigned)len);
}
static void csi(uint8_t c){
    unsigned n=value(0,1),pos=at();
    if(private_csi){
        if(c=='h'||c=='l')for(unsigned i=0;i<=idx;i++){
            bool enabled=c=='h';
            switch(param[i]){
            case 1:app_cursor=enabled;break;
            case 5:screen_reverse=enabled;dirty=all_blocks();break;
            case 6:origin=enabled;home();break;
            case 7:autowrap=enabled;wrap=false;break;
            case 25:visible=enabled;break;
            default:break;
            }
        }
        return;
    }
    switch(c){
    case 'A':vertical(n,false);break;
    case 'B':case 'e':vertical(n,true);break;
    case 'C':case 'a':x=clip(x+n,cols-1);break;
    case 'D':x-=clip(n,x);break;
    case 'E':vertical(n,true);x=0;break;
    case 'F':vertical(n,false);x=0;break;
    case 'H':case 'f':
        y=origin?top+clip(n-1,bottom-top):clip(n-1,rows-1);
        x=clip(value(1,1)-1,cols-1);break;
    case 'd':y=origin?top+clip(n-1,bottom-top):clip(n-1,rows-1);break;
    case 'G':case '`':x=clip(n-1,cols-1);break;
    case 'J':
        if(param[0]==0)clear_cells(pos,cols*rows-pos);
        if(param[0]==1)clear_cells(0,pos+1);
        if(param[0]==2)clear_cells(0,cols*rows);
        return;
    case 'K':
        if(param[0]==0)clear_cells(pos,cols-x);
        if(param[0]==1)clear_cells(cols*y,x+1);
        if(param[0]==2)clear_cells(cols*y,cols);
        return;
    case 'X':clear_cells(pos,clip(n,cols-x));return;
    case '@':move_chars(n,true);break;
    case 'P':move_chars(n,false);break;
    case 'L':if(y>=top&&y<=bottom)scroll_region(y,bottom,n,true);break;
    case 'M':if(y>=top&&y<=bottom)scroll_region(y,bottom,n,false);break;
    case 'S':scroll_region(top,bottom,n,false);break;
    case 'T':scroll_region(top,bottom,n,true);break;
    case 'r':{
        unsigned lo=value(0,1),hi=value(1,rows);
        if(lo<hi&&hi<=rows){top=lo-1;bottom=hi-1;home();}
        return;
    }
    case 'm':sgr();return;
    case 's':save_cursor();return;
    case 'u':restore_cursor();return;
    case 'g':
        if(param[0]==0)tabs[x]=false;
        if(param[0]==3)memset(tabs,0,sizeof tabs);
        return;
    case 'h':case 'l':
        for(unsigned i=0;i<=idx;i++){
            if(param[i]==4)insert_mode=c=='h';
            if(param[i]==20){newline_mode=c=='h';newline_changed=true;}
        }return;
    case 'c':if(!param[0])reply(vga_console?"\033[?6c":"\033[?1;0c");return;
    case 'n':
        if(param[0]==5)reply("\033[0n");
        if(param[0]==6)cursor_report();
        return;
    default:return;
    }
    wrap=false;
}
static void negotiate(uint8_t c){
    bool yes=verb==253?(c==31||c==24||c==3):(c==1||c==3);
    uint8_t msg[]={255,verb==253?(yes?251:252):(yes?253:254),c};
    if(verb==253||verb==251)telnet_out(msg,3);
    if(verb==253&&c==31)telnet_out((uint8_t[]){255,250,31,0,cols,0,rows,255,240},9);
}
void console_feed(uint8_t c){
    if(tn==1){
        verb=c;tn=c==250?3:c>=251&&c<=254?2:0;
        if(c==255)console_raw(c);
        return;
    }
    if(tn==2){negotiate(c);tn=0;return;}
    if(tn==3){option=c;sub=0;tn=4;return;}
    if(tn==4){if(c==255)tn=5;else sub=c;return;}
    if(tn==5){
        if(c==240&&option==24&&sub==1){
            uint8_t name[]={255,250,24,0,'V','T','1','0',vga_console?'2':'0',255,240};
            telnet_out(name,sizeof name);
        }
        tn=c==240?0:4;return;
    }
    if(c==255){tn=1;return;}
    console_raw(c);
}
const uint8_t *console_cells(unsigned *pos){
    *pos=visible?at():2400;
    return screen;
}
void console_key(uint8_t c){
    if(c==155){
        uint8_t enter[]={13,10};
        // Preserve existing Telnet login behaviour unless LNM is negotiated.
        // UART defaults to CR, Telnet NVT sends CR NUL when LNM is reset.
        if(newline_changed&&!newline_mode&&!serial_console)enter[1]=0;
        unsigned n=newline_mode||!serial_console?2:1;
        telnet_out(enter,n);
    }else if(c>=28&&c<=31){
        uint8_t key[]={27,app_cursor?'O':'[',"ABDC"[c-28]};
        telnet_out(key,sizeof key);
    }else{
        if(c==126)c=8;
        if(c==127)c=9;
        if(c<128)telnet_out(&c,1);
    }
}
static void printable(uint8_t c){
    if(wrap){if(autowrap){x=0;lf();}wrap=false;}
    if(insert_mode)move_chars(1,true);
    uint8_t code=(cols==80||c<96)?c-32:c;
    if(gset[shift]==DEC_SET&&c>='_'&&c<='~'){
        static const char approx[]={
            ' ','*','#','H','F','C','L','o','+','N','V','+','+','+','+','+',
            '-','-','-','-','-','+','+','+','+','|','<','>','p','!','L','.'
        };
        // On the Atari-only displays use a small ASCII substitute.
        if(vga_console)code=95+c-'_';
        else{
            unsigned i=c-'_';
            char a=approx[i];
            code=(cols==80||a<96)?a-32:a;
        }
    }else if(gset[shift]==UK_SET&&c=='#'&&vga_console)code=125; // DEC pound glyph
    screen[at()]=code|inv;
    attrs[at()]=conceal?(bg|(bg<<3)):colour();
    mark();
    if(x+1u<cols)x++;else wrap=autowrap;
}
static void control(uint8_t c){
    switch(c){
    case 8:if(x)x--;wrap=false;break;
    case 9:
        if(x+1u<cols)do{x++;}while(x+1u<cols&&!tabs[x]);
        wrap=false;break;
    case 10:case 11:case 12:if(newline_mode)x=0;lf();break;
    case 13:x=0;wrap=false;break;
    case 14:shift=1;break;
    case 15:shift=0;break;
    default:break;
    }
}
static void escape_byte(uint8_t c){
    esc=TEXT;
    switch(c){
    case '[':esc=CSI;idx=0;private_csi=false;memset(param,0,sizeof param);break;
    case ']':case 'P':case '^':case '_':esc=STRING;break;
    case '(':case ')':charset_slot=c==')';esc=CHARSET;break;
    case '#':esc=HASH;break;
    case '7':save_cursor();break;
    case '8':restore_cursor();break;
    case 'D':lf();break;
    case 'E':x=0;lf();break;
    case 'M':ri();break;
    case 'H':tabs[x]=true;break;
    case 'Z':reply(vga_console?"\033[?6c":"\033[?1;0c");break;
    case 'c':{
        unsigned pending=scrolls;
        reset_terminal();scrolls=pending;break;
    }
    default:if(c>=0x20&&c<=0x2f)esc=ESC_INTERMEDIATE;break;
    }
}
void console_raw(uint8_t c){
    mark();
    if(c==24||c==26){esc=TEXT;return;} // CAN/SUB cancel incomplete sequences.
    if(esc==STRING||esc==STRING_ESC){
        if(c==7||(esc==STRING_ESC&&c=='\\'))esc=TEXT;
        else esc=c==27?STRING_ESC:STRING;
        return;
    }
    if(c==27){esc=ESCAPE;return;}
    if(c<32){control(c);mark();return;} // C0 works even inside CSI.
    if(c==127||c>=128)return; // VT100 uses 7-bit controls and characters.
    switch(esc){
    case ESCAPE:escape_byte(c);break;
    case CHARSET:
        if(c=='0'||c=='B'||c=='A')gset[charset_slot]=c=='0'?DEC_SET:c=='A'?UK_SET:ASCII_SET;
        esc=TEXT;break;
    case HASH:
        if(c=='8'){
            memset(screen,'E'-32,cols*rows);memset(attrs,7,cols*rows);
            dirty=all_blocks();home();
        }
        esc=TEXT;break;
    case ESC_INTERMEDIATE:if(c>=0x30)esc=TEXT;break;
    case CSI:
        if(c=='?'&&idx==0&&!param[0]&&!private_csi)private_csi=true;
        else if(c>='0'&&c<='9')param[idx]=clip(param[idx]*10+c-'0',999);
        else if(c==';'){if(idx+1<sizeof param/sizeof param[0])idx++;else esc=CSI_IGNORE;}
        else if(c>=0x40&&c<=0x7e){csi(c);esc=TEXT;}
        else esc=CSI_IGNORE;
        break;
    case CSI_IGNORE:if(c>=0x40&&c<=0x7e)esc=TEXT;break;
    default:printable(c);break;
    }
    mark();
}
unsigned console_row(uint8_t *dest){
    while(dirty){
        while(!(dirty&(UINT64_C(1)<<next)))next=(next+1)%blocks;
        unsigned block=next,at=y*cols+x;
        dirty&=~(UINT64_C(1)<<block);next=(next+1)%blocks;
        memcpy(dest,screen+40*block,40);
        if(visible&&block==at/40)dest[at%40]^=128;
        if(cols==80){
            uint8_t *old=sent+40*block;
            if(!memcmp(old,dest,40))continue;
            memcpy(old,dest,40);
        }
        return block;
    }
    return 255;
}

/* WF1 wide poll 12. Take one coherent image per transaction after TCP
 * coalescing. Compare pairs (one ANTIC byte) with the Atari's last image.
 * Re-scan from the first unsent block next poll, skipping superseded frames.
 * 254 = packed [block + 64 if blank, first pair, pair count, literal pairs].
 * 255 terminates a partial packet. Dense blocks retain the legacy encoding. */
unsigned console_batch(uint8_t dest[40],bool quiet_cursor){
    static uint8_t frame[2000];
    if(cols!=80||rows!=25)return 255;
    memcpy(frame,screen,sizeof frame);
    if(visible&&!quiet_cursor)frame[y*80+x]^=128;
    unsigned used=0;
    memset(dest,255,40);
    for(unsigned scan=0;scan<50;scan++){
        unsigned block=next;
        uint8_t *src=frame+40*block,*old=sent+40*block;
        if(!memcmp(src,old,40)){next=(block+1)%50;continue;}
        unsigned i=0;
        unsigned base=used;
        while(i<40){
            if(!memcmp(src+i,old+i,2)){i+=2;continue;}
            unsigned start=i;
            bool blank=!src[i]&&!src[i+1];
            do{
                i+=2;
            }while(i<40 && memcmp(src+i,old+i,2) &&
                   (!blank || (!src[i]&&!src[i+1])));
            unsigned n=i-start;
            if(!base && used+3+(blank?0:n)>40){
                // Fragmented dense text costs more as runs. Replace any
                // partial records for this block with the original 40 bytes.
                memcpy(dest,src,40);memcpy(old,src,40);
                next=(block+1)%50;
                return block;
            }
            if(used+3+(blank?0:n)>40)return 254;
            dest[used++]=block+(blank?64:0);
            dest[used++]=start/2;
            dest[used++]=n/2;
            if(!blank){memcpy(dest+used,src+start,n);used+=n;}
            memcpy(old+start,src+start,n);
        }
        next=(block+1)%50;
    }
    return used?254:255;
}
