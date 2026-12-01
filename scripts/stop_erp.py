# -*- coding: utf-8 -*-
"""Clean shutdown script for Friday ERP background server."""
import os
import sys
import signal
import subprocess

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_DIR = os.path.join(ROOT_DIR, "app")
DATA_DIR = os.environ.get("FRIDAY_DATA_DIR") or os.path.join(ROOT_DIR, "data")
PID_FILE = os.path.join(DATA_DIR, "erp_server.pid")

sys.path.insert(0, APP_DIR)
import config  # noqa: E402


def _find_listening_pid_on_port(port):
    if os.name != "nt":
        return None
    try:
        out = subprocess.check_output(
            ["powershell", "-NoProfile", "-Command",
             f"(Get-NetTCPConnection -LocalPort {int(port)} -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty OwningProcess)"],
            text=True, timeout=5
        ).strip()
        return int(out) if out.isdigit() else None
    except Exception:
        return None


def stop_server():
    pid = None
    if os.path.isfile(PID_FILE):
        try:
            with open(PID_FILE, "r", encoding="utf-8") as f:
                pid = int(f.read().strip())
        except Exception:
            pid = None

    if not pid:
        pid = _find_listening_pid_on_port(config.PORT)

    if not pid:
        try:
            if os.path.isfile(PID_FILE):
                os.remove(PID_FILE)
        except OSError:
            pass
        print("NO_RUNNING_SERVER")
        return 0

    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)
    else:
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass

    try:
        os.remove(PID_FILE)
    except OSError:
        pass
    print(f"STOPPED pid={pid}")
    return 0


if __name__ == "__main__":
    sys.exit(stop_server())
