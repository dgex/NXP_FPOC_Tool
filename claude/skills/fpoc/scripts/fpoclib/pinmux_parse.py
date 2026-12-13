"""Parse NXP Config Tools generated pin_mux.c files.

Config Tools writes a YAML block into every pin_mux.c it generates
("TEXT BELOW IS USED AS SETTING FOR TOOLS"). It is the most reliable,
structured statement of what each pin is muxed to, so we read that rather
than guessing from C code. A C-code fallback covers hand-written files:
  * i.MX RT: IOMUXC_SetPinMux(IOMUXC_GPIO_AD_B0_12_LPUART1_TX, ...)
  * MCX:     PORT_SetPinMux(PORT1, 8U, kPORT_MuxAlt2) / PORT_SetPinConfig(PORT1, 8U, &cfg)
"""

import re

_FUNC_RE = re.compile(r"^([A-Za-z_]\w*):\s*$")
_GLOBAL_RE = re.compile(r"^(product|processor|package_id|mcu_data|processor_version|board):\s*(.+?)\s*$")
_RT_MACRO_RE = re.compile(r"^(GPIO_(?:[A-Z0-9]+_)*?\d{2})_(.+)$")
_MCX_MUX_RE = re.compile(r"PORT_SetPinMux\(\s*PORT(\d+)\s*,\s*(\d+)U?\s*,\s*(kPORT_\w+)\s*\)")
_MCX_CFG_RE = re.compile(r"PORT_SetPinConfig\(\s*PORT(\d+)\s*,\s*(\d+)U?\s*,\s*&(\w+)\s*\)")
_MCX_STRUCT_RE = re.compile(r"const\s+port_pin_config_t\s+(\w+)\s*=\s*\{(.*?)\};", re.S)


def _split_flow(body):
    """Split "a: 1, b: 'x, y', c: 3" at top-level commas into a dict."""
    parts, cur, quote, depth = [], [], None, 0
    for ch in body:
        if quote:
            cur.append(ch)
            if ch == quote:
                quote = None
            continue
        if ch in "'\"":
            quote = ch
        elif ch in "{[":
            depth += 1
        elif ch in "}]":
            depth -= 1
        elif ch == "," and depth == 0:
            parts.append("".join(cur))
            cur = []
            continue
        cur.append(ch)
    if cur:
        parts.append("".join(cur))
    out = {}
    for p in parts:
        k, sep, v = p.partition(":")
        if sep:
            out[k.strip()] = v.strip().strip("'\"")
    return out


def parse_flow_mapping(text):
    text = text.strip()
    if text.startswith("- "):
        text = text[2:].strip()
    if text.startswith("{") and text.endswith("}"):
        text = text[1:-1]
    return _split_flow(text)


def parse_yaml_blocks(src):
    """Return (global_info, {function: {"options": {}, "pins": [ {...}, ... ]}})."""
    glob, funcs = {}, {}
    in_block, func, pending = False, None, None
    for raw in src.splitlines():
        line = raw.rstrip()
        if "TEXT BELOW IS USED AS SETTING FOR TOOLS" in line:
            in_block, func = True, None
            continue
        if "BE CAREFUL MODIFYING THIS COMMENT" in line:
            in_block, func, pending = False, None, None
            continue
        if not in_block:
            continue
        if pending is not None:                       # wrapped long entry
            pending += " " + line.strip()
            if pending.count("{") <= pending.count("}"):
                funcs[func]["pins"].append(parse_flow_mapping(pending))
                pending = None
            continue
        m = _GLOBAL_RE.match(line)
        if m and func is None:
            glob[m.group(1)] = m.group(2).strip("'\"")
            continue
        m = _FUNC_RE.match(line)
        if m:
            func = m.group(1)
            funcs.setdefault(func, {"options": {}, "pins": []})
            continue
        s = line.strip()
        if func and s.startswith("- options:"):
            funcs[func]["options"] = parse_flow_mapping(s.split(":", 1)[1])
        elif func and s.startswith("- {"):
            if s.count("{") <= s.count("}"):
                funcs[func]["pins"].append(parse_flow_mapping(s))
            else:
                pending = s
    return glob, funcs


def split_rt_macro(macro):
    """'GPIO_AD_B0_12_LPUART1_TX' -> ('GPIO_AD_B0_12', 'LPUART1', 'TX')."""
    m = _RT_MACRO_RE.match(macro)
    if not m:
        return None
    per, _, sig = m.group(2).partition("_")
    return m.group(1), per, sig


def parse_c_fallback(src):
    """Pins configured in C code (hand-written files, or to cross-check YAML)."""
    pins = []
    for m in re.finditer(r"IOMUXC_SetPinMux\(\s*IOMUXC_(\w+)\s*,", src):
        parts = split_rt_macro(m.group(1))
        if parts:
            pins.append({"pin": parts[0], "peripheral": parts[1], "signal": parts[2],
                         "source": "c:IOMUXC_SetPinMux"})
    structs = {m.group(1): m.group(2) for m in _MCX_STRUCT_RE.finditer(src)}
    for m in _MCX_CFG_RE.finditer(src):
        body = structs.get(m.group(3), "")
        alt = re.search(r"kPORT_Mux(Alt\d+|AsGpio)", body)
        pins.append({"pin": "P%s_%s" % (m.group(1), m.group(2)),
                     "mux": alt.group(1) if alt else "?",
                     "input_buffer": ("enable" if "kPORT_InputBufferEnable" in body else
                                      "disable" if "kPORT_InputBufferDisable" in body else "?"),
                     "source": "c:PORT_SetPinConfig:" + m.group(3)})
    for m in _MCX_MUX_RE.finditer(src):
        pins.append({"pin": "P%s_%s" % (m.group(1), m.group(2)), "mux": m.group(3),
                     "source": "c:PORT_SetPinMux"})
    return pins


def pin_name_from_signal(pin_signal):
    return (pin_signal or "").split("/")[0].strip()


def flatten(funcs):
    """[pin dict + 'pin' (first segment of pin_signal) + 'function']"""
    out = []
    for fname, f in funcs.items():
        for p in f["pins"]:
            q = dict(p)
            q["pin"] = pin_name_from_signal(p.get("pin_signal", ""))
            q["function"] = fname
            out.append(q)
    return out
