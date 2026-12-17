/* Core 0 owns FatFs and prefetches song data; core 1 owns USB. */
#include "sd_player.h"
#include "drum_filter.h"
#include "smf_player.h"
#include "smf_sysex.h"
#ifdef ATARI_TRACKER
#include "tracker_telemetry.h"
static tracker_telemetry telemetry;
#include "player_metadata.h"
static player_metadata metadata;
static bool duration_wait(uint64_t us,void *v){
    *(uint64_t *)v+=us;return true;
}
#endif
#include "pico/stdlib.h"
#include "otg_midi.h"
#include "usb_hcd.h"
#include "ff.h"
#include <stdatomic.h>
#include <string.h>
#define SONG_MAX (64u*1024u)
#include "jukebox_stream.h"
_Static_assert(sizeof(JsStream)<=SONG_MAX,"stream exceeds original RAM budget");
static union { uint8_t song[SONG_MAX]; JsStream js; } storage;
static FIL music;
static bool streaming,opened,io_error,recovered;
static atomic_uint stream_error;
static bool js_read(uint32_t pos,uint8_t *out,unsigned n){
    UINT got;
    if(f_lseek(&music,pos)!=FR_OK||f_read(&music,out,n,&got)!=FR_OK||got!=n){
        io_error=true;return false;
    }
    return true;
}
static bool close_music(void){
    if(!opened)return true;
    opened=false;
    return f_close(&music)==FR_OK;
}
#ifdef ATARI_TRACKER
static unsigned display_ms(uint64_t us){
    return us/1000>UINT32_MAX?UINT32_MAX:(unsigned)(us/1000);
}
#endif
static size_t size;
static unsigned slot;
static char selected_path[24];
#define MP_DIR_MAX 64
#define MP_DIR_SCAN_MAX 1024
/* FAT32 short aliases are stable within this snapshot; LFN is optional. */
typedef struct { char alias[13]; char label[33]; } Entry;
static Entry entries[MP_DIR_MAX];
static unsigned entry_count,dir_error;
static bool dir_truncated;
static atomic_uint state=ATOMIC_VAR_INIT(MP_IDLE),err=ATOMIC_VAR_INIT(0);
static atomic_bool stop=ATOMIC_VAR_INIT(false);
unsigned mp_state(void){return atomic_load_explicit(&state,memory_order_acquire);}
static void set(unsigned s){atomic_store_explicit(&state,s,memory_order_release);}
static void fail(unsigned e){atomic_store(&err,e);set(MP_ERROR);}
static bool can_select(void){return mp_state()!=MP_PLAYING&&mp_state()!=MP_LOADING;}
static void select_path(unsigned n,const char *name){
    close_music();streaming=false;recovered=false;
    memcpy(selected_path,"0:/MIDI/",8);
    strcpy(selected_path+8,name);
    slot=n;size=0;atomic_store(&err,0);set(MP_LOADING);
}
void mp_select(unsigned n){
    if(n<1||n>9||!can_select())return;
    char name[]="SONG1.MID";name[4]=(char)('0'+n);
    select_path(n,name);
}
bool mp_select_entry(unsigned n){
    if(!n||n>entry_count||dir_error||!can_select())return false;
    select_path(n,entries[n-1].alias);return true;
}
static char upper_ascii(char c){return c>='a'&&c<='z'?(char)(c-32):c;}
static bool midi_name(const char *name){
    const char *ext=strrchr(name,'.');
    if(!ext)return false;
    size_t n=strlen(ext);
    return (n==4||n==5)&&upper_ascii(ext[1])=='M'&&
        upper_ascii(ext[2])=='I'&&upper_ascii(ext[3])=='D'&&
        (n==4||upper_ascii(ext[4])=='I');
}
static bool safe_alias(const char *name){
    size_t n=strlen(name);
    if(!n||n>12||!strcmp(name,".")||!strcmp(name,".."))return false;
    for(size_t i=0;i<n;i++)if(name[i]=='/'||name[i]=='\\'||name[i]==':')return false;
    return true;
}
void mp_directory_refresh(void){
    entry_count=0;dir_error=0;dir_truncated=false;
    DIR dir;FILINFO info;
    FRESULT rc=f_opendir(&dir,"0:/MIDI");
    if(rc!=FR_OK){dir_error=(rc==FR_NO_PATH||rc==FR_NO_FILE)?1:2;return;}
    unsigned scanned=0;
    for(;scanned<MP_DIR_SCAN_MAX;scanned++){
        rc=f_readdir(&dir,&info);
        if(rc!=FR_OK){dir_error=2;break;}
        if(!info.fname[0])break;
        if((info.fattrib&(AM_DIR|AM_HID|AM_SYS))||!midi_name(info.fname))continue;
        const char *alias=info.fname;
#if FF_USE_LFN
        if(info.altname[0])alias=info.altname;
#endif
        if(!safe_alias(alias))continue;
        if(entry_count==MP_DIR_MAX){dir_truncated=true;break;}
        Entry *e=&entries[entry_count++];
        strcpy(e->alias,alias);
        size_t i=0;
        for(;i<32&&info.fname[i];i++){
            unsigned char c=(unsigned char)info.fname[i];
            e->label[i]=(c>=32&&c<=126)?(char)c:'?';
        }
        if(i==32&&info.fname[i]){
            /* Preserve the suffix to distinguish long names sharing a prefix. */
            const char *tail=info.fname+strlen(info.fname)-10;
            memcpy(e->label+19,"...",3);
            for(unsigned k=0;k<10;k++){
                unsigned char c=(unsigned char)tail[k];
                e->label[22+k]=(c>=32&&c<=126)?(char)c:'?';
            }
        }
        e->label[i]=0;
    }
    if(scanned==MP_DIR_SCAN_MAX)dir_truncated=true;
    if(f_closedir(&dir)!=FR_OK)dir_error=2;
    if(dir_error)entry_count=0;
}
bool mp_directory_path(unsigned n,char path[24]){
    if(!n||n>entry_count||dir_error)return false;
    memcpy(path,"0:/MIDI/",8);strcpy(path+8,entries[n-1].alias);return true;
}
void mp_directory_reply(unsigned n,uint8_t r[40]){
    memset(r,0,40);memcpy(r,"DIR!",4);
    r[4]=(uint8_t)dir_error;r[5]=(uint8_t)entry_count;
    r[6]=(uint8_t)n;r[7]=dir_truncated?1:0;
    if(dir_error||!n)return;
    if(n>entry_count){r[4]=3;return;}
    memcpy(r+8,entries[n-1].label,strlen(entries[n-1].label));
}
void mp_load(void){
    if(mp_state()!=MP_LOADING)return;
    if(f_open(&music,selected_path,FA_READ)!=FR_OK){fail(MP_E_FILE);return;}
    opened=true;io_error=false;
    FSIZE_t n=f_size(&music);
    if(!n||(FSIZE_t)(uint32_t)n!=n){close_music();fail(MP_E_SIZE);return;}
    size=(size_t)n;
    if(size<=SONG_MAX){
        if(!js_read(0,storage.song,size)){close_music();fail(MP_E_FILE);return;}
#ifdef ATARI_TRACKER
        uint64_t duration=0;
        int rc=smf_run_ex(storage.song,size,duration_wait,NULL,NULL,&duration);
        if(!rc)meta_reset(&metadata,display_ms(duration));
#else
        int rc=smf_run_ex(storage.song,size,NULL,NULL,NULL,NULL);
#endif
        if(!rc){
            if(!close_music()){fail(MP_E_FILE);return;}
            set(MP_LOADED);return;
        }
    }
    streaming=true;
    atomic_store(&stream_error,0);
    if(!js_open(&storage.js,size,true)){
        close_music();fail(io_error?MP_E_FILE:MP_E_SMF);
    }
}

