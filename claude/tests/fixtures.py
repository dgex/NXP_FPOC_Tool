"""Synthetic test fixtures: a tiny classic-layout SDK for 'frdmmcxn947' and a trimmed
pin database. Shapes match the real files; contents are reduced test data, not a
reference for real designs."""

import json
from pathlib import Path

PIN_MUX_BOARD = """/*
 * TEXT BELOW IS USED AS SETTING FOR TOOLS *************************************
!!GlobalInfo
product: Pins v15.0
processor: MCXN947
package_id: MCXN947VDFT
mcu_data: ksdk2_0
 * BE CAREFUL MODIFYING THIS COMMENT - IT IS YAML SETTINGS FOR TOOLS ***********
 */
/*
 * TEXT BELOW IS USED AS SETTING FOR TOOLS *************************************
BOARD_InitDEBUG_UARTPins:
- options: {callFromInitBoot: 'true', coreID: cm33_core0, enableClock: 'true'}
- pin_list:
  - {pin_num: A1, peripheral: LP_FLEXCOMM4, signal: LPFLEXCOMM_P0, pin_signal: PIO1_8/WUU0_IN10/FC4_P0/CT_INP8, input_buffer: enable}
  - {pin_num: B1, peripheral: LP_FLEXCOMM4, signal: LPFLEXCOMM_P1, pin_signal: PIO1_9/FC4_P1/CT_INP9, input_buffer: enable}
 * BE CAREFUL MODIFYING THIS COMMENT - IT IS YAML SETTINGS FOR TOOLS ***********
 */
/*
 * TEXT BELOW IS USED AS SETTING FOR TOOLS *************************************
BOARD_InitLEDsPins:
- options: {callFromInitBoot: 'true', coreID: cm33_core0, enableClock: 'true'}
- pin_list:
  - {pin_num: B12, peripheral: GPIO0, signal: 'GPIO, 10', pin_signal: PIO0_10/FC6_P6/CT_INP10/ADC0_B10, identifier: LED_RED, direction: OUTPUT, gpio_init_state: 'true',
    slew_rate: fast, open_drain: disable, drive_strength: low, pull_select: down, pull_enable: disable, input_buffer: enable}
 * BE CAREFUL MODIFYING THIS COMMENT - IT IS YAML SETTINGS FOR TOOLS ***********
 */
void BOARD_InitDEBUG_UARTPins(void) { }
"""

PIN_MUX_I2C = PIN_MUX_BOARD.replace("BOARD_InitLEDsPins", "BOARD_InitI2CPins").replace(
    "- {pin_num: B12, peripheral: GPIO0, signal: 'GPIO, 10', pin_signal: PIO0_10/FC6_P6/CT_INP10/ADC0_B10, identifier: LED_RED, direction: OUTPUT, gpio_init_state: 'true',\n    slew_rate: fast, open_drain: disable, drive_strength: low, pull_select: down, pull_enable: disable, input_buffer: enable}",
    "- {pin_num: P1, peripheral: LP_FLEXCOMM2, signal: LPFLEXCOMM_P0, pin_signal: PIO4_0/FC2_P0, input_buffer: enable}\n  - {pin_num: P2, peripheral: LP_FLEXCOMM2, signal: LPFLEXCOMM_P1, pin_signal: PIO4_1/FC2_P1, input_buffer: enable}")

BOARD_H = """#define BOARD_NAME "FRDM-MCXN947"
#define BOARD_DEBUG_UART_TYPE     kSerialPort_Uart
#define BOARD_DEBUG_UART_BASEADDR (uint32_t) LPUART4
#define BOARD_DEBUG_UART_INSTANCE 4U
#define BOARD_DEBUG_UART_BAUDRATE 115200U
#define BOARD_LED_RED_GPIO     GPIO0
#define BOARD_LED_RED_GPIO_PIN 10U
"""

CMAKE = """cmake_minimum_required(VERSION 3.10.0)
project(%s)
set(ProjDirPath ${CMAKE_CURRENT_SOURCE_DIR})
set(SdkRootDirPath ${ProjDirPath}/../../../../..)
include(${ProjDirPath}/flags.cmake)
add_executable(${MCUX_SDK_PROJECT_NAME}
"${ProjDirPath}/../%s.c"
"${ProjDirPath}/../pin_mux.c"
"${ProjDirPath}/../../../../../devices/MCXN947/drivers/fsl_lpuart.c"
)
"""

BUILD_SH = """#!/bin/sh
cmake -DCMAKE_TOOLCHAIN_FILE="../../../../../tools/cmake_toolchain_files/armgcc.cmake" -G "Unix Makefiles" -DCMAKE_BUILD_TYPE=debug .
make -j 2>&1 | tee build_log.txt
"""

STARTUP = """    .long   Reset_Handler
    .long   LP_FLEXCOMM2_IRQHandler
    .long   LP_FLEXCOMM4_IRQHandler
    .long   ADC0_IRQHandler
"""


