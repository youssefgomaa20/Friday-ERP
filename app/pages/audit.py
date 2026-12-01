# -*- coding: utf-8 -*-
"""Complete System Activity & Audit Monitoring Center + Security Alerts Dashboard."""
import json
from urllib.parse import quote
from ui import layout, table, esc, icon
import db
from db import money, num, cur, can, client_balance, supplier_balance, record_state
from services import audit_service as asvc
from pages import analytics as pan


def _fmt_act_val(v):
    if v is None or v == "":
        return "—"
    if isinstance(v, list):
        if not v:
            return "—"
        if all(isinstance(x, dict) for x in v):
            parts = []
            for it in v:
                parts.append(f"• {esc(it.get('name',''))}: {esc(it.get('qty',''))} {esc(it.get('unit',''))} × {esc(it.get('price',''))} = {esc(it.get('total',''))}")
            return "<br>".join(parts)
        return esc(", ".join(str(x) for x in v))
    if isinstance(v, dict):
        return "<br>".join(f"{esc(k)}: {esc(val)}" for k, val in v.items())
    return esc(str(v))


def _related_record_panel(con, rtype, rid):
    if not rtype or not rid:
        return ""
    if rtype == "invoice":
        v = con.execute("SELECT * FROM invoices WHERE id=?", (rid,)).fetchone()
        if not v:
            return ""
        is_sale = v["kind"] == "sale"
        ptab = "clients" if is_sale else "suppliers"
        party = con.execute(f"SELECT name FROM {ptab} WHERE id=?", (v["party_id"],)).fetchone()
        items = con.execute("SELECT * FROM invoice_items WHERE invoice_id=? ORDER BY id", (rid,)).fetchall()
        irows = [[esc(it["name"]), f"{money(num(it['qty']))} {esc(it['unit'] or '')}", cur(it["price"]), cur((it["qty"] or 0) * (it["price"] or 0))] for it in items]
        rem = max(float(v["total"] or 0) - float(v["paid"] or 0), 0)
        return f"""<div class="panel" style="margin-top:14px">
          <div class="row" style="justify-content:space-between;margin-bottom:10px">
            <h3>{icon("receipt", 18)} تفاصيل السجل المرتبط — {'فاتورة بيع' if is_sale else 'فاتورة شراء'} #{v['id']}</h3>
            <a class="btn blue sm" href="/invoices/{v['id']}">{icon("external", 14)} فتح السجل</a>
          </div>
          <div class="detail-grid">
            <div class="detail-kv"><div class="dk">رقم الفاتورة</div><div class="dv">#{v['id']}</div></div>
            <div class="detail-kv"><div class="dk">{'العميل' if is_sale else 'المورد'}</div><div class="dv">{esc(party['name']) if party else '—'}</div></div>
            <div class="detail-kv"><div class="dk">التاريخ</div><div class="dv">{esc(v['date'])}</div></div>
            <div class="detail-kv"><div class="dk">الإجمالي</div><div class="dv" style="color:var(--acc)">{cur(v['total'])}</div></div>
            <div class="detail-kv"><div class="dk">المدفوع / الباقي</div><div class="dv">{cur(v['paid'])} / {cur(rem)}</div></div>
          </div>
          {table(["الصنف", "الكمية", "السعر", "الإجمالي"], irows, "لا توجد أصناف")}
        </div>"""
    if rtype == "payment":
        p = con.execute("SELECT * FROM payments WHERE id=?", (rid,)).fetchone()
        if not p:
            return ""
        ptab = "clients" if p["party_kind"] == "client" else "suppliers"
        party = con.execute(f"SELECT name FROM {ptab} WHERE id=?", (p["party_id"],)).fetchone()
        return f"""<div class="panel" style="margin-top:14px">
          <div class="row" style="justify-content:space-between;margin-bottom:10px">
            <h3>{icon("coins", 18)} تفاصيل السجل المرتبط — الدفعة #{p['id']}</h3>
            <a class="btn blue sm" href="/payments/{p['id']}">{icon("external", 14)} فتح السجل</a>
          </div>
          <div class="detail-grid">
            <div class="detail-kv"><div class="dk">المبلغ</div><div class="dv" style="color:var(--acc)">{cur(p['amount'])}</div></div>
            <div class="detail-kv"><div class="dk">الطريقة</div><div class="dv">{esc(p['method'])}</div></div>
            <div class="detail-kv"><div class="dk">التاريخ</div><div class="dv">{esc(p['date'])}</div></div>
            <div class="detail-kv"><div class="dk">الطرف</div><div class="dv">{esc(party['name']) if party else '—'}</div></div>
          </div>
        </div>"""
    if rtype == "product":
        p = con.execute("SELECT * FROM products WHERE id=?", (rid,)).fetchone()
        if not p or not p["active"]:
            return ""
        return f"""<div class="panel" style="margin-top:14px">
          <div class="row" style="justify-content:space-between;margin-bottom:10px">
            <h3>{icon("box", 18)} تفاصيل السجل المرتبط — {esc(p['name'])}</h3>
            <a class="btn blue sm" href="/products/{p['id']}">{icon("external", 14)} فتح السجل</a>
          </div>
          <div class="detail-grid">
            <div class="detail-kv"><div class="dk">المنتج</div><div class="dv">{esc(p['name'])}</div></div>
            <div class="detail-kv"><div class="dk">سعر التجزئة</div><div class="dv">{cur(p['price_retail'])}</div></div>
            <div class="detail-kv"><div class="dk">سعر الجملة</div><div class="dv">{cur(p['price_wholesale'])}</div></div>
            <div class="detail-kv"><div class="dk">المخزون</div><div class="dv">{money(num(p['stock']))} {esc(p['unit'])}</div></div>
          </div>
        </div>"""
    if rtype in ("client", "supplier"):
        ptab = "clients" if rtype == "client" else "suppliers"
        p = con.execute(f"SELECT * FROM {ptab} WHERE id=?", (rid,)).fetchone()
        if not p or not p["active"]:
            return ""
        bal = client_balance(con, rid) if rtype == "client" else supplier_balance(con, rid)
        return f"""<div class="panel" style="margin-top:14px">
          <div class="row" style="justify-content:space-between;margin-bottom:10px">
            <h3>{icon("users", 18)} تفاصيل السجل المرتبط — {esc(p['name'])}</h3>
            <a class="btn blue sm" href="/{ptab}/{p['id']}">{icon("external", 14)} فتح السجل</a>
          </div>
          <div class="detail-grid">
            <div class="detail-kv"><div class="dk">الاسم</div><div class="dv">{esc(p['name'])}</div></div>
            <div class="detail-kv"><div class="dk">تليفون</div><div class="dv">{esc(p['phone'] or '—')}</div></div>
            <div class="detail-kv"><div class="dk">الرصيد الحالي:</div><div class="dv">{cur(bal)}</div></div>
          </div>
        </div>"""
    return ""


