"""Inspect local MCUXpresso board ports without running project code."""

import re
from pathlib import Path

from . import nxp
from .catalog import inside, sdk_root
from .seeds import supported


def sdk_version(sdk):
    version = (sdk / "MCUX_VERSION").read_text("utf8")
    parts = dict(re.findall(r"^(\w+)\s*=\s*(\d+)", version, re.MULTILINE))
    return ".".join(parts[k] for k in ("CURRENT_YEAR", "VERSION_MAJOR", "VERSION_MINOR"))


def resource_key(label, board):
    label = label.strip().upper()
    pad = re.fullmatch(r"(?:P|PIO|PORT)(\d+)[_.-](\d+)", label)
    if pad:
        return f"P{int(pad[1])}_{int(pad[2])}"
    if label.startswith("GPIO_"):
        return label
    # LP_FLEXCOMM aliases on this board share the same hardware instance.
    if board.split("@")[0] == "frdmmcxn947":
        instance = re.fullmatch(r"(?:FC|LP_?FLEXCOMM|LPUART|LPSPI|LPI2C)(\d+)", label)
        if instance:
            return "FC" + str(int(instance[1]))
    return re.sub(r"[\s_-]", "", label)


def conflicts(t):
    owners = {}
    for owner, resources in t.resources.items():
        for resource in resources:
            key = resource_key(resource, t.board)
            if key in owners and owners[key] != owner:
                yield f"{t.role}: {resource} claimed by {owners[key]} and {owner}"
            owners[key] = owner


def pin_settings(source):
    """Read literal PORT and IOMUXC settings. Comments are not executable evidence."""
    code = re.sub(r"/\*.*?\*/|//[^\n]*", lambda m: "\n" * m[0].count("\n"), source, flags=re.DOTALL)
    configs = {}
    for block in re.finditer(r"\bport_pin_config_t\s+(\w+)\s*=\s*\{([^{}]*)\}", code):
        mux = re.findall(r"\bkPORT_MuxAlt(\d+)\b", block[2])
        if len(mux) == 1:
            configs.setdefault(block[1], set()).add("ALT" + mux[0])
    for call in re.finditer(
        r"\bPORT_SetPin(Config|Mux)\s*\(\s*PORT(\d+)\s*,\s*(\d+)[Uu]?\s*,\s*&?\s*(\w+)\s*\)", code
    ):
        pad = f"P{int(call[2])}_{int(call[3])}"
        settings = (
            configs.get(call[4], set())
            if call[1] == "Config"
            else {call[4].replace("kPORT_MuxAlt", "ALT")}
        )
        for value in sorted(settings):
            yield pad, value, 1 + code.count("\n", 0, call.start())
    for call in re.finditer(
        r"\bIOMUXC_SetPinMux\s*\(\s*IOMUXC_(GPIO_(?:[A-Z][A-Z0-9]*_)*?\d+)_(\w+)\s*,", code
    ):
        yield call[1], call[2], 1 + code.count("\n", 0, call.start())


def port_file(sdk, t, filename):
    board, _, core = t.board.partition("@")
    folder = Path(t.seed)
    # Shared family ports such as RT1170 lcdifv2 use the parent directory.
    for base in (folder, folder.parent, Path()):
        for suffix in [core, ""] if core else [""]:
            rel = Path("examples/_boards") / board / base / suffix / filename
            path = inside(sdk, rel.as_posix())
            if path.is_file():
                return path
    return None


