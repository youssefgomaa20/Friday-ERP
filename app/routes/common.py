# -*- coding: utf-8 -*-
"""Shared route helpers: SSE stream, notifications UI, barcode lookup, and attendance calculations."""
import json
import db
from db import connect, money, num, today, now_sec
from ui import layout, table, icon, esc, del_btn, bulk_toolbar


def handle_sse(h, u):
    h.send_response(200)
    h.send_header("Content-Type", "text/event-stream; charset=utf-8")
    h.send_header("Cache-Control", "no-cache, no-transform")
    h.send_header("X-Accel-Buffering", "no")
    h.send_header("Connection", "close")
    h.end_headers()
    prev_seq = db.current_event_seq()
    is_wsgi = getattr(h, "_is_wsgi", False)
    first = True
    while True:
        if not h.user():
            break
        con = connect()
        try:
            db.update_presence(con, u["id"])
            nc = db.notif_count(con, u)
            cu = db.chat_unread_count(con, u["id"])
            tc = db.trash_count(con) if db.can(u, "recovery") else 0
            con.commit()
        finally:
            con.close()
        evs, cur_seq = db.events_since(prev_seq)
        prev_seq = cur_seq
        payload = json.dumps({"seq": cur_seq, "notif_count": nc, "chat_unread": cu, "trash_count": tc, "events": evs}, ensure_ascii=False)
        evt_name = "hello" if first else "ping"
        first = False
        try:
            h.wfile.write(f"event: {evt_name}\ndata: {payload}\n\n".encode("utf-8"))
            h.wfile.flush()
        except (OSError, BrokenPipeError, ConnectionResetError):
            break
        if is_wsgi:
            break
        db.wait_event(prev_seq, timeout=15.0)

# ---------- Notifications Views ----------
NOTIF_CATS = {
    "invoice": ("b", "فاتورة"),
    "stock": ("r", "تنبيه مخزون"),
    "expiry": ("y", "صلاحية منتج"),
    "payment": ("g", "مدفوعات"),
    "activity": ("p", "نشاط موظف"),
    "chat": ("b", "محادثة"),
    "tasks": ("p", "المهام"),
    "hr": ("y", "شؤون الموظفين"),
    "info": ("b", "نظام"),
}

def _notif_cat_badge(kind):
    cls, lbl = NOTIF_CATS.get(kind or "info", ("b", "نظام"))
    return f'<span class="tag {cls}">{esc(lbl)}</span>'

