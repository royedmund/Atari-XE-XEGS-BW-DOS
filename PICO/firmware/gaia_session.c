#include "gaia_session.h"
#include <string.h>
bool gaia_busy(const gaia_session *s){unsigned st=atomic_load(&s->state);return st==GS_QUEUED||st==GS_WAIT;}
bool gaia_edit_field(unsigned index,unsigned *tone,unsigned *offset,unsigned *max){
    static const uint8_t offsets[GAIA_EDIT_FIELDS]={0,0x0c,0x0f,0x15,0x1d,0x10,0x11,0x12,0x13,0x17,0x18,0x19,0x1a};
    if(index>=GAIA_EDIT_COUNT)return false;
    *tone=index/GAIA_EDIT_FIELDS+1;*offset=offsets[index%GAIA_EDIT_FIELDS];*max=*offset?127:6;
    return true;
}
static bool edit_op(unsigned op){return op==12||op==13||(op>=GAIA_EDIT_BASE&&op<GAIA_EDIT_BASE+GAIA_EDIT_COUNT);}
bool gaia_submit_aux(gaia_session *s,unsigned op,unsigned value){
    unsigned tone,off,max;
    if(op>=GAIA_EDIT_BASE){
        if(!gaia_edit_field(op-GAIA_EDIT_BASE,&tone,&off,&max)||value>max)return false;
    }else if(op<1||op>13||value)return false;
    if(gaia_busy(s)||(op>1&&!atomic_load(&s->device)))return false;
    s->op=op;s->aux=(uint8_t)value;atomic_store(&s->state,GS_QUEUED);return true;
}
bool gaia_submit(gaia_session *s,unsigned op){return gaia_submit_aux(s,op,0);}
void gaia_session_reply(const gaia_session *s,uint8_t out[GAIA_REPLY]){
    memset(out,0,GAIA_REPLY);memcpy(out,"GSH!",4);out[4]=1;
    unsigned st=atomic_load(&s->state);out[5]=(uint8_t)st;
    out[6]=(uint8_t)atomic_load(&s->device);out[7]=(uint8_t)s->op;
    if(st==GS_DONE||(st==GS_ERROR&&(s->op==6||s->op==11))){
        out[8]=s->length;memcpy(out+10,s->data,s->length);
    }
}
static void dump_finish(gaia_session *s,uint8_t reason){
    s->edit_valid=!reason&&s->dump.complete==GAIA_DUMP_BLOCKS&&s->dump.bytes==1683;
    s->undo_valid=false;
    if(s->edit_valid)for(unsigned i=0;i<GAIA_EDIT_COUNT;i++){
        unsigned t,o,m;gaia_edit_field(i,&t,&o,&m);s->original[i]=s->dump.data[t*128+o];
    }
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
/* Editor transmits a single allowlisted byte only after comparing the live
 * common and selected tone with the cached snapshot. Verify the full tone
 * after writing; any uncertain outcome invalidates the cache and undo. */
enum { ED_COMMON, ED_TONE_READ, ED_TONE_WAIT, ED_WRITE, ED_SETTLE, ED_VERIFY, ED_NEXT };
static bool send_msg(const uint8_t *msg,size_t n,gaia_send_fn send){
    uint8_t pack[24];size_t k=gaia_usb_encode(msg,n,0,pack,sizeof pack);
    if(!k)return false;
    for(size_t i=0;i<k;i++){uint8_t *p=pack+i*4;if(!send(p[0]&15,p[1],p[2],p[3],false))return false;}
    return true;
}
static void edit_fail(gaia_session *s){
    s->edit_valid=false;s->undo_valid=false;s->dump_started=false;
    memset(&s->dump,0,sizeof s->dump);s->length=0;atomic_store(&s->state,GS_ERROR);
}
static unsigned edit_position(unsigned index){
    unsigned t,o,m;gaia_edit_field(index,&t,&o,&m);return t*128+o;
}
static void edit_done(gaia_session *s){s->length=0;atomic_store(&s->state,GS_DONE);}
static bool edit_read(gaia_session *s,unsigned block,gaia_send_fn send){
    uint8_t msg[17];size_t n=gaia_read_block((uint8_t)atomic_load(&s->device),block,msg);
    s->rx=(gaia_rx){0};return send_msg(msg,n,send);
}
static void edit_begin(gaia_session *s,uint32_t ms,gaia_send_fn send){
    if(!s->edit_valid){atomic_store(&s->state,GS_ERROR);return;}
    if(s->op==13){
        while(s->restore_cursor<GAIA_EDIT_COUNT&&s->dump.data[edit_position(s->restore_cursor)]==s->original[s->restore_cursor])s->restore_cursor++;
        if(s->restore_cursor==GAIA_EDIT_COUNT){s->undo_valid=false;edit_done(s);return;}
        s->edit_index=s->restore_cursor;s->edit_value=s->original[s->edit_index];
    }else if(s->op==12){
        if(!s->undo_valid){edit_done(s);return;}
        s->edit_index=s->undo_index;s->edit_value=s->undo_value;
    }else{s->edit_index=(uint8_t)(s->op-GAIA_EDIT_BASE);s->edit_value=s->aux;}
    unsigned t,o,m;gaia_edit_field(s->edit_index,&t,&o,&m);
    if(s->edit_value>m){edit_fail(s);return;}
    s->edit_old=s->dump.data[t*128+o];
    if(s->edit_old==s->edit_value){edit_done(s);return;}
    s->start=ms;s->edit_stage=ED_COMMON;
    if(!edit_read(s,0,send)){edit_fail(s);return;}
    atomic_store(&s->state,GS_WAIT);
}
static void edit_tick(gaia_session *s,uint32_t ms,gaia_send_fn send){
    unsigned t,o,m;gaia_edit_field(s->edit_index,&t,&o,&m);
    if(s->edit_stage==ED_NEXT){edit_begin(s,ms,send);return;}
    if((uint32_t)(ms-s->start)>=3000u){edit_fail(s);return;}
    if(s->edit_stage==ED_WRITE){
        uint8_t msg[14];size_t n=gaia_set_tone((uint8_t)atomic_load(&s->device),t,o,s->edit_value,msg);
        if(!send_msg(msg,n,send)){edit_fail(s);return;}
        s->start=ms;s->edit_stage=ED_SETTLE;
    }else if(s->edit_stage==ED_SETTLE&&(uint32_t)(ms-s->start)>=30u){
        s->start=ms;s->edit_stage=ED_VERIFY;
        if(!edit_read(s,t,send))edit_fail(s);
    }else if(s->edit_stage==ED_TONE_READ){
        /* ED_TONE_READ is scheduled by the common response. */
        s->start=ms;s->edit_stage=ED_TONE_WAIT;
        if(!edit_read(s,t,send))edit_fail(s);
    }
}
static void edit_receive(gaia_session *s){
    unsigned t,o,m;gaia_edit_field(s->edit_index,&t,&o,&m);
    unsigned block=s->edit_stage==ED_COMMON?0:t;
    if(s->edit_stage!=ED_COMMON&&s->edit_stage!=ED_TONE_WAIT&&s->edit_stage!=ED_VERIFY)return;
    uint8_t actual[62];uint8_t dev=(uint8_t)atomic_load(&s->device);
    if(!gaia_decode_block(s->rx.bytes,s->rx.len,dev,block,actual,sizeof actual))return;
    uint8_t *cached=s->dump.data+block*128;
    unsigned size=block?62:61;
    for(unsigned i=0;i<size;i++){
        uint8_t expected=s->edit_stage==ED_VERIFY&&i==o?s->edit_value:cached[i];
        if(actual[i]!=expected){edit_fail(s);return;}
    }
    if(s->edit_stage==ED_COMMON){s->edit_stage=ED_TONE_READ;return;}
    if(s->edit_stage==ED_TONE_WAIT){s->edit_stage=ED_WRITE;return;}
    cached[o]=s->edit_value;s->dump.checksum[t]=s->rx.bytes[s->rx.len-2];
    if(s->op==13){s->restore_cursor++;s->edit_stage=ED_NEXT;return;}
    if(s->op==12)s->undo_valid=false;
    else{s->undo_valid=true;s->undo_index=s->edit_index;s->undo_value=s->edit_old;}
    edit_done(s);
}
void gaia_session_tick(gaia_session *s,uint32_t ms,gaia_send_fn send){
    unsigned st=atomic_load(&s->state);
    if(st==GS_WAIT){
        if(edit_op(s->op)){edit_tick(s,ms,send);return;}
        if(s->op==11){repair_tick(s,ms,send);return;}
        if((uint32_t)(ms-s->start)>=3000u){
            if((s->op==6||s->op==11))dump_finish(s,1);else atomic_store(&s->state,GS_ERROR);
        }return;
    }
    if(st!=GS_QUEUED)return;
    s->length=0;
    if(edit_op(s->op)){s->restore_cursor=0;edit_begin(s,ms,send);return;}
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
    if(s->op==1){s->edit_valid=false;s->undo_valid=false;atomic_store(&s->device,0);s->dump_started=false;memset(&s->dump,0,sizeof s->dump);n=gaia_identity_request(msg);}
    else if(s->op==6){s->edit_valid=false;s->undo_valid=false;memset(&s->dump,0,sizeof s->dump);s->dump_started=true;n=gaia_dump_request(msg);}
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
        if(edit_op(s->op)){edit_receive(s);if(!gaia_busy(s))return;continue;}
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
    atomic_store(&s->device,0);s->dump_started=false;s->edit_valid=false;s->undo_valid=false;
    unsigned st=atomic_load(&s->state);
    if((s->op==6||s->op==11)&&st==GS_WAIT)dump_finish(s,3);
    else if((s->op==6||s->op==11)&&st==GS_QUEUED){if(s->op==6)memset(&s->dump,0,sizeof s->dump);dump_finish(s,3);}
    else atomic_store(&s->state,GS_ERROR);
}
