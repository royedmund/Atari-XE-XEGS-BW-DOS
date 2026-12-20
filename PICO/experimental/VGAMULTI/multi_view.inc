// Included only in the combined VGA player renderer.
static uint8_t route_selected,multi_flags,multi_mode;
static bool multi_dirty,multi_live;
static RouteView route_previous[16];
bool vg_multi_active(void){return jukebox&&multi_view;}
static void multi_options(void){
    char b[80];
    snprintf(b,sizeof b,"  MODE: %-6s  R RANDOM:%s  L LOOP:%s  S SKIP:%s  D RD-6:%s",
             multi_mode==2?"ALL 12":"PIANO",multi_flags&1?"ON ":"OFF",
             multi_flags&2?"ON ":"OFF",multi_flags&4?"ON ":"OFF",multi_flags&8?"OFF":"ON ");
    line(24,7,b,false);
}
static void multi_layout(void){
    route_selected=0;multi_flags=4;multi_mode=1;multi_dirty=true;multi_live=false;
    memset(route_previous,255,sizeof route_previous);
    for(unsigned row=3;row<=19;row++)text_v(row,48,32,7,"");
    text_v(3,48,32,MUSIC_BLUE,"SRC POLICY  MODULE  CH PATCH");
    text_v(20,49,31,MUSIC_BLUE,"PLAY TIME / TOTAL");
    text_v(28,2,70,7,"EMT* reserves Yamaha for that source; SC-55 fallback for other patches.");
    line(25,MUSIC_BLUE,"  1 Piano  2 All 12  C Next channel  B Prev  E Patch  T Reset routes",false);
    multi_options();
}
void vg_multi_routes(const RouteView routes[16]){
    if(!vg_multi_active())return;
    static const char *const policy[]={"AUTO","SC55","EMT*","MUTE"};
    for(unsigned i=0;i<16;i++){
        RouteView v=routes[i];
        if(!multi_live)v.channel=v.patch=255;
        if(!multi_dirty&&!memcmp(&v,&route_previous[i],sizeof v))continue;
        route_previous[i]=v;
        char b[36],ch[4]="--",patch[5]="---";
        const char *dev="--",*p=v.policy<4?policy[v.policy]:"?";
        if(i==9){p=(multi_flags&8)?"MUTE":"DRUM";dev=(multi_flags&8)?"--":"RD-6";if(!(multi_flags&8))strcpy(ch,"10");}
        else if(v.channel<16){
            dev=v.channel==0?"EMT-10":"SC-55";
            snprintf(ch,sizeof ch,"%02u",v.channel+1u);
            if(v.patch<128)snprintf(patch,sizeof patch,"%03u",v.patch);
        }
        snprintf(b,sizeof b,"%02u  %-5s   %-6s  %2s  %3s",i+1,p,dev,ch,patch);
        text_v(4+i,48,32,i==route_selected?MUSIC_STATUS:v.policy==ROUTE_MUTE?3:v.channel==0?2:7,b);
    }
    multi_dirty=false;
}
