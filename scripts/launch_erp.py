# -*- coding: utf-8 -*-
"""Smart single-instance launcher for Friday ERP desktop shortcut."""
import os
import sys
import time
import socket
import subprocess
import urllib.request
import urllib.error
import webbrowser

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_DIR = os.path.join(ROOT_DIR, "app")
MAIN_PY = os.path.join(APP_DIR, "main.py")
DATA_DIR = os.environ.get("FRIDAY_DATA_DIR") or os.path.join(ROOT_DIR, "data")
LOG_DIR = os.environ.get("FRIDAY_LOG_DIR") or os.path.join(ROOT_DIR, "logs")
PID_FILE = os.path.join(DATA_DIR, "erp_server.pid")
LOG_FILE = os.path.join(LOG_DIR, "erp_server.log")

sys.path.insert(0, APP_DIR)
import config  # noqa: E402

HOST = config.HOST if config.HOST not in ("0.0.0.0", "") else "127.0.0.1"
PORT = config.PORT
URL = f"http://localhost:{PORT}"
PROBE_URL = f"http://{HOST}:{PORT}/login"


def _show_error(title, msg):
    sys.stderr.write(f"{title}: {msg}\n")
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, str(msg), str(title), 0x10)
        except Exception:
            pass


def _is_port_open(host, port, timeout=0.6):
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _is_erp_ready():
    try:
        with urllib.request.urlopen(PROBE_URL, timeout=1.5) as resp:
            return resp.status in (200, 302, 303)
    except urllib.error.HTTPError as e:
        return e.code in (200, 302, 303)
    except Exception:
        return False


def _pid_alive(pid):
    if not pid or pid <= 0:
        return False
    if os.name == "nt":
        try:
            import ctypes
            PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
            h = ctypes.windll.kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
            if not h:
                return False
            code = ctypes.c_ulong()
            ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code))
            ctypes.windll.kernel32.CloseHandle(h)
            return code.value == 259  # STILL_ACTIVE
        except Exception:
            return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _read_pid():
    try:
        with open(PID_FILE, "r", encoding="utf-8") as f:
            return int(f.read().strip())
    except Exception:
        return None


def _write_pid(pid):
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(PID_FILE, "w", encoding="utf-8") as f:
        f.write(str(pid))


def _choose_python_exe():
    exe = sys.executable
    if os.name == "nt" and os.path.basename(exe).lower() == "python.exe":
        pw = os.path.join(os.path.dirname(exe), "pythonw.exe")
        if os.path.isfile(pw):
            return pw
    return exe


def main():
    no_browser = "--no-browser" in sys.argv or os.environ.get("FRIDAY_NO_BROWSER") == "1"

    # 1. Single-instance check: already running & ready -> just open browser
    if _is_erp_ready():
        if not no_browser:
            webbrowser.open(URL)
        print(f"ALREADY_RUNNING {URL}")
        return 0

    existing_pid = _read_pid()
    if existing_pid and _pid_alive(existing_pid):
        # Process is starting up; wait briefly for readiness
        for _ in range(30):
            if _is_erp_ready():
                if not no_browser:
                    webbrowser.open(URL)
                print(f"ALREADY_RUNNING {URL}")
                return 0
            time.sleep(0.25)

    if _is_port_open(HOST, PORT):
        _show_error(
            "Friday ERP - تعارض منفذ",
            f"المنفذ {PORT} مستخدم حالياً بواسطة برنامج آخر ولا يستجيب كـ Friday ERP.",
        )
        return 1

    # 2. Start ERP server cleanly without console window flash
    os.makedirs(LOG_DIR, exist_ok=True)
    os.makedirs(DATA_DIR, exist_ok=True)
    env = os.environ.copy()
    env["FRIDAY_NO_BROWSER"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"

    py_exe = _choose_python_exe()
    log_fp = open(LOG_FILE, "a", encoding="utf-8")
    popen_kw = {
        "cwd": ROOT_DIR,
        "env": env,
        "stdin": subprocess.DEVNULL,
        "stdout": log_fp,
        "stderr": log_fp,
    }
    if os.name == "nt":
        CREATE_NEW_PROCESS_GROUP = 0x00000200
        CREATE_NO_WINDOW = 0x08000000
        popen_kw["creationflags"] = CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW
    else:
        popen_kw["start_new_session"] = True

    try:
        proc = subprocess.Popen([py_exe, MAIN_PY], **popen_kw)
    finally:
        log_fp.close()
    _write_pid(proc.pid)

    # 3. Wait until server is actually ready before opening browser
    ready = False
    for _ in range(60):  # up to 15 seconds
        if proc.poll() is not None:
            break
        if _is_erp_ready():
            ready = True
            break
        time.sleep(0.25)

    if not ready:
        if proc.poll() is None:
            try:
                proc.terminate()
            except Exception:
                pass
        try:
            if os.path.isfile(PID_FILE):
                os.remove(PID_FILE)
        except OSError:
            pass
        try:
            with open(LOG_FILE, "r", encoding="utf-8", errors="replace") as lf:
                tail = "".join(lf.readlines()[-12:])
        except Exception:
            tail = ""
        _show_error(
            "Friday ERP - خطأ في التشغيل",
            f"تعذر تشغيل خادم النظام على {URL}.\nراجع ملف السجل:\n{LOG_FILE}\n\n{tail}",
        )
        return 1

    if not no_browser:
        webbrowser.open(URL)
    print(f"STARTED pid={proc.pid} url={URL}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
