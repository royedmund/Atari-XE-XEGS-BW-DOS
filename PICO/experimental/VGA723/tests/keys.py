"""Exercise the production online key path using a fake transport."""
import subprocess,tempfile
from pathlib import Path
source=(Path(__file__).resolve().parents[1]/'firmware/wifi/wifi.c').read_text()
code='''
#include <assert.h>
#include <stdint.h>
#include <stdbool.h>
#include <string.h>
static int connected=1,video=1,serial80,client=1,tx_error,flushes;
static uint8_t sent[3];
static unsigned size;
static void telnet_out(const uint8_t *s,unsigned n){size=n;memcpy(sent,s,n);}
static int tcp_output(int c){assert(c==1 && size);flushes++;return 0;}
''' + source[source.index('static void key(uint8_t'):source.index('    if(c==27){drop')] + r'''
}
int main(void){
    key('a');assert(size==1 && sent[0]=='a' && flushes==1);
    key(155);assert(size==2 && !memcmp(sent,"\r\n",2) && flushes==2);
    for(int i=0;i<4;i++){
        key(28+i);assert(size==3 && sent[0]==27 && sent[1]=='[' && sent[2]=="ABDC"[i]);
    }
    key(126);assert(sent[0]==8);
    key(127);assert(sent[0]==9 && flushes==8);
    serial80=1;key(155);assert(size==1 && sent[0]==13 && flushes==8);
    serial80=0;video=0;key('z');assert(flushes==8);
}
'''
with tempfile.TemporaryDirectory() as tmp:
    exe=Path(tmp)/'keys'
    subprocess.run(['gcc','-std=c11','-Wall','-Werror','-x','c','-','-o',exe],input=code,text=True,check=True)
    subprocess.run([exe],check=True)
print('PASS simulated TCP flush, key translation and serial isolation')
