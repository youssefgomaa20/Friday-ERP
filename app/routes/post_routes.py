# -*- coding: utf-8 -*-
"""HTTP POST route dispatcher for Friday ERP."""
import os, json, secrets, urllib.parse
from http.cookies import SimpleCookie
import db
from db import connect, check_login, money, num, today, now, now_sec, backup_db
from ui import login_page, layout
from pages import core, docs, pos, reset as preset
from services import chat_api, recovery_service as rec_svc, reset_service as reset_svc, audit_service as audit_svc
from routes import common


def _parse_req_float(raw, allow_zero=True):
    """Parse a required numeric string (supporting Arabic digits). Returns (float_val, err_msg)."""
    s = (raw or "").strip().translate(str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789"))
    if not s:
        return None, "required"
    try:
        v = float(s)
    except ValueError:
        return None, "invalid"
    if v != v or v < 0 or (not allow_zero and v <= 0):
        return None, "range"
    return v, ""


def _save_product_post(h, con, u, pid, g, files=None):
    """Create or update a product with optional description and uploaded image."""
    fnum = lambda v: db.num(v or 0)
    name = g("name")
    cur_p = con.execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone() if pid else None
    if not name:
        h.send_html(core.product_form(u, cur_p, error="الاسم مطلوب"), 400); return
    pr_raw = g("price_retail") or g("price")
    pr_val, pr_err = _parse_req_float(pr_raw, allow_zero=True)
    if pr_err:
        err_msg = "سعر بيع التجزئة مطلوب ولا يمكن تركه فارغاً" if pr_err == "required" else "أدخل سعر بيع تجزئة صحيحاً (0 فأكثر)"
        h.send_html(core.product_form(u, cur_p, error=err_msg), 400); return
    for opt_k, opt_lbl in [("cost", "سعر الشراء"), ("price_wholesale", "سعر الجملة"), ("stock", "الكمية"), ("min_stock", "حد التنبيه")]:
        raw_v = g(opt_k)
        if raw_v.strip():
            _, oerr = _parse_req_float(raw_v, allow_zero=True)
            if oerr:
                h.send_html(core.product_form(u, cur_p, error=f"أدخل قيمة رقمية صحيحة لحقل {opt_lbl}"), 400); return
    barcode = g("barcode")
    if barcode:
        dup = con.execute("SELECT id FROM products WHERE barcode=? AND active=1 AND id!=?", (barcode, pid or 0)).fetchone()
        if dup:
            h.send_html(core.product_form(u, cur_p, error="الباركود مستخدم بالفعل لمنتج آخر")); return
    old_img = (cur_p["image"] if cur_p and "image" in cur_p.keys() and cur_p["image"] else "") or ""
    new_img = old_img
    if g("remove_image") == "1":
        new_img = ""
    up_img = (files or {}).get("image")
    if up_img and up_img.get("data"):
        saved_fn, img_err = db.save_product_image(up_img["data"])
        if img_err:
            h.send_html(core.product_form(u, cur_p, error=img_err)); return
        new_img = saved_fn
    desc = g("description")
    code = g("code")[:80]
    vals = (
        name, g("unit", "قطعة"), g("category"), fnum(g("cost")), fnum(g("price_wholesale")),
        pr_val, fnum(g("stock")), fnum(g("min_stock")), barcode, g("expiry_date"),
        desc, new_img, code,
        g("unit2"), fnum(g("unit2_factor")) or 1, fnum(g("unit2_price")), fnum(g("unit2_price_wholesale")),
    )
    new_snap = {
        "name": name, "code": code, "unit": vals[1], "category": vals[2], "cost": vals[3],
        "price_wholesale": vals[4], "price_retail": vals[5], "stock": vals[6],
        "min_stock": vals[7], "barcode": barcode, "expiry_date": vals[9],
        "description": desc, "image": new_img,
    }
    if pid:
        old_snap = {
            "name": cur_p["name"],
            "code": (cur_p["code"] if "code" in cur_p.keys() else "") or "",
            "unit": cur_p["unit"], "category": cur_p["category"],
            "cost": cur_p["cost"], "price_wholesale": cur_p["price_wholesale"],
            "price_retail": cur_p["price_retail"], "stock": cur_p["stock"],
            "min_stock": cur_p["min_stock"], "barcode": cur_p["barcode"], "expiry_date": cur_p["expiry_date"],
            "description": (cur_p["description"] if "description" in cur_p.keys() else "") or "",
            "image": old_img,
        } if cur_p else {}
        con.execute(
            """UPDATE products SET name=?,unit=?,category=?,cost=?,price_wholesale=?,price_retail=?,
               stock=?,min_stock=?,barcode=?,expiry_date=?,description=?,image=?,code=?,
               unit2=?,unit2_factor=?,unit2_price=?,unit2_price_wholesale=? WHERE id=?""",
            vals + (pid,),
        )
        rec_svc.record_op(con, u, "update", "product", pid, name, prev_vals=old_snap, new_vals=new_snap)
        db.log(con, u["username"], "تعديل منتج", name, link=f"/products/{pid}", entity_type="product", entity_id=pid,
               module="products", record_type="product", record_id=pid, old_values=old_snap, new_values=new_snap)
        target_id = pid
    else:
        cur = con.execute(
            """INSERT INTO products(name,unit,category,cost,price_wholesale,price_retail,stock,min_stock,
               barcode,expiry_date,description,image,code,unit2,unit2_factor,unit2_price,unit2_price_wholesale,created_at)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            vals + (now(),),
        )
        target_id = cur.lastrowid
        rec_svc.record_op(con, u, "create", "product", target_id, name, prev_vals={}, new_vals=new_snap)
        db.log(con, u["username"], "إضافة منتج", name, link=f"/products/{target_id}", entity_type="product", entity_id=target_id,
               module="products", record_type="product", record_id=target_id, new_values=new_snap)
    con.commit()
    h.redirect(f"/products/{target_id}?msg=تم الحفظ")


def _bulk_soft_delete(con, u, table, entity_type, label_col, ids, module, extra_cond="1=1", extra_args=()):
    """Shared soft-delete helper for bulk deletion with operation history & audit logging."""
    deleted = 0
    failed = 0
    for raw_id in (ids or []):
        if not str(raw_id).isdigit():
            failed += 1
            continue
        eid = int(raw_id)
        row = con.execute(f"SELECT * FROM {table} WHERE id=? AND COALESCE(active,1)=1 AND ({extra_cond})", (eid, *extra_args)).fetchone()
        if not row:
            failed += 1
            continue
        lbl = row[label_col] if label_col in row.keys() else str(eid)
        con.execute(f"UPDATE {table} SET active=0, deleted_at=?, deleted_by=? WHERE id=?", (now_sec(), u["username"], eid))
        rec_svc.record_op(con, u, "delete", entity_type, eid, str(lbl), prev_vals={"active": 1}, new_vals={"active": 0})
        db.log(con, u["username"], f"حذف جماعي ({entity_type})", str(lbl), link=f"/{table}", module=module, record_type=entity_type, record_id=eid)
        deleted += 1
    return deleted, failed


def handle_post(h, sessions, fnum):
    h._body_consumed = False
    parts = h.path_parts()
    qs = h.parse_qs()
    c_ip = h.client_address[0] if getattr(h, "client_address", None) else ""
    c_ua = h.headers.get("User-Agent", "")
    if parts and parts[0] == "login":
        f = h.parse_form()
        uname_in = (f.get("username", [""])[0] or "").strip()
        pw_in = f.get("password", [""])[0]
        db.set_req_context(c_ip, "", None, c_ua)
        u = check_login(uname_in, pw_in)
        want_role = (f.get("role", [""])[0] or "").strip()
        if u and want_role and u.get("role") != want_role:
            con_f = connect()
            try:
                db.log(con_f, uname_in, "محاولة دخول فاشلة", f"عدم تطابق نوع الحساب ({want_role})", link="/activity",
                       module="auth", category="security", severity="high", status="failed", record_type="user", record_id=u["id"])
                con_f.commit()
            finally:
                con_f.close()
            h.send_html(login_page("ده حساب " + ("مدير" if u.get("role") == "admin" else "موظف") + " - اختار النوع الصحيح من فوق"))
            return
        if u:
            tok = secrets.token_hex(16)
            con2 = connect()
            try:
                con2.execute("UPDATE users SET last_login_at=? WHERE id=?", (now_sec(), u["id"]))
                db.update_presence(con2, u["id"], force=True)
                db.set_req_context(c_ip, tok, u["id"], c_ua)
                db.log(con2, u["username"], "تسجيل دخول", "", link="/activity",
                       module="auth", category="security", severity="info", record_type="user", record_id=u["id"])
                con2.commit()
            finally:
                con2.close()
            sessions[tok] = u
            db.save_session(tok, u["id"], ip_address=c_ip, user_agent=c_ua)
            h.send_response(303)
            h.send_header("Location", "/")
            h.send_header("Set-Cookie", f"sid={tok}; Path=/; HttpOnly; SameSite=Lax")
            h.send_header("Content-Length", "0")
            h.end_headers()
        else:
            con_f = connect()
            try:
                db.log(con_f, uname_in or "unknown", "محاولة دخول فاشلة", "اسم المستخدم أو كلمة السر غير صحيحة", link="/activity",
                       module="auth", category="security", severity="high", status="failed")
                con_f.commit()
            finally:
                con_f.close()
            h.send_html(login_page("بيانات الدخول غير صحيحة"))
        return

    u = h.user()
    c_sid = ""
    if u:
        ck = SimpleCookie(h.headers.get("Cookie", ""))
        if ck.get("sid"):
            c_sid = ck["sid"].value
    db.set_req_context(c_ip, c_sid, u["id"] if u else None, c_ua)
    if not u:
        if parts and parts[0] == "api":
            h.send_json({"ok": False, "error": "Unauthorized"}, 401); return
        h.redirect("/login"); return

    # Chat & Profile APIs (JSON & Multipart handled before form decode!)
    if parts and parts[0] == "api":
        con = connect()
        try:
            db.update_presence(con, u["id"])
            if parts == ["api", "parties"]:
                data = h.parse_json()
                pkind = (data.get("kind") or "client").strip()
                name_p = (data.get("name") or "").strip()
                phone_p = (data.get("phone") or "").strip()
                if pkind not in ("client", "supplier"):
                    h.send_json({"ok": False, "error": "Invalid kind"}, 400); return
                req_perm = "clients" if pkind == "client" else "suppliers"
                if not db.can(u, req_perm):
                    h.send_json({"ok": False, "error": "صفحة غير مسموحة لحسابك"}, 403); return
                if not name_p:
                    h.send_json({"ok": False, "error": "الاسم مطلوب"}, 400); return
                if pkind == "client":
                    cur_p = con.execute("INSERT INTO clients(name,phone,type,created_at) VALUES(?,?,?,?)", (name_p, phone_p, "retail", now()))
                    pid_n = cur_p.lastrowid
                    rec_svc.record_op(con, u, "create", "client", pid_n, name_p, prev_vals={}, new_vals={"name": name_p, "phone": phone_p})
                    db.log(con, u["username"], "إضافة عميل", name_p, link=f"/clients/{pid_n}", module="clients", record_type="client", record_id=pid_n)
                    party_obj = {"id": pid_n, "name": name_p, "phone": phone_p, "type": "retail", "company": ""}
                else:
                    cur_p = con.execute("INSERT INTO suppliers(name,phone,created_at) VALUES(?,?,?)", (name_p, phone_p, now()))
                    pid_n = cur_p.lastrowid
                    rec_svc.record_op(con, u, "create", "supplier", pid_n, name_p, prev_vals={}, new_vals={"name": name_p, "phone": phone_p})
                    db.log(con, u["username"], "إضافة مورد", name_p, link=f"/suppliers/{pid_n}", module="suppliers", record_type="supplier", record_id=pid_n)
                    party_obj = {"id": pid_n, "name": name_p, "phone": phone_p, "type": "retail", "company": ""}
                con.commit()
                h.send_json({"ok": True, "party": party_obj}); return
            if parts == ["api", "profile", "avatar"]:
                chat_api.handle_profile_avatar_post(h, con, u, sessions_cache=sessions); return
            if len(parts) == 4 and parts[1] == "users" and parts[2].isdigit() and parts[3] == "avatar":
                chat_api.handle_profile_avatar_post(h, con, u, target_uid=int(parts[2]), sessions_cache=sessions); return
            if len(parts) >= 2 and parts[1] == "catalog":
                if not db.can(u, "products"):
                    h.send_json({"ok": False, "error": "صفحة غير مسموحة لحسابك"}, 403); return
                if len(parts) == 2:
                    d = h.parse_json()
                    nm = (d.get("name") or "").strip()
                    if not nm:
                        h.send_json({"ok": False, "error": "اسم المنتج مطلوب"}, 400); return
                    try:
                        pr = float(d.get("price"))
                        if pr < 0 or pr != pr:
                            raise ValueError()
                    except (TypeError, ValueError):
                        h.send_json({"ok": False, "error": "أدخل سعراً صحيحاً (أكبر من أو يساوي 0)"}, 400); return
                    cat_v = (d.get("category") or "").strip()[:100]
                    desc_v = (d.get("description") or "").strip()[:800]
                    ts_c = now_sec()
                    cur_c = con.execute(
                        "INSERT INTO product_catalog(name,price,category,description,created_by,created_at,updated_at) VALUES(?,?,?,?,?,?,?)",
                        (nm[:160], pr, cat_v, desc_v, u["username"], ts_c, ts_c),
                    )
                    cid_new = cur_c.lastrowid
                    db.log(con, u["username"], "إضافة منتج للكتالوج", f"{nm} ({pr})", link="/catalog",
                           module="products", record_type="product_catalog", record_id=cid_new,
                           new_values={"name": nm, "price": pr, "category": cat_v})
                    con.commit()
                    row_n = con.execute("SELECT * FROM product_catalog WHERE id=?", (cid_new,)).fetchone()
                    h.send_json({"ok": True, "item": dict(row_n)}); return
                if len(parts) == 4 and parts[2].isdigit() and parts[3] in ("update", "delete"):
                    cid_cat = int(parts[2])
                    old_cat = con.execute("SELECT * FROM product_catalog WHERE id=? AND COALESCE(active,1)=1", (cid_cat,)).fetchone()
                    if not old_cat:
                        h.send_json({"ok": False, "error": "المنتج غير موجود"}, 404); return
                    if parts[3] == "delete":
                        con.execute(
                            "UPDATE product_catalog SET active=0, deleted_at=?, deleted_by=?, deletion_reason='حذف من كتالوج الأسعار' WHERE id=?",
                            (now_sec(), u["username"], cid_cat),
                        )
                        rec_svc.record_op(con, u, "delete", "catalog", cid_cat, old_cat["name"],
                                          prev_vals={"name": old_cat["name"], "price": old_cat["price"], "active": 1},
                                          new_vals={"active": 0})
                        db.log(con, u["username"], "حذف منتج من الكتالوج", old_cat["name"], link="/trash",
                               module="products", record_type="catalog", record_id=cid_cat,
                               old_values={"name": old_cat["name"], "price": old_cat["price"]}, new_values={"active": 0})
                        con.commit()
                        h.send_json({"ok": True, "deleted_id": cid_cat}); return
                    d = h.parse_json()
                    nm = (d.get("name") or "").strip()
                    if not nm:
                        h.send_json({"ok": False, "error": "اسم المنتج مطلوب"}, 400); return
                    try:
                        pr = float(d.get("price"))
                        if pr < 0 or pr != pr:
                            raise ValueError()
                    except (TypeError, ValueError):
                        h.send_json({"ok": False, "error": "أدخل سعراً صحيحاً (أكبر من أو يساوي 0)"}, 400); return
                    cat_v = (d.get("category") or "").strip()[:100]
                    desc_v = (d.get("description") or "").strip()[:800]
                    con.execute(
                        "UPDATE product_catalog SET name=?, price=?, category=?, description=?, updated_at=? WHERE id=?",
                        (nm[:160], pr, cat_v, desc_v, now_sec(), cid_cat),
                    )
                    db.log(con, u["username"], "تعديل منتج بالكتالوج", f"{nm} ({pr})", link="/catalog",
                           module="products", record_type="product_catalog", record_id=cid_cat,
                           old_values={"name": old_cat["name"], "price": old_cat["price"], "category": old_cat["category"]},
                           new_values={"name": nm, "price": pr, "category": cat_v})
                    con.commit()
                    row_u = con.execute("SELECT * FROM product_catalog WHERE id=?", (cid_cat,)).fetchone()
                    h.send_json({"ok": True, "item": dict(row_u)}); return
            if parts == ["api", "chat", "conversations"]:
                data = h.parse_json()
                kind = data.get("kind", "direct")
                if kind == "announcement":
                    if not db.can(u, "chat_announce"):
                        h.send_json({"ok": False, "error": "صفحة غير مسموحة لحسابك"}, 403); return
                    title = (data.get("title") or "").strip()
                    if not title:
                        h.send_json({"ok": False, "error": "الاسم مطلوب"}, 400); return
                    all_uids = [r["id"] for r in con.execute("SELECT id FROM users").fetchall()]
                    cid = db.create_group_conversation(con, u["id"], title, all_uids)
                    con.execute("UPDATE conversations SET is_announcement=1 WHERE id=?", (cid,))
                elif kind == "group":
                    if not db.can(u, "chat_groups"):
                        h.send_json({"ok": False, "error": "صفحة غير مسموحة لحسابك"}, 403); return
                    title = (data.get("title") or "").strip()
                    if not title:
                        h.send_json({"ok": False, "error": "الاسم مطلوب"}, 400); return
                    dept = (data.get("department") or "").strip()
                    cid = db.create_group_conversation(con, u["id"], title, data.get("user_ids") or [])
                    if dept:
                        con.execute("UPDATE conversations SET department=? WHERE id=?", (dept, cid))
                else:
                    other_id = int(data.get("user_id") or 0)
                    if not other_id or not con.execute("SELECT id FROM users WHERE id=?", (other_id,)).fetchone():
                        h.send_json({"ok": False, "error": "المستخدم غير موجود"}, 400); return
                    cid = db.get_or_create_dm(con, u["id"], other_id)
                con.commit()
                db.push_event("conv_new", conv_id=cid)
                h.send_json({"ok": True, "id": cid}); return

            if len(parts) == 5 and parts[1] == "chat" and parts[2] == "conversations" and parts[3].isdigit() and parts[4] == "messages":
                chat_api.handle_chat_message_post(h, con, u, int(parts[3])); return

            if len(parts) == 5 and parts[1] == "chat" and parts[2] == "conversations" and parts[3].isdigit() and parts[4] == "pin":
                chat_api.handle_chat_conv_pin(h, con, u, int(parts[3])); return

            if len(parts) == 5 and parts[1] == "chat" and parts[2] == "conversations" and parts[3].isdigit() and parts[4] == "delete":
                chat_api.handle_chat_conv_delete(h, con, u, int(parts[3])); return

            if len(parts) == 5 and parts[1] == "chat" and parts[2] == "conversations" and parts[3].isdigit() and parts[4] == "members":
                chat_api.handle_chat_conv_members(h, con, u, int(parts[3]), is_post=True); return

            if parts == ["api", "chat", "messages", "bulk-delete"]:
                chat_api.handle_chat_bulk_delete(h, con, u); return

            if len(parts) == 5 and parts[1] == "chat" and parts[2] == "messages" and parts[3].isdigit() and parts[4] == "edit":
                chat_api.handle_chat_message_edit(h, con, u, int(parts[3])); return

            if len(parts) == 5 and parts[1] == "chat" and parts[2] == "messages" and parts[3].isdigit() and parts[4] == "delete":
                chat_api.handle_chat_message_delete(h, con, u, int(parts[3])); return

            if len(parts) == 5 and parts[1] == "chat" and parts[2] == "messages" and parts[3].isdigit() and parts[4] == "pin":
                chat_api.handle_chat_message_pin(h, con, u, int(parts[3])); return

            if len(parts) == 5 and parts[1] == "chat" and parts[2] == "conversations" and parts[3].isdigit() and parts[4] == "read":
                cid = int(parts[3])
                if not db.is_conv_member(con, cid, u["id"]):
                    h.send_json({"ok": False, "error": "غير مسموح"}, 403); return
                max_row = con.execute("SELECT COALESCE(MAX(id),0) m FROM messages WHERE conversation_id=?", (cid,)).fetchone()
                max_id = max_row["m"] if max_row else 0
                ts = now_sec()
                con.execute("UPDATE conversation_participants SET last_read_message_id=MAX(COALESCE(last_read_message_id,0),?) WHERE conversation_id=? AND user_id=?",
                            (max_id, cid, u["id"]))
                unread_rows = con.execute("SELECT id FROM messages WHERE conversation_id=? AND sender_id!=? AND id<=?", (cid, u["id"], max_id)).fetchall()
                for ur in unread_rows:
                    con.execute("INSERT OR IGNORE INTO message_read_receipts(message_id,user_id,read_at) VALUES(?,?,?)", (ur["id"], u["id"], ts))
                con.commit()
                db.push_event("chat_read", conv_id=cid)
                h.send_json({"ok": True}); return

            if len(parts) == 4 and parts[1] == "tasks" and parts[2].isdigit() and parts[3] == "status":
                tid = int(parts[2])
                trow = con.execute("SELECT * FROM tasks WHERE id=?", (tid,)).fetchone()
                if not trow:
                    h.send_json({"ok": False, "error": "Not found"}, 404); return
                if not (db.can(u, "tasks_manage") or trow["assigned_to"] == u["id"] or trow["created_by"] == u["id"]):
                    h.send_json({"ok": False, "error": "غير مسموح"}, 403); return
                d = h.parse_json()
                new_st = (d.get("status") or "").strip()
                if new_st not in ("todo", "in_progress", "review", "completed", "cancelled"):
                    h.send_json({"ok": False, "error": "Invalid status"}, 400); return
                prog = 100 if new_st == "completed" else trow["progress"]
                comp_at = now_sec() if new_st == "completed" else trow["completed_at"]
                con.execute("UPDATE tasks SET status=?, progress=?, completed_at=?, updated_at=? WHERE id=?",
                            (new_st, prog, comp_at, now_sec(), tid))
                db.log(con, u["username"], "تحديث حالة مهمة", f"#{tid}: {trow['status']} → {new_st}",
                       link=f"/tasks/{tid}", module="tasks", record_type="task", record_id=tid,
                       old_values={"status": trow["status"]}, new_values={"status": new_st})
                con.commit()
                h.send_json({"ok": True}); return

            h.send_json({"ok": False, "error": "Not found"}, 404); return
        finally:
            con.close()

    # Multipart Document Uploads (before urlencoded parse_form!)
    if parts and len(parts) == 3 and parts[0] == "tasks" and parts[1].isdigit() and parts[2] == "attachments":
        tid = int(parts[1])
        ctype = h.headers.get("Content-Type", "")
        raw_b = h._read_body(22 * 1024 * 1024)
        _, files = chat_api.parse_multipart(ctype, raw_b)
        up_f = files.get("file")
        if not up_f or not up_f["data"]:
            h.redirect(f"/tasks/{tid}?err=اختر ملفاً صالحاً"); return
        mime, ext, ferr = chat_api.validate_chat_file(up_f["filename"], up_f["data"])
        if ferr:
            h.redirect(f"/tasks/{tid}?err={urllib.parse.quote(ferr)}"); return
        os.makedirs(db.DOCS_UPLOAD_DIR, exist_ok=True)
        stored = secrets.token_hex(16) + ext
        with open(os.path.join(db.DOCS_UPLOAD_DIR, stored), "wb") as fp:
            fp.write(up_f["data"])
        con = connect()
        try:
            con.execute("INSERT INTO task_attachments(task_id,file_name,stored_name,mime_type,file_size,uploaded_by,created_at) VALUES(?,?,?,?,?,?,?)",
                        (tid, up_f["filename"], stored, mime, len(up_f["data"]), u["username"], now_sec()))
            con.execute("UPDATE tasks SET updated_at=? WHERE id=?", (now_sec(), tid))
            db.log(con, u["username"], "إرفاق ملف بمهمة", f"{up_f['filename']} (#{tid})",
                   link=f"/tasks/{tid}", module="tasks", record_type="task", record_id=tid)
            con.commit()
        finally:
            con.close()
        h.redirect(f"/tasks/{tid}?msg=تم رفع المرفق"); return

    if parts and ((parts == ["kb", "articles", "new"]) or (len(parts) == 3 and parts[0] == "kb" and parts[1].isdigit() and parts[2] == "update")):
        if not h.gate(u, "kb_manage"): return
        ctype = h.headers.get("Content-Type", "")
        raw_b = h._read_body(22 * 1024 * 1024)
        fields, files = chat_api.parse_multipart(ctype, raw_b)
        fg = lambda k, d="": (fields.get(k, [d])[0] or d).strip()
        title_k = fg("title")
        body_k = fg("body")
        pinned_k = 1 if fg("pinned") == "1" else 0
        ack_k = 1 if fg("requires_ack") == "1" else 0
        up_f = files.get("file")
        stored_fn, orig_fn, mime_k, fsz_k = "", "", "", 0
        if up_f and up_f["data"]:
            mime_k, ext_k, ferr = chat_api.validate_chat_file(up_f["filename"], up_f["data"])
            if ferr:
                back = "/kb" if parts[1] == "articles" else f"/kb/{parts[1]}"
                h.redirect(f"{back}?err={urllib.parse.quote(ferr)}"); return
            os.makedirs(db.DOCS_UPLOAD_DIR, exist_ok=True)
            stored_fn = secrets.token_hex(16) + ext_k
            orig_fn = up_f["filename"]
            fsz_k = len(up_f["data"])
            with open(os.path.join(db.DOCS_UPLOAD_DIR, stored_fn), "wb") as fp:
                fp.write(up_f["data"])
        con = connect()
        try:
            ts_k = now_sec()
            if parts[1] == "articles":
                cat_id = int(fg("category_id", "1") or 1)
                min_role = "admin" if fg("min_role") == "admin" else "all"
                cur_k = con.execute("""
                    INSERT INTO kb_articles(category_id,title,body,min_role,pinned,version,requires_ack,file_name,stored_name,mime_type,file_size,created_by,updated_by,created_at,updated_at)
                    VALUES(?,?,?,?,?,1,?,?,?,?,?,?,?,?,?)
                """, (cat_id, title_k, body_k, min_role, pinned_k, ack_k, orig_fn, stored_fn, mime_k, fsz_k, u["username"], u["username"], ts_k, ts_k))
                aid = cur_k.lastrowid
                con.execute("INSERT INTO kb_revisions(article_id,version,title,body,file_name,stored_name,edited_by,created_at) VALUES(?,1,?,?,?,?,?,?)",
                            (aid, title_k, body_k, orig_fn, stored_fn, u["username"], ts_k))
                db.log(con, u["username"], "إضافة مقال قاعدة معرفة", title_k, link=f"/kb/{aid}", module="kb", record_type="kb", record_id=aid)
                if ack_k:
                    db.notify(con, "system", f"سياسة / مقال جديد يتطلب إقراراً: {title_k}",
                              body=f"يرجى مراجعة المقال وإقرار الاطلاع", link=f"/kb/{aid}",
                              audience="all" if min_role == "all" else "admin", priority="high", entity_type="kb", entity_id=aid)
                con.commit()
                h.redirect(f"/kb/{aid}?msg=تم النشر"); return
            else:
                aid = int(parts[1])
                old_a = con.execute("SELECT * FROM kb_articles WHERE id=?", (aid,)).fetchone()
                if not old_a:
                    h.redirect("/kb?err=غير موجود"); return
                nver = int(old_a["version"] or 1) + 1
                use_fn = orig_fn or old_a["file_name"]
                use_st = stored_fn or old_a["stored_name"]
                use_mm = mime_k or old_a["mime_type"]
                use_sz = fsz_k or old_a["file_size"]
                con.execute("""
                    UPDATE kb_articles SET title=?, body=?, pinned=?, requires_ack=?, version=?,
                           file_name=?, stored_name=?, mime_type=?, file_size=?, updated_by=?, updated_at=?
                    WHERE id=?
                """, (title_k, body_k, pinned_k, ack_k, nver, use_fn, use_st, use_mm, use_sz, u["username"], ts_k, aid))
                con.execute("INSERT INTO kb_revisions(article_id,version,title,body,file_name,stored_name,edited_by,created_at) VALUES(?,?,?,?,?,?,?,?)",
                            (aid, nver, title_k, body_k, use_fn, use_st, u["username"], ts_k))
                db.log(con, u["username"], "تحديث مقال قاعدة معرفة", f"{title_k} (v{nver})", link=f"/kb/{aid}",
                       module="kb", record_type="kb", record_id=aid, old_values={"version": old_a["version"], "title": old_a["title"]},
                       new_values={"version": nver, "title": title_k})
                con.commit()
                h.redirect(f"/kb/{aid}?msg=تم حفظ الإصدار v{nver}"); return
        finally:
            con.close()

    # Multipart Document Uploads (before urlencoded parse_form!)
    if parts and len(parts) == 3 and parts[0] == "clients" and parts[1].isdigit() and parts[2] == "documents":
        if not h.gate(u, "clients"): return
        cid_cl = int(parts[1])
        ctype = h.headers.get("Content-Type", "")
        raw_b = h._read_body(22 * 1024 * 1024)
        fields, files = chat_api.parse_multipart(ctype, raw_b)
        up_f = files.get("file")
        title_d = (fields.get("title", [""])[0] or "").strip()
        if not up_f or not up_f["data"]:
            h.redirect(f"/clients/{cid_cl}?err=اختر ملفاً صالحاً"); return
        mime, ext, ferr = chat_api.validate_chat_file(up_f["filename"], up_f["data"])
        if ferr:
            h.redirect(f"/clients/{cid_cl}?err={urllib.parse.quote(ferr)}"); return
        os.makedirs(db.DOCS_UPLOAD_DIR, exist_ok=True)
        stored = secrets.token_hex(16) + ext
        with open(os.path.join(db.DOCS_UPLOAD_DIR, stored), "wb") as fp:
            fp.write(up_f["data"])
        con = connect()
        try:
            con.execute("""INSERT INTO client_documents(client_id,title,file_name,stored_name,mime_type,file_size,uploaded_by,created_at)
                VALUES(?,?,?,?,?,?,?,?)""", (cid_cl, title_d or up_f["filename"], up_f["filename"], stored, mime, len(up_f["data"]), u["username"], now_sec()))
            db.log(con, u["username"], "رفع مستند عميل", f"{up_f['filename']} (عميل #{cid_cl})", link=f"/clients/{cid_cl}",
                   module="clients", record_type="client", record_id=cid_cl, new_values={"file_name": up_f["filename"], "title": title_d})
            con.commit()
        finally:
            con.close()
        h.redirect(f"/clients/{cid_cl}?msg=تم رفع المستند"); return

    # Multipart Product Save / Edit (optional image upload)
    if parts and parts[0] == "products" and "multipart/form-data" in (h.headers.get("Content-Type", "") or "") and (len(parts) == 1 or (len(parts) == 2 and parts[1].isdigit())):
        if not h.gate(u, "products"): return
        ctype = h.headers.get("Content-Type", "")
        raw_b = h._read_body(12 * 1024 * 1024)
        fields, files = chat_api.parse_multipart(ctype, raw_b)
        gm = lambda k, d="": (fields.get(k, [d])[0] or d).strip()
        pid_m = int(parts[1]) if len(parts) == 2 and parts[1].isdigit() else (int(gm("id")) if gm("id").isdigit() else None)
        con = connect()
        try:
            _save_product_post(h, con, u, pid_m, gm, files)
            return
        finally:
            con.close()

    f = h.parse_form()
    g = lambda k, d="": (f.get(k, [d])[0] or d).strip()
    con = connect()
    try:
        r = parts[0] if parts else ""
        pid = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else None

        if r == "notifications":
            if len(parts) > 1 and parts[1] == "read-all":
                db.notif_read_all(con, u)
                con.commit()
                if qs.get("next"):
                    h.redirect(qs["next"]); return
                if qs.get("json") == "1":
                    h.send_json({"ok": True, "unread": db.notif_count(con, u)}); return
                h.send_html("ok"); return
            if len(parts) > 1 and parts[1] == "preferences":
                prefs = {f"mute_{k}": True for k in common.NOTIF_CATS if g(f"mute_{k}") == "1"}
                db.notif_prefs_set(con, u["id"], prefs)
                con.commit()
                h.redirect("/notifications/preferences?msg=تم حفظ التفضيلات"); return
            if pid and len(parts) > 2 and parts[2] == "toggle":
                mark_read = qs.get("read", "1") == "1"
                db.notif_set_read(con, u, pid, mark_read)
                con.commit()
                if qs.get("next"):
                    h.redirect(qs["next"]); return
                if qs.get("json") == "1":
                    h.send_json({"ok": True, "unread": db.notif_count(con, u)}); return
                h.send_html("ok"); return
            if pid and len(parts) > 2 and parts[2] == "delete":
                ok_nd = db.notif_delete(con, u, pid)
                if ok_nd:
                    con.commit()
                    if qs.get("next"):
                        h.redirect(qs["next"]); return
                    h.send_json({"ok": True, "unread": db.notif_count(con, u)}); return
                if qs.get("next"):
                    sep = "&" if "?" in qs["next"] else "?"
                    h.redirect(f"{qs['next']}{sep}err=غير مسموح بحذف هذا الإشعار"); return
                h.send_json({"ok": False, "error": "غير مسموح بحذف هذا الإشعار"}, 403); return
            if len(parts) > 1 and parts[1] == "bulk-delete":
                del_cnt, den_cnt = db.notif_bulk_delete(con, u, f.get("ids", []))
                con.commit()
                msg_n = f"تم حذف {del_cnt} إشعار" + (f" (تعذر حذف {den_cnt} لعدم الصلاحية)" if den_cnt else "")
                h.redirect(qs.get("next") or f"/notifications/history?msg={urllib.parse.quote(msg_n)}"); return
            if len(parts) > 1 and parts[1] == "clear-all":
                del_cnt, den_cnt = db.notif_clear_all(con, u)
                con.commit()
                if qs.get("next"):
                    msg_n = f"تم حذف {del_cnt} إشعار" + (f" (تعذر حذف {den_cnt})" if den_cnt else "")
                    sep = "&" if "?" in qs["next"] else "?"
                    h.redirect(f"{qs['next']}{sep}msg={urllib.parse.quote(msg_n)}"); return
                if del_cnt == 0 and den_cnt > 0:
                    h.send_json({"ok": False, "error": "غير مسموح بحذف هذه الإشعارات"}, 403); return
                h.send_json({"ok": True, "deleted": del_cnt, "unread": db.notif_count(con, u)}); return

        if r == "products":
            if not h.gate(u, "products"): return
            if pid and len(parts) == 5 and parts[2] == "batches" and parts[3].isdigit() and parts[4] == "delete":
                bid = int(parts[3])
                brow = con.execute("SELECT * FROM batches WHERE id=? AND product_id=?", (bid, pid)).fetchone()
                prow = con.execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
                if not brow or not prow:
                    h.redirect(f"/products/{pid}?err=التشغيلة غير موجودة"); return
                if brow["purchase_invoice_id"]:
                    h.redirect(f"/products/{pid}?err=لا يمكن حذف تشغيلة مرتبطة بفاتورة شراء مباشرة"); return
                if float(brow["qty_remaining"] or 0) != float(brow["qty_in"] or 0):
                    h.redirect(f"/products/{pid}?err=لا يمكن حذف تشغيلة تم استهلاك جزء منها بالفعل"); return
                q_rem = float(brow["qty_remaining"] or 0)
                old_stk = float(prow["stock"] or 0)
                new_stk = max(0.0, round(old_stk - q_rem, 4))
                con.execute("DELETE FROM batches WHERE id=?", (bid,))
                con.execute("UPDATE products SET stock=? WHERE id=?", (new_stk, pid))
                db.log(con, u["username"], "حذف تشغيلة مخزون", f"{prow['name']} (-{q_rem:g})",
                       link=f"/products/{pid}", module="products", record_type="product", record_id=pid,
                       old_values={"stock": old_stk, "batch_id": bid}, new_values={"stock": new_stk})
                con.commit()
                h.redirect(f"/products/{pid}?msg=تم حذف التشغيلة وتحديث المخزون"); return
            if len(parts) > 1 and parts[1] == "bulk-delete":
                d_cnt, f_cnt = _bulk_soft_delete(con, u, "products", "product", "name", f.get("ids", []), "products")
                con.commit()
                h.redirect(f"/products?msg={urllib.parse.quote(f'تم نقل {d_cnt} منتج إلى سلة المحذوفات' + (f' (فشل {f_cnt})' if f_cnt else ''))}"); return
            if pid and len(parts) > 2 and parts[2] == "adjust":
                p = con.execute("SELECT * FROM products WHERE id=? AND active=1", (pid,)).fetchone()
                if not p:
                    h.redirect("/products"); return
                delta = fnum(g("delta"))
                reason_adj = g("reason")
                if delta == 0 or not reason_adj:
                    h.redirect(f"/products/{pid}?msg=أدخل كمية تسوية وسبب صحيح"); return
                old_stock = float(p["stock"] or 0)
                new_stock = round(old_stock + delta, 4)
                if new_stock < 0:
                    h.redirect(f"/products/{pid}?msg=لا يمكن أن يصبح المخزون أقل من صفر"); return
                con.execute("UPDATE products SET stock=? WHERE id=?", (new_stock, pid))
                if delta > 0:
                    con.execute("INSERT INTO batches(product_id,purchase_invoice_id,qty_in,qty_remaining,cost,expiry_date,date,created_at) VALUES(?,?,?,?,?,?,?,?)",
                                (pid, None, delta, delta, float(p["cost"] or 0), p["expiry_date"] or "", today(), now()))
                else:
                    db.fefo_deduct(con, pid, abs(delta))
                rec_svc.record_op(
                    con, u, "adjust", "inventory_adjust", pid, p["name"],
                    prev_vals={"stock": old_stock},
                    new_vals={"stock": new_stock, "delta": delta, "reason": reason_adj},
                    requires_approval=True, reason=reason_adj,
                )
                db.log(con, u["username"], "تسوية مخزون", f"{p['name']}: {delta:+g} ({reason_adj})",
                       link=f"/products/{pid}", entity_type="product", entity_id=pid,
                       module="products", record_type="product", record_id=pid,
                       old_values={"stock": old_stock}, new_values={"stock": new_stock}, reason=reason_adj)
                con.commit(); h.redirect(f"/products/{pid}?msg=تم تطبيق تسوية المخزون"); return
            if pid and len(parts) > 3 and parts[2] == "barcode" and parts[3] == "clear":
                p = con.execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
                if p:
                    old_bc = p["barcode"] or ""
                    con.execute("UPDATE products SET barcode='' WHERE id=?", (pid,))
                    db.log(con, u["username"], "حذف باركود منتج", p["name"], link=f"/products/{pid}", entity_type="product", entity_id=pid,
                           module="products", record_type="product", record_id=pid,
                           old_values={"barcode": old_bc}, new_values={"barcode": ""})
                    con.commit()
                    h.redirect(f"/products/{pid}?msg=تم حذف الباركود"); return
                h.redirect("/products"); return
            if pid and len(parts) > 2 and parts[2] == "barcode":
                p = con.execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
                if p:
                    new_bc = db.generate_unique_barcode(con, pid)
                    con.execute("UPDATE products SET barcode=? WHERE id=?", (new_bc, pid))
                    db.log(con, u["username"], "توليد باركود", p["name"], link=f"/products/{pid}", entity_type="product", entity_id=pid,
                           module="products", record_type="product", record_id=pid,
                           old_values={"barcode": p["barcode"] or ""}, new_values={"barcode": new_bc})
                    con.commit()
                    h.redirect(f"/products/{pid}?msg=تم الحفظ"); return
                h.redirect("/products"); return
            if pid and len(parts) > 2 and parts[2] == "delete":
                row = con.execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
                con.execute("UPDATE products SET active=0, deleted_at=?, deleted_by=?, deletion_reason=? WHERE id=?",
                            (now_sec(), u["username"], g("reason"), pid))
                old_v = {"name": row["name"], "stock": row["stock"], "price_retail": row["price_retail"], "active": 1} if row else {}
                if row:
                    rec_svc.record_op(con, u, "delete", "product", pid, row["name"], prev_vals=old_v, new_vals={"active": 0}, reason=g("reason"))
                db.log(con, u["username"], "حذف منتج", row["name"] if row else str(pid), link="/products",
                       module="products", record_type="product", record_id=pid, old_values=old_v, new_values={"active": 0}, reason=g("reason"))
                con.commit(); h.redirect("/products?msg=تم حذف المنتج"); return
            if pid and len(parts) > 2 and parts[2] == "comments":
                prow_c = con.execute("SELECT id, name FROM products WHERE id=?", (pid,)).fetchone()
                if not prow_c:
                    h.redirect("/products"); return
                if len(parts) == 3:
                    cbody = g("body")
                    if not cbody:
                        h.redirect(f"/products/{pid}?err=أدخل نص التعليق#comments"); return
                    cur_c = con.execute(
                        "INSERT INTO product_comments(product_id,user_id,username,body,created_at) VALUES(?,?,?,?,?)",
                        (pid, u["id"], u["username"], cbody, now_sec()),
                    )
                    db.log(con, u["username"], "إضافة تعليق منتج", f"{prow_c['name']}: {cbody[:60]}", link=f"/products/{pid}#comments",
                           module="products", record_type="product_comment", record_id=cur_c.lastrowid)
                    con.commit()
                    h.redirect(f"/products/{pid}?msg=تم إضافة التعليق#comments"); return
                cid = int(parts[3]) if len(parts) > 3 and parts[3].isdigit() else None
                crow = con.execute("SELECT * FROM product_comments WHERE id=? AND product_id=?", (cid, pid)).fetchone() if cid else None
                if not crow:
                    h.redirect(f"/products/{pid}?err=التعليق غير موجود#comments"); return
                can_edit_cm = (u.get("role") == "admin") or db.can(u, "products") or (int(crow["user_id"] or 0) == int(u["id"]))
                if not can_edit_cm:
                    h.send_html("forbidden", 403); return
                if len(parts) == 5 and parts[4] == "edit":
                    nbody = g("body")
                    if not nbody:
                        h.redirect(f"/products/{pid}?err=نص التعليق لا يمكن أن يكون فارغاً#comments"); return
                    con.execute("UPDATE product_comments SET body=?, updated_at=? WHERE id=?", (nbody, now_sec(), cid))
                    db.log(con, u["username"], "تعديل تعليق منتج", prow_c["name"], link=f"/products/{pid}#comments",
                           module="products", record_type="product_comment", record_id=cid,
                           old_values={"body": crow["body"]}, new_values={"body": nbody})
                    con.commit()
                    h.redirect(f"/products/{pid}?msg=تم تحديث التعليق#comments"); return
                if len(parts) == 5 and parts[4] == "delete":
                    con.execute("DELETE FROM product_comments WHERE id=?", (cid,))
                    db.log(con, u["username"], "حذف تعليق منتج", prow_c["name"], link=f"/products/{pid}#comments",
                           module="products", record_type="product_comment", record_id=cid,
                           old_values={"body": crow["body"]})
                    con.commit()
                    h.redirect(f"/products/{pid}?msg=تم حذف التعليق#comments"); return
                h.redirect(f"/products/{pid}#comments"); return
            _save_product_post(h, con, u, pid, g); return

        if r == "clients":
            if not h.gate(u, "clients"): return
            if len(parts) == 4 and parts[1] == "followups" and parts[2].isdigit() and parts[3] == "done":
                fid = int(parts[2])
                con.execute("UPDATE client_followups SET status='done', completed_at=? WHERE id=?", (now_sec(), fid))
                con.commit()
                cid_back = qs.get("cid", "")
                h.redirect(f"/clients/{cid_back}?msg=تم إتمام المتابعة" if cid_back.isdigit() else "/clients"); return
            if pid and len(parts) > 2 and parts[2] == "meta":
                seg = g("segment", "regular")
                tgs = g("tags")
                auid_s = g("assigned_user_id")
                auid = int(auid_s) if auid_s.isdigit() else None
                old_c = con.execute("SELECT segment,tags,assigned_user_id FROM clients WHERE id=?", (pid,)).fetchone()
                con.execute("UPDATE clients SET segment=?,tags=?,assigned_user_id=? WHERE id=?", (seg, tgs, auid, pid))
                db.log(con, u["username"], "تحديث تصنيف عميل", f"عميل #{pid}", link=f"/clients/{pid}",
                       module="clients", record_type="client", record_id=pid,
                       old_values=dict(old_c) if old_c else {}, new_values={"segment": seg, "tags": tgs, "assigned_user_id": auid})
                con.commit(); h.redirect(f"/clients/{pid}?msg=تم الحفظ"); return
            if pid and len(parts) == 3 and parts[2] == "notes":
                note_txt = g("note")
                if note_txt:
                    con.execute("INSERT INTO client_notes(client_id,author_id,author_name,note,created_at) VALUES(?,?,?,?,?)",
                                (pid, u["id"], u["username"], note_txt, now_sec()))
                    db.log(con, u["username"], "إضافة ملاحظة عميل", note_txt[:80], link=f"/clients/{pid}",
                           module="clients", record_type="client", record_id=pid)
                    con.commit()
                h.redirect(f"/clients/{pid}?msg=تم الحفظ"); return
            if pid and len(parts) == 3 and parts[2] == "followups":
                due_d = g("due_date", today())
                note_txt = g("note")
                ass_s = g("assigned_to")
                ass_id = int(ass_s) if ass_s.isdigit() else u["id"]
                if note_txt:
                    con.execute("INSERT INTO client_followups(client_id,assigned_to,due_date,note,status,created_by,created_at) VALUES(?,?,?,?,'pending',?,?)",
                                (pid, ass_id, due_d, note_txt, u["username"], now_sec()))
                    db.notify(con, "info", f"متابعة عميل #{pid}", f"{due_d}: {note_txt}", f"/clients/{pid}",
                              audience="user", target_user_id=ass_id, entity_type="client", entity_id=pid)
                    con.commit()
                h.redirect(f"/clients/{pid}?msg=تمت جدولة المتابعة"); return
            if len(parts) > 1 and parts[1] == "bulk-delete":
                if not h.gate(u, "clients_manage"): return
                d_cnt, f_cnt = _bulk_soft_delete(con, u, "clients", "client", "name", f.get("ids", []), "clients")
                con.commit()
                h.redirect(f"/clients?msg={urllib.parse.quote(f'تم نقل {d_cnt} عميل إلى سلة المحذوفات' + (f' (فشل {f_cnt})' if f_cnt else ''))}"); return
            if pid and len(parts) == 5 and parts[2] == "notes" and parts[3].isdigit() and parts[4] == "delete":
                nid_c = int(parts[3])
                nrow = con.execute("SELECT * FROM client_notes WHERE id=? AND client_id=?", (nid_c, pid)).fetchone()
                if nrow and (db.can(u, "clients_manage") or nrow["author_id"] == u["id"]):
                    con.execute("DELETE FROM client_notes WHERE id=?", (nid_c,))
                    db.log(con, u["username"], "حذف ملاحظة عميل", nrow["note"][:60], link=f"/clients/{pid}", module="clients", record_type="client", record_id=pid)
                    con.commit()
                    h.redirect(f"/clients/{pid}?msg=تم حذف الملاحظة"); return
                h.redirect(f"/clients/{pid}?err=غير مسموح بحذف الملاحظة"); return
            if pid and len(parts) == 5 and parts[2] == "followups" and parts[3].isdigit() and parts[4] == "delete":
                fid_c = int(parts[3])
                frow = con.execute("SELECT * FROM client_followups WHERE id=? AND client_id=?", (fid_c, pid)).fetchone()
                if frow and (db.can(u, "clients_manage") or frow["created_by"] == u["username"]):
                    con.execute("DELETE FROM client_followups WHERE id=?", (fid_c,))
                    db.log(con, u["username"], "حذف متابعة عميل", frow["note"][:60], link=f"/clients/{pid}", module="clients", record_type="client", record_id=pid)
                    con.commit()
                    h.redirect(f"/clients/{pid}?msg=تم حذف المتابعة"); return
                h.redirect(f"/clients/{pid}?err=غير مسموح بحذف المتابعة"); return
            if pid and len(parts) == 5 and parts[2] == "documents" and parts[3].isdigit() and parts[4] == "delete":
                did_c = int(parts[3])
                drow = con.execute("SELECT * FROM client_documents WHERE id=? AND client_id=?", (did_c, pid)).fetchone()
                if drow and (db.can(u, "clients_manage") or drow["uploaded_by"] == u["username"]):
                    fpath = os.path.join(db.DOCS_UPLOAD_DIR, os.path.basename(drow["stored_name"]))
                    con.execute("DELETE FROM client_documents WHERE id=?", (did_c,))
                    db.log(con, u["username"], "حذف مستند عميل", drow["file_name"], link=f"/clients/{pid}", module="clients", record_type="client", record_id=pid)
                    con.commit()
                    try:
                        if os.path.isfile(fpath):
                            os.remove(fpath)
                    except OSError:
                        pass
                    h.redirect(f"/clients/{pid}?msg=تم حذف المستند"); return
                h.redirect(f"/clients/{pid}?err=غير مسموح بحذف المستند"); return
            if pid and len(parts) > 2 and parts[2] == "delete":
                if not h.gate(u, "clients_manage"): return
                row = con.execute("SELECT * FROM clients WHERE id=?", (pid,)).fetchone()
                con.execute("UPDATE clients SET active=0, deleted_at=?, deleted_by=? WHERE id=?", (now_sec(), u["username"], pid))
                if row:
                    rec_svc.record_op(con, u, "delete", "client", pid, row["name"], prev_vals={"name": row["name"], "phone": row["phone"], "active": 1}, new_vals={"active": 0})
                db.log(con, u["username"], "حذف عميل", row["name"] if row else str(pid), link="/clients",
                       module="clients", record_type="client", record_id=pid, old_values={"name": row["name"]} if row else {}, new_values={"active": 0})
                con.commit(); h.redirect("/clients?msg=تم حذف العميل"); return
            name = g("name")
            if not name:
                h.send_html(core.client_form(u, error="الاسم مطلوب")); return
            vals = (name, g("phone"), g("phone2"), g("address"), g("type", "retail"), g("notes"), g("email"))
            new_snap = {"name": name, "phone": vals[1], "phone2": vals[2], "address": vals[3], "type": vals[4], "notes": vals[5], "email": vals[6]}
            if pid:
                old_c = con.execute("SELECT * FROM clients WHERE id=?", (pid,)).fetchone()
                old_snap = {"name": old_c["name"], "phone": old_c["phone"], "phone2": old_c["phone2"], "address": old_c["address"], "type": old_c["type"], "notes": old_c["notes"], "email": old_c["email"] if "email" in old_c.keys() else ""} if old_c else {}
                con.execute("UPDATE clients SET name=?,phone=?,phone2=?,address=?,type=?,notes=?,email=? WHERE id=?", vals + (pid,))
                rec_svc.record_op(con, u, "update", "client", pid, name, prev_vals=old_snap, new_vals=new_snap)
                db.log(con, u["username"], "تعديل عميل", name, link=f"/clients/{pid}", entity_type="client", entity_id=pid,
                       module="clients", record_type="client", record_id=pid, old_values=old_snap, new_values=new_snap)
            else:
                cur = con.execute("INSERT INTO clients(name,phone,phone2,address,type,notes,email,created_at) VALUES(?,?,?,?,?,?,?,?)", vals + (now(),))
                cid_new = cur.lastrowid
                rec_svc.record_op(con, u, "create", "client", cid_new, name, prev_vals={}, new_vals=new_snap)
                db.log(con, u["username"], "إضافة عميل", name, link=f"/clients/{cid_new}", entity_type="client", entity_id=cid_new,
                       module="clients", record_type="client", record_id=cid_new, new_values=new_snap)
            con.commit(); h.redirect("/clients?msg=تم الحفظ"); return

        if r == "suppliers":
            if not h.gate(u, "suppliers"): return
            if len(parts) > 1 and parts[1] == "bulk-delete":
                d_cnt, f_cnt = _bulk_soft_delete(con, u, "suppliers", "supplier", "name", f.get("ids", []), "suppliers")
                con.commit()
                h.redirect(f"/suppliers?msg={urllib.parse.quote(f'تم نقل {d_cnt} مورد إلى سلة المحذوفات' + (f' (فشل {f_cnt})' if f_cnt else ''))}"); return
            if pid and len(parts) > 2 and parts[2] == "delete":
                row = con.execute("SELECT * FROM suppliers WHERE id=?", (pid,)).fetchone()
                con.execute("UPDATE suppliers SET active=0, deleted_at=?, deleted_by=? WHERE id=?", (now_sec(), u["username"], pid))
                if row:
                    rec_svc.record_op(con, u, "delete", "supplier", pid, row["name"], prev_vals={"name": row["name"], "phone": row["phone"], "active": 1}, new_vals={"active": 0})
                db.log(con, u["username"], "حذف مورد", row["name"] if row else str(pid), link="/suppliers",
                       module="suppliers", record_type="supplier", record_id=pid, old_values={"name": row["name"]} if row else {}, new_values={"active": 0})
                con.commit(); h.redirect("/suppliers?msg=تم حذف المورد"); return
            name = g("name")
            if not name:
                h.send_html(core.supplier_form(u, error="الاسم مطلوب")); return
            vals = (name, g("phone"), g("phone2"), g("address"), g("company"), g("notes"))
            new_ssnap = {"name": name, "phone": vals[1], "phone2": vals[2], "address": vals[3], "company": vals[4], "notes": vals[5]}
            if pid:
                old_s = con.execute("SELECT * FROM suppliers WHERE id=?", (pid,)).fetchone()
                old_ssnap = {"name": old_s["name"], "phone": old_s["phone"], "phone2": old_s["phone2"], "address": old_s["address"], "company": old_s["company"], "notes": old_s["notes"]} if old_s else {}
                con.execute("UPDATE suppliers SET name=?,phone=?,phone2=?,address=?,company=?,notes=? WHERE id=?", vals + (pid,))
                rec_svc.record_op(con, u, "update", "supplier", pid, name, prev_vals=old_ssnap, new_vals=new_ssnap)
                db.log(con, u["username"], "تعديل مورد", name, link=f"/suppliers/{pid}", entity_type="supplier", entity_id=pid,
                       module="suppliers", record_type="supplier", record_id=pid,
                       old_values=old_ssnap, new_values=new_ssnap)
            else:
                cur = con.execute("INSERT INTO suppliers(name,phone,phone2,address,company,notes,created_at) VALUES(?,?,?,?,?,?,?)", vals + (now(),))
                sid_new = cur.lastrowid
                rec_svc.record_op(con, u, "create", "supplier", sid_new, name, prev_vals={}, new_vals=new_ssnap)
                db.log(con, u["username"], "إضافة مورد", name, link=f"/suppliers/{sid_new}", entity_type="supplier", entity_id=sid_new,
                       module="suppliers", record_type="supplier", record_id=sid_new, new_values={"name": name, "phone": vals[1]})
            con.commit(); h.redirect("/suppliers?msg=تم الحفظ"); return

        if r == "invoices" and ((len(parts) > 1 and parts[1] == "new") or (pid and len(parts) > 2 and parts[2] == "edit")):
            edit_id = pid if (pid and len(parts) > 2 and parts[2] == "edit") else None
            if not h.gate(u, "invoices"): return
            if edit_id and not h.gate(u, "invoice_manage"): return
            old_check = None
            if edit_id:
                old_check = con.execute("SELECT * FROM invoices WHERE id=?", (edit_id,)).fetchone()
                if not old_check or db.invoice_is_locked(old_check):
                    h.redirect(f"/invoices/{edit_id}?err=هذه الفاتورة محمية (معتمدة أو مدفوعة بالكامل) ولا يمكن تعديلها صامتاً."); return
            kind = old_check["kind"] if old_check else g("kind", "sale")
            party_id = int(g("party_id", "0") or 0)
            if not party_id:
                h.send_html(docs.invoice_form(con, u, kind, error="اختر العميل/المورد", edit_id=edit_id)); return
            ptab = "clients" if kind == "sale" else "suppliers"
            party_row = con.execute(f"SELECT * FROM {ptab} WHERE id=? AND active=1", (party_id,)).fetchone()
            if not party_row:
                h.send_html(docs.invoice_form(con, u, kind, error="العميل/المورد غير موجود", edit_id=edit_id)); return
            prod_ids = f.get("product_id", [])
            qtys = f.get("qty", [])
            prices = f.get("price", [])
            units = f.get("unit", [])
            factors = f.get("factor", [])
            expiries = f.get("expiry_date", [])
            can_price_edit = db.can(u, "invoice_price_edit")
            old_prices_by_pid = {}
            if edit_id:
                for oit in con.execute("SELECT product_id, price FROM invoice_items WHERE invoice_id=?", (edit_id,)).fetchall():
                    if oit["product_id"]:
                        old_prices_by_pid[oit["product_id"]] = float(oit["price"] or 0)
            items = []
            for i in range(len(prod_ids)):
                if not prod_ids[i]:
                    continue
                q = fnum(qtys[i] if i < len(qtys) else 0)
                pr = max(fnum(prices[i] if i < len(prices) else 0), 0.0)
                un = (units[i] if i < len(units) else "").strip()
                fa = fnum(factors[i] if i < len(factors) else 1) or 1
                ex = (expiries[i] if i < len(expiries) else "").strip()
                if q <= 0:
                    continue
                p = con.execute("SELECT * FROM products WHERE id=?", (int(prod_ids[i]),)).fetchone()
                if not p:
                    continue
                if not can_price_edit:
                    if edit_id and p["id"] in old_prices_by_pid:
                        pr = old_prices_by_pid[p["id"]]
                    elif kind == "sale":
                        is_w = (party_row["type"] == "wholesale")
                        use_u2 = bool(p["unit2"] and un == p["unit2"])
                        pr = float((p["unit2_price_wholesale"] or p["unit2_price"] or p["price_wholesale"]) if (is_w and use_u2)
                                   else (p["unit2_price"] or p["price_retail"]) if use_u2
                                   else (p["price_wholesale"] if is_w else p["price_retail"]) or 0)
                    else:
                        pr = float(p["cost"] or 0) * fa
                items.append((p, q, pr, un, fa, ex))
            if not items:
                h.send_html(docs.invoice_form(con, u, kind, party_id, "أضف صنف واحد على الأقل بكمية صحيحة", edit_id=edit_id)); return
            if kind == "sale":
                restored = {}
                if edit_id:
                    for it0 in con.execute("SELECT product_id,qty,factor FROM invoice_items WHERE invoice_id=?", (edit_id,)).fetchall():
                        if it0["product_id"]:
                            restored[it0["product_id"]] = restored.get(it0["product_id"], 0) + it0["qty"] * (it0["factor"] or 1)
                need = {}
                for p, q, pr, un, fa, ex in items:
                    need[p["id"]] = need.get(p["id"], 0) + q * fa
                for p, q, pr, un, fa, ex in items:
                    avail = (p["stock"] or 0) + restored.get(p["id"], 0)
                    if need[p["id"]] > avail:
                        err = f"الكمية خلصت من «{p['name']}» - مفيش مخزون متاح" if avail <= 0 else f"الكمية المتاحة من «{p['name']}» مش كفاية - المتاح: {avail:g} {p['unit']}"
                        if g("src") == "pos":
                            h.send_html(pos.pos_page(con, u, err)); return
                        h.send_html(docs.invoice_form(con, u, kind, party_id, err, edit_id=edit_id)); return
            else:
                # Purchase invoice edit safety: ensure we don't drop below already-sold batch quantities
                if edit_id:
                    new_base_by_prod = {}
                    for p, q, pr, un, fa, ex in items:
                        new_base_by_prod[p["id"]] = new_base_by_prod.get(p["id"], 0) + q * fa
                    for b in con.execute("SELECT product_id, qty_in, qty_remaining FROM batches WHERE purchase_invoice_id=?", (edit_id,)).fetchall():
                        sold_from_batch = max((b["qty_in"] or 0) - (b["qty_remaining"] or 0), 0)
                        if sold_from_batch > new_base_by_prod.get(b["product_id"], 0) + 0.0001:
                            h.send_html(docs.invoice_form(con, u, kind, party_id, "لا يمكن تقليل كمية صنف تم بيع جزء من تشغيلته بالفعل", edit_id=edit_id)); return

            # Backend-validated subtotal, discount, tax, and total
            subtotal = round(sum(q * pr for _, q, pr, un, fa, ex in items), 2)
            discount = max(fnum(g("discount")), 0.0)
            tax_rate = min(max(fnum(g("tax_rate")), 0.0), 100.0)
            after_disc = max(subtotal - discount, 0.0)
            tax_amount = round(after_disc * (tax_rate / 100.0), 2)
            total = max(round(after_disc + tax_amount, 2), 0.0)
            inv_status = g("status", "posted")
            if inv_status not in ("posted", "draft", "finalized"):
                inv_status = "posted"
            locked_flag = 1 if inv_status == "finalized" else 0

            if edit_id:
                old_v = old_check
                pay_agg = con.execute("SELECT COALESCE(SUM(amount),0) s, COUNT(*) c FROM payments WHERE invoice_id=?", (edit_id,)).fetchone()
                existing_paid = float(pay_agg["s"] or 0) if pay_agg["c"] > 0 else float(old_v["paid"] or 0)
                if pay_agg["c"] > 0 and party_id != old_v["party_id"]:
                    h.send_html(docs.invoice_form(con, u, kind, old_v["party_id"], "لا يمكن تغيير العميل/المورد لفاتورة مرتبطة بدفعات مالية مسجلة", edit_id=edit_id)); return
                if total < existing_paid - 0.001:
                    h.send_html(docs.invoice_form(con, u, kind, party_id, f"صافي الفاتورة ({money(total)}) لا يمكن أن يكون أقل من المدفوع مسبقاً ({money(existing_paid)})", edit_id=edit_id)); return
                extra_paid = min(max(fnum(g("extra_paid")), 0.0), max(round(total - existing_paid, 2), 0.0))
                paid = round(existing_paid + extra_paid, 2)
                pay_to_insert = extra_paid

                old_items_rows = con.execute("SELECT * FROM invoice_items WHERE invoice_id=?", (edit_id,)).fetchall()
                old_party_row = con.execute(f"SELECT name FROM {ptab} WHERE id=?", (old_v["party_id"],)).fetchone()
                old_inv_snap = {
                    "invoice_number": edit_id,
                    "party": old_party_row["name"] if old_party_row else str(old_v["party_id"]),
                    "date": old_v["date"],
                    "discount": old_v["discount"],
                    "tax_rate": old_v["tax_rate"] if "tax_rate" in old_v.keys() else 0,
                    "total": old_v["total"],
                    "paid": old_v["paid"],
                    "notes": old_v["notes"] or "",
                    "items": [{"name": it["name"], "qty": num(it["qty"]), "unit": it["unit"], "price": num(it["price"]), "total": round((it["qty"] or 0) * (it["price"] or 0), 2)} for it in old_items_rows],
                }

                for it in old_items_rows:
                    if it["product_id"]:
                        bq = it["qty"] * (it["factor"] or 1)
                        if old_v["kind"] == "sale":
                            con.execute("UPDATE products SET stock=stock+? WHERE id=?", (bq, it["product_id"]))
                            con.execute("INSERT INTO batches(product_id,purchase_invoice_id,qty_in,qty_remaining,cost,expiry_date,date,created_at) VALUES(?,?,?,?,?,?,?,?)",
                                (it["product_id"], None, bq, bq, it["cost"] / (it["factor"] or 1), it["expiry_date"] or "", today(), now()))
                        else:
                            con.execute("UPDATE products SET stock=stock-? WHERE id=?", (bq, it["product_id"]))
                            con.execute("DELETE FROM batches WHERE purchase_invoice_id=? AND product_id=?", (edit_id, it["product_id"]))
                con.execute("DELETE FROM invoice_items WHERE invoice_id=?", (edit_id,))
                # Preserve existing payments history! Do NOT delete payments rows.
                con.execute("""UPDATE invoices SET party_id=?, date=?, subtotal=?, discount=?, tax_rate=?, tax_amount=?, total=?, paid=?, notes=?, status=?, locked=?, updated_at=?, updated_by=? WHERE id=?""",
                    (party_id, g("date", today()), subtotal, discount, tax_rate, tax_amount, total, paid, g("notes"), inv_status, locked_flag, now_sec(), u["username"], edit_id))
                vid = edit_id
                audit_changes = {
                    "قبل": f"{money(old_v['total'])} ({len(old_items_rows)} صنف)",
                    "بعد": f"{money(total)} ({len(items)} صنف)",
                }
                if float(old_v["discount"] or 0) != discount:
                    audit_changes["الخصم"] = f"{money(old_v['discount'])} → {money(discount)}"
                if float(old_v["tax_rate"] or 0) != tax_rate:
                    audit_changes["الضريبة %"] = f"{num(old_v['tax_rate'])} → {num(tax_rate)}"
                if extra_paid > 0:
                    audit_changes["دفعة إضافية"] = money(extra_paid)
                db.log_invoice_audit(con, vid, u["username"], "تعديل الفاتورة", g("edit_reason"), audit_changes)
            else:
                old_inv_snap = None
                paid = min(max(fnum(g("paid")), 0.0), total) if g("paid") != "" else 0.0
                pay_to_insert = paid
                cur = con.execute("""INSERT INTO invoices(kind,party_id,date,subtotal,discount,tax_rate,tax_amount,total,paid,notes,status,locked,created_by,created_at)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (kind, party_id, g("date", today()), subtotal, discount, tax_rate, tax_amount, total, paid, g("notes"), inv_status, locked_flag, u["username"], now()))
                vid = cur.lastrowid
                db.log_invoice_audit(con, vid, u["username"], "إنشاء الفاتورة", "", {"الإجمالي": money(total), "الأصناف": len(items)})

            pay_method = g("method", "كاش")
            if pay_to_insert > 0:
                con.execute("INSERT INTO payments(direction,party_kind,party_id,invoice_id,amount,date,method,notes,created_at) VALUES(?,?,?,?,?,?,?,?,?)",
                    ("collect" if kind == "sale" else "pay", "client" if kind == "sale" else "supplier", party_id, vid, pay_to_insert, g("date", today()), pay_method, f"دفعة من الفاتورة #{vid}", now()))
            items_snap = []
            for p, q, pr, un, fa, ex in items:
                base_q = q * fa
                line_cost = p["cost"] * base_q
                if kind == "sale":
                    line_cost = db.fefo_deduct(con, p["id"], base_q)
                    con.execute("UPDATE products SET stock=stock-? WHERE id=?", (base_q, p["id"]))
                    ns = con.execute("SELECT stock,min_stock FROM products WHERE id=?", (p["id"],)).fetchone()
                    if ns and ns["min_stock"] and ns["stock"] <= ns["min_stock"]:
                        if ns["stock"] <= 0:
                            db.notify(con, "stock", f"المنتج «{p['name']}» خلص من المخزون", "الكمية وصلت صفر - محتاج توريد", f"/products/{p['id']}", "all", entity_type="product", entity_id=p["id"])
                        else:
                            db.notify(con, "stock", f"المنتج «{p['name']}» قرب يخلص", f"المتبقي: {ns['stock']:g} {p['unit']} (حد التنبيه: {ns['min_stock']:g})", f"/products/{p['id']}", "all", entity_type="product", entity_id=p["id"])
                else:
                    con.execute("UPDATE products SET stock=stock+?, cost=? WHERE id=?", (base_q, pr / fa if fa else pr, p["id"]))
                    con.execute("INSERT INTO batches(product_id,purchase_invoice_id,qty_in,qty_remaining,cost,expiry_date,date,created_at) VALUES(?,?,?,?,?,?,?,?)",
                        (p["id"], vid, base_q, base_q, pr / fa if fa else pr, ex, g("date", today()), now()))
                    if ex:
                        con.execute("UPDATE products SET expiry_date=MIN(CASE WHEN expiry_date='' THEN ? ELSE expiry_date END, ?) WHERE id=?", (ex, ex, p["id"]))
                unit_cost = (line_cost / q) if q else p["cost"]
                unit_used = un or p["unit"]
                con.execute("INSERT INTO invoice_items(invoice_id,product_id,name,qty,price,cost,unit,factor,expiry_date) VALUES(?,?,?,?,?,?,?,?,?)",
                    (vid, p["id"], p["name"], q, pr, unit_cost, unit_used, fa, ex))
                items_snap.append({"name": p["name"], "qty": num(q), "unit": unit_used, "price": num(pr), "total": round(q * pr, 2)})

            new_inv_snap = {
                "invoice_number": vid,
                "party": party_row["name"],
                "date": g("date", today()),
                "subtotal": subtotal,
                "discount": discount,
                "tax_rate": tax_rate,
                "tax_amount": tax_amount,
                "total": total,
                "paid": paid,
                "remaining": round(max(total - paid, 0), 2),
                "payment_method": pay_method if pay_to_insert > 0 else "—",
                "notes": g("notes"),
                "items": items_snap,
            }
            rec_svc.record_op(
                con, u, ("update" if edit_id else "create"), "invoice", vid,
                f"{'فاتورة بيع' if kind=='sale' else 'فاتورة شراء'} #{vid} — {party_row['name']}",
                prev_vals=old_inv_snap, new_vals=new_inv_snap, requires_approval=True,
            )
            db.log(con, u["username"], ("تعديل فاتورة " if edit_id else "فاتورة ") + ("بيع" if kind == "sale" else "شراء") + f" #{vid}",
                   f"{party_row['name']} · الإجمالي: {money(total)}", link=f"/invoices/{vid}", kind="invoice", entity_type="invoice", entity_id=vid,
                   module="invoices", record_type="invoice", record_id=vid, old_values=old_inv_snap, new_values=new_inv_snap)
            con.commit()
            h.redirect(f"/invoices/{vid}?msg=تم حفظ الفاتورة رقم {vid}"); return

        if r == "invoices" and pid and len(parts) > 2 and parts[2] == "finalize":
            if not h.gate(u, "invoice_manage"): return
            v = con.execute("SELECT * FROM invoices WHERE id=?", (pid,)).fetchone()
            if v and v["status"] != "returned":
                con.execute("UPDATE invoices SET status='finalized', locked=1, updated_at=?, updated_by=? WHERE id=?", (now_sec(), u["username"], pid))
                rec_svc.record_op(con, u, "finalize", "invoice", pid, f"فاتورة #{pid}", prev_vals={"locked": v["locked"]}, new_vals={"locked": 1, "status": "finalized"}, requires_approval=True)
                db.log_invoice_audit(con, pid, u["username"], "اعتماد الفاتورة", "حماية الفاتورة من التعديل المباشر")
                db.log(con, u["username"], f"اعتماد فاتورة #{pid}", "", link=f"/invoices/{pid}", kind="invoice", entity_type="invoice", entity_id=pid,
                       module="invoices", record_type="invoice", record_id=pid, old_values={"locked": v["locked"]}, new_values={"locked": 1, "status": "finalized"})
                con.commit()
            h.redirect(f"/invoices/{pid}?msg=تم الحفظ"); return

        if r == "invoices" and pid and len(parts) > 2 and parts[2] == "reopen":
            if not h.gate(u, "invoice_manage"): return
            reason = g("reason")
            if not reason:
                h.redirect(f"/invoices/{pid}?err=سبب التعديل أو التسوية *"); return
            v = con.execute("SELECT * FROM invoices WHERE id=?", (pid,)).fetchone()
            if v and v["status"] != "returned":
                con.execute("UPDATE invoices SET status='reopened', locked=0, updated_at=?, updated_by=? WHERE id=?", (now_sec(), u["username"], pid))
                db.log_invoice_audit(con, pid, u["username"], "فك حماية الفاتورة للتعديل", reason)
                db.log(con, u["username"], f"فك حماية فاتورة #{pid}", reason, link=f"/invoices/{pid}", kind="invoice", entity_type="invoice", entity_id=pid,
                       module="invoices", record_type="invoice", record_id=pid, old_values={"locked": v["locked"], "status": v["status"]}, new_values={"locked": 0, "status": "reopened", "reason": reason})
                con.commit()
                h.redirect(f"/invoices/{pid}/edit"); return
            h.redirect(f"/invoices/{pid}"); return

        if r == "invoices" and pid and len(parts) > 2 and parts[2] == "adjust":
            if not h.gate(u, "invoice_manage"): return
            adj = fnum(g("adj_amount"))
            reason = g("reason")
            v = con.execute("SELECT * FROM invoices WHERE id=?", (pid,)).fetchone()
            if not v or v["status"] == "returned" or not reason or adj == 0:
                h.redirect(f"/invoices/{pid}?err=أدخل مبلغ تسوية وسبب صحيح"); return
            old_total = float(v["total"] or 0)
            paid_val = float(v["paid"] or 0)
            new_total = max(round(old_total + adj, 2), 0.0)
            if new_total < paid_val - 0.001:
                h.redirect(f"/invoices/{pid}?err=لا يمكن أن يصبح إجمالي الفاتورة أقل من المبلغ المدفوع ({money(paid_val)})"); return
            new_disc = float(v["discount"] or 0)
            if adj < 0:
                new_disc = round(new_disc + abs(adj), 2)
            con.execute("UPDATE invoices SET total=?, discount=?, updated_at=?, updated_by=? WHERE id=?",
                        (new_total, new_disc, now_sec(), u["username"], pid))
            db.log_invoice_audit(con, pid, u["username"], "تسوية / تصحيح فاتورة", reason, {
                "التسوية": money(adj), "الإجمالي قبل": money(old_total), "الإجمالي بعد": money(new_total),
            })
            db.log(con, u["username"], f"تسوية فاتورة #{pid}", f"{reason} ({money(adj)})", link=f"/invoices/{pid}", kind="invoice", entity_type="invoice", entity_id=pid,
                   module="invoices", record_type="invoice", record_id=pid, old_values={"total": old_total}, new_values={"total": new_total, "reason": reason})
            con.commit()
            h.redirect(f"/invoices/{pid}?msg=تم تطبيق التسوية"); return

        if r == "invoices" and pid and len(parts) > 2 and parts[2] == "return":
            if not h.gate(u, "invoice_manage"): return
            v = con.execute("SELECT * FROM invoices WHERE id=?", (pid,)).fetchone()
            if v and v["status"] != "returned":
                for it in con.execute("SELECT * FROM invoice_items WHERE invoice_id=?", (pid,)).fetchall():
                    if it["product_id"]:
                        bq = it["qty"] * (it["factor"] or 1)
                        if v["kind"] == "sale":
                            con.execute("UPDATE products SET stock=stock+? WHERE id=?", (bq, it["product_id"]))
                            con.execute("INSERT INTO batches(product_id,purchase_invoice_id,qty_in,qty_remaining,cost,expiry_date,date,created_at) VALUES(?,?,?,?,?,?,?,?)",
                                (it["product_id"], None, bq, bq, it["cost"] / (it["factor"] or 1), it["expiry_date"] or "", today(), now()))
                        else:
                            con.execute("UPDATE products SET stock=stock-? WHERE id=?", (bq, it["product_id"]))
                            con.execute("UPDATE batches SET qty_remaining=MAX(qty_remaining-?,0) WHERE purchase_invoice_id=? AND product_id=?", (bq, pid, it["product_id"]))
                con.execute("DELETE FROM payments WHERE invoice_id=?", (pid,))
                con.execute("UPDATE invoices SET status='returned', paid=0, locked=1 WHERE id=?", (pid,))
                db.log_invoice_audit(con, pid, u["username"], "مرتجع فاتورة", "عكس المخزون والمدفوعات")
                db.log(con, u["username"], "مرتجع فاتورة", f"#{pid}", link=f"/invoices/{pid}", kind="invoice", entity_type="invoice", entity_id=pid,
                       module="invoices", record_type="invoice", record_id=pid, old_values={"status": v["status"], "paid": v["paid"]}, new_values={"status": "returned", "paid": 0})
                con.commit()
                h.redirect(f"/invoices/{pid}?msg=تم عمل مرتجع للفاتورة وعكس أثرها على المخزون والحسابات"); return
            h.redirect(f"/invoices/{pid}"); return

        if r == "invoices" and pid and len(parts) > 2 and parts[2] == "cancel":
            if not h.gate(u, "invoice_manage"): return
            reason = g("reason")
            if not reason:
                h.redirect(f"/invoices/{pid}?err=سبب الإلغاء مطلوب"); return
            v = con.execute("SELECT * FROM invoices WHERE id=?", (pid,)).fetchone()
            if v and v["status"] not in ("returned", "cancelled"):
                for it in con.execute("SELECT * FROM invoice_items WHERE invoice_id=?", (pid,)).fetchall():
                    if it["product_id"]:
                        bq = it["qty"] * (it["factor"] or 1)
                        if v["kind"] == "sale":
                            con.execute("UPDATE products SET stock=stock+? WHERE id=?", (bq, it["product_id"]))
                            con.execute("INSERT INTO batches(product_id,purchase_invoice_id,qty_in,qty_remaining,cost,expiry_date,date,created_at) VALUES(?,?,?,?,?,?,?,?)",
                                (it["product_id"], None, bq, bq, it["cost"] / (it["factor"] or 1), it["expiry_date"] or "", today(), now()))
                        else:
                            con.execute("UPDATE products SET stock=stock-? WHERE id=?", (bq, it["product_id"]))
                            con.execute("UPDATE batches SET qty_remaining=MAX(qty_remaining-?,0) WHERE purchase_invoice_id=? AND product_id=?", (bq, pid, it["product_id"]))
                con.execute("DELETE FROM payments WHERE invoice_id=?", (pid,))
                con.execute("UPDATE invoices SET status='cancelled', paid=0, locked=1, cancel_reason=?, cancelled_by=?, cancelled_at=?, updated_at=?, updated_by=? WHERE id=?",
                            (reason, u["username"], now_sec(), now_sec(), u["username"], pid))
                db.log_invoice_audit(con, pid, u["username"], "إلغاء الفاتورة (Void)", reason, {"الإجمالي": money(v["total"]), "المدفوع المعكوس": money(v["paid"])})
                db.log(con, u["username"], f"إلغاء فاتورة #{pid}", reason, link=f"/invoices/{pid}", kind="invoice", entity_type="invoice", entity_id=pid,
                       module="invoices", record_type="invoice", record_id=pid, old_values={"status": v["status"], "paid": v["paid"]},
                       new_values={"status": "cancelled", "paid": 0}, reason=reason)
                con.commit()
                h.redirect(f"/invoices/{pid}?msg=تم إلغاء الفاتورة وعكس أثرها على المخزون والحسابات"); return
            h.redirect(f"/invoices/{pid}"); return

        if r == "invoices" and pid and len(parts) > 2 and parts[2] == "delete":
            if not h.gate(u, "invoice_manage"): return
            v = con.execute("SELECT * FROM invoices WHERE id=?", (pid,)).fetchone()
            if v:
                pay_cnt = con.execute("SELECT COUNT(*) c FROM payments WHERE invoice_id=?", (pid,)).fetchone()["c"]
                if pay_cnt > 0 or float(v["paid"] or 0) > 0.001 or db.invoice_is_locked(v):
                    h.redirect(f"/invoices/{pid}?err=لا يمكن حذف فاتورة مرتبطة بمدفوعات أو معتمدة نهائياً؛ استخدم «إلغاء الفاتورة» أو «مرتجع» للحفاظ على سلامة الحسابات."); return
                if v["status"] not in ("returned", "cancelled"):
                    for it in con.execute("SELECT * FROM invoice_items WHERE invoice_id=?", (pid,)).fetchall():
                        if it["product_id"]:
                            bq = it["qty"] * (it["factor"] or 1)
                            if v["kind"] == "sale":
                                con.execute("UPDATE products SET stock=stock+? WHERE id=?", (bq, it["product_id"]))
                            else:
                                con.execute("UPDATE products SET stock=stock-? WHERE id=?", (bq, it["product_id"]))
                                con.execute("UPDATE batches SET qty_remaining=MAX(qty_remaining-?,0) WHERE purchase_invoice_id=? AND product_id=?", (bq, pid, it["product_id"]))
                con.execute("DELETE FROM invoice_items WHERE invoice_id=?", (pid,))
                con.execute("DELETE FROM invoice_audit_logs WHERE invoice_id=?", (pid,))
                con.execute("DELETE FROM invoices WHERE id=?", (pid,))
                db.log(con, u["username"], "حذف فاتورة", f"#{pid}", link="/invoices", kind="invoice",
                       module="invoices", record_type="invoice", record_id=pid, old_values={"total": v["total"], "kind": v["kind"]},
                       reason=g("reason", "حذف فاتورة مسودة غير مدفوعة"))
                con.commit()
            h.redirect("/invoices?msg=تم حذف الفاتورة وعكس أثرها على المخزون"); return

        if r == "debts" and pid and len(parts) == 5 and parts[2] == "reminders" and parts[3].isdigit() and parts[4] == "delete":
            if u.get("role") != "admin":
                h.redirect(f"/debts/{pid}?err=غير مسموح"); return
            rid_d = int(parts[3])
            dr = con.execute("SELECT * FROM debt_reminders WHERE id=? AND client_id=?", (rid_d, pid)).fetchone()
            if dr:
                con.execute("DELETE FROM debt_reminders WHERE id=?", (rid_d,))
                db.log(con, u["username"], "حذف سجل تذكير دين", f"عميل #{pid} · تذكير #{rid_d}", link=f"/debts/{pid}",
                       module="payments", record_type="client", record_id=pid)
                con.commit()
            h.redirect(f"/debts/{pid}?msg=تم حذف سجل التذكير"); return

        if r == "debts" and pid and len(parts) > 2 and parts[2] == "remind":
            if not h.gate(u, "payments"): return
            c = con.execute("SELECT * FROM clients WHERE id=? AND active=1", (pid,)).fetchone()
            if not c:
                h.redirect("/debts"); return
            bal = db.client_balance(con, pid)
            amt = fnum(g("amount"), bal)
            tpl = g("template", core.DEBT_TEMPLATE_AR)
            channel = g("channel", "whatsapp")
            force_resend = g("force_resend") == "1"
            if not force_resend and db.recent_reminder(con, pid, hours=12):
                h.redirect(f"/debts/{pid}?err=تم تسجيل تذكير خلال آخر 12 ساعة لهذا العميل. أعد المحاولة لاحقاً أو أكّد الإرسال مرة أخرى."); return
            msg_txt = tpl.replace("{name}", c["name"]).replace("{amount}", money(amt))
            ok, status_msg, wa_url = db.send_debt_reminder(con, c, amt, msg_txt, channel, u["username"])
            db.log(con, u["username"], "إرسال تذكير دين", f"{c['name']} - {money(amt)} ({channel})",
                   link=f"/debts/{pid}", module="debts", record_type="client", record_id=pid,
                   new_values={"channel": channel, "amount": amt, "status": "ok" if ok else "failed"})
            con.commit()
            if ok:
                extra = f"&wa={urllib.parse.quote(wa_url, safe='')}" if wa_url else ""
                h.redirect(f"/debts/{pid}?msg={urllib.parse.quote(status_msg)}{extra}")
            else:
                h.redirect(f"/debts/{pid}?err={urllib.parse.quote(status_msg)}")
            return

        if r == "payments" and len(parts) > 1 and parts[1] == "new":
            if not h.gate(u, "payments"): return
            direction = g("direction", "collect")
            party_kind = g("party_kind", "client")
            amount = fnum(g("amount"))
            party_id = int(g("party_id", "0") or 0)
            if amount <= 0 or not party_id:
                h.send_html(docs.payment_form(con, u, direction, party_kind, party_id, error="أدخل مبلغ صحيح واختر الاسم")); return
            inv = g("invoice_id")
            inv_id = int(inv) if inv.isdigit() else None
            ptab_p = "clients" if party_kind == "client" else "suppliers"
            prow_p = con.execute(f"SELECT name FROM {ptab_p} WHERE id=?", (party_id,)).fetchone()
            pname_p = prow_p["name"] if prow_p else str(party_id)
            cur_p = con.execute("INSERT INTO payments(direction,party_kind,party_id,invoice_id,amount,date,method,notes,created_at) VALUES(?,?,?,?,?,?,?,?,?)",
                (direction, party_kind, party_id, inv_id, amount, g("date", today()), g("method", "كاش"), g("notes"), now()))
            pay_id = cur_p.lastrowid
            if inv_id:
                con.execute("UPDATE invoices SET paid = MIN(paid + ?, total) WHERE id=?", (amount, inv_id))
                db.log_invoice_audit(con, inv_id, u["username"], "تسجيل دفعة", g("notes"), {"المبلغ": money(amount), "الطريقة": g("method", "كاش")})
            p_snap = {"amount": amount, "method": g("method", "كاش"), "date": g("date", today()), "invoice_id": inv_id, "party": pname_p}
            rec_svc.record_op(con, u, "create", "payment", pay_id, f"{'تحصيل' if direction=='collect' else 'دفع'} #{pay_id} — {pname_p}", new_vals=p_snap, requires_approval=True)
            db.log(con, u["username"], "تحصيل" if direction == "collect" else "دفع", f"{pname_p} · {money(amount)}",
                   link=f"/payments/{pay_id}", kind="payment", entity_type="payment", entity_id=pay_id,
                   module="payments", record_type="payment", record_id=pay_id,
                   new_values=p_snap)
            con.commit(); h.redirect(f"/payments/{pay_id}?msg=تم الحفظ"); return

        if r == "payments" and pid and len(parts) > 2 and parts[2] == "delete":
            if not h.gate(u, "payments"): return
            p = con.execute("SELECT * FROM payments WHERE id=?", (pid,)).fetchone()
            if p and not (p["is_reversal"] if "is_reversal" in p.keys() else 0) and float(p["amount"] or 0) > 0:
                already_rev = con.execute("SELECT id FROM payments WHERE reversed_payment_id=?", (pid,)).fetchone()
                if not already_rev:
                    con.execute(
                        """INSERT INTO payments(direction,party_kind,party_id,invoice_id,amount,date,method,notes,created_at,is_reversal,reversed_payment_id,reversed_by)
                           VALUES(?,?,?,?,?,?,?,?,?,1,?,?)""",
                        (p["direction"], p["party_kind"], p["party_id"], p["invoice_id"],
                         -float(p["amount"] or 0), today(), p["method"],
                         f"قيد عكسي لإلغاء حركة مالية #{pid}", now(), pid, u["username"]),
                    )
                    if p["invoice_id"]:
                        con.execute("UPDATE invoices SET paid = MAX(paid - ?, 0) WHERE id=?", (p["amount"], p["invoice_id"]))
                        db.log_invoice_audit(con, p["invoice_id"], u["username"], "عكس دفعة", f"قيد عكسي للحركة #{pid}", {"المبلغ": money(-float(p["amount"] or 0))})
                    rec_svc.record_op(con, u, "reverse", "payment", pid, f"حركة مالية #{pid}", prev_vals={"amount": p["amount"]}, new_vals={"reversed": True}, reversal_status="non_reversible", requires_approval=True)
                    db.log(con, u["username"], "عكس حركة مالية", f"#{pid}", link="/payments", kind="payment",
                           module="payments", record_type="payment", record_id=pid,
                           old_values={"amount": p["amount"], "method": p["method"], "invoice_id": p["invoice_id"]})
                    con.commit()
            h.redirect("/payments?msg=تم عكس الحركة المالية بقيد محاسبي آمن"); return

        if r == "expenses":
            if not h.gate(u, "expenses"): return
            if len(parts) > 1 and parts[1] == "bulk-delete":
                d_cnt, f_cnt = _bulk_soft_delete(con, u, "expenses", "expense", "category", f.get("ids", []), "expenses")
                con.commit()
                h.redirect(f"/expenses?msg={urllib.parse.quote(f'تم نقل {d_cnt} مصروف إلى سلة المحذوفات' + (f' (فشل {f_cnt})' if f_cnt else ''))}"); return
            if pid and len(parts) > 2 and parts[2] == "delete":
                old_ex = con.execute("SELECT * FROM expenses WHERE id=?", (pid,)).fetchone()
                con.execute("UPDATE expenses SET active=0, deleted_at=?, deleted_by=? WHERE id=?", (now_sec(), u["username"], pid))
                if old_ex:
                    rec_svc.record_op(con, u, "delete", "expense", pid, f"{old_ex['category']} ({money(old_ex['amount'])})",
                                      prev_vals={"amount": old_ex["amount"], "category": old_ex["category"], "active": 1}, new_vals={"active": 0})
                db.log(con, u["username"], "حذف مصروف", f"#{pid}", link="/expenses", module="expenses",
                       record_type="expense", record_id=pid,
                       old_values={"amount": old_ex["amount"], "category": old_ex["category"]} if old_ex else {},
                       new_values={"active": 0})
                con.commit(); h.redirect("/expenses?msg=تم الحذف"); return
            amount = fnum(g("amount"))
            if amount > 0:
                cur_ex = con.execute("INSERT INTO expenses(date,category,amount,notes,created_at) VALUES(?,?,?,?,?)",
                    (g("date", today()), g("category", "عام"), amount, g("notes"), now()))
                ex_id = cur_ex.lastrowid
                ex_snap = {"date": g("date", today()), "category": g("category", "عام"), "amount": amount, "notes": g("notes")}
                rec_svc.record_op(con, u, "create", "expense", ex_id, f"{ex_snap['category']} ({money(amount)})", new_vals=ex_snap)
                db.log(con, u["username"], "مصروف", f"{g('category', 'عام')} · {money(amount)}", link="/expenses",
                       module="expenses", record_type="expense", record_id=ex_id,
                       new_values=ex_snap)
                con.commit()
            h.redirect("/expenses?msg=تم الحفظ"); return

        if r == "employees":
            if pid and len(parts) > 2 and parts[2] == "password" and u.get("role") != "admin":
                h.send_html(layout("غير مسموح", '<div class="msg err"><span>تغيير كلمة المرور مسموح لمدير النظام فقط</span></div>', u), 403); return
            if not h.gate(u, "employees"): return
            if len(parts) > 1 and parts[1] == "new":
                name = g("name")
                if name:
                    lbal = fnum(g("leave_balance", "21")) if g("leave_balance") != "" else 21.0
                    cur_em = con.execute(
                        "INSERT INTO employees(name,phone,role,salary,hired,notes,department,job_role,pin_code,leave_balance) VALUES(?,?,?,?,?,?,?,?,?,?)",
                        (name, g("phone"), g("role"), fnum(g("salary")), g("hired", today()), g("notes"),
                         g("department"), g("job_role", "sales"), g("pin_code"), lbal))
                    eid_new = cur_em.lastrowid
                    db.log(con, u["username"], "إضافة موظف", name, link=f"/employees/{eid_new}",
                           module="employees", record_type="employee", record_id=eid_new,
                           new_values={"name": name, "role": g("role"), "department": g("department"), "job_role": g("job_role", "sales"), "salary": fnum(g("salary"))})
                    con.commit()
                    db.push_event("users_updated")
                h.redirect("/employees?msg=تم الحفظ"); return
            if pid and len(parts) > 2 and parts[2] == "edit":
                old_em = con.execute("SELECT * FROM employees WHERE id=?", (pid,)).fetchone()
                if old_em and g("name"):
                    lbal = fnum(g("leave_balance", str(old_em["leave_balance"] if "leave_balance" in old_em.keys() else 21)))
                    old_esnap = {"name": old_em["name"], "role": old_em["role"], "department": old_em["department"] if "department" in old_em.keys() else "", "phone": old_em["phone"], "salary": old_em["salary"]}
                    new_esnap = {"name": g("name"), "role": g("role"), "department": g("department"), "phone": g("phone"), "salary": fnum(g("salary"))}
                    con.execute("""
                        UPDATE employees SET name=?, phone=?, role=?, salary=?, hired=?, notes=?,
                               department=?, job_role=?, pin_code=?, leave_balance=? WHERE id=?
                    """, (g("name"), g("phone"), g("role"), fnum(g("salary")), g("hired", today()), g("notes"),
                          g("department"), g("job_role", "sales"), g("pin_code"), lbal, pid))
                    rec_svc.record_op(con, u, "update", "employee", pid, g("name"), prev_vals=old_esnap, new_vals=new_esnap)
                    db.log(con, u["username"], "تعديل بيانات موظف", g("name"), link=f"/employees/{pid}",
                           module="employees", record_type="employee", record_id=pid,
                           old_values=old_esnap, new_values=new_esnap)
                    con.commit()
                    db.push_event("users_updated")
                h.redirect(f"/employees/{pid}?msg=تم التعديل"); return
            if pid and len(parts) > 2 and parts[2] == "delete":
                old_em = con.execute("SELECT * FROM employees WHERE id=?", (pid,)).fetchone()
                con.execute("UPDATE employees SET active=0, deleted_at=?, deleted_by=? WHERE id=?", (now_sec(), u["username"], pid))
                if old_em:
                    rec_svc.record_op(con, u, "delete", "employee", pid, old_em["name"], prev_vals={"name": old_em["name"], "active": 1}, new_vals={"active": 0})
                db.log(con, u["username"], "حذف موظف", old_em["name"] if old_em else f"#{pid}", link="/employees",
                       module="employees", record_type="employee", record_id=pid,
                       old_values={"name": old_em["name"], "active": 1} if old_em else {}, new_values={"active": 0})
                con.commit()
                db.push_event("users_updated")
                h.redirect("/employees?msg=تم حذف الموظف"); return
            if pid and len(parts) == 5 and parts[2] == "payments" and parts[3].isdigit() and parts[4] == "delete":
                sp_id = int(parts[3])
                sp = con.execute("SELECT * FROM salary_payments WHERE id=? AND employee_id=?", (sp_id, pid)).fetchone()
                if sp:
                    con.execute("DELETE FROM salary_payments WHERE id=?", (sp_id,))
                    db.log(con, u["username"], "حذف دفعة مرتب", f"موظف #{pid} · {money(sp['amount'])}", link=f"/employees/{pid}",
                           module="employees", record_type="employee", record_id=pid,
                           old_values={"payment_id": sp_id, "amount": sp["amount"], "month": sp["month"]})
                    con.commit()
                h.redirect(f"/employees/{pid}?msg=تم حذف دفعة المرتب"); return
            if pid and len(parts) > 2 and parts[2] == "pay":
                amount = fnum(g("amount"))
                if amount > 0:
                    emp_r = con.execute("SELECT name FROM employees WHERE id=?", (pid,)).fetchone()
                    con.execute("INSERT INTO salary_payments(employee_id,amount,month,date,notes) VALUES(?,?,?,?,?)",
                        (pid, amount, g("month"), g("date", today()), g("notes")))
                    db.log(con, u["username"], "صرف مرتب", f"{emp_r['name'] if emp_r else pid} · {money(amount)}", link=f"/employees/{pid}",
                           module="employees", record_type="employee", record_id=pid,
                           new_values={"amount": amount, "month": g("month"), "date": g("date", today())})
                    con.commit()
                h.redirect(f"/employees/{pid}?msg=تم صرف الدفعة"); return
            if pid and len(parts) > 2 and parts[2] == "password":
                if u.get("role") != "admin":
                    h.send_html(layout("غير مسموح", '<div class="msg err"><span>تغيير كلمة المرور مسموح لمدير النظام فقط</span></div>', u), 403); return
                import security as _sec
                emp_pw = con.execute("SELECT id, name, user_id FROM employees WHERE id=?", (pid,)).fetchone()
                if not emp_pw or not emp_pw["user_id"]:
                    h.redirect(f"/employees/{pid}?err=الموظف غير مربوط بحساب مستخدم"); return
                new_pw = g("new_password")
                conf_pw = g("confirm_password")
                if not new_pw or new_pw != conf_pw:
                    h.redirect(f"/employees/{pid}?err={urllib.parse.quote('كلمة السر الجديدة وتأكيدها غير متطابقين')}"); return
                pw_err = _sec.validate_password_strength(new_pw)
                if pw_err:
                    h.redirect(f"/employees/{pid}?err={urllib.parse.quote(pw_err)}"); return
                t_user = con.execute("SELECT id, username FROM users WHERE id=?", (emp_pw["user_id"],)).fetchone()
                if not t_user:
                    h.redirect(f"/employees/{pid}?err=حساب المستخدم غير موجود"); return
                con.execute("UPDATE users SET pass_hash=?, salt='' WHERE id=?", (db.hash_pw(new_pw), t_user["id"]))
                db.set_setting(con, "pw_changed_" + t_user["username"], "1")
                db.log(con, u["username"], "تغيير كلمة سر موظف", f"{emp_pw['name']} (@{t_user['username']})",
                       link=f"/employees/{pid}", module="auth", category="security", severity="medium",
                       record_type="user", record_id=t_user["id"],
                       old_values={"password": "[تم التغيير بواسطة المدير]"}, new_values={"password": "[محمية]"})
                con.commit()
                h.redirect(f"/employees/{pid}?msg={urllib.parse.quote('تم تحديث كلمة سر حساب الموظف بنجاح')}"); return

        if r == "users" and db.can(u, "users"):
            if pid and len(parts) > 2 and parts[2] == "delete":
                if pid != u["id"]:
                    old_u = con.execute("SELECT username,role FROM users WHERE id=? AND COALESCE(active,1)=1", (pid,)).fetchone()
                    if old_u:
                        con.execute(
                            "UPDATE users SET active=0, deleted_at=?, deleted_by=?, deletion_reason=? WHERE id=?",
                            (now_sec(), u["username"], g("reason") or "حذف مستخدم", pid),
                        )
                        db.delete_user_sessions(con, pid)
                        for k in [k for k, v in list(sessions.items()) if v and v.get("id") == pid]:
                            sessions.pop(k, None)
                        rec_svc.record_op(
                            con, u, "delete", "user", pid, old_u["username"],
                            prev_vals={"username": old_u["username"], "role": old_u["role"], "active": 1},
                            new_vals={"active": 0}, reason=g("reason"),
                        )
                        db.log(con, u["username"], "حذف مستخدم", old_u["username"], link="/trash",
                               module="users", record_type="user", record_id=pid,
                               old_values={"username": old_u["username"], "role": old_u["role"]}, new_values={"active": 0})
                        con.commit()
                        db.push_event("users_updated")
                h.redirect("/users?msg=تم نقل المستخدم إلى سلة المحذوفات"); return
            if pid and len(parts) > 2 and parts[2] == "edit":
                row = con.execute("SELECT * FROM users WHERE id=?", (pid,)).fetchone()
                if row:
                    role = g("role", row["role"])
                    perms = f.get("perms", [])
                    newpw = g("password")
                    if newpw:
                        if u.get("role") != "admin":
                            h.send_html("forbidden", 403); return
                        salt = secrets.token_hex(8)
                        con.execute("UPDATE users SET role=?,perms=?,pass_hash=?,salt=? WHERE id=?",
                            (role, db.json.dumps(perms, ensure_ascii=False), db.hash_pw(newpw, salt), salt, pid))
                    else:
                        con.execute("UPDATE users SET role=?,perms=? WHERE id=?",
                            (role, db.json.dumps(perms, ensure_ascii=False), pid))
                    con.execute("UPDATE employees SET user_id=NULL WHERE user_id=?", (pid,))
                    emp_id = g("employee_id")
                    if emp_id.isdigit():
                        con.execute("UPDATE employees SET user_id=? WHERE id=?", (pid, int(emp_id)))
                    db.log(con, u["username"], "تعديل صلاحيات مستخدم", row["username"], link="/users",
                           module="users", record_type="user", record_id=pid,
                           old_values={"role": row["role"], "perms": row["perms"]},
                           new_values={"role": role, "perms": perms})
                    con.commit()
                    for k in [k for k, v in list(sessions.items()) if v and v.get("id") == pid]:
                        sessions.pop(k, None)
                    db.push_event("users_updated")
                h.redirect("/users?msg=تم حفظ الصلاحيات"); return
            username, password = g("username"), g("password")
            if username and password:
                if con.execute("SELECT id FROM users WHERE username=?", (username,)).fetchone():
                    h.redirect("/users?msg=اسم المستخدم موجود بالفعل"); return
                role = g("role", "employee")
                db.create_user(con, username, password, role, f.get("perms", []))
                con.commit()
                nu = con.execute("SELECT id FROM users WHERE username=?", (username,)).fetchone()
                if nu:
                    for ac in con.execute("SELECT id FROM conversations WHERE COALESCE(is_announcement,0)=1 AND COALESCE(deleted_for_all,0)=0").fetchall():
                        con.execute("INSERT OR IGNORE INTO conversation_participants(conversation_id,user_id,role,joined_at) VALUES(?,?,'member',?)", (ac["id"], nu["id"], now_sec()))
                emp_id = g("employee_id")
                if nu and emp_id.isdigit():
                    con.execute("UPDATE employees SET user_id=? WHERE id=?", (nu["id"], int(emp_id)))
                db.log(con, u["username"], "إضافة مستخدم", username, link="/users",
                       module="users", record_type="user", record_id=nu["id"] if nu else None,
                       new_values={"username": username, "role": role})
                con.commit()
                db.push_event("users_updated")
            h.redirect("/users?msg=تم"); return

        if r == "settings":
            if len(parts) > 1 and parts[1] == "reset":
                if u.get("role") != "admin":
                    h.send_html("forbidden", 403); return
                ok_res, res_out = reset_svc.execute_reset(
                    con, u,
                    mode=g("mode", "selective"),
                    categories=f.get("categories", []),
                    password=g("password"),
                    confirm_phrase=g("confirm_phrase"),
                    current_sid=c_sid,
                )
                if ok_res:
                    h.send_html(preset.reset_page(con, u, msg="تم تنفيذ إعادة تعيين البيانات بنجاح", report=res_out)); return
                h.send_html(preset.reset_page(con, u, err=str(res_out))); return
            if len(parts) > 1 and parts[1] in ("backup", "company", "reminders") and not db.can(u, "settings"):
                h.redirect("/settings"); return
            if len(parts) > 1 and parts[1] == "backup":
                con.close(); backup_db()
                h.redirect("/settings?msg=تم أخذ نسخة احتياطية في فولدر data/backups"); return
            if len(parts) > 1 and parts[1] == "company":
                db.set_setting(con, "company_name", g("company_name", "").strip() or "نظام الشركة")
                db.set_setting(con, "company_tag", g("company_tag", "").strip())
                db.set_setting(con, "company_address", g("company_address", "").strip())
                db.set_setting(con, "company_phone", g("company_phone", "").strip())
                db.set_setting(con, "company_email", g("company_email", "").strip())
                db.set_setting(con, "invoice_terms", g("invoice_terms", "").strip())
                con.commit()
                db.log(con, u["username"], "تعديل بيانات الشركة", g("company_name", ""), link="/settings", module="settings")
                con.commit()
                h.redirect("/settings?msg=تم حفظ بيانات الشركة"); return
            if len(parts) > 1 and parts[1] == "reminders":
                db.set_setting(con, "smtp_host", g("smtp_host", "").strip())
                db.set_setting(con, "smtp_port", g("smtp_port", "587").strip() or "587")
                db.set_setting(con, "smtp_user", g("smtp_user", "").strip())
                if g("smtp_pass", "").strip():
                    db.set_setting(con, "smtp_pass", g("smtp_pass", "").strip())
                db.set_setting(con, "smtp_from", g("smtp_from", "").strip())
                db.set_setting(con, "reminder_webhook_url", g("reminder_webhook_url", "").strip())
                con.commit()
                db.log(con, u["username"], "تعديل قنوات التذكير", "", link="/settings", module="settings")
                con.commit()
                h.redirect("/settings?msg=تم الحفظ"); return
            if u.get("role") != "admin":
                db.log(con, u["username"], "محاولة غير مصرح بها لتغيير كلمة السر", "غير مسموح للموظفين بتغيير كلمة المرور",
                       link="/settings", module="auth", category="security", severity="high",
                       status="failed", record_type="user", record_id=u["id"])
                con.commit()
                h.send_html('<div class="msg err">تغيير كلمة المرور مسموح لمدير النظام فقط</div>', 403); return
            cur, new, confirm = g("current"), g("new"), g("confirm")
            if new and new == confirm and check_login(u["username"], cur):
                salt = secrets.token_hex(8)
                con.execute("UPDATE users SET pass_hash=?, salt=? WHERE id=?", (db.hash_pw(new, salt), salt, u["id"]))
                db.set_setting(con, "pw_changed_" + u["username"], "1")
                db.log(con, u["username"], "تغيير كلمة السر", "تم تحديث كلمة سر الحساب", link="/profile",
                       module="auth", category="security", severity="medium", record_type="user", record_id=u["id"],
                       old_values={"password": "[تم التغيير]"}, new_values={"password": "[محمية]"})
                con.commit(); h.redirect("/settings?msg=تم تغيير كلمة السر"); return
            h.redirect("/settings"); return

        if r == "profile":
            if len(parts) > 1 and parts[1] == "update":
                tuid = int(g("target_uid", str(u["id"])) or u["id"])
                is_self_p = (tuid == u["id"])
                can_edit_other = (u.get("role") == "admin") or db.can(u, "users")
                if not is_self_p and not can_edit_other:
                    h.send_html("forbidden", 403); return
                trow = con.execute("SELECT * FROM users WHERE id=?", (tuid,)).fetchone()
                if not trow:
                    h.redirect("/profile?err=المستخدم غير موجود"); return
                tk = trow.keys()
                can_edit_job = (u.get("role") == "admin") or db.can(u, "users") or db.can(u, "employees")
                disp_n = g("display_name").strip() or (trow["display_name"] if "display_name" in tk and trow["display_name"] else trow["username"])
                jt_n = g("job_title").strip() if can_edit_job else ((trow["job_title"] if "job_title" in tk else "") or "")
                dept_n = g("department").strip() if can_edit_job else ((trow["department"] if "department" in tk else "") or "")
                em_n = g("email").strip()
                ph_raw = g("phone").strip()
                ph_n = ph_raw.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789"))
                bio_n = g("bio").strip()
                ret_tab = g("next_tab", "info")
                if ret_tab not in ("info", "team"):
                    ret_tab = "info"
                base_dest = "/profile" if is_self_p else f"/profile/{tuid}"
                import re as _re
                if em_n and (len(em_n) > 120 or not _re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", em_n)):
                    h.redirect(f"{base_dest}?tab={ret_tab}&err={urllib.parse.quote('صيغة البريد الإلكتروني غير صحيحة')}"); return
                if ph_n:
                    digits_only = _re.sub(r"\D", "", ph_n)
                    if not _re.fullmatch(r"\+?[0-9\s\-()]{6,24}", ph_n) or not (6 <= len(digits_only) <= 16):
                        h.redirect(f"{base_dest}?tab={ret_tab}&err={urllib.parse.quote('رقم التليفون غير صالح — أدخل أرقاماً صحيحة (6 إلى 16 رقم)')}"); return
                old_snap = {
                    "display_name": trow["display_name"] if "display_name" in tk else "",
                    "job_title": trow["job_title"] if "job_title" in tk else "",
                    "department": trow["department"] if "department" in tk else "",
                    "email": trow["email"] if "email" in tk else "",
                    "phone": trow["phone"] if "phone" in tk else "",
                }
                new_snap = {"display_name": disp_n, "job_title": jt_n, "department": dept_n, "email": em_n, "phone": ph_n}
                con.execute(
                    "UPDATE users SET display_name=?, job_title=?, department=?, email=?, phone=?, bio=? WHERE id=?",
                    (disp_n, jt_n, dept_n, em_n, ph_n, bio_n, tuid),
                )
                if can_edit_job:
                    con.execute("UPDATE employees SET name=?, role=?, department=?, phone=? WHERE user_id=? AND active=1",
                                (disp_n, jt_n, dept_n, ph_n, tuid))
                else:
                    con.execute("UPDATE employees SET name=?, phone=? WHERE user_id=? AND active=1",
                                (disp_n, ph_n, tuid))
                db.log(con, u["username"], "تحديث الملف الشخصي", disp_n, link=f"/profile{'/' + str(tuid) if not is_self_p else ''}",
                       module="profile", category="security", record_type="user", record_id=tuid,
                       old_values=old_snap, new_values=new_snap)
                con.commit()
                for sk, sv in list(sessions.items()):
                    if sv and sv.get("id") == tuid:
                        sv["display_name"] = disp_n
                        sv["phone"] = ph_n
                        sv["email"] = em_n
                        sv["department"] = dept_n
                        sv["job_title"] = jt_n
                        sv["bio"] = bio_n
                h.redirect(f"{base_dest}?tab={ret_tab}&msg=تم حفظ بيانات الملف الشخصي"); return
            if len(parts) > 1 and parts[1] == "password":
                if u.get("role") != "admin":
                    db.log(con, u["username"], "محاولة غير مصرح بها لتغيير كلمة السر", "تغيير كلمة المرور مسموح لمدير النظام فقط",
                           link="/profile", module="auth", category="security", severity="high",
                           status="failed", record_type="user", record_id=u["id"])
                    con.commit()
                    h.send_html('<div class="msg err">تغيير كلمة المرور مسموح لمدير النظام فقط</div>', 403); return
                import security as _sec
                cur_pw, new_pw, conf_pw = g("current"), g("new"), g("confirm")
                if not new_pw or new_pw != conf_pw:
                    h.redirect(f"/profile?err={urllib.parse.quote('كلمة السر الجديدة وتأكيدها غير متطابقين')}"); return
                pw_err = _sec.validate_password_strength(new_pw)
                if pw_err:
                    h.redirect(f"/profile?err={urllib.parse.quote(pw_err)}"); return
                if not check_login(u["username"], cur_pw):
                    db.log(con, u["username"], "محاولة فاشلة لتغيير كلمة السر", "كلمة السر الحالية غير صحيحة",
                           link="/profile", module="auth", category="security", severity="high",
                           status="failed", record_type="user", record_id=u["id"])
                    con.commit()
                    h.redirect(f"/profile?err={urllib.parse.quote('كلمة السر الحالية غير صحيحة')}"); return
                salt = secrets.token_hex(8)
                con.execute("UPDATE users SET pass_hash=?, salt=? WHERE id=?", (db.hash_pw(new_pw, salt), salt, u["id"]))
                db.set_setting(con, "pw_changed_" + u["username"], "1")
                db.log(con, u["username"], "تغيير كلمة السر", "تم تحديث كلمة سر الحساب من الملف الشخصي",
                       link="/profile", module="auth", category="security", severity="medium",
                       record_type="user", record_id=u["id"],
                       old_values={"password": "[تم التغيير]"}, new_values={"password": "[محمية]"})
                con.commit()
                h.redirect(f"/profile?msg={urllib.parse.quote('تم تغيير كلمة السر بنجاح')}"); return
            if len(parts) > 1 and parts[1] == "notifications-prefs":
                prefs = {f"mute_{k}": True for k in common.NOTIF_CATS if g(f"mute_{k}") == "1"}
                db.notif_prefs_set(con, u["id"], prefs)
                db.log(con, u["username"], "تحديث تفضيلات الإشعارات", "تخصيص كتم الإشعارات من الملف الشخصي",
                       link="/profile?tab=settings", module="profile", record_type="user", record_id=u["id"])
                con.commit()
                h.redirect(f"/profile?tab=settings&msg={urllib.parse.quote('تم حفظ تفضيلات الإشعارات')}"); return
            if len(parts) > 2 and parts[1] == "sessions" and parts[2] == "revoke":
                import hashlib as _hl
                tuid = int(g("target_uid", str(u["id"])) or u["id"])
                if tuid != u["id"] and u.get("role") != "admin":
                    h.send_html("forbidden", 403); return
                tref = g("token_ref")
                srows = con.execute("SELECT token FROM sessions WHERE user_id=?", (tuid,)).fetchall()
                revoked = 0
                for sr in srows:
                    if _hl.sha256(sr["token"].encode("utf-8")).hexdigest()[:16] == tref and sr["token"] != c_sid:
                        con.execute("DELETE FROM sessions WHERE token=?", (sr["token"],))
                        sessions.pop(sr["token"], None)
                        revoked += 1
                if revoked:
                    db.log(con, u["username"], "إنهاء جلسة نشطة", f"مستخدم #{tuid}", link="/profile?tab=security",
                           module="auth", category="security", severity="medium", record_type="user", record_id=tuid)
                    con.commit()
                dest = "/profile?tab=security&msg=تم إنهاء الجلسة" if tuid == u["id"] else f"/profile/{tuid}?tab=security&msg=تم إنهاء الجلسة"
                h.redirect(dest); return
            if len(parts) > 2 and parts[1] == "sessions" and parts[2] == "revoke-others":
                tuid = int(g("target_uid", str(u["id"])) or u["id"])
                if tuid != u["id"] and u.get("role") != "admin":
                    h.send_html("forbidden", 403); return
                keep_tok = c_sid if tuid == u["id"] else ""
                srows = con.execute("SELECT token FROM sessions WHERE user_id=?", (tuid,)).fetchall()
                revoked = 0
                for sr in srows:
                    if sr["token"] != keep_tok:
                        con.execute("DELETE FROM sessions WHERE token=?", (sr["token"],))
                        sessions.pop(sr["token"], None)
                        revoked += 1
                if revoked:
                    db.log(con, u["username"], "إنهاء جميع الجلسات الأخرى", f"مستخدم #{tuid} ({revoked})", link="/profile?tab=security",
                           module="auth", category="security", severity="medium", record_type="user", record_id=tuid)
                    con.commit()
                dest = f"/profile?tab=security&msg={urllib.parse.quote(f'تم إنهاء {revoked} جلسة أخرى')}" if tuid == u["id"] else f"/profile/{tuid}?tab=security&msg={urllib.parse.quote(f'تم إنهاء {revoked} جلسة أخرى')}"
                h.redirect(dest); return

        if r == "activity" and len(parts) == 4 and parts[1] == "alerts" and parts[2].isdigit() and parts[3] == "status":
            if u.get("role") != "admin":
                h.send_html("forbidden", 403); return
            ok_al, msg_al = audit_svc.update_alert_status(con, u, int(parts[2]), g("status", "reviewed"), g("note"))
            if ok_al:
                con.commit()
                h.redirect(f"/activity?msg={urllib.parse.quote(msg_al)}#alerts"); return
            h.redirect(f"/activity?err={urllib.parse.quote(msg_al)}#alerts"); return

        if r == "requests":
            if len(parts) > 1 and parts[1] == "new":
                title_r = g("title")
                if not title_r:
                    h.redirect("/requests?err=العنوان مطلوب"); return
                emp_r = con.execute("SELECT id FROM employees WHERE user_id=? AND active=1", (u["id"],)).fetchone()
                eid_r = emp_r["id"] if emp_r else u.get("employee_id")
                meta_r = {}
                if g("new_phone"):
                    meta_r["new_phone"] = g("new_phone")
                cur_rq = con.execute("""
                    INSERT INTO employee_requests(employee_id,user_id,req_type,title,details,start_date,end_date,amount,meta_json,status,created_at)
                    VALUES(?,?,?,?,?,?,?,?,?,'pending',?)
                """, (eid_r, u["id"], g("req_type", "leave"), title_r, g("details"), g("start_date"), g("end_date"),
                      fnum(g("amount")), json.dumps(meta_r, ensure_ascii=False), now_sec()))
                rid_new = cur_rq.lastrowid
                db.log(con, u["username"], "تقديم طلب رقمي", title_r, link=f"/requests/{rid_new}",
                       module="requests", record_type="request", record_id=rid_new,
                       new_values={"req_type": g("req_type", "leave"), "title": title_r, "amount": fnum(g("amount"))})
                db.notify(con, "system", f"طلب موظف جديد من {u['username']}: {title_r}",
                          body=g("details") or title_r, link=f"/requests/{rid_new}",
                          audience="admin", priority="medium", entity_type="request", entity_id=rid_new)
                con.commit()
                h.redirect(f"/requests/{rid_new}?msg=تم إرسال الطلب"); return
            if pid and len(parts) > 2 and parts[2] == "decide":
                if not h.gate(u, "hr_approvals"): return
                rq = con.execute("SELECT * FROM employee_requests WHERE id=?", (pid,)).fetchone()
                dec = g("decision")
                note_d = g("review_note")
                if not rq or rq["status"] != "pending" or dec not in ("approved", "rejected") or not note_d:
                    h.redirect(f"/requests/{pid}?err=بيانات القرار غير صالحة"); return
                con.execute("""
                    UPDATE employee_requests SET status=?, reviewer_id=?, reviewer_name=?, review_note=?, reviewed_at=? WHERE id=?
                """, (dec, u["id"], u["username"], note_d, now_sec(), pid))
                if dec == "approved" and rq["employee_id"]:
                    if rq["req_type"] == "profile_update":
                        try:
                            mj = json.loads(rq["meta_json"] or "{}")
                            if mj.get("new_phone"):
                                con.execute("UPDATE employees SET phone=? WHERE id=?", (mj["new_phone"], rq["employee_id"]))
                        except Exception:
                            pass
                    elif rq["req_type"] == "leave" and rq["start_date"] and rq["end_date"]:
                        try:
                            import datetime as _dt
                            d1 = _dt.date.fromisoformat(rq["start_date"][:10])
                            d2 = _dt.date.fromisoformat(rq["end_date"][:10])
                            days = max(1, (d2 - d1).days + 1)
                            con.execute("UPDATE employees SET leave_balance=MAX(0, COALESCE(leave_balance,21)-?) WHERE id=?", (days, rq["employee_id"]))
                        except Exception:
                            pass
                db.log(con, u["username"], "مراجعة طلب موظف", f"#{pid} → {dec}", reason=note_d, link=f"/requests/{pid}",
                       module="requests", record_type="request", record_id=pid,
                       old_values={"status": "pending"}, new_values={"status": dec, "review_note": note_d})
                db.notify(con, "system", f"تم {'الموافقة على' if dec=='approved' else 'رفض'} طلبك #{pid}: {rq['title']}",
                          body=note_d, link=f"/requests/{pid}", audience="user", target_user_id=rq["user_id"], priority="high", entity_type="request", entity_id=pid)
                con.commit()
                h.redirect(f"/requests/{pid}?msg=تم حفظ القرار"); return
            if pid and len(parts) > 2 and parts[2] == "cancel":
                rq = con.execute("SELECT * FROM employee_requests WHERE id=?", (pid,)).fetchone()
                if rq and rq["status"] == "pending" and (rq["user_id"] == u["id"] or db.can(u, "hr_approvals")):
                    con.execute("UPDATE employee_requests SET status='cancelled' WHERE id=?", (pid,))
                    db.log(con, u["username"], "إلغاء طلب موظف", f"#{pid}", link=f"/requests/{pid}",
                           module="requests", record_type="request", record_id=pid,
                           old_values={"status": "pending"}, new_values={"status": "cancelled"})
                    con.commit()
                    h.redirect(f"/requests/{pid}?msg=تم إلغاء الطلب"); return
                h.redirect(f"/requests/{pid}?err=تعذر الإلغاء"); return
            if pid and len(parts) > 2 and parts[2] == "delete":
                rq = con.execute("SELECT * FROM employee_requests WHERE id=?", (pid,)).fetchone()
                if rq and (db.can(u, "hr_approvals") or (rq["user_id"] == u["id"] and rq["status"] == "pending")):
                    con.execute("UPDATE employee_requests SET active=0, deleted_at=?, deleted_by=?, deletion_reason=? WHERE id=?",
                                (now_sec(), u["username"], g("reason"), pid))
                    rec_svc.record_op(con, u, "delete", "request", pid, rq["title"], prev_vals={"title": rq["title"], "active": 1}, new_vals={"active": 0}, reason=g("reason"))
                    db.log(con, u["username"], "حذف طلب موظف", f"#{pid}: {rq['title']}", link="/requests",
                           module="requests", record_type="request", record_id=pid,
                           old_values={"title": rq["title"], "status": rq["status"], "active": 1}, new_values={"active": 0}, reason=g("reason"))
                    con.commit()
                    h.redirect("/requests?msg=تم نقل الطلب إلى سلة المحذوفات"); return
                h.redirect(f"/requests/{pid}?err=غير مسموح بحذف الطلب"); return

        if r == "shifts":
            if not h.gate(u, "shifts_manage"): return
            if pid and len(parts) > 2 and parts[2] == "delete":
                sr = con.execute("SELECT * FROM shifts WHERE id=?", (pid,)).fetchone()
                if sr:
                    con.execute("UPDATE shifts SET active=0, deleted_at=?, deleted_by=?, deletion_reason=? WHERE id=?",
                                (now_sec(), u["username"], g("reason"), pid))
                    rec_svc.record_op(con, u, "delete", "shift", pid, sr["name"], prev_vals={"name": sr["name"], "active": 1}, new_vals={"active": 0}, reason=g("reason"))
                    db.log(con, u["username"], "حذف/أرشفة وردية", sr["name"], link="/shifts", module="shifts", record_type="shift", record_id=pid,
                           old_values={"name": sr["name"], "active": 1}, new_values={"active": 0}, reason=g("reason"))
                    con.commit()
                h.redirect("/shifts?msg=تم نقل الوردية إلى سلة المحذوفات"); return
            if len(parts) == 4 and parts[1] == "assignments" and parts[2].isdigit() and parts[3] == "delete":
                aid_s = int(parts[2])
                con.execute("DELETE FROM shift_assignments WHERE id=?", (aid_s,))
                db.log(con, u["username"], "حذف تعيين وردية", f"#{aid_s}", link="/shifts", module="shifts", record_type="shift", record_id=aid_s)
                con.commit()
                h.redirect("/shifts?msg=تم حذف التعيين"); return
            if len(parts) > 1 and parts[1] == "new":
                nm = g("name")
                st_t, en_t = g("start_time", "09:00"), g("end_time", "17:00")
                if not nm or not st_t or not en_t:
                    h.redirect("/shifts?err=أكمل بيانات الوردية"); return
                cur_s = con.execute("INSERT INTO shifts(name,start_time,end_time,work_days,grace_minutes,active,created_at) VALUES(?,?,?,?,?,1,?)",
                                    (nm, st_t, en_t, g("work_days", "0,1,2,3,4,6"), int(fnum(g("grace_minutes", "15"))), now_sec()))
                db.log(con, u["username"], "إنشاء وردية", f"{nm} ({st_t}-{en_t})", link="/shifts",
                       module="shifts", record_type="shift", record_id=cur_s.lastrowid,
                       new_values={"name": nm, "start_time": st_t, "end_time": en_t})
                con.commit()
                h.redirect("/shifts?msg=تم إنشاء الوردية"); return
            if len(parts) > 1 and parts[1] == "assign":
                eid_s = int(g("employee_id", "0") or 0)
                sid_s = int(g("shift_id", "0") or 0)
                efrom = g("effective_from", today())
                eto = g("effective_to")
                if not eid_s or not sid_s or not efrom:
                    h.redirect("/shifts?err=اختر الموظف والوردية وتاريخ البداية"); return
                if eto and eto < efrom:
                    h.redirect("/shifts?err=تاريخ النهاية قبل البداية"); return
                new_end = eto or "9999-12-31"
                conflict = con.execute("""
                    SELECT sa.*, s.name sname FROM shift_assignments sa JOIN shifts s ON s.id=sa.shift_id
                    WHERE sa.employee_id=? AND sa.effective_from<=? AND (sa.effective_to='' OR sa.effective_to>=?)
                    LIMIT 1
                """, (eid_s, new_end, efrom)).fetchone()
                if conflict:
                    h.redirect(f"/shifts?err={urllib.parse.quote('يوجد تعارض زمني مع وردية معينة مسبقاً: ' + conflict['sname'] + ' (' + conflict['effective_from'] + ')')}"); return
                cur_sa = con.execute("""
                    INSERT INTO shift_assignments(employee_id,shift_id,effective_from,effective_to,notes,created_by,created_at)
                    VALUES(?,?,?,?,?,?,?)
                """, (eid_s, sid_s, efrom, eto, g("notes"), u["username"], now_sec()))
                db.log(con, u["username"], "تعيين وردية لموظف", f"emp#{eid_s} shift#{sid_s}", link="/shifts",
                       module="shifts", record_type="shift", record_id=cur_sa.lastrowid,
                       new_values={"employee_id": eid_s, "shift_id": sid_s, "effective_from": efrom, "effective_to": eto})
                er = con.execute("SELECT user_id FROM employees WHERE id=?", (eid_s,)).fetchone()
                if er and er["user_id"]:
                    db.notify(con, "system", f"تم تعيين وردية جديدة لك بدءاً من {efrom}",
                              body=g("notes") or f"الوردية #{sid_s}", link="/shifts",
                              audience="user", target_user_id=er["user_id"], priority="medium")
                con.commit()
                h.redirect("/shifts?msg=تم تعيين الوردية"); return

        if r == "attendance":
            if pid and len(parts) > 2 and parts[2] == "delete":
                if not h.gate(u, "hr_approvals"): return
                arow = con.execute("SELECT * FROM attendance_logs WHERE id=?", (pid,)).fetchone()
                if arow:
                    con.execute("DELETE FROM attendance_logs WHERE id=?", (pid,))
                    db.log(con, u["username"], "حذف سجل حضور", f"#{pid} ({arow['work_date']})", link="/attendance",
                           module="attendance", record_type="attendance", record_id=pid,
                           old_values={"employee_id": arow["employee_id"], "work_date": arow["work_date"]})
                    con.commit()
                h.redirect("/attendance?msg=تم حذف سجل الحضور"); return
            if len(parts) > 1 and parts[1] == "punch":
                eid_a = int(g("employee_id", "0") or 0)
                can_app = db.can(u, "hr_approvals")
                if not can_app and eid_a != u.get("employee_id"):
                    h.redirect("/attendance?err=غير مسموح بالتسجيل لموظف آخر"); return
                er = con.execute("SELECT * FROM employees WHERE id=? AND active=1", (eid_a,)).fetchone()
                if not er:
                    h.redirect("/attendance?err=الموظف غير موجود"); return
                epin = er["pin_code"] if "pin_code" in er.keys() else ""
                method_a = "manual"
                if epin:
                    if g("pin_code") != epin:
                        h.redirect("/attendance?err=رمز PIN غير صحيح"); return
                    method_a = "pin"
                wd = today()
                tm = now_sec()[11:16]
                act_a = g("action", "in")
                existing = con.execute("SELECT * FROM attendance_logs WHERE employee_id=? AND work_date=? ORDER BY id DESC LIMIT 1", (eid_a, wd)).fetchone()
                if act_a == "in":
                    if existing and existing["clock_in"] and not existing["clock_out"]:
                        h.redirect("/attendance?err=تم تسجيل الحضور بالفعل اليوم ولم يتم الانصراف بعد"); return
                    sid_a, late_m, _, _, _ = common._calc_att_metrics(h, con, eid_a, wd, tm, "")
                    cur_al = con.execute("""
                        INSERT INTO attendance_logs(employee_id,user_id,shift_id,work_date,clock_in,status,late_minutes,method)
                        VALUES(?,?,?,?,?,?,?,?)
                    """, (eid_a, er["user_id"], sid_a, wd, tm, "late" if late_m > 0 else "present", late_m, method_a))
                    db.log(con, u["username"], "تسجيل حضور", f"{er['name']} {tm}", link="/attendance",
                           module="attendance", record_type="attendance", record_id=cur_al.lastrowid,
                           new_values={"clock_in": tm, "late_minutes": late_m, "method": method_a})
                    con.commit()
                    h.redirect("/attendance?msg=تم تسجيل الحضور بنجاح"); return
                else:
                    if not existing or not existing["clock_in"]:
                        h.redirect("/attendance?err=يجب تسجيل الحضور أولاً"); return
                    sid_a, late_m, early_m, over_m, wh = common._calc_att_metrics(h, con, eid_a, wd, existing["clock_in"], tm)
                    con.execute("""
                        UPDATE attendance_logs SET shift_id=COALESCE(shift_id,?), clock_out=?, early_leave_minutes=?, overtime_minutes=?, work_hours=?
                        WHERE id=?
                    """, (sid_a, tm, early_m, over_m, wh, existing["id"]))
                    db.log(con, u["username"], "تسجيل انصراف", f"{er['name']} {tm} ({wh} س)", link="/attendance",
                           module="attendance", record_type="attendance", record_id=existing["id"],
                           new_values={"clock_out": tm, "work_hours": wh, "overtime_minutes": over_m})
                    con.commit()
                    h.redirect("/attendance?msg=تم تسجيل الانصراف بنجاح"); return
            if len(parts) > 1 and parts[1] == "correct":
                eid_c = u.get("employee_id")
                if not eid_c:
                    emp_c = con.execute("SELECT id FROM employees WHERE user_id=? AND active=1", (u["id"],)).fetchone()
                    eid_c = emp_c["id"] if emp_c else None
                if not eid_c:
                    h.redirect("/attendance?err=حسابك غير مربوط بملف موظف"); return
                wd_c, r_in, r_out, rsn_c = g("work_date"), g("req_clock_in"), g("req_clock_out"), g("reason")
                if not wd_c or not r_in or not r_out or not rsn_c:
                    h.redirect("/attendance?err=أكمل جميع حقول التصحيح"); return
                cur_ac = con.execute("""
                    INSERT INTO attendance_corrections(employee_id,user_id,work_date,req_clock_in,req_clock_out,reason,status,created_at)
                    VALUES(?,?,?,?,?,?,'pending',?)
                """, (eid_c, u["id"], wd_c, r_in, r_out, rsn_c, now_sec()))
                db.log(con, u["username"], "طلب تصحيح حضور", f"{wd_c}: {r_in}-{r_out}", reason=rsn_c, link="/attendance",
                       module="attendance", record_type="attendance", record_id=cur_ac.lastrowid)
                db.notify(con, "system", f"طلب تصحيح حضور جديد من {u['username']} ليوم {wd_c}",
                          body=rsn_c, link="/attendance", audience="admin", priority="medium")
                con.commit()
                h.redirect("/attendance?msg=تم إرسال طلب التصحيح"); return
            if len(parts) == 4 and parts[1] == "corrections" and parts[2].isdigit() and parts[3] == "decide":
                if not h.gate(u, "hr_approvals"): return
                cid_ac = int(parts[2])
                ac = con.execute("SELECT * FROM attendance_corrections WHERE id=?", (cid_ac,)).fetchone()
                dec = g("decision")
                if not ac or ac["status"] != "pending" or dec not in ("approved", "rejected"):
                    h.redirect("/attendance?err=الطلب غير صالح"); return
                con.execute("UPDATE attendance_corrections SET status=?, reviewer_id=?, reviewer_name=?, reviewed_at=? WHERE id=?",
                            (dec, u["id"], u["username"], now_sec(), cid_ac))
                if dec == "approved":
                    sid_a, late_m, early_m, over_m, wh = common._calc_att_metrics(h, con, ac["employee_id"], ac["work_date"], ac["req_clock_in"], ac["req_clock_out"])
                    ex_log = con.execute("SELECT id FROM attendance_logs WHERE employee_id=? AND work_date=? ORDER BY id DESC LIMIT 1",
                                         (ac["employee_id"], ac["work_date"])).fetchone()
                    if ex_log:
                        con.execute("""
                            UPDATE attendance_logs SET shift_id=?, clock_in=?, clock_out=?, late_minutes=?, early_leave_minutes=?,
                                   overtime_minutes=?, work_hours=?, method='correction', modified_by=?, modified_at=? WHERE id=?
                        """, (sid_a, ac["req_clock_in"], ac["req_clock_out"], late_m, early_m, over_m, wh, u["username"], now_sec(), ex_log["id"]))
                    else:
                        con.execute("""
                            INSERT INTO attendance_logs(employee_id,user_id,shift_id,work_date,clock_in,clock_out,status,late_minutes,early_leave_minutes,overtime_minutes,work_hours,method,modified_by,modified_at)
                            VALUES(?,?,?,?,?,?,?,?,?,?,?,'correction',?,?)
                        """, (ac["employee_id"], ac["user_id"], sid_a, ac["work_date"], ac["req_clock_in"], ac["req_clock_out"],
                              "late" if late_m > 0 else "present", late_m, early_m, over_m, wh, u["username"], now_sec()))
                db.log(con, u["username"], "قرار تصحيح حضور", f"#{cid_ac} → {dec}", link="/attendance",
                       module="attendance", record_type="attendance", record_id=cid_ac,
                       old_values={"status": "pending"}, new_values={"status": dec, "in": ac["req_clock_in"], "out": ac["req_clock_out"]})
                db.notify(con, "system", f"تم {'قبول' if dec=='approved' else 'رفض'} طلب تصحيح الحضور ({ac['work_date']})",
                          body=f"{ac['req_clock_in']} - {ac['req_clock_out']}",
                          link="/attendance", audience="user", target_user_id=ac["user_id"], priority="medium")
                con.commit()
                h.redirect("/attendance?msg=تم تنفيذ القرار"); return

        if r == "tasks":
            if len(parts) > 1 and parts[1] == "bulk-delete":
                cond_t = "1=1" if db.can(u, "tasks_manage") else "created_by=?"
                args_t = () if db.can(u, "tasks_manage") else (u["id"],)
                d_cnt, f_cnt = _bulk_soft_delete(con, u, "tasks", "task", "title", f.get("ids", []), "tasks", extra_cond=cond_t, extra_args=args_t)
                con.commit()
                h.redirect(f"/tasks?view=list&msg={urllib.parse.quote(f'تم نقل {d_cnt} مهمة إلى سلة المحذوفات' + (f' (فشل {f_cnt})' if f_cnt else ''))}"); return
            if len(parts) > 1 and parts[1] == "new":
                title_t = g("title")
                if not title_t:
                    h.redirect("/tasks?err=عنوان المهمة مطلوب"); return
                asg_id = int(g("assigned_to", str(u["id"])) or u["id"])
                if not db.can(u, "tasks_manage"):
                    asg_id = u["id"]
                ts_t = now_sec()
                cur_t = con.execute("""
                    INSERT INTO tasks(title,description,status,priority,progress,start_date,due_date,assigned_to,created_by,team_label,created_at,updated_at)
                    VALUES(?,?,'todo',?,0,?,?,?,?,?,?,?)
                """, (title_t, g("description"), g("priority", "medium"), g("start_date", today()), g("due_date"),
                      asg_id, u["id"], g("team_label"), ts_t, ts_t))
                tid_new = cur_t.lastrowid
                db.log(con, u["username"], "إنشاء مهمة", title_t, link=f"/tasks/{tid_new}",
                       module="tasks", record_type="task", record_id=tid_new,
                       new_values={"title": title_t, "assigned_to": asg_id, "due_date": g("due_date")})
                if asg_id != u["id"]:
                    db.notify(con, "system", f"تم إسناد مهمة جديدة إليك: {title_t}",
                              body=g("description") or title_t, link=f"/tasks/{tid_new}",
                              audience="user", target_user_id=asg_id, priority="medium", entity_type="task", entity_id=tid_new)
                con.commit()
                h.redirect(f"/tasks/{tid_new}?msg=تم إنشاء المهمة"); return
            if len(parts) > 1 and parts[1] == "remind-overdue":
                if not h.gate(u, "tasks_manage"): return
                ov_rows = con.execute("""
                    SELECT id, title, assigned_to, due_date FROM tasks
                    WHERE status NOT IN ('completed','cancelled') AND due_date!='' AND due_date<? AND assigned_to IS NOT NULL
                """, (today(),)).fetchall()
                cnt_r = 0
                for ov in ov_rows:
                    db.notify(con, "reminder", f"تذكير: المهمة «{ov['title']}» متأخرة (استحقاق {ov['due_date']})",
                              body=f"يرجى متابعة وإنجاز المهمة #{ov['id']}", link=f"/tasks/{ov['id']}",
                              audience="user", target_user_id=ov["assigned_to"],
                              priority="high", entity_type="task", entity_id=ov["id"], group_key=f"task_ov_{ov['id']}_{today()}")
                    cnt_r += 1
                con.commit()
                h.redirect(f"/tasks?msg={urllib.parse.quote('تم إرسال ' + str(cnt_r) + ' تذكير للمهام المتأخرة')}"); return
            if pid:
                trow = con.execute("SELECT * FROM tasks WHERE id=?", (pid,)).fetchone()
                if not trow:
                    h.redirect("/tasks?err=المهمة غير موجودة"); return
                if not (db.can(u, "tasks_manage") or trow["assigned_to"] == u["id"] or trow["created_by"] == u["id"]):
                    h.redirect(f"/tasks/{pid}?err=غير مسموح"); return
                if len(parts) > 2 and parts[2] == "delete":
                    if not (db.can(u, "tasks_manage") or trow["created_by"] == u["id"]):
                        h.redirect(f"/tasks/{pid}?err=غير مسموح"); return
                    con.execute("UPDATE tasks SET active=0, deleted_at=?, deleted_by=?, updated_at=? WHERE id=?", (now_sec(), u["username"], now_sec(), pid))
                    rec_svc.record_op(con, u, "delete", "task", pid, trow["title"], prev_vals={"title": trow["title"], "active": 1}, new_vals={"active": 0})
                    db.log(con, u["username"], "حذف مهمة", trow["title"], link="/tasks", module="tasks", record_type="task", record_id=pid,
                           old_values={"title": trow["title"], "active": 1}, new_values={"active": 0})
                    con.commit()
                    h.redirect("/tasks?msg=تم نقل المهمة إلى سلة المحذوفات"); return
                if len(parts) > 2 and parts[2] == "update":
                    st_n = g("status", trow["status"])
                    prog_n = max(0, min(100, int(fnum(g("progress", str(trow["progress"]))))))
                    if st_n == "completed":
                        prog_n = 100
                    comp_at = now_sec() if st_n == "completed" else trow["completed_at"]
                    con.execute("UPDATE tasks SET status=?, progress=?, completed_at=?, updated_at=? WHERE id=?",
                                (st_n, prog_n, comp_at, now_sec(), pid))
                    rec_svc.record_op(con, u, "update", "task", pid, trow["title"],
                                      prev_vals={"status": trow["status"], "progress": trow["progress"]},
                                      new_vals={"status": st_n, "progress": prog_n})
                    db.log(con, u["username"], "تحديث مهمة", f"#{pid}: {st_n} ({prog_n}%)", link=f"/tasks/{pid}",
                           module="tasks", record_type="task", record_id=pid,
                           old_values={"status": trow["status"], "progress": trow["progress"]},
                           new_values={"status": st_n, "progress": prog_n})
                    con.commit()
                    h.redirect(f"/tasks/{pid}?msg=تم تحديث المهمة"); return
                if len(parts) == 3 and parts[2] == "subtasks":
                    st_title = g("title")
                    if st_title:
                        con.execute("INSERT INTO task_subtasks(task_id,title,done,created_at) VALUES(?,?,0,?)", (pid, st_title, now_sec()))
                        con.execute("UPDATE tasks SET updated_at=? WHERE id=?", (now_sec(), pid))
                        con.commit()
                    h.redirect(f"/tasks/{pid}?msg=تمت الإضافة"); return
                if len(parts) == 5 and parts[2] == "subtasks" and parts[3].isdigit() and parts[4] == "toggle":
                    sid_st = int(parts[3])
                    con.execute("UPDATE task_subtasks SET done = CASE WHEN done=1 THEN 0 ELSE 1 END WHERE id=? AND task_id=?", (sid_st, pid))
                    con.commit()
                    h.redirect(f"/tasks/{pid}"); return
                if len(parts) == 5 and parts[2] == "subtasks" and parts[3].isdigit() and parts[4] == "delete":
                    if not (db.can(u, "tasks_manage") or trow["created_by"] == u["id"]):
                        h.redirect(f"/tasks/{pid}?err=غير مسموح"); return
                    con.execute("DELETE FROM task_subtasks WHERE id=? AND task_id=?", (int(parts[3]), pid))
                    con.commit()
                    h.redirect(f"/tasks/{pid}?msg=تم حذف المهمة الفرعية"); return
                if len(parts) == 5 and parts[2] == "comments" and parts[3].isdigit() and parts[4] == "delete":
                    cid_t = int(parts[3])
                    crow = con.execute("SELECT * FROM task_comments WHERE id=? AND task_id=?", (cid_t, pid)).fetchone()
                    if crow and (db.can(u, "tasks_manage") or crow["user_id"] == u["id"]):
                        con.execute("DELETE FROM task_comments WHERE id=?", (cid_t,))
                        con.commit()
                        h.redirect(f"/tasks/{pid}?msg=تم حذف التعليق"); return
                    h.redirect(f"/tasks/{pid}?err=غير مسموح"); return
                if len(parts) == 5 and parts[2] == "attachments" and parts[3].isdigit() and parts[4] == "delete":
                    aid_t = int(parts[3])
                    arow = con.execute("SELECT * FROM task_attachments WHERE id=? AND task_id=?", (aid_t, pid)).fetchone()
                    if arow and (db.can(u, "tasks_manage") or arow["uploaded_by"] == u["username"]):
                        fpath = os.path.join(db.DOCS_UPLOAD_DIR, os.path.basename(arow["stored_name"]))
                        con.execute("DELETE FROM task_attachments WHERE id=?", (aid_t,))
                        con.commit()
                        try:
                            if os.path.isfile(fpath):
                                os.remove(fpath)
                        except OSError:
                            pass
                        h.redirect(f"/tasks/{pid}?msg=تم حذف المرفق"); return
                    h.redirect(f"/tasks/{pid}?err=غير مسموح"); return
                if len(parts) == 3 and parts[2] == "comments":
                    cb = g("body")
                    if cb:
                        con.execute("INSERT INTO task_comments(task_id,user_id,username,body,created_at) VALUES(?,?,?,?,?)",
                                    (pid, u["id"], u["username"], cb, now_sec()))
                        con.execute("UPDATE tasks SET updated_at=? WHERE id=?", (now_sec(), pid))
                        db.log(con, u["username"], "تعليق على مهمة", f"#{pid}: {cb[:60]}", link=f"/tasks/{pid}",
                               module="tasks", record_type="task", record_id=pid)
                        if trow["assigned_to"] and trow["assigned_to"] != u["id"]:
                            db.notify(con, "system", f"تعليق جديد على المهمة #{pid}: {trow['title']}",
                                      body=cb[:80], link=f"/tasks/{pid}",
                                      audience="user", target_user_id=trow["assigned_to"], priority="medium")
                        con.commit()
                    h.redirect(f"/tasks/{pid}?msg=تم إضافة التعليق"); return

        if r == "goals":
            if not h.gate(u, "goals_manage"): return
            if pid and len(parts) > 2 and parts[2] == "delete":
                grow = con.execute("SELECT * FROM employee_goals WHERE id=?", (pid,)).fetchone()
                if grow:
                    con.execute("UPDATE employee_goals SET active=0, deleted_at=?, deleted_by=?, deletion_reason=? WHERE id=?",
                                (now_sec(), u["username"], g("reason"), pid))
                    rec_svc.record_op(con, u, "delete", "goal", pid, grow["title"], prev_vals={"title": grow["title"], "active": 1}, new_vals={"active": 0}, reason=g("reason"))
                    db.log(con, u["username"], "حذف هدف KPI", grow["title"], link="/goals", module="goals", record_type="goal", record_id=pid,
                           old_values={"title": grow["title"], "active": 1}, new_values={"active": 0}, reason=g("reason"))
                    con.commit()
                h.redirect("/goals?msg=تم نقل الهدف إلى سلة المحذوفات"); return
            if len(parts) > 1 and parts[1] == "new":
                title_g = g("title")
                tval = fnum(g("target_value"))
                if not title_g or tval <= 0:
                    h.redirect("/goals?err=أدخل عنوان الهدف والقيمة المستهدفة"); return
                eid_g = int(g("employee_id")) if g("employee_id").isdigit() else None
                dept_g = g("department")
                cur_g = con.execute("""
                    INSERT INTO employee_goals(employee_id,department,period_type,period_key,kpi_key,title,target_value,created_by,created_at)
                    VALUES(?,?,?,?,?,?,?,?,?)
                """, (eid_g, dept_g, g("period_type", "monthly"), g("period_key", today()[:7]), g("kpi_key", "sales_total"),
                      title_g, tval, u["username"], now_sec()))
                db.log(con, u["username"], "إضافة هدف KPI", f"{title_g} ({tval})", link="/goals",
                       module="goals", record_type="goal", record_id=cur_g.lastrowid,
                       new_values={"title": title_g, "kpi_key": g("kpi_key", "sales_total"), "target_value": tval})
                con.commit()
                h.redirect("/goals?msg=تم حفظ الهدف"); return

        if r in ("recovery", "trash"):
            if r == "recovery":
                if not h.gate(u, "recovery"): return
            elif not db.can_access_trash(u):
                h.send_html(layout("غير مسموح", '<div class="msg err"><span>صفحة غير مسموحة لحسابك</span></div>', u)); return
            def_next = "/trash" if r == "trash" else "/recovery?tab=recycle"
            nxt = g("next")
            if not nxt.startswith(("/trash", "/recovery")):
                nxt = def_next
            sep = "&" if "?" in nxt else "?"
            if r == "recovery" and pid and len(parts) > 2 and parts[2] == "undo":
                ok_u, msg_u = rec_svc.execute_undo(
                    con, u, pid,
                    reason=g("reason"),
                    approval_confirmed=(g("approval_confirmed") == "1"),
                )
                if ok_u:
                    con.commit()
                    h.redirect(f"/recovery/{pid}?msg={urllib.parse.quote(msg_u)}"); return
                con.rollback()
                h.redirect(f"/recovery/{pid}?err={urllib.parse.quote(msg_u)}"); return
            if len(parts) > 1 and parts[1] == "restore":
                ok_r, msg_r = rec_svc.restore_record(con, u, g("entity_type"), g("entity_id"), reason=g("reason"))
                if ok_r:
                    con.commit()
                    h.redirect(f"{nxt}{sep}msg={urllib.parse.quote(msg_r)}"); return
                con.rollback()
                h.redirect(f"{nxt}{sep}err={urllib.parse.quote(msg_r)}"); return
            if len(parts) > 1 and parts[1] == "purge":
                ok_p, msg_p = rec_svc.purge_record(con, u, g("entity_type"), g("entity_id"), confirm_text=g("confirm_text"), reason=g("reason"))
                if ok_p:
                    con.commit()
                    h.redirect(f"{nxt}{sep}msg={urllib.parse.quote(msg_p)}"); return
                con.rollback()
                h.redirect(f"{nxt}{sep}err={urllib.parse.quote(msg_p)}"); return
            if len(parts) > 1 and parts[1] == "bulk-restore":
                res_cnt, sk_cnt, msgs_br = rec_svc.bulk_restore_records(con, u, f.get("ids", []), reason=g("reason"))
                if res_cnt > 0:
                    con.commit()
                    m_txt = f"تمت استعادة {res_cnt} سجل بنجاح" + (f" (تعذر {sk_cnt})" if sk_cnt else "")
                    h.redirect(f"{nxt}{sep}msg={urllib.parse.quote(m_txt)}"); return
                con.rollback()
                err_br = msgs_br[0] if msgs_br else "تعذرت الاستعادة"
                h.redirect(f"{nxt}{sep}err={urllib.parse.quote(err_br)}"); return
            if len(parts) > 1 and parts[1] == "restore-all":
                res_cnt, sk_cnt, msgs_ra = rec_svc.restore_all_trash(con, u, reason=g("reason"))
                if res_cnt > 0:
                    con.commit()
                    m_txt = f"تمت استعادة جميع السجلات ({res_cnt} سجل)" + (f" (تعذر {sk_cnt})" if sk_cnt else "")
                    h.redirect(f"{nxt}{sep}msg={urllib.parse.quote(m_txt)}"); return
                con.rollback()
                err_ra = msgs_ra[0] if msgs_ra else "سلة المحذوفات فارغة أو تعذرت الاستعادة"
                h.redirect(f"{nxt}{sep}err={urllib.parse.quote(err_ra)}"); return
            if len(parts) > 1 and parts[1] == "bulk-purge":
                purged, skipped, msgs_b = rec_svc.bulk_purge_records(con, u, f.get("ids", []), confirm_text=g("confirm_text"), reason=g("reason"))
                if purged > 0:
                    con.commit()
                    m_txt = f"تم حذف {purged} سجل نهائياً" + (f" (تم تجاوز {skipped})" if skipped else "")
                    h.redirect(f"{nxt}{sep}msg={urllib.parse.quote(m_txt)}"); return
                con.rollback()
                err_b = msgs_b[0] if msgs_b else "تعذر الحذف النهائي"
                h.redirect(f"{nxt}{sep}err={urllib.parse.quote(err_b)}"); return
            if len(parts) > 1 and parts[1] == "empty":
                purged, skipped, msgs_e = rec_svc.empty_trash_bin(con, u, confirm_text=g("confirm_text"), reason=g("reason"))
                if purged > 0:
                    con.commit()
                    m_txt = f"تم إفراغ سلة المحذوفات ({purged} سجل)" + (f" (محمية: {skipped})" if skipped else "")
                    h.redirect(f"{nxt}{sep}msg={urllib.parse.quote(m_txt)}"); return
                con.rollback()
                err_e = msgs_e[0] if msgs_e else "سلة المحذوفات فارغة أو جميع السجلات محمية"
                h.redirect(f"{nxt}{sep}err={urllib.parse.quote(err_e)}"); return
            h.redirect(def_next); return

        if r == "kb":
            if len(parts) == 3 and parts[1] == "categories" and parts[2] == "new":
                if not h.gate(u, "kb_manage"): return
                cn = g("name")
                if cn:
                    cur_c = con.execute("INSERT INTO kb_categories(name,description,sort_order,created_at) VALUES(?,?,10,?)", (cn, g("description"), now_sec()))
                    db.log(con, u["username"], "إضافة قسم قاعدة معرفة", cn, link="/kb", module="kb", record_type="kb", record_id=cur_c.lastrowid)
                    con.commit()
                h.redirect("/kb?msg=تم إضافة التصنيف"); return
            if len(parts) == 4 and parts[1] == "categories" and parts[2].isdigit() and parts[3] == "delete":
                if not h.gate(u, "kb_manage"): return
                cid_kb = int(parts[2])
                if con.execute("SELECT 1 FROM kb_articles WHERE category_id=? AND COALESCE(active,1)=1 LIMIT 1", (cid_kb,)).fetchone():
                    h.redirect("/kb?err=لا يمكن حذف تصنيف يحتوي على مقالات؛ احذف المقالات أولاً"); return
                con.execute("DELETE FROM kb_categories WHERE id=?", (cid_kb,))
                db.log(con, u["username"], "حذف قسم قاعدة معرفة", f"#{cid_kb}", link="/kb", module="kb", record_type="kb", record_id=cid_kb)
                con.commit()
                h.redirect("/kb?msg=تم حذف التصنيف"); return
            if pid and len(parts) > 2 and parts[2] == "delete":
                if not h.gate(u, "kb_manage"): return
                art = con.execute("SELECT * FROM kb_articles WHERE id=?", (pid,)).fetchone()
                if art:
                    con.execute("UPDATE kb_articles SET active=0, deleted_at=?, deleted_by=?, deletion_reason=? WHERE id=?",
                                (now_sec(), u["username"], g("reason"), pid))
                    rec_svc.record_op(con, u, "delete", "kb", pid, art["title"], prev_vals={"title": art["title"], "active": 1}, new_vals={"active": 0}, reason=g("reason"))
                    db.log(con, u["username"], "حذف مقال قاعدة معرفة", art["title"], link="/kb", module="kb", record_type="kb", record_id=pid,
                           old_values={"title": art["title"], "active": 1}, new_values={"active": 0}, reason=g("reason"))
                    con.commit()
                h.redirect("/kb?msg=تم نقل المقال إلى سلة المحذوفات"); return
            if pid and len(parts) > 2 and parts[2] == "ack":
                art = con.execute("SELECT id, title, min_role FROM kb_articles WHERE id=?", (pid,)).fetchone()
                if art and (art["min_role"] != "admin" or u.get("role") == "admin"):
                    con.execute("INSERT OR IGNORE INTO kb_acks(article_id,user_id,ack_at) VALUES(?,?,?)", (pid, u["id"], now_sec()))
                    db.log(con, u["username"], "إقرار اطلاع قاعدة معرفة", art["title"], link=f"/kb/{pid}", module="kb", record_type="kb", record_id=pid)
                    con.commit()
                h.redirect(f"/kb/{pid}?msg=تم تسجيل الإقرار بنجاح"); return

        h.redirect("/")
    finally:
        try: con.close()
        except Exception: pass

