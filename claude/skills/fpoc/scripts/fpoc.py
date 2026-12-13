#!/usr/bin/env python3
"""FPOC Forge - one entry point for every deterministic step of a Fast Proof Of Concept.

Run from the workspace root (where brief.json lives). Python 3.8+, stdlib only
(pyserial for console capture). Every command prints KEY=VALUE lines; exit 0 =
pass, 1 = blocking findings, 2 = usage/environment error.

  init | status | decide | find | assume | approve hw | gate | stage | config   run state
  env                                                                           preflight
  sdk index | find | show | drivers | proven                                    SDK scout
  board extract                                                                 board profile
  hw check | pininfo | verify-pinmux                                            HW guard
  scaffold                                                                      project from SDK example
  build | digest | lint                                                         build loop
  flash | serial | fault                                                        bring-up
  deliver                                                                       customer package
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fpoclib import (state, env, sdk_index, board_profile, hw_guard, scaffold,  # noqa: E402
                     build, lint, bringup, deliver)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="fpoc.py", description=__doc__.split("\n")[1])
    sp = ap.add_subparsers(dest="cmd", required=True)

    p = sp.add_parser("init"); p.add_argument("--name", required=True); p.add_argument("--force", action="store_true"); p.set_defaults(f=state.cmd_init)
    p = sp.add_parser("status"); p.set_defaults(f=state.cmd_status)
    p = sp.add_parser("decide"); p.add_argument("--topic", required=True); p.add_argument("--answer", required=True); p.add_argument("--replace", action="store_true"); p.set_defaults(f=state.cmd_decide)
    p = sp.add_parser("find"); p.add_argument("--topic", required=True); p.set_defaults(f=state.cmd_find)
    p = sp.add_parser("assume"); p.add_argument("--text", required=True); p.set_defaults(f=state.cmd_assume)
    p = sp.add_parser("approve"); p.add_argument("what", choices=["hw"]); p.add_argument("--answer", required=True); p.set_defaults(f=state.cmd_approve)
    p = sp.add_parser("gate"); p.add_argument("--stage", type=int, required=True); p.set_defaults(f=state.cmd_gate)
    p = sp.add_parser("stage"); p.add_argument("--set", type=int, required=True); p.add_argument("--force", action="store_true"); p.set_defaults(f=state.cmd_stage)
    p = sp.add_parser("config"); p.add_argument("--set", help="key=value"); p.set_defaults(f=state.cmd_config)
    p = sp.add_parser("env"); p.set_defaults(f=env.cmd_env)

    p = sp.add_parser("sdk"); ss = p.add_subparsers(dest="sub", required=True)
    q = ss.add_parser("index"); q.add_argument("--sdk"); q.add_argument("--board"); q.add_argument("--all-boards", action="store_true"); q.set_defaults(f=sdk_index.cmd_index)
    q = ss.add_parser("find"); q.add_argument("query"); q.add_argument("--board"); q.add_argument("-n", type=int, default=6); q.set_defaults(f=sdk_index.cmd_find)
    q = ss.add_parser("show"); q.add_argument("example"); q.add_argument("--board"); q.set_defaults(f=sdk_index.cmd_show)
    q = ss.add_parser("drivers"); q.add_argument("filter", nargs="?"); q.set_defaults(f=sdk_index.cmd_drivers)
    q = ss.add_parser("proven"); q.add_argument("query"); q.add_argument("--board"); q.set_defaults(f=sdk_index.cmd_proven)

    p = sp.add_parser("board"); ss = p.add_subparsers(dest="sub", required=True)
    q = ss.add_parser("extract"); q.add_argument("--board"); q.set_defaults(f=board_profile.cmd_extract)

    p = sp.add_parser("hw"); ss = p.add_subparsers(dest="sub", required=True)
    q = ss.add_parser("check"); q.add_argument("--pindb"); q.add_argument("--max", type=int, default=25); q.set_defaults(f=hw_guard.cmd_check)
    q = ss.add_parser("pininfo"); q.set_defaults(f=hw_guard.cmd_pininfo)
    q = ss.add_parser("verify-pinmux"); q.add_argument("--pin-mux", required=True); q.add_argument("--max", type=int, default=25); q.set_defaults(f=hw_guard.cmd_verify_pinmux)

    p = sp.add_parser("scaffold"); p.add_argument("--example", required=True); p.add_argument("--name"); p.add_argument("--board"); p.add_argument("--force", action="store_true"); p.set_defaults(f=scaffold.cmd_scaffold)

    p = sp.add_parser("build"); p.add_argument("--project"); p.add_argument("--cmd"); p.add_argument("--cwd"); p.add_argument("--timeout", type=int, default=900); p.add_argument("--max-warnings", type=int); p.set_defaults(f=build.cmd_build)
    p = sp.add_parser("digest"); p.add_argument("log"); p.set_defaults(f=build.cmd_digest)
    p = sp.add_parser("lint"); p.add_argument("--project"); p.add_argument("--soc"); p.add_argument("--max", type=int, default=20); p.set_defaults(f=lint.cmd_lint)

    p = sp.add_parser("flash"); p.add_argument("--tool", choices=["linkserver", "jlink", "pyocd"]); p.add_argument("--device"); p.add_argument("--elf"); p.add_argument("--probe")
    p.add_argument("--list", action="store_true"); p.add_argument("--filter"); p.add_argument("--dry-run", action="store_true"); p.add_argument("--timeout", type=int, default=180); p.set_defaults(f=bringup.cmd_flash)
    p = sp.add_parser("serial"); p.add_argument("--port"); p.add_argument("--baud"); p.add_argument("--expect"); p.add_argument("--send"); p.add_argument("--timeout", type=float, default=8)
    p.add_argument("--tail", type=int, default=12); p.add_argument("--list", action="store_true"); p.set_defaults(f=bringup.cmd_serial)
    p = sp.add_parser("fault")
    for k in ("cfsr", "hfsr", "mmfar", "bfar", "sfsr", "sfar", "pc", "lr", "elf"):
        p.add_argument("--" + k)
    p.set_defaults(f=bringup.cmd_fault)

    p = sp.add_parser("deliver"); p.add_argument("--version", default="v1"); p.add_argument("--max", type=int, default=20); p.set_defaults(f=deliver.cmd_deliver)

    args = ap.parse_args(argv)
    return args.f(args) or 0


if __name__ == "__main__":
    sys.exit(main())
