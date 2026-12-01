# -*- coding: utf-8 -*-
"""محوّل WSGI عشان السيستم يشتغل على الاستضافة (مثل PythonAnywhere).
الاستضافة بتستدعي application(environ, start_response) لكل طلب."""
import io, os, sys
from email.message import Message

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import main as appmain

appmain.init_db()

_REASONS = {200: "OK", 303: "See Other", 400: "Bad Request", 404: "Not Found", 500: "Internal Server Error", 503: "Service Unavailable"}


def application(environ, start_response):
    try:
        body = environ["wsgi.input"].read(int(environ.get("CONTENT_LENGTH") or 0))
    except (TypeError, ValueError):
        body = b""
    h = appmain.App.__new__(appmain.App)  # بدون تهيئة سوكيت
    h._is_wsgi = True
    h.path = environ.get("PATH_INFO", "/") or "/"
    if environ.get("QUERY_STRING"):
        h.path += "?" + environ["QUERY_STRING"]
    hdrs = Message()
    for k, v in environ.items():
        if k.startswith("HTTP_"):
            hdrs[k[5:].replace("_", "-").title()] = v
    if environ.get("CONTENT_TYPE"):
        hdrs["Content-Type"] = environ["CONTENT_TYPE"]
    if environ.get("CONTENT_LENGTH"):
        hdrs["Content-Length"] = environ["CONTENT_LENGTH"]
    h.headers = hdrs
    h.rfile = io.BytesIO(body)
    h.wfile = io.BytesIO()
    h.request_version = "HTTP/1.1"
    captured = {"status": "200 OK", "headers": []}

    def send_response(code, message=None):
        captured["status"] = f"{code} {message or _REASONS.get(code, '')}".strip()

    def send_header(k, v):
        captured["headers"].append((k, v))

    h.send_response = send_response
    h.send_header = send_header
    h.end_headers = lambda: None
    h.log_message = lambda *a: None
    try:
        if environ.get("REQUEST_METHOD") == "POST":
            h.do_POST()
        else:
            h.do_GET()
    except Exception:
        import traceback
        traceback.print_exc()
        captured["status"] = "500 Internal Server Error"
        captured["headers"] = [("Content-Type", "text/plain; charset=utf-8")]
        h.wfile = io.BytesIO("خطأ في السيرفر".encode("utf-8"))
    payload = h.wfile.getvalue()
    headers = [(k, v) for k, v in captured["headers"] if k.lower() != "content-length"]
    headers.append(("Content-Length", str(len(payload))))
    start_response(captured["status"], headers)
    return [payload]
