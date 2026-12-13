"""Private subprocess. Load only from the verified, ephemeral NXP skill tree."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path


def key(pad):
    return re.sub(r"^(PIO|PORT)(?=\d)", "P", pad.upper())


def tables(paths):
    import inputs_tables

    out = {"nets": {}, "parts": {}, "leads": {}, "warnings": [], "pages": 0}
    for k, path in paths.items():
        fn = {
            "pdf": inputs_tables.parse_pdf_leads,
            "bom": inputs_tables.parse_bom,
            "netlist": inputs_tables.parse_netlist,
        }[k]
        data = fn(path)
        for field in {"leads", "pages", "parts", "nets"} & data.keys():
            if field == "parts" and k != "bom":
                continue
            out[field] = data[field]
        out["warnings"].extend(data.get("warnings", []))
    return out


def messages(items):
    return [f"{item['code']} {item['message'][:180]}" for item in items]


def cached_models(version, soc, board):
    """Look for NXP's installed processor model, independently of the ZIP database."""
    import mcu_data

    root = mcu_data.data_root(version)
    if sys.platform.startswith("linux") and not os.getenv("MCUX_CONFIG_MCU_DATA_DIR"):
        candidate = Path.home() / ".nxp" / ("mcu_data_" + version)
        if candidate.is_dir():
            root = candidate
            os.environ["MCUX_CONFIG_MCU_DATA_DIR"] = str(root)
    mcu = mcu_data.mcu_name(soc, root)
    part = mcu_data.resolve_part(root, mcu, soc)
    model = False
    if part:
        folder = root / "processors" / mcu / mcu_data.MCU_DATA_ID / part
        model = (folder / "signal_configuration.xml").is_file()
    return {
        "version": version,
        "processor": mcu,
        "pin_model_found": model,
        "board_folder_found": mcu_data.board_installed(root, board),
    }


def check_identity(files, board, packages):
    """Reject mixed Config Tools exports even when clock frequencies agree."""
    errors = []
    processors = set()
    for path in files:
        text = path.read_text("utf8")
        fields = dict(re.findall(r"^(processor|package_id|board):[ \t]*(\S+)", text, re.MULTILINE))
        if fields.get("package_id") not in packages:
            errors.append(f"{path.name} has unconfirmed package {fields.get('package_id')}")
        if fields.get("board", board) != board:
            errors.append(f"{path.name} identifies {fields['board']} instead of {board}")
        processors.add(fields.get("processor"))
    if len(processors) != 1 or None in processors:
        errors.append("Unconfirmed or conflicting processor in pin and clock files")
    return errors


