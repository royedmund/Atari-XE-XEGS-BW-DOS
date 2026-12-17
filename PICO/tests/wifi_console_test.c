#include "../firmware/wifi/console.h"
#include <assert.h>
#include <string.h>
static uint8_t sent[64];static unsigned count;
void telnet_out(const uint8_t *bytes,unsigned n){memcpy(sent+count,bytes,n);count+=n;}
int main(void){
    Settings cfg;
    char valid[]="[WIFI]\r\nSSID=Test\r\nPASSWORD=a#= bcd!\nFILE_MANAGER=YES\nFILE_KEY=short\n";
    assert(parse_settings(&cfg,valid)&&!cfg.files&&!strcmp(cfg.password,"a#= bcd!"));
    char invalid[]="SSID=Test\nPASSWORD=short\n";
    assert(!parse_settings(&cfg,invalid));
    console_start(true);
    uint8_t wide[40];
    console_feed(255);console_feed(253);console_feed(31);
    assert(count==12&&sent[7]==80&&sent[9]==25);
    assert(console_row(wide)==0&&wide[0]==128);
    assert(console_row(wide)==255);
    for(const char *p="\033[?25l\033[25;1H";*p;p++)console_feed(*p);
    assert(console_row(wide)==0&&!wide[0]); // erase the previous cursor
    for(int i=0;i<80;i++)console_feed('a');
    assert(console_row(wide)==48&&wide[0]==65);
    assert(console_row(wide)==49&&wide[39]==65);
    console_feed('b');
    assert(console_scrolls()==1&&console_row(wide)==48&&wide[0]==66);
    for(const char *p="\033[24;1H\033[2K";*p;p++)console_feed(*p);
    assert(console_row(wide)==46&&!wide[0]);
    assert(console_row(wide)==47&&!wide[39]);
    for(int i=0;i<30;i++)console_feed(10);
    assert(console_scrolls()==25&&console_row(wide)==255);
    count=0;
    console_reset();
    uint8_t msg[]={255,253,31,27,'[','?','2','5','l'};
    for(unsigned i=0;i<sizeof msg;i++)console_feed(msg[i]);
    assert(count==12&&sent[7]==40&&sent[9]==24);
    for(int i=0;i<40;i++)console_feed('A');
    console_feed('B');
    uint8_t row[40];
    assert(console_row(row)==0&&row[39]==33);
    assert(console_row(row)==1&&row[0]==34);
    for(int i=0;i<22;i++)console_row(row);
    assert(console_row(row)==255);
    for(const char *p="\033[24;40HZ";*p;p++)console_feed(*p);
    for(int i=0;i<24;i++)if(console_row(row)==23){assert(row[39]==58);return 0;}
    return 1;
}
