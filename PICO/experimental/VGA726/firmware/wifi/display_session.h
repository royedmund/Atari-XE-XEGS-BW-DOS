// Included once by wifi.c. UART1 is owned only by SER80.
#include "vga.h"
#include "pico/stdlib.h"
#include "hardware/uart.h"
#include "hardware/irq.h"
#include "hardware/sync.h"
static unsigned display_cmd;
static bool diagnostic80,tall80;
static bool video,serial80;
static uint64_t redraw_at;
static volatile unsigned rx_head,rx_tail,rx_drops;
static uint8_t ring80[1024];
static void serial_rx80(void){
    while(uart_is_readable(uart1)){
        unsigned h=rx_head,next=(h+1)&1023;
        uint8_t c=uart_getc(uart1);
        if(next==rx_tail)rx_drops++;
        else{ring80[h]=c;__dmb();rx_head=next;}
    }
}
static bool begin80(unsigned cmd){
    bool wired=cmd==22||cmd==24;
    if(wired&&(uart_is_enabled(uart1)||irq_is_enabled(UART1_IRQ)||
       irq_has_shared_handler(UART1_IRQ)||irq_get_exclusive_handler(UART1_IRQ)))return false;
    if(wired)for(unsigned pin=4;pin<=5;pin++){
        gpio_function_t f=gpio_get_function(pin);
        if(f!=GPIO_FUNC_NULL&&(f!=GPIO_FUNC_SIO||gpio_is_dir_out(pin)))return false;
    }
    if(!vga_start(cmd))return false;
    display_cmd=cmd;diagnostic80=cmd>=25;tall80=cmd==23||cmd==24;
    video=true;serial80=wired;redraw_at=0;
    console_size80(tall80);console_serial(wired);
    if(wired){
        rx_head=rx_tail=rx_drops=0;
        uart_init(uart1,9600);
        uart_set_format(uart1,8,1,UART_PARITY_NONE);
        uart_set_hw_flow(uart1,false,false);
        gpio_set_function(4,GPIO_FUNC_UART);
        gpio_pull_up(5);gpio_set_function(5,GPIO_FUNC_UART);
        irq_set_exclusive_handler(UART1_IRQ,serial_rx80);
        irq_set_enabled(UART1_IRQ,true);
        uart_set_irqs_enabled(uart1,true,false);
    }
    return true;
}
static void end80(void){
    if(serial80){
        uart_set_irqs_enabled(uart1,false,false);
        irq_set_enabled(UART1_IRQ,false);
        irq_remove_handler(UART1_IRQ,serial_rx80);
        uart_deinit(uart1);
        gpio_deinit(4);gpio_deinit(5);gpio_disable_pulls(5);
    }
    if(video)vga_stop();
    video=serial80=diagnostic80=tall80=false;display_cmd=0;
}
static void poll80(bool live){
    if(diagnostic80)return;
    if(serial80)for(unsigned n=0;n<64&&rx_head!=rx_tail;n++){
        __dmb();
        console_raw(ring80[rx_tail]);
        rx_tail=(rx_tail+1)&1023;
    }
    uint64_t now=time_us_64();
    if(now>=redraw_at){
        unsigned cursor;
        const uint8_t *cells=console_cells(&cursor);
        bool phase=((now/500000u)&1u)==0;
        vga_terminal_effects(console_reverse(),phase);
        vga_render(cells,console_attrs(),phase?cursor:2400,live);
        redraw_at=now+(serial80?33000:16667);
    }
}
