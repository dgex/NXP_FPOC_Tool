/* Host smoke test and PPM preview from the firmware's exact drawing function. */
#include <stdio.h>
#include <assert.h>
#include "../fpoc/panel/pattern.h"

static Row pixels[1280];

int main(void) {
    test_card(pixels, 0, 1);
    for (uint32_t i=0;i<=450;i++) test_card(pixels,i,0);
    assert(pixels[0][0]==0x3F59 && pixels[1279][719]==0x3F59);
    assert(pixels[500][48]==0xffff && pixels[500][48+7*78]==0);
    assert(pixels[1040][671]==0x3F59 && pixels[1040][48]!=0x3F59);
    test_card(pixels, 1234, 0);
    printf("P6\n720 1280\n255\n");
    for (int y=0;y<1280;y++) for(int x=0;x<720;x++) {
        uint16_t c = pixels[y][x];
        putchar((c>>11)*255/31);
        putchar(((c>>5)&63)*255/63);
        putchar((c&31)*255/31);
    }
    return 0;
}
