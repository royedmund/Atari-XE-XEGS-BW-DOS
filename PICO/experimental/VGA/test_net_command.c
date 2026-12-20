#include "../../firmware/wifi/net_command.h"
#include <assert.h>
#include <stdio.h>
static void check(const char *s,unsigned expected,const char *arg){
    char b[128],*a;assert(strlen(s)<sizeof b);strcpy(b,s);
    assert(net_command(b,&a)==expected);if(arg)assert(!strcmp(a,arg));
}
int main(void){
    check("  HELP  ",NC_HELP,"");check("info",NC_INFO,"");
    check("JOIN",NC_JOIN,"");check("clear",NC_CLEAR,"");
    check("PING",NC_PING,"");check("ping  router.local ",NC_PING,"router.local");
    check("telnet bbs.example:2323",NC_TELNET,"bbs.example:2323");
    check("telnet",NC_INVALID,NULL);check("TELNET a b",NC_INVALID,NULL);
    check("info unexpected",NC_INVALID,NULL);check("wifi secret pass",NC_INVALID,NULL);
    check("telnet 0123456789012345678901234567890123456789",NC_INVALID,NULL);
    puts("PASS local terminal parser, bounded host arguments and no credential commands");
}
