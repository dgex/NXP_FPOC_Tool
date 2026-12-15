"""Import only the simple single-source pattern used by many SDK driver examples."""

import re
import shutil
from pathlib import Path

import yaml

from .catalog import LOADER, inside, metadata


def supported(sdk, target):
    path = inside(sdk, f"examples/{target.seed}/example.yml")
    board, _, core = target.board.partition("@")
    board_meta = inside(
        sdk, f"examples/_boards/{board}/" + (core + "/" if core else "") + "example.yml"
    )
    defaults = []
    if board_meta.is_file():
        defaults = (yaml.load(board_meta.read_bytes(), Loader=LOADER) or {}).get(
            "board.toolchains", []
        ) or []
    for _, _, boards in metadata(path):
        if target.board not in boards:
            continue
        flags = boards[target.board] or []
        configs = set()
        for rules in (defaults, flags):
            configs.update(r.split("@", 1)[1] for r in rules if r.startswith("+armgcc@"))
            configs.difference_update(r.split("@", 1)[1] for r in rules if r.startswith("-armgcc@"))
        if (not defaults or target.config in configs) and "-armgcc@" + target.config not in flags:
            return
    raise ValueError(
        f"Check board, core and config for {target.seed}: {target.board} {target.config}"
    )


def example_source(sdk, target):
    """The SDK example folder, its CMake text, the source match and the single C source."""
    ex = inside(sdk, "examples/" + target.seed)
    cmake = inside(ex, "CMakeLists.txt").read_text("utf8")
    pattern = (
        r"mcux_add_source\(\s*BASE_PATH\s+\$\{SdkRootDirPath\}\s+SOURCES\s+examples/"
        + re.escape(target.seed)
        + r"/([A-Za-z0-9_-]+\.c)\s*\)"
    )
    source = re.search(pattern, cmake)
    if not source or cmake.count("mcux_add_source(") != 1 or len(list(ex.glob("*.c"))) != 1:
        raise ValueError("Unsupported SDK layout. Use the default starter and adapt manually.")
    return ex, cmake, source, inside(ex, source[1])


def origins(target, sdk):
    """Project-relative C files of firmware/ROLE as seeded, mapped to their original bytes."""
    if target.seed == "demo_apps/hello_world":
        main = Path(__file__).with_name("starter") / "main.c"
        return {"main.c": main.read_text("utf8").replace("ROLE_ID", target.role).encode()}
    if target.profile:
        panel = Path(__file__).with_name("panel")
        return {name: (panel / name).read_bytes() for name in ("main.c", "pattern.h")}
    return {"main.c": example_source(sdk, target)[3].read_bytes()}


def seed(app, target, sdk):
    shutil.copytree(Path(__file__).with_name("starter"), app)
    main = app / "main.c"
    if target.profile and (
        target.board != "evkbmimxrt1170@cm7" or target.seed != "driver_examples/lcdifv2/rgb565"
    ):
        raise ValueError("The RK055MHD091 test card requires the EVKB M7 LCDIFv2 RGB565 seed")
    if target.seed == "demo_apps/hello_world":
        main.write_text(main.read_text("utf8").replace("ROLE_ID", target.role), "utf8")
        return
    supported(sdk, target)
    ex, cmake, source, src = example_source(sdk, target)
    if "SPDX-License-Identifier: BSD-3-Clause" not in src.read_text("utf8").split("*/", 1)[0]:
        raise ValueError("Check source license before manual adaptation")
    shutil.copyfile(src, main)
    shutil.copyfile(inside(sdk, "COPYING-BSD-3"), app / "SDK-LICENSE.txt")
    for filename in ("Kconfig", "prj.conf"):
        file = inside(ex, filename)
        if file.is_file():
            shutil.copyfile(file, app / filename)
    cmake = (
        cmake[: source.start()]
        + "mcux_add_source(BASE_PATH ${CMAKE_CURRENT_LIST_DIR} SOURCES main.c)"
        + cmake[source.end() :]
    )
    (app / "CMakeLists.txt").write_text(cmake, "utf8")
    if target.profile:
        panel = Path(__file__).with_name("panel")
        for name in ("main.c", "pattern.h"):
            shutil.copyfile(panel / name, app / name)
