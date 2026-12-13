#include <assert.h>
#include <stdio.h>
#include "../firmware/xfer_name.h"
int main(void){
    char out[13];assert(xfer_name((const uint8_t[13]){"HELLO.XEX"},out));
    assert(!strcmp(out,"HELLO.XEX"));assert(xfer_name((const uint8_t[13]){"ABCDEFGH.ABC"},out));
    assert(!xfer_name((const uint8_t[13]){"../BOOT.ATR"},out));
    assert(!xfer_name((const uint8_t[13]){"XFERPART.TMP"},out));
    assert(!xfer_name((const uint8_t[13]){"A*"},out));assert(!xfer_name((const uint8_t[13]){"A."},out));
    assert(!xfer_name((const uint8_t[13]){"ABCDEFGHI"},out));assert(!xfer_name((const uint8_t[13]){"A.ABCD"},out));
    assert(!xfer_name((const uint8_t[13]){'A',0,'B'},out));puts("PASS canonical transfer name policy");
}
