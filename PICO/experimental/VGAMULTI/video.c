#define HOST_VIDEO
#include "vga.c"
#include <assert.h>
#include <stdio.h>
bool vga_start(unsigned cmd){init_frame(cmd);return true;}
void vga_stop(void){}
static unsigned pixel(unsigned x,unsigned y){
    return (pixels[y][x/10]>>(3*(x%10)))&7;
}
static void status_colours(void){
    unsigned white=0,blue=0;
    for(unsigned y=0;y<32;y++)for(unsigned x=0;x<640;x++){
        unsigned c=pixel(x,y);
        assert(c==4||c==7);
        white+=c==7;blue+=c==4;
    }
    assert(white&&blue);
    for(unsigned y=32;y<480;y++)for(unsigned x=0;x<640;x++)assert(pixel(x,y)!=6);
}
static void ppm(const char *path){
    FILE *f=fopen(path,"wb");assert(f);
    fprintf(f,"P6\n640 480\n255\n");
    for(unsigned y=0;y<480;y++)for(unsigned x=0;x<640;x++){
        unsigned c=(pixels[y][x/10]>>(3*(x%10)))&7;
        uint8_t rgb[]={c&1?255:0,c&2?255:0,c&4?255:0};
        assert(fwrite(rgb,1,3,f)==3);
    }
    assert(!fclose(f));
}
int main(int argc,char **argv){
    assert(!vg_multi_active());
    assert(vg_control(250,87)&&vg_multi_active());
    RouteView r[16];
    for(unsigned i=0;i<16;i++)r[i]=(RouteView){ROUTE_AUTO,255,255};
    r[0]=(RouteView){ROUTE_SC55,1,73};
    r[4]=(RouteView){ROUTE_EMT,0,6};
    r[5]=(RouteView){ROUTE_MUTE,255,255};
    r[1]=(RouteView){ROUTE_AUTO,2,32};
    r[9]=(RouteView){ROUTE_AUTO,9,255};
    uint8_t list[40]={0};list[5]=4;strcpy((char *)list+8,"/MIDI/MULTI");
    vg_directory(2,0,list);
    for(unsigned i=1;i<=4;i++){
        const char *name[]={"AUTO12.MID","AFTRGLOW.MID","PATCH12.MID","SC55TEST.MID"};
        snprintf((char *)list+8,32,"%s",name[i-1]);vg_directory(2,i,list);
    }
    assert(vg_control(252,0)&&vg_control(253,4)&&vg_control(255,2)&&vg_control(249,4));
    assert(vg_control(254,6));vg_multi_routes(r);
    assert(route_previous[4].channel==0&&route_previous[4].patch==6&&route_selected==4);
    assert(vg_control(249,20)&&route_selected==4);
    assert(!vg_control(249,33));
    vg_multi_routes(r);assert(!multi_dirty);
    memcpy(list+4,"00:1200:24",10);list[14]=10;vg_time(list);
    status_colours();if(argc>1)ppm(argv[1]);
    assert(vg_control(254,12));vg_multi_routes(r);
    assert(route_previous[4].channel==255);
    assert(vg_control(251,0)&&!vg_multi_active());
    assert(vg_control(250,86)&&!vg_multi_active());
    assert(!vg_control(249,4));assert(vg_control(255,2));
    memset(list,0,sizeof list);list[5]=2;strcpy((char *)list+8,"/MIDI");
    vg_directory(2,0,list);
    strcpy((char *)list+8,"AFTRGLOW.MID");vg_directory(2,1,list);
    strcpy((char *)list+8,"ACMSDEMO.MID");vg_directory(2,2,list);
    assert(vg_control(252,0)&&vg_control(253,4)&&vg_control(254,6));
    memcpy(list+4,"00:1200:24",10);list[14]=10;vg_time(list);
    status_colours();if(argc>2)ppm(argv[2]);
    assert(vg_control(251,0));
    puts("PASS shared-font routing screen, policy highlight, live patch display, stop and ordinary VGA player compatibility");
}