def review(req, scripts, generate):
    import clock_check
    import config_tools
    import pin_check
    import pin_data

    board = req["board"]
    if not re.fullmatch(r"[A-Za-z0-9_-]+", board):
        raise ValueError("Unsupported BOARD_NAME")
    plan = req["plan"]
    routes = plan.get("routes", {})
    reports = {"errors": [], "warnings": [], "balls": {}}
    errors = reports["errors"]
    warnings = reports["warnings"]
    board_file = scripts / "data/configagent_boards" / (board + ".json")
    if not board_file.is_file():
        (errors if plan else warnings).append(f"No NXP profile for {board}")
        return reports
    soc = json.loads(board_file.read_text("utf8"))["default_soc"]
    reports["device"] = soc
    if plan:
        tools = config_tools.find_config_tools(req["tools"])
        if tools["ok"]:
            reports["config_tools_cache"] = cached_models(tools["version"], soc, board)
    if plan.get("part") and plan["part"] != soc:
        errors.append(f"Expected {plan['part']}, board database specifies {soc}")
    # The SDK package ID on MCXN947 omits the orderable suffix.
    if req["package"] != soc and (req["package"], soc) != ("MCXN947VDF", "MCXN947VDFT"):
        (errors if plan else warnings).append(f"Confirm SDK package {req['package']} vs {soc}")
    rows = json.loads((scripts / "data/devices" / (soc + ".json")).read_text("utf8"))
    settings = []
    if not generate and req.get("pin_file"):
        files = [Path(req["pin_file"])]
        if plan.get("clocks") and req["clock_dir"]:
            files.append(Path(req["clock_dir"]) / "clock_config.c")
        if plan:
            errors.extend(check_identity(files, board, {soc, req["package"]} - {None}))
        settings = pin_check.parse_pin_mux(Path(req["pin_file"]).read_text("utf8"))
    pins = []
    for pad, route in routes.items():
        found = [x for x in rows if key(pin_data.pin_name(x["pin_signal"])) == key(pad)]
        if len(found) != 1:
            errors.append(f"{pad} is not a unique pad on {soc}")
            continue
        row = found[0]
        exact = pin_data.pin_name(row["pin_signal"])
        ip = route["ip"]
        signal = route["signal"]
        ball = str(row["pin_num"])
        reports["balls"][pad] = ball
        item = {"pins": [exact], "ip": ip, "signal": [signal], "description": f"{board} {pad}"}
        matched, problems = pin_data.match_requested(rows, [item])
        if problems or not matched or row["peripherals"].get(ip) != signal:
            errors.append(
                f"{exact} ball {ball}: {ip}/{signal} not in device table. Listed for {ip}: {row['peripherals'].get(ip)}"
            )
            continue
        if not generate:
            actual = {
                (x["pin_num"].strip("'"), x["peripheral"], x["signal"])
                for x in settings
                if x["pin"] == exact
            }
            if actual != {(ball, ip, signal)}:
                errors.append(
                    f"{pad} expected {ball}/{ip}/{signal}, pin_mux.c declares {sorted(actual)[:3]}"
                )
        pins.append(item)
    if pins and not generate:
        err, warn = pin_check.check_pin_info(pins, settings)
        errors.extend(messages(err))
        if warn:
            warnings.append(
                f"{len(warn)} additional SDK pin declarations outside the requested set"
            )
    if not routes and settings:
        # Passive package check only. Never infer an intended peripheral from its mux ALT.
        wanted = {key(p.split("=")[0]) for p in req["pads"]}
        for x in settings:
            if key(x["pin"]) in wanted:
                hits = pin_data.find_pin_entries(rows, x["pin"])
                ball = x["pin_num"].strip("'")
                if any(str(h["pin_num"]) == ball for h in hits):
                    reports["balls"][key(x["pin"])] = ball
                else:
                    warnings.append(f"Unconfirmed SDK pin {x['pin']} ball {ball}")
    clocks = plan.get("clocks", [])
    manifest = {
        "board_map": {
            "clock_map": [
                {"config": c["config"], "target": {k: v for k, v in c.items() if k != "config"}}
                for c in clocks
            ]
        }
    }
    if generate:
        if errors or not pins or not clocks:
            return reports
        if not tools["ok"]:
            return {"ok": False, "reason": tools["error"]}
        Path("pins.json").write_text(json.dumps(pins), "utf8")
        Path("plan.json").write_text(json.dumps(manifest), "utf8")
        cmd = [
            sys.executable,
            "-I",
            "-B",
            str(scripts / "gen_config.py"),
            "--soc",
            soc,
            "--board",
            board,
            "--pin-info",
            "pins.json",
            "--manifest",
            "plan.json",
            "--tools-path",
            tools["root"],
            "--out-dir",
            req["out"],
        ]
        os.environ.setdefault("MCUX_CONFIG_TOOLS_TIMEOUT", "55")
        proc = subprocess.run(cmd, check=False, capture_output=True, text=True, timeout=330)
        result = json.loads(proc.stdout)
        if proc.returncode or not result.get("ok"):
            failure = {
                "ok": False,
                "stage": result.get("stage"),
                "errors": result.get("errors", [])[:3],
            }
            cache = cached_models(tools["version"], soc, board)
            if failure["stage"] == "generation" and not cache["pin_model_found"]:
                failure["hint"] = (
                    f"Config Tools {tools['version']} pin model for {soc} not found locally. "
                    f"Check Data Manager for {board} and {cache['processor']}, "
                    "or set MCUX_CONFIG_MCU_DATA_DIR to the cache containing processors/."
                )
            return failure
        config = result.get("configuration") or {}
        if config.get("board") != board or config.get("package") not in (soc, req["package"]):
            return {
                "ok": False,
                "reason": "Config Tools substituted a different board or package",
                "board": config.get("board"),
                "package": config.get("package"),
            }
        checked = review(
            {
                **req,
                "pin_file": str(Path(req["out"]) / "pin_mux.c"),
                "clock_dir": req["out"],
                "init": None,
            },
            scripts,
            False,
        )
        return {
            **checked,
            "ok": not checked["errors"],
            "core": result["core"],
            "generator_warnings": result.get("warnings", [])[:5],
            "template": config.get("mode"),
            "tool_version": tools.get("version"),
        }
    if req["clock_dir"]:
        report = clock_check.check_files(req["clock_dir"], manifest)
        if not clocks:
            warnings.append("No clock targets requested")
            return reports
        boot = report["boot_config"]
        reports["boot"] = boot
        reports["clock_targets"] = report["targets_checked"]
        if clocks:
            errors.extend(messages(report["errors"]))
            warnings.extend(messages(report["warnings"]))
            if report["targets_checked"] != len(clocks) or report["targets_failed"]:
                errors.append("Clock targets not fully confirmed")
            reports["outputs"] = report["results"][:6]
            if req["init"]:
                code = clock_check.strip_c_comments(Path(req["init"]).read_text("utf8"))
                calls = set(re.findall(r"\b(BOARD_(?:InitBootClocks|BootClock\w+))\s*\(", code))
                if not calls or calls - {"BOARD_InitBootClocks", boot}:
                    errors.append(f"Check hardware_init.c clock calls {sorted(calls)} vs {boot}")
            elif not req.get("out"):
                errors.append("Cannot locate hardware_init.c for clock confirmation")
    elif clocks:
        errors.append("Cannot locate SDK clock_config.c")
    return reports


def main():
    root = Path(sys.argv[1])
    scripts = root / "pin-clock-config/scripts"
    sys.path[:0] = [str(scripts), str(root / "board-migrator/scripts")]
    import config_tools

    action = sys.argv[2]
    req = json.load(sys.stdin)
    if action == "documents":
        result = tables(req["paths"])
    elif action == "doctor":
        result = {"config_tools": config_tools.find_config_tools(req["tools"])}
    else:
        result = review(req, scripts, action == "generate")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
