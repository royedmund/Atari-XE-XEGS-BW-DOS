#pragma once
#include <stdint.h>
#include <stdbool.h>
#ifdef __cplusplus
extern "C" {
#endif
bool otg_enumerate(void);
bool otg_is_minilab(void);
void otg_routes(uint8_t out[5]);
bool otg_sound_ready(void);
bool otg_emt_auto_routes(void);
bool otg_set_route(uint8_t op,uint8_t cable);
bool otg_send_batch_ex(uint8_t cable,const uint8_t *data,uint16_t count,bool verbose);
bool otg_send_batch(uint8_t cable,const uint8_t *data,uint16_t count);
bool otg_send_cable(uint8_t cable,uint8_t cin,uint8_t a,uint8_t b,uint8_t c,bool verbose);
bool otg_send(uint8_t cin,uint8_t a,uint8_t b,uint8_t c,bool verbose);
// IN: 1 successful packet, 0 confirmed NAK, -1 fault.
bool otg_has_input(void);
void otg_device_info(uint8_t out[6]);
int otg_receive(uint8_t data[64], uint16_t *actual);
uint32_t otg_packets(void);
uint32_t otg_failures(void);
#ifdef __cplusplus
}
#endif
