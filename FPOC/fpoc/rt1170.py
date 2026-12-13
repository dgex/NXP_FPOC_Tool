"""Optional, operator-run pyOCD adapter limited to the validated RT1170 EVKB display profile."""

import argparse
import io
import os
import subprocess
import tempfile
import time
from pathlib import Path
from uuid import uuid4

from .board import sdk_version
from .build import current_build
from .catalog import inside
from .environment import load_paths
from .project import digest, project
from .sdk import project_sdk

BASE = 0x30000000
OFFSET = 0x400
SECTOR = 4096
CAPACITY = 64 * 1024 * 1024


def check_image(data):
    if not (
        8192 < len(data) < 256 * 1024
        and data[:4] == b"FCFB"
        and int.from_bytes(data[0x50:0x54], "little") == CAPACITY
        and data[0xC00:0xC04] == bytes.fromhex("d1002041")
        and int.from_bytes(data[0xC14:0xC18], "little") == BASE + 4096
    ):
        raise ValueError("Unexpected image size, FlexSPI configuration or vector table")


def read(target, addr, length):
    # Limit each read to avoid WAIT responses on long MCU-Link transfers.
    return b"".join(
        bytes(target.read_memory_block8(addr + i, min(128, length - i)))
        for i in range(0, length, 128)
    )


def open_session(uid, sdk):
    from pyocd.core.helpers import ConnectHelper
    from pyocd.core.memory_map import FlashRegion, MemoryMap, RamRegion
    from pyocd.coresight.coresight_target import CoreSightTarget
    from pyocd.coresight.cortex_m import CortexM
    from pyocd.target import TARGET
    from pyocd.target.pack.flash_algo import PackFlashAlgo

    flm = inside(sdk, "devices/RT/RT1170/MIMXRT1176/arm/MIMXRT117x_64MB_QuadSPI_4KB_SEC.FLM")
    ram = RamRegion(start=0x20200000, length=0x20000)
    pack = PackFlashAlgo(str(flm))
    algo = pack.get_pyocd_flash_algo(256, ram)

    class Evkb(CoreSightTarget):
        def __init__(self, session):
            flash = FlashRegion(
                name="flexspi",
                start=BASE,
                length=CAPACITY,
                blocksize=SECTOR,
                page_size=256,
                algo=algo,
                is_boot_memory=True,
            )
            super().__init__(session, MemoryMap(ram, flash))

        def create_init_sequence(self):
            seq = super().create_init_sequence()
            seq.wrap_task(
                "discovery",
                lambda sub: (
                    sub.replace_task("find_aps", self.only_m7)
                    .replace_task("find_components", lambda: None)
                    .replace_task("create_cores", self.m7_core)
                    .replace_task("create_components", lambda: None)
                ),
            )
            return seq

        def m7_core(self):
            # Only the known M7 AP is needed. The ROM table can be clock gated.
            ap = self.aps[0]
            m7 = CortexM(self.session, ap, self.memory_map, 0)
            ap.core = m7
            m7.init()
            self.add_core(m7)

        def only_m7(self):
            self.dp.valid_aps = [0]

    TARGET["evkb1170"] = Evkb
    session = ConnectHelper.session_with_chosen_probe(
        unique_id=uid,
        blocking=False,
        target_override="evkb1170",
        frequency=1000000,
        options={
            "auto_unlock": False,
            "connect_mode": "attach",
            "cache.enable_memory": False,
            "reset_type": "hardware",
            "no_config": True,
        },
    )
    if session is None or session.probe.unique_id != uid:
        raise ValueError("Expected exact MCU-Link serial. Check probe permissions")
    return session


def run(name, probe, replace):
    root, b = project(name)
    sdk = project_sdk(root)
    t = b.targets[0]
    if (
        len(b.targets) != 1
        or b.gaps()
        or t.board != "evkbmimxrt1170@cm7"
        or t.profile != "rk055mhd091"
        or t.config != "flexspi_nor_sdram_debug"
        or b.sdk != "26.09.00"
        or sdk_version(sdk) != b.sdk
    ):
        raise ValueError("Expected reviewed EVKB M7 display profile with SDK 26.09.00")
    build = current_build(root, b)
    with tempfile.TemporaryDirectory() as tmp:
        image = Path(tmp) / "image.bin"
        subprocess.run(
            [
                "arm-none-eabi-objcopy",
                "-O",
                "binary",
                str(root / "build" / (t.role + ".elf")),
                str(image),
            ],
            check=True,
        )
        data = image.read_bytes()
    check_image(data)
    with open_session(probe, sdk) as session:
        target = session.target
        # A sleeping M7 can return stale AP data. Confirm identity while awake.
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            if target.read32(0xE000ED00) == 0x411FC272 and target.read32(0x40C84800) == 0x1170B0:
                target.halt()
                time.sleep(0.01)
                if (
                    target.is_halted()
                    and target.read32(0xE000ED00) == 0x411FC272
                    and target.read32(0x40C84800) == 0x1170B0
                ):
                    break
        else:
            raise ValueError("Could not confirm awake RT1170 B M7. No flash operation attempted.")
        if replace:
            from pyocd.flash.file_programmer import FileProgrammer

            span = ((OFFSET + len(data) + SECTOR - 1) // SECTOR) * SECTOR
            target.halt()
            old = read(target, BASE, span)
            if (
                len(old) != span
                or old[OFFSET : OFFSET + 4] != b"FCFB"
                or int.from_bytes(old[0x450:0x454], "little") != CAPACITY
            ):
                raise ValueError("Existing image is not configured for the expected flash")
            backup = inside(root, f"build/previous-{uuid4().hex}.bin")
            with backup.open("xb") as stream:
                os.chmod(backup, 0o600)
                stream.write(old)
                stream.flush()
                os.fsync(stream.fileno())
            print("Saved affected sectors", backup, flush=True)
            if current_build(root, b) != build or backup.read_bytes() != old:
                raise ValueError("Build changed or backup verification failed")
            inside(root, "evidence/latest.json").unlink(missing_ok=True)
            FileProgrammer(
                session,
                chip_erase="sector",
                smart_flash=False,
                keep_unwritten=True,
                trust_crc=False,
            ).program(io.BytesIO(data), file_format="bin", base_address=BASE + OFFSET)
        target.halt()
        try:
            actual = read(target, BASE + OFFSET, len(data))
        finally:
            if not replace:
                target.resume()
        if actual != data:
            raise ValueError("Flash readback differs from local binary")
        print("Verified", len(data), "bytes, SHA-256", digest(data))
    if replace:
        print("Start serial capture and press the physical RESET button once.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name")
    parser.add_argument("--probe", required=True, help="Exact serial from pyocd list")
    parser.add_argument(
        "--replace",
        action="store_true",
        help="Overwrite the current application. Default is readback comparison with a brief core halt.",
    )
    args = parser.parse_args()
    load_paths()
    run(args.name, args.probe, args.replace)