def activity_page(
    con, user, filter_user="", user_role="", module="", action_q="", severity="",
    status="", category="", dfrom="", dto="", q="", page=1, rec_filter="", msg="", err="",
):
    if not can(user, "activity"):
        return layout("غير مسموح", '<div class="msg err"><span>صفحة غير مسموحة لحسابك</span></div>', user, "/activity", con=con)

    stats = asvc.audit_dashboard_stats(con)
    alerts = asvc.list_security_alerts(con)
    rows, total_cnt, page, total_pages = asvc.list_activity(
        con, filter_user=filter_user, user_role=user_role, module=module,
        action_q=action_q, severity=severity, status=status, category=category,
        dfrom=dfrom, dto=dto, q=q, rec_filter=rec_filter, page=page, per_page=40,
    )

    kpis = f"""
    <div class="cards">
      <div class="card kpi"><div class="ico b">{icon("clock", 20)}</div><div class="txt"><div class="v b">{stats['total']}</div><div class="k">إجمالي الحركات</div></div></div>
      <div class="card kpi"><div class="ico g">{icon("calendar", 20)}</div><div class="txt"><div class="v g">{stats['today']}</div><div class="k">حركات اليوم</div></div></div>
      <div class="card kpi"><div class="ico b">{icon("users", 20)}</div><div class="txt"><div class="v b">{stats['active_users_today']}</div><div class="k">المستخدمون النشطون اليوم</div></div></div>
      <div class="card kpi"><div class="ico g">{icon("shield", 20)}</div><div class="txt"><div class="v g">{stats['logins']}</div><div class="k">عمليات الدخول</div></div></div>
      <div class="card kpi"><div class="ico r">{icon("lock", 20)}</div><div class="txt"><div class="v r">{stats['failed_logins']}</div><div class="k">محاولات دخول فاشلة</div></div></div>
      <div class="card kpi"><div class="ico r">{icon("trash", 20)}</div><div class="txt"><div class="v r">{stats['deletions']}</div><div class="k">عمليات الحذف</div></div></div>
      <div class="card kpi"><div class="ico g">{icon("refresh", 20)}</div><div class="txt"><div class="v g">{stats['restorations']}</div><div class="k">السجلات المستعادة</div></div></div>
      <div class="card kpi"><div class="ico y">{icon("alert", 20)}</div><div class="txt"><div class="v y">{stats['sensitive']}</div><div class="k">عمليات حساسة</div></div></div>
      <div class="card kpi"><div class="ico r">{icon("bell", 20)}</div><div class="txt"><div class="v r">{stats['open_alerts']}</div><div class="k">تنبيهات الأمان المفتوحة</div></div></div>
    </div>
    """

    # Charts
    trend_data = [(d[5:], tot, fl) for d, tot, fl in stats["trend_14d"]]
    trend_svg = pan.dual_chart(trend_data, "النشاط الكلي", "دخول فاشل", width=680, height=185, label_every=2)
    max_mod = max((c for _, _, c in stats["by_module"]), default=1) or 1
    mod_bars = "".join(
        f'<div class="pulse-row"><div style="flex:1"><b>{esc(lbl)}</b><div class="bar-mini"><i style="width:{min(100, round(c*100/max_mod))}%"></i></div></div><span class="tag b">{c}</span></div>'
        for _, lbl, c in stats["by_module"]
    ) or '<div class="mut">لا توجد بيانات</div>'
    top_u_rows = [[esc(u2), str(c)] for u2, c in stats["top_users"]]
    top_a_rows = [[esc(ac), str(c)] for ac, c in stats["top_actions"]]

    charts_html = f"""
    <div class="dash-bento">
      <div class="panel"><h3>{icon("trend", 18)} النشاط خلال آخر 14 يوم واتجاه محاولات الدخول الفاشلة</h3>{trend_svg}</div>
      <div class="panel"><h3>{icon("chart", 18)} توزيع الحركات حسب القسم</h3><div class="pulse-list">{mod_bars}</div></div>
    </div>
    <div class="grid2">
      <div class="panel"><h3>{icon("users", 18)} أكثر المستخدمين نشاطاً</h3>{table(["المستخدم", "العمليات"], top_u_rows, "لا توجد بيانات")}</div>
      <div class="panel"><h3>{icon("zap", 18)} أكثر الحركات تكراراً</h3>{table(["العملية", "العدد"], top_a_rows, "لا توجد بيانات")}</div>
    </div>
    """

    # Security Alerts Section
    is_admin = user.get("role") == "admin"
    al_trs = []
    for al in alerts:
        sev_cls, sev_lbl = asvc.SEVERITY_LABELS.get(al["severity"], ("y", al["severity"]))
        st_cls = "r" if al["status"] == "open" else ("y" if al["status"] == "reviewed" else "g")
        st_lbl = {"open": "مفتوح", "reviewed": "تمت المراجعة", "resolved": "تمت المعالجة"}.get(al["status"], al["status"])
        act_al = ""
        if is_admin and al["status"] != "resolved":
            act_al = (
                f'<form class="inline" method="post" action="/activity/alerts/{al["id"]}/status">'
                f'<button class="btn blue sm" name="status" value="reviewed">مراجعة</button> '
                f'<button class="btn sm" name="status" value="resolved">إغلاق / معالجة</button></form>'
            )
        al_trs.append([
            f'<span class="tag {sev_cls}">{esc(sev_lbl)}</span>',
            f'<b>{esc(al["title"])}</b><div class="mut" style="font-size:12px">{esc(al["explanation"])}</div>'
            + (f'<div style="font-size:11.5px;color:var(--acc2);margin-top:2px">الإجراء المقترح: {esc(al["recommended_action"])}</div>' if al["recommended_action"] else ""),
            esc(al["username"] or "—"),
            esc(al["created_at"]),
            f'<span class="tag {st_cls}">{esc(st_lbl)}</span>',
            act_al,
        ])
    alerts_panel = f"""
    <div class="panel" id="alerts">
      <h3>{icon("shield", 18)} تنبيهات الأمان واكتشاف الأنشطة غير المعتادة ({len(alerts)})</h3>
      {table(["الخطورة", "نوع التنبيه والتفاصيل", "المستخدم", "الوقت", "الحالة", "الإجراء"], al_trs, "لا توجد تنبيهات أمنية حالياً — النظام مستقر")}
    </div>
    """

    # Filters
    names = [r["username"] for r in con.execute("SELECT DISTINCT username FROM activity WHERE username!='' ORDER BY username").fetchall()]
    mods = [r["module"] for r in con.execute("SELECT DISTINCT module FROM activity WHERE module!='' ORDER BY module").fetchall()]
    actions = [r["action"] for r in con.execute("SELECT DISTINCT action FROM activity WHERE action!='' ORDER BY action").fetchall()]
    u_opts = '<option value="">كل المستخدمين</option>' + "".join(f'<option value="{esc(n)}"{" selected" if n == filter_user else ""}>{esc(n)}</option>' for n in names)
    r_opts = '<option value="">كل الأدوار</option>' + "".join(f'<option value="{k}"{" selected" if k==user_role else ""}>{lbl}</option>' for k, lbl in [("admin", "مدير"), ("employee", "موظف")])
    m_opts = '<option value="">كل الأقسام</option>' + "".join(f'<option value="{esc(m)}"{" selected" if m == module else ""}>{esc(asvc.MODULE_LABELS.get(m, m))}</option>' for m in mods)
    a_opts = '<option value="">كل أنواع الحركة</option>' + "".join(f'<option value="{esc(ac)}"{" selected" if ac == action_q else ""}>{esc(ac)}</option>' for ac in actions)
    sev_opts = '<option value="">كل مستويات الأهمية</option>' + "".join(f'<option value="{k}"{" selected" if k==severity else ""}>{lbl}</option>' for k, (_, lbl) in asvc.SEVERITY_LABELS.items())
    st_opts = '<option value="">كل النتائج</option><option value="success"' + (' selected' if status == 'success' else '') + '>ناجحة</option><option value="failed"' + (' selected' if status == 'failed' else '') + '>فاشلة</option>'

    trs = []
    for a in rows:
        who = f'{esc(a["ename"])} ({esc(a["username"])})' if a["ename"] else esc(a["username"])
        mod_lbl = f'<span class="tag b">{esc(asvc.MODULE_LABELS.get(a["module"], a["module"]))}</span>' if a["module"] else '<span class="mut">—</span>'
        rec_lbl = f'{esc(a["record_type"])} #{a["record_id"]}' if a["record_id"] else "—"
        sev_v = (a["severity"] if "severity" in a.keys() and a["severity"] else "info")
        sev_cls, sev_txt = asvc.SEVERITY_LABELS.get(sev_v, ("b", sev_v))
        st_v = (a["status"] if "status" in a.keys() and a["status"] else "success")
        st_tag = '<span class="tag r">فاشلة</span>' if st_v == "failed" else '<span class="tag g">ناجحة</span>'
        cells = [
            f'<a href="/activity/{a["id"]}">#{a["id"]}</a>',
            esc(a["ts"]),
            who + (f'<div class="mut" style="font-size:11px">{esc(a["eff_role"])}</div>' if a["eff_role"] else ""),
            mod_lbl,
            esc(a["action"]),
            rec_lbl,
            f'<span class="tag {sev_cls}">{esc(sev_txt)}</span> {st_tag}',
            esc(a["details"]),
            f'<a class="btn blue sm" href="/activity/{a["id"]}">عرض التفاصيل</a>',
        ]
        trs.append((cells, f'data-href="/activity/{a["id"]}" class="row-link"'))

    pager_html = ""
    if total_pages > 1:
        qs_base = f"u={quote(filter_user)}&role={quote(user_role)}&module={quote(module)}&action={quote(action_q)}&sev={quote(severity)}&status={quote(status)}&from={quote(dfrom)}&to={quote(dto)}&q={quote(q)}"
        prev_l = f'<a class="btn gray sm" href="/activity?{qs_base}&page={page-1}">‹</a>' if page > 1 else ''
        next_l = f'<a class="btn gray sm" href="/activity?{qs_base}&page={page+1}">›</a>' if page < total_pages else ''
        pager_html = f'<div class="row" style="justify-content:center;margin-top:12px">{prev_l} <span class="mut">{page} / {total_pages} ({total_cnt})</span> {next_l}</div>'

    filter_panel = f"""<div class="panel"><h3>{icon("search", 18)} تصفية وبحث سجل التدقيق الشامل</h3>
    <form method="get" class="row">
      <select class="inp" name="u" style="width:auto">{u_opts}</select>
      <select class="inp" name="role" style="width:auto">{r_opts}</select>
      <select class="inp" name="module" style="width:auto">{m_opts}</select>
      <select class="inp" name="action" style="width:auto">{a_opts}</select>
      <select class="inp" name="sev" style="width:auto">{sev_opts}</select>
      <select class="inp" name="status" style="width:auto">{st_opts}</select>
      <input class="search-input" name="rec" value="{esc(rec_filter)}" placeholder="السجل (product #1...)" style="min-width:130px">
      <input class="search-input" name="q" value="{esc(q)}" placeholder="بحث بالوصف، المستخدم، أو رقم السجل...">
      <input class="inp" name="from" type="date" value="{esc(dfrom)}" title="من تاريخ" style="width:auto">
      <input class="inp" name="to" type="date" value="{esc(dto)}" title="إلى تاريخ" style="width:auto">
      <button class="btn gray sm">{icon("search", 15)} عرض</button>
    </form></div>"""

    err_html = f'<div class="msg err"><span>{esc(err)}</span></div>' if err else ""
    body = (
        err_html + kpis + charts_html + alerts_panel + filter_panel
        + table(["رقم", "الوقت", "المستخدم", "القسم / الوحدة", "الحركة", "السجل المتأثر", "الأهمية والنتيجة", "التفاصيل", ""], trs, "لا توجد حركات مسجلة بعد", 'data-server-paged="1"')
        + pager_html
    )
    return layout("مركز التدقيق ومراقبة النشاط", body, user, "/activity", msg, con=con)


