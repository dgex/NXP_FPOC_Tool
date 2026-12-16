"""Passive host USB inventory. Never open a probe or serial port."""

import json
import os
import plistlib
import re
import shutil
import subprocess
import sys
from pathlib import Path


def linux_usb(root=Path("/sys/bus/usb/devices")):
    for path in root.iterdir():
        if ":" in path.name or not (path / "idVendor").exists():
            continue

        def read(key, path=path):
            file = path / key
            return file.read_text().strip() if file.exists() else ""

        yield read("idVendor") + ":" + read("idProduct"), read("product"), read("serial")


def windows_usb():
    script = (
        'Get-CimInstance Win32_PnPEntity -Filter "Present = True" | '
        "Where-Object { $_.PNPDeviceID -like 'USB\\VID_*' } | "
        "Select-Object PNPDeviceID,Name | ConvertTo-Json -Compress"
    )
    raw = subprocess.check_output(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
        timeout=20,
        text=True,
    )
    rows = json.loads(raw or "[]")
    for row in rows if isinstance(rows, list) else [rows]:
        match = re.fullmatch(
            r"USB\\VID_(\w{4})&PID_(\w{4})\\(.+)", row["PNPDeviceID"], re.IGNORECASE
        )
        if match:
            vid, pid, serial = match.groups()
            yield f"{vid}:{pid}".lower(), row["Name"] or "", "" if "&" in serial else serial


def mac_usb():
    data = subprocess.check_output(["ioreg", "-a", "-r", "-c", "IOUSBHostDevice"], timeout=15)
    for item in plistlib.loads(data):
        if "idVendor" in item and "idProduct" in item:
            yield (
                f"{item['idVendor']:04x}:{item['idProduct']:04x}",
                item.get("USB Product Name", ""),
                item.get("USB Serial Number", ""),
            )


def inventory():
    if sys.platform == "win32":
        return windows_usb()
    if sys.platform == "darwin":
        return mac_usb()
    return linux_usb()


def detect(serial=None):
    devices = []
    for usb, product, sn in inventory():
        label = product.upper().replace("-", "")
        interface = None
        if "JLINK" in label or usb.startswith("1366:"):
            kind, backend = "J-Link", "jlink"
        elif usb == "1fc9:0143" or ("MCULINK" in label and "CMSISDAP" in label):
            kind, backend = "MCU-Link CMSIS-DAP", "linkserver"
            if os.getenv("FPOC_MCULINK_BACKEND") == "openocd" or (
                not shutil.which("LinkServer") and os.getenv("OPENOCD_TARGET")
            ):
                backend, interface = "openocd", "interface/cmsis-dap.cfg"
        elif "CMSISDAP" in label or "DAPLINK" in label:
            kind, backend, interface = "CMSIS-DAP", "openocd", "interface/cmsis-dap.cfg"
        elif "STLINK" in label or usb in {"0483:3748", "0483:374b", "0483:374e", "0483:374f"}:
            kind, backend, interface = "ST-Link", "openocd", "interface/stlink.cfg"
        elif usb == "1d50:6018" or "BLACK MAGIC PROBE" in label:
            kind, backend = "Black Magic", "blackmagic"
        else:
            continue
        devices.append(
            {
                "usb": usb,
                "product": product,
                "serial": sn,
                "probe": kind,
                "backend": backend,
                "interface": interface,
            }
        )
    matches = [d for d in devices if not serial or d["serial"] == serial]
    result = {"devices": devices, "selected": None, "missing": []}
    if len(matches) != 1:
        result["status"] = "ambiguous" if matches else "not_found"
        return result
    device = result["selected"] = matches[0]
    backend = device["backend"]
    missing = result["missing"]
    if backend == "linkserver":
        if not re.fullmatch(r"[A-Za-z0-9_-]+", device["serial"]) or device["serial"].startswith(
            "-"
        ):
            missing.append("unique probe serial")
        for program in ("LinkServer", "arm-none-eabi-objcopy"):
            if not shutil.which(program):
                missing.append(program)
    elif backend == "openocd":
        if not os.getenv("OPENOCD_TARGET"):
            missing.append("OPENOCD_TARGET")
        if not shutil.which(os.getenv("OPENOCD_BINARY", "openocd")):
            missing.append("OpenOCD")
    elif backend == "blackmagic" and not os.getenv("BMP_SERIAL_PORT"):
        missing.append("BMP_SERIAL_PORT")
    if backend != "linkserver" and len(devices) > 1:
        missing.append("disconnect other probes before launching the external backend")
    result["status"] = "blocked" if missing else "selected"
    return result
