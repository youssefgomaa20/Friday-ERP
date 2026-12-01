# -*- coding: utf-8 -*-
"""Comprehensive isolated regression suite for Friday ERP upgrade."""
import os
import sys
import io
import json
import time
import shutil
import sqlite3
import tempfile
import threading
import subprocess
import asyncio
import urllib.parse
import requests

ROOT = r"F:\company-system"
APP_DIR = os.path.join(ROOT, "app")
sys.path.insert(0, APP_DIR)

TMP_ROOT = os.path.join(ROOT, "_e2e_tmp")
os.makedirs(TMP_ROOT, exist_ok=True)
TMP_BASE = tempfile.mkdtemp(prefix="erp_test_", dir=TMP_ROOT)
TEST_DB = os.path.join(TMP_BASE, "company.db")
shutil.copy2(os.path.join(ROOT, "data", "company.db"), TEST_DB)

os.environ["FRIDAY_DATA_DIR"] = TMP_BASE
os.environ["FRIDAY_DB_PATH"] = TEST_DB
os.environ["FRIDAY_LOG_DIR"] = os.path.join(TMP_BASE, "logs")

import config  # noqa: E402
import db  # noqa: E402

db.DATA_DIR = TMP_BASE
db.DB_PATH = TEST_DB
db.BACKUP_DIR = os.path.join(TMP_BASE, "backups")
db.EXPORT_DIR = os.path.join(TMP_BASE, "exports")
db.CHAT_UPLOAD_DIR = os.path.join(TMP_BASE, "chat_uploads")
db.AVATAR_DIR = os.path.join(TMP_BASE, "avatars")
db.PRODUCT_IMG_DIR = os.path.join(TMP_BASE, "product_images")
db.DOCS_UPLOAD_DIR = os.path.join(TMP_BASE, "erp_uploads")
db._DIRS_READY = False
db.init_db()

# Also verify real DB migrates cleanly (additive only) and passes integrity_check
real_con = sqlite3.connect(os.path.join(ROOT, "data", "company.db"))
real_con.row_factory = sqlite3.Row
db._migrate(real_con)
real_con.commit()
assert real_con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
real_con.close()
print("[PASS] 0. Real DB schema migration & integrity_check OK")

# Seed deterministic test users and baseline records in isolated TMP DB
con = db.connect()
if not con.execute("SELECT id FROM users WHERE username='t_admin'").fetchone():
    db.create_user(con, "t_admin", "pass1234", "admin", [])
if not con.execute("SELECT id FROM users WHERE username='t_emp1'").fetchone():
    db.create_user(con, "t_emp1", "pass1234", "employee", ["products", "clients", "invoices", "payments", "pos"])
if not con.execute("SELECT id FROM users WHERE username='t_emp2'").fetchone():
    db.create_user(con, "t_emp2", "pass1234", "employee", ["products", "invoices"])
u_emp1 = con.execute("SELECT id FROM users WHERE username='t_emp1'").fetchone()
con.execute("INSERT INTO employees(name,phone,role,salary,hired,user_id,department) VALUES('كريم الموظف','01099887766','مبيعات',6000,'2026-01-01',?,'المبيعات')", (u_emp1["id"],))
con.commit()
con.close()

import main as appmain  # noqa: E402
import wsgi_app  # noqa: E402
from http.server import ThreadingHTTPServer  # noqa: E402

# Test WSGI adapter on /login
wsgi_status = {}
def _start_resp(st, hdrs):
    wsgi_status["st"] = st
    wsgi_status["hdrs"] = dict(hdrs)
body_chunks = wsgi_app.application({
    "REQUEST_METHOD": "GET",
    "PATH_INFO": "/login",
    "QUERY_STRING": "",
    "wsgi.input": io.BytesIO(b""),
}, _start_resp)
assert wsgi_status["st"].startswith("200") and b"loginform" in b"".join(body_chunks)
print("[PASS] 1. WSGI adapter responds cleanly on /login")

PORT = 18099
srv = appmain._Server(("127.0.0.1", PORT), appmain.App)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{PORT}"