def inspect_target(sdk, t):
    supported(sdk, t)
    board = t.board.split("@")[0]
    header = inside(sdk, f"examples/_boards/{board}/board.h")
    info = {"role": t.role, "target": t.board, "config": t.config, "seed": t.seed}
    errors = list(conflicts(t))
    review = []
    if not inside(sdk, f"examples/{t.seed}/CMakeLists.txt").is_file():
        errors.append("Missing example sources in local SDK")
    if t.profile and (
        t.board != "evkbmimxrt1170@cm7" or t.seed != "driver_examples/lcdifv2/rgb565"
    ):
        errors.append("RK055MHD091 profile requires EVKB M7 LCDIFv2 RGB565 seed")
    if not header.is_file():
        errors.append(f"Missing board.h for {board}. Check local SDK components")
    else:
        h = header.read_text("utf8", errors="replace")
        name = re.search(r'^\s*#define\s+BOARD_NAME\s+"([^"]+)"', h, re.MULTILINE)
        info["board_name"] = name[1] if name else None
        consoles = sorted(
            set(
                re.findall(
                    r"^\s*#define\s+BOARD_DEBUG_UART_BASEADDR\s+[^\n]*?\b((?:LP)?U[S]?ART\d+)\b",
                    h,
                    re.MULTILINE,
                )
            )
        )
        if consoles:
            info["console_candidates"] = consoles
    app = port_file(sdk, t, "app.h")
    if app:
        defs = re.findall(
            r"^\s*#define[ \t]+(DEMO_\w+|EXAMPLE_\w+)[ \t]+((?:LP)?(?:UART|USART|SPI|I2C)\d+)\b",
            app.read_text("utf8", errors="replace"),
            re.MULTILINE,
        )
        if defs:
            info["app_source"] = app.relative_to(sdk).as_posix()
            info["instance_candidates"] = [f"{a}={v}" for a, v in defs[:5]]
    pins = port_file(sdk, t, "pin_mux.c")
    routes = {}
    if pins:
        info["pin_source"] = pins.relative_to(sdk).as_posix()
        source = pins.read_text("utf8", errors="replace")
        for field in ("processor", "package_id"):
            value = re.search(r"^" + field + r":\s*([\w-]+)", source, re.MULTILINE)
            if value:
                info[field] = value[1]
        for pad, mux, line in pin_settings(source):
            routes.setdefault(pad, {}).setdefault(mux, []).append(line)
        info["pin_count"] = len(routes)
        info["pin_sample"] = [
            f"{p}={v} L{ln[0]}" for p, vals in routes.items() for v, ln in vals.items()
        ][:8]
    if not routes:
        review.append("No recognized pin settings. Inspect the port manually")
    for field in ("board_name", "package_id"):
        expected = getattr(t, field)
        if expected and expected != info.get(field):
            errors.append(f"{field} expected {expected}, found {info.get(field) or 'unknown'}")
    claims = set()
    for pad, expected in t.seed_pins.items():
        key = resource_key(pad, t.board)
        if key in claims:
            errors.append(f"Duplicate pad assertion {pad}")
        claims.add(key)
        found = routes.get(key, {})
        if set(found) != {expected.upper()}:
            errors.append(
                f"{pad} expected {expected}, SDK has {', '.join(found) or 'no resolved setting'}"
            )
    planned = {resource_key(p, t.board) for group in t.resources.values() for p in group}
    for device in info.get("console_candidates", []):
        for owner, resources in t.resources.items():
            if owner.lower() not in ("vcom", "console", "debug", "debug console") and resource_key(
                device, t.board
            ) in {resource_key(r, t.board) for r in resources}:
                review.append(
                    f"{owner} overlaps a possible console instance {device}. Verify selected core and console"
                )
    for p in sorted(planned):
        if re.fullmatch(r"P\d+_\d+|GPIO_\w+", p) and p not in routes:
            review.append(f"{p} absent from parsed seed settings. Verify local mux")
    if board == "frdmmcxn947" and (planned | claims) & {"P1_16", "P1_17"}:
        review.append(
            "P1_16/P1_17 shared with U6 via R55/R56 on documented FRDM-MCXN947. Check actual schematic before use"
        )
    if not t.revision or not t.review:
        review.append("Confirm physical revision, connector nets, jumpers and voltage")
    try:
        detail = nxp.inspect(sdk, t, info, pins)
        if detail is not None:
            errors.extend(detail.pop("errors"))
            review.extend(detail.pop("warnings"))
            info["nxp"] = detail
    except (OSError, ValueError) as exc:
        (errors if t.nxp else review).append(str(exc)[:240])
    info.update(
        errors=errors[:6], review=review[:6], error_count=len(errors), review_count=len(review)
    )
    return info


def check_board(brief, sdk=None):
    sdk = sdk or sdk_root()
    version = sdk_version(sdk)
    targets = []
    for t in brief.targets:
        try:
            targets.append(inspect_target(sdk, t))
        except (ValueError, OSError) as exc:
            targets.append({"role": t.role, "errors": [str(exc)[:240]], "error_count": 1})
    return {
        "sdk": version,
        "required_sdk": brief.sdk,
        "targets": targets,
        "blocked": version != brief.sdk or any(t["error_count"] for t in targets),
        "scope": "Static board-port evidence. Confirm active initialization, physical nets and clock frequencies on hardware.",
    }
