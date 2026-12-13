/* Portrait RGB565 test card. Origin at top left. 720 x 1280 pixels. */
#include <stdint.h>
typedef uint16_t Row[720];

static void rect(Row *image, int x, int y, int w, int h, uint16_t ink)
{
    for (int row=y; row<y+h; ++row)
        for (int col=x; col<x+w; ++col)
            image[row][col]=ink;
}

/* Seven rows of five bits per glyph. */
static void label(Row *image,int x,int y,int scale,const char *s,uint16_t ink)
{
    static const uint8_t font[91][7] = {
        ['0']={14,17,19,21,25,17,14}, ['1']={4,12,4,4,4,4,14},
        ['2']={14,17,1,2,4,8,31}, ['3']={30,1,1,14,1,1,30},
        ['4']={2,6,10,18,31,2,2}, ['5']={31,16,16,30,1,1,30},
        ['6']={14,16,16,30,17,17,14}, ['7']={31,1,2,4,8,8,8},
        ['8']={14,17,17,14,17,17,14}, ['9']={14,17,17,15,1,1,14},
        ['A']={14,17,17,31,17,17,17}, ['B']={30,17,17,30,17,17,30},
        ['C']={15,16,16,16,16,16,15}, ['D']={30,17,17,17,17,17,30},
        ['E']={31,16,16,30,16,16,31}, ['F']={31,16,16,30,16,16,16},
        ['G']={15,16,16,23,17,17,15}, ['H']={17,17,17,31,17,17,17},
        ['I']={14,4,4,4,4,4,14}, ['J']={7,2,2,2,2,18,12},
        ['K']={17,18,20,24,20,18,17}, ['L']={16,16,16,16,16,16,31},
        ['M']={17,27,21,21,17,17,17}, ['N']={17,25,25,21,19,19,17},
        ['O']={14,17,17,17,17,17,14}, ['P']={30,17,17,30,16,16,16},
        ['Q']={14,17,17,17,21,18,13}, ['R']={30,17,17,30,20,18,17},
        ['S']={15,16,16,14,1,1,30}, ['T']={31,4,4,4,4,4,4},
        ['U']={17,17,17,17,17,17,14}, ['V']={17,17,17,17,17,10,4},
        ['W']={17,17,17,21,21,21,10}, ['X']={17,17,10,4,10,17,17},
        ['Y']={17,17,10,4,4,4,4}, ['Z']={31,1,2,4,8,16,31},
        ['/']={1,1,2,4,8,16,16}, ['-']={0,0,0,31,0,0,0}
    };
    while (*s) {
        const uint8_t *glyph=font[(unsigned char)*s++];
        for (int r=0;r<7;++r)
            for (int c=0;c<5;++c)
                if (glyph[r] & (16u>>c))
                    rect(image,x+c*scale,y+r*scale,scale,scale,ink);
        x+=6*scale;
    }
}

static void test_card(Row *image, uint32_t frames, int first)
{
    enum { navy=0x0864, mint=0x3F59, ice=0xEF9F, gray=0x9454, rail=0x19CA };
    if (first) {
        static const uint16_t bars[]={0xFFFF,0xFFE0,0x07FF,0x07E0,0xF81F,0xF800,0x001F,0};
        rect(image,0,0,720,1280,navy);
        rect(image,0,0,720,4,mint);
        rect(image,0,1276,720,4,mint);
        rect(image,0,0,4,1280,mint);
        rect(image,716,0,4,1280,mint);
        for(int i=0;i<3;++i) rect(image,48+16*i,80-12*i,10,16+12*i,mint);
        label(image,116,62,5,"FPOC",mint);
        label(image,465,66,4,"MIPI DSI",gray);
        rect(image,48,143,624,2,rail);
        label(image,48,203,13,"RT1170",ice);
        label(image,48,335,5,"EVKB / CORTEX M7",gray);
        for(int i=0;i<8;++i) rect(image,48+78*i,437,78,276,bars[i]);
        for(int i=0;i<16;++i) {
            int v=i*31/15;
            rect(image,48+i*39,725,39,54,(uint16_t)((v<<11)|((i*63/15)<<5)|v));
        }
        label(image,48,831,4,"720 X 1280",ice);
        label(image,532,831,4,"RGB565",ice);
        label(image,48,942,4,"VBLANK",mint);
        rect(image,48,1129,624,2,rail);
        label(image,48,1182,4,"RK055MHD091",gray);
        label(image,507,1182,4,"LCDIFV2",gray);
    }
    char digits[7]="000000";
    unsigned position=frames%300u;
    if (position>150u) position=300u-position;
    for(int i=5;i>=0;--i) {
        digits[i]=(char)('0'+frames%10u);
        frames/=10u;
    }
    rect(image,459,925,213,52,navy);
    label(image,462,931,6,digits,ice);
    rect(image,48,1036,624,24,rail);
    rect(image,48+4*(int)position,1036,24,24,mint);
}