def notif_panel(h, con, u):
    rows = db.notif_list(con, u, limit=30)
    unread_cnt = db.notif_count(con, u)
    can_del_n = db.can(u, "notifications_manage")
    uid = u.get("id")
    has_deletable = any(can_del_n or n["target_user_id"] == uid for n in rows)
    if rows:
        items = []
        for n in rows:
            is_r = bool(n["user_read"])
            pr = (n["priority"] if "priority" in n.keys() else "normal") or "normal"
            is_imp = (pr == "high") or (n["kind"] in ("stock", "expiry"))
            cls = "nitem" + ("" if is_r else " unread") + (" imp" if is_imp else "")
            cat = _notif_cat_badge(n["kind"])
            imp_badge = '<span class="tag r">مهم</span>' if is_imp else ""
            next_state = "0" if is_r else "1"
            toggle_lbl = "تعليم كغير مقروء" if is_r else "تعليم كمقروء"
            dot_h = '' if is_r else '<span class="nitem-dot" aria-hidden="true"></span>'
            st, _ = db.record_state(con, n["entity_type"], n["entity_id"])
            jump_btn = f'<a class="btn blue sm" href="/notifications/open?id={n["id"]}" title="فتح السجل المرتبط">↗</a>' if (st == "ok" or (st == "none" and n["link"])) else ""
            del_n_btn = ""
            if can_del_n or n["target_user_id"] == uid:
                del_n_btn = f'<button type="button" class="btn red sm" onclick=\'deleteNotif({n["id"]},{json.dumps(n["title"], ensure_ascii=False)})\' title="حذف">{icon("trash", 13)}</button>'
            items.append(
                f'<div class="{cls}">'
                f'<a class="nitem-main" href="/notifications/{n["id"]}">'
                f'<div class="nt">{dot_h}{cat}{imp_badge} <span>{esc(n["title"])}</span></div>'
                + (f'<div class="nb">{esc(n["body"])}</div>' if n["body"] else "")
                + f'<div class="nd">{icon("clock", 11)} <span>{esc(n["created_at"])}</span></div></a>'
                f'<div class="nitem-acts">'
                f'{jump_btn}'
                f'<button type="button" class="btn gray sm" onclick="toggleNotifRead({n["id"]},{next_state})" title="{toggle_lbl}">{"○" if is_r else "✓"}</button>'
                f'{del_n_btn}'
                f'</div></div>'
            )
        items_html = '<div class="nlist">' + "".join(items) + '</div>'
    else:
        items_html = f'<div class="nlist"><div class="nempty">{icon("bell", 28)}<div>مفيش إشعارات</div></div></div>'
    unread_pill = f'<span class="tag b">{unread_cnt}</span>' if unread_cnt else ''
    read_all_btn = '<button type="button" class="btn gray sm" onclick="readAllNotifs()">تحديد الكل كمقروء</button>' if unread_cnt else ''
    clear_btn = f'<button type="button" class="btn red sm" onclick="clearAllNotifs()" title="حذف الكل">{icon("trash", 13)} حذف الكل</button>' if (rows and has_deletable) else ""
    return (
        f'<div class="nhead">'
        f'<div class="nhead-top"><h3>{icon("bell", 16)} <span>الإشعارات</span> {unread_pill}</h3>'
        f'<button type="button" class="prof-modal-close" onclick="toggleNotif()" aria-label="إغلاق" title="إغلاق">×</button></div>'
        f'<div class="nhead-acts">'
        f'<a class="btn blue sm" href="/notifications/history">عرض كل السجل</a>'
        f'<a class="btn gray sm" href="/notifications/preferences" title="تفضيلات الإشعارات">{icon("gear", 13)} <span>تفضيلات</span></a>'
        f'{read_all_btn}{clear_btn}'
        f'</div></div>' + items_html
    )

def notif_detail_page(h, con, u, nid):
    n = db.notif_get(con, u, nid)
    if not n:
        return layout("غير موجود", '<div class="msg err"><span>الإشعار غير موجود</span></div>', u, back_url="/notifications/history", con=con)
    if not n["user_read"]:
        db.notif_set_read(con, u, nid, True)
        con.commit()
        n = db.notif_get(con, u, nid)
    is_r = bool(n["user_read"])
    st, rec_url = db.record_state(con, n["entity_type"], n["entity_id"])
    target = rec_url if st == "ok" else (n["link"] or "")
    allowed = bool(target) and h._perm_for_link(u, target)
    meta_d = {}
    if n["meta"]:
        try:
            meta_d = json.loads(n["meta"])
        except ValueError:
            pass
    rel_user = meta_d.get("username") or ""
    if not rel_user and ":" in (n["title"] or ""):
        rel_user = n["title"].split(":", 1)[0].strip()

    if st == "missing":
        go_btn = '<span class="tag r">السجل المرتبط غير موجود أو تم حذفه</span>'
    elif not target:
        go_btn = '<span class="mut">لا يوجد سجل مرتبط</span>'
    elif allowed:
        go_btn = f'<a class="btn" href="/notifications/open?id={nid}">{icon("external", 15)} فتح السجل المرتبط</a>'
    else:
        go_btn = '<span class="tag y">صلاحيتك لا تسمح بفتح السجل المرتبط</span>'

    toggle_btn = f'<form class="inline" method="post" action="/notifications/{nid}/toggle?read={"0" if is_r else "1"}&next=/notifications/{nid}"><button class="btn gray sm">{"تعليم كغير مقروء" if is_r else "تعليم كمقروء"}</button></form>'
    can_del = db.can(u, "notifications_manage") or n["target_user_id"] == u["id"]
    del_n = del_btn(f"/notifications/{nid}/delete?next=/notifications/history", n["title"], "إشعار", "سيتم حذف الإشعار فقط دون المساس بالسجل المرتبط.", "حذف نهائي لا يمكن التراجع عنه") if can_del else ""
    rec_lbl = f'{esc(n["entity_type"])} #{n["entity_id"]}' if n["entity_id"] else (esc(target) if target else "—")
    body = f"""<div class="panel">
    <div class="row" style="justify-content:space-between;margin-bottom:12px">
      <div class="row">{_notif_cat_badge(n["kind"])} <span class="tag {'g' if is_r else 'y'}">{'مقروء' if is_r else 'غير مقروء'}</span></div>
      <span class="mut" style="font-size:12.5px">{esc(n["created_at"])}</span>
    </div>
    <h3 style="font-size:19px;margin-bottom:10px">{esc(n["title"])}</h3>
    <p style="color:var(--txt2);margin-bottom:16px;white-space:pre-wrap">{esc(n["body"] or "—")}</p>
    <div class="detail-grid" style="margin-bottom:16px">
      <div class="detail-kv"><div class="dk">المستخدم المرتبط:</div><div class="dv">{esc(rel_user or "—")}</div></div>
      <div class="detail-kv"><div class="dk">السجل المتأثر</div><div class="dv">{rec_lbl}</div></div>
    </div>
    <div class="row">{go_btn} {toggle_btn} {del_n} <a class="btn gray sm" href="/notifications/history">سجل الإشعارات</a></div>
    </div>"""
    return layout("تفاصيل الإشعار", body, u, back_url="/notifications/history", con=con)

