"""Light-weight run state: stage, decisions, assumptions, the HW gate.

Inspired by Board Migrator's journal, but deliberately small: one JSON file
(./fpoc/state.json), no hash chain. `status` prints everything a fresh
session needs to resume in ~15 lines, so no chat history has to be replayed.
"""

import json
import shutil
from pathlib import Path

from .common import (art_dir, kv, die, load_json, save_json, now, sha256_file,
                     workspace, STATE_FILE)

STAGES = [
    (0, "intake", "brief.json complete and validated"),
    (1, "hw_plan", "hw_plan.json passes `hw check` and the FAE approved it (HW GATE)"),
    (2, "scaffold", "project created from the closest SDK example"),
    (3, "build", "clean build, lint pass"),
    (4, "bringup", "flashed + console/acceptance checks on the board (or skip recorded)"),
    (5, "deliver", "customer package built and checked"),
]

BRIEF_REQUIRED = ["customer_alias", "use_case", "board", "soc", "sdk_path",
                  "features", "demo_acceptance"]

TEMPLATES = Path(__file__).resolve().parent.parent.parent / "templates"


def _state_path(root=None):
    return art_dir(root) / STATE_FILE


def load(root=None):
    st = load_json(_state_path(root))
    if st is None:
        die("no FPOC workspace here (run `fpoc.py init` first)")
    return st


def save(st, root=None):
    save_json(_state_path(root), st)


def event(st, kind, **data):
    st.setdefault("events", []).append({"ts": now(), "kind": kind, **data})
    st["events"] = st["events"][-200:]


def cmd_init(args):
    ws = workspace()
    p = _state_path()
    if p.exists() and not args.force:
        kv(init="exists", state=str(p))
        return 0
    st = {"version": 1, "created": now(), "name": args.name, "stage": 0,
          "done": [], "decisions": [], "assumptions": [], "gates": {},
          "config": {}, "events": []}
    for fname in ("brief.json", "hw_plan.json", "board_overrides.json"):
        dst = ws / fname
        if not dst.exists():
            shutil.copy(str(TEMPLATES / fname), str(dst))
    save(st)
    kv(init="ok", workspace=ws, state=p,
       next="fill brief.json (ask the FAE only for missing required fields)")
    return 0


def validate_brief(root=None):
    brief = load_json(workspace(root) / "brief.json")
    if brief is None:
        return None, ["brief.json missing"]
    missing = []
    for k in BRIEF_REQUIRED:
        v = brief.get(k)
        if v in (None, "", [], {}) or (isinstance(v, str) and v.startswith("<")) \
                or (isinstance(v, (list, dict)) and '"<' in json.dumps(v)):
            missing.append(k)
    sdk = brief.get("sdk_path")
    if sdk and not sdk.startswith("<") and not Path(sdk).is_dir():
        missing.append("sdk_path(not a folder)")
    return brief, missing


def hw_hashes(root=None):
    ws = workspace(root)
    return {"hw_plan.json": sha256_file(ws / "hw_plan.json"),
            "board_profile.json": sha256_file(art_dir(root) / "board_profile.json")}


def hw_gate_state(st, root=None):
    g = st.get("gates", {}).get("hw")
    if not g:
        return "missing"
    return "approved" if g.get("hashes") == hw_hashes(root) else "stale"


def cmd_status(args):
    st = load()
    brief, missing = validate_brief()
    last = {}
    for e in st.get("events", []):
        last[e["kind"]] = e
    stage = st.get("stage", 0)
    name = dict((n, s) for n, s, _ in STAGES)
    kv(name=st.get("name"), stage="%d:%s" % (stage, name.get(stage, "?")),
       done=",".join(str(d) for d in st.get("done", [])) or "-",
       brief="ok" if brief and not missing else "missing:" + ",".join(missing),
       hw_check=last.get("hw.check", {}).get("result", "never"),
       hw_gate=hw_gate_state(st),
       build=last.get("build", {}).get("result", "never"),
       flash=last.get("flash", {}).get("result", "never"),
       console=last.get("serial", {}).get("result", "never"),
       decisions=len(st.get("decisions", [])),
       assumptions=len(st.get("assumptions", [])))
    for d in st.get("decisions", [])[-6:]:
        print("DECISION[%s] %s" % (d["topic"], d["answer"]))
    for a in st.get("assumptions", [])[-4:]:
        print("ASSUMPTION %s" % a["text"])
    nxt = [s for n, s, d in STAGES if n == stage]
    print("NEXT: stage %d (%s) - exit criterion: %s" % (
        stage, nxt[0] if nxt else "?", [d for n, s, d in STAGES if n == stage][0]))
    print("READ: references/stage_%d.md" % stage)
    return 0


