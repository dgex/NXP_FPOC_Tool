"""Treat a complete serial window as one run. Replays never write bench evidence."""

import json
import time
import zipfile
from datetime import UTC, datetime

import serial

from .build import current_build, west_args
from .project import Id, Number, Strict, Text, digest, inside, load_json, pairs, save, sources

MAX_BYTES = 8 * 1024 * 1024


class Sample(Strict):
    check: Id
    value: Number
    unit: Text


def evaluate(brief, data):
    if not brief.checks:
        raise ValueError("No serial checks defined in this firmware project")
    if len(data) > MAX_BYTES:
        raise ValueError("Window exceeds 8 MiB")
    checks = {c.id: c for c in brief.checks}
    values = {key: [] for key in checks}
    display = len(brief.targets) == 1 and brief.targets[0].profile == "rk055mhd091"
    for n, line in enumerate(data.decode("utf8").splitlines(), 1):
        # MCU-Link can emit one NUL at physical reset. Keep the original bytes on disk.
        if display and line.startswith('\x00{"check":"panel_init"'):
            line = line[1:]
        if not line.strip():
            continue
        try:
            row = Sample.model_validate(json.loads(line, object_pairs_hook=pairs))
        except (ValueError, OverflowError) as error:
            raise ValueError(f"Invalid measurement on line {n}") from error
        if row.check not in checks or row.unit != checks[row.check].unit:
            raise ValueError(f"Unknown check or wrong unit on line {n}")
        if display:
            if row.check == "panel_init" and values["panel_init"]:
                raise ValueError("Multiple display resets in a single window")
            if row.check == "vblank":
                if not values.get("panel_init"):
                    # The console was opened while the previous boot was still running.
                    continue
                if values["vblank"] and row.value <= values["vblank"][-1]:
                    raise ValueError("Display counter did not advance")
        values[row.check].append(row.value)
    results = {}
    for key, check in checks.items():
        series = values[key]
        low, high = min(series, default=None), max(series, default=None)
        passed = (
            len(series) >= check.samples
            and (check.minimum is None or low >= check.minimum)
            and (check.maximum is None or high <= check.maximum)
        )
        results[key] = {"passed": passed, "count": len(series), "low": low, "high": high}
    return results


def echo8(device, deadline, trace):
    banner = b"LPUART EDMA example\r\nSend back received data\r\nEcho every 8 characters\r\n"
    buf = b""
    while time.monotonic() < deadline:
        buf = (buf + device.read(128))[-512:]
        if buf.endswith(banner):
            break
    else:
        raise ValueError("SDK eDMA banner missing. Sent no test data")
    mismatches = 0
    for i in range(10):
        block = f"FPOC{i:04d}".encode()
        if device.write(block) != 8:
            raise ValueError("Short serial write")
        received = device.read(8)
        trace.append({"sent": block.hex(), "received": received.hex()})
        mismatches += received != block
    return (
        json.dumps({"check": "mismatches", "unit": "errors", "value": mismatches}) + "\n"
    ).encode()


def capture(root, brief, port, baud, seconds, operator, send_echo8=False, ready=None):
    if not brief.checks:
        raise ValueError("No serial checks defined in this firmware project")
    build = current_build(root, brief)
    if brief.gaps():
        raise ValueError("Resolve board review issues before capture")
    if not operator.strip() or not port.strip() or not 0 < seconds <= 600:
        raise ValueError("Specify operator, port and a 1–600 second window")
    if send_echo8 and (
        len(brief.targets) != 1
        or brief.targets[0].seed != "driver_examples/lpuart/edma_transfer"
        or [(c.id, c.unit) for c in brief.checks] != [("mismatches", "errors")]
    ):
        raise ValueError("Use --send-echo8 only with the mcx-edma example contract")
    evidence = inside(root, "evidence")
    evidence.mkdir(exist_ok=True)
    # A failed/partial new attempt must not leave an earlier pass active.
    record = inside(evidence, "latest.json")
    record.unlink(missing_ok=True)
    stamp = datetime.now(UTC)
    name = stamp.strftime("%Y%m%dT%H%M%S%fZ.jsonl")
    raw = inside(evidence, name)
    trace = []
    with (
        serial.Serial(port, baud, timeout=0.1, write_timeout=1) as device,
        raw.open("xb") as stream,
    ):
        if ready:
            ready()
        deadline = time.monotonic() + seconds
        if send_echo8:
            stream.write(echo8(device, deadline, trace))
        while not send_echo8 and time.monotonic() < deadline:
            stream.write(device.read(4096))
            if stream.tell() > MAX_BYTES:
                raise ValueError("Window exceeds 8 MiB")
    data = raw.read_bytes()
    results = evaluate(brief, data)
    if current_build(root, brief) != build:
        raise ValueError("Build changed during capture")
    save(
        record,
        {
            "file": name,
            "method": "SDK eDMA 10 × 8-byte host echo" if send_echo8 else "passive JSONL",
            "trace": trace,
            "sha256": digest(data),
            "build": build,
            "operator": operator,
            "port": port,
            "baud": baud,
            "seconds": seconds,
            "utc": stamp.isoformat(),
        },
    )
    return results