def notif_history_page(h, con, u, kind="all", status="all", priority="all", dfrom="", dto="", msg=""):
    rows = db.notif_list(con, u, limit=250, kind=kind, status=status, priority=priority, dfrom=dfrom, dto=dto)
    can_del_n = db.can(u, "notifications_manage")
    has_deletable = any(can_del_n or n["target_user_id"] == u["id"] for n in rows)
    trs = []
    for n in rows:
        is_r = bool(n["user_read"])
        st_tag = '<span class="tag g">مقروء</span>' if is_r else '<span class="tag y">غير مقروء</span>'
        pr = (n["priority"] if "priority" in n.keys() else "normal") or "normal"
        pr_tag = '<span class="tag r">عالية</span>' if pr == "high" else ('<span class="tag b">منخفضة</span>' if pr == "low" else '<span class="tag g">عادية</span>')
        st, rec_url = db.record_state(con, n["entity_type"], n["entity_id"])
        target = rec_url if st == "ok" else (n["link"] or "")
        if st == "missing":
            open_btn = '<span class="tag r">السجل المرتبط غير موجود أو تم حذفه</span> '
        elif target and h._perm_for_link(u, target):
            open_btn = f'<a class="btn sm" href="/notifications/open?id={n["id"]}">فتح السجل المرتبط</a> '
        else:
            open_btn = ""
        tog_btn = f'<form class="inline" method="post" action="/notifications/{n["id"]}/toggle?read={"0" if is_r else "1"}&next=/notifications/history"><button class="btn gray sm">{"تعليم كغير مقروء" if is_r else "تعليم كمقروء"}</button></form>'
        del_act = ""
        allowed_del = can_del_n or n["target_user_id"] == u["id"]
        if allowed_del:
            del_act = " " + del_btn(f"/notifications/{n['id']}/delete?next=/notifications/history", n["title"], "إشعار", "سيتم حذف الإشعار فقط دون المساس بالسجل المرتبط.", "حذف نهائي لا يمكن التراجع عنه")
        chk_cell = f'<input type="checkbox" class="bulk-chk" data-bulk-group="notifs" value="{n["id"]}">' if allowed_del else ""
        cells = [
            chk_cell,
            _notif_cat_badge(n["kind"]) + " " + pr_tag,
            f'<a href="/notifications/{n["id"]}">{esc(n["title"])}</a><div class="mut" style="font-size:12px">{esc(n["body"])}</div>',
            esc(n["created_at"]),
            st_tag,
            open_btn + tog_btn + del_act,
        ]
        trs.append((cells, f'data-href="/notifications/{n["id"]}" class="row-link"'))
    cat_opts = "".join(f'<option value="{k}"{" selected" if kind==k else ""}>{lbl}</option>' for k, lbl in [
        ("all", "الكل"), ("invoice", "فاتورة"), ("stock", "تنبيه مخزون"), ("expiry", "صلاحية منتج"),
        ("payment", "مدفوعات"), ("activity", "نشاط موظف"), ("chat", "محادثة"), ("tasks", "المهام"), ("hr", "شؤون الموظفين"), ("info", "نظام")])
    st_opts = "".join(f'<option value="{k}"{" selected" if status==k else ""}>{lbl}</option>' for k, lbl in [
        ("all", "الكل"), ("unread", "غير مقروء"), ("read", "مقروء")])
    pr_opts = "".join(f'<option value="{k}"{" selected" if priority==k else ""}>{lbl}</option>' for k, lbl in [
        ("all", "كل الأولويات"), ("high", "عالية"), ("normal", "عادية"), ("low", "منخفضة")])
    clear_all_form = (
        f'<form class="inline" method="post" action="/notifications/clear-all?next=/notifications/history" '
        f'data-confirm="هل أنت متأكد من حذف جميع الإشعارات؟" data-del-name="جميع الإشعارات" data-del-type="إشعارات" '
        f'data-del-effect="سيتم مسح الإشعارات المسموح لك بحذفها دون حذف السجلات التجارية." data-del-undoable="حذف نهائي لا يمكن التراجع عنه">'
        f'<button class="btn red sm" title="حذف الكل">{icon("trash", 14)} <span>حذف الكل</span></button></form>'
    ) if (rows and has_deletable) else ""
    body = f"""<div class="panel row" style="justify-content:space-between">
    <form class="row" method="get" action="/notifications/history">
      <select class="inp" name="kind" style="width:auto">{cat_opts}</select>
      <select class="inp" name="status" style="width:auto">{st_opts}</select>
      <select class="inp" name="priority" style="width:auto">{pr_opts}</select>
      <input class="inp" name="from" type="date" value="{esc(dfrom)}" style="width:auto">
      <input class="inp" name="to" type="date" value="{esc(dto)}" style="width:auto">
      <button class="btn gray sm">عرض</button>
    </form>
    <div class="row">
      <a class="btn gray sm" href="/notifications/preferences">{icon("gear", 14)} تفضيلات الإشعارات</a>
      <form class="inline" method="post" action="/notifications/read-all?next=/notifications/history"><button class="btn blue sm">تحديد الكل كمقروء</button></form>
      {clear_all_form}
    </div>
    </div>"""
    body += bulk_toolbar("/notifications/bulk-delete?next=/notifications/history", "إشعارات", "سيتم حذف الإشعارات المحددة دون حذف أي سجلات تجارية.", "حذف نهائي لا يمكن التراجع عنه", table_id="notifs")
    chk_hdr = ("__raw__", '<input type="checkbox" class="bulk-all" data-bulk-group="notifs" title="تحديد الكل">')
    body += table([chk_hdr, "التصنيف والأولوية", "الإشعار", "الوقت والتاريخ", "الحالة", ""], trs, "مفيش إشعارات")
    return layout("سجل الإشعارات", body, u, back_url="/", msg=msg, con=con)