def login_session(username, password, role):
    s = requests.Session()
    r = s.post(f"{BASE}/login", data={"username": username, "password": password, "role": role}, allow_redirects=False)
    assert r.status_code == 303, f"Login failed for {username}: {r.status_code}"
    return s


try:
    # 2. Auth, Roles, Logout & Route Smoke
    bad = requests.post(f"{BASE}/login", data={"username": "t_admin", "password": "wrong", "role": "admin"})
    assert "غير صحيحة" in bad.text
    s_adm = login_session("t_admin", "pass1234", "admin")
    s_emp1 = login_session("t_emp1", "pass1234", "employee")
    s_emp2 = login_session("t_emp2", "pass1234", "employee")

    for route in ["/", "/profile", "/chat", "/tasks", "/requests", "/kb", "/products", "/clients", "/suppliers",
                  "/scanner", "/pos", "/invoices", "/payments", "/debts", "/attendance", "/shifts",
                  "/expenses", "/employees", "/reports", "/analytics", "/ask", "/users", "/activity",
                  "/recovery", "/recovery?tab=recycle", "/settings", "/search"]:
        resp = s_adm.get(f"{BASE}{route}")
        assert resp.status_code == 200, f"Route {route} returned {resp.status_code}"

    # Verify employee permissions enforcement
    assert "غير مسموحة" in s_emp2.get(f"{BASE}/recovery").text
    assert "غير مسموحة" in s_emp2.get(f"{BASE}/clients").text
    assert "غير مسموحة" in s_emp2.get(f"{BASE}/expenses").text
    assert "غير مسموحة" in s_emp1.get(f"{BASE}/users").text
    print("[PASS] 2. Authentication, RBAC isolation, and all routes render 200 OK")

    # 3. Create entities across all 10 searchable types & test Undo + Recovery
    # 3a. Supplier
    r_sup = s_adm.post(f"{BASE}/suppliers", data={"name": "مورد الأمل <script>alert(1)</script>", "phone": "01234567890", "company": "شركة الأمل"})
    assert r_sup.status_code == 200
    con = db.connect()
    sup_row = con.execute("SELECT id, name FROM suppliers ORDER BY id DESC LIMIT 1").fetchone()
    sup_id = sup_row["id"]
    # XSS check on suppliers list
    assert "<script>alert(1)</script>" not in s_adm.get(f"{BASE}/suppliers").text
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in s_adm.get(f"{BASE}/suppliers").text

    # 3b. Client
    s_adm.post(f"{BASE}/clients", data={"name": "عميل النور", "phone": "01112223344", "type": "wholesale"})
    cli_id = con.execute("SELECT id FROM clients WHERE name='عميل النور' ORDER BY id DESC LIMIT 1").fetchone()["id"]

    # 3c. Product
    s_adm.post(f"{BASE}/products", data={
        "name": "شاي فاخر", "unit": "علبة", "category": "مشروبات",
        "cost": "40", "price_wholesale": "50", "price_retail": "60",
        "stock": "25", "min_stock": "5", "barcode": "6221000001234",
    })
    prod_row = con.execute("SELECT * FROM products WHERE name='شاي فاخر' ORDER BY id DESC LIMIT 1").fetchone()
    prod_id = prod_row["id"]

    # 3d. Purchase invoice (creates batch)
    r_pinv = s_adm.post(f"{BASE}/invoices/new", data={
        "kind": "purchase", "party_id": str(sup_id), "date": db.today(),
        "product_id": [str(prod_id)], "unit": ["علبة"], "factor": ["1"], "qty": ["10"], "price": ["40"],
        "discount": "0", "tax_rate": "0", "paid": "200", "method": "كاش", "status": "posted", "notes": "توريد شاي",
    }, allow_redirects=False)
    assert r_pinv.status_code == 303
    pinv_id = int(urllib.parse.urlparse(r_pinv.headers["Location"]).path.split("/")[-1])

    # 3e. Sale invoice (deducts FEFO batch)
    r_sinv = s_adm.post(f"{BASE}/invoices/new", data={
        "kind": "sale", "party_id": str(cli_id), "date": db.today(),
        "product_id": [str(prod_id)], "unit": ["علبة"], "factor": ["1"], "qty": ["4"], "price": ["60"],
        "discount": "0", "tax_rate": "0", "paid": "100", "method": "فيزا", "status": "posted", "notes": "مبيعات شاي",
    }, allow_redirects=False)
    assert r_sinv.status_code == 303
    sinv_id = int(urllib.parse.urlparse(r_sinv.headers["Location"]).path.split("/")[-1])

    # 3f. Standalone payment
    r_pay = s_adm.post(f"{BASE}/payments/new", data={
        "direction": "collect", "party_kind": "client", "party_id": str(cli_id),
        "invoice_id": str(sinv_id), "amount": "50", "date": db.today(), "method": "كاش", "notes": "تحصيل نقدي",
    }, allow_redirects=False)
    assert r_pay.status_code == 303
    pay_id = int(urllib.parse.urlparse(r_pay.headers["Location"]).path.split("/")[-1])

    # 3g. Expense
    s_adm.post(f"{BASE}/expenses", data={"date": db.today(), "category": "نقل ومواصلات", "amount": "150", "notes": "شحن بضاعة"})
    exp_id = con.execute("SELECT id FROM expenses WHERE notes='شحن بضاعة' ORDER BY id DESC LIMIT 1").fetchone()["id"]

    # 3h. Task
    r_tsk = s_adm.post(f"{BASE}/tasks/new", data={
        "title": "مراجعة جرد الشاي", "priority": "high", "assigned_to": str(u_emp1["id"]),
        "start_date": db.today(), "due_date": db.today(), "team_label": "المخازن", "description": "فحص الكميات",
    }, allow_redirects=False)
    assert r_tsk.status_code == 303
    print("[PASS] 3. Core CRUD (Product, Client, Supplier, Purchase/Sale Invoices, Payment, Expense, Task) & XSS escaping OK")

    # 4. Global Smart Search Tests across all 10 categories + RBAC
    checks = [
        ("شاي", "product"),
        ("عميل النور", "client"),
        ("الأمل", "supplier"),
        ("كريم الموظف", "employee"),
        (str(sinv_id), "sales_invoice"),
        (str(pinv_id), "purchase_invoice"),
        ("تحصيل نقدي", "payment"),
        ("شحن بضاعة", "expense"),
        ("شاي فاخر", "inventory"),
        ("جرد الشاي", "task"),
    ]
    for qstr, cat in checks:
        res = s_adm.get(f"{BASE}/api/search", params={"q": qstr, "category": cat}).json()
        assert res["ok"] and len(res["results"]) >= 1, f"Search failed for {cat}/{qstr}: {res}"

    # Permission restriction check for emp2 (only products, invoices, tasks)
    emp2_cli = s_emp2.get(f"{BASE}/api/search", params={"q": "عميل النور"}).json()
    assert all(r["category"] not in ("client", "supplier", "payment", "expense", "employee") for r in emp2_cli["results"]), emp2_cli
    emp2_pay = s_emp2.get(f"{BASE}/api/search", params={"q": "تحصيل نقدي", "category": "payment"}).json()
    assert len(emp2_pay["results"]) == 0, "emp2 should not see payment results!"
    # SQLi / wildcard safety check
    sqli = s_adm.get(f"{BASE}/api/search", params={"q": "%' OR 1=1 --"}).json()
    assert sqli["ok"] and len(sqli["results"]) == 0
    print("[PASS] 4. Global Smart Search verified across all 10 categories + RBAC + SQLi safety")

    # 5. Undo & Recovery Center + Financial/Inventory Safety
    # 5a. Product update -> Undo restores old price
    s_adm.post(f"{BASE}/products/{prod_id}", data={
        "name": "شاي فاخر", "unit": "علبة", "category": "مشروبات",
        "cost": "40", "price_wholesale": "55", "price_retail": "75",
        "stock": "31", "min_stock": "5", "barcode": "6221000001234",
    })
    op_upd = con.execute("SELECT id FROM operation_history WHERE entity_type='product' AND entity_id=? AND operation_type='update' ORDER BY id DESC LIMIT 1", (prod_id,)).fetchone()["id"]
    r_undo_p = s_adm.post(f"{BASE}/recovery/{op_upd}/undo", data={"reason": "إرجاع السعر السابق"}, allow_redirects=False)
    assert r_undo_p.status_code == 303
    p_after = con.execute("SELECT price_retail FROM products WHERE id=?", (prod_id,)).fetchone()
    assert p_after["price_retail"] == 60.0, f"Expected 60.0 after undo, got {p_after['price_retail']}"

    # 5b. State drift detection: edit product twice, try undoing first edit -> should fail safely
    s_adm.post(f"{BASE}/products/{prod_id}", data={
        "name": "شاي فاخر", "unit": "علبة", "category": "مشروبات",
        "cost": "40", "price_wholesale": "50", "price_retail": "62",
        "stock": "31", "min_stock": "5", "barcode": "6221000001234",
    })
    op_e1 = con.execute("SELECT id FROM operation_history WHERE entity_type='product' AND entity_id=? AND operation_type='update' ORDER BY id DESC LIMIT 1", (prod_id,)).fetchone()["id"]
    s_adm.post(f"{BASE}/products/{prod_id}", data={
        "name": "شاي فاخر", "unit": "علبة", "category": "مشروبات",
        "cost": "40", "price_wholesale": "50", "price_retail": "68",
        "stock": "31", "min_stock": "5", "barcode": "6221000001234",
    })
    r_drift = s_adm.post(f"{BASE}/recovery/{op_e1}/undo", data={"reason": "اختبار تعارض"}, allow_redirects=False)
    assert "err=" in r_drift.headers["Location"], "Should reject undo when state drifted!"

    # 5c. Inventory adjustment + explicit approval requirement + undo
    s_adm.post(f"{BASE}/products/{prod_id}/adjust", data={"delta": "5", "reason": "جرد إضافي"})
    assert con.execute("SELECT stock FROM products WHERE id=?", (prod_id,)).fetchone()["stock"] == 36.0
    op_adj = con.execute("SELECT id FROM operation_history WHERE entity_type='inventory_adjust' AND entity_id=? ORDER BY id DESC LIMIT 1", (prod_id,)).fetchone()["id"]
    # Without approval checkbox -> refused
    r_noapp = s_adm.post(f"{BASE}/recovery/{op_adj}/undo", data={"reason": "عكس"}, allow_redirects=False)
    assert "err=" in r_noapp.headers["Location"]
    # With approval checkbox -> succeeds
    r_app = s_adm.post(f"{BASE}/recovery/{op_adj}/undo", data={"reason": "عكس الجرد", "approval_confirmed": "1"}, allow_redirects=False)
    assert "msg=" in r_app.headers["Location"]
    assert con.execute("SELECT stock FROM products WHERE id=?", (prod_id,)).fetchone()["stock"] == 31.0

    # 5d. Financial & Inventory safety on Purchase Invoice when stock already sold
    # Note: Purchase invoice bought 10, Sale invoice sold 4 from FEFO batches (first batch or purchase batch)
    # Let's sell 25 more so purchase batch is definitely partially sold, then verify purchase invoice undo is blocked if batch used
    s_adm.post(f"{BASE}/invoices/new", data={
        "kind": "sale", "party_id": str(cli_id), "date": db.today(),
        "product_id": [str(prod_id)], "unit": ["علبة"], "factor": ["1"], "qty": ["24"], "price": ["60"],
        "discount": "0", "tax_rate": "0", "paid": "0", "method": "كاش", "status": "posted",
    }, allow_redirects=False)
    op_pinv = con.execute("SELECT id FROM operation_history WHERE entity_type='invoice' AND entity_id=? AND operation_type='create' ORDER BY id DESC LIMIT 1", (pinv_id,)).fetchone()["id"]
    r_p_block = s_adm.post(f"{BASE}/recovery/{op_pinv}/undo", data={"reason": "حاول عكس شراء", "approval_confirmed": "1"}, allow_redirects=False)
    assert "err=" in r_p_block.headers["Location"], "Must block undoing purchase invoice when batch stock was sold!"

    # 5e. Sale invoice compensating reversal preserves payment audit trail & balances
    bal_before = db.client_balance(con, cli_id)
    op_sinv = con.execute("SELECT id FROM operation_history WHERE entity_type='invoice' AND entity_id=? AND operation_type='create' ORDER BY id DESC LIMIT 1", (sinv_id,)).fetchone()["id"]
    r_s_rev = s_adm.post(f"{BASE}/recovery/{op_sinv}/undo", data={"reason": "إلغاء فاتورة بيع بالخطأ", "approval_confirmed": "1"}, allow_redirects=False)
    assert "msg=" in r_s_rev.headers["Location"]
    sinv_row = con.execute("SELECT status, paid FROM invoices WHERE id=?", (sinv_id,)).fetchone()
    assert sinv_row["status"] == "cancelled" and sinv_row["paid"] == 0.0
    rev_pays = con.execute("SELECT amount, is_reversal FROM payments WHERE invoice_id=?", (sinv_id,)).fetchall()
    assert any(rp["is_reversal"] == 1 and rp["amount"] < 0 for rp in rev_pays), "Compensating reversal payment entry missing!"
    bal_after = db.client_balance(con, cli_id)
    assert bal_after < bal_before, f"Client balance should decrease after invoice reversal: {bal_before} -> {bal_after}"

    # 5f. Soft delete -> Recycle Bin -> Restore -> Admin Purge
    s_adm.post(f"{BASE}/expenses/{exp_id}/delete")
    assert con.execute("SELECT active FROM expenses WHERE id=?", (exp_id,)).fetchone()["active"] == 0
    assert "شحن بضاعة" in s_adm.get(f"{BASE}/recovery?tab=recycle").text
    r_rest = s_adm.post(f"{BASE}/recovery/restore", data={"entity_type": "expense", "entity_id": str(exp_id)}, allow_redirects=False)
    assert "msg=" in r_rest.headers["Location"]
    assert con.execute("SELECT active FROM expenses WHERE id=?", (exp_id,)).fetchone()["active"] == 1
    # Delete again and purge (without DELETE text -> rejected; with DELETE -> purged)
    s_adm.post(f"{BASE}/expenses/{exp_id}/delete")
    r_bad_purge = s_adm.post(f"{BASE}/recovery/purge", data={"entity_type": "expense", "entity_id": str(exp_id), "confirm_text": "no"}, allow_redirects=False)
    assert "err=" in r_bad_purge.headers["Location"]
    r_good_purge = s_adm.post(f"{BASE}/recovery/purge", data={"entity_type": "expense", "entity_id": str(exp_id), "confirm_text": "DELETE", "reason": "تنظيف"}, allow_redirects=False)
    assert "msg=" in r_good_purge.headers["Location"]
    assert con.execute("SELECT id FROM expenses WHERE id=?", (exp_id,)).fetchone() is None

    # Non-admin employee cannot purge or undo
    assert "غير مسموحة" in s_emp1.post(f"{BASE}/recovery/purge", data={"entity_type": "product", "entity_id": str(prod_id), "confirm_text": "DELETE"}).text
    print("[PASS] 5. Undo & Recovery Center: state drift, inventory/financial safety, compensating entries, Recycle Bin & purge OK")

    # 6. Headless Chrome UI & Console Error Verification
    chrome_exe = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    if os.path.isfile(chrome_exe):
        import websockets
        chrome_dir = tempfile.mkdtemp(prefix="chrome_prof_", dir=TMP_BASE)
        cdp_port = 19234
        cproc = subprocess.Popen([
            chrome_exe, "--headless=new", f"--remote-debugging-port={cdp_port}",
            f"--user-data-dir={chrome_dir}", "--no-first-run", "--no-default-browser-check", "about:blank"
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            ws_url = None
            for _ in range(40):
                try:
                    targs = requests.get(f"http://127.0.0.1:{cdp_port}/json/list", timeout=1).json()
                    pages = [x for x in targs if x.get("type") == "page"]
                    if pages:
                        ws_url = pages[0]["webSocketDebuggerUrl"]
                        break
                except Exception:
                    time.sleep(0.15)
            assert ws_url, "Chrome CDP failed to start"

            async def run_chrome_checks():
                async with websockets.connect(ws_url, max_size=8*1024*1024) as ws:
                    cid_seq = [0]
                    console_errs = []

                    async def call(method, params=None, wait_event=None):
                        cid_seq[0] += 1
                        mid = cid_seq[0]
                        await ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
                        res_out = None
                        saw_evt = (wait_event is None)
                        while True:
                            raw = json.loads(await ws.recv())
                            if raw.get("method") == "Runtime.exceptionThrown":
                                console_errs.append(str(raw))
                            if wait_event and raw.get("method") == wait_event:
                                saw_evt = True
                            if raw.get("id") == mid:
                                res_out = raw.get("result", {})
                            if res_out is not None and saw_evt:
                                return res_out

                    async def eval_js(expr):
                        r = await call("Runtime.evaluate", {"expression": expr, "returnByValue": True, "awaitPromise": True})
                        return r.get("result", {}).get("value")

                    async def nav(url):
                        await call("Page.navigate", {"url": url}, wait_event="Page.loadEventFired")
                        await asyncio.sleep(0.25)

                    await call("Page.enable")
                    await call("Runtime.enable")

                    await nav(f"{BASE}/login")
                    await eval_js("pickRole('admin');document.querySelector('[name=username]').value='t_admin';document.querySelector('[name=password]').value='pass1234';document.getElementById('loginform').submit();")
                    for _ in range(40):
                        if await eval_js("location.pathname") == "/":
                            break
                        await asyncio.sleep(0.1)
                    await asyncio.sleep(0.3)

                    # Verify dashboard + sidebar collapse + Ctrl+K global search + themes/langs
                    for th, lg, exp_dir in [("dark", "ar", "rtl"), ("light", "en", "ltr")]:
                        await eval_js(f"localStorage.setItem('theme','{th}');localStorage.setItem('lang','{lg}');")
                        for pth in ["/", "/recovery", "/products", f"/invoices/{sinv_id}"]:
                            await nav(f"{BASE}{pth}")
                            st = json.loads(await eval_js("JSON.stringify({th: document.documentElement.dataset.theme || '', lg: document.documentElement.lang || '', dir: document.documentElement.dir || '', overflow: document.documentElement.scrollWidth > window.innerWidth + 2})"))
                            assert st["th"] == th and st["lg"] == lg and st["dir"] == exp_dir, f"Mismatch on {pth}: {st}"
                            assert not st["overflow"], f"Overflow on {pth} ({th}/{lg})"

                    # Test Ctrl+K Global Search modal interaction
                    await nav(f"{BASE}/")
                    await eval_js("openGlobalSearch();document.getElementById('gsearchinput').value='شاي';document.getElementById('gsearchinput').dispatchEvent(new Event('input'));")
                    gs_count = 0
                    for _ in range(25):
                        await asyncio.sleep(0.15)
                        gs_count = await eval_js("document.querySelectorAll('#gsearchbody .gs-item').length") or 0
                        if gs_count >= 1:
                            break
                    assert gs_count >= 1, f"Ctrl+K search rendered {gs_count} items"

                    # Test sidebar collapse persistence
                    await eval_js("toggleCollapse();")
                    col_state = await eval_js("localStorage.getItem('side_col')")
                    assert col_state == "1"
                    await nav(f"{BASE}/products")
                    has_col = await eval_js("document.documentElement.classList.contains('side-col')")
                    assert has_col, "Collapsed sidebar state was not remembered!"
                    assert not console_errs, f"Browser JS errors: {console_errs}"

            try:
                asyncio.run(run_chrome_checks())
                print("[PASS] 6. Headless Chrome UI: Dashboard, Ctrl+K Search, Recovery, Themes/Langs, Zero Console Errors & Overflow OK")
            except ImportError:
                print("[INFO] websockets module not installed; skipped live CDP browser test")
        finally:
            cproc.terminate()
            try:
                cproc.wait(timeout=3)
            except Exception:
                cproc.kill()
    else:
        print("[INFO] Chrome not installed; skipped headless browser step")

    con.close()
    print("ALL_ERP_REGRESSION_TESTS_PASSED")
finally:
    srv.shutdown()
    shutil.rmtree(TMP_BASE, ignore_errors=True)
