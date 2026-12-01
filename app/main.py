# -*- coding: utf-8 -*-
"""التشغيل الرئيسي: سيرفر النظام. شغّل الملف ده وبس: python app/main.py"""
import os, sys, json, gzip, hashlib, webbrowser, urllib.parse, threading
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from http.cookies import SimpleCookie

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config
import db
from db import init_db, backup_db
from ui import layout, I18N_CLIENT_JS
from routes import get_routes, post_routes

SESSIONS = {}
PORT = config.PORT


def fnum(v, d=0.0):
    try:
        return float(str(v).replace(",", "")) if v not in (None, "") else d
    except (TypeError, ValueError):
        return d


class App(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    # ---------- helpers ----------
    def user(self):
        c = SimpleCookie(self.headers.get("Cookie", ""))
        tok = c.get("sid")
        if not tok or not tok.value:
            return None
        u = SESSIONS.get(tok.value)
        if u is None:
            u = db.load_session(tok.value)
            if u is not None:
                SESSIONS[tok.value] = u
        return u

    def _ensure_post_body_handled(self):
        if getattr(self, "command", "") != "POST" or getattr(self, "_body_consumed", False):
            return []
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except (TypeError, ValueError):
            n = 0
        if n <= 0:
            self._body_consumed = True
            return []
        if n <= 65536:
            try:
                self.rfile.read(n)
                self._body_consumed = True
                return []
            except Exception:
                pass
        self.close_connection = True
        return [("Connection", "close")]

    def _send_compressed(self, b, ctype, status=200, extra_headers=None):
        post_hdrs = self._ensure_post_body_handled()
        ae = self.headers.get("Accept-Encoding", "")
        use_gz = ("gzip" in ae.lower()) and len(b) >= 1024
        payload = gzip.compress(b, compresslevel=5) if use_gz else b
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        if use_gz:
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Vary", "Accept-Encoding")
        for k, v in post_hdrs:
            self.send_header(k, v)
        if extra_headers:
            for k, v in extra_headers:
                self.send_header(k, v)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def send_html(self, html, status=200):
        self._send_compressed(html.encode("utf-8"), "text/html; charset=utf-8", status)

    def send_json(self, obj, status=200):
        b = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self._send_compressed(b, "application/json; charset=utf-8", status, [("Cache-Control", "no-store")])

    def redirect(self, path):
        post_hdrs = self._ensure_post_body_handled()
        self.send_response(303)
        self.send_header("Location", urllib.parse.quote(path, safe="/:?=&%#"))
        for k, v in post_hdrs:
            self.send_header(k, v)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def parse_qs(self):
        q = urllib.parse.urlparse(self.path).query
        return {k: v[0] for k, v in urllib.parse.parse_qs(q).items()}

    def _read_body(self, max_bytes=12 * 1024 * 1024):
        self._body_too_large = False
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0:
            self._body_consumed = True
            return b""
        if n > max_bytes:
            self._body_too_large = True
            return b""
        data = self.rfile.read(n)
        self._body_consumed = True
        return data

    def parse_form(self):
        raw = self._read_body().decode("utf-8", errors="replace")
        parsed = urllib.parse.parse_qs(raw)
        return {k: v for k, v in parsed.items()}

    def parse_json(self):
        raw = self._read_body()
        if not raw:
            return {}
        try:
            return json.loads(raw.decode("utf-8"))
        except ValueError:
            return {}

    def path_parts(self):
        p = urllib.parse.urlparse(self.path).path
        return [x for x in p.split("/") if x != ""]

    def gate(self, u, perm):
        if not db.can(u, perm):
            self.send_html(layout("غير مسموح", '<div class="msg err"><span>صفحة غير مسموحة لحسابك</span></div>', u))
            return False
        return True

    def _perm_for_link(self, u, link):
        if not link:
            return True
        path = urllib.parse.urlparse(link).path
        segs = [s for s in path.split("/") if s]
        if not segs:
            return True
        head = segs[0]
        perm_map = {
            "products": "products",
            "catalog": "products",
            "clients": "clients",
            "suppliers": "suppliers",
            "pos": "pos",
            "invoices": "invoices",
            "payments": "payments",
            "debts": "payments",
            "expenses": "expenses",
            "reports": "reports",
            "analytics": "analytics",
            "users": "users",
            "activity": "activity",
            "recovery": "recovery",
            "performance": "reports",
            "goals": "goals_manage",
            "ask": "ai_search",
        }
        if head == "employees":
            return db.can(u, "employees") or bool(u.get("employee_id"))
        if head in perm_map:
            return db.can(u, perm_map[head])
        return True

    # ---------- Static ----------
    STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
    STATIC_TYPES = {
        ".png": "image/png",
        ".json": "application/manifest+json",
        ".js": "text/javascript; charset=utf-8",
        ".css": "text/css; charset=utf-8",
        ".svg": "image/svg+xml",
        ".ico": "image/x-icon",
    }

    _I18N_BYTES = None
    _I18N_ETAG = None

    def serve_static(self, name):
        name = os.path.basename(name)
        if name == "i18n.js":
            if App._I18N_BYTES is None:
                App._I18N_BYTES = I18N_CLIENT_JS.encode("utf-8")
                App._I18N_ETAG = f'"{hashlib.md5(App._I18N_BYTES).hexdigest()[:12]}"'
            if self.headers.get("If-None-Match") == App._I18N_ETAG:
                self.send_response(304)
                self.send_header("ETag", App._I18N_ETAG)
                self.send_header("Cache-Control", "public, max-age=86400")
                self.end_headers()
                return
            self._send_compressed(
                App._I18N_BYTES, "text/javascript; charset=utf-8", 200,
                [("Cache-Control", "public, max-age=86400"), ("ETag", App._I18N_ETAG)],
            )
            return
        path = os.path.join(self.STATIC_DIR, name)
        if not os.path.isfile(path):
            self.send_html("not found", 404)
            return
        st = os.stat(path)
        etag = f'"{int(st.st_mtime)}-{st.st_size}"'
        if name != "sw.js" and self.headers.get("If-None-Match") == etag:
            self.send_response(304)
            self.send_header("ETag", etag)
            self.send_header("Cache-Control", "public, max-age=86400")
            self.end_headers()
            return
        ext = os.path.splitext(name)[1].lower()
        with open(path, "rb") as f:
            b = f.read()
        hdrs = [("Cache-Control", "public, max-age=86400"), ("ETag", etag)]
        if name == "sw.js":
            hdrs = [("Service-Worker-Allowed", "/"), ("Cache-Control", "no-cache")]
        ctype = self.STATIC_TYPES.get(ext, "application/octet-stream")
        if ext in (".css", ".js", ".svg", ".json"):
            self._send_compressed(b, ctype, 200, hdrs)
        else:
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            for k, v in hdrs:
                self.send_header(k, v)
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

    def do_GET(self):
        get_routes.handle_get(self, SESSIONS)

    def do_POST(self):
        post_routes.handle_post(self, SESSIONS, fnum)


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def handle_error(self, request, client_address):
        ex = sys.exc_info()[1]
        if isinstance(ex, (ConnectionResetError, ConnectionAbortedError, BrokenPipeError, TimeoutError)):
            return
        super().handle_error(request, client_address)


def run(open_browser=True):
    for stream in (sys.stdout, sys.stderr):
        try:
            if hasattr(stream, "reconfigure"):
                stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    init_db()
    backup_db()
    host = config.HOST if config.HOST else "127.0.0.1"
    url = f"http://localhost:{PORT}"
    pid_file = os.path.join(config.DATA_DIR, "erp_server.pid")
    try:
        os.makedirs(config.DATA_DIR, exist_ok=True)
        with open(pid_file, "w", encoding="utf-8") as pf:
            pf.write(str(os.getpid()))
    except OSError:
        pass
    print("=" * 50)
    print("  نظام إدارة الشركة (Friday ERP) شغال الآن")
    print(f"  افتح المتصفح على: {url}")
    print("  لإيقاف النظام: اقفل النافذة دي أو شغّل scripts/stop_erp.py")
    print("=" * 50)
    if open_browser and os.environ.get("FRIDAY_NO_BROWSER") != "1":
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        _Server((host, PORT), App).serve_forever()
    finally:
        try:
            if os.path.isfile(pid_file):
                with open(pid_file, "r", encoding="utf-8") as pf:
                    if pf.read().strip() == str(os.getpid()):
                        os.remove(pid_file)
        except OSError:
            pass


if __name__ == "__main__":
    run()
