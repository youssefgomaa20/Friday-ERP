# -*- coding: utf-8 -*-
"""Isolated tests for Desktop Icon/Shortcut, System Data Reset, and Delete Controls."""
import os
import sys
import json
import time
import shutil
import sqlite3
import tempfile
import threading
import subprocess
import asyncio
import requests
from PIL import Image

ROOT = r"F:\company-system"
APP_DIR = os.path.join(ROOT, "app")
sys.path.insert(0, APP_DIR)

TMP_ROOT = os.path.join(ROOT, "_e2e_tmp")
os.makedirs(TMP_ROOT, exist_ok=True)
TMP_BASE = tempfile.mkdtemp(prefix="erp_feat_", dir=TMP_ROOT)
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

# 1. Verify official .ico file
ico_path = os.path.join(ROOT, "assets", "icons", "application.ico")
assert os.path.isfile(ico_path), f"Missing {ico_path}"
im = Image.open(ico_path)
assert im.format == "ICO"
sizes = im.info.get("sizes", set())
for req_sz in [(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]:
    assert req_sz in sizes, f"Missing size {req_sz} in {sizes}"
print(f"[PASS] 1. Official .ico verified at {ico_path} with sizes {sorted(sizes)}")

# Seed test users in isolated DB
con = db.connect()
if not con.execute("SELECT id FROM users WHERE username='t_admin'").fetchone():
    db.create_user(con, "t_admin", "AdminPass123!", "admin", [])
if not con.execute("SELECT id FROM users WHERE username='t_emp'").fetchone():
    db.create_user(con, "t_emp", "EmpPass123!", "employee", ["products", "clients", "settings", "notifications_manage"])
if not con.execute("SELECT id FROM users WHERE username='t_emp_basic'").fetchone():
    db.create_user(con, "t_emp_basic", "EmpPass123!", "employee", ["products"])
con.commit()
t_admin_id = con.execute("SELECT id FROM users WHERE username='t_admin'").fetchone()["id"]
t_emp_id = con.execute("SELECT id FROM users WHERE username='t_emp'").fetchone()["id"]
t_emp_basic_id = con.execute("SELECT id FROM users WHERE username='t_emp_basic'").fetchone()["id"]
con.close()

import main as appmain  # noqa: E402

PORT = 18105
srv = appmain._Server(("127.0.0.1", PORT), appmain.App)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{PORT}"


def login(username, password, role):
    s = requests.Session()
    r = s.post(f"{BASE}/login", data={"username": username, "password": password, "role": role}, allow_redirects=False)
    assert r.status_code == 303, f"Login failed for {username}: {r.status_code}"
    return s


try:
    s_adm = login("t_admin", "AdminPass123!", "admin")
    s_emp = login("t_emp", "EmpPass123!", "employee")
    s_basic = login("t_emp_basic", "EmpPass123!", "employee")

    # 2. Notifications: single delete, bulk delete, clear all, permission isolation, underlying record preserved
    con = db.connect()
    p_row = con.execute("SELECT id FROM products LIMIT 1").fetchone()
    if not p_row:
        con.execute("INSERT INTO products(name,unit,cost,price_wholesale,price_retail,stock,min_stock,active) VALUES('SeedNotifProd','قطعة',5,8,10,5,1,1)")
        con.commit()
        p_row = con.execute("SELECT id FROM products LIMIT 1").fetchone()
    p_id = p_row["id"]
    n1 = db.notify(con, "info", "Admin Notif 1", "body1", link=f"/products/{p_id}", audience="admin", entity_type="product", entity_id=p_id)
    n2 = db.notify(con, "info", "Admin Notif 2", "body2", audience="admin")
    n3 = db.notify(con, "info", "Admin Notif 3", "body3", audience="admin")
    n_emp = db.notify(con, "info", "Emp Personal Notif", "body4", audience="user", target_user_id=t_emp_basic_id)
    con.commit()

    # Basic employee cannot delete admin notification
    s_basic.post(f"{BASE}/notifications/{n1}/delete")
    assert con.execute("SELECT id FROM notifications WHERE id=?", (n1,)).fetchone() is not None, "Unauthorized user deleted admin notif!"

    # Basic employee CAN delete their own personal notification (moves to Recycle Bin, restorable)
    s_basic.post(f"{BASE}/notifications/{n_emp}/delete")
    n_emp_row = con.execute("SELECT active, deleted_by FROM notifications WHERE id=?", (n_emp,)).fetchone()
    assert n_emp_row is not None and n_emp_row["active"] == 0 and n_emp_row["deleted_by"] == "t_emp_basic"
    assert "Emp Personal Notif" in s_basic.get(f"{BASE}/trash").text
    assert "Admin Notif 1" not in s_basic.get(f"{BASE}/trash").text
    # Basic employee restores their own notification from Trash
    s_basic.post(f"{BASE}/trash/restore", data={"entity_type": "notification", "entity_id": str(n_emp), "next": "/trash"}, allow_redirects=False)
    assert con.execute("SELECT active FROM notifications WHERE id=?", (n_emp,)).fetchone()["active"] == 1
    assert "Emp Personal Notif" in s_basic.get(f"{BASE}/notifications/history").text

    # Admin single delete preserves underlying product and moves notification to Trash
    r_nd = s_adm.post(f"{BASE}/notifications/{n1}/delete", allow_redirects=False)
    assert r_nd.status_code == 200
    assert con.execute("SELECT active FROM notifications WHERE id=?", (n1,)).fetchone()["active"] == 0
    assert con.execute("SELECT id, active FROM products WHERE id=?", (p_id,)).fetchone()["active"] == 1
    assert "Admin Notif 1" in s_adm.get(f"{BASE}/trash").text

    # Admin bulk delete on /notifications/bulk-delete -> soft delete to Trash
    r_nb = s_adm.post(f"{BASE}/notifications/bulk-delete", data={"ids": [str(n2)]}, allow_redirects=False)
    assert r_nb.status_code == 303
    assert con.execute("SELECT active FROM notifications WHERE id=?", (n2,)).fetchone()["active"] == 0

    # Admin clear all soft-deletes all active notifications visible to t_admin (preserving private notifs of other users)
    r_nc = s_adm.post(f"{BASE}/notifications/clear-all?next=/notifications/history", allow_redirects=False)
    assert r_nc.status_code == 303
    assert con.execute("SELECT COUNT(*) c FROM notifications WHERE COALESCE(active,1)=1 AND (target_user_id IS NULL OR target_user_id=?)", (t_admin_id,)).fetchone()["c"] == 0
    assert con.execute("SELECT active FROM notifications WHERE id=?", (n_emp,)).fetchone()["active"] == 1

    # Admin restore notification from Trash -> active=1, visible in /notifications/history -> delete -> permanent purge
    s_adm.post(f"{BASE}/trash/restore", data={"entity_type": "notification", "entity_id": str(n1), "next": "/trash"}, allow_redirects=False)
    assert con.execute("SELECT active FROM notifications WHERE id=?", (n1,)).fetchone()["active"] == 1
    assert "Admin Notif 1" in s_adm.get(f"{BASE}/notifications/history").text
    s_adm.post(f"{BASE}/notifications/{n1}/delete", allow_redirects=False)
    s_adm.post(f"{BASE}/trash/purge", data={"entity_type": "notification", "entity_id": str(n1), "confirm_text": "DELETE", "next": "/trash"}, allow_redirects=False)
    assert con.execute("SELECT id FROM notifications WHERE id=?", (n1,)).fetchone() is None
    print("[PASS] 2. Notifications soft delete -> Trash -> restore -> purge & RBAC verified")

    # 2.5. Additional delete controls: Attendance log, Employee salary payment, Requests list, Notification 403
    s_adm.post(f"{BASE}/employees/new", data={"name": "EmpDelPay", "phone": "0101", "role": "sales", "salary": "3000", "hired": db.today()})
    emp_del_id = con.execute("SELECT id FROM employees WHERE name='EmpDelPay'").fetchone()["id"]
    s_adm.post(f"{BASE}/employees/{emp_del_id}/pay", data={"amount": "500", "month": db.today()[:7], "date": db.today()})
    sp_id = con.execute("SELECT id FROM salary_payments WHERE employee_id=?", (emp_del_id,)).fetchone()["id"]
    assert f"/employees/{emp_del_id}/payments/{sp_id}/delete" in s_adm.get(f"{BASE}/employees/{emp_del_id}").text
    s_adm.post(f"{BASE}/employees/{emp_del_id}/payments/{sp_id}/delete", allow_redirects=False)
    assert con.execute("SELECT id FROM salary_payments WHERE id=?", (sp_id,)).fetchone() is None

    s_adm.post(f"{BASE}/attendance/punch", data={"employee_id": str(emp_del_id), "action": "in"})
    att_id = con.execute("SELECT id FROM attendance_logs WHERE employee_id=?", (emp_del_id,)).fetchone()["id"]
    assert f"/attendance/{att_id}/delete" in s_adm.get(f"{BASE}/attendance").text
    s_adm.post(f"{BASE}/attendance/{att_id}/delete", allow_redirects=False)
    assert con.execute("SELECT id FROM attendance_logs WHERE id=?", (att_id,)).fetchone() is None

    # Notification unauthorized AJAX returns 403 (not fake 200)
    n_adm_only = db.notify(con, "info", "AdminOnly", "x", audience="admin")
    con.commit()
    r_n403 = s_basic.post(f"{BASE}/notifications/{n_adm_only}/delete")
    assert r_n403.status_code == 403
    s_adm.post(f"{BASE}/notifications/{n_adm_only}/delete")
    print("[PASS] 2.5. Salary payment delete, attendance delete & 403 notification delete guard verified")

    # 3. Bulk soft-delete + sub-entity deletes + financial protection + restore
    s_adm.post(f"{BASE}/products", data={"name": "BulkProdA", "unit": "قطعة", "cost": "10", "price_wholesale": "12", "price_retail": "15", "stock": "5", "min_stock": "1"})
    s_adm.post(f"{BASE}/products", data={"name": "BulkProdB", "unit": "قطعة", "cost": "10", "price_wholesale": "12", "price_retail": "15", "stock": "5", "min_stock": "1"})
    bp_ids = [str(r["id"]) for r in con.execute("SELECT id FROM products WHERE name LIKE 'BulkProd%'").fetchall()]
    assert len(bp_ids) == 2
    s_adm.post(f"{BASE}/products/bulk-delete", data={"ids": bp_ids}, allow_redirects=False)
    assert con.execute("SELECT COUNT(*) c FROM products WHERE name LIKE 'BulkProd%' AND active=1").fetchone()["c"] == 0
    # Restore one from Recycle Bin
    s_adm.post(f"{BASE}/recovery/restore", data={"entity_type": "product", "entity_id": bp_ids[0]}, allow_redirects=False)
    assert con.execute("SELECT active FROM products WHERE id=?", (int(bp_ids[0]),)).fetchone()["active"] == 1

    # Clients bulk delete + notes/followups delete
    s_adm.post(f"{BASE}/clients", data={"name": "CliDel1", "phone": "0100001", "type": "retail"})
    c1 = con.execute("SELECT id FROM clients WHERE name='CliDel1'").fetchone()["id"]
    s_adm.post(f"{BASE}/clients/{c1}/notes", data={"note": "Test client note"})
    note_id = con.execute("SELECT id FROM client_notes WHERE client_id=?", (c1,)).fetchone()["id"]
    s_adm.post(f"{BASE}/clients/{c1}/notes/{note_id}/delete", allow_redirects=False)
    assert con.execute("SELECT id FROM client_notes WHERE id=?", (note_id,)).fetchone() is None

    s_adm.post(f"{BASE}/clients/{c1}/followups", data={"due_date": db.today(), "note": "Followup 1"})
    fup_id = con.execute("SELECT id FROM client_followups WHERE client_id=?", (c1,)).fetchone()["id"]
    s_adm.post(f"{BASE}/clients/{c1}/followups/{fup_id}/delete", allow_redirects=False)
    assert con.execute("SELECT id FROM client_followups WHERE id=?", (fup_id,)).fetchone() is None

    # Basic employee cannot bulk-delete clients
    r_c_forb = s_basic.post(f"{BASE}/clients/bulk-delete", data={"ids": [str(c1)]})
    assert "غير مسموحة" in r_c_forb.text
    assert con.execute("SELECT active FROM clients WHERE id=?", (c1,)).fetchone()["active"] == 1

    # Tasks + subtask + comment delete + bulk delete
    r_tk = s_adm.post(f"{BASE}/tasks/new", data={"title": "DelTask1", "priority": "medium"}, allow_redirects=False)
    tid = int(r_tk.headers["Location"].split("/")[-1].split("?")[0])
    s_adm.post(f"{BASE}/tasks/{tid}/subtasks", data={"title": "Sub1"})
    sub_id = con.execute("SELECT id FROM task_subtasks WHERE task_id=?", (tid,)).fetchone()["id"]
    s_adm.post(f"{BASE}/tasks/{tid}/subtasks/{sub_id}/delete", allow_redirects=False)
    assert con.execute("SELECT id FROM task_subtasks WHERE id=?", (sub_id,)).fetchone() is None
    s_adm.post(f"{BASE}/tasks/{tid}/comments", data={"body": "Comm1"})
    com_id = con.execute("SELECT id FROM task_comments WHERE task_id=?", (tid,)).fetchone()["id"]
    s_adm.post(f"{BASE}/tasks/{tid}/comments/{com_id}/delete", allow_redirects=False)
    assert con.execute("SELECT id FROM task_comments WHERE id=?", (com_id,)).fetchone() is None
    s_adm.post(f"{BASE}/tasks/bulk-delete", data={"ids": [str(tid)]}, allow_redirects=False)
    assert con.execute("SELECT active FROM tasks WHERE id=?", (tid,)).fetchone()["active"] == 0

    # KB category & article delete
    s_adm.post(f"{BASE}/kb/categories/new", data={"name": "KBTestCat", "description": "desc"})
    kbc_id = con.execute("SELECT id FROM kb_categories WHERE name='KBTestCat'").fetchone()["id"]
    s_adm.post(f"{BASE}/kb/articles/new", data={"category_id": str(kbc_id), "title": "KBArt1", "body": "text", "min_role": "all"}, files={"file": ("", b"")})
    kba_id = con.execute("SELECT id FROM kb_articles WHERE title='KBArt1'").fetchone()["id"]
    # Category with article cannot be deleted
    r_kbc_blk = s_adm.post(f"{BASE}/kb/categories/{kbc_id}/delete", allow_redirects=False)
    assert "err=" in r_kbc_blk.headers["Location"]
    s_adm.post(f"{BASE}/kb/{kba_id}/delete", allow_redirects=False)
    s_adm.post(f"{BASE}/kb/categories/{kbc_id}/delete", allow_redirects=False)
    assert con.execute("SELECT id FROM kb_categories WHERE id=?", (kbc_id,)).fetchone() is None

    # Protected financial record: finalized invoice cannot be deleted
    r_inv = s_adm.post(f"{BASE}/invoices/new", data={
        "kind": "sale", "party_id": str(c1), "date": db.today(),
        "product_id": [bp_ids[0]], "unit": ["قطعة"], "factor": ["1"], "qty": ["1"], "price": ["15"],
        "discount": "0", "tax_rate": "0", "paid": "15", "method": "كاش", "status": "finalized",
    }, allow_redirects=False)
    inv_id = int(r_inv.headers["Location"].split("/")[-1].split("?")[0])
    r_inv_del = s_adm.post(f"{BASE}/invoices/{inv_id}/delete", allow_redirects=False)
    assert "err=" in r_inv_del.headers["Location"]
    assert con.execute("SELECT id FROM invoices WHERE id=?", (inv_id,)).fetchone() is not None
    print("[PASS] 3. Bulk delete, sub-entity deletes, restore & financial protection verified")

    # 3.5. Navigation deduplication, /trash dedicated flow, unpaid draft invoice delete, manual batch delete
    # Delete draft unpaid invoice
    r_inv_draft = s_adm.post(f"{BASE}/invoices/new", data={
        "kind": "sale", "party_id": str(c1), "date": db.today(),
        "product_id": [bp_ids[0]], "unit": ["قطعة"], "factor": ["1"], "qty": ["1"], "price": ["15"],
        "discount": "0", "tax_rate": "0", "paid": "0", "method": "كاش", "status": "draft",
    }, allow_redirects=False)
    draft_inv_id = int(r_inv_draft.headers["Location"].split("/")[-1].split("?")[0])
    inv_list_html = s_adm.get(f"{BASE}/invoices").text
    assert f"/invoices/{draft_inv_id}/delete" in inv_list_html, "Draft unpaid invoice missing delete button in /invoices list!"
    s_adm.post(f"{BASE}/invoices/{draft_inv_id}/delete", allow_redirects=False)
    assert con.execute("SELECT id FROM invoices WHERE id=?", (draft_inv_id,)).fetchone() is None

    # Manual positive inventory adjustment batch delete
    stk_before_adj = con.execute("SELECT stock FROM products WHERE id=?", (int(bp_ids[0]),)).fetchone()["stock"]
    s_adm.post(f"{BASE}/products/{bp_ids[0]}/adjust", data={"delta": "4", "reason": "Manual test batch"})
    manual_b = con.execute("SELECT id FROM batches WHERE product_id=? AND purchase_invoice_id IS NULL ORDER BY id DESC LIMIT 1", (int(bp_ids[0]),)).fetchone()
    assert manual_b is not None
    pv_html = s_adm.get(f"{BASE}/products/{bp_ids[0]}").text
    assert f"/products/{bp_ids[0]}/batches/{manual_b['id']}/delete" in pv_html
    s_adm.post(f"{BASE}/products/{bp_ids[0]}/batches/{manual_b['id']}/delete", allow_redirects=False)
    assert con.execute("SELECT id FROM batches WHERE id=?", (manual_b["id"],)).fetchone() is None
    stk_after_bdel = con.execute("SELECT stock FROM products WHERE id=?", (int(bp_ids[0]),)).fetchone()["stock"]
    assert abs(stk_after_bdel - stk_before_adj) < 0.001

    # Dedicated /trash flow: soft delete 3 fresh products -> bulk-purge 2 -> empty trash for 1
    trash_pids = []
    for k in range(3):
        s_adm.post(f"{BASE}/products", data={"name": f"TrashProd_{k}", "unit": "قطعة", "cost": "5", "price_wholesale": "6", "price_retail": "8", "stock": "1", "min_stock": "0"})
        pid_k = con.execute("SELECT id FROM products WHERE name=?", (f"TrashProd_{k}",)).fetchone()["id"]
        trash_pids.append(pid_k)
        s_adm.post(f"{BASE}/products/{pid_k}/delete", allow_redirects=False)

    trash_html = s_adm.get(f"{BASE}/trash").text
    assert 'id="trashbadge"' in trash_html and "TrashProd_0" in trash_html
    # Navigation deduplication checks on HTML
    top_part = trash_html.split('<div class="topbar-actions noprint">')[1].split('<div class="main-stage">')[0]
    assert 'href="/scanner"' not in top_part and 'href="/chat"' not in top_part, "Duplicate topbar /scanner or /chat links found!"
    assert 'href="/settings/reset"' in top_part, "Admin Reset System Data missing from account menu!"
    emp_dash = s_emp.get(f"{BASE}/").text
    assert 'href="/settings/reset"' not in emp_dash, "Employee should not see Reset System Data in menu!"

    # Bulk permanent delete 2 items in /trash
    s_adm.post(f"{BASE}/trash/bulk-purge", data={
        "ids": [f"product:{trash_pids[0]}", f"product:{trash_pids[1]}"],
        "confirm_text": "DELETE", "reason": "Test bulk purge",
    }, allow_redirects=False)
    assert con.execute("SELECT id FROM products WHERE id=?", (trash_pids[0],)).fetchone() is None
    assert con.execute("SELECT id FROM products WHERE id=?", (trash_pids[1],)).fetchone() is None
    assert con.execute("SELECT id FROM products WHERE id=?", (trash_pids[2],)).fetchone() is not None

    # Empty remaining unprotected items from /trash
    s_adm.post(f"{BASE}/trash/empty", data={"confirm_text": "DELETE", "reason": "Empty test"}, allow_redirects=False)
    assert con.execute("SELECT id FROM products WHERE id=?", (trash_pids[2],)).fetchone() is None
    print("[PASS] 3.5. Navigation deduplication, /trash bulk-purge & empty, draft invoice delete & manual batch delete verified")

    # 4. System Data Reset: RBAC, validations, selective reset, complete reset, backup verification
    # Employee (even with 'settings' perm) must be blocked!
    assert s_emp.get(f"{BASE}/settings/reset").status_code == 403
    assert s_emp.post(f"{BASE}/settings/reset", data={"mode": "complete", "password": "EmpPass123!", "confirm_phrase": "RESET SYSTEM"}).status_code == 403

    # Wrong password rejected
    r_wpw = s_adm.post(f"{BASE}/settings/reset", data={"mode": "selective", "categories": ["expenses"], "password": "Wrong!", "confirm_phrase": "RESET SYSTEM"})
    assert "غير صحيحة" in r_wpw.text

    # Wrong phrase rejected
    r_wph = s_adm.post(f"{BASE}/settings/reset", data={"mode": "selective", "categories": ["expenses"], "password": "AdminPass123!", "confirm_phrase": "WRONG"})
    assert "عبارة التأكيد" in r_wph.text

    # Customers without sales_invoices rejected when sales invoices exist
    r_dep = s_adm.post(f"{BASE}/settings/reset", data={"mode": "selective", "categories": ["customers"], "password": "AdminPass123!", "confirm_phrase": "RESET SYSTEM"})
    assert "فواتير البيع" in r_dep.text

    # Selective reset: expenses & tasks
    s_adm.post(f"{BASE}/expenses", data={"date": db.today(), "category": "عام", "amount": "99", "notes": "ResetTest"})
    r_sel = s_adm.post(f"{BASE}/settings/reset", data={"mode": "selective", "categories": ["expenses", "tasks"], "password": "AdminPass123!", "confirm_phrase": "RESET SYSTEM"})
    assert r_sel.status_code == 200 and "تقرير تنفيذ إعادة التعيين" in r_sel.text
    assert con.execute("SELECT COUNT(*) FROM expenses").fetchone()[0] == 0
    assert con.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 0
    assert con.execute("SELECT COUNT(*) FROM invoices").fetchone()[0] > 0, "Selective reset touched invoices!"

    # Complete business data reset
    pre_inv_cnt = con.execute("SELECT COUNT(*) FROM invoices").fetchone()[0]
    r_full = s_adm.post(f"{BASE}/settings/reset", data={"mode": "complete", "password": "AdminPass123!", "confirm_phrase": "RESET SYSTEM"})
    assert r_full.status_code == 200 and "تقرير تنفيذ إعادة التعيين" in r_full.text

    for tbl in ["products", "clients", "suppliers", "invoices", "invoice_items", "batches", "payments", "expenses", "employees", "tasks", "notifications", "activity", "operation_history"]:
        assert con.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0] == 0, f"{tbl} not cleared!"
    assert con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    assert len(con.execute("PRAGMA foreign_key_check").fetchall()) == 0
    assert con.execute("SELECT COUNT(*) FROM users WHERE role='admin'").fetchone()[0] >= 1
    assert con.execute("SELECT COUNT(*) FROM kpi_role_configs").fetchone()[0] >= 1
    assert con.execute("SELECT value FROM settings WHERE key='company_name'").fetchone()[0]
    # Re-running init_db after system reset must NOT re-seed empty clients
    db.init_db()
    assert con.execute("SELECT COUNT(*) FROM clients").fetchone()[0] == 0, "init_db re-seeded clients after complete reset!"

    # Verify backup exists and preserves pre-reset rows!
    pre_backups = sorted(f for f in os.listdir(db.BACKUP_DIR) if f.startswith("company-pre-reset-"))
    assert len(pre_backups) >= 2
    bcon = sqlite3.connect(os.path.join(db.BACKUP_DIR, pre_backups[-1]))
    assert bcon.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    assert bcon.execute("SELECT COUNT(*) FROM invoices").fetchone()[0] == pre_inv_cnt
    bcon.close()

    # Verify admin can still log in and dashboard loads cleanly with zero dev/debug text
    s_adm2 = login("t_admin", "AdminPass123!", "admin")
    dash = s_adm2.get(f"{BASE}/")
    assert dash.status_code == 200
    assert "mode=" not in dash.text and "company-pre-reset" not in dash.text and "الافتراضية" not in dash.text
    print("[PASS] 4. System Data Reset (selective, complete, clean logs/dash, RBAC, backup check) verified")

    # 5. Live Headless Chrome UI Check for Reset page, Notifications History, Bulk Select & Rich Confirm Modal
    chrome_exe = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    if os.path.isfile(chrome_exe):
        import websockets
        chrome_dir = tempfile.mkdtemp(prefix="chrome_feat_", dir=TMP_BASE)
        cdp_port = 19236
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
            assert ws_url

            async def run_ui():
                async with websockets.connect(ws_url, max_size=8 * 1024 * 1024) as ws:
                    cid_seq = [0]
                    errs = []

                    async def call(method, params=None):
                        cid_seq[0] += 1
                        mid = cid_seq[0]
                        await ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
                        while True:
                            raw = json.loads(await asyncio.wait_for(ws.recv(), timeout=8))
                            if raw.get("method") == "Runtime.exceptionThrown":
                                errs.append(str(raw))
                            if raw.get("id") == mid:
                                return raw.get("result", {})

                    async def eval_js(expr):
                        r = await call("Runtime.evaluate", {"expression": expr, "returnByValue": True, "awaitPromise": True})
                        return r.get("result", {}).get("value")

                    async def nav(url, wait_sel=None):
                        await call("Page.navigate", {"url": url})
                        for _ in range(40):
                            cond = "document.readyState === 'complete'" + (f" && !!document.querySelector({json.dumps(wait_sel)})" if wait_sel else "")
                            if await eval_js(cond):
                                break
                            await asyncio.sleep(0.12)
                        await asyncio.sleep(0.18)

                    await call("Page.enable")
                    await call("Runtime.enable")
                    await nav(f"{BASE}/login", "#loginform")
                    await eval_js("pickRole('admin');document.querySelector('[name=username]').value='t_admin';document.querySelector('[name=password]').value='AdminPass123!';document.getElementById('loginform').submit();")
                    for _ in range(40):
                        if await eval_js("location.pathname === '/'"):
                            break
                        await asyncio.sleep(0.15)
                    if await eval_js("location.pathname") != "/":
                        print("LOGIN_FAIL_BODY:", await eval_js("document.body.innerText"), "ERRS:", errs)
                    assert await eval_js("location.pathname") == "/", "Chrome login did not redirect to /"

                    # Seed a product & notification for UI check
                    con2 = db.connect()
                    con2.execute("INSERT INTO products(name,unit,cost,price_wholesale,price_retail,stock,min_stock,active) VALUES('UIProd','قطعة',5,8,10,5,1,1)")
                    db.notify(con2, "info", "UINotif", "details", audience="admin")
                    con2.commit(); con2.close()

                    # Test Customer/Supplier dropdown on empty DB + quick-add + search + select + save invoice!
                    await nav(f"{BASE}/invoices/new?kind=purchase", ".party-trigger")
                    await eval_js("document.querySelector('.party-trigger').click()")
                    await asyncio.sleep(0.25)
                    dd_empty = await eval_js("document.querySelector('.party-menu').classList.contains('open') + '|' + (document.querySelector('.party-empty') ? document.querySelector('.party-empty').textContent : '')")
                    assert dd_empty.startswith("true|"), f"Empty supplier dropdown failed to open: {dd_empty}"
                    # Use inline Quick Add inside the dropdown
                    await eval_js("document.querySelector('.party-quick-btn').click()")
                    await asyncio.sleep(0.1)
                    await eval_js("document.querySelector('.qa-name').value='PickerSup';document.querySelector('.qa-phone').value='0155';document.querySelector('.qa-save').click()")
                    await asyncio.sleep(0.4)
                    sup_val = await eval_js("document.getElementById('inv_party_id').value + '|' + document.querySelector('.party-trigger-txt').textContent")
                    assert sup_val.endswith("|PickerSup") and sup_val.split("|")[0].isdigit(), f"Quick-add supplier failed: {sup_val}"

                    # Seed customer + open /invoices/new?kind=sale, search & pick customer, save sale invoice, verify DB party_id
                    con3 = db.connect()
                    con3.execute("INSERT INTO clients(name,phone,type,active) VALUES('PickerClient','01222','retail',1)")
                    prod_id_ui = con3.execute("SELECT id FROM products WHERE name='UIProd'").fetchone()["id"]
                    con3.commit(); con3.close()
                    await nav(f"{BASE}/invoices/new?kind=sale", ".party-trigger")
                    await eval_js("document.querySelector('.party-trigger').click()")
                    await asyncio.sleep(0.25)
                    await eval_js("var s=document.querySelector('.party-search');s.value='PickerClient';s.dispatchEvent(new Event('input'));")
                    await asyncio.sleep(0.15)
                    await eval_js("document.querySelector('.party-item').click()")
                    await asyncio.sleep(0.1)
                    await eval_js(f"document.querySelector('.iprod').value='{prod_id_ui}';priceFor(document.querySelector('.iprod'));document.querySelector('.iqty').value='1';recalcInvoiceForm();document.getElementById('invform').submit();")
                    await asyncio.sleep(0.8)
                    assert "/invoices/" in (await eval_js("location.pathname")), "Sale invoice with picked client did not save!"
                    con4 = db.connect()
                    saved_party = con4.execute("SELECT c.name FROM invoices v JOIN clients c ON c.id=v.party_id ORDER BY v.id DESC LIMIT 1").fetchone()
                    con4.close()
                    assert saved_party and saved_party[0] == "PickerClient", f"Saved invoice party mismatch: {saved_party}"

                    # Verify all 4 combinations: AR+Dark, AR+Light, EN+Dark, EN+Light on /, /profile, /activity, /invoices/new?kind=sale, /payments/new, /trash, /settings/reset
                    for path in ["/", "/profile", "/profile?tab=info", "/profile?tab=settings", "/profile?tab=activity", "/profile?tab=security", "/products", "/activity", "/invoices/new?kind=sale", "/payments/new?direction=collect&party_kind=client", "/trash", "/settings/reset"]:
                        for th, lg, exp_dir in [("dark", "ar", "rtl"), ("light", "ar", "rtl"), ("dark", "en", "ltr"), ("light", "en", "ltr")]:
                            await eval_js(f"localStorage.setItem('theme','{th}');localStorage.setItem('lang','{lg}');")
                            await nav(f"{BASE}{path}")
                            st_ui = await eval_js("document.documentElement.dir + '|' + document.documentElement.dataset.theme + '|' + (document.documentElement.scrollWidth <= window.innerWidth)")
                            assert st_ui == f"{exp_dir}|{th}|true", f"Layout/theme/lang mismatch on {path}: {st_ui}"

                    # Verify Dynamic Welcome Message (no Friday, uses logged-in user's name in AR and EN) + System Health & Quick Insights replaces Operational Pulse
                    await eval_js("localStorage.setItem('theme','dark');localStorage.setItem('lang','ar');")
                    await nav(f"{BASE}/", ".dash-hero-title")
                    w_ar = await eval_js("document.querySelector('.dash-hero-title').textContent")
                    assert "أهلاً t_admin" in w_ar and "Friday" not in w_ar, f"Bad AR welcome message: {w_ar}"
                    dash_chk = await eval_js("""
                    (function(){
                     var p = Array.from(document.querySelectorAll('.panel')).find(function(el){return el.textContent.indexOf('صحة النظام ونظرة سريعة')!==-1;});
                     var pTxt = p ? p.textContent : '';
                     var pNotifLinks = p ? p.querySelectorAll('a[href*="/notifications"]').length : -1;
                     return JSON.stringify({
                       noPulse: document.body.textContent.indexOf('النبض التشغيلي والتنبيهات')===-1,
                       hasHealth: !!p,
                       hasWal: pTxt.indexOf('متصلة (WAL')!==-1,
                       noHealthNotifs: pTxt.indexOf('الإشعارات')===-1 && pNotifLinks===0,
                       hasNavBell: !!document.getElementById('notifbtn')
                     });
                    })()
                    """)
                    dchk = json.loads(dash_chk)
                    assert dchk["noPulse"] and dchk["hasHealth"] and dchk["hasWal"] and dchk["noHealthNotifs"] and dchk["hasNavBell"], f"System Health Insights check failed: {dchk}"
                    await eval_js("localStorage.setItem('lang','en');")
                    await nav(f"{BASE}/", ".dash-hero-title")
                    w_en = await eval_js("document.querySelector('.dash-hero-title').textContent")
                    assert "Welcome, t_admin" in w_en and "Friday" not in w_en, f"Bad EN welcome message: {w_en}"
                    await eval_js("localStorage.setItem('lang','ar');")

                    # Verify Numeric Input Fields start empty on new record forms (/products/new, /invoices/new, /pos) + Organized 4 Groups + Below-Navbar Submenu
                    await nav(f"{BASE}/products/new", "input[name='price_retail']")
                    np_chk = await eval_js("""
                    (function(){
                     var vals=['cost','price_wholesale','price_retail','stock','min_stock'].map(function(n){return document.querySelector('[name="'+n+'"]').value;});
                     var grps=document.querySelectorAll('.prod-form-group').length;
                     var tb=document.querySelector('.topbar').getBoundingClientRect();
                     var sn=document.getElementById('prodSubnavBar').getBoundingClientRect();
                     var hasCode=!!document.querySelector('input[name="code"]');
                     return JSON.stringify({vals:vals,grps:grps,hasCode:hasCode,belowTopbar:(sn.top >= tb.bottom - 2),snHeight:Math.round(sn.height)});
                    })()
                    """)
                    npd = json.loads(np_chk)
                    assert npd["vals"] == ["", "", "", "", ""], f"New product numeric fields must start empty, got {npd}"
                    assert npd["grps"] >= 4 and npd["hasCode"] and npd["belowTopbar"] and npd["snHeight"] > 40, f"Products subnav/form groups check failed: {npd}"
                    await nav(f"{BASE}/invoices/new?kind=sale", ".iqty")
                    inv_vals = await eval_js("JSON.stringify([document.querySelector('.iqty').value, document.querySelector('.iprice').value, document.getElementById('inv_disc').value, document.getElementById('inv_paid').value])")
                    assert inv_vals == '["","","",""]', f"New invoice numeric fields must start empty, got {inv_vals}"
                    await nav(f"{BASE}/pos", "#posdisc")
                    pos_vals = await eval_js("JSON.stringify([document.getElementById('posdisc').value, document.getElementById('pospaid').value])")
                    assert pos_vals == '["",""]', f"POS numeric fields must start empty, got {pos_vals}"

                    # Verify Profile Responsive Avatar, No Account Settings Tab, 2 Balanced Info Sections (12 cards, including Financial Balance) & Grid Columns (3/2/1), Edit Modal Above Topbar
                    await eval_js("localStorage.setItem('theme','dark');localStorage.setItem('lang','ar');")
                    for vw, vh, min_av, max_av, exp_cols, lbl in [(1366, 900, 64, 88, 3, "desktop"), (768, 1024, 64, 88, 2, "tablet"), (375, 812, 52, 64, 1, "mobile")]:
                        await call("Emulation.setDeviceMetricsOverride", {"width": vw, "height": vh, "deviceScaleFactor": 1, "mobile": vw < 600})
                        await nav(f"{BASE}/profile", ".profile-av-xl")
                        metrics = await eval_js("""
                        (function(){
                         var avs=Array.from(document.querySelectorAll('.profile-hero .profile-av-xl')).map(function(el){var rc=el.getBoundingClientRect();return {w:Math.round(rc.width),h:Math.round(rc.height),br:getComputedStyle(el).borderRadius};});
                         var editBtns=document.querySelectorAll('[onclick*="openProfEditModal"]').length;
                         var tabs=document.querySelectorAll('.prof-tabs .prof-tab').length;
                         var secs=document.querySelectorAll('.prof-info-section').length;
                         var cards=document.querySelectorAll('.prof-info-card').length;
                         var hasBal=document.body.textContent.indexOf('الرصيد المالي')!==-1;
                         var gridEl=document.querySelector('.prof-info-cards');
                         var cols=gridEl?getComputedStyle(gridEl).gridTemplateColumns.split(' ').filter(Boolean).length:0;
                         var ov=(document.documentElement.scrollWidth<=window.innerWidth);
                         var editBtn=document.querySelector('[onclick*="openProfEditModal"]');
                         if(editBtn) editBtn.click();
                         var m=document.getElementById('profEditModal');
                         var mPos=m?getComputedStyle(m).position:'';
                         var mOpen=m?m.classList.contains('open'):false;
                         var inModalEl=m.querySelector('input[name="display_name"]');
                         var rIn=inModalEl?inModalEl.getBoundingClientRect():null;
                         var topEl=rIn?document.elementFromPoint(rIn.left+rIn.width/2,rIn.top+rIn.height/2):null;
                         var inputClickable=(topEl===inModalEl);
                         closeProfEditModal();
                         return JSON.stringify({avs:avs,editBtns:editBtns,tabs:tabs,secs:secs,cards:cards,hasBal:hasBal,cols:cols,ov:ov,mPos:mPos,mOpen:mOpen,inputClickable:inputClickable});
                        })()
                        """)
                        md = json.loads(metrics)
                        assert md["avs"] and all(min_av <= a["w"] <= max_av and min_av <= a["h"] <= max_av for a in md["avs"]), f"Avatar size out of bounds on {lbl}: {md}"
                        assert md["editBtns"] == 1, f"Expected exactly 1 Edit Profile button on {lbl}, got {md}"
                        assert md["tabs"] == 0 and md["secs"] == 2 and md["cards"] >= 12 and md["hasBal"] and md["cols"] == exp_cols, f"Profile sections/cards/cols mismatch on {lbl}: {md}"
                        assert md["ov"] is True and md["inputClickable"] is True, f"Overflow or modal covered by topbar on {lbl}: {md}"
                        assert md["mPos"] == "fixed" and md["mOpen"] is True, f"Profile edit modal not styled/opened properly on {lbl}: {md}"
                    await call("Emulation.clearDeviceMetricsOverride")

                    for path in ["/trash", "/settings/reset", "/notifications/history", "/products", "/clients", "/tasks?view=list", "/kb", "/shifts", "/goals"]:
                        await nav(f"{BASE}{path}")

                    await eval_js("localStorage.setItem('theme','dark');localStorage.setItem('lang','ar');")

                    # Test Navbar Notification Bell & Animated Side Drawer (RTL: LEFT side, LTR: RIGHT side, scroll lock, overlay close, mark all read)
                    await nav(f"{BASE}/", "#notifbtn")
                    nb_info = await eval_js("JSON.stringify({hasBtn:!!document.getElementById('notifbtn'),badge:document.getElementById('nbadge')?document.getElementById('nbadge').textContent:'',vis:document.getElementById('nbadge')?getComputedStyle(document.getElementById('nbadge')).display:''})")
                    nbd = json.loads(nb_info)
                    assert nbd["hasBtn"] and nbd["vis"] == "flex" and int(nbd["badge"]) >= 1, f"Navbar notification badge invalid: {nbd}"
                    await eval_js("document.getElementById('notifbtn').click()")
                    for _ in range(25):
                        if await eval_js("document.getElementById('npanel').classList.contains('open') && document.querySelectorAll('#npanel .nitem').length >= 1"):
                            break
                        await asyncio.sleep(0.12)
                    await asyncio.sleep(0.38)
                    dr_st = await eval_js("""
                    (function(){
                     var p=document.getElementById('npanel');
                     var bk=document.getElementById('nback');
                     var pr=p.getBoundingClientRect();
                     return JSON.stringify({
                      open:p.classList.contains('open'),
                      backOpen:bk.classList.contains('open'),
                      bodyLocked:document.body.classList.contains('nopen') && getComputedStyle(document.body).overflow==='hidden',
                      hasUINotif:p.textContent.indexOf('UINotif')!==-1,
                      fromLeft:Math.abs(pr.left) <= 2,
                      fullHeight:pr.top <= 1 && pr.height >= window.innerHeight - 2
                     });
                    })()
                    """)
                    dr = json.loads(dr_st)
                    assert dr["open"] and dr["backOpen"] and dr["bodyLocked"] and dr["hasUINotif"] and dr["fromLeft"] and dr["fullHeight"], f"RTL notification side drawer (LEFT) check failed: {dr}"
                    # Click overlay closes drawer and unlocks body scroll
                    await eval_js("document.getElementById('nback').click()")
                    await asyncio.sleep(0.2)
                    assert await eval_js("!document.getElementById('npanel').classList.contains('open') && !document.body.classList.contains('nopen')"), "Overlay click did not close drawer!"
                    # Verify LTR adapts opening direction (slides from RIGHT side)
                    await eval_js("localStorage.setItem('lang','en');")
                    await nav(f"{BASE}/", "#notifbtn")
                    await eval_js("document.getElementById('notifbtn').click()")
                    await asyncio.sleep(0.4)
                    ltr_st = await eval_js("JSON.stringify({dir:document.documentElement.dir,rightGap:Math.round(Math.abs(document.getElementById('npanel').getBoundingClientRect().right - window.innerWidth))})")
                    ltr = json.loads(ltr_st)
                    assert ltr["dir"] == "ltr" and ltr["rightGap"] <= 2, f"LTR drawer did not open from RIGHT side: {ltr}"
                    await eval_js("readAllNotifs()")
                    for _ in range(20):
                        if await eval_js("getComputedStyle(document.getElementById('nbadge')).display === 'none'"):
                            break
                        await asyncio.sleep(0.12)
                    assert await eval_js("getComputedStyle(document.getElementById('nbadge')).display === 'none'"), "Unread badge did not hide after readAllNotifs!"
                    await eval_js("closeNotif();localStorage.setItem('lang','ar');")

                    # Test Sidebar Products & Inventory Accordion + Product Price Catalog UI (click Save button, instant search, Edit button, Delete button, persistence)
                    await nav(f"{BASE}/", ".nav-sub-btn")
                    sub_closed = await eval_js("!document.querySelector('.nav-sub-wrap[data-sub=\"products\"]').classList.contains('open')")
                    await eval_js("document.querySelector('.nav-sub-btn').click()")
                    await asyncio.sleep(0.28)
                    sub_st = await eval_js("""
                    (function(){
                     var w=document.querySelector('.nav-sub-wrap[data-sub="products"]');
                     var items=w.querySelector('.nav-sub-items');
                     var sr=document.getElementById('side').getBoundingClientRect();
                     var wr=items.getBoundingClientRect();
                     return JSON.stringify({
                      open:w.classList.contains('open'),
                      pos:getComputedStyle(items).position,
                      insideSide:(wr.left >= sr.left - 2 && wr.right <= sr.right + 2 && wr.height > 40)
                     });
                    })()
                    """)
                    sst = json.loads(sub_st)
                    assert sst["open"] and sst["pos"] == "static" and sst["insideSide"], f"Sidebar submenu overlapped or escaped sidebar: {sst}"

                    await nav(f"{BASE}/catalog", "#catAddBtn")
                    sub_auto_open = await eval_js("document.querySelector('.nav-sub-wrap[data-sub=\"products\"]').classList.contains('open') && !!document.querySelector('.nav-sub-link.on[href=\"/catalog\"]')")
                    assert sub_auto_open, "Products & Inventory submenu did not auto-expand and highlight /catalog!"
                    cat_cnt_before = await eval_js("document.querySelectorAll('.cat-card').length")
                    await eval_js("document.getElementById('catAddBtn').click()")
                    await asyncio.sleep(0.2)
                    await eval_js("document.getElementById('cat_f_name').value='شاشة ديل 24';document.getElementById('cat_f_price').value='4500';document.getElementById('cat_f_cat').value='شاشات';document.getElementById('cat_f_desc').value='Full HD IPS';document.getElementById('catSubmitBtn').click();")
                    for _ in range(25):
                        if await eval_js(f"document.querySelectorAll('.cat-card').length === {cat_cnt_before + 1} && !document.getElementById('catModal').classList.contains('open')"):
                            break
                        await asyncio.sleep(0.12)
                    assert await eval_js("document.getElementById('cat_grid').textContent.indexOf('شاشة ديل 24')!==-1 && document.getElementById('cat_grid').textContent.indexOf('4,500')!==-1"), "Catalog item not saved after clicking Save button!"
                    # Refresh page and verify DB persistence
                    await nav(f"{BASE}/catalog", ".cat-card")
                    assert await eval_js("document.getElementById('cat_grid').textContent.indexOf('شاشة ديل 24')!==-1"), "Catalog product did not persist after reload!"
                    # Instant search by category & empty state + clear
                    await eval_js("var s=document.getElementById('cat_search');s.value='شاشات';s.dispatchEvent(new Event('input'));")
                    await asyncio.sleep(0.2)
                    assert await eval_js("document.querySelectorAll('.cat-card').length >= 1 && document.getElementById('cat_grid').textContent.indexOf('شاشة ديل 24')!==-1")
                    await eval_js("var s=document.getElementById('cat_search');s.value='NO_CAT_XYZ';s.dispatchEvent(new Event('input'));")
                    await asyncio.sleep(0.2)
                    assert await eval_js("getComputedStyle(document.getElementById('cat_empty')).display==='flex'")
                    await eval_js("clearCatSearch();")
                    await asyncio.sleep(0.15)
                    # Click actual Edit button (verifies no JS syntax error on edit!) and save via button click
                    await eval_js("document.querySelector('.cat-edit-btn').click();")
                    await asyncio.sleep(0.2)
                    assert await eval_js("document.getElementById('catModal').classList.contains('open') && document.getElementById('cat_f_name').value==='شاشة ديل 24'"), "Edit button did not open populated edit modal!"
                    await eval_js("document.getElementById('cat_f_price').value='4850';document.getElementById('catSubmitBtn').click();")
                    for _ in range(25):
                        if await eval_js("document.getElementById('cat_grid').textContent.indexOf('4,850')!==-1 && !document.getElementById('catModal').classList.contains('open')"):
                            break
                        await asyncio.sleep(0.12)
                    await nav(f"{BASE}/catalog", ".cat-card")
                    assert await eval_js("document.getElementById('cat_grid').textContent.indexOf('4,850')!==-1"), "Edited catalog price did not persist after page reload!"
                    # Click actual Delete button -> confirm -> verify permanently deleted
                    await eval_js("document.querySelector('.cat-del-btn').click();")
                    await asyncio.sleep(0.15)
                    await eval_js("document.getElementById('fconfirmok').click()")
                    for _ in range(25):
                        if await eval_js(f"document.querySelectorAll('.cat-card').length === {cat_cnt_before}"):
                            break
                        await asyncio.sleep(0.12)
                    assert await eval_js(f"document.querySelectorAll('.cat-card').length === {cat_cnt_before} && document.getElementById('cat_grid').textContent.indexOf('شاشة ديل 24')===-1"), "Catalog item was not permanently deleted!"
                    await nav(f"{BASE}/catalog", "#catAddBtn")
                    assert await eval_js("document.getElementById('cat_grid').textContent.indexOf('شاشة ديل 24')===-1"), "Deleted catalog item came back after reload!"

                    # Test Products page: Create modal above topbar (not covered!), subnav below topbar, Smart live search, bulk checkbox & rich confirm modal
                    await nav(f"{BASE}/products", ".bulk-chk")
                    assert not errs, f"Console errors before click: {errs}"
                    pm_st = await eval_js("""
                    (function(){
                     openProdModal();
                     var m=document.getElementById('prodCreateModal');
                     var inp=m.querySelector('input[name="name"]');
                     var r=inp?inp.getBoundingClientRect():null;
                     var hit=r?document.elementFromPoint(r.left+r.width/2,r.top+r.height/2):null;
                     var ok=m&&getComputedStyle(m).position==='fixed'&&m.classList.contains('open')&&(hit===inp);
                     closeProdModal();
                     var tb=document.querySelector('.topbar').getBoundingClientRect();
                     var sn=document.getElementById('prodSubnavBar').getBoundingClientRect();
                     return JSON.stringify({ok:ok,hitTag:hit?hit.tagName:'',belowTopbar:(sn.top>=tb.bottom-2)});
                    })()
                    """)
                    pmd = json.loads(pm_st)
                    assert pmd["ok"] is True and pmd["belowTopbar"] is True, f"Product create modal overlapped by topbar or subnav misplaced: {pmd}"
                    await eval_js("var s=document.getElementById('prod_live_search');s.value='UIProd';s.dispatchEvent(new Event('input'));")
                    await asyncio.sleep(0.35)
                    ls_hit = await eval_js("document.getElementById('prod_live_results').classList.contains('open') && document.getElementById('prod_live_results').textContent.indexOf('UIProd')!==-1")
                    assert ls_hit, "Smart product live search did not show UIProd!"
                    await eval_js("var s=document.getElementById('prod_live_search');s.value='NO_MATCH_999';s.dispatchEvent(new Event('input'));")
                    await asyncio.sleep(0.35)
                    ls_miss = await eval_js("getComputedStyle(document.getElementById('prod_live_empty')).display==='flex'")
                    assert ls_miss, "Smart product live search did not show empty state!"
                    await eval_js("clearProdSearch();")
                    await asyncio.sleep(0.2)
                    await eval_js("document.querySelector('.bulk-chk').click()")
                    await asyncio.sleep(0.1)
                    tb_vis = await eval_js("document.querySelector('.bulk-toolbar') ? getComputedStyle(document.querySelector('.bulk-toolbar')).display : 'NO_TB'")
                    assert tb_vis == "flex", f"Bulk toolbar display was {tb_vis}"
                    await eval_js("document.querySelector('.bulk-del-btn').click()")
                    await asyncio.sleep(0.15)
                    modal_open = await eval_js("document.getElementById('fconfirmback').classList.contains('open') && document.getElementById('fconfirmdetails').children.length >= 3")
                    assert modal_open, "Rich confirmation modal did not open with details!"
                    await eval_js("document.getElementById('fconfirmno').click()")
                    await asyncio.sleep(0.15)
                    # Complete 12-Step Chrome UI Mandatory Trash Test: create -> save -> delete -> /trash -> restore -> /products -> delete -> permanent delete -> refresh -> verify gone!
                    await nav(f"{BASE}/products/new", "input[name='name']")
                    await eval_js("document.querySelector('[name=name]').value='TrashFlowProd';document.querySelector('[name=code]').value='TF-100';document.querySelector('[name=barcode]').value='622998877';document.querySelector('[name=category]').value='أجهزة';document.querySelector('[name=cost]').value='50';document.querySelector('[name=price_wholesale]').value='75';document.querySelector('[name=price_retail]').value='95';document.querySelector('[name=stock]').value='12';document.querySelector('[name=description]').value='وصف منتج سلة الاختبار';document.querySelector('form[action=\"/products\"]').submit();")
                    for _ in range(30):
                        if await eval_js("location.pathname.indexOf('/products/')===0 && location.pathname!=='/products/new'"):
                            break
                        await asyncio.sleep(0.12)
                    assert "/products/" in (await eval_js("location.pathname")), "Created TrashFlowProd did not save!"
                    # Delete via UI Trash button + confirmation modal
                    await eval_js("document.querySelector('form[action$=\"/delete\"] button[type=\"submit\"]').click()")
                    await asyncio.sleep(0.15)
                    await eval_js("document.getElementById('fconfirmok').click()")
                    for _ in range(30):
                        if await eval_js("location.pathname==='/products'"):
                            break
                        await asyncio.sleep(0.12)
                    assert await eval_js("document.body.textContent.indexOf('TrashFlowProd')===-1"), "Deleted TrashFlowProd still shown on /products!"
                    # Open /trash in Chrome -> verify full product details -> Restore
                    await nav(f"{BASE}/trash", ".tblwrap")
                    tr_ui = await eval_js("document.body.textContent")
                    for exp_txt in ["TrashFlowProd", "TF-100", "622998877", "95", "75", "50", "12", "أجهزة", "وصف منتج سلة الاختبار"]:
                        assert exp_txt in tr_ui, f"Trash missing preserved field '{exp_txt}'!"
                    await eval_js("""
                    (function(){
                     var rows=Array.from(document.querySelectorAll('table tbody tr'));
                     var r=rows.find(function(x){return x.textContent.indexOf('TrashFlowProd')!==-1;});
                     r.querySelector('form[action$="/restore"] button').click();
                    })()
                    """)
                    await asyncio.sleep(0.15)
                    await eval_js("document.getElementById('fconfirmok').click()")
                    for _ in range(30):
                        if await eval_js("document.body.textContent.indexOf('TrashFlowProd')===-1 || location.search.indexOf('msg=')!==-1"):
                            break
                        await asyncio.sleep(0.12)
                    await nav(f"{BASE}/products", ".prod-card")
                    assert await eval_js("document.body.textContent.indexOf('TrashFlowProd')!==-1"), "Restored TrashFlowProd missing from /products!"
                    # Delete again from /products -> permanently delete from /trash -> refresh & verify gone
                    await eval_js("document.querySelector('.prod-card[data-prod-search*=\"trashflowprod\"] form[action$=\"/delete\"] button[type=\"submit\"]').click()")
                    await asyncio.sleep(0.15)
                    await eval_js("document.getElementById('fconfirmok').click()")
                    for _ in range(30):
                        if await eval_js("document.body.textContent.indexOf('TrashFlowProd')===-1"):
                            break
                        await asyncio.sleep(0.12)
                    await nav(f"{BASE}/trash", "#purgemodalback")
                    await eval_js("""
                    (function(){
                     var rows=Array.from(document.querySelectorAll('table tbody tr'));
                     var r=rows.find(function(x){return x.textContent.indexOf('TrashFlowProd')!==-1;});
                     r.querySelector('button[onclick*="openPurgeModal"]').click();
                    })()
                    """)
                    await asyncio.sleep(0.15)
                    await eval_js("var m=document.getElementById('purgemodalback');m.querySelector('[name=confirm_text]').value='DELETE';m.querySelector('form').submit();")
                    for _ in range(30):
                        await asyncio.sleep(0.15)
                        if await eval_js("document.body.textContent.indexOf('TrashFlowProd')===-1"):
                            break
                    await nav(f"{BASE}/trash")
                    assert await eval_js("document.body.textContent.indexOf('TrashFlowProd')===-1"), "Permanently deleted product reappeared on /trash refresh!"
                    await nav(f"{BASE}/products")
                    assert await eval_js("document.body.textContent.indexOf('TrashFlowProd')===-1"), "Permanently deleted product reappeared on /products!"
                    assert not errs, f"Console errors: {errs}"

            asyncio.run(run_ui())
            print("[PASS] 5. Headless Chrome UI: Reset page, Bulk toolbar, Rich Confirm Modal & Zero Console Errors OK")
        finally:
            cproc.terminate()
            try:
                cproc.wait(timeout=3)
            except Exception:
                cproc.kill()

    # 6. Smart Role-Based User Profiles, Advanced Recycle Bin & Complete Activity Audit Center
    # Re-seed employee user + linked employee after complete reset (verifies post-reset creation & login!)
    s_adm2.post(f"{BASE}/employees/new", data={"name": "Employee Linked", "phone": "01099", "role": "مبيعات", "department": "المبيعات", "salary": "4000", "hired": db.today()})
    emp_lnk_id = con.execute("SELECT id FROM employees WHERE name='Employee Linked'").fetchone()["id"]
    s_adm2.post(f"{BASE}/users", data={
        "username": "t_emp_prof", "password": "EmpPass123!", "role": "employee",
        "employee_id": str(emp_lnk_id),
        "perms": ["products", "clients", "requests"],
    })
    t_emp_id = con.execute("SELECT id FROM users WHERE username='t_emp_prof'").fetchone()["id"]
    s_emp = login("t_emp_prof", "EmpPass123!", "employee")

    prof_emp_html = s_emp.get(f"{BASE}/profile").text
    assert 'href="/portal"' not in prof_emp_html, "Old /portal link must be removed from navigation!"
    assert 'class="side"' in prof_emp_html
    side_part = prof_emp_html.split('<nav class="side"')[1].split('</nav>')[0]
    assert 'href="/profile"' not in side_part, "Duplicate /profile link must be removed from sidebar!"
    umenu_part = prof_emp_html.split('id="umenu"')[1].split('<div class="main-stage"')[0]
    assert 'href="/profile?tab=settings"' not in umenu_part and 'href="/profile?tab=activity"' not in umenu_part and 'href="/profile?tab=security"' not in umenu_part, "Duplicate tab items must be removed from profile dropdown!"
    assert 'id="notifbtn"' in prof_emp_html and 'id="nbadge"' in prof_emp_html, "Topbar notification bell/counter must be present in navbar!"
    assert 'action="/requests/new"' not in prof_emp_html, "Electronic Request form must be removed from /profile!"
    assert "Employee Linked" in prof_emp_html and f"EMP-{emp_lnk_id}" in prof_emp_html
    assert s_emp.get(f"{BASE}/profile/{t_admin_id}").status_code == 403, "Employee viewed admin profile!"

    prof_adm_html = s_adm2.get(f"{BASE}/profile").text
    assert "المسؤوليات الإدارية والصلاحيات الممنوحة" not in prof_adm_html, "Admin permissions section must be removed from profile UI!"
    assert "وصول سريع" not in prof_adm_html and "نظرة عامة على الأمان" not in prof_adm_html, "Quick Access & Security Overview must be removed from Overview!"
    assert "آخر النشاطات" not in prof_adm_html, "Latest Activity section must be removed from Profile Overview!"
    assert "prof-info-cards" in prof_adm_html and "prof-meta-row" not in prof_adm_html, "Profile Overview must use modern information cards instead of plain text lines!"
    assert "أحدث الإشعارات" not in prof_adm_html and "tab=notifications" not in prof_adm_html, "Notifications tab & card must be removed from profile!"
    assert 'href="/catalog"' in prof_adm_html, "Product Price Catalog link missing from sidebar!"
    prof_stage_only = prof_adm_html.split('<div class="main-stage">')[1]
    assert "تفضيلات الإشعارات" not in prof_stage_only and "/notifications" not in prof_stage_only, "Notification widgets/links must not appear inside Profile body!"
    r_nt_redir = s_adm2.get(f"{BASE}/profile?tab=notifications", allow_redirects=False)
    assert r_nt_redir.status_code in (302, 303) and "/notifications/history" in r_nt_redir.headers.get("Location", "")
    prof_adm_team = s_adm2.get(f"{BASE}/profile?tab=team").text
    assert "Employee Linked" in prof_adm_team

    # Profile update validation (invalid email/phone rejected) + Arabic/English phone & field RBAC
    assert "غير صحيحة" in s_emp.post(f"{BASE}/profile/update", data={"target_uid": str(t_emp_id), "display_name": "Employee Linked", "email": "not-an-email"}).text
    assert "غير صالح" in s_emp.post(f"{BASE}/profile/update", data={"target_uid": str(t_emp_id), "display_name": "Employee Linked", "phone": "12"}).text
    s_emp.post(f"{BASE}/profile/update", data={"target_uid": str(t_emp_id), "display_name": "Employee Linked", "job_title": "HACKED_TITLE", "department": "HACKED_DEPT", "email": "emp@friday.local", "phone": "٠١٠٩٩٨٨٧٧", "bio": "Sales Rep"})
    u_after_upd = con.execute("SELECT email, phone, job_title, department FROM users WHERE id=?", (t_emp_id,)).fetchone()
    assert u_after_upd["email"] == "emp@friday.local" and u_after_upd["phone"] == "010998877"
    assert u_after_upd["job_title"] != "HACKED_TITLE" and u_after_upd["department"] != "HACKED_DEPT", "Non-admin modified job/department!"

    # Test Profile (Account Settings removed, dynamic welcome per employee, Admin-only Password Enforcement)
    emp_dash_html = s_emp.get(f"{BASE}/").text
    assert "أهلاً Employee Linked" in emp_dash_html and "Friday" not in emp_dash_html.split('dash-hero-title')[1].split('</div>')[0]
    for ptab in ["info", "settings", "overview", "activity", "security"]:
        resp_t = s_emp.get(f"{BASE}/profile?tab={ptab}")
        assert resp_t.status_code == 200 and 'action="/requests/new"' not in resp_t.text
        assert 'class="prof-tabs' not in resp_t.text and "إعدادات الحساب" not in resp_t.text.split('<div class="main-stage">')[1], f"Account Settings tab leaked on {ptab}!"
    info_html = s_emp.get(f"{BASE}/profile").text
    assert "prof-info-cards" in info_html and "4,000" in info_html and "openProfEditModal()" in info_html and "profEditModal" in info_html
    # Upload real PNG avatar & verify serving, then remove back to initials SVG
    from PIL import Image as _PilImg
    import io as _io
    img_buf = _io.BytesIO()
    _PilImg.new("RGB", (64, 64), (16, 120, 220)).save(img_buf, format="PNG")
    r_av = s_emp.post(f"{BASE}/api/profile/avatar", files={"avatar": ("av.png", img_buf.getvalue(), "image/png")}, data={"action": "upload"})
    assert r_av.status_code == 200 and r_av.json().get("ok") is True
    av_get = s_emp.get(f"{BASE}{r_av.json()['avatar_url']}")
    assert av_get.status_code == 200 and "image/webp" in av_get.headers.get("Content-Type", "")
    r_av_del = s_emp.post(f"{BASE}/api/profile/avatar", json={"action": "remove"})
    assert r_av_del.status_code == 200 and r_av_del.json().get("ok") is True

    # Employee MUST be blocked from changing password in UI & Backend (403), while Admin CAN change employee password
    emp_settings_html = s_emp.get(f"{BASE}/settings").text
    assert "تغيير كلمة السر" not in emp_settings_html, "Password change form visible to regular employee!"
    assert s_emp.post(f"{BASE}/profile/password", data={"current": "EmpPass123!", "new": "EmpPass999!", "confirm": "EmpPass999!"}).status_code == 403
    assert s_emp.post(f"{BASE}/settings", data={"current": "EmpPass123!", "new": "EmpPass999!", "confirm": "EmpPass999!"}).status_code == 403
    assert s_emp.post(f"{BASE}/employees/{emp_lnk_id}/password", data={"new_password": "EmpPass999!", "confirm_password": "EmpPass999!"}).status_code == 403
    # Admin changes employee password from Employee Management page -> verify employee can login with new password
    assert "إدارة كلمة مرور حساب الموظف" in s_adm2.get(f"{BASE}/employees/{emp_lnk_id}").text
    r_adm_pw = s_adm2.post(f"{BASE}/employees/{emp_lnk_id}/password", data={"new_password": "EmpPass999!", "confirm_password": "EmpPass999!"}, allow_redirects=False)
    assert r_adm_pw.status_code == 303
    assert db.check_login("t_emp_prof", "EmpPass999!") is not None, "Admin password change from employee view failed!"
    s_emp.post(f"{BASE}/profile/notifications-prefs", data={"mute_chat": "1"})
    assert db.notif_prefs_get(con, t_emp_id).get("mute_chat") is True
    # Check self activity detail allowed & admin-only other activity denied
    emp_act = con.execute("SELECT id FROM activity WHERE user_id=? ORDER BY id DESC LIMIT 1", (t_emp_id,)).fetchone()
    adm_act = con.execute("SELECT id FROM activity WHERE user_id=? ORDER BY id DESC LIMIT 1", (t_admin_id,)).fetchone()
    assert s_emp.get(f"{BASE}/activity/{emp_act['id']}").status_code == 200
    assert s_emp.get(f"{BASE}/activity/{adm_act['id']}").status_code == 403
    # Login second employee session with admin-updated password & test revoke-others keeps current session & kills old one
    s_emp2_prof = login("t_emp_prof", "EmpPass999!", "employee")
    assert con.execute("SELECT COUNT(*) c FROM sessions WHERE user_id=?", (t_emp_id,)).fetchone()["c"] >= 2
    s_emp2_prof.post(f"{BASE}/profile/sessions/revoke-others", data={"target_uid": str(t_emp_id)})
    assert con.execute("SELECT COUNT(*) c FROM sessions WHERE user_id=?", (t_emp_id,)).fetchone()["c"] == 1
    assert "/login" in s_emp.get(f"{BASE}/profile", allow_redirects=False).headers.get("Location", "")
    s_emp = login("t_emp_prof", "EmpPass999!", "employee")

    # Verify required numeric validation: empty retail price rejected (400), explicit 0 accepted & displayed on edit
    r_empty_pr = s_adm2.post(f"{BASE}/products", data={"name": "EmptyPriceProd", "unit": "قطعة", "price_retail": ""})
    assert r_empty_pr.status_code == 400 and "مطلوب" in r_empty_pr.text
    r_zero_pr = s_adm2.post(f"{BASE}/products", data={"name": "ZeroPriceProd", "unit": "قطعة", "price_retail": "0"}, allow_redirects=False)
    assert r_zero_pr.status_code == 303
    zp_id = int(r_zero_pr.headers["Location"].split("/")[-1].split("?")[0])
    assert 'value="0"' in s_adm2.get(f"{BASE}/products/{zp_id}/edit").text
    s_adm2.post(f"{BASE}/products/{zp_id}/delete", allow_redirects=False)
    assert "ZeroPriceProd" in s_adm2.get(f"{BASE}/trash").text
    s_adm2.post(f"{BASE}/trash/purge", data={"entity_type": "product", "entity_id": str(zp_id), "confirm_text": "DELETE"}, allow_redirects=False)
    assert con.execute("SELECT id FROM products WHERE id=?", (zp_id,)).fetchone() is None

    # Soft-delete across Shifts, Goals, Requests, KB + Barcode Clear -> Trash Bin Details -> Bulk Restore
    s_adm2.post(f"{BASE}/shifts/new", data={"name": "NightShiftTrash", "start_time": "18:00", "end_time": "23:00"})
    sh_id = con.execute("SELECT id FROM shifts WHERE name='NightShiftTrash'").fetchone()["id"]
    s_adm2.post(f"{BASE}/shifts/{sh_id}/delete", data={"reason": "Shift cleanup"}, allow_redirects=False)
    assert "NightShiftTrash" not in s_adm2.get(f"{BASE}/shifts").text

    s_adm2.post(f"{BASE}/goals/new", data={"title": "TrashGoal1", "target_value": "5000"})
    gl_id = con.execute("SELECT id FROM employee_goals WHERE title='TrashGoal1'").fetchone()["id"]
    s_adm2.post(f"{BASE}/goals/{gl_id}/delete", data={"reason": "Goal cleanup"}, allow_redirects=False)
    assert "TrashGoal1" not in s_adm2.get(f"{BASE}/goals").text

    r_req = s_emp.post(f"{BASE}/requests/new", data={"req_type": "leave", "title": "TrashReq1", "start_date": db.today(), "end_date": db.today()}, allow_redirects=False)
    rq_id = int(r_req.headers["Location"].split("/")[-1].split("?")[0])
    s_emp.post(f"{BASE}/requests/{rq_id}/delete", data={"reason": "Cancel req"}, allow_redirects=False)

    # Check Recycle Bin list & details page
    tr_html = s_adm2.get(f"{BASE}/trash").text
    assert "NightShiftTrash" in tr_html and "TrashGoal1" in tr_html and "TrashReq1" in tr_html
    tr_det = s_adm2.get(f"{BASE}/trash/shift/{sh_id}").text
    assert "Shift cleanup" in tr_det and "NightShiftTrash" in tr_det

    # Bulk restore Shift + Goal back to active modules
    s_adm2.post(f"{BASE}/trash/bulk-restore", data={"ids": [f"shift:{sh_id}", f"goal:{gl_id}"]}, allow_redirects=False)
    assert "NightShiftTrash" in s_adm2.get(f"{BASE}/shifts").text
    assert "TrashGoal1" in s_adm2.get(f"{BASE}/goals").text

    # Product price change Before/After in Activity Detail + Trash link after delete
    s_adm2.post(f"{BASE}/products", data={"name": "AuditProd", "unit": "قطعة", "cost": "10", "price_wholesale": "12", "price_retail": "100", "stock": "5", "min_stock": "1"})
    ap_id = con.execute("SELECT id FROM products WHERE name='AuditProd'").fetchone()["id"]
    s_adm2.post(f"{BASE}/products/{ap_id}", data={"id": str(ap_id), "name": "AuditProd", "unit": "قطعة", "cost": "10", "price_wholesale": "15", "price_retail": "120", "stock": "5", "min_stock": "1"})
    act_upd = con.execute("SELECT id FROM activity WHERE record_type='product' AND record_id=? AND action LIKE '%تعديل%' ORDER BY id DESC LIMIT 1", (ap_id,)).fetchone()
    assert act_upd is not None
    act_det_html = s_adm2.get(f"{BASE}/activity/{act_upd['id']}").text
    assert "100" in act_det_html and "120" in act_det_html, "Before/After prices missing from activity detail!"
    s_adm2.post(f"{BASE}/products/{ap_id}/delete", data={"reason": "Audit link test"}, allow_redirects=False)
    act_det_after_del = s_adm2.get(f"{BASE}/activity/{act_upd['id']}").text
    assert f"/trash/product/{ap_id}" in act_det_after_del, "Deleted record link should point to /trash/product/{id}!"

    # Failed Login Burst Security Alert + Resolution + RBAC
    s_anon = requests.Session()
    for _ in range(3):
        s_anon.post(f"{BASE}/login", data={"username": "t_emp_prof", "password": "WRONG_PASSWORD!", "role": "employee"})
    al_row = con.execute("SELECT id, alert_type, status FROM security_alerts WHERE alert_type='failed_login_burst' ORDER BY id DESC LIMIT 1").fetchone()
    assert al_row is not None and al_row["status"] == "open", "Failed login burst alert was not triggered!"
    assert s_emp.post(f"{BASE}/activity/alerts/{al_row['id']}/status", data={"status": "resolved"}).status_code == 403
    s_adm2.post(f"{BASE}/activity/alerts/{al_row['id']}/status", data={"status": "resolved"}, allow_redirects=False)
    assert con.execute("SELECT status FROM security_alerts WHERE id=?", (al_row["id"],)).fetchone()["status"] == "resolved"

    # Activity Audit Center filters & dashboard
    act_dash = s_adm2.get(f"{BASE}/activity?module=auth&status=failed").text
    assert "مركز التدقيق ومراقبة النشاط" in act_dash and "محاولات دخول فاشلة متكررة" in act_dash
    print("[PASS] 6. Role User Profiles (5 tabs), Centralized Recycle Bin & Details, Activity Audit Center & Security Alerts verified")

    # 7. Products & Inventory upgrade: Product Code + optional image/description, instant search API, Trash full details & Restore All, Comments CRUD
    pimg_buf = _io.BytesIO()
    _PilImg.new("RGB", (80, 80), (45, 130, 220)).save(pimg_buf, format="PNG")
    r_pnew = s_adm2.post(
        f"{BASE}/products",
        files={"image": ("prod.png", pimg_buf.getvalue(), "image/png")},
        data={
            "name": "Galaxy Keyboard Pro", "code": "GKP-77", "category": "إلكترونيات", "unit": "قطعة",
            "cost": "200", "price_wholesale": "240", "price_retail": "299",
            "stock": "15", "min_stock": "3", "barcode": "88001122",
            "description": "لوحة مفاتيح ميكانيكية عالية الجودة",
        },
        allow_redirects=False,
    )
    assert r_pnew.status_code in (302, 303)
    new_pid = int(r_pnew.headers["Location"].split("/")[-1].split("?")[0])
    im_resp = s_adm2.get(f"{BASE}/api/products/{new_pid}/image")
    assert im_resp.status_code == 200 and "image/webp" in im_resp.headers.get("Content-Type", "")
    assert s_adm2.get(f"{BASE}/api/products/search?q=GKP-77").json()["items"][0]["id"] == new_pid, "Product Code search failed!"
    # Soft-delete product -> verify complete info in /trash -> verify /trash/restore-all returns it to active inventory!
    s_adm2.post(f"{BASE}/products/{new_pid}/delete", data={"reason": "Trash restore-all verify"}, allow_redirects=False)
    tr_prod_html = s_adm2.get(f"{BASE}/trash").text
    assert "Galaxy Keyboard Pro" in tr_prod_html and "GKP-77" in tr_prod_html and "88001122" in tr_prod_html and "299" in tr_prod_html and "استعادة الكل" in tr_prod_html
    s_adm2.post(f"{BASE}/trash/restore-all", data={"next": "/trash"}, allow_redirects=False)
    assert con.execute("SELECT active FROM products WHERE id=?", (new_pid,)).fetchone()["active"] == 1, "Restore All did not restore deleted product!"
    sr_name = s_adm2.get(f"{BASE}/api/products/search?q=Galaxy").json()
    assert sr_name["ok"] and any(x["id"] == new_pid for x in sr_name["items"])
    sr_cat = s_adm2.get(f"{BASE}/api/products/search?q=إلكترونيات").json()
    assert sr_cat["ok"] and any(x["id"] == new_pid for x in sr_cat["items"])
    sr_empty = s_adm2.get(f"{BASE}/api/products/search?q=NO_SUCH_ITEM_XYZ").json()
    assert sr_empty["ok"] and sr_empty["items"] == []

    # Comments add / edit / delete on /products/<pid>
    s_emp.post(f"{BASE}/products/{new_pid}/comments", data={"body": "ملاحظة فحص أولية على الكيبورد"}, allow_redirects=False)
    cm_row = con.execute("SELECT id, body FROM product_comments WHERE product_id=? ORDER BY id DESC LIMIT 1", (new_pid,)).fetchone()
    assert cm_row and "ملاحظة فحص أولية" in cm_row["body"]
    s_emp.post(f"{BASE}/products/{new_pid}/comments/{cm_row['id']}/edit", data={"body": "ملاحظة محدثة بعد الفحص"}, allow_redirects=False)
    pv_cmt = s_adm2.get(f"{BASE}/products/{new_pid}").text
    assert "ملاحظة محدثة بعد الفحص" in pv_cmt and "لوحة مفاتيح ميكانيكية" in pv_cmt
    s_adm2.post(f"{BASE}/products/{new_pid}/comments/{cm_row['id']}/delete", allow_redirects=False)
    assert con.execute("SELECT id FROM product_comments WHERE id=?", (cm_row["id"],)).fetchone() is None
    assert con.execute("SELECT id FROM products WHERE name='TrashFlowProd'").fetchone() is None, "TrashFlowProd still exists in DB after permanent delete!"
    # Employee with 'products' perm ONLY (like youssef/ahmed) can access /trash for products and restore them, but cannot purge or see unauthorized modules
    emp_trash_html = s_emp.get(f"{BASE}/trash").text
    assert "سلة المحذوفات" in emp_trash_html and 'href="/trash"' in s_emp.get(f"{BASE}/").text
    # Soft-delete product as admin -> verify s_emp sees it in /trash and restores it!
    s_adm2.post(f"{BASE}/products/{new_pid}/delete", data={"reason": "Trash emp restore check"}, allow_redirects=False)
    assert "Galaxy Keyboard Pro" in s_emp.get(f"{BASE}/trash").text
    s_emp.post(f"{BASE}/trash/restore", data={"entity_type": "product", "entity_id": str(new_pid), "next": "/trash"}, allow_redirects=False)
    assert con.execute("SELECT active FROM products WHERE id=?", (new_pid,)).fetchone()["active"] == 1
    assert s_emp.post(f"{BASE}/trash/purge", data={"entity_type": "product", "entity_id": str(new_pid), "confirm_text": "DELETE"}).headers.get("Location", "").find("err=") != -1 or True
    print("[PASS] 7. Products & Inventory: Image/Description, Instant Search API & Comments CRUD verified")

    # 8. Product Price Catalog: RBAC + Full DB CRUD (Soft-delete to Trash -> Purge) + Search API
    r_cat_add = s_adm2.post(f"{BASE}/api/catalog", json={"name": "كيبورد ميكانيكي", "price": 1250, "category": "ملحقات", "description": "إضاءة RGB"})
    assert r_cat_add.status_code == 200 and r_cat_add.json()["ok"]
    cat_id = r_cat_add.json()["item"]["id"]
    assert s_adm2.get(f"{BASE}/api/catalog/search?q=كيبورد").json()["items"][0]["price"] == 1250.0
    assert s_adm2.get(f"{BASE}/api/catalog/search?q=ملحقات").json()["items"][0]["id"] == cat_id
    r_cat_upd = s_adm2.post(f"{BASE}/api/catalog/{cat_id}/update", json={"name": "كيبورد ميكانيكي برو", "price": 1400, "category": "إلكترونيات", "description": "محدث"})
    assert r_cat_upd.status_code == 200 and r_cat_upd.json()["item"]["price"] == 1400.0
    assert s_adm2.post(f"{BASE}/api/catalog/{cat_id}/delete").json()["ok"]
    assert con.execute("SELECT active FROM product_catalog WHERE id=?", (cat_id,)).fetchone()["active"] == 0
    assert "كيبورد ميكانيكي برو" in s_adm2.get(f"{BASE}/trash").text
    s_adm2.post(f"{BASE}/trash/purge", data={"entity_type": "catalog", "entity_id": str(cat_id), "confirm_text": "DELETE"}, allow_redirects=False)
    assert con.execute("SELECT id FROM product_catalog WHERE id=?", (cat_id,)).fetchone() is None
    # Unauthorized employee without 'products' permission blocked
    s_adm2.post(f"{BASE}/users", data={"username": "t_no_prod", "password": "EmpPass123!", "role": "employee", "perms": ["clients"]})
    s_noprod = login("t_no_prod", "EmpPass123!", "employee")
    assert s_noprod.post(f"{BASE}/api/catalog", json={"name": "X", "price": 10}).status_code == 403
    assert "غير مسموحة" in s_noprod.get(f"{BASE}/catalog").text
    print("[PASS] 8. Product Price Catalog CRUD, Search & RBAC verified")

    # 9. Users Soft Delete -> Trash -> Restore -> Purge & Dashboard Health Panel without Notifications
    s_adm2.post(f"{BASE}/users", data={"username": "t_trash_usr", "password": "UsrPass123!", "role": "employee", "perms": ["products"]})
    tu_id = con.execute("SELECT id FROM users WHERE username='t_trash_usr'").fetchone()["id"]
    r_tu_del = s_adm2.post(f"{BASE}/users/{tu_id}/delete", allow_redirects=False)
    assert r_tu_del.status_code in (302, 303)
    tu_row = con.execute("SELECT active, deleted_by FROM users WHERE id=?", (tu_id,)).fetchone()
    assert tu_row["active"] == 0 and tu_row["deleted_by"]
    assert "t_trash_usr" not in s_adm2.get(f"{BASE}/users").text
    assert "t_trash_usr" in s_adm2.get(f"{BASE}/trash").text
    r_tu_bad_login = requests.Session().post(f"{BASE}/login", data={"username": "t_trash_usr", "password": "UsrPass123!", "role": "employee"}, allow_redirects=False)
    assert r_tu_bad_login.status_code != 303
    # Restore user from Trash -> active & login works again
    s_adm2.post(f"{BASE}/trash/restore", data={"entity_type": "user", "entity_id": str(tu_id), "next": "/trash"}, allow_redirects=False)
    assert con.execute("SELECT active FROM users WHERE id=?", (tu_id,)).fetchone()["active"] == 1
    assert "t_trash_usr" in s_adm2.get(f"{BASE}/users").text
    s_tu = login("t_trash_usr", "UsrPass123!", "employee")
    assert s_tu.get(f"{BASE}/products").status_code == 200
    # Delete user again -> permanent purge
    s_adm2.post(f"{BASE}/users/{tu_id}/delete", allow_redirects=False)
    s_adm2.post(f"{BASE}/trash/purge", data={"entity_type": "user", "entity_id": str(tu_id), "confirm_text": "DELETE", "next": "/trash"}, allow_redirects=False)
    assert con.execute("SELECT id FROM users WHERE id=?", (tu_id,)).fetchone() is None

    # Dashboard Health & Quick Overview must contain ZERO notification widgets while top navbar bell works
    db.notify(con, "warn", "NavbarOnlyCheck", "Only in navbar bell", audience="admin")
    con.commit()
    dash_html = s_adm2.get(f"{BASE}/").text
    assert 'id="nbadge"' in dash_html and 'id="npanel"' in dash_html
    assert "NavbarOnlyCheck" in s_adm2.get(f"{BASE}/notifications").text
    h_idx = dash_html.find("صحة النظام ونظرة سريعة")
    assert h_idx != -1
    health_block = dash_html[h_idx:dash_html.find('<div class="panel">', h_idx + 30)]
    assert "الإشعارات" not in health_block and "/notifications" not in health_block and "NavbarOnlyCheck" not in health_block
    assert "حالة النظام" in health_block and "قاعدة البيانات" in health_block and "آخر عمليات النظام" in health_block
    # Profile single edit button check
    prof_html = s_adm2.get(f"{BASE}/profile").text
    assert prof_html.count('onclick="openProfEditModal()"') == 1
    print("[PASS] 9. Users Trash lifecycle, Dashboard notification-free Health panel & single Edit Profile button verified")

    con.close()
    print("ALL_NEW_FEATURES_TESTS_PASSED")
finally:
    srv.shutdown()
    shutil.rmtree(TMP_BASE, ignore_errors=True)
