/* Replay sparse, dense and scrolling frames into a mock Atari bitmap shadow. */
#include "../firmware/wifi/console.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
void telnet_out(const uint8_t *p,unsigned n){(void)p;(void)n;}
static uint8_t expected[2000],actual[2000];
static void feed(const char *s){while(*s)console_feed((uint8_t)*s++);}
static unsigned flush(void){
    unsigned n=console_scrolls();
    memmove(actual,actual+80*n,2000-80*n);
    memset(actual+2000-80*n,0,80*n);
    for(unsigned packets=0;packets<200;packets++){
        uint8_t data[40];
        unsigned b=console_batch(data,true);
        if(b==255){assert(!memcmp(expected,actual,2000));return packets;}
        if(b<50){memcpy(actual+40*b,data,40);continue;}
        assert(b==254);
        for(unsigned i=0;i<40 && data[i]!=255;){
            assert(i+3<=40);
            unsigned type=data[i++],pos=data[i++]*2,len=data[i++]*2;
            assert(type<128 && (type&63)<50 && len && pos+len<=40);
            uint8_t *p=actual+40*(type&63)+pos;
            if(type&64)memset(p,0,len);
            else{assert(i+len<=40);memcpy(p,data+i,len);i+=len;}
        }
    }
    assert(0);return 0;
}
static void put(unsigned pos,unsigned ch){
    char cmd[24];snprintf(cmd,sizeof cmd,"\033[%u;%uH",pos/80+1,pos%80+1);
    feed(cmd);console_feed(ch);expected[pos]=ch-32;
}
int main(void){
    console_start(true);
    for(unsigned i=0;i<8;i++)put(80*i,'A'+i);
    assert(flush()==1);
    for(unsigned i=0;i<2000;i++)put(i,'X');
    assert(flush()==50);
    feed("\033[2J");memset(expected,0,2000);assert(flush()==4);
    unsigned seed=1;
    for(unsigned k=0;k<200;k++){
        for(unsigned j=0;j<k;j++){
            seed=1664525u*seed+1013904223u;
            put(seed%2000,32+(seed>>16)%95);
        }
        if(k%3==0){
            feed("\033[25;1H\n");
            memmove(expected,expected+80,1920);memset(expected+1920,0,80);
        }
        flush();
    }
}
