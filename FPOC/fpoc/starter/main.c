#include "fsl_device_registers.h"
#include "fsl_debug_console.h"
#include "board.h"
#include "app.h"

/* Boot smoke test only. Keep the debug console separate from the link under test. */
int main(void)
{
    BOARD_InitHardware();
    PRINTF("{\"check\":\"boot_ROLE_ID\",\"value\":1,\"unit\":\"flag\"}\r\n");
    for (;;) {
        /* Add the smallest measurable customer feature here. */
    }
}