def status(root, brief):
    state = {"project": brief.name, "issues": brief.gaps(), "build": "pending"}
    if brief.checks:
        state.update(bench="pending", results={})
        demo = inside(root, "DEMO.md")
        body = demo.read_text("utf8") if demo.is_file() else ""
        if not body.strip() or "TODO" in body:
            state["issues"].append("Complete DEMO.md")
    else:
        state["targets"] = {t.role: t.board for t in brief.targets}
    try:
        build = current_build(root, brief)
        state["build"] = "current"
        if not brief.checks:
            state["compiled_ports"] = {
                r: list(files)[:5] for r, files in build.get("ports", {}).items()
            }
            return state
        run = load_json(inside(root, "evidence/latest.json"))
        if run["build"] != build:
            raise ValueError("Bench run belongs to a different build")
        data = inside(root, "evidence/" + run["file"]).read_bytes()
        if (
            not run.get("operator")
            or not run.get("utc")
            or not run.get("method")
            or not run.get("baud")
        ):
            raise ValueError("Incomplete capture metadata")
        if digest(data) != run["sha256"]:
            raise ValueError("Capture changed")
        state["results"] = evaluate(brief, data)
        state["bench"] = "pass" if all(v["passed"] for v in state["results"].values()) else "fail"
    except FileNotFoundError as error:
        state["issues"].append(f"Missing {error.filename}")
    except (ValueError, KeyError, TypeError) as error:
        state["issues"].append(str(error)[:240])
    if brief.checks:
        state["ready_for_review"] = not state["issues"] and state["bench"] == "pass"
    return state


def report(root, brief, state=None):
    if state is None:
        state = status(root, brief)
    lines = [
        f"# {brief.name}",
        "",
        brief.goal,
        "",
        f"Build **{state['build']}** · Bench **{state['bench']}** · SDK **{brief.sdk}**",
        "",
        "## Setup and resource review",
        "",
        brief.wiring or "Wiring pending",
        "",
    ]
    for t in brief.targets:
        lines += [
            f"### {t.role} · {t.board} · {t.revision or 'revision pending'}",
            "",
            f"SDK board port `examples/{t.seed}`",
            "",
            t.review or "Review pending",
            "",
        ]
        lines += [
            f"- **{owner}** · {', '.join(resources)}" for owner, resources in t.resources.items()
        ]
        cmd = west_args(t, "<project>/firmware/" + t.role, "<new-build-dir>/" + t.role)
        lines += [
            "",
            "Run from the SDK root with absolute paths for the project and build directory.",
            "",
            "```",
            " ".join(cmd),
            "```",
            "",
        ]
    lines += ["## Acceptance", ""]
    for check in brief.checks:
        result = state["results"].get(check.id)
        bounds = [
            f"{op} {v}" for op, v in ((">=", check.minimum), ("<=", check.maximum)) if v is not None
        ]
        lines += [
            f"### {check.id}",
            "",
            check.procedure,
            "",
            f"Minimum sample count {check.samples} · Unit {check.unit} · Each value must satisfy {' and '.join(bounds)}.",
            "",
        ]
        if result:
            lines += [
                f"**{'PASS' if result['passed'] else 'FAIL'}** · n={result['count']} · min={result['low']} · max={result['high']}",
                "",
            ]
        else:
            lines += ["Pending hardware evidence.", ""]
    if state["build"] == "current":
        build = current_build(root, brief)
        lines += ["## Build identity", "", build["compiler"], ""]
        lines += [f"- {role}.elf SHA-256 `{sha}`" for role, sha in build["images"].items()]
        for role, rows in build.get("memory", {}).items():
            if rows:
                lines += ["", f"### {role} linker usage", "", "```", *rows, "```"]
        if state["results"]:
            run = load_json(inside(root, "evidence/latest.json"))
            if run.get("visual"):
                lines += ["", f"Visual inspection · {run['visual']}"]
            lines += [
                "",
                f"Serial capture {run['utc']} · {run['method']} · {run['baud']} baud · SHA-256 `{run['sha256']}`",
                "",
                "Board identity and flashed images rely on the operator's confirmation.",
            ]
    for title, items in [("Limitations", brief.limitations), ("Open items", state["issues"])]:
        if items:
            lines += ["", f"## {title}", ""] + [f"- {x}" for x in items]
    return "\n".join(lines) + "\n"


def render(root, brief, state=None):
    path = inside(root, "REPORT.md")
    path.write_text(report(root, brief, state), "utf8")
    return str(path)


def package(root, brief, source_only=False):
    if not brief.checks or not status(root, brief)["ready_for_review"]:
        raise ValueError("Handoff blocked. Inspect fpoc status")
    build = current_build(root, brief)
    files = ["brief.json", "DEMO.md", "build/build.json", *sources(root)]
    if not source_only:
        files += [f"build/{role}.elf" for role in build["images"]]
    # The serial log, local port, operator and build paths stay internal.
    contents = {f: inside(root, f).read_bytes() for f in files}
    contents["REPORT.md"] = report(root, brief).encode()
    contents["MANIFEST.sha256"] = "".join(
        f"{digest(data)}  {name}\n" for name, data in sorted(contents.items())
    ).encode()
    archive = inside(root, brief.name + ("-source.zip" if source_only else ".zip"))
    with zipfile.ZipFile(archive, "w") as output:
        for name, data in sorted(contents.items()):
            output.writestr(zipfile.ZipInfo(name), data, compress_type=zipfile.ZIP_DEFLATED)
    return {"path": str(archive), "sha256": digest(archive.read_bytes())}
