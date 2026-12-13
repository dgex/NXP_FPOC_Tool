/* MIMXRT1170-EVKB display test. Reuses the MCUXpresso LCDIFv2 board port. */
#include "app.h"
#include "fsl_lcdifv2.h"
#include "lcdifv2_support.h"
#include "fsl_debug_console.h"
#include "pattern.h"

#if USE_MIPI_PANEL != MIPI_PANEL_RK055MHD091 || DEMO_PANEL_WIDTH != 720 || DEMO_PANEL_HEIGHT != 1280
#error "The display card requires RK055MHD091"
#endif

static volatile uint32_t blanks;

void DEMO_LCDIFV2_IRQHandler(void)
{
    uint32_t flags = LCDIFV2_GetInterruptStatus(DEMO_LCDIFV2, DEMO_CORE_ID);
    LCDIFV2_ClearInterruptStatus(DEMO_LCDIFV2, DEMO_CORE_ID, flags);
    if (flags & kLCDIFV2_VerticalBlankingInterrupt) ++blanks;
    SDK_ISR_EXIT_BARRIER;
}

int main(void)
{
    const lcdifv2_display_config_t timing = {
        .panelWidth=DEMO_PANEL_WIDTH, .panelHeight=DEMO_PANEL_HEIGHT,
        .hsw=DEMO_HSW, .hfp=DEMO_HFP, .hbp=DEMO_HBP,
        .vsw=DEMO_VSW, .vfp=DEMO_VFP, .vbp=DEMO_VBP,
        .polarityFlags=DEMO_POL_FLAGS, .lineOrder=kLCDIFV2_LineOrderRGB
    };
    const lcdifv2_buffer_config_t format = {
        .strideBytes=sizeof(Row), .pixelFormat=kLCDIFV2_PixelFormatRGB565
    };
    BOARD_InitHardware();
    if (BOARD_InitDisplayInterface()!=kStatus_Success) {
        PRINTF("{\"check\":\"panel_init\",\"value\":0,\"unit\":\"flag\"}\r\n");
        for (;;) __WFI();
    }
    PRINTF("{\"check\":\"panel_init\",\"value\":1,\"unit\":\"flag\"}\r\n");
    Row *pages[2] = {(Row *)DEMO_FB0_ADDR, (Row *)DEMO_FB1_ADDR};
    test_card(pages[0],0,1);
    test_card(pages[1],0,1);
    LCDIFV2_Init(DEMO_LCDIFV2);
    LCDIFV2_SetDisplayConfig(DEMO_LCDIFV2,&timing);
    LCDIFV2_EnableDisplay(DEMO_LCDIFV2,true);
    LCDIFV2_SetLayerBufferConfig(DEMO_LCDIFV2,0,&format);
    LCDIFV2_SetLayerSize(DEMO_LCDIFV2,0,DEMO_PANEL_WIDTH,DEMO_PANEL_HEIGHT);
    LCDIFV2_SetLayerOffset(DEMO_LCDIFV2,0,0,0);
    LCDIFV2_SetLayerBufferAddr(DEMO_LCDIFV2,0,(uint32_t)pages[0]);
    LCDIFV2_EnableLayer(DEMO_LCDIFV2,0,true);
    LCDIFV2_TriggerLayerShadowLoad(DEMO_LCDIFV2,0);
    NVIC_EnableIRQ(DEMO_LCDIFV2_IRQn);
    LCDIFV2_EnableInterrupts(DEMO_LCDIFV2, DEMO_CORE_ID, kLCDIFV2_VerticalBlankingInterrupt);
    unsigned next=1;
    uint32_t reported=0;
    for (;;) {
        uint32_t before=blanks;
        while (blanks==before) __WFI();
        uint32_t count=blanks;
        test_card(pages[next],count,0);
        __DSB();
        LCDIFV2_SetLayerBufferAddr(DEMO_LCDIFV2,0,(uint32_t)pages[next]);
        LCDIFV2_TriggerLayerShadowLoad(DEMO_LCDIFV2,0);
        next ^= 1u;
        if (count-reported>=120u) {
            PRINTF("{\"check\":\"vblank\",\"value\":%u,\"unit\":\"events\"}\r\n",(unsigned)count);
            reported=count;
        }
    }
}
