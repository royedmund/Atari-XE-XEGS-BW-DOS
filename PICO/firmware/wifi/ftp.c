// Foreground EPSV binary download. Never trust a server-supplied IP or local path.
#include "ftp.h"
#include "lwip/tcp.h"
#include "lwip/dns.h"
#include "pico/stdlib.h"
#include "ff.h"
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
static const Settings *cfg;
static struct tcp_pcb *ctl,*data;
static ip_addr_t remote;
static FIL file;
static char line[384],dest[40],status[41]="G GET FILE";
static unsigned len,stage,generation,total;
static bool writing,failed,eof,complete;
static uint64_t deadline;
static struct pbuf *pending;
static const char temp[]="0:/TRANSFER/WFTP.TMP";
static void touch(void){deadline=time_us_64()+30000000;}
static void dispose(struct tcp_pcb *p){
    if(p){tcp_recv(p,NULL);tcp_err(p,NULL);tcp_abort(p);}
}
void ftp_stop(void){
    generation++;
    dispose(data);dispose(ctl);ctl=data=NULL;
    if(pending){pbuf_free(pending);pending=NULL;}
    if(writing){f_close(&file);f_unlink(temp);writing=false;}
    stage=0;failed=complete=eof=false;
}
const char *ftp_status(void){return status;}
static void error(void *arg,err_t e){
    if(arg)data=NULL;else ctl=NULL;
    failed=true;
}
static void command(const char *cmd,const char *value){
    char msg[200];
    int n=snprintf(msg,sizeof msg,"%s%s\r\n",cmd,value);
    if(!ctl||n<0||(size_t)n>=sizeof msg||tcp_write(ctl,msg,n,TCP_WRITE_FLAG_COPY)!=ERR_OK)failed=true;
}
static err_t binary(void *a,struct tcp_pcb *p,struct pbuf *b,err_t e){
    if(!b){eof=true;return ERR_OK;}
    if(pending)return ERR_MEM;
    pending=b;touch();return ERR_OK;
}
static err_t opened(void *a,struct tcp_pcb *p,err_t e){
    tcp_recv(p,binary);stage=7;command("RETR ",cfg->path);return ERR_OK;
}
static void dispatch(int n){
    touch();
    if(stage==2&&n==220){command("USER ",cfg->user);stage=3;}
    else if(stage==3&&n==331){command("PASS ",cfg->pass);stage=4;}
    else if((stage==3||stage==4)&&n==230){command("TYPE I","");stage=5;}
    else if(stage==5&&n==200){command("EPSV","");stage=6;}
    else if(stage==6&&n==229){
        char *s=strstr(line,"(|||"),*end;
        if(!s){failed=true;return;}
        unsigned long port=strtoul(s+4,&end,10);
        if(port<1024||port>65535||strncmp(end,"|)",2)){failed=true;return;}
        data=tcp_new();
        if(!data){failed=true;return;}
        tcp_arg(data,(void*)1);tcp_err(data,error);
        if(tcp_connect(data,&remote,port,opened)!=ERR_OK)failed=true;
        stage=9;
    }else if(stage==7&&(n==125||n==150))stage=8;
    else if(stage==8&&(n==226||n==250))complete=true;
    else failed=true;
}
static err_t control(void *a,struct tcp_pcb *p,struct pbuf *b,err_t e){
    if(!b){if(!complete)failed=true;return ERR_OK;}
    for(struct pbuf *q=b;q&&!failed;q=q->next)for(unsigned i=0;i<q->len&&!failed;i++){
        uint8_t c=((uint8_t*)q->payload)[i];
        if(c=='\n'){
            line[len]=0;
            if(len>=4&&line[3]==' '&&strspn(line,"0123456789")==3)dispatch(atoi(line));
            len=0;
        }else if(c!='\r'){
            if(len>=sizeof line-1)failed=true;else line[len++]=c;
        }
    }
    tcp_recved(p,b->tot_len);pbuf_free(b);return ERR_OK;
}
static void dns_done(const char *s,const ip_addr_t *ip,void *arg){
    if((uintptr_t)arg!=generation||stage!=1)return;
    if(!ip||!(ctl=tcp_new())){failed=true;return;}
    remote=*ip;tcp_recv(ctl,control);tcp_err(ctl,error);
    if(tcp_connect(ctl,ip,21,NULL)!=ERR_OK)failed=true;
    stage=2;
}
void ftp_begin(const Settings *c){
    if(stage)return;
    cfg=c;
    const char *name=strrchr(cfg->path,'/');
    name=name?name+1:cfg->path;
    const char *dot=strchr(name,'.');
    size_t base=dot?(size_t)(dot-name):strlen(name);
    if(!cfg->ftp[0]||!base||base>8||!strcmp(name,"WFTP.TMP")||
       (dot&&(strlen(dot)<2||strlen(dot)>4||strchr(dot+1,'.')))||
       strspn(name,"ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.")!=strlen(name)){
        strcpy(status,"CHECK FTP HOST / UPPERCASE 8.3 FILE");return;
    }
    snprintf(dest,sizeof dest,"0:/TRANSFER/%s",name);
    static FILINFO info;
    if(f_stat(dest,&info)!=FR_NO_FILE||f_open(&file,temp,FA_CREATE_NEW|FA_WRITE)!=FR_OK){
        strcpy(status,"EXISTS OR TRANSFER FOLDER ERROR");return;
    }
    writing=true;len=total=0;stage=1;generation++;touch();
    strcpy(status,"GETTING FILE");
    ip_addr_t ip;
    err_t e=dns_gethostbyname(cfg->ftp,&ip,dns_done,(void*)(uintptr_t)generation);
    if(e!=ERR_INPROGRESS)dns_done(cfg->ftp,e==ERR_OK?&ip:NULL,(void*)(uintptr_t)generation);
}
void ftp_poll(void){
    if(!stage)return;
    if(failed||time_us_64()>deadline){
        strcpy(status,"FTP ERROR / TIMEOUT");ftp_stop();return;
    }
    if(pending){
        for(struct pbuf *q=pending;q;q=q->next){
            UINT n;
            if(total+q->len>8388480||f_write(&file,q->payload,q->len,&n)!=FR_OK||n!=q->len){
                strcpy(status,"WRITE ERROR OR FILE TOO LARGE");ftp_stop();return;
            }
            total+=n;
        }
        tcp_recved(data,pending->tot_len);pbuf_free(pending);pending=NULL;
        snprintf(status,sizeof status,"RECEIVED %u BYTES",total);
    }
    if(complete&&eof){
        writing=false;
        if(f_close(&file)==FR_OK&&f_rename(temp,dest)==FR_OK)
            snprintf(status,sizeof status,"SAVED %u BYTES",total);
        else{f_unlink(temp);strcpy(status,"SAVE FAILED");}
        ftp_stop();
    }
}
