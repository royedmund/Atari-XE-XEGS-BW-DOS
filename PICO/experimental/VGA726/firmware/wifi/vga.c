#include "vga.h"
#include "radon.h"
#include <string.h>
static uint32_t pixels[525][64],syncs[525];
static uint16_t previous[2400];
static unsigned mode;
static int last_live;
static bool reverse_screen,blink_phase=true;
void vga_terminal_effects(bool reverse,bool blink){
    reverse_screen=reverse;blink_phase=blink;
}
/* DEC special graphics occupy the spare 7-bit character codes.
 * Bits run left to right, as in Radon. Full-width strokes meet cell edges. */
static unsigned glyph(unsigned g,unsigned y){
    if(g<95)return radon[g][y];
    if(g>126)return radon['?'-32][y];
    unsigned c=g-95+'_',arms=0;
    enum {L=1,R=2,U=4,D=8};
    switch(c){
    case '_':return 0;
    case 'j':arms=L|U;break;
    case 'k':arms=L|D;break;
    case 'l':arms=R|D;break;
    case 'm':arms=R|U;break;
    case 'n':arms=L|R|U|D;break;
    case 'q':arms=L|R;break;
    case 't':arms=R|U|D;break;
    case 'u':arms=L|U|D;break;
    case 'v':arms=L|R|U;break;
    case 'w':arms=L|R|D;break;
    case 'x':arms=U|D;break;
    case 'o':return y==2?255:0;
    case 'p':return y==5?255:0;
    case 'r':return y==10?255:0;
    case 's':return y==13?255:0;
    case '`':return y>=4&&y<=10?((1u<<(3-(y>7?10-y:y-4)))|(1u<<(4+(y>7?10-y:y-4)))):0;
    case 'a':return y&1?0xaa:0x55;
    case 'f':return y==2||y==5?0x18:y==3||y==4?0x24:0;
    case 'g':return y==5?0x7e:y>=2&&y<=8?0x18:y==11?0x7e:0;
    case 'y':case 'z':return y==12?0x7e:radon[(c=='y'?'<':'>')-32][y];
    case '{':return radon['p'-32][y]; // approximate pi
    case '|':return radon['!'-32][y]; // approximate not equal
    case '}':return radon['L'-32][y]|(y==6?0x3e:0); // approximate pound
    case '~':return y==7||y==8?0x18:0;
    default:{
        // Control-picture mnemonics have ASCII substitutes at 8x16.
        static const char fallback[]="  HFCLo+NV";
        unsigned n=c-'a';
        return radon[(n<sizeof fallback-1?fallback[n]:'?')-32][y];
    }}
    unsigned bits=0;
    if(y==7||y==8){
        if(arms&L)bits|=0x0f;
        if(arms&R)bits|=0xf0;
    }
    if((y<=8&&(arms&U))||(y>=7&&(arms&D)))bits|=0x18;
    return bits;
}
// Ten pixels per word. The last two bits are discarded by autopull.
static void cell(unsigned r,unsigned col,uint8_t code,unsigned attr){
    unsigned g=code&127;
    unsigned start=col*8,shift=(start%10)*3;
    unsigned a=attr&7,b=(attr>>3)&7;
    for(unsigned i=0;i<16;i++){
        unsigned bits=((attr&64)&&i==14?255:glyph(g,i))^((code&128)?255:0);
        uint32_t packed=0;
        for(unsigned k=0;k<8;k++)packed|=((bits>>k)&1?a:b)<<(3*k);
        uint32_t *p=&pixels[r*16+i][start/10];
        p[0]=(p[0]&~(0xffffffu<<shift))|(packed<<shift);
        if(shift>6){
            unsigned rem=30-shift;
            p[1]=(p[1]&~(0xffffffu>>rem))|(packed>>rem);
        }
    }
}
static void line(unsigned row,unsigned rgb,const char *s,bool reverse){
    for(unsigned i=0;i<80;i++){
        unsigned c=*s?(unsigned char)*s++:32;
        cell(row,i,(c-32)|(reverse?128:0),rgb);
    }
}
// Draw only the two local banners at double width. Pack five pairs per word.
static void banner(unsigned row,const char *left,const char *right){
    char text[40];
    memset(text,' ',sizeof text);
    size_t a=strlen(left),b=strlen(right);
    if(a+b>37)return;
    memcpy(text+1,left,a);
    memcpy(text+39-b,right,b);
    for(unsigned y=0;y<16;y++){
        uint32_t *dst=pixels[16*row+y],word=0;
        unsigned shift=0;
        for(unsigned col=0;col<40;col++){
            unsigned bits=radon[text[col]-32][y];
            for(unsigned k=0;k<8;k++){
                if(bits&(1u<<k))word|=63u<<shift;
                shift+=6;
                if(shift==30){*dst++=word;word=0;shift=0;}
            }
        }
    }
}
static void pattern(void){
    line(4,7,"  VGA CHECK     640 x 480     /     60 Hz",false);
    line(6,7,"  1234567890   ABCDEFGHIJKLMNOPQRSTUVWXYZ   abcdefghijklmnopqrstuvwxyz   0O 1Il",false);
    line(8,7,"  !@#$%^&*() []{} <> /? +-= _ | : ; , .",false);
    static const unsigned bars[]={7,3,6,2,5,1,4,0};
    for(unsigned r=10;r<20;r++)for(unsigned x=0;x<80;x++)cell(r,x,128,bars[x/10]);
    line(20,7,"  WHITE    YELLOW     CYAN     GREEN    MAGENTA     RED      BLUE     BLACK",false);
    for(unsigned x=0;x<80;x++)cell(23,x,128,x%2?7:0);
    line(25,7,"  HSYNC GP15    VSYNC GP14",false);
}
void vga_render(const uint8_t *cells,const uint8_t *attrs,unsigned cursor,bool live){
    bool full=live&&(mode==23||mode==24);
    if(last_live!=(int)live){
        last_live=live;
        memset(previous,255,sizeof previous);
        memset(pixels,0,sizeof pixels);
        if(!full){
            banner(0,mode>=25?"PICO / VGA TEST":mode==22||mode==24?"PICO / SERIAL":"PICO / TERM80",
                   mode>=25?"640 x 480":mode>=23?"80 x 30":"80 x 25");
            line(1,6,mode>=25?"  VIDEO DIAGNOSTICS":(mode==22||mode==24)?"  SERIAL     9600 8N1":"  TELNET     Wi-Fi",false);
            line(28,live?2:3,live?"  ONLINE":mode>=25?"  LOCAL COLOUR TEST":"  READY     /     Connect from the Sony CRT",false);
            banner(29,"SELECT  Exit to BW-DOS","PICO 2 W 0.7.26");
        }
        if(!live)pattern();
    }
    if(!live)return;
    for(unsigned i=0;i<(full?2400:2000);i++){
        unsigned c=cells[i],attr=attrs[i];
        if((attr&128)&&!blink_phase){c&=128;attr&=~64u;}
        c^=(reverse_screen?128:0)^(i==cursor?128:0);
        unsigned v=c|(attr<<8);
        if(previous[i]!=v){cell((full?0:2)+i/80,i%80,c,attr);previous[i]=v;}
    }
}
#include "player.inc"
static void init_frame(unsigned cmd){
    mode=cmd;last_live=-1;vga_terminal_effects(false,true);
    for(unsigned y=0;y<525;y++){
        unsigned vs=(y==490||y==491)?0:1;
        unsigned idle=2|vs;
        unsigned low=vs;
        syncs[y]=idle|(low<<2)|(idle<<4);
    }
    if(cmd!=27)vga_render(NULL,NULL,2400,false);else memset(pixels,0,sizeof pixels);
}
#ifndef HOST_VIDEO
#include "pico/stdlib.h"
#include "hardware/pio.h"
#include "hardware/dma.h"
#include "hardware/clocks.h"
#include "termvideo.pio.h"
static int sm[2],ch[4],off[2];
static bool active;
enum { syncbase=14 };
static const uint32_t *first[2]={syncs,&pixels[0][0]};
static void release_claims(void){
    for(int i=0;i<4;i++)if(ch[i]>=0)dma_channel_unclaim(ch[i]);
    for(int i=0;i<2;i++)if(sm[i]>=0)pio_sm_unclaim(pio2,sm[i]);
    if(off[1]>=0)pio_remove_program(pio2,&term_rgb_program,off[1]);
    if(off[0]>=0)pio_remove_program(pio2,&term_sync_program,off[0]);
}
static void stream(unsigned i,unsigned count){
    int data=ch[2*i],reload=ch[2*i+1];
    dma_channel_config a=dma_channel_get_default_config(data);
    channel_config_set_dreq(&a,pio_get_dreq(pio2,sm[i],true));
    channel_config_set_chain_to(&a,reload);
    channel_config_set_high_priority(&a,true);
    dma_channel_configure(data,&a,&pio2->txf[sm[i]],first[i],count,false);
    dma_channel_config b=dma_channel_get_default_config(reload);
    channel_config_set_read_increment(&b,false);
    dma_channel_configure(reload,&b,&dma_hw->ch[data].al3_read_addr_trig,&first[i],1,false);
}
bool vga_start(unsigned cmd){
    if(active||clock_get_hz(clk_sys)<50350000)return false;
    for(unsigned p=10;p<=syncbase+1;p++){
        if(p==13)continue;
        gpio_function_t f=gpio_get_function(p);
        if(f!=GPIO_FUNC_NULL&&(f!=GPIO_FUNC_SIO||gpio_is_dir_out(p)))return false;
    }
    off[0]=off[1]=-1;
    for(int i=0;i<2;i++)sm[i]=pio_claim_unused_sm(pio2,false);
    for(int i=0;i<4;i++)ch[i]=dma_claim_unused_channel(false);
    if(sm[0]<0||sm[1]<0||ch[0]<0||ch[1]<0||ch[2]<0||ch[3]<0)goto failed;
    if(!pio_can_add_program(pio2,&term_sync_program))goto failed;
    off[0]=pio_add_program(pio2,&term_sync_program);
    if(off[0]<0||!pio_can_add_program(pio2,&term_rgb_program))goto failed;
    off[1]=pio_add_program(pio2,&term_rgb_program);
    if(off[1]<0)goto failed;
    init_frame(cmd);
    pio_interrupt_clear(pio2,4);
    for(unsigned i=0;i<2;i++){
        unsigned base=i?10:syncbase,n=i?3:2;
        pio_sm_config cfg=i?term_rgb_program_get_default_config(off[i]):term_sync_program_get_default_config(off[i]);
        sm_config_set_out_pins(&cfg,base,n);
        sm_config_set_set_pins(&cfg,base,n);
        sm_config_set_fifo_join(&cfg,PIO_FIFO_JOIN_TX);
        sm_config_set_out_shift(&cfg,true,true,i?30:6);
        sm_config_set_clkdiv(&cfg,(float)clock_get_hz(clk_sys)/50350000.0f);
        pio_sm_init(pio2,sm[i],off[i],&cfg);
        pio_sm_set_consecutive_pindirs(pio2,sm[i],base,n,true);
        pio_sm_exec(pio2,sm[i],pio_encode_set(pio_pins,i?0:3));
        for(unsigned p=base;p<base+n;p++){
            pio_gpio_init(pio2,p);
            gpio_set_drive_strength(p,i?GPIO_DRIVE_STRENGTH_12MA:GPIO_DRIVE_STRENGTH_4MA);
        }
    }
    // Capture the constant loop count in ISR before DMA owns the FIFO.
    pio_sm_put(pio2,sm[1],639);
    pio_sm_exec(pio2,sm[1],pio_encode_pull(false,true));
    pio_sm_exec(pio2,sm[1],pio_encode_out(pio_isr,32));
    stream(0,525);stream(1,525*64);
    dma_start_channel_mask((1u<<ch[0])|(1u<<ch[2]));
    pio_enable_sm_mask_in_sync(pio2,(1u<<sm[0])|(1u<<sm[1]));
    active=true;
    return true;
failed:
    release_claims();return false;
}
void vga_stop(void){
    if(!active)return;
    pio_set_sm_mask_enabled(pio2,(1u<<sm[0])|(1u<<sm[1]),false);
    for(int i=0;i<4;i++)hw_clear_bits(&dma_hw->ch[ch[i]].ctrl_trig,DMA_CH0_CTRL_TRIG_EN_BITS);
    for(int i=0;i<4;i++)dma_channel_abort(ch[i]);
    for(int i=0;i<4;i++)dma_channel_cleanup(ch[i]);
    for(unsigned p=10;p<=syncbase+1;p++){
        if(p==13)continue;
        gpio_deinit(p);gpio_set_drive_strength(p,GPIO_DRIVE_STRENGTH_4MA);
    }
    pio_interrupt_clear(pio2,4);
    release_claims();active=false;
}
#endif
