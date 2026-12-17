#include "../firmware/wifi/local_peer.h"
#include <assert.h>
int main(void){
    uint32_t ip=0xc0a80101,mask=0xffffff00;
    assert(local_ipv4(ip,mask,0xc0a80164));
    assert(local_ipv4(0xac100201,0xfffffe00,0xac1003fa));
    assert(local_ipv4(0x0a010101,0xff000000,0x0a020202));
    assert(!local_ipv4(ip,mask,0xc0a80264));
    assert(!local_ipv4(ip,mask,0xc0a801ff));
    assert(!local_ipv4(ip,mask,0xc0a80100));
    assert(!local_ipv4(ip,mask,ip));
    assert(!local_ipv4(ip,0,0xc0a80102));
    assert(!local_ipv4(0x08080808,mask,0x08080801));
}