def notif_prefs_page(h, con, u, msg=""):
    prefs = db.notif_prefs_get(con, u["id"])
    cats = [(k, lbl) for k, (_, lbl) in NOTIF_CATS.items()]
    checks = "".join(
        f'<label class="permchip"><input type="checkbox" name="mute_{k}" value="1" {"checked" if prefs.get("mute_"+k) else ""}> كتم إشعارات: {esc(lbl)}</label>'
        for k, lbl in cats
    )
    body = f"""<div class="panel"><h3>{icon("bell", 18)} تفضيلات الإشعارات</h3>
    <p class="mut" style="margin-bottom:12px">اختر التصنيفات التي ترغب في كتمها لحسابك فقط.</p>
    <form method="post" action="/notifications/preferences">
      <div class="row" style="flex-wrap:wrap;gap:8px;margin-bottom:14px">{checks}</div>
      <button class="btn">حفظ التفضيلات</button> <a class="btn gray" href="/notifications/history">رجوع</a>
    </form></div>"""
    return layout("تفضيلات الإشعارات", body, u, back_url="/notifications/history", msg=msg, con=con)

# ---------- Barcode & QR Lookup ----------
def handle_code_lookup(h, con, u, raw_code):
    code = (raw_code or "").strip()
    if not code:
        h.send_json({"ok": False, "error": "الكود غير صالح أو غير موجود في النظام"}, 400); return
    kind, rid = db.verify_qr_payload(con, code)
    if kind == "P":
        if not db.can(u, "products") and not db.can(u, "pos"):
            h.send_json({"ok": False, "error": "صفحة غير مسموحة لحسابك"}, 403); return
        p = con.execute("SELECT * FROM products WHERE id=? AND active=1", (rid,)).fetchone()
        if not p:
            h.send_json({"ok": False, "error": "الكود غير صالح أو غير موجود في النظام"}, 404); return
        h.send_json({
            "ok": True, "type": "product", "id": p["id"], "name": p["name"],
            "title": p["name"], "badge": "منتج",
            "subtitle": f'{money(num(p["stock"]))} {p["unit"]} · {money(p["price_retail"])} ج.م',
            "url": f"/products/{p['id']}",
        }); return
    if kind == "I":
        if not db.can(u, "invoices"):
            h.send_json({"ok": False, "error": "صفحة غير مسموحة لحسابك"}, 403); return
        v = con.execute("SELECT * FROM invoices WHERE id=?", (rid,)).fetchone()
        if not v:
            h.send_json({"ok": False, "error": "الكود غير صالح أو غير موجود في النظام"}, 404); return
        h.send_json({
            "ok": True, "type": "invoice", "id": v["id"],
            "title": f"فاتورة #{v['id']}", "badge": "فاتورة",
            "subtitle": f"{v['date']} · {money(v['total'])} ج.م",
            "url": f"/invoices/{v['id']}",
        }); return
    # Product barcode lookup
    if not db.can(u, "products") and not db.can(u, "pos") and not db.can(u, "invoices"):
        h.send_json({"ok": False, "error": "صفحة غير مسموحة لحسابك"}, 403); return
    p = con.execute("SELECT * FROM products WHERE barcode=? AND active=1", (code,)).fetchone()
    if p:
        h.send_json({
            "ok": True, "type": "product", "id": p["id"], "name": p["name"],
            "title": p["name"], "badge": "باركود منتج",
            "subtitle": f'{money(num(p["stock"]))} {p["unit"]} · {money(p["price_retail"])} ج.م',
            "url": f"/products/{p['id']}",
        }); return
    h.send_json({"ok": False, "error": "الكود غير صالح أو غير موجود في النظام"}, 404)



