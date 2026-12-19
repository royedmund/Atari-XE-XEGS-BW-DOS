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
#include "multi.h"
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
// One snapshot for the current directory. Never recurse or keep a DIR open.
#define MIDI_ROOT "0:/MIDI"
#define MAX_FILES 64
#define NAME_BYTES 256
#define PATH_BYTES (sizeof(MIDI_ROOT)+2*NAME_BYTES)
#define LONG_POOL 4096
typedef struct { char text[33],shortname[13]; uint16_t offset; } Item;
typedef struct { Item items[MAX_FILES]; unsigned count; bool more; } Listing;
static Listing songs,artists;
static char selected_path[PATH_BYTES],current[sizeof(MIDI_ROOT)+NAME_BYTES]=MIDI_ROOT;
static char heading[33]="/MIDI",longnames[LONG_POOL];
static unsigned used_names,scan_error;
static bool inside,browser;
static atomic_uint state=ATOMIC_VAR_INIT(MP_IDLE),err=ATOMIC_VAR_INIT(0);
static atomic_bool stop=ATOMIC_VAR_INIT(false);
unsigned mp_state(void){return atomic_load_explicit(&state,memory_order_acquire);}
static void set(unsigned s){atomic_store_explicit(&state,s,memory_order_release);}
static void fail(unsigned e){atomic_store(&err,e);set(MP_ERROR);}
static bool idle_player(void){unsigned s=mp_state();return s!=MP_LOADING&&s!=MP_PLAYING;}
static bool component(const char *s){
    return *s&&strlen(s)<NAME_BYTES&&strcmp(s,".")&&strcmp(s,"..")&&!strpbrk(s,"/\\:");
}
static bool midi_file(const char *s){
    const char *dot=strrchr(s,'.');
    if(!dot)return false;
    size_t len=strlen(++dot);
    if(len!=3&&len!=4)return false;
    for(unsigned i=0;i<len;i++)if((dot[i]|32)!="midi"[i])return false;
    return true;
}
static const char *filename(const Item *it){
    return it->shortname[0]?it->shortname:longnames+it->offset;
}
static void add_item(Listing *list,const FILINFO *info){
    const char *name=info->fname,*alias=name;
#if FF_USE_LFN
    if(info->altname[0])alias=info->altname;
#endif
    if(!component(alias)||!component(name))return;
    if(list->count==MAX_FILES){list->more=true;return;}
    Item *it=&list->items[list->count];
    size_t bytes=strlen(alias)+1;
    if(bytes<=sizeof it->shortname)memcpy(it->shortname,alias,bytes);
    else{
        if(!browser||bytes>LONG_POOL-used_names){list->more=true;return;}
        it->shortname[0]=0;it->offset=(uint16_t)used_names;
        memcpy(longnames+used_names,alias,bytes);used_names+=bytes;
    }
    size_t len=strlen(name);
    for(unsigned k=0;k<32;k++){
        unsigned char c=k>=len?0:len<=32||k<19?name[k]:k<22?'.':name[len-32+k];
        it->text[k]=c==0?0:(c>=32&&c<=126?(char)c:'?');
    }
    it->text[32]=0;list->count++;
}
static void scan(void){
    DIR d;FILINFO info;
    used_names=songs.count=artists.count=scan_error=0;
    songs.more=artists.more=false;
    FRESULT rc=f_opendir(&d,current);
    if(rc!=FR_OK){scan_error=rc==FR_NO_PATH||rc==FR_NO_FILE?1:2;return;}
    for(unsigned k=0;k<1024;k++){
        rc=f_readdir(&d,&info);
        if(rc!=FR_OK){scan_error=2;break;}
        if(!info.fname[0])break;
        if(k==1023)songs.more=artists.more=true;
        if(info.fattrib&(AM_HID|AM_SYS))continue;
        if(info.fattrib&AM_DIR){
            if(browser&&!inside)add_item(&artists,&info);
        }else if(midi_file(info.fname))add_item(&songs,&info);
    }
    if(f_closedir(&d)!=FR_OK)scan_error=2;
    if(scan_error)songs.count=artists.count=0;
}
static void root_scan(bool enhanced){
    browser=enhanced;inside=false;strcpy(current,MIDI_ROOT);strcpy(heading,"/MIDI");scan();
}
static void pick(unsigned n,const char *dir,const char *file){
    close_music();streaming=recovered=false;
    strcpy(selected_path,dir);strcat(selected_path,"/");strcat(selected_path,file);
    size=0;slot=n;atomic_store(&err,0);set(MP_LOADING);
}
void mp_select(unsigned n){
    if(!idle_player()||n<1||n>9)return;
    char title[]="SONG1.MID";title[4]=(char)('0'+n);pick(n,MIDI_ROOT,title);
}
static bool choose_item(unsigned n,bool enhanced){
    if(browser!=enhanced||!idle_player()||scan_error||!n||n>songs.count)return false;
    pick(n,current,filename(&songs.items[n-1]));return true;
}
bool mp_browser_select(unsigned n){return choose_item(n,true);}
bool mp_select_entry(unsigned n){return choose_item(n,false);}
void mp_directory_refresh(void){root_scan(false);}
bool mp_directory_path(unsigned n,char path[24]){
    if(browser||scan_error||!n||n>songs.count)return false;
    strcpy(path,MIDI_ROOT "/");strcat(path,songs.items[n-1].shortname);return true;
}
static void reply_list(Listing *l,unsigned n,unsigned error,uint8_t r[40]){
    memset(r,0,40);memcpy(r,"DIR!",4);
    r[4]=error?error:scan_error?scan_error:n>l->count?3:0;
    r[5]=l->count;r[6]=n;r[7]=l->more?1:0;
    if(r[4])return;
    if(n)memcpy(r+8,l->items[n-1].text,32);
    else if(browser){
        if(inside)r[7]|=2;
        else if(artists.count&&!songs.count)r[7]|=4;
        memcpy(r+8,heading,strlen(heading));
    }
}
void mp_directory_reply(unsigned n,uint8_t r[40]){
    reply_list(&songs,n,browser?3:0,r);
    if(browser)memset(r+5,0,35);
}
void mp_browser_reply(unsigned op,unsigned n,uint8_t r[40]){
    unsigned error=0;
    if(!idle_player())error=5;
    else if(op<1||op>5||n>MAX_FILES||(op!=1&&!browser)||((op==1||op==5)&&n))error=3;
    else if(op==1||op==5||op==4){
        if(op==4){
            if(inside||!n||n>artists.count)error=4;
            else{
                Item *folder=&artists.items[n-1];
                strcpy(heading,folder->text);strcpy(current,MIDI_ROOT "/");
                strcat(current,filename(folder));inside=true;scan();
                if(scan_error){error=scan_error;root_scan(true);}
            }
        }else root_scan(true);
        if(!error&&!scan_error){
            close_music();streaming=recovered=false;size=slot=0;atomic_store(&err,0);set(MP_IDLE);
        }
    }
    reply_list(op==3?&artists:&songs,op==2||op==3?n:0,error,r);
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
static atomic_uint routing;
bool mp_start_filtered(bool mute_ch10){return mp_start_multi(mute_ch10,0);}
bool mp_start_multi(bool mute_ch10,unsigned mode){
    if(mode>2)return false;
    if(mp_state()!=MP_LOADED)return false;
#ifdef ATARI_TRACKER
    tracker_reset(&telemetry);
    meta_reset(&metadata,atomic_load(&metadata.duration));
#endif
    atomic_store(&routing,mode);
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
    bool ok=mode_multi?multi_send(s,a,b):otg_send(s>>4,s,a,b,false);
#ifdef ATARI_TRACKER
    if(ok){tracker_note(&telemetry,s,a,b);meta_event(&metadata,s,a,b);}
#endif
    return ok;
}
static bool sysex_packet(uint8_t cin,uint8_t a,uint8_t b,uint8_t c,void *ctx){
    (void)ctx;return mode_multi||otg_send(cin,a,b,c,false);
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
    multi_begin(atomic_load(&routing));
    uint64_t start=time_us_64();Clock clock={start,start,atomic_load(&suppress_drums)};
    int rc=streaming?play_stream(&clock):smf_run_ex(storage.song,size,wait_us,send,send_sysex,&clock);
#ifdef ATARI_TRACKER
    publish_elapsed(&clock,time_us_64());
    if(rc==0)atomic_store(&metadata.elapsed,atomic_load(&metadata.duration));
#endif
    bool stopped=atomic_load(&stop);
    bool released=multi_end();
    bool ok=panic_all()&&released;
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