/* SIO idle time only. Validate before output, rewind, then prefill.
 * Stop servicing once the stream ends or its owner has exited. */
void mp_service(void){
    if(!streaming||!opened)return;
    unsigned state_now=mp_state();
    if(state_now==MP_LOADED)return;
    if(state_now!=MP_LOADING&&state_now!=MP_PLAYING){close_music();return;}
    JsStream *j=&storage.js;
    do {
        if(!j->validate && js_depth(j)>JS_CAP-342){
            if(state_now==MP_LOADING)set(MP_LOADED);
            return;
        }
        if(!js_step(j))break;
        if(!j->ended)return;
        if(j->validate){
#ifdef ATARI_TRACKER
            meta_reset(&metadata,display_ms(j->total));
#endif
            recovered=j->recovered;
            if(!js_open(j,size,false))break;
        }else{
            if(!close_music()){io_error=true;break;}
            if(!js_push(0,0,0,0,j))break;
            if(state_now==MP_LOADING)set(MP_LOADED);
            return;
        }
        return;
    }while(false);
    close_music();
    unsigned error=io_error?MP_E_FILE:MP_E_SMF;
    if(state_now==MP_LOADING)fail(error);
    else atomic_store(&stream_error,error);
}
static atomic_bool suppress_drums;
bool mp_start(void){return mp_start_filtered(false);}
bool mp_start_filtered(bool mute_ch10){
    if(mp_state()!=MP_LOADED)return false;
#ifdef ATARI_TRACKER
    tracker_reset(&telemetry);
    meta_reset(&metadata,atomic_load(&metadata.duration));
#endif
    atomic_store(&suppress_drums,mute_ch10);
    atomic_store(&stop,false);set(MP_PLAYING);return true;
}
void mp_stop(void){
    if(mp_state()==MP_PLAYING)atomic_store(&stop,true);
    else if(streaming&&(mp_state()==MP_LOADING||mp_state()==MP_LOADED)){
        close_music();set(MP_STOPPED);
    }
}
void mp_abort(void){if(mp_state()==MP_PLAYING)fail(MP_E_USB);}
typedef struct {uint64_t due,start;bool mute_ch10;} Clock;
#ifdef ATARI_TRACKER
static void publish_elapsed(const Clock *c,uint64_t now){
    unsigned delta=display_ms(now-c->start);
    unsigned total=atomic_load(&metadata.duration);
    atomic_store(&metadata.elapsed,delta>total?total:(unsigned)delta);
}
#endif
static bool wait_us(uint64_t us,void *v){
    // Same-tick chord events share the deadline we just reached. Keep
    // cancellation and disconnect checks, skip timer and telemetry traffic.
    if(!us)return !atomic_load(&stop)&&hcd_port_speed()==HCD_SPEED_FULL;
    Clock *c=v;c->due+=us;
    for(;;){
        if(atomic_load(&stop)||hcd_port_speed()!=HCD_SPEED_FULL)return false;
        if(streaming&&atomic_load(&stream_error))return false;
        uint64_t now=time_us_64();
#ifdef ATARI_TRACKER
        publish_elapsed(c,now);
#endif
        if(now>=c->due)return true;
        uint64_t left=c->due-now;sleep_us(left>2000?2000:(uint32_t)left);
    }
}
static bool send(uint8_t s,uint8_t a,uint8_t b,void *ctx){
    if(!drum_event_allowed(s,((Clock *)ctx)->mute_ch10))return true;
    bool ok=otg_send(s>>4,s,a,b,false);
#ifdef ATARI_TRACKER
    if(ok){tracker_note(&telemetry,s,a,b);meta_event(&metadata,s,a,b);}
#endif
    return ok;
}
static bool sysex_packet(uint8_t cin,uint8_t a,uint8_t b,uint8_t c,void *ctx){
    (void)ctx;return otg_send(cin,a,b,c,false);
}
static bool send_sysex(const uint8_t *p,size_t n,void *ctx){
#ifdef ATARI_SMF_RAW_SYSEX
    const bool raw=true;
#else
    const bool raw=false;
#endif
    if(!smf_sysex_allowed(p,n,raw)||atomic_load(&stop))return true;
    return smf_sysex_packets(p,n,sysex_packet,ctx);
}
static bool panic_all(void){
    bool ok=true;
    for(unsigned ch=0;ch<16;ch++){
        if(hcd_port_speed()!=HCD_SPEED_FULL)return false;
        if(!otg_send(0xb,0xb0|ch,64,0,false))return false;
        if(!otg_send(0xb,0xb0|ch,123,0,false))return false;
        if(!otg_send(0xb,0xb0|ch,120,0,false))return false;
    }
    return ok;
}
static int play_stream(Clock *clock){
    uint64_t prev=0,empty_since=0;
    for(;;){
        if(atomic_load(&stop)||hcd_port_speed()!=HCD_SPEED_FULL)return 2;
        if(atomic_load(&stream_error))return 4;
        JsEvent e;
        if(!js_pop(&storage.js,&e)){
            uint64_t now=time_us_64();
            if(!empty_since)empty_since=now;
            if(now-empty_since>2000000)return 4;
            sleep_us(100);continue;
        }
        empty_since=0;
        if(e.due>UINT64_MAX-clock->start)return 1;
        if(!wait_us(e.due-prev,clock))return atomic_load(&stream_error)?4:2;
        prev=e.due;
        if(!e.cin)return 0;
        if(e.cin<8){
            if(!sysex_packet(e.cin,e.s,e.a,e.b,clock))return 3;
        }else if(!send(e.s,e.a,e.b,clock))return 3;
    }
}
bool mp_play(void){
    uint64_t start=time_us_64();Clock clock={start,start,atomic_load(&suppress_drums)};
    int rc=streaming?play_stream(&clock):smf_run_ex(storage.song,size,wait_us,send,send_sysex,&clock);
#ifdef ATARI_TRACKER
    publish_elapsed(&clock,time_us_64());
    if(rc==0)atomic_store(&metadata.elapsed,atomic_load(&metadata.duration));
#endif
    bool stopped=atomic_load(&stop);
    bool ok=panic_all();
    if(!ok||rc==3||(rc==2&&!stopped)){fail(MP_E_USB);return false;}
    if(rc==4){fail(atomic_load(&stream_error)==MP_E_SMF?MP_E_SMF:MP_E_FILE);return true;}
    if(rc==1){fail(MP_E_SMF);return false;}
    set(stopped?MP_STOPPED:MP_DONE);return true;
}
void mp_reply(uint8_t r[8]){
    memcpy(r,"PLAY",4);r[4]=(uint8_t)mp_state();r[5]=(uint8_t)atomic_load(&err);r[6]=(uint8_t)slot;r[7]=0;
}

#ifdef ATARI_TRACKER
void mp_tracker_reply(uint8_t r[56]){
    memcpy(r,"TRK!",4);r[4]=(uint8_t)mp_state();r[5]=(uint8_t)atomic_load(&err);
    r[6]=(uint8_t)slot;r[7]=0;tracker_snapshot(&telemetry,r+8);
}
void mp_peak_reply(uint8_t r[56]){
    memcpy(r,"TRK!",4);r[4]=(uint8_t)mp_state();r[5]=(uint8_t)atomic_load(&err);
    r[6]=(uint8_t)slot;r[7]=0;tracker_peaks(&telemetry,r+8);
    if(r[4]==MP_PLAYING&&recovered)r[5]|=0x80;
}
void mp_metadata_reply(unsigned channel,uint8_t r[40]){meta_reply(&metadata,channel,r);}
#endif
