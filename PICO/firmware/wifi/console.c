#include "console.h"
#include <stdlib.h>
#include <string.h>
#include <ctype.h>

bool parse_settings(Settings *cfg,char *data){
    memset(cfg,0,sizeof *cfg);cfg->port=23;cfg->automatic=cfg->sync=cfg->sydney=true;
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
        FIELD("FILE_KEY",key)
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
        if(!strcmp(k,"AUTOCONNECT"))cfg->automatic=!strcmp(v,"YES");
        if(!strcmp(k,"AUTO_SYNC"))cfg->sync=!strcmp(v,"YES");
        if(!strcmp(k,"FILE_MANAGER"))cfg->files=!strcmp(v,"YES");
        if(!strcmp(k,"WIRELESS_UPDATE"))cfg->updates=!strcmp(v,"YES");
        if(!strcmp(k,"TIMEZONE"))cfg->sydney=!strcmp(v,"Australia/Sydney");
    }
    if(strlen(cfg->key)!=64)cfg->files=false;
    for(char *p=cfg->key;*p;p++)if(!isxdigit((unsigned char)*p))cfg->files=false;
    return *cfg->ssid && strlen(cfg->password)>=8;
}

static uint8_t screen[960],x,y,sx,sy,inv,esc,tn,verb,sub,option;
static unsigned param[8],idx,next;
static uint32_t dirty;
static bool wrap,visible;
static unsigned clip(unsigned n,unsigned limit){return n>limit?limit:n;}
static void mark(void){dirty|=1u<<y;}
void console_reset(void){
    x=y=sx=sy=inv=esc=tn=next=0;
    dirty=0xffffff;visible=true;wrap=false;
    memset(screen,0,sizeof screen);
}
static void lf(void){
    if(y<23)y++;
    else{
        memmove(screen,screen+40,920);
        memset(screen+920,0,40);
        dirty=0xffffff;
    }
}
static void csi(uint8_t c){
    unsigned n=param[0]?param[0]:1,at=y*40+x;
    switch(c){
    case 'A': y-=clip(n,y);break;
    case 'B': y=clip(y+n,23);break;
    case 'C': x=clip(x+n,39);break;
    case 'D': x-=clip(n,x);break;
    case 'H':case 'f':y=clip(n-1,23);x=param[1]?clip(param[1]-1,39):0;break;
    case 'G':x=clip(n-1,39);break;
    case 'J':
        if(param[0]==0)memset(screen+at,0,960-at);
        if(param[0]==1)memset(screen,0,at+1);
        if(param[0]==2)memset(screen,0,960);
        dirty=0xffffff;break;
    case 'K':
        if(param[0]==0)memset(screen+at,0,40-x);
        if(param[0]==1)memset(screen+40*y,0,x+1);
        if(param[0]==2)memset(screen+40*y,0,40);
        break;
    case 'm':
        for(unsigned i=0;i<=idx;i++){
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
    if(verb==253&&c==31)telnet_out((uint8_t[]){255,250,31,0,40,0,24,255,240},9);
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
    else if(c==9){x=clip((x/8+1)*8,39);wrap=false;}
    else if(c>=32&&c<127){
        if(wrap){x=0;lf();wrap=false;}
        screen[40*y+x]=(c<96?c-32:c)|inv;
        if(x<39)x++;else wrap=true;
    }
    mark();
}
unsigned console_row(uint8_t *dest){
    if(!dirty)return 255;
    while(!(dirty&(1u<<next)))next=(next+1)%24;
    unsigned row=next;
    dirty&=~(1u<<row);next=(next+1)%24;
    memcpy(dest,screen+40*row,40);
    if(visible&&row==y)dest[x]^=128;
    return row;
}
