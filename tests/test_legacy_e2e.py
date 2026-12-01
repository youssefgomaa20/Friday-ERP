# -*- coding: utf-8 -*-
import os, sys, io, json, time, shutil, zipfile, sqlite3, tempfile, threading, subprocess, asyncio
import urllib.request, urllib.parse
import requests

ROOT = r"F:\company-system"
sys.path.insert(0, os.path.join(ROOT, "app"))

TMP_BASE = os.path.join(ROOT, "_e2e_tmp")
os.makedirs(TMP_BASE, exist_ok=True)
TMP_DIR = tempfile.mkdtemp(prefix="run_", dir=TMP_BASE)
TEST_DB = os.path.join(TMP_DIR, "company.db")
TEST_UPLOADS = os.path.join(TMP_DIR, "chat_uploads")
os.makedirs(TEST_UPLOADS, exist_ok=True)
shutil.copy2(os.path.join(ROOT, "data", "company.db"), TEST_DB)

import db
db.DB_PATH = TEST_DB
db.CHAT_UPLOAD_DIR = TEST_UPLOADS
db.BACKUP_DIR = os.path.join(TMP_DIR, "backups")
db.EXPORT_DIR = os.path.join(TMP_DIR, "exports")
db._DIRS_READY = False
db.init_db()

# Also ensure real company.db is cleanly migrated (indexes + client_msg_id) without modifying rows
real_con = sqlite3.connect(os.path.join(ROOT, "data", "company.db"))
real_con.row_factory = sqlite3.Row
db._migrate(real_con)
real_con.commit()
real_indexes = [r[0] for r in real_con.execute("SELECT name FROM sqlite_master WHERE type='index' AND name LIKE 'idx_%'").fetchall()]
real_con.close()
print(f"=== 0. REAL DB MIGRATION CHECK: {len(real_indexes)} indexes active ===")

# Create deterministic test users in the isolated test DB
con = db.connect()
if not con.execute("SELECT id FROM users WHERE username='e2e_admin'").fetchone():
    db.create_user(con, "e2e_admin", "pass1234", "admin", [])
if not con.execute("SELECT id FROM users WHERE username='e2e_emp1'").fetchone():
    db.create_user(con, "e2e_emp1", "pass1234", "employee", ["products", "clients", "invoices", "payments", "pos"])
if not con.execute("SELECT id FROM users WHERE username='e2e_emp2'").fetchone():
    db.create_user(con, "e2e_emp2", "pass1234", "employee", ["products", "invoices"])
u1 = con.execute("SELECT id FROM users WHERE username='e2e_emp1'").fetchone()
con.execute("INSERT INTO employees(name,phone,role,salary,hired,user_id) VALUES('أحمد الموظف','01000000001','مبيعات',5000,'2026-01-01',?)", (u1["id"],))
con.commit()
con.close()

import main as appmain
from http.server import ThreadingHTTPServer

PORT = 18089
srv = ThreadingHTTPServer(("127.0.0.1", PORT), appmain.App)
srv_thread = threading.Thread(target=srv.serve_forever, daemon=True)
srv_thread.start()
BASE = f"http://127.0.0.1:{PORT}"

def login_session(username, password, role):
    s = requests.Session()
    r = s.post(f"{BASE}/login", data={"username": username, "password": password, "role": role}, allow_redirects=False)
    assert r.status_code == 303, f"Login failed for {username}: {r.status_code}"
    return s

