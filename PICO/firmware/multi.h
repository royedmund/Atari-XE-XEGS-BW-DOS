#ifndef JUKE_MULTI_H
#define JUKE_MULTI_H
#include <stdint.h>
#include <stdbool.h>
#include <string.h>
// One shared DIN bus. Channels below are zero based. Core 1 owns all state.
typedef struct {
    uint8_t program, dest, cc[128], bend[2], held[128];
    bool pitched;
} MultiPart;
static MultiPart parts[16];
static unsigned mode_multi;
static int owner;
static int emt_patch(unsigned gm){
    switch(gm){
    case 0:return 0;
    case 1:return 1;
    case 4:return 2;
    case 5:return 3;
    }
    if(mode_multi!=2)return -1;
    switch(gm){
    case 6:return 4;
    case 24:case 25:return 5;
    case 48:case 49:return 6;
    case 61:return 7;
    case 52:case 53:return 8;
    case 32:return 9;
    case 33:case 34:return 10;
    case 36:case 37:return 11;
    default:return -1;
    }
}
static int rd_note(unsigned n){
    switch(n){
    case 35:case 36:return 36;
    case 37:case 38:case 40:return 40;
    case 39:return 39;
    case 41:case 43:case 45:return 45;
    case 47:case 48:case 50:return 50;
    case 42:case 44:return 42;
    case 46:return 46;
    case 49:case 51:case 52:case 53:case 55:case 57:case 59:return 51;
    default:return -1;
    }
}
static void multi_begin(unsigned mode){
    mode_multi=mode;
    owner=-1;
    memset(parts,0,sizeof parts);
    for(int i=0;i<16;i++){
        parts[i].dest=255;
        memset(parts[i].cc,255,128);
    }
}
static bool wire_multi(unsigned s,unsigned a,unsigned b){
    return otg_send(s>>4,s,a,b,false);
}
static bool release_part(MultiPart *p){
    unsigned d=p->dest;
    if(d==255)return true;
    if(!wire_multi(176+d,64,0)||!wire_multi(176+d,66,0)||!wire_multi(176+d,67,0))return false;
    for(int k=0;k<128;k++){
        while(p->held[k]){
            if(!wire_multi(128+d,k,0))return false;
            p->held[k]--;
        }
    }
    if(!wire_multi(176+d,123,0)||!wire_multi(176+d,120,0))return false;
    if(!d)owner=-1;
    p->dest=255;
    return true;
}
static bool multi_end(void){
    return owner<0 || release_part(&parts[owner]);
}
static bool pedal(int a){return a==64||a==66||a==67;}
static bool assign_part(unsigned i){
    MultiPart *p=&parts[i];
    int patch=emt_patch(p->program);
    if(patch>=0 && owner<0){
        owner=(int)i;
        p->dest=0;
        if(!wire_multi(192,patch,0))return false;
    }else{
        unsigned used=1u|(1u<<9);
        for(unsigned j=0;j<16;j++)if(parts[j].dest<16)used|=1u<<parts[j].dest;
        unsigned d=i;
        if(used&(1u<<d))for(d=1;d<16 && (used&(1u<<d));d++){}
        if(d==16)return false; // never double-book a destination
        p->dest=d;
        if(!wire_multi(176+d,121,0)||!wire_multi(176+d,0,p->cc[0]==255?0:p->cc[0])||
           !wire_multi(176+d,32,p->cc[32]==255?0:p->cc[32])||
           !wire_multi(192+d,p->program,0))return false;
        if(p->pitched&&!wire_multi(224+d,p->bend[0],p->bend[1]))return false;
    }
    // Restore common controls received before the first note.
    static const uint8_t controls[]={1,7,10,11,64,66,67,91,93};
    for(unsigned k=0;k<sizeof controls;k++){
        unsigned a=controls[k];
        if((p->dest||pedal(a))&&p->cc[a]!=255&&!wire_multi(176+p->dest,a,p->cc[a]))return false;
    }
    return true;
}
static bool multi_send(uint8_t s,uint8_t a,uint8_t b){
    unsigned i=s&15,op=s&240;
    if(a>=128||b>=128)return false;
    if(i==9){
        if(op!=128&&op!=144)return true;
        int note=rd_note(a);
        return note<0||wire_multi(s,note,b);
    }
    MultiPart *p=&parts[i];
    if(op==192){
        p->program=a;
        return release_part(p);
    }
    if(op==176){
        if(a==121){memset(p->cc,255,128);p->pitched=false;}
        else p->cc[a]=b;
    }
    if(op==224){p->pitched=true;p->bend[0]=a;p->bend[1]=b;}
    if(op==144 && b){
        if(p->dest==255&&!assign_part(i))return false;
        if(p->held[a]==255)return false;
        p->held[a]++;
    }else if(op==128||op==144){
        if(!p->held[a])return true;
        p->held[a]--;
    }
    if(p->dest==255)return true;
    if(op==176&&(a==120||a==123))return release_part(p);
    if(!p->dest && op!=128 && op!=144){
        if(op==176&&a==121)return release_part(p);
        if(op!=176||!pedal(a))return true;
    }
    return wire_multi(op+p->dest,a,b);
}
#endif
