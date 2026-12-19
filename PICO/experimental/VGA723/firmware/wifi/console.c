#include "console.h"
#include <stdlib.h>
#include <string.h>
#include <ctype.h>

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

static uint8_t screen[2400],sent[2400],x,y,sx,sy,inv,esc,tn,verb,sub,option;
static uint8_t attrs[2400],fg,bg;
const uint8_t *console_attrs(void){return attrs;}
static unsigned param[8],idx,next;
static unsigned cols,rows,blocks,scrolls;
static uint64_t dirty;
static uint64_t all_blocks(void){return (UINT64_C(1)<<blocks)-1;}
static bool wrap,visible;
static unsigned clip(unsigned n,unsigned limit){return n>limit?limit:n;}
// A WF1 payload is one 40-cell block. Track the transmitted cursor too.
static void mark(void){dirty|=UINT64_C(1)<<((y*cols+x)/40);}
void console_start(bool wide){
    cols=wide?80:40;rows=wide?25:24;blocks=cols*rows/40;
    x=y=sx=sy=inv=esc=tn=next=scrolls=0;
    dirty=all_blocks();visible=true;wrap=false;
    fg=7;bg=0;memset(attrs,7,sizeof attrs);
    memset(screen,0,sizeof screen);
    memset(sent,0,sizeof sent);
}
void console_size80(bool tall){
    console_start(true);
    if(tall){rows=30;blocks=60;dirty=all_blocks();}
}
void console_reset(void){console_start(false);}
unsigned console_scrolls(void){
    unsigned n=scrolls;scrolls=0;return n;
}
static void lf(void){
    if(y+1u<rows)y++;
    else{
        unsigned size=(rows-1)*cols;
        memmove(screen,screen+cols,size);
        memmove(attrs,attrs+cols,size);memset(attrs+size,fg|(bg<<3),cols);
        memset(screen+size,0,cols);
        if(cols==80){
            // The Atari rotates its LMS pointers and blanks the recycled row.
            memmove(sent,sent+cols,size);
            memset(sent+size,0,cols);
            if(scrolls<rows)scrolls++;
            dirty=(dirty>>2)|(UINT64_C(3)<<(blocks-2));
        }else dirty=all_blocks();
    }
}
static void csi(uint8_t c){
    unsigned n=param[0]?param[0]:1,at=y*cols+x;
    switch(c){
    case 'A': y-=clip(n,y);break;
    case 'B': y=clip(y+n,rows-1);break;
    case 'C': x=clip(x+n,cols-1);break;
    case 'D': x-=clip(n,x);break;
    case 'H':case 'f':y=clip(n-1,rows-1);x=param[1]?clip(param[1]-1,cols-1):0;break;
    case 'G':x=clip(n-1,cols-1);break;
    case 'J':
        if(param[0]==0){memset(attrs+at,fg|(bg<<3),cols*rows-at);memset(screen+at,0,cols*rows-at);}
        if(param[0]==1){memset(attrs,fg|(bg<<3),at+1);memset(screen,0,at+1);}
        if(param[0]==2){memset(attrs,fg|(bg<<3),cols*rows);memset(screen,0,cols*rows);}
        dirty=all_blocks();break;
    case 'K':
        if(cols==80)dirty|=UINT64_C(3)<<(2*y);
        if(param[0]==0){memset(attrs+at,fg|(bg<<3),cols-x);memset(screen+at,0,cols-x);}
        if(param[0]==1){memset(attrs+cols*y,fg|(bg<<3),x+1);memset(screen+cols*y,0,x+1);}
        if(param[0]==2){memset(attrs+cols*y,fg|(bg<<3),cols);memset(screen+cols*y,0,cols);}
        break;
    case 'm':
        for(unsigned i=0;i<=idx;i++){
            unsigned v=param[i];
            if(!v||v==39)fg=7;
            if(!v||v==49)bg=0;
            if(v>=30&&v<=37)fg=v-30;
            if(v>=40&&v<=47)bg=v-40;
            if(v>=90&&v<=97)fg=v-90;
            if(v>=100&&v<=107)bg=v-100;
            if(param[i]==7)inv=128;
            if(!param[i]||param[i]==27)inv=0;
        }break;
    case 's':sx=x;sy=y;break;
    case 'u':x=sx;y=sy;break;
    case 'l':case 'h':if(n==25)visible=c=='h';break;
    }
}
static void negotiate(uint8_t c){
    // Support remote echo, suppress-go-ahead, window size and terminal type.
    bool yes=verb==253?(c==31||c==24||c==3):(c==1||c==3);
    uint8_t msg[]={255,verb==253?(yes?251:252):(yes?253:254),c};
    if(verb==253||verb==251)telnet_out(msg,3);
    if(verb==253&&c==31)telnet_out((uint8_t[]){255,250,31,0,cols,0,rows,255,240},9);
}
void console_feed(uint8_t c){
    if(tn==1){
        verb=c;tn=c==250?3:c>=251&&c<=254?2:0;return;
    }
    if(tn==2){negotiate(c);tn=0;return;}
    if(tn==3){option=c;sub=0;tn=4;return;}
    if(tn==4){if(c==255)tn=5;else sub=c;return;}
    if(tn==5){
        if(c==240&&option==24&&sub==1)
            telnet_out((uint8_t[]){255,250,24,0,'V','T','1','0','0',255,240},11);
        tn=c==240?0:4;return;
    }
    if(c==255){tn=1;return;}
    console_raw(c);
}
const uint8_t *console_cells(unsigned *pos){
    *pos=visible?y*cols+x:2000;
    return screen;
}
void console_raw(uint8_t c){
    mark();
    if(esc==1){
        esc=c=='['?2:c==']'?3:0;
        idx=0;memset(param,0,sizeof param);
        if(c=='7')csi('s');
        if(c=='8')csi('u');
    }else if(esc==3){if(c==7||c==92)esc=0;}
    else if(esc==2){
        if(c>='0'&&c<='9')param[idx]=clip(10*param[idx]+c-'0',999);
        else if(c==';')idx=clip(idx+1,7);
        else if(c>=64){csi(c);esc=0;wrap=false;}
    }else if(c==27)esc=1;
    else if(c==13){x=0;wrap=false;}
    else if(c==10){lf();wrap=false;}
    else if(c==8){if(x)x--;wrap=false;}
    else if(c==9){x=clip((x/8+1)*8,cols-1);wrap=false;}
    else if(c>=32&&c<127){
        if(wrap){x=0;lf();wrap=false;}
        attrs[cols*y+x]=fg|(bg<<3);
        screen[cols*y+x]=(cols==80||c<96?c-32:c)|inv;
        if(x<cols-1)x++;else wrap=true;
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
