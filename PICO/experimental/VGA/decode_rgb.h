// Decode PIO RGB111 words independently of the renderer.
static inline unsigned raw_pixel(unsigned x,unsigned y){
    uint32_t word=pixels[y][x/8];
    return (word>>(3*(x%8)))&7;
}
static inline unsigned base_pixel(unsigned x,unsigned y){
    unsigned v=raw_pixel(x,y);
    return v;
}