def cmd_decide(args):
    st = load()
    for d in st["decisions"]:
        if d["topic"] == args.topic and not args.replace:
            kv(decision="exists", topic=args.topic, answer=d["answer"])
            return 0
    st["decisions"] = [d for d in st["decisions"] if d["topic"] != args.topic]
    st["decisions"].append({"ts": now(), "topic": args.topic, "answer": args.answer})
    save(st)
    kv(decision="recorded", topic=args.topic)
    return 0


def cmd_find(args):
    st = load()
    for d in st["decisions"]:
        if d["topic"] == args.topic:
            kv(found="yes", answer=d["answer"])
            return 0
    kv(found="no")
    return 1


def cmd_assume(args):
    st = load()
    st["assumptions"].append({"ts": now(), "text": args.text})
    save(st)
    kv(assumption="recorded")
    return 0


def cmd_approve(args):
    st = load()
    last = [e for e in st.get("events", []) if e["kind"] == "hw.check"]
    hashes = hw_hashes()
    if not last or last[-1].get("result") != "pass":
        die("hw check has not passed - run `fpoc.py hw check` and fix every ERROR first", 1)
    if last[-1].get("hashes") != hashes:
        die("hw_plan.json or board_profile.json changed since the last hw check - re-run it", 1)
    st.setdefault("gates", {})["hw"] = {"ts": now(), "answer": args.answer, "hashes": hashes,
                                       "warnings_accepted": last[-1].get("warnings", 0)}
    if 1 not in st["done"]:
        st["done"].append(1)
    st["stage"] = max(st["stage"], 2)
    event(st, "gate.hw", answer=args.answer)
    save(st)
    kv(hw_gate="approved", hashes=",".join("%s:%s" % kv_ for kv_ in hashes.items()))
    return 0


def gate_ok(stage, st=None, quiet=False):
    """Return (ok, reason) for starting `stage`."""
    st = st or load()
    if stage >= 1:
        brief, missing = validate_brief()
        if missing:
            return False, "brief incomplete: " + ",".join(missing)
    if stage >= 2:
        g = hw_gate_state(st)
        if g != "approved":
            return False, "HW gate %s: run `hw check`, show the report, then `approve hw`" % g
    if stage >= 4:
        last = [e for e in st.get("events", []) if e["kind"] == "build"]
        if not last or last[-1].get("result") != "pass":
            return False, "no passing build yet"
    return True, "ok"


def cmd_gate(args):
    ok, why = gate_ok(args.stage)
    kv(gate="pass" if ok else "fail", stage=args.stage, reason=why)
    return 0 if ok else 1


def cmd_stage(args):
    st = load()
    ok, why = gate_ok(args.set, st)
    if not ok and not args.force:
        kv(stage="refused", reason=why)
        return 1
    for n in range(0, args.set):
        if n not in st["done"]:
            st["done"].append(n)
    st["done"].sort()
    st["stage"] = args.set
    event(st, "stage", stage=args.set)
    save(st)
    kv(stage=args.set)
    return 0


def cmd_config(args):
    st = load()
    if args.set:
        k, _, v = args.set.partition("=")
        st.setdefault("config", {})[k] = v
        save(st)
    for k, v in sorted(st.get("config", {}).items()):
        print("%s=%s" % (k, v))
    return 0


def record(kind, **data):
    """Append an event if a workspace exists (scripts also work standalone)."""
    p = _state_path()
    st = load_json(p)
    if st is None:
        return
    event(st, kind, **data)
    save_json(p, st)


def config_get(key, default=None):
    st = load_json(_state_path()) or {}
    return st.get("config", {}).get(key, default)


def config_set(key, value):
    p = _state_path()
    st = load_json(p)
    if st is not None:
        st.setdefault("config", {})[key] = value
        save_json(p, st)
