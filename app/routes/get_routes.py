# -*- coding: utf-8 -*-
"""HTTP GET route dispatcher for Friday ERP."""
import os, threading, urllib.parse
from http.cookies import SimpleCookie
import db
from db import connect
from ui import layout, login_page
from pages import (
    core, docs, hr, analytics as an, pos, chat, codes, catalog,
    hr2, tasks as ptasks, kb as pkb, ai as pai, recovery as prec, search as psearch,
    reset as preset, profile as pprof, audit as paudit,
)
from services import chat_api, search_service as search_svc, export_service as export_svc
from routes import common


def handle_get(h, sessions):
    parts = h.path_parts()
    qs = h.parse_qs()
    if parts and parts[0] == "static" and len(parts) > 1:
        h.serve_static(parts[1]); return
    if parts and parts[0] in ("manifest.json", "sw.js"):
        h.serve_static(parts[0]); return
    if parts and parts[0] == "login":
        h.send_html(login_page()); return
    if parts and parts[0] == "logout":
        u_out = h.user()
        c = SimpleCookie(h.headers.get("Cookie", ""))
        tok = c.get("sid")
        if u_out:
            con_out = connect()
            try:
                db.set_req_context(
                    h.client_address[0] if getattr(h, "client_address", None) else "",
                    tok.value if tok else "",
                    u_out["id"],
                    h.headers.get("User-Agent", ""),
                )
                db.log(con_out, u_out["username"], "تسجيل خروج", "", link="/activity",
                       module="auth", category="security", severity="info", record_type="user", record_id=u_out["id"])
                con_out.commit()
            finally:
                con_out.close()
        if tok:
            sessions.pop(tok.value, None)
            db.delete_session(tok.value)
        h.send_response(303)
        h.send_header("Location", "/login")
        h.send_header("Set-Cookie", "sid=; Path=/; Max-Age=0")
        h.send_header("Content-Length", "0")
        h.end_headers(); return

    u = h.user()
    c_ip = h.client_address[0] if getattr(h, "client_address", None) else ""
    c_ua = h.headers.get("User-Agent", "")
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

    # SSE Real-Time Endpoint (handle outside long-held DB connection!)
    if parts == ["api", "events"]:
        common.handle_sse(h, u); return

    con = connect()
    try:
        if db.update_presence(con, u["id"]):
            con.commit()
        msg = qs.get("msg", "")
        if not parts:
            threading.Thread(target=db.daily_backup_if_needed, daemon=True).start()
            h.send_html(core.dashboard(con, u, qs.get("range", "30d"))); return
        r = parts[0]
        pid = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else None

        if r == "chat":
            h.send_html(chat.chat_page(con, u, qs.get("c"))); return

        if r == "scanner":
            h.send_html(codes.scanner_page(con, u)); return

        if r == "catalog":
            if not h.gate(u, "products"): return
            h.send_html(catalog.catalog_page(con, u, qs.get("q", ""), msg, qs.get("err", ""))); return

        if r == "products":
            if not h.gate(u, "products"): return
            if len(parts) == 1:
                h.send_html(core.products_list(con, u, qs.get("q", ""), msg, int(qs.get("page", "1") or 1)))
            elif parts[1] == "new":
                h.send_html(core.product_form(u))
            elif pid and len(parts) == 2:
                h.send_html(codes.product_view(con, u, pid, msg, err=qs.get("err", "")))
            elif pid and len(parts) > 2 and parts[2] == "edit":
                p = con.execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
                h.send_html(core.product_form(u, p) if p else layout("غير موجود", '<div class="msg err">المنتج غير موجود</div>', u))
            return

        if r == "clients":
            if not h.gate(u, "clients"): return
            if len(parts) == 1: h.send_html(core.clients_list(con, u, qs.get("q", ""), msg, int(qs.get("page", "1") or 1)))
            elif parts[1] == "new": h.send_html(core.client_form(u))
            elif pid and len(parts) == 2: h.send_html(core.party_statement(con, u, "client", pid, msg=msg, error=qs.get("err", "")))
            elif pid and parts[2] == "edit":
                c = con.execute("SELECT * FROM clients WHERE id=?", (pid,)).fetchone()
                h.send_html(core.client_form(u, c))
            return

        if r == "suppliers":
            if not h.gate(u, "suppliers"): return
            if len(parts) == 1: h.send_html(core.suppliers_list(con, u, qs.get("q", ""), msg, int(qs.get("page", "1") or 1)))
            elif parts[1] == "new": h.send_html(core.supplier_form(u))
            elif pid and len(parts) == 2: h.send_html(core.party_statement(con, u, "supplier", pid))
            elif pid and parts[2] == "edit":
                s = con.execute("SELECT * FROM suppliers WHERE id=?", (pid,)).fetchone()
                h.send_html(core.supplier_form(u, s))
            return

        if r == "invoices":
            if not h.gate(u, "invoices"): return
            if len(parts) == 1:
                h.send_html(docs.invoices_list(con, u, qs.get("kind", ""), qs.get("q", ""), qs.get("status", ""), qs.get("from", ""), qs.get("to", ""), msg, int(qs.get("page", "1") or 1)))
            elif parts[1] == "new":
                kind = qs.get("kind", "sale")
                h.send_html(docs.invoice_form(con, u, kind, qs.get("party")))
            elif pid and len(parts) > 2 and parts[2] == "edit":
                if not h.gate(u, "invoice_manage"): return
                h.send_html(docs.invoice_form(con, u, None, edit_id=pid))
            elif pid and len(parts) > 2 and parts[2] == "print":
                h.send_html(docs.invoice_view(con, u, pid, msg, qs.get("err", ""), autoprint=True))
            elif pid:
                h.send_html(docs.invoice_view(con, u, pid, msg, qs.get("err", "")))
            return

        if r == "debts":
            if not h.gate(u, "payments"): return
            if pid:
                h.send_html(core.debt_client_page(con, u, pid, msg, qs.get("err", ""), qs.get("wa", ""))); return
            h.send_html(core.debts_page(con, u, msg, qs.get("err", ""))); return
        if r == "payments":
            if not h.gate(u, "payments"): return
            if len(parts) == 1: h.send_html(docs.payments_list(con, u, msg, int(qs.get("page", "1") or 1), q=qs.get("q", "")))
            elif parts[1] == "new":
                h.send_html(docs.payment_form(con, u, qs.get("direction", "collect"),
                    qs.get("party_kind", "client"), qs.get("party_id"), qs.get("invoice_id"), qs.get("amount", "")))
            elif pid:
                h.send_html(docs.payment_view(con, u, pid))
            return

        if r == "expenses":
            if not h.gate(u, "expenses"): return
            h.send_html(hr.expenses_page(con, u, msg)); return
        if r == "employees":
            if not db.can(u, "employees") and not u.get("employee_id"):
                h.send_html(layout("غير مسموح", '<div class="msg err">صفحة غير مسموحة لحسابك</div>', u)); return
            if len(parts) == 1: h.send_html(hr.employees_page(con, u, msg))
            elif parts[1] == "new":
                if not h.gate(u, "employees"): return
                h.send_html(hr.employee_form(u))
            elif pid and len(parts) > 2 and parts[2] == "edit":
                if not h.gate(u, "employees"): return
                erow = con.execute("SELECT * FROM employees WHERE id=?", (pid,)).fetchone()
                h.send_html(hr.employee_form(u, e=erow) if erow else layout("غير موجود", '<div class="msg err">الموظف غير موجود</div>', u))
            elif pid: h.send_html(hr.employee_view(con, u, pid, msg))
            return
        if r == "reports":
            if not h.gate(u, "reports"): return
            h.send_html(hr.reports_page(con, u, qs.get("month", ""), qs.get("period", "month"))); return

        if r == "notifications":
            if len(parts) > 1 and parts[1] == "count":
                b = str(db.notif_count(con, u)).encode()
                h.send_response(200)
                h.send_header("Content-Type", "text/plain; charset=utf-8")
                h.send_header("Content-Length", str(len(b)))
                h.end_headers()
                h.wfile.write(b)
                return
            if len(parts) > 1 and parts[1] == "open":
                nid = qs.get("id", "")
                if nid.isdigit():
                    row = db.notif_get(con, u, int(nid))
                    if row:
                        db.notif_set_read(con, u, int(nid), True)
                        con.commit()
                        st, rec_url = db.record_state(con, row["entity_type"], row["entity_id"])
                        if st == "missing":
                            h.redirect(f"/notifications/{nid}"); return
                        target = rec_url if st == "ok" else (row["link"] or f"/notifications/{nid}")
                        if not h._perm_for_link(u, target):
                            target = f"/notifications/{nid}"
                        h.redirect(target)
                        return
                h.redirect("/")
                return
            if len(parts) > 1 and parts[1] == "read-all":
                db.notif_read_all(con, u)
                con.commit()
                h.send_html("ok")
                return
            if len(parts) > 1 and parts[1] == "history":
                h.send_html(common.notif_history_page(h, con, u, qs.get("kind", "all"), qs.get("status", "all"), qs.get("priority", "all"), qs.get("from", ""), qs.get("to", ""), msg=msg)); return
            if len(parts) > 1 and parts[1] == "preferences":
                h.send_html(common.notif_prefs_page(h, con, u, msg)); return
            if pid:
                h.send_html(common.notif_detail_page(h, con, u, pid)); return
            h.send_html(common.notif_panel(h, con, u)); return

        if r == "pos":
            if not h.gate(u, "pos"): return
            h.send_html(pos.pos_page(con, u)); return
        if r == "activity":
            if pid:
                res_a = paudit.activity_detail(con, u, pid)
                if isinstance(res_a, tuple):
                    h.send_html(res_a[0], res_a[1])
                else:
                    h.send_html(res_a)
                return
            if not h.gate(u, "activity"): return
            h.send_html(paudit.activity_page(
                con, u,
                filter_user=qs.get("u", ""),
                user_role=qs.get("role", ""),
                module=qs.get("module", ""),
                action_q=qs.get("action", ""),
                severity=qs.get("sev", ""),
                status=qs.get("status", ""),
                category=qs.get("cat", ""),
                dfrom=qs.get("from", ""),
                dto=qs.get("to", ""),
                q=qs.get("q", ""),
                page=int(qs.get("page", "1") or 1),
                rec_filter=qs.get("rec", ""),
                msg=msg,
                err=qs.get("err", ""),
            )); return
        if r == "analytics":
            if not h.gate(u, "analytics"): return
            h.send_html(an.analytics_page(con, u)); return
        if r == "users":
            if not h.gate(u, "users"): return
            if pid and len(parts) > 2 and parts[2] == "edit":
                row = con.execute("SELECT * FROM users WHERE id=?", (pid,)).fetchone()
                h.send_html(hr.user_form(con, u, row) if row else layout("غير موجود", '<div class="msg err">المستخدم غير موجود</div>', u))
                return
            h.send_html(hr.users_page(con, u, msg)); return
        if r == "settings":
            if len(parts) > 1 and parts[1] == "reset":
                if u.get("role") != "admin":
                    h.send_html(layout("غير مسموح", '<div class="msg err"><span>صفحة غير مسموحة لحسابك</span></div>', u), 403); return
                h.send_html(preset.reset_page(con, u, msg=msg, err=qs.get("err", ""))); return
            h.send_html(hr.settings_page(con, u, msg)); return
        if r == "portal":
            h.redirect("/profile"); return
        if r == "profile":
            if qs.get("tab") == "notifications":
                h.redirect("/notifications/history"); return
            res_p = pprof.profile_page(
                con, u,
                target_uid=pid,
                tab=qs.get("tab", "info"),
                msg=msg,
                err=qs.get("err", ""),
                current_sid=c_sid,
                act_mod=qs.get("act_mod", ""),
                act_q=qs.get("act_q", ""),
                act_cat=qs.get("act_cat", ""),
            )
            if isinstance(res_p, tuple):
                h.send_html(res_p[0], res_p[1])
            else:
                h.send_html(res_p)
            return
        if r == "requests":
            if pid:
                h.send_html(hr2.request_detail_page(con, u, pid, msg, qs.get("err", ""))); return
            h.send_html(hr2.requests_page(con, u, qs.get("status", ""), qs.get("type", ""), msg, qs.get("err", ""))); return
        if r == "shifts":
            h.send_html(hr2.shifts_page(con, u, msg, qs.get("err", ""))); return
        if r == "attendance":
            h.send_html(hr2.attendance_page(con, u, msg, qs.get("err", ""))); return
        if r == "tasks":
            if pid:
                h.send_html(ptasks.task_detail_page(con, u, pid, msg, qs.get("err", ""))); return
            h.send_html(ptasks.tasks_page(con, u, qs.get("view", "kanban"), qs.get("status", ""), msg, qs.get("err", ""))); return
        if r == "performance":
            if not (db.can(u, "reports") or db.can(u, "hr_approvals") or db.can(u, "goals_manage")):
                h.send_html(layout("غير مسموح", '<div class="msg err"><span>صفحة غير مسموحة لحسابك</span></div>', u)); return
            h.send_html(hr2.performance_page(con, u, qs.get("month", ""))); return
        if r == "goals":
            if not (db.can(u, "reports") or db.can(u, "hr_approvals") or db.can(u, "goals_manage")):
                h.send_html(layout("غير مسموح", '<div class="msg err"><span>صفحة غير مسموحة لحسابك</span></div>', u)); return
            h.send_html(hr2.goals_page(con, u, msg, qs.get("err", ""))); return
        if r == "kb":
            if pid:
                h.send_html(pkb.kb_article_page(con, u, pid, msg, qs.get("err", ""))); return
            h.send_html(pkb.kb_page(con, u, qs.get("q", ""), int(qs.get("cat", "0") or 0), msg, qs.get("err", ""))); return
        if r == "ask":
            if not h.gate(u, "ai_search"): return
            h.send_html(pai.ask_page(con, u, qs.get("q", ""))); return
        if r == "search":
            h.send_html(psearch.search_page(con, u, qs.get("q", ""), qs.get("category", "all"), qs.get("from", ""), qs.get("to", ""), int(qs.get("page", "1") or 1))); return
        if r == "recovery":
            if not h.gate(u, "recovery"): return
            if pid:
                h.send_html(prec.recovery_detail_page(con, u, pid, msg=msg, err=qs.get("err", ""))); return
            h.send_html(prec.recovery_page(
                con, u,
                tab=qs.get("tab", "timeline"),
                filter_user=qs.get("u", ""),
                op_type=qs.get("op", ""),
                entity_type=qs.get("entity", ""),
                rev_status=qs.get("rev", ""),
                dfrom=qs.get("from", ""),
                dto=qs.get("to", ""),
                q=qs.get("q", ""),
                page=int(qs.get("page", "1") or 1),
                msg=msg,
                err=qs.get("err", ""),
            )); return
        if r == "trash":
            if not db.can_access_trash(u):
                h.send_html(layout("غير مسموح", '<div class="msg err"><span>صفحة غير مسموحة لحسابك</span></div>', u)); return
            if len(parts) == 3 and parts[2].isdigit():
                h.send_html(prec.trash_detail_page(con, u, parts[1], int(parts[2]), msg=msg, err=qs.get("err", ""))); return
            h.send_html(prec.trash_page(
                con, u,
                entity_type=qs.get("entity", ""),
                module=qs.get("module", ""),
                deleted_by=qs.get("by", ""),
                dfrom=qs.get("from", ""),
                dto=qs.get("to", ""),
                q=qs.get("q", ""),
                msg=msg,
                err=qs.get("err", ""),
            )); return
        if r == "export" and len(parts) > 1:
            if not h.gate(u, "settings"): return
            export_svc.handle_export(h, parts[1], con, user=u); return

        # ---------- JSON APIs (GET) ----------
        if r == "api":
            if parts == ["api", "search"]:
                res = search_svc.global_search(
                    con, u,
                    query=qs.get("q", ""),
                    category=qs.get("category", "all"),
                    dfrom=qs.get("from", ""),
                    dto=qs.get("to", ""),
                    limit=int(qs.get("limit", "30") or 30),
                    page=int(qs.get("page", "1") or 1),
                )
                h.send_json(res); return
            if parts == ["api", "products", "next-barcode"]:
                if not db.can(u, "products"):
                    h.send_json({"ok": False}, 403); return
                h.send_json({"ok": True, "barcode": db.generate_unique_barcode(con)}); return
            if parts in (["api", "catalog"], ["api", "catalog", "search"]):
                if not db.can(u, "products"):
                    h.send_json({"ok": False, "error": "غير مسموح"}, 403); return
                q_cat = (qs.get("q", "") or "").strip()
                if q_cat:
                    pat = "%" + q_cat + "%"
                    crows = con.execute(
                        """SELECT * FROM product_catalog
                           WHERE COALESCE(active,1)=1 AND (name LIKE ? OR category LIKE ?)
                           ORDER BY CASE WHEN name LIKE ? THEN 0 ELSE 1 END, id DESC LIMIT 200""",
                        (pat, pat, q_cat + "%"),
                    ).fetchall()
                else:
                    crows = con.execute("SELECT * FROM product_catalog WHERE COALESCE(active,1)=1 ORDER BY id DESC LIMIT 200").fetchall()
                h.send_json({"ok": True, "items": [dict(r) for r in crows]}); return
            if parts == ["api", "codes", "lookup"]:
                common.handle_code_lookup(h, con, u, qs.get("code", "")); return
            if parts == ["api", "parties"]:
                pkind = qs.get("kind", "client")
                if pkind not in ("client", "supplier"):
                    h.send_json({"ok": False, "error": "Invalid kind"}, 400); return
                allowed = db.can(u, "invoices") or db.can(u, "pos") or db.can(u, "payments") or db.can(u, "clients" if pkind == "client" else "suppliers")
                if not allowed:
                    h.send_json({"ok": False, "error": "غير مسموح"}, 403); return
                q_p = (qs.get("q", "") or "").strip()
                tbl = "clients" if pkind == "client" else "suppliers"
                cols = "id, name, phone, type, '' AS company" if pkind == "client" else "id, name, phone, 'retail' AS type, company"
                if q_p:
                    pat = "%" + q_p + "%"
                    rows_p = con.execute(f"SELECT {cols} FROM {tbl} WHERE active=1 AND (name LIKE ? OR phone LIKE ?) ORDER BY name LIMIT 120", (pat, pat)).fetchall()
                else:
                    rows_p = con.execute(f"SELECT {cols} FROM {tbl} WHERE active=1 ORDER BY name LIMIT 120").fetchall()
                h.send_json({"ok": True, "items": [dict(r) for r in rows_p]}); return
            if parts == ["api", "chat", "unread"]:
                h.send_json({"count": db.chat_unread_count(con, u["id"])}); return
            if parts == ["api", "chat", "bootstrap"]:
                chat_api.handle_chat_bootstrap(h, con, u); return
            if len(parts) == 4 and parts[1] == "users" and parts[2].isdigit() and parts[3] == "avatar":
                chat_api.handle_avatar_get(h, con, u, int(parts[2])); return
            if parts == ["api", "products", "search"]:
                if not (db.can(u, "products") or db.can(u, "pos") or db.can(u, "invoices")):
                    h.send_json({"ok": False, "error": "غير مسموح"}, 403); return
                q_pr = (qs.get("q", "") or "").strip()
                if q_pr:
                    pat = "%" + q_pr + "%"
                    prows = con.execute(
                        """SELECT * FROM products WHERE active=1 AND (name LIKE ? OR COALESCE(code,'') LIKE ? OR category LIKE ? OR barcode LIKE ?)
                           ORDER BY CASE WHEN name LIKE ? THEN 0 WHEN COALESCE(code,'') LIKE ? THEN 1 ELSE 2 END, name LIMIT 30""",
                        (pat, pat, pat, pat, q_pr + "%", q_pr + "%"),
                    ).fetchall()
                else:
                    prows = con.execute("SELECT * FROM products WHERE active=1 ORDER BY name LIMIT 30").fetchall()
                items = []
                for pr in prows:
                    prk = pr.keys()
                    p_im = (pr["image"] if "image" in prk and pr["image"] else "") or ""
                    items.append({
                        "id": pr["id"], "name": pr["name"],
                        "code": (pr["code"] if "code" in prk and pr["code"] else "") or "",
                        "category": pr["category"] or "",
                        "barcode": pr["barcode"] or "", "unit": pr["unit"] or "قطعة",
                        "cost": pr["cost"] or 0, "price_wholesale": pr["price_wholesale"] or 0,
                        "price_retail": pr["price_retail"] or 0, "stock": pr["stock"] or 0,
                        "description": (pr["description"] if "description" in prk else "") or "",
                        "image_url": f"/api/products/{pr['id']}/image?v={p_im[:10] or '0'}",
                    })
                h.send_json({"ok": True, "items": items}); return
            if len(parts) == 4 and parts[1] == "products" and parts[2].isdigit() and parts[3] == "image":
                prow = con.execute("SELECT * FROM products WHERE id=?", (int(parts[2]),)).fetchone()
                p_im = (prow["image"] if prow and "image" in prow.keys() else "") or ""
                fpath = os.path.join(db.PRODUCT_IMG_DIR, os.path.basename(p_im)) if p_im else ""
                if fpath and os.path.isfile(fpath):
                    with open(fpath, "rb") as fp:
                        data = fp.read()
                    h.send_response(200)
                    h.send_header("Content-Type", "image/webp")
                    h.send_header("Cache-Control", "public, max-age=3600")
                    h.send_header("Content-Length", str(len(data)))
                    h.end_headers()
                    h.wfile.write(data)
                else:
                    svg = (
                        b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" fill="none">'
                        b'<rect width="96" height="96" rx="18" fill="#13264d"/>'
                        b'<path d="M48 22 70 33v30L48 74 26 63V33l22-11Zm0 0v22m22-11-22 11-22-11m22 11v30" '
                        b'stroke="#38bdf8" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/></svg>'
                    )
                    h.send_response(200)
                    h.send_header("Content-Type", "image/svg+xml; charset=utf-8")
                    h.send_header("Cache-Control", "public, max-age=300")
                    h.send_header("Content-Length", str(len(svg)))
                    h.end_headers()
                    h.wfile.write(svg)
                return
            if len(parts) == 5 and parts[1] == "chat" and parts[2] == "conversations" and parts[3].isdigit() and parts[4] == "messages":
                chat_api.handle_chat_messages_get(
                    h, con, u, int(parts[3]),
                    int(qs.get("after_id", "0") or 0),
                    int(qs.get("before_id", "0") or 0),
                    sync=(qs.get("sync") == "1")
                ); return
            if len(parts) == 5 and parts[1] == "chat" and parts[2] == "conversations" and parts[3].isdigit() and parts[4] == "members":
                chat_api.handle_chat_conv_members(h, con, u, int(parts[3]), is_post=False); return
            if len(parts) == 5 and parts[1] == "chat" and parts[2] == "messages" and parts[3].isdigit() and parts[4] == "edits":
                chat_api.handle_chat_message_edits_get(h, con, u, int(parts[3])); return
            if len(parts) == 4 and parts[1] == "chat" and parts[2] == "media" and parts[3].isdigit():
                chat_api.handle_chat_media_get(h, con, u, int(parts[3])); return
            if len(parts) == 4 and parts[1] == "clients" and parts[2] == "documents" and parts[3].isdigit():
                if not db.can(u, "clients"):
                    h.send_html("forbidden", 403); return
                doc = con.execute("SELECT * FROM client_documents WHERE id=?", (int(parts[3]),)).fetchone()
                if not doc:
                    h.send_html("not found", 404); return
                fpath = os.path.join(db.DOCS_UPLOAD_DIR, os.path.basename(doc["stored_name"]))
                if not os.path.isfile(fpath):
                    h.send_html("not found", 404); return
                with open(fpath, "rb") as fp:
                    data = fp.read()
                h.send_response(200)
                h.send_header("Content-Type", doc["mime_type"] or "application/octet-stream")
                h.send_header("X-Content-Type-Options", "nosniff")
                utf8_fn = urllib.parse.quote(doc["file_name"] or "document", safe="")
                h.send_header("Content-Disposition", f'attachment; filename*=UTF-8\'\'{utf8_fn}')
                h.send_header("Content-Length", str(len(data)))
                h.end_headers()
                h.wfile.write(data)
                return
            if len(parts) == 4 and parts[1] == "tasks" and parts[2] == "attachments" and parts[3].isdigit():
                att = con.execute("SELECT * FROM task_attachments WHERE id=?", (int(parts[3]),)).fetchone()
                if not att:
                    h.send_html("not found", 404); return
                fpath = os.path.join(db.DOCS_UPLOAD_DIR, os.path.basename(att["stored_name"]))
                if not os.path.isfile(fpath):
                    h.send_html("not found", 404); return
                with open(fpath, "rb") as fp:
                    data = fp.read()
                h.send_response(200)
                h.send_header("Content-Type", att["mime_type"] or "application/octet-stream")
                h.send_header("X-Content-Type-Options", "nosniff")
                utf8_fn = urllib.parse.quote(att["file_name"] or "attachment", safe="")
                h.send_header("Content-Disposition", f'attachment; filename*=UTF-8\'\'{utf8_fn}')
                h.send_header("Content-Length", str(len(data)))
                h.end_headers()
                h.wfile.write(data)
                return
            if len(parts) == 4 and parts[1] == "kb" and parts[2].isdigit() and parts[3] == "download":
                art = con.execute("SELECT * FROM kb_articles WHERE id=?", (int(parts[2]),)).fetchone()
                if not art or not art["stored_name"] or (art["min_role"] == "admin" and u.get("role") != "admin"):
                    h.send_html("not found", 404); return
                fpath = os.path.join(db.DOCS_UPLOAD_DIR, os.path.basename(art["stored_name"]))
                if not os.path.isfile(fpath):
                    h.send_html("not found", 404); return
                with open(fpath, "rb") as fp:
                    data = fp.read()
                h.send_response(200)
                h.send_header("Content-Type", art["mime_type"] or "application/octet-stream")
                h.send_header("X-Content-Type-Options", "nosniff")
                utf8_fn = urllib.parse.quote(art["file_name"] or "document", safe="")
                h.send_header("Content-Disposition", f'attachment; filename*=UTF-8\'\'{utf8_fn}')
                h.send_header("Content-Length", str(len(data)))
                h.end_headers()
                h.wfile.write(data)
                return

        h.send_html(layout("404", '<div class="msg err">الصفحة غير موجودة</div>', u), 404)
    finally:
        con.close()

# ---------- SSE Real-time ----------
