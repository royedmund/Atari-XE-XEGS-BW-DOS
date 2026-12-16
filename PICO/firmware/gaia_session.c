#include "gaia_session.h"
#include <string.h>
bool gaia_busy(const gaia_session *s){unsigned st=atomic_load(&s->state);return st==GS_QUEUED||st==GS_WAIT;}
bool gaia_submit(gaia_session *s,unsigned op){
    if(op<1||op>11||gaia_busy(s)||(op>1&&!atomic_load(&s->device)))return false;
    s->op=op;atomic_store(&s->state,GS_QUEUED);return true;
}
void gaia_session_reply(const gaia_session *s,uint8_t out[GAIA_REPLY]){
    memset(out,0,GAIA_REPLY);memcpy(out,"GSH!",4);out[4]=1;
    unsigned st=atomic_load(&s->state);out[5]=(uint8_t)st;
    out[6]=(uint8_t)atomic_load(&s->device);out[7]=(uint8_t)s->op;
    if(st==GS_DONE||(st==GS_ERROR&&(s->op==6||s->op==11))){
        out[8]=s->length;memcpy(out+10,s->data,s->length);
    }
}
static void dump_finish(gaia_session *s,uint8_t reason){
    gaia_dump_summary(&s->dump,reason,s->data);s->length=GAIA_DUMP_SUMMARY;
    atomic_store(&s->state,reason?GS_ERROR:GS_DONE);
}
static bool repair_send(gaia_session *s,gaia_send_fn send){
    uint8_t msg[17],pack[24];
    size_t n=gaia_dump_range(s->repair_off,s->repair_len,msg);
    size_t k=gaia_usb_encode(msg,n,0,pack,sizeof pack);
    if(!k)return false;
    for(size_t i=0;i<k;i++){uint8_t *p=pack+i*4;if(!send(p[0]&15,p[1],p[2],p[3],false))return false;}
    return true;
}
static void repair_tick(gaia_session *s,uint32_t ms,gaia_send_fn send){
    if(s->dump.complete==GAIA_DUMP_BLOCKS){dump_finish(s,0);return;}
    if((uint32_t)(ms-s->start)>=10000u){dump_finish(s,1);return;}
    if(s->repair_pending){
        if(gaia_dump_covered(&s->dump,s->repair_off,s->repair_len)){
            s->repair_pending=false;s->repair_cursor=s->repair_off+s->repair_len;s->repair_at=ms;
        }else if((uint32_t)(ms-s->repair_at)>=150u){
            if(s->repair_tries<2){s->repair_tries++;s->repair_at=ms;if(!repair_send(s,send))dump_finish(s,2);}
            else{s->repair_pending=false;s->repair_cursor=s->repair_off+s->repair_len;s->repair_at=ms;}
        }
        return;
    }
    if((uint32_t)(ms-s->repair_at)<20u)return;
    if(!gaia_dump_missing(&s->dump,s->repair_cursor,&s->repair_off,&s->repair_len)){dump_finish(s,1);return;}
    s->repair_pending=true;s->repair_tries=1;s->repair_at=ms;
    if(!repair_send(s,send))dump_finish(s,2);
}
void gaia_session_tick(gaia_session *s,uint32_t ms,gaia_send_fn send){
    unsigned st=atomic_load(&s->state);
    if(st==GS_WAIT){
        if(s->op==11){repair_tick(s,ms,send);return;}
        if((uint32_t)(ms-s->start)>=3000u){
            if((s->op==6||s->op==11))dump_finish(s,1);else atomic_store(&s->state,GS_ERROR);
        }return;
    }
    if(st!=GS_QUEUED)return;
    s->length=0;
    if(s->op==11){
        if(!s->dump_started){atomic_store(&s->state,GS_ERROR);return;}
        s->repair_cursor=0;s->repair_pending=false;s->repair_at=ms;s->start=ms;
        s->rx=(gaia_rx){0};atomic_store(&s->state,GS_WAIT);return;
    }
    if(s->op>=7){
        unsigned b=s->op-7,off,size;gaia_dump_layout(b,&off,&size);
        if(s->dump.coverage[b]!=size){atomic_store(&s->state,GS_ERROR);return;}
        s->length=(uint8_t)size;memcpy(s->data,s->dump.data+off,size);
        atomic_store(&s->state,GS_DONE);return;
    }
    uint8_t msg[17],pack[24];size_t n;
    if(s->op==1){atomic_store(&s->device,0);s->dump_started=false;memset(&s->dump,0,sizeof s->dump);n=gaia_identity_request(msg);}
    else if(s->op==6){memset(&s->dump,0,sizeof s->dump);s->dump_started=true;n=gaia_dump_request(msg);}
    else n=gaia_read_block((uint8_t)atomic_load(&s->device),s->op-2,msg);
    size_t k=gaia_usb_encode(msg,n,0,pack,sizeof pack);s->rx=(gaia_rx){0};
    bool ok=k!=0;
    for(size_t i=0;ok&&i<k;i++){uint8_t *p=pack+i*4;ok=send(p[0]&15,p[1],p[2],p[3],false);}
    if(!ok){if((s->op==6||s->op==11))dump_finish(s,2);else atomic_store(&s->state,GS_ERROR);return;}
    s->start=ms;atomic_store(&s->state,GS_WAIT);
}
void gaia_session_receive(gaia_session *s,const uint8_t *p,size_t n){
    if(atomic_load(&s->state)!=GS_WAIT)return;
    if(n%4){if((s->op==6||s->op==11)&&s->dump.rejected<255)s->dump.rejected++;s->rx=(gaia_rx){0};return;}
    for(size_t i=0;i<n;i+=4){
        int rc=gaia_usb_feed(&s->rx,p+i,0);
        if(rc<0){if((s->op==6||s->op==11)&&s->dump.rejected<255)s->dump.rejected++;continue;}
        if(rc!=1)continue;
        uint8_t d;
        if((s->op==6||s->op==11)){
            gaia_dump_accept(&s->dump,s->rx.bytes,s->rx.len,(uint8_t)atomic_load(&s->device));
            if(s->dump.complete==GAIA_DUMP_BLOCKS){dump_finish(s,0);return;}
            continue;
        }
        if(s->op==1){
            if(!gaia_identity_reply(s->rx.bytes,s->rx.len,&d))continue;
            atomic_store(&s->device,d);s->length=0;
        }else{
            if(!gaia_decode_block(s->rx.bytes,s->rx.len,(uint8_t)atomic_load(&s->device),s->op-2,s->data,sizeof s->data))continue;
            s->length=s->op==2?61:62;
        }
        atomic_store(&s->state,GS_DONE);return;
    }
}
void gaia_session_disconnect(gaia_session *s){
    atomic_store(&s->device,0);s->dump_started=false;
    unsigned st=atomic_load(&s->state);
    if((s->op==6||s->op==11)&&st==GS_WAIT)dump_finish(s,3);
    else if((s->op==6||s->op==11)&&st==GS_QUEUED){if(s->op==6)memset(&s->dump,0,sizeof s->dump);dump_finish(s,3);}
    else atomic_store(&s->state,GS_ERROR);
}