def _w(p, text):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def make_sdk(root):
    root = Path(root)
    _w(root / "SDK_2_16_000_FRDM-MCXN947_manifest_v3_14.xml", '<manifest><ksdk id="SDK_2.x_FRDM-MCXN947" name="SDK_2.x" version="2.16.000"/></manifest>')
    b = root / "boards" / "frdmmcxn947"
    _w(b / "project_template" / "board.h", BOARD_H)
    _w(b / "project_template" / "pin_mux.c", PIN_MUX_BOARD)
    ex = [("demo_apps/hello_world", "hello_world", ["fsl_debug_console", "fsl_lpuart"], PIN_MUX_BOARD,
           "Overview\n========\nThe Hello World demo prints the Hello World string to the terminal using the SDK UART drivers."),
          ("driver_examples/lpi2c/polling_b2b/master", "lpi2c_polling_b2b_master", ["fsl_lpi2c", "fsl_debug_console"], PIN_MUX_I2C,
           "Overview\n========\nThe lpi2c_polling_b2b_master example shows how to use lpi2c driver as master to do board to board transfer with polling."),
          ("driver_examples/lpadc/polling", "lpadc_polling", ["fsl_lpadc", "fsl_debug_console"], PIN_MUX_BOARD,
           "Overview\n========\nThe lpadc polling example shows the simplest way to use lpadc driver.")]
    for rel, name, incs, pm, readme in ex:
        d = b / rel
        _w(d / ("%s.c" % name), "".join('#include "%s.h"\n' % i for i in incs) + "int main(void) { return 0; }\n")
        _w(d / "pin_mux.c", pm)
        _w(d / "board.h", BOARD_H)
        _w(d / "readme.md", readme)
        _w(d / "armgcc" / "CMakeLists.txt", CMAKE % (name, name))
        _w(d / "armgcc" / "flags.cmake", "set(CMAKE_C_FLAGS_DEBUG \"-O0\")\n")
        _w(d / "armgcc" / "build_debug.sh", BUILD_SH)
    dev = root / "devices" / "MCXN947"
    for drv in ("fsl_common", "fsl_lpuart", "fsl_lpi2c", "fsl_lpadc", "fsl_port", "fsl_gpio"):
        _w(dev / "drivers" / ("%s.h" % drv), "/* stub */\n")
    _w(dev / "gcc" / "startup_MCXN947_cm33_core0.S", STARTUP)
    _w(dev / "gcc" / "MCXN947_cm33_core0_flash.ld", "/* ld */\n")
    return root


def make_pindb(root):
    pins = [
        ("A17", "PIO0_0/SWDIO", {"GPIO0": "GPIO, 0", "SWD": "SWDIO"}),
        ("A16", "PIO0_1/SWCLK", {"GPIO0": "GPIO, 1", "SWD": "SWCLK"}),
        ("B12", "PIO0_10/FC6_P6/ADC0_B10", {"GPIO0": "GPIO, 10", "ADC0": "B, 10"}),
        ("A1", "PIO1_8/FC4_P0", {"GPIO1": "GPIO, 8", "LP_FLEXCOMM2": "TRG", "LP_FLEXCOMM4": "LPFLEXCOMM_P0", "SWD": "TRACEDATA, 0"}),
        ("B1", "PIO1_9/FC4_P1", {"GPIO1": "GPIO, 9", "LP_FLEXCOMM4": "LPFLEXCOMM_P1"}),
        ("C3", "PIO1_10/FC4_P2/CAN0_TXD", {"GPIO1": "GPIO, 10", "CAN0": "TX"}),
        ("P1", "PIO4_0/FC2_P0", {"GPIO4": "GPIO, 0", "LP_FLEXCOMM2": "LPFLEXCOMM_P0"}),
        ("P2", "PIO4_1/FC2_P1", {"GPIO4": "GPIO, 1", "LP_FLEXCOMM2": "LPFLEXCOMM_P1"}),
        ("T1", "PIO4_2/FC2_P2/ADC0_A4", {"GPIO4": "GPIO, 2", "LP_FLEXCOMM2": "LPFLEXCOMM_P2", "ADC0": "A, 4"}),
        ("T6", "PIO4_12/FC2_P0/CAN0_RXD", {"GPIO4": "GPIO, 12", "LP_FLEXCOMM2": "LPFLEXCOMM_P0", "CAN0": "RX"}),
        ("K1", "VDD_P2", {"SUPPLY": "VDD_P2"}),
        ("N5", "PIO2_10/FLEXIO0_D16", {"GPIO2": "GPIO, 10", "FLEXIO0": "D, 16"}),
    ]
    d = Path(root)
    d.mkdir(parents=True, exist_ok=True)
    (d / "MCXN947VDFT.json").write_text(json.dumps([{"pin_num": n, "pin_signal": s, "peripherals": p} for n, s, p in pins]), encoding="utf-8")
    return d
