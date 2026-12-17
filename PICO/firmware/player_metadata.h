#ifndef PLAYER_METADATA_H
#define PLAYER_METADATA_H
#include <stdint.h>
#include <stdatomic.h>
#include <string.h>
/* GM1 names apply only to bank zero; do not infer names for custom banks. */
static const char *const mp_gm_names[128]={
"Acoustic Grand Piano","Bright Acoustic Piano","Electric Grand Piano","Honky-tonk Piano","Electric Piano 1","Electric Piano 2","Harpsichord","Clavinet",
"Celesta","Glockenspiel","Music Box","Vibraphone","Marimba","Xylophone","Tubular Bells","Dulcimer",
"Drawbar Organ","Percussive Organ","Rock Organ","Church Organ","Reed Organ","Accordion","Harmonica","Tango Accordion",
"Acoustic Guitar Nylon","Acoustic Guitar Steel","Jazz Guitar","Clean Guitar","Muted Guitar","Overdriven Guitar","Distortion Guitar","Guitar Harmonics",
"Acoustic Bass","Fingered Bass","Picked Bass","Fretless Bass","Slap Bass 1","Slap Bass 2","Synth Bass 1","Synth Bass 2",
"Violin","Viola","Cello","Contrabass","Tremolo Strings","Pizzicato Strings","Orchestral Harp","Timpani",
"String Ensemble 1","String Ensemble 2","Synth Strings 1","Synth Strings 2","Choir Aahs","Voice Oohs","Synth Voice","Orchestra Hit",
"Trumpet","Trombone","Tuba","Muted Trumpet","French Horn","Brass Section","Synth Brass 1","Synth Brass 2",
"Soprano Sax","Alto Sax","Tenor Sax","Baritone Sax","Oboe","English Horn","Bassoon","Clarinet",
"Piccolo","Flute","Recorder","Pan Flute","Blown Bottle","Shakuhachi","Whistle","Ocarina",
"Square Lead","Sawtooth Lead","Calliope Lead","Chiff Lead","Charang Lead","Voice Lead","Fifths Lead","Bass and Lead",
"New Age Pad","Warm Pad","Polysynth Pad","Choir Pad","Bowed Pad","Metallic Pad","Halo Pad","Sweep Pad",
"Rain FX","Soundtrack FX","Crystal FX","Atmosphere FX","Brightness FX","Goblins FX","Echoes FX","Sci-fi FX",
"Sitar","Banjo","Shamisen","Koto","Kalimba","Bag Pipe","Fiddle","Shanai",
"Tinkle Bell","Agogo","Steel Drums","Woodblock","Taiko Drum","Melodic Tom","Synth Drum","Reverse Cymbal",
"Guitar Fret Noise","Breath Noise","Seashore","Bird Tweet","Telephone Ring","Helicopter","Applause","Gunshot"};
typedef struct {
    atomic_uint duration,elapsed,program[16];
    uint16_t bank[16]; /* USB core only during playback; reset before handoff */
} player_metadata;
static inline void meta_reset(player_metadata *m,unsigned duration){
    atomic_store(&m->duration,duration);atomic_store(&m->elapsed,0);
    for(unsigned ch=0;ch<16;ch++){m->bank[ch]=0;atomic_store(&m->program[ch],256);}
}
static inline void meta_event(player_metadata *m,uint8_t s,uint8_t a,uint8_t b){
    unsigned ch=s&15;
    if((s&0xf0)==0xb0){
        if(a==0)m->bank[ch]=(m->bank[ch]&127u)|((unsigned)b<<7);
        if(a==32)m->bank[ch]=(m->bank[ch]&0x3f80u)|b;
    }else if((s&0xf0)==0xc0){
        atomic_store(&m->program[ch],m->bank[ch]?128u:a);
    }
}
static inline void meta_time(uint8_t *r,unsigned ms){
    unsigned sec=ms/1000u;
    if(sec>5999)sec=5999;
    unsigned min=sec/60;sec%=60;
    r[0]='0'+min/10;r[1]='0'+min%10;r[2]=':';r[3]='0'+sec/10;r[4]='0'+sec%10;
}
static inline void meta_reply(const player_metadata *m,unsigned channel,uint8_t r[40]){
    unsigned total=atomic_load(&m->duration),elapsed=atomic_load(&m->elapsed);
    if(elapsed>total)elapsed=total;
    memcpy(r,"META",4);meta_time(r+4,elapsed);meta_time(r+9,total);
    r[14]=total?(uint8_t)((uint64_t)elapsed*20u/total):0;r[15]=(uint8_t)channel;
    unsigned prog=atomic_load(&m->program[channel-1]);
    const char *name=channel==10?"GM DRUMS (ASSUMED)":prog==256?"NO PROGRAM CHANGE":prog>=128?"BANKED PROGRAM":mp_gm_names[prog];
    memset(r+16,' ',24);size_t n=strlen(name);if(n>24)n=24;memcpy(r+16,name,n);
}
#endif
