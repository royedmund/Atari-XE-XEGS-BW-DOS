// MIT. Automatic route selection restricted to the hardware checkpoint.
#pragma once
#include <stdint.h>
#include <stdbool.h>
static inline bool emt_auto_routes(uint16_t vid,uint16_t pid,uint8_t in_count,uint8_t out_count,uint16_t in_mps,uint16_t out_mps,uint8_t sound,uint8_t display,uint8_t input){
 return vid==0x1c75&&pid==0x020b&&in_count==4&&out_count==4&&in_mps==64&&out_mps==64
  &&(sound==255||sound==1)&&(display==255||display==0)&&(input==255||input==0);
}
