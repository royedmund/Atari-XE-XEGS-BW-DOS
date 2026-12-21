#pragma once
// MUS1 portable, bounded MIDI clip engine. Core 0 loads only while idle;
// core 1 alone owns the scheduler and output. No DAC, allocation or ESP APIs.
#include <stdint.h>
#include <stdbool.h>
#include <string.h>
#include <stdatomic.h>
enum { MC_IDLE, MC_READY, MC_QUEUED, MC_PLAYING, MC_DONE, MC_ERROR };
enum { MC_BLOCK=128, MC_PER_PAGE=24, MC_MAX=144 };
typedef bool (*mc_send)(uint8_t,uint8_t,uint8_t,uint8_t,bool);
typedef struct {
    uint8_t data[MC_MAX][5]; // little endian absolute ms, status, data 1, data 2
    uint8_t count,mask,loop,gen;
    uint16_t duration;
    atomic_uint state,position,elapsed;
    atomic_bool cancel;
    // Core 1 only (except reset before first launch).
    uint8_t notes[16][16];
    uint16_t bends,mods;
    uint32_t start;
    unsigned pos;
} music_clip;
static inline unsigned mc_u16(const uint8_t *p){return p[0]|(unsigned)p[1]<<8;}
static inline bool mc_busy(const music_clip *m){
    unsigned s=atomic_load(&m->state);
    return s==MC_QUEUED||s==MC_PLAYING;
}
static inline void mc_reset(music_clip *m){
    // Caller must have observed non-busy state. No active notes remain.
    m->count=m->mask=m->loop=m->gen=0;m->duration=0;
    atomic_store(&m->position,0);atomic_store(&m->elapsed,0);
    atomic_store(&m->cancel,false);atomic_store(&m->state,MC_IDLE);
}
static inline unsigned mc_pages(unsigned count){return (count+MC_PER_PAGE-1)/MC_PER_PAGE;}
static inline bool mc_event_valid(const uint8_t *e,unsigned duration){
    unsigned s=e[2]>>4,a=e[3],b=e[4];
    if(mc_u16(e)>=duration||s<8||s>14||a>127||b>127)return false;
    if((s==12||s==13)&&b)return false;
    // No sustain, bank changes, mode messages or arbitrary SysEx. Controls
    // are deliberately bounded; devices may ignore unsupported parameters.
    if(s==11&&a!=1&&a!=7&&a!=10&&a!=11&&a!=71&&a!=72&&a!=73&&a!=74)return false;
    return true;
}
static inline bool mc_load(music_clip *m,unsigned page,const uint8_t p[MC_BLOCK]){
    if(mc_busy(m)||atomic_load(&m->state)==MC_ERROR)return false;
    // The matching PC encoder is clip_pages in tools/pico_media.py.
    // Validate the header, event order and zero padding before changing
    // the current clip. Page zero establishes the upload generation.
    unsigned count=p[0],loop=p[1],duration=mc_u16(p+2),gen=p[4];
    if(!count||count>MC_MAX||loop>1||duration<50||duration>60000||
       p[5]||p[6]||p[7]||page>=mc_pages(count))return false;
    unsigned start=page*MC_PER_PAGE,n=count-start;
    if(n>MC_PER_PAGE)n=MC_PER_PAGE;
    for(unsigned i=0;i<n;i++){
        const uint8_t *e=p+8+5*i;
        if(!mc_event_valid(e,duration)||(i&&mc_u16(e)<mc_u16(e-5)))return false;
    }
    for(unsigned i=8+5*n;i<MC_BLOCK;i++)if(p[i])return false;
    bool same=m->count==count&&m->loop==loop&&m->duration==duration&&m->gen==gen;
    if(page&&(!same||!(m->mask&1)))return false;
    if(m->count&&m->gen==gen&&!same)return false;
    if(atomic_load(&m->state)==MC_DONE && same)return false;
    if(page==0&&!same){m->count=count;m->loop=loop;m->duration=duration;m->gen=gen;m->mask=0;}
    // Require a new generation for replay after completion. An OS retry of
    // the same upload cannot accidentally re-arm an already completed clip.
    if(m->mask&(1u<<page)){
        if(memcmp(m->data[start],p+8,n*5))return false;
    }else{
        memcpy(m->data[start],p+8,n*5);
        m->mask|=1u<<page;
    }
    atomic_store(&m->state,MC_READY);
    return true;
}
static inline bool mc_arm(music_clip *m,unsigned generation){
    unsigned s=atomic_load(&m->state);
    if(generation!=m->gen||!m->count)return false;
    if(s==MC_QUEUED||s==MC_PLAYING||s==MC_DONE)return true; // duplicate only
    // Bit n records receipt of page n. Check every page and then check
    // event ordering across page boundaries before handing off to core 1.
    if(s!=MC_READY||m->mask!=(1u<<mc_pages(m->count))-1)return false;
    for(unsigned i=1;i<m->count;i++)
        if(mc_u16(m->data[i])<mc_u16(m->data[i-1]))return false;
    atomic_store(&m->cancel,false);
    atomic_store(&m->position,0);atomic_store(&m->elapsed,0);
    atomic_store(&m->state,MC_QUEUED);
    return true;
}
static inline bool mc_release_notes(music_clip *m,mc_send send){
    bool ok=true;
    // One bit per note keeps the cleanup list small. For note 60 use
    // byte 7, bit 4. Restore pitch and modulation only on touched channels.
    for(unsigned ch=0;ch<16;ch++){
        for(unsigned note=0;note<128;note++)if(m->notes[ch][note>>3]&(1u<<(note&7))){
            if(!send(8,0x80|ch,note,0,false)){ok=false;goto done;}
        }
        if((m->bends&(1u<<ch))&&!send(14,0xe0|ch,0,64,false)){ok=false;goto done;}
        if((m->mods&(1u<<ch))&&!send(11,0xb0|ch,1,0,false)){ok=false;goto done;}
    }
done:
    memset(m->notes,0,sizeof m->notes);m->bends=m->mods=0;return ok;
}
static inline void mc_disconnect(music_clip *m){
    if(mc_busy(m)){
        memset(m->notes,0,sizeof m->notes);m->bends=m->mods=0;
        atomic_store(&m->state,MC_ERROR);
    }
}
static inline bool mc_send_event(music_clip *m,const uint8_t *e,mc_send send){
    unsigned s=e[2]>>4,ch=e[2]&15,n=e[3],v=e[4];
    uint8_t *mask=&m->notes[ch][n>>3],bit=1u<<(n&7);
    if((s==8||(s==9&&!v))&&!(*mask&bit))return true; // empty/disabled hit
    if(s==9&&v){
        if((*mask&bit)&&!send(8,0x80|ch,n,0,false))return false;
        *mask|=bit; // include an uncertain note-on in best effort cleanup
    }
    if(s==14)m->bends|=1u<<ch;
    if(s==11&&n==1)m->mods|=1u<<ch;
    if(!send(s,e[2],n,v,false))return false;
    if(s==8||(s==9&&!v))*mask&=~bit;
    return true;
}
static inline void mc_tick(music_clip *m,uint32_t now,mc_send send){
    unsigned s=atomic_load(&m->state);
    if(s!=MC_PLAYING&&s!=MC_QUEUED)return;
    if(atomic_load(&m->cancel)){
        bool ok=mc_release_notes(m,send);
        atomic_store(&m->state,ok?MC_DONE:MC_ERROR);return;
    }
    if(s==MC_QUEUED){
        m->pos=0;m->start=now;memset(m->notes,0,sizeof m->notes);m->bends=m->mods=0;
        atomic_store(&m->state,MC_PLAYING);
    }
    // Unsigned subtraction keeps elapsed time correct across a timer wrap.
    // Compare against the original start so scheduler delays do not add up.
    uint32_t elapsed=now-m->start;
    atomic_store(&m->elapsed,elapsed>m->duration?m->duration:elapsed);
    // Limit burst size and let USB/flash checkpoint run between batches.
    for(unsigned budget=0;budget<8&&m->pos<m->count;budget++){
        if(atomic_load(&m->cancel))break;
        const uint8_t *e=m->data[m->pos];if(mc_u16(e)>elapsed)break;
        if(!mc_send_event(m,e,send)){
            mc_release_notes(m,send);atomic_store(&m->state,MC_ERROR);return;
        }
        atomic_store(&m->position,++m->pos);
    }
    if(m->pos==m->count&&elapsed>=m->duration){
        if(!mc_release_notes(m,send)){atomic_store(&m->state,MC_ERROR);return;}
        if(m->loop&&!atomic_load(&m->cancel)){
            // Maintain tempo without sending a catch-up burst on a late USB tick.
            m->pos=0;m->start=elapsed-m->duration<20?m->start+m->duration:now;atomic_store(&m->position,0);atomic_store(&m->elapsed,0);
        }else atomic_store(&m->state,MC_DONE);
    }
}
