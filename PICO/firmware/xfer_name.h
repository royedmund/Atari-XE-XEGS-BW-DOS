#ifndef XFER_NAME_H
#define XFER_NAME_H
#include <stdbool.h>
#include <stdint.h>
#include <string.h>
/* Canonical, zero-padded Atari 8.3 name, no path or wildcards. */
static inline bool xfer_name(const uint8_t raw[13],char out[13]){
    unsigned n=0,base=0,ext=0;bool dot=false;
    while(n<13 && raw[n]){
        unsigned c=raw[n];
        if(c=='.'){if(dot||!base)return false;dot=true;}
        else{
            if(!((c>='A'&&c<='Z')||(c>='0'&&c<='9')))return false;
            if(!n && !(c>='A'&&c<='Z'))return false;
            if(dot){if(++ext>3)return false;}else if(++base>8)return false;
        }
        ++n;
    }
    if(n==13||!base||(dot&&!ext))return false;
    for(unsigned i=n;i<13;i++)if(raw[i])return false;
    memcpy(out,raw,13);
    return strcmp(out,"XFERPART.TMP")!=0 && strcmp(out,"SERPART.TMP")!=0;
}
#endif
