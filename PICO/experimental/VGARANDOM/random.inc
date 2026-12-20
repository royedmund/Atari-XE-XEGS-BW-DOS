/* Core 0, stopped playback only. Incremental, folder-weighted reservoir
 * sampling: each nonempty folder has equal probability, then each eligible
 * MIDI file in that folder has equal probability. No tree index in RAM.
 * One preceding selection is excluded if any other file is available. */
#define RANDOM_DEPTH 12
#define RANDOM_BATCH 16
typedef struct {
    DIR dir;
    unsigned length;
    uint32_t files;
    char alias[NAME_BYTES],text[33];
} RandomDir;
static RandomDir walk[RANDOM_DEPTH];
static unsigned depth;
static uint32_t rng,folders;
static char walk_path[DIR_BYTES],best_dir[DIR_BYTES],best_alias[NAME_BYTES],best_text[33];
static char fallback_dir[DIR_BYTES],fallback_alias[NAME_BYTES],fallback_text[33];
static bool walk_active;
static uint32_t random_uint(void){
    rng^=rng<<13;rng^=rng>>17;rng^=rng<<5;
    return rng;
}
static uint32_t below(uint32_t n){
    uint32_t v,threshold=(uint32_t)(0u-n)%n;
    do {v=random_uint();}while(v<threshold);
    return v%n;
}
static void display_name(char out[33],const char *name){
    size_t len=strlen(name);
    for(unsigned k=0;k<32;k++){
        unsigned char c=k>=len?0:len<=32||k<19?name[k]:k<22?'.':name[len-32+k];
        out[k]=c==0?0:(c>=32&&c<=126?(char)c:'?');
    }
    out[32]=0;
}
static void random_cancel(void){
    while(depth){(void)f_closedir(&walk[--depth].dir);}
    walk_active=false;
}
static bool push_dir(unsigned length){
    RandomDir *w=&walk[depth];
    if(f_opendir(&w->dir,walk_path)!=FR_OK)return false;
    w->length=length;w->files=0;depth++;return true;
}
static unsigned random_begin(void){
    random_cancel();
    rng^=(uint32_t)time_us_64()^(uint32_t)(time_us_64()>>32);
    if(!rng)rng=0x9e3779b9u;
    strcpy(walk_path,MIDI_ROOT);folders=0;best_alias[0]=fallback_alias[0]=0;
    if(!push_dir(strlen(walk_path)))return 2;
    walk_active=true;
    return 6;
}
static unsigned random_finish(uint8_t r[40]){
    walk_active=false;
    if(!best_alias[0]){
        if(!fallback_alias[0])return 7;
        strcpy(best_dir,fallback_dir);strcpy(best_alias,fallback_alias);strcpy(best_text,fallback_text);
    }
    /* Keep an ordinary browser snapshot of the selected folder. Ensure the
     * random song is visible even when beyond the 64-entry/1,024-row scan. */
    browser=true;strcpy(current,best_dir);inside=strcmp(current,MIDI_ROOT)!=0;
    const char *heading_src=inside?current+sizeof(MIDI_ROOT):"/MIDI";
    display_name(heading,heading_src);
    scan();if(scan_error)return scan_error;
    unsigned i;
    for(i=0;i<songs.count;i++)if(!strcmp(filename(&songs.items[i]),best_alias))break;
    if(i==songs.count){
        if(i==MAX_FILES)i--;
        else songs.count++;
        Item *it=&songs.items[i];memset(it,0,sizeof *it);
        strcpy(random_alias,best_alias);it->offset=UINT16_MAX;
        strcpy(it->text,best_text);
    }
    close_music();streaming=recovered=false;size=slot=0;atomic_store(&err,0);set(MP_IDLE);
    reply_list(&songs,0,0,r);r[6]=i+1;return 0;
}
static unsigned random_step(uint8_t r[40]){
    if(!walk_active)return 3;
    for(unsigned budget=0;budget<RANDOM_BATCH;budget++){
        RandomDir *w=&walk[depth-1];
        FILINFO info;
        FRESULT rc=f_readdir(&w->dir,&info);
        if(rc!=FR_OK){random_cancel();return 2;}
        if(!info.fname[0]){
            if(w->files&&below(++folders)==0){
                strcpy(best_dir,walk_path);strcpy(best_alias,w->alias);strcpy(best_text,w->text);
            }
            rc=f_closedir(&w->dir);depth--;
            if(rc!=FR_OK){random_cancel();return 2;}
            if(!depth)return random_finish(r);
            walk_path[walk[depth-1].length]=0;continue;
        }
        if(info.fattrib&(AM_HID|AM_SYS))continue;
        const char *name=info.fname,*alias=name;
#if FF_USE_LFN
        if(info.altname[0])alias=info.altname;
#endif
        if(!component(name)||!component(alias))continue;
        if(info.fattrib&AM_DIR){
            unsigned len=w->length,n=strlen(alias);
            if(depth>=RANDOM_DEPTH||len+1+n>=sizeof walk_path)continue;
            walk_path[len]='/';memcpy(walk_path+len+1,alias,n+1);
            if(!push_dir(len+1+n))walk_path[len]=0;
        }else if(midi_file(name)){
            /* Check the actual path, not merely the basename. */
            size_t n=w->length;
            if(!strncmp(selected_path,walk_path,n)&&selected_path[n]=='/'&&!strcmp(selected_path+n+1,alias)){
                strcpy(fallback_dir,walk_path);strcpy(fallback_alias,alias);display_name(fallback_text,name);
            }else if(below(++w->files)==0){
                strcpy(w->alias,alias);display_name(w->text,name);
            }
        }
    }
    return 6;
}
void mp_random_reply(unsigned op,uint8_t r[40]){
    memset(r,0,40);memcpy(r,"DIR!",4);
    if(op==2){random_cancel();return;}
    if(!idle_player()||op>2){random_cancel();r[4]=5;return;}
    r[4]=op==0?random_begin():random_step(r);
}
