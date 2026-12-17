#pragma once
#include <stdbool.h>
#include <stdint.h>

// Host byte order. Only on-link unicast stations in the same RFC 1918 block.
static inline unsigned private_block(uint32_t addr){
    if((addr>>24)==10)return 1;
    if((addr>>20)==0xac1)return 2;
    if((addr>>16)==0xc0a8)return 3;
    return 0;
}
static inline bool local_ipv4(uint32_t local,uint32_t mask,uint32_t remote){
    uint32_t host=~mask;
    return mask && !(host&(host+1u)) && private_block(local) &&
           private_block(local)==private_block(remote) && local!=remote &&
           !((local^remote)&mask) && (remote&host) && (remote&host)!=host;
}