def _hhmm_mins(s):
    if not s or ":" not in s:
        return None
    try:
        hr, mn = s[:5].split(":")
        return int(hr) * 60 + int(mn)
    except Exception:
        return None

def _calc_att_metrics(h, con, eid, work_date, cin, cout=""):
    sa = con.execute("""
        SELECT s.id, s.start_time, s.end_time, s.grace_minutes
        FROM shift_assignments sa JOIN shifts s ON s.id=sa.shift_id
        WHERE sa.employee_id=? AND sa.effective_from<=? AND (sa.effective_to='' OR sa.effective_to>=?)
        ORDER BY sa.id DESC LIMIT 1
    """, (eid, work_date, work_date)).fetchone()
    sid = sa["id"] if sa else None
    in_m = _hhmm_mins(cin)
    out_m = _hhmm_mins(cout)
    late = early = over = 0
    wh = 0.0
    if sa and in_m is not None:
        st_m = _hhmm_mins(sa["start_time"])
        grace = int(sa["grace_minutes"] or 0)
        if st_m is not None and in_m > st_m + grace:
            late = in_m - (st_m + grace)
    if sa and out_m is not None:
        en_m = _hhmm_mins(sa["end_time"])
        if en_m is not None:
            if out_m < en_m:
                early = en_m - out_m
            elif out_m > en_m:
                over = out_m - en_m
    if in_m is not None and out_m is not None:
        diff = out_m - in_m
        if diff < 0:
            diff += 1440
        wh = round(diff / 60.0, 2)
    return sid, late, early, over, wh

