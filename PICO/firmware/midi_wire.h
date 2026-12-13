#ifndef MIDI_WIRE_H
#define MIDI_WIRE_H
#include <stdint.h>
#include <string.h>

/* Independent MIDI 1.0 serial <-> USB event packet codec.
 * No hardware access; one owner per parser instance.
 * 1 = packet, 0 = pending, -1 = malformed/discarded byte.
 * Real-time bytes never alter running status or an in-progress SysEx.
 */
typedef struct {
    uint8_t running, status, used, need, sysex, data[3];
} midi_wire;

static inline void midi_wire_reset(midi_wire *m){memset(m,0,sizeof *m);}
static inline int midi_wire_packet(uint8_t out[4],uint8_t cin,const uint8_t *p,unsigned n){
    out[0]=cin;out[1]=out[2]=out[3]=0;
    memcpy(out+1,p,n);return 1;
}
static inline int midi_wire_feed(midi_wire *m,uint8_t b,uint8_t out[4]){
    if(b>=0xf8)return midi_wire_packet(out,15,&b,1);
    if(m->sysex){
        if(b==0xf7){
            m->data[m->used++]=b;
            unsigned n=m->used;
            m->sysex=m->used=m->need=m->status=0;
            return midi_wire_packet(out,(uint8_t)(4+n),m->data,n);
        }
        if(b<0x80){
            m->data[m->used++]=b;
            if(m->used<3)return 0;
            m->used=0;return midi_wire_packet(out,4,m->data,3);
        }
        /* Unexpected status aborts the partial SysEx and resynchronizes. */
        m->sysex=m->used=m->need=m->status=0;
    }
    if(b&0x80){
        m->used=m->need=0;m->status=b;
        if(b<0xf0){
            m->running=b;m->need=((b&0xe0)==0xc0)?2:3;
        }else{
            m->running=0;
            switch(b){
                case 0xf0:m->sysex=1;break;
                case 0xf1:case 0xf3:m->need=2;break;
                case 0xf2:m->need=3;break;
                case 0xf6:case 0xf7:m->status=0;return midi_wire_packet(out,5,&b,1);
                default:m->status=0;return -1;
            }
        }
        m->data[m->used++]=b;return 0;
    }
    if(!m->used){
        if(!m->running)return -1;
        m->status=m->running;
        m->need=((m->status&0xe0)==0xc0)?2:3;
        m->data[m->used++]=m->status;
    }
    m->data[m->used++]=b;
    if(m->used<m->need)return 0;
    unsigned n=m->used;
    uint8_t cin=m->status<0xf0?(m->status>>4):(n==2?2:3);
    m->used=m->need=m->status=0;
    return midi_wire_packet(out,cin,m->data,n);
}
/* USB MIDI 1.0 event packet -> serial bytes, excluding padding.
 * Caller filters logical cable before calling. Returns length or 0
 * for reserved CIN/invalid event shape. This is not a full MIDI validator.
 */
static inline unsigned midi_wire_decode(const uint8_t p[4],uint8_t out[3]){
    static const uint8_t len[16]={0,0,2,3,3,1,2,3,3,3,3,3,2,2,3,1};
    uint8_t cin=p[0]&15,s=p[1];
    unsigned n=len[cin];
    if(!n)return 0;
    if(cin>=8&&cin<=14){
        if((s>>4)!=cin)return 0;
        for(unsigned i=2;i<=n;i++)if(p[i]&128)return 0;
    }else if(cin==15&&s<0xf8)return 0;
    else if(cin==2&&s!=0xf1&&s!=0xf3)return 0;
    else if(cin==3&&s!=0xf2)return 0;
    else if(cin==5&&s!=0xf6&&s!=0xf7)return 0;
    else if((cin==6||cin==7)&&p[n]!=0xf7)return 0;
    if(cin==2||cin==3)for(unsigned i=2;i<=n;i++)if(p[i]&128)return 0;
    memcpy(out,p+1,n);return n;
}
#endif