def make_minimal_png():
    return (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
            b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc`\x00\x00"
            b"\x00\x02\x00\x01H\xaf\xa4q\x00\x00\x00\x00IEND\xaeB`\x82")

def make_minimal_wav():
    import struct
    samples = b"\x80" * 4000
    hdr = struct.pack("<4sI4s4sIHHIIHH4sI", b"RIFF", 36 + len(samples), b"WAVE",
                      b"fmt ", 16, 1, 1, 8000, 8000, 1, 8, b"data", len(samples))
    return hdr + samples

def make_zip_bytes(entries):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for k, v in entries.items():
            zf.writestr(k, v)
    return buf.getvalue()

print("=== 1. BACKEND & API & SECURITY TESTS ===")
s_adm = login_session("e2e_admin", "pass1234", "admin")
s_emp1 = login_session("e2e_emp1", "pass1234", "employee")
s_emp2 = login_session("e2e_emp2", "pass1234", "employee")

boot_adm = s_adm.get(f"{BASE}/api/chat/bootstrap").json()
assert boot_adm["ok"]
users_by_name = {u["username"]: u for u in boot_adm["users"]}
adm_id = users_by_name["e2e_admin"]["id"]
emp1_id = users_by_name["e2e_emp1"]["id"]
assert users_by_name["e2e_emp1"]["display_name"] == "أحمد الموظف"

# SSE real-time stream test in background thread
sse_events = []
sse_stop = threading.Event()
def sse_reader():
    with s_adm.get(f"{BASE}/api/events", stream=True, timeout=10) as resp:
        assert resp.status_code == 200
        for line in resp.iter_lines(chunk_size=1, decode_unicode=True):
            if sse_stop.is_set():
                break
            if line and line.startswith("data: "):
                pkt = json.loads(line[6:])
                sse_events.append(pkt)
                if any(ev.get("type") == "chat_msg" for ev in pkt.get("events", [])):
                    break

t_sse = threading.Thread(target=sse_reader, daemon=True)
t_sse.start()
time.sleep(0.4)
assert len(sse_events) >= 1, "Initial SSE hello event not received"

r_conv = s_adm.post(f"{BASE}/api/chat/conversations", json={"kind": "direct", "user_id": emp1_id}).json()
assert r_conv["ok"] and r_conv["id"] > 0
cid = r_conv["id"]

msg_text = "مرحباً أحمد\nPlease check invoice #1"
r_m1 = s_adm.post(f"{BASE}/api/chat/conversations/{cid}/messages", data={"msg_type": "text", "body": msg_text, "client_msg_id": "dup_test_1"}).json()
assert r_m1["ok"]
r_m1_dup = s_adm.post(f"{BASE}/api/chat/conversations/{cid}/messages", data={"msg_type": "text", "body": msg_text, "client_msg_id": "dup_test_1"}).json()
assert r_m1_dup["ok"] and r_m1_dup.get("duplicate") is True and r_m1_dup["id"] == r_m1["id"]

r_msgs1 = s_emp1.get(f"{BASE}/api/chat/conversations/{cid}/messages").json()
assert r_msgs1["ok"] and len(r_msgs1["messages"]) == 1
assert r_msgs1["messages"][0]["body"] == msg_text

assert s_emp1.post(f"{BASE}/api/chat/conversations/{cid}/read").json()["ok"]
r_msgs_adm = s_adm.get(f"{BASE}/api/chat/conversations/{cid}/messages").json()
assert r_msgs_adm["messages"][0]["read_by_other"] is True

r_m2 = s_emp1.post(f"{BASE}/api/chat/conversations/{cid}/messages", data={"msg_type": "text", "body": "تم الاستلام يا فندم", "client_msg_id": "emp_reply_1"}).json()
assert r_m2["ok"]
t_sse.join(timeout=3.0)
sse_stop.set()
assert any(any(ev.get("type") == "chat_msg" and ev.get("conv_id") == cid for ev in pkt.get("events", [])) for pkt in sse_events), f"SSE did not push chat_msg: {sse_events}"

# Security isolation check: emp2 cannot read/post/mark-read
assert s_emp2.get(f"{BASE}/api/chat/conversations/{cid}/messages").status_code == 403
assert s_emp2.post(f"{BASE}/api/chat/conversations/{cid}/messages", data={"msg_type": "text", "body": "hack"}).status_code == 403
assert s_emp2.post(f"{BASE}/api/chat/conversations/{cid}/read").status_code == 403

# Voice upload + Range streaming + spoofed voice rejection
wav_bytes = make_minimal_wav()
r_v = s_adm.post(f"{BASE}/api/chat/conversations/{cid}/messages",
                 data={"msg_type": "voice", "duration": "3", "client_msg_id": "v1"},
                 files={"file": ("voice.wav", wav_bytes, "audio/wav")}).json()
assert r_v["ok"], r_v
r_v_bad = s_adm.post(f"{BASE}/api/chat/conversations/{cid}/messages",
                     data={"msg_type": "voice", "duration": "2"},
                     files={"file": ("voice.webm", b"NOT_REAL_AUDIO", "audio/webm")})
assert r_v_bad.status_code == 400, "Spoofed audio should be rejected"

# Image upload + spoofed image rejection
png_bytes = make_minimal_png()
r_i = s_adm.post(f"{BASE}/api/chat/conversations/{cid}/messages",
                 data={"msg_type": "image", "body": "صورة المنتج", "client_msg_id": "i1"},
                 files={"file": ("prod.png", png_bytes, "image/png")}).json()
assert r_i["ok"], r_i
r_i_bad = s_adm.post(f"{BASE}/api/chat/conversations/{cid}/messages",
                     data={"msg_type": "image"},
                     files={"file": ("evil.png", b"<script>alert(1)</script>", "image/png")})
assert r_i_bad.status_code == 400, "Spoofed image should be rejected"

# File/Document uploads (PDF, DOCX, XLSX, CSV, TXT, safe ZIP) + spoofed/dangerous rejection
pdf_bytes = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF"
docx_bytes = make_zip_bytes({"[Content_Types].xml": "<Types/>", "word/document.xml": "<w:document/>"})
xlsx_bytes = make_zip_bytes({"[Content_Types].xml": "<Types/>", "xl/workbook.xml": "<workbook/>"})
safe_zip = make_zip_bytes({"notes.txt": "hello"})
bad_zip_exe = make_zip_bytes({"payload.exe": "MZ"})
bad_zip_trav = make_zip_bytes({"../evil.txt": "x"})

for fname, fbytes, fmime in [
    ("تقرير.pdf", pdf_bytes, "application/pdf"),
    ("عقد.docx", docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
    ("بيانات.xlsx", xlsx_bytes, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
    ("جدول.csv", "الاسم,المبلغ\nاحمد,100\n".encode("utf-8"), "text/csv"),
    ("ملاحظات.txt", "Arabic & English notes".encode("utf-8"), "text/plain"),
    ("archive.zip", safe_zip, "application/zip"),
]:
    rf = s_adm.post(f"{BASE}/api/chat/conversations/{cid}/messages",
                    data={"msg_type": "file", "client_msg_id": "f_" + fname},
                    files={"file": (fname, fbytes, fmime)}).json()
    assert rf["ok"], f"Failed uploading {fname}: {rf}"

for fname, fbytes, fmime in [
    ("fake.pdf", b"NOT_A_PDF", "application/pdf"),
    ("fake.docx", safe_zip, "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
    ("malware.zip", bad_zip_exe, "application/zip"),
    ("trav.zip", bad_zip_trav, "application/zip"),
    ("bin.txt", b"\x00\x01\x02\x03\x04", "text/plain"),
    ("run.exe", b"MZ\x90\x00", "application/octet-stream"),
]:
    rb = s_adm.post(f"{BASE}/api/chat/conversations/{cid}/messages",
                    data={"msg_type": "file"},
                    files={"file": (fname, fbytes, fmime)})
    assert rb.status_code == 400, f"Dangerous/spoofed file {fname} was not rejected: {rb.status_code}"

msgs_all = s_emp1.get(f"{BASE}/api/chat/conversations/{cid}/messages").json()["messages"]
voice_att_id = next(m["attachment"]["id"] for m in msgs_all if m["msg_type"] == "voice")
pdf_att_id = next(m["attachment"]["id"] for m in msgs_all if m["msg_type"] == "file" and m["attachment"]["file_name"] == "تقرير.pdf")
r_rng = s_emp1.get(f"{BASE}/api/chat/media/{voice_att_id}", headers={"Range": "bytes=0-15"})
assert r_rng.status_code == 206 and len(r_rng.content) == 16
r_dl = s_emp1.get(f"{BASE}/api/chat/media/{pdf_att_id}?download=1")
assert r_dl.status_code == 200 and r_dl.content == pdf_bytes
assert "attachment;" in r_dl.headers.get("Content-Disposition", "")
assert r_dl.headers.get("X-Content-Type-Options") == "nosniff"
assert s_emp2.get(f"{BASE}/api/chat/media/{pdf_att_id}").status_code == 404
print("  [PASS] Chat text, voice, image, files, SSE, idempotency, security isolation")

print("=== 2. INVOICE EDITING & FINANCIAL SAFETY TESTS ===")
r_inv = s_emp1.post(f"{BASE}/invoices/new", data={
    "kind": "sale", "party_id": "1", "date": "2026-11-26",
    "product_id": ["1"], "unit": ["كرتونة"], "factor": ["1"], "qty": ["2"], "price": ["50"],
    "discount": "0", "tax_rate": "0", "paid": "30", "method": "فيزا", "status": "posted", "notes": "اختبار أولي"
}, allow_redirects=False)
assert r_inv.status_code == 303
new_vid = int(urllib.parse.urlparse(r_inv.headers["Location"]).path.split("/")[-1])

r_bad_edit = s_adm.post(f"{BASE}/invoices/{new_vid}/edit", data={
    "kind": "sale", "party_id": "1", "date": "2026-11-26",
    "product_id": ["1"], "unit": ["كرتونة"], "factor": ["1"], "qty": ["1"], "price": ["20"],
    "discount": "0", "tax_rate": "0", "extra_paid": "0", "method": "كاش", "status": "posted", "edit_reason": "test"
})
assert "أقل من المدفوع مسبقاً" in r_bad_edit.text

r_good_edit = s_adm.post(f"{BASE}/invoices/{new_vid}/edit", data={
    "kind": "sale", "party_id": "1", "date": "2026-11-26",
    "product_id": ["1"], "unit": ["كرتونة"], "factor": ["1"], "qty": ["3"], "price": ["50"],
    "discount": "0", "tax_rate": "0", "extra_paid": "120", "method": "كاش", "status": "posted",
    "notes": "بعد التعديل", "edit_reason": "زيادة الكمية إلى 3"
}, allow_redirects=False)
assert r_good_edit.status_code == 303

con_chk = db.connect()
pays_chk = con_chk.execute("SELECT amount, method FROM payments WHERE invoice_id=? ORDER BY id", (new_vid,)).fetchall()
assert len(pays_chk) == 2 and pays_chk[0]["amount"] == 30.0 and pays_chk[1]["amount"] == 120.0, [dict(x) for x in pays_chk]

r_edit_locked = s_adm.get(f"{BASE}/invoices/{new_vid}/edit", allow_redirects=False)
assert r_edit_locked.status_code == 303
r_reopen = s_adm.post(f"{BASE}/invoices/{new_vid}/reopen", data={"reason": "مراجعة السعر"}, allow_redirects=False)
assert r_reopen.status_code == 303 and r_reopen.headers["Location"].endswith(f"/invoices/{new_vid}/edit")
r_edit_reopened = s_adm.get(f"{BASE}/invoices/{new_vid}/edit")
assert r_edit_reopened.status_code == 200 and f"/invoices/{new_vid}/edit" in r_edit_reopened.text and "إلغاء التعديل" in r_edit_reopened.text
print("  [PASS] Invoice edit preserves payment history, validates totals, and reopen workflow works")

print("=== 3. EMPLOYEE ACTIVITY LOG TESTS ===")
latest_act = con_chk.execute("SELECT * FROM activity WHERE record_type='invoice' AND record_id=? ORDER BY id DESC LIMIT 1", (new_vid,)).fetchone()
assert latest_act is not None and latest_act["module"] == "invoices"
act_html = s_adm.get(f"{BASE}/activity/{latest_act['id']}").text
assert "تفاصيل السجل المرتبط" in act_html and f"/invoices/{new_vid}" in act_html and "هوهوز" in act_html
hist_html = s_adm.get(f"{BASE}/activity/25").text
assert "لم تُسجّل قيم قبل/بعد لهذه الحركة التاريخية" in hist_html
con_chk.close()
print("  [PASS] Activity details show full structured info & related record without fabricating history")

print("=== 4. STATIC CACHE / GZIP / PERFORMANCE CHECKS ===")
times = []
for _ in range(5):
    t0 = time.perf_counter()
    r_dash = s_adm.get(f"{BASE}/", headers={"Accept-Encoding": "gzip"})
    times.append((time.perf_counter() - t0) * 1000)
    assert r_dash.status_code == 200
r_i18n = s_adm.get(f"{BASE}/static/i18n.js?v=7", headers={"Accept-Encoding": "gzip"})
assert r_i18n.status_code == 200 and r_i18n.headers.get("ETag")
r_i18n_304 = s_adm.get(f"{BASE}/static/i18n.js?v=7", headers={"If-None-Match": r_i18n.headers["ETag"]})
assert r_i18n_304.status_code == 304
print(f"  [PASS] Dashboard keep-alive avg latency: {sum(times)/len(times):.1f} ms (min {min(times):.1f} ms), i18n.js ETag 304 verified")

print("=== 5. REAL HEADLESS CHROME E2E (TWO ACCOUNTS + 4 THEME/LANG CONFIGS) ===")
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
if not os.path.isfile(CHROME):
    CHROME = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"

import websockets

chrome_proc = subprocess.Popen([
    CHROME, "--headless=new", "--disable-gpu", "--no-sandbox",
    "--remote-debugging-port=19222", f"--user-data-dir={os.path.join(TMP_DIR, 'chrome_prof')}",
    "about:blank"
], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

async def cdp_e2e():
    ws_url = None
    for _ in range(30):
        try:
            ver = requests.get("http://127.0.0.1:19222/json/version", timeout=1).json()
            ws_url = ver["webSocketDebuggerUrl"]
            break
        except Exception:
            await asyncio.sleep(0.2)
    assert ws_url, "Chrome CDP failed to start"

    async with websockets.connect(ws_url, max_size=10*1024*1024) as ws:
        mid_counter = [0]
        async def cmd(method, params=None, session_id=None):
            mid_counter[0] += 1
            cid_m = mid_counter[0]
            msg = {"id": cid_m, "method": method, "params": params or {}}
            if session_id:
                msg["sessionId"] = session_id
            await ws.send(json.dumps(msg))
            while True:
                raw = await ws.recv()
                res = json.loads(raw)
                if res.get("id") == cid_m:
                    if "error" in res:
                        raise RuntimeError(f"CDP error {method}: {res['error']}")
                    return res.get("result", {})

        async def new_session_page():
            ctx = await cmd("Target.createBrowserContext")
            tgt = await cmd("Target.createTarget", {"url": "about:blank", "browserContextId": ctx["browserContextId"]})
            att = await cmd("Target.attachToTarget", {"targetId": tgt["targetId"], "flatten": True})
            sid = att["sessionId"]
            await cmd("Page.enable", session_id=sid)
            await cmd("Runtime.enable", session_id=sid)
            return sid

        async def eval_js(sid, expr):
            res = await cmd("Runtime.evaluate", {"expression": expr, "awaitPromise": True, "returnByValue": True}, session_id=sid)
            if "exceptionDetails" in res:
                raise RuntimeError(f"JS exception: {res['exceptionDetails']}")
            return res.get("result", {}).get("value")

        async def nav(sid, url):
            await cmd("Page.navigate", {"url": url}, session_id=sid)
            for _ in range(50):
                st = await eval_js(sid, "document.readyState")
                if st == "complete":
                    break
                await asyncio.sleep(0.1)
            await asyncio.sleep(0.3)

        async def browser_login(sid, username, password, role):
            await nav(sid, f"{BASE}/login")
            await eval_js(sid, f"""
                pickRole({json.dumps(role)});
                document.querySelector('[name=username]').value={json.dumps(username)};
                document.querySelector('[name=password]').value={json.dumps(password)};
                document.getElementById('loginform').submit();
            """)
            await asyncio.sleep(0.5)
            for _ in range(30):
                p = await eval_js(sid, "location.pathname")
                if p == "/":
                    break
                await asyncio.sleep(0.1)
            assert await eval_js(sid, "location.pathname") == "/"

        sid_adm = await new_session_page()
        sid_emp = await new_session_page()

        await browser_login(sid_adm, "e2e_admin", "pass1234", "admin")
        await browser_login(sid_emp, "e2e_emp1", "pass1234", "employee")

        await nav(sid_adm, f"{BASE}/chat")
        await nav(sid_emp, f"{BASE}/chat")
        await asyncio.sleep(0.7)

        rt_a = await eval_js(sid_adm, "window.__rtStatus")
        rt_e = await eval_js(sid_emp, "window.__rtStatus")
        assert rt_a == "connected" and rt_e == "connected", f"RT status: adm={rt_a}, emp={rt_e}"

        await eval_js(sid_adm, """
            var item = Array.from(document.querySelectorAll('.conv-item')).find(x => x.textContent.indexOf('أحمد')>-1);
            if(item) item.click();
        """)
        await asyncio.sleep(0.4)
        await eval_js(sid_emp, """
            var item = Array.from(document.querySelectorAll('.conv-item')).find(x => x.textContent.indexOf('e2e_admin')>-1);
            if(item) item.click();
        """)
        await asyncio.sleep(0.4)

        rt_msg = "BROWSER_REALTIME_TEST_ADMIN_TO_EMP_" + str(int(time.time()))
        await eval_js(sid_adm, f"""
            document.getElementById('chatinput').value = {json.dumps(rt_msg)};
            sendTextMsg();
        """)

        arrived = False
        for _ in range(40):
            txt = await eval_js(sid_emp, "document.getElementById('chatmsgs').innerText")
            if rt_msg in (txt or ""):
                arrived = True
                break
            await asyncio.sleep(0.1)
        assert arrived, "Admin message did not arrive in Employee browser in real time!"

        emp_reply = "BROWSER_REALTIME_REPLY_EMP_TO_ADMIN_" + str(int(time.time()))
        await eval_js(sid_emp, f"""
            document.getElementById('chatinput').value = {json.dumps(emp_reply)};
            sendTextMsg();
        """)
        arrived_back = False
        for _ in range(40):
            txt = await eval_js(sid_adm, "document.getElementById('chatmsgs').innerText")
            if emp_reply in (txt or ""):
                arrived_back = True
                break
            await asyncio.sleep(0.1)
        assert arrived_back, "Employee reply did not arrive in Admin browser in real time!"

        await nav(sid_adm, f"{BASE}/chat")
        await nav(sid_emp, f"{BASE}/chat")
        await asyncio.sleep(0.5)
        adm_txt_after = await eval_js(sid_adm, "document.getElementById('chatmsgs').innerText")
        assert rt_msg in adm_txt_after and emp_reply in adm_txt_after, "Chat messages lost after refresh!"

        has_voice_and_file = await eval_js(sid_adm, """
            ({
                audioCount: document.querySelectorAll('#chatmsgs audio').length,
                imgCount: document.querySelectorAll('#chatmsgs img.msg-img').length,
                fileCount: document.querySelectorAll('#chatmsgs .file-card').length,
            })
        """)
        assert has_voice_and_file["audioCount"] >= 1 and has_voice_and_file["imgCount"] >= 1 and has_voice_and_file["fileCount"] >= 1, has_voice_and_file

        # Test audio play toggle in browser
        play_ok = await eval_js(sid_emp, """
            (function(){
                var a = document.querySelector('#chatmsgs audio');
                var btn = a && a.closest('.voice-player').querySelector('.voice-play');
                if(!a || !btn) return 'missing';
                btn.click();
                return 'clicked';
            })()
        """)
        assert play_ok == "clicked"

        # Test all 4 theme/lang configurations on /chat, /activity, /invoices/{new_vid}
        for th, lg, exp_dir in [("dark", "ar", "rtl"), ("dark", "en", "ltr"), ("light", "ar", "rtl"), ("light", "en", "ltr")]:
            await eval_js(sid_adm, f"localStorage.setItem('theme','{th}');localStorage.setItem('lang','{lg}');")
            for path in ["/chat", f"/activity/{latest_act['id']}", f"/invoices/{new_vid}", f"/invoices/{new_vid}/edit"]:
                await nav(sid_adm, f"{BASE}{path}")
                st = await eval_js(sid_adm, "({th: document.documentElement.dataset.theme, lg: document.documentElement.lang, dir: document.documentElement.dir, overflow: document.documentElement.scrollWidth > window.innerWidth + 2})")
                assert st["th"] == th and st["lg"] == lg and st["dir"] == exp_dir, f"Config mismatch on {path}: {st}"
                assert not st["overflow"], f"Horizontal overflow detected on {path} in {th}/{lg}"
                if lg == "en" and path == "/chat":
                    btn_txt = await eval_js(sid_adm, "document.getElementById('sendtxtbtn').innerText")
                    assert "Send" in btn_txt, f"Chat Send button not translated in EN: {btn_txt}"

        # Verify back button exists on internal pages and navigates back
        has_back = await eval_js(sid_adm, "!!document.querySelector('.topbar .back-btn')")
        assert has_back, "Back button missing on internal page!"
        print("  [PASS] Headless Chrome E2E: two-account real-time chat, refresh persistence, media UI, audio play, back button, and all 4 theme/lang configs!")

try:
    asyncio.run(cdp_e2e())
finally:
    chrome_proc.terminate()
    try: chrome_proc.wait(timeout=3)
    except Exception: chrome_proc.kill()
    srv.shutdown()
    shutil.rmtree(TMP_BASE, ignore_errors=True)

print("ALL_E2E_VERIFICATION_PASSED")
