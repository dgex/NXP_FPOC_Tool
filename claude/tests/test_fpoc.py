"""End-to-end tests of fpoc.py on a synthetic SDK. Run:  python -m unittest tests/test_fpoc.py -v
Optional: FPOC_TEST_REAL_PINDB=<Board Migrator devices dir> also runs the checks on real pin data."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
FPOC = HERE.parent / "skills" / "fpoc" / "scripts" / "fpoc.py"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(FPOC.parent))
import fixtures  # noqa: E402
from fpoclib import pindb, pinmux_parse  # noqa: E402

GOOD_SIGNALS = [
    {"id": "console_rx", "function": "Console RX", "pin": "P1_8", "peripheral": "LP_FLEXCOMM4", "signal": "LPFLEXCOMM_P0", "direction": "in", "use": "board_default"},
    {"id": "console_tx", "function": "Console TX", "pin": "PIO1_9", "peripheral": "LP_FLEXCOMM4", "signal": "LPFLEXCOMM_P1", "direction": "out", "use": "board_default"},
    {"id": "i2c_sda", "function": "I2C SDA sensor", "pin": "P4_0", "peripheral": "LP_FLEXCOMM2", "signal": "LPFLEXCOMM_P0", "direction": "bidir", "pullup": "4.7k on sensor module", "ext_voltage_v": 3.3},
    {"id": "i2c_scl", "function": "I2C SCL sensor", "pin": "P4_1", "peripheral": "LP_FLEXCOMM2", "signal": "LPFLEXCOMM_P1", "direction": "out", "pullup": "4.7k on sensor module", "ext_voltage_v": 3.3},
]


def run(ws, *args, ok=(0,)):
    env = dict(os.environ, FPOC_WORKSPACE=str(ws), FPOC_PINDB_DIR=str(ws.parent / "pindb"))
    r = subprocess.run([sys.executable, "-I", str(FPOC)] + list(args), cwd=str(ws), env=env,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    if r.returncode not in ok:
        raise AssertionError("fpoc %s -> rc %d\n%s" % (" ".join(args), r.returncode, r.stdout))
    return r.stdout


class FpocFlow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="fpoc_test_"))
        cls.sdk = fixtures.make_sdk(cls.tmp / "sdk")
        fixtures.make_pindb(cls.tmp / "pindb")
        cls.ws = cls.tmp / "ws"
        cls.ws.mkdir()
        run(cls.ws, "init", "--name", "acme_i2c_demo")
        brief = json.loads((cls.ws / "brief.json").read_text())
        brief.update({"customer_alias": "ACME-sensor", "use_case": "Read an I2C temperature sensor and print it",
                      "board": "FRDM-MCXN947", "soc": "MCXN947VDFT", "sdk_path": str(cls.sdk),
                      "features": [{"name": "I2C sensor read every 1 s", "priority": "must"}],
                      "demo_acceptance": [{"text": "console prints T=", "console_regex": "T=", "status": "open"}],
                      "scrub_terms": ["Project Falcon"]})
        (cls.ws / "brief.json").write_text(json.dumps(brief, indent=2))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(str(cls.tmp), ignore_errors=True)

    def plan(self, signals, waivers=None, io=3.3):
        (self.ws / "hw_plan.json").write_text(json.dumps({"board": "FRDM-MCXN947", "soc": "MCXN947VDFT", "io_voltage_v": io,
                                                           "signals": signals, "waivers": waivers or []}, indent=2))

    def test_01_index_and_find(self):
        out = run(self.ws, "sdk", "index")
        self.assertIn("FLAVOR=classic", out)
        self.assertIn("VERSION=2.16.000", out)
        self.assertIn("EXAMPLES=3", out)
        out = run(self.ws, "sdk", "find", "lpi2c master")
        first = [l for l in out.splitlines() if l[:2].strip().isdigit()][0]
        self.assertIn("lpi2c_polling_b2b_master", first)
        out = run(self.ws, "sdk", "proven", "PIO4_0")
        self.assertIn("LP_FLEXCOMM2", out)
        out = run(self.ws, "sdk", "drivers", "lpadc")
        self.assertIn("fsl_lpadc", out)

    def test_02_board_profile(self):
        out = run(self.ws, "board", "extract")
        self.assertIn("PROCESSOR=MCXN947", out)
        prof = json.loads((self.ws / "fpoc" / "board_profile.json").read_text())
        cats = {(r["pin"], r["category"], r["severity"]) for r in prof["reserved"]}
        self.assertIn(("PIO1_8", "debug_console", "ERROR"), cats)
        self.assertIn(("PIO0_10", "led", "WARN"), cats)       # wrapped YAML line parsed
        self.assertEqual(prof["defines"]["BOARD_DEBUG_UART_INSTANCE"], "4U")

    def test_03_hw_check_good_then_gate(self):
        self.plan(GOOD_SIGNALS)
        out = run(self.ws, "hw", "check")
        self.assertIn("HW_CHECK=pass", out, out)
        self.assertIn("HEADER_MAP_MISSING", out)
        run(self.ws, "approve", "hw", "--answer", "FAE: approved, wiring as in report")
        out = run(self.ws, "status")
        self.assertIn("HW_GATE=approved", out)
        report = (self.ws / "fpoc" / "hw_report.md").read_text()
        self.assertIn("PROVEN_IN_SDK", report)
        self.assertIn("REUSES_BOARD_FUNCTION", report)

    def test_04_hw_check_catches_mistakes(self):
        bad = [
            {"id": "sda_on_swd", "function": "I2C SDA", "pin": "P0_0", "peripheral": "GPIO0", "signal": "GPIO", "direction": "bidir", "pullup": "external"},
            {"id": "wrong_fc", "function": "SPI SCK", "pin": "P1_8", "peripheral": "LP_FLEXCOMM2", "signal": "LPFLEXCOMM_P1", "direction": "out", "mode": "spi"},
            {"id": "dup", "function": "LED", "pin": "PIO1_8", "peripheral": "GPIO1", "signal": "GPIO", "direction": "out"},
            {"id": "five_volt", "function": "Sensor INT", "pin": "P0_10", "peripheral": "GPIO0", "signal": "GPIO", "direction": "in", "ext_voltage_v": 5.0},
            {"id": "can_tx", "function": "CAN TX", "pin": "P1_10", "peripheral": "CAN0", "signal": "TX", "direction": "out"},
            {"id": "adc", "function": "Pot", "pin": "P4_2", "peripheral": "ADC0", "signal": "A, 4", "direction": "analog", "max_input_v": 5},
            {"id": "flexio_d1", "function": "FlexIO D1", "pin": "P2_10", "peripheral": "FLEXIO0", "signal": "D1", "direction": "out"},
            {"id": "supply", "function": "oops", "pin": "VDD_P2", "peripheral": "GPIO2", "direction": "out"},
            {"id": "i2c_x", "function": "I2C on FC2", "pin": "P4_12", "peripheral": "LP_FLEXCOMM2", "signal": "LPFLEXCOMM_P0", "direction": "bidir", "mode": "i2c", "pullup": "internal"},
            {"id": "sda_twice", "function": "I2C SDA again", "pin": "P4_0", "peripheral": "LP_FLEXCOMM2", "signal": "LPFLEXCOMM_P0", "direction": "bidir", "mode": "i2c", "pullup": "external 4.7k"},
            {"id": "ghost", "function": "?", "pin": "P9_99", "peripheral": "GPIO9", "direction": "out"},
        ]
        self.plan(bad)
        out = run(self.ws, "hw", "check", "--max", "60", ok=(1,))
        for code in ("RESERVED_DEBUG", "SIGNAL_MISMATCH", "DUPLICATE_PIN", "RESERVED_DEBUG_CONSOLE", "RESERVED_LED",
                     "LEVEL_MISMATCH", "CAN_NO_TRANSCEIVER", "ADC_OVERVOLTAGE", "PIN_IS_SUPPLY", "PIN_UNKNOWN",
                     "FLEXCOMM_MODE_CONFLICT", "I2C_INTERNAL_PULLUP", "DUPLICATE_SIGNAL"):
            self.assertIn(code, out, code)
        self.assertIn("SIGNAL_MISMATCH] [flexio_d1]", out)       # D1 must not match 'D, 16'
        self.assertIn("PIO4_1", out.split("[wrong_fc]")[1].splitlines()[0])  # alternative pins offered
        out = run(self.ws, "approve", "hw", "--answer", "yes", ok=(1,))
        self.assertIn("hw check has not passed", out)

    def test_05_waiver_and_stale_gate(self):
        sig = GOOD_SIGNALS + [{"id": "swd_as_gpio", "function": "spare GPIO", "pin": "P0_1", "peripheral": "GPIO0", "signal": "GPIO", "direction": "out"}]
        self.plan(sig, waivers=[{"code": "RESERVED_DEBUG", "pin": "P0_1", "reason": "debug via ISP only in this demo"}])
        out = run(self.ws, "hw", "check")
        self.assertIn("HW_CHECK=pass", out)
        self.assertIn("WAIVED", (self.ws / "fpoc" / "hw_report.md").read_text())
        out = run(self.ws, "status")
        self.assertIn("HW_GATE=stale", out)
        self.plan(GOOD_SIGNALS)
        run(self.ws, "hw", "check")
        run(self.ws, "approve", "hw", "--answer", "approved again")

    def test_06_scaffold_build_lint(self):
        out = run(self.ws, "scaffold", "--example", "hello_world", "--name", "acme_i2c_demo")
        self.assertIn("SCAFFOLD=ok", out)
        proj = self.ws / "project" / "acme_i2c_demo"
        cm = (proj / "armgcc" / "CMakeLists.txt").read_text()
        self.assertIn(self.sdk.resolve().as_posix() + "/devices/MCXN947/drivers/fsl_lpuart.c", cm)
        self.assertIn("${ProjDirPath}/../hello_world.c", cm)          # in-example path kept
        self.assertIn(self.sdk.resolve().as_posix() + "/tools/cmake_toolchain_files/armgcc.cmake", (proj / "armgcc" / "build_debug.sh").read_text())
        fake_fail = ("echo 'src/app.c:12:5: error: implicit declaration of function LPI2C_MasterInitt'; "
                     "echo 'arm-none-eabi/bin/ld: app.o: undefined reference to `LPI2C_MasterStart'\"'\"''; "
                     "echo 'src/app.c:40:1: warning: unused variable x'; exit 1")
        out = run(self.ws, "build", "--cmd", fake_fail, ok=(1,))
        self.assertIn("BUILD=fail", out)
        self.assertIn("ERRORS=2", out)
        self.assertIn("HINT driver source not in the build", out)
        fake_ok = ("mkdir -p armgcc/debug && touch armgcc/debug/app.elf && "
                   "printf 'Memory region         Used Size  Region Size  %%age Used\\n   m_text:   12344 B   2 MB   0.59%%\\n'")
        out = run(self.ws, "build", "--cmd", fake_ok)
        self.assertIn("BUILD=pass", out)
        self.assertIn("MEM m_text", out)
        self.assertIn("app.elf", out)
        (proj / "app_i2c.c").write_text(
            '#include "fsl_lpi2c.h"\n#define DEMO_I2C LPI2C2\n#define DEMO_IRQHandler LP_FLEXCOMM2_IRQHandler\n'
            'void LPFLEXCOMM4_IRQHandler(void) { }\nvoid DEMO_IRQHandler(void) { flag = 1; }\n'
            'void init(void) { LPI2C_MasterInit(DEMO_I2C, &cfg, 12000000U); PRINTF("T=%.1f\\n", t); }\n'
            'void later(void) {\n}\n')
        out = run(self.ws, "lint", ok=(1,))
        for code in ("L01_IRQ_HANDLER_NOT_IN_VECTOR", "L02_IRQ_NOT_ENABLED", "L03_CLOCK_ATTACH_MISSING",
                     "L04_RESET_RELEASE_MISSING", "L07_DEBUG_CONSOLE_FLOAT", "L06_STUB_LEFT"):
            self.assertIn(code, out, code)
        self.assertNotIn("LP_FLEXCOMM2_IRQHandler (", out.split("L01")[1].splitlines()[0])  # macro resolved, real vector OK
        (proj / "app_i2c.c").unlink()

    def test_07_verify_pinmux(self):
        pm = self.ws / "pin_mux_test.c"
        pm.write_text(fixtures.PIN_MUX_I2C.replace("PIO4_1/FC2_P1, input_buffer: enable", "PIO4_1/FC2_P1, input_buffer: disable"))
        self.plan(GOOD_SIGNALS[:3] + [dict(GOOD_SIGNALS[3], direction="bidir")])
        out = run(self.ws, "hw", "verify-pinmux", "--pin-mux", str(pm), ok=(1,))
        self.assertIn("INPUT_BUFFER_DISABLED", out)
        self.plan(GOOD_SIGNALS)
        run(self.ws, "hw", "check")
        run(self.ws, "approve", "hw", "--answer", "approved")

    def test_08_fault_decode(self):
        out = run(self.ws, "fault", "--cfsr", "0x00008200", "--hfsr", "0x40000000", "--bfar", "0x400B4000")
        self.assertIn("CFSR.PRECISERR", out)
        self.assertIn("HFSR.FORCED", out)
        self.assertIn("PERIPHERAL space", out)
        out = run(self.ws, "fault", "--cfsr", "0x00020000")
        self.assertIn("INVSTATE", out)

    def test_09_deliver(self):
        proj = self.ws / "project" / "acme_i2c_demo"
        (proj / "notes.txt").write_text("for Project Falcon\n")
        out = run(self.ws, "deliver", ok=(1,))
        self.assertIn("D02_SCRUB_TERM", out)
        (proj / "notes.txt").unlink()
        out = run(self.ws, "deliver", "--version", "v2")
        self.assertIn("DELIVER=pass", out, out)
        pkg = self.ws / "deliver" / "acme_i2c_demo_fpoc_v2"
        readme = (pkg / "README.md").read_text()
        self.assertIn("| i2c_sda |", readme)
        self.assertIn("not production software", readme)
        cm = (pkg / "firmware" / "armgcc" / "CMakeLists.txt").read_text()
        self.assertNotIn(str(self.sdk.resolve()), cm)
        self.assertIn("$ENV{SdkRootDirPath}", cm)
        self.assertTrue((self.ws / "deliver" / "acme_i2c_demo_fpoc_v2.zip").is_file())
        self.assertTrue((pkg / "binaries" / "app.elf").is_file())


class OtherLayouts(unittest.TestCase):
    def test_rt_iomuxc_pindb(self):
        tmp = Path(tempfile.mkdtemp(prefix="fpoc_rt_"))
        try:
            h = tmp / "devices" / "MIMXRT1062" / "drivers" / "fsl_iomuxc.h"
            h.parent.mkdir(parents=True)
            h.write_text("#define IOMUXC_GPIO_AD_B0_06_JTAG_TMS 0x401F80D4U, 0x0U, 0, 0, 0x401F82C4U\n"
                         "#define IOMUXC_GPIO_AD_B0_06_GPIO1_IO06 0x401F80D4U, 0x5U, 0, 0, 0x401F82C4U\n"
                         "#define IOMUXC_GPIO_AD_B0_12_LPUART1_TX 0x401F80ECU, 0x2U, 0, 0, 0x401F82DCU\n")
            db, note = pindb.load("MIMXRT1062DVL6B", sdk=str(tmp), explicit=str(tmp / "none"), workspace=str(tmp))
            self.assertEqual(db.coverage, "full")
            self.assertTrue(db.signal_on_pin(db.find("GPIO_AD_B0_12"), "LPUART1", "TX")[0])
            self.assertIn(("debug", "ERROR"), [(r[0], r[1]) for r in db.special_roles(db.find("GPIO_AD_B0_06"))])
        finally:
            shutil.rmtree(str(tmp), ignore_errors=True)

    def test_west_layout_index_and_scaffold(self):
        tmp = Path(tempfile.mkdtemp(prefix="fpoc_west_"))
        try:
            base = tmp / "mcuxsdk"
            g = base / "examples" / "demo_apps" / "hello_world"
            b = base / "examples" / "_boards" / "frdmmcxa153" / "demo_apps" / "hello_world"
            for d in (g, b):
                d.mkdir(parents=True)
            (g / "hello_world.c").write_text('#include "fsl_debug_console.h"\nint main(void){return 0;}\n')
            (g / "readme.md").write_text("# hello_world\n## Overview\nThe Hello World demo prints a string.\n")
            (g / "CMakeLists.txt").write_text("project(hello_world LANGUAGES C)\n")
            (b / "pin_mux.c").write_text(fixtures.PIN_MUX_BOARD)
            (b / "hardware_init.c").write_text('#include "fsl_lpuart.h"\n')
            (base / "drivers" / "lpuart").mkdir(parents=True)
            (base / "drivers" / "lpuart" / "fsl_lpuart.h").write_text("")
            ws = tmp / "ws"
            ws.mkdir()
            run(ws, "init", "--name", "w")
            out = run(ws, "sdk", "index", "--sdk", str(tmp), "--board", "FRDM-MCXA153")
            self.assertIn("FLAVOR=mcuxsdk", out)
            self.assertIn("EXAMPLES=1", out)
            out = run(ws, "sdk", "find", "hello")
            self.assertIn("hello_world", out)
            out = run(ws, "sdk", "show", "hello_world")
            self.assertIn("fsl_lpuart", out)
            out = run(ws, "scaffold", "--example", "hello_world", "--board", "frdmmcxa153", "--force")
            self.assertIn("assisted", out)
            self.assertTrue((ws / "project" / "w" / "pin_mux.c").is_file())
            self.assertTrue((ws / "project" / "w" / "hello_world.c").is_file())
            self.assertIn("west build -b frdmmcxa153", run(ws, "config"))
        finally:
            shutil.rmtree(str(tmp), ignore_errors=True)


class Units(unittest.TestCase):
    def test_sig_match(self):
        self.assertTrue(pindb.sig_match("LP_FLEXCOMM4", "LPFLEXCOMM_P0", "P0"))
        self.assertTrue(pindb.sig_match("LPUART1", "TX", "LPUART1_TX"))
        self.assertTrue(pindb.sig_match("GPIO1", "GPIO, 8", "GPIO"))
        self.assertFalse(pindb.sig_match("FLEXIO0", "D, 16", "D1"))
        self.assertFalse(pindb.sig_match("LPUART3", "CTS_B", "TX"))

    def test_canon(self):
        self.assertEqual(pindb.canon("PIO1_08"), "P1_8")
        self.assertEqual(pindb.canon("gpio_ad_b0_12"), "GPIO_AD_B0_12")

    def test_rt_macro(self):
        self.assertEqual(pinmux_parse.split_rt_macro("GPIO_AD_B0_12_LPUART1_TX"), ("GPIO_AD_B0_12", "LPUART1", "TX"))
        self.assertEqual(pinmux_parse.split_rt_macro("GPIO_EMC_B1_41_FLEXSPI2_B_DATA07"), ("GPIO_EMC_B1_41", "FLEXSPI2", "B_DATA07"))

    @unittest.skipUnless(os.environ.get("FPOC_TEST_REAL_PINDB"), "real Board Migrator pin data not given")
    def test_real_pindb(self):
        db, note = pindb.load("MCXN947VDFT", explicit=os.environ["FPOC_TEST_REAL_PINDB"])
        self.assertEqual(db.coverage, "full")
        k = db.find("P0_0")
        self.assertIn("debug", [r[0] for r in db.special_roles(k)])
        self.assertTrue(db.signal_on_pin(db.find("P4_0"), "LP_FLEXCOMM2", "LPFLEXCOMM_P0")[0])
        rt, _ = pindb.load("MIMXRT1062DVL6B", explicit=os.environ["FPOC_TEST_REAL_PINDB"])
        self.assertTrue(rt.signal_on_pin(rt.find("GPIO_AD_B0_12"), "LPUART1", "TX")[0])


if __name__ == "__main__":
    unittest.main()
