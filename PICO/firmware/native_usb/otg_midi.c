// MIT. Standalone native RP2350 USB MIDI host test.
#include <stdio.h>
#include <stdint.h>
#include "pico/stdlib.h"
#include "usb_hcd.h"
#include "midi_desc.h"
#include "otg_midi.h"
#include "emt_routes.h"

static uint8_t cfg[1024];
static midi_config_t midi;
static uint8_t toggle, in_toggle;
static bool configured;
static uint16_t usb_vid,usb_pid;
static uint8_t sound_cable=0,display_cable=255,input_cable=0;
static uint32_t packets, failures;
static const uint8_t addr=1;
static void dump(const char *label,const uint8_t *p,unsigned n){
 printf("%s (%u bytes)\n",label,n);
 for(unsigned i=0;i<n;i++){printf("%02x%s",p[i],(i%16==15||i+1==n)?"\n":" ");}
}
static bool control(const char *stage,uint8_t a,const uint8_t setup[8],void *data,uint16_t *n){
 hcd_result_t r=hcd_control_xfer(a,setup,data,n);
 printf("%s result=%d actual=%u SIE=%08lx\n",stage,(int)r,n?*n:0,(unsigned long)hcd_status_raw());
 return r==HCD_OK;
}
static bool desc(uint8_t a,uint8_t type,uint8_t index,void *buf,uint16_t *n){
 uint8_t q[]={0x80,6,index,type,0,0,(uint8_t)*n,(uint8_t)(*n>>8)};
 return control("GET_DESCRIPTOR",a,q,buf,n);
}
bool otg_enumerate(void){
 configured=false;usb_vid=usb_pid=0;sound_cable=input_cable=0;display_cable=255;
 uint8_t d[18];uint16_t n=8;
 hcd_set_ep0_mps(8);
 if(!desc(0,1,0,d,&n)||n!=8||d[0]!=18||d[1]!=1)return false;
 uint8_t mps=d[7];if(mps!=8&&mps!=16&&mps!=32&&mps!=64)return false;
 hcd_set_ep0_mps(mps);
 uint8_t sa[]={0,5,addr,0,0,0,0,0};
 if(!control("SET_ADDRESS",0,sa,NULL,NULL))return false;
 sleep_ms(10);n=18;
 if(!desc(addr,1,0,d,&n)||n!=18||d[1]!=1)return false;
 usb_vid=d[8]+256u*d[9];usb_pid=d[10]+256u*d[11];
 dump("Device descriptor",d,n);
 printf("VID=%04x PID=%04x EP0=%u configs=%u\n",d[8]+256u*d[9],d[10]+256u*d[11],mps,d[17]);
 unsigned configs=d[17];
 for(unsigned i=0;i<configs;i++){
  n=9;if(!desc(addr,2,i,cfg,&n)||n!=9||cfg[1]!=2)return false;
  uint16_t size=cfg[2]+256u*cfg[3];
  if(size<9||size>sizeof cfg){printf("Config length unsupported: %u\n",size);continue;}
  n=size;if(!desc(addr,2,i,cfg,&n)||n!=size)return false;
  dump("Configuration descriptor",cfg,n);
  if(!midi_parse_config(cfg,n,&midi))continue;
  printf("MIDI interface=%u OUT=%02x mps=%u cables=%u IN=%02x mps=%u cables=%u\n",midi.interface,midi.out_ep,midi.out_mps,midi.out_cables,midi.in_ep,midi.in_mps,midi.in_cables);
  uint8_t sc[]={0,9,midi.config,0,0,0,0,0};
  if(!control("SET_CONFIGURATION",addr,sc,NULL,NULL))return false;
  toggle=in_toggle=0;configured=true;
  if(otg_is_minilab()){sound_cable=input_cable=255;printf("MiniLab: routes disabled until explicitly selected\n");}
  return true;
 }
 printf("No supported MIDI 1.0 bulk OUT interface\n");return false;
}
bool otg_is_minilab(void){return configured&&usb_vid==0x1c75&&(usb_pid==0x020b||usb_pid==0x220b);}
void otg_routes(uint8_t out[5]){
 out[0]=configured?midi.in_cables:0;out[1]=configured?midi.out_cables:0;
 out[2]=sound_cable;out[3]=display_cable;out[4]=input_cable;
}
bool otg_sound_ready(void){return configured&&sound_cable<midi.out_cables;}
bool otg_emt_auto_routes(void){
 if(!configured||!emt_auto_routes(usb_vid,usb_pid,midi.in_cables,midi.out_cables,midi.in_mps,midi.out_mps,sound_cable,display_cable,input_cable))return false;
 sound_cable=1;display_cable=0;input_cable=0;return true;
}
bool otg_set_route(uint8_t op,uint8_t cable){
 if(!otg_is_minilab())return false;
 if(op==5&&cable<midi.out_cables&&cable!=display_cable&&display_cable<midi.out_cables){sound_cable=cable;return true;}
 if(op==6&&cable<midi.in_cables){input_cable=cable;return true;}
 if((op<=4||op==7)&&cable<midi.out_cables&&cable!=sound_cable){display_cable=cable;return true;}
 return false;
}
bool otg_send_cable(uint8_t cable,uint8_t cin,uint8_t a,uint8_t b,uint8_t c,bool verbose){
 if(!configured||cable>=midi.out_cables||cin>15)return false;
 uint8_t p[]={(uint8_t)((cable<<4)|cin),a,b,c};uint16_t n=0;uint8_t before=toggle;
 hcd_result_t r=hcd_midi_packet(addr,midi.out_ep,&toggle,p,4,&n,100);
 if(verbose||r!=HCD_OK||n!=4)printf("OUT %02x %02x %02x %02x DATA%u -> result=%d bytes=%u next=%u SIE=%08lx\n",cin,a,b,c,before,(int)r,n,toggle,(unsigned long)hcd_status_raw());
 if(r!=HCD_OK||n!=4){++failures;return false;}++packets;return true;
}