def activity_detail(con, user, aid):
    can_audit_all = can(user, "activity")
    a = con.execute(
        """SELECT a.*, e.name ename, u.id uid, u.role urole FROM activity a
           LEFT JOIN employees e ON e.id=a.employee_id
           LEFT JOIN users u ON u.username=a.username
           WHERE a.id=?""",
        (aid,),
    ).fetchone()
    if not a:
        back = "/activity" if can_audit_all else "/profile?tab=activity"
        return layout("غير موجود", '<div class="msg err"><span>السجل غير موجود</span></div>', user, "/activity" if can_audit_all else "/profile", back_url=back, con=con)
    is_owner = (a["user_id"] == user.get("id")) or (a["username"] == user.get("username"))
    if not can_audit_all and not is_owner:
        return layout("غير مسموح", '<div class="msg err"><span>صفحة غير مسموحة لحسابك</span></div>', user, "/profile", back_url="/profile?tab=activity", con=con), 403

    ak = a.keys()
    rtype = a["record_type"] if "record_type" in ak else ""
    rid = a["record_id"] if "record_id" in ak else None
    state, target_url = record_state(con, rtype, rid)
    if state == "ok":
        rec_html = f'<a class="btn sm" href="{esc(target_url)}">{icon("external", 14)} فتح السجل ({esc(rtype)} #{rid})</a>'
    elif state == "trashed":
        rec_html = f'<a class="btn orange sm" href="{esc(target_url)}">{icon("trash", 14)} محذوف في سلة المحذوفات — عرض التفاصيل</a>'
    elif state == "missing":
        rec_html = f'<span class="tag r">السجل محذوف نهائياً ({esc(rtype)} #{rid})</span>'
    else:
        rec_html = esc((a["record_label"] if "record_label" in ak else "") or "—")

    old_d, new_d = {}, {}
    try:
        if a["old_values"]:
            old_d = json.loads(a["old_values"])
            if not isinstance(old_d, dict): old_d = {"القيمة": old_d}
    except ValueError:
        old_d = {"القيمة": a["old_values"]} if a["old_values"] else {}
    try:
        if a["new_values"]:
            new_d = json.loads(a["new_values"])
            if not isinstance(new_d, dict): new_d = {"القيمة": new_d}
    except ValueError:
        new_d = {"القيمة": a["new_values"]} if a["new_values"] else {}

    old_d = asvc.redact_data(old_d)
    new_d = asvc.redact_data(new_d)
    all_keys = list(dict.fromkeys(list(old_d.keys()) + list(new_d.keys())))
    if all_keys:
        diff_rows = [[esc(k), _fmt_act_val(old_d.get(k)), _fmt_act_val(new_d.get(k))] for k in all_keys]
        diff_html = table(["الحقل", "القيمة السابقة (قبل)", "القيمة الجديدة (بعد)"], diff_rows)
    else:
        diff_html = '<div class="mut">لم تُسجّل تغييرات حقول قبل/بعد لهذه العملية.</div>'

    emp_link = f'<a href="/employees/{a["employee_id"]}">{esc(a["ename"])} (#{a["employee_id"]})</a>' if a["employee_id"] and a["ename"] else "—"
    st_val = (a["status"] if "status" in ak and a["status"] else "success")
    st_tag = '<span class="tag r">فاشلة</span>' if st_val == "failed" else '<span class="tag g">ناجحة</span>'
    sev_val = (a["severity"] if "severity" in ak and a["severity"] else "info")
    sev_cls, sev_lbl = asvc.SEVERITY_LABELS.get(sev_val, ("b", sev_val))
    cat_val = (a["category"] if "category" in ak and a["category"] else "")
    cat_lbl = asvc.CATEGORY_LABELS.get(cat_val, cat_val or "—")
    rsn_val = (a["reason"] if "reason" in ak else "") or "—"
    ip_val = (a["ip_address"] if "ip_address" in ak else "") or "—"
    sid_val = (a["session_id"] if "session_id" in ak else "") or "—"
    ua_val = (a["user_agent"] if "user_agent" in ak else "") or "—"
    uid_val = (a["user_id"] if "user_id" in ak and a["user_id"] else a["uid"])
    urole_val = (a["user_role"] if "user_role" in ak and a["user_role"] else (a["urole"] or "—"))
    rname_val = (a["record_label"] if "record_label" in ak and a["record_label"] else "") or (f"{rtype} #{rid}" if rid else "—")
    can_view_rel = can_audit_all or (rtype in ("product", "client", "supplier", "invoice", "payment", "expense", "employee") and can(user, rtype + "s"))
    rel_panel = _related_record_panel(con, rtype, rid) if (state == "ok" and can_view_rel) else ""
    back_href = "/activity" if can_audit_all else "/profile?tab=activity"
    back_lbl = "العودة لمركز التدقيق" if can_audit_all else "العودة إلى نشاطي"

    body = f"""<div class="panel">
      <div class="row" style="justify-content:space-between;margin-bottom:10px">
        <h3 style="margin:0">{icon("clock", 18)} {esc(a["action"])} — #{a["id"]}</h3>
        <span class="row"><span class="tag {sev_cls}">{esc(sev_lbl)}</span> {st_tag}</span>
      </div>
      <div class="detail-grid">
        <div class="detail-kv"><div class="dk">عنوان النشاط</div><div class="dv">{esc(a["action"])}</div></div>
        <div class="detail-kv"><div class="dk">تصنيف النشاط</div><div class="dv">{esc(cat_lbl)}</div></div>
        <div class="detail-kv"><div class="dk">المستخدم والدور</div><div class="dv">{esc(a["username"] or "—")} {f'(#{uid_val})' if uid_val else ''} · {esc(urole_val)}</div></div>
        <div class="detail-kv"><div class="dk">الموظف المرتبط</div><div class="dv">{emp_link}</div></div>
        <div class="detail-kv"><div class="dk">القسم / الوحدة</div><div class="dv">{esc(asvc.MODULE_LABELS.get(a["module"], a["module"]) or "—")}</div></div>
        <div class="detail-kv"><div class="dk">السجل المتأثر</div><div class="dv">{esc(rname_val)} {f'(#{rid})' if rid else ''}</div></div>
        <div class="detail-kv"><div class="dk">حالة السجل والانتقال</div><div class="dv">{rec_html}</div></div>
        <div class="detail-kv"><div class="dk">التاريخ والوقت الدقيق</div><div class="dv">{esc(a["ts"])}</div></div>
        <div class="detail-kv"><div class="dk">السبب / الملاحظات</div><div class="dv">{esc(rsn_val)}</div></div>
        <div class="detail-kv"><div class="dk">عنوان IP / الجلسة</div><div class="dv"><code>{esc(ip_val)}</code> · <code>{esc(sid_val)}</code></div></div>
        <div class="detail-kv" style="grid-column:1/-1"><div class="dk">معلومات الجهاز والمتصفح</div><div class="dv" style="font-size:12.5px">{esc(ua_val)}</div></div>
      </div>
      <div class="detail-kv" style="margin-bottom:14px"><div class="dk">التفاصيل</div><div class="dv">{esc(a["details"] or "—")}</div></div>
      <h4 style="margin:12px 0 8px;font-size:15px">مقارنة القيم (قبل وبعد التعديل)</h4>
      {diff_html}
      <div class="row noprint" style="margin-top:14px">
        <a class="btn gray sm" href="{back_href}">{back_lbl}</a>
      </div>
    </div>{rel_panel}"""
    return layout(f"تفاصيل الحركة #{a['id']}", body, user, "/activity" if can_audit_all else "/profile", back_url=back_href, con=con)
