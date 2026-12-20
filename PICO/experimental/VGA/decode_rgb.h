// Decode PIO selector words independently of the renderer.
static inline unsigned raw_pixel(unsigned x,unsigned y){
    uint32_t word=pixels[y][x/8];
    unsigned sel=(word>>(16+2*(x%8)))&3;
    return (word>>(sel?0:8))&255;
}
static inline unsigned base_pixel(unsigned x,unsigned y){
    unsigned v=raw_pixel(x,y);
    return !!(v&7)+2*!!(v&56)+4*!!(v&192);
}