bool otg_send_batch_ex(uint8_t cable,const uint8_t *data,uint16_t count,bool verbose){
 if(!otg_is_minilab()||cable>=midi.out_cables||!data||!count||count%4||count>midi.out_mps)return false;
 uint8_t wire[64];
 for(unsigned i=0;i<count;++i){
  if(i%4==0&&(data[i]>>4)!=cable)return false;
  wire[i]=data[i];
 }
 uint16_t n=0;
 hcd_result_t r=hcd_midi_packet(addr,midi.out_ep,&toggle,wire,count,&n,100);
 if(verbose||r!=HCD_OK||n!=count)printf("OLED USB OUT cable=%u bytes=%u actual=%u result=%d SIE=%08lx\n",cable,count,n,(int)r,(unsigned long)hcd_status_raw());
 if(r!=HCD_OK||n!=count){++failures;return false;}
 ++packets;return true;
}
bool otg_send_batch(uint8_t cable,const uint8_t *data,uint16_t count){return otg_send_batch_ex(cable,data,count,true);}
bool otg_send(uint8_t cin,uint8_t a,uint8_t b,uint8_t c,bool verbose){return otg_send_cable(sound_cable,cin,a,b,c,verbose);}
bool otg_has_input(void){return configured&&midi.in_ep&&midi.in_mps&&input_cable<midi.in_cables;}
int otg_receive(uint8_t data[64],uint16_t *actual){
 *actual=0;
 if(!otg_has_input())return -1;
 hcd_result_t r=hcd_midi_packet(addr,midi.in_ep,&in_toggle,data,midi.in_mps,actual,2);
 if(r==HCD_NO_DATA)return 0;
 if(r!=HCD_OK){++failures;printf("MIDI IN fault result=%d actual=%u SIE=%08lx\n",(int)r,*actual,(unsigned long)hcd_status_raw());return -1;}
 // Select one logical input route and normalise its cable nibble for legacy queue.
 if(*actual%4)return 1;
 uint16_t keep=0;
 for(uint16_t i=0;i<*actual;i+=4){if((data[i]>>4)!=input_cable)continue;
  data[keep++]=data[i]&15;data[keep++]=data[i+1];data[keep++]=data[i+2];data[keep++]=data[i+3];}
 *actual=keep;
 return 1;
}
uint32_t otg_packets(void){return packets;}
uint32_t otg_failures(void){return failures;}

void otg_device_info(uint8_t out[6]){
 for(unsigned i=0;i<6;++i)out[i]=0;
 if(!configured)return;
 out[0]=(uint8_t)usb_vid;out[1]=(uint8_t)(usb_vid>>8);
 out[2]=(uint8_t)usb_pid;out[3]=(uint8_t)(usb_pid>>8);
 out[4]=midi.in_ep;out[5]=midi.out_ep;
}
