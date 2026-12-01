# -*- coding: utf-8 -*-
"""المصروفات والموظفون والمرتبات والتقارير وسجل الحركات والمستخدمون والإعدادات"""
import json
from ui import layout, table, esc, icon, del_btn, bulk_toolbar
from db import money, num, today, cur, client_balance, supplier_balance, can, PERMS, DEFAULT_EMP_PERMS, record_state

def expenses_page(con, user, msg=""):
    month = today()[:7]
    rows = con.execute("SELECT * FROM expenses WHERE COALESCE(active,1)=1 ORDER BY date DESC, id DESC LIMIT 200").fetchall()
    month_total = con.execute("SELECT COALESCE(SUM(amount),0) s FROM expenses WHERE COALESCE(active,1)=1 AND date LIKE ?", (month + "%",)).fetchone()["s"]
    trs = [[
        f'<input type="checkbox" class="bulk-chk" data-bulk-group="expenses" value="{e["id"]}">',
        e["date"], esc(e["category"]), money(e["amount"]), esc(e["notes"]),
        del_btn(f"/expenses/{e['id']}/delete", f"{e['category']} ({money(e['amount'])})", "مصروف", "سيتم نقل المصروف إلى سلة المحذوفات.")
    ] for e in rows]
    body = f"""<div class="panel"><h3>إضافة مصروف</h3><form method="post" action="/expenses">
    <div class="grid3">
    <div class="field"><label>التاريخ</label><input name="date" type="date" value="{today()}"></div>
    <div class="field"><label>النوع</label><select name="category"><option>عام</option><option>نقل ومواصلات</option><option>إيجار</option><option>كهرباء ومياه</option><option>أدوات وتغليف</option><option>صيانة</option><option>أخرى</option></select></div>
    <div class="field"><label>المبلغ *</label><input name="amount" type="number" step="any" min="0" placeholder="أدخل المبلغ" required></div>
    </div>
    <div class="field"><label>ملاحظات</label><input name="notes"></div>
    <button class="btn">حفظ</button></form></div>
    <div class="card" style="max-width:260px;margin-bottom:14px"><div class="k">مصروفات الشهر الحالي</div><div class="v r">{money(month_total)}</div></div>"""
    body += bulk_toolbar("/expenses/bulk-delete", "مصروفات", "سيتم نقل المصروفات المحددة إلى سلة المحذوفات.", "نعم — قابل للاستعادة من مركز الاسترداد", table_id="expenses")
    chk_hdr = ("__raw__", '<input type="checkbox" class="bulk-all" data-bulk-group="expenses" title="تحديد الكل">')
    body += table([chk_hdr, "التاريخ", "النوع", "المبلغ", "ملاحظات", ""], trs, "لا توجد مصروفات بعد")
    return layout("المصروفات اليومية", body, user, "/expenses", msg, con=con)

def employees_page(con, user, msg=""):
    if not can(user, "employees"):
        eid = user.get("employee_id")
        if not eid:
            return layout("بياناتي", '<div class="msg err">حسابك غير مربوط بملف موظف - اطلب من المدير ربطه</div>', user, "/employees", con=con)
        return employee_view(con, user, eid, msg)
    rows = con.execute("SELECT * FROM employees WHERE active=1 ORDER BY name").fetchall()
    paid_map = {r["employee_id"]: r["s"] for r in con.execute("SELECT employee_id, COALESCE(SUM(amount),0) s FROM salary_payments GROUP BY employee_id").fetchall()}
    trs = []
    for e in rows:
        paid = paid_map.get(e["id"], 0.0)
        cells = [esc(e["name"]), esc(e["role"]), esc(e["phone"]), money(e["salary"]), money(paid),
                 f'<span class="row" style="gap:6px;flex-wrap:nowrap"><a class="btn gray sm" href="/employees/{e["id"]}">كشف</a> '
                 + del_btn(f"/employees/{e['id']}/delete", e["name"], "موظف", "سيتم أرشفة ملف الموظف ونقله إلى سلة المحذوفات مع الحفاظ على سجل المرتبات والحضور.") + '</span>']
        trs.append((cells, f'data-href="/employees/{e["id"]}" class="row-link"'))
    body = """<div class="row" style="margin-bottom:14px"><a class="btn" href="/employees/new">+ موظف جديد</a></div>"""
    body += table(["الموظف", "الوظيفة", "تليفون", "المرتب الشهري", "إجمالي المدفوع", ""], trs, "لا يوجد موظفون بعد")
    return layout("الموظفون والمرتبات", body, user, "/employees", msg, con=con)

def employee_form(user, error="", e=None):
    v = (lambda k, d="": esc(e[k] if e and k in e.keys() and e[k] is not None else d))
    action = f"/employees/{e['id']}/edit" if e else "/employees/new"
    title = "تعديل بيانات موظف" if e else "موظف جديد"
    jrole = v("job_role", "sales")
    jr_opts = "".join(
        f'<option value="{k}"{" selected" if jrole == k else ""}>{lbl}</option>'
        for k, lbl in [("sales", "مبيعات (Sales)"), ("warehouse", "مخازن (Warehouse)"), ("support", "دعم ومتابعة (Support)"), ("admin", "إدارة (Admin)")]
    )
    body = f"""<div class="panel"><h3>{title}</h3>
    {'<div class="msg err">'+esc(error)+'</div>' if error else ''}
    <form method="post" action="{action}"><div class="grid2">
    <div class="field"><label>الاسم *</label><input name="name" value="{v('name')}" required></div>
    <div class="field"><label>الوظيفة</label><input name="role" value="{v('role')}"></div>
    <div class="field"><label>القسم</label><input name="department" value="{v('department')}" placeholder="المبيعات / المخازن"></div>
    <div class="field"><label>الدور القياسي (KPI)</label><select name="job_role">{jr_opts}</select></div>
    <div class="field"><label>تليفون</label><input name="phone" value="{v('phone')}"></div>
    <div class="field"><label>المرتب الشهري</label><input name="salary" type="number" step="any" min="0" value="{v('salary', '')}" placeholder="أدخل المرتب"></div>
    <div class="field"><label>تاريخ التعيين</label><input name="hired" type="date" value="{v('hired', today())}"></div>
    <div class="field"><label>رصيد الإجازات (يوم)</label><input name="leave_balance" type="number" step="0.5" min="0" value="{v('leave_balance', '')}" placeholder="21"></div>
    <div class="field"><label>رمز PIN للحضور (اختياري)</label><input name="pin_code" value="{v('pin_code')}" placeholder="مثال: 1234"></div>
    <div class="field"><label>ملاحظات</label><input name="notes" value="{v('notes')}"></div></div>
    <button class="btn">حفظ</button> <a class="btn gray" href="/employees">رجوع</a></form></div>"""
    return layout(title, body, user, "/employees", back_url="/employees")

def employee_view(con, user, eid, msg=""):
    e = con.execute("SELECT * FROM employees WHERE id=?", (eid,)).fetchone()
    if not e:
        return layout("غير موجود", '<div class="msg err">الموظف غير موجود</div>', user, "/employees", back_url="/employees", con=con)
    full = can(user, "employees")
    if not full and user.get("employee_id") != eid:
        return layout("غير مسموح", '<div class="msg err">صفحة غير مسموحة لحسابك</div>', user, con=con)
    pays = con.execute("SELECT * FROM salary_payments WHERE employee_id=? ORDER BY date DESC, id DESC", (eid,)).fetchall()
    total = sum(p["amount"] for p in pays)
    rows = [[p["date"], esc(p["month"]), money(p["amount"]), esc(p["notes"]),
             del_btn(f"/employees/{eid}/payments/{p['id']}/delete", f"دفعة {p['month'] or p['date']} ({money(p['amount'])})", "دفعة مرتب", "سيتم حذف دفعة المرتب نهائياً.", "حذف نهائي لا يمكن التراجع عنه", label="") if full else ""] for p in pays]
    ek = e.keys()
    dept = e["department"] if "department" in ek and e["department"] else "—"
    lbal = e["leave_balance"] if "leave_balance" in ek and e["leave_balance"] is not None else 21
    edit_btn = f'<a class="btn blue sm" href="/employees/{eid}/edit">تعديل البيانات</a>' if full else ""
    del_emp = del_btn(f"/employees/{eid}/delete", e["name"], "موظف", "سيتم أرشفة ملف الموظف ونقله إلى سلة المحذوفات مع الحفاظ على سجل المرتبات والحضور.") if full else ""
    body = f"""<div class="panel"><div class="row" style="justify-content:space-between"><h3>{esc(e['name'])}</h3><span class="row">{edit_btn} {del_emp}</span></div>
    <div class="mut">الوظيفة: {esc(e['role'])} | القسم: {esc(dept)} | تليفون: {esc(e['phone'])} | رصيد الإجازات: {lbal} يوم | المرتب: {money(e['salary'])} | إجمالي المدفوع: {money(total)}</div></div>"""
    if full:
        sal_prefill = money(e['salary']).replace(',', '') if (e['salary'] is not None and float(e['salary']) > 0) else ""
        body += f"""<div class="panel"><h3>صرف مرتب / دفعة</h3><form method="post" action="/employees/{eid}/pay"><div class="grid3">
    <div class="field"><label>المبلغ *</label><input name="amount" type="number" step="any" min="0" value="{sal_prefill}" placeholder="أدخل المبلغ" required></div>
    <div class="field"><label>عن شهر</label><input name="month" placeholder="مثال: 2026-11"></div>
    <div class="field"><label>التاريخ</label><input name="date" type="date" value="{today()}"></div></div>
    <div class="field"><label>ملاحظات</label><input name="notes"></div>
    <button class="btn">صرف</button> <a class="btn gray" href="/employees">رجوع</a></form></div>"""
    if user.get("role") == "admin" and "user_id" in ek and e["user_id"]:
        body += f"""<div class="panel"><h3>{icon("lock", 18)} إدارة كلمة مرور حساب الموظف</h3>
    <form method="post" action="/employees/{eid}/password"><div class="grid2">
    <div class="field"><label>كلمة السر الجديدة *</label><div class="pw-wrap"><input name="new_password" type="password" required autocomplete="new-password" placeholder="أدخل كلمة السر الجديدة"><button type="button" class="pw-eye" onclick="togglePw(this)">{icon("eye", 16)}</button></div></div>
    <div class="field"><label>تأكيد كلمة السر *</label><div class="pw-wrap"><input name="confirm_password" type="password" required autocomplete="new-password" placeholder="أعد إدخال كلمة السر"><button type="button" class="pw-eye" onclick="togglePw(this)">{icon("eye", 16)}</button></div></div>
    </div><button class="btn blue sm">{icon("shield", 14)} تحديث كلمة سر الموظف</button></form></div>"""
    body += '<div class="panel"><h3>المدفوعات السابقة</h3>' + table(["التاريخ", "عن شهر", "المبلغ", "ملاحظات", ""], rows, "لا توجد مدفوعات") + "</div>"
    return layout("كشف موظف" if full else "بياناتي كموظف", body, user, "/employees", msg, back_url="/employees" if full else "/", con=con)

def reports_page(con, user, month="", period="month"):
    import datetime as _dt
    month = month or today()[:7]
    if period == "day":
        cond, prm, lbl = "= ?", today(), "اليوم"
    elif period == "week":
        cond, prm, lbl = ">= ?", (_dt.date.today() - _dt.timedelta(days=6)).isoformat(), "آخر 7 أيام"
    else:
        period = "month"
        cond, prm, lbl = "LIKE ?", month + "%", "الشهر"
    sales = con.execute(f"SELECT COALESCE(SUM(total),0) s, COUNT(*) c FROM invoices WHERE kind='sale' AND status NOT IN ('returned','cancelled') AND date {cond}", (prm,)).fetchone()
    purchases = con.execute(f"SELECT COALESCE(SUM(total),0) s FROM invoices WHERE kind='purchase' AND status NOT IN ('returned','cancelled') AND date {cond}", (prm,)).fetchone()["s"]
    profit = con.execute(f"""SELECT COALESCE(SUM((i.price-i.cost)*i.qty),0) s FROM invoice_items i
        JOIN invoices v ON v.id=i.invoice_id WHERE v.kind='sale' AND v.status NOT IN ('returned','cancelled') AND v.date {cond}""", (prm,)).fetchone()["s"]
    exp = con.execute(f"SELECT COALESCE(SUM(amount),0) s FROM expenses WHERE COALESCE(active,1)=1 AND date {cond}", (prm,)).fetchone()["s"]
    sal = con.execute(f"SELECT COALESCE(SUM(amount),0) s FROM salary_payments WHERE date {cond}", (prm,)).fetchone()["s"]
    collected = con.execute(f"SELECT COALESCE(SUM(amount),0) s FROM payments WHERE direction='collect' AND date {cond}", (prm,)).fetchone()["s"]
    paid_out = con.execute(f"SELECT COALESCE(SUM(amount),0) s FROM payments WHERE direction='pay' AND date {cond}", (prm,)).fetchone()["s"]
    net = profit - exp - sal
    daily = con.execute(f"""SELECT date, COALESCE(SUM(total),0) s FROM invoices WHERE kind='sale' AND status NOT IN ('returned','cancelled') AND date {cond}
        GROUP BY date ORDER BY date DESC""", (prm,)).fetchall()
    best = con.execute(f"""SELECT i.name, SUM(i.qty) q, SUM(i.qty*i.price) tot, SUM((i.price-i.cost)*i.qty) prof
        FROM invoice_items i JOIN invoices v ON v.id=i.invoice_id WHERE v.kind='sale' AND v.status NOT IN ('returned','cancelled') AND v.date {cond}
        GROUP BY i.name ORDER BY q DESC LIMIT 15""", (prm,)).fetchall()
    stagnant = con.execute("""SELECT p.* FROM products p WHERE p.active=1 AND p.stock>0 AND NOT EXISTS
        (SELECT 1 FROM invoice_items i JOIN invoices v ON v.id=i.invoice_id
         WHERE i.product_id=p.id AND v.kind='sale' AND v.status NOT IN ('returned','cancelled') AND v.date >= date('now','-30 day'))""").fetchall()
    top_clients = con.execute(f"""SELECT c.name, SUM(v.total) tot FROM invoices v JOIN clients c ON c.id=v.party_id
        WHERE v.kind='sale' AND v.status NOT IN ('returned','cancelled') AND v.date {cond} GROUP BY c.id ORDER BY tot DESC LIMIT 10""", (prm,)).fetchall()
    top_suppliers = con.execute(f"""SELECT s.name, SUM(v.total) tot FROM invoices v JOIN suppliers s ON s.id=v.party_id
        WHERE v.kind='purchase' AND v.status NOT IN ('returned','cancelled') AND v.date {cond} GROUP BY s.id ORDER BY tot DESC LIMIT 10""", (prm,)).fetchall()
    price_cmp = con.execute("""SELECT i.name, s.name sname, i.price FROM invoice_items i
        JOIN invoices v ON v.id=i.invoice_id JOIN suppliers s ON s.id=v.party_id
        WHERE v.kind='purchase' AND i.name IN (
          SELECT i2.name FROM invoice_items i2 JOIN invoices v2 ON v2.id=i2.invoice_id
          WHERE v2.kind='purchase' GROUP BY i2.name HAVING COUNT(DISTINCT v2.party_id) > 1)
        ORDER BY i.name, i.price""").fetchall()
    cmp_map = {}
    for r in price_cmp:
        cmp_map.setdefault(r["name"], []).append((r["sname"], r["price"]))
    cmp_rows = []
    for name, lst in cmp_map.items():
        prices = [p for _, p in lst]
        cheapest = min(lst, key=lambda x: x[1])
        detail = "، ".join(f"{esc(n)}: {cur(p)}" for n, p in lst)
        cmp_rows.append([esc(name), detail, f'<span class="tag g">{esc(cheapest[0])} ({cur(cheapest[1])})</span>',
                         cur(max(prices) - min(prices))])

    def plink(p, t):
        c = "btn sm" if period == p else "btn gray sm"
        return f'<a class="{c}" href="/reports?period={p}&month={month}">{t}</a>'
    body = f"""<div class="row" style="margin-bottom:14px">
    <span class="tabbar">{plink("day", "اليوم")} {plink("week", "آخر 7 أيام")} {plink("month", "الشهر")}</span>
    <form class="inline" method="get"><input type="hidden" name="period" value="month"><input type="month" name="month" value="{month}"> <button class="btn gray sm">عرض</button></form></div>
    <div class="cards">
    <div class="card"><div class="k">مبيعات {lbl} ({sales['c']} فاتورة)</div><div class="v g">{cur(sales['s'])}</div></div>
    <div class="card"><div class="k">مشتريات {lbl}</div><div class="v b">{cur(purchases)}</div></div>
    <div class="card"><div class="k">إجمالي الربح (بالتكلفة الفعلية)</div><div class="v g">{cur(profit)}</div></div>
    <div class="card"><div class="k">المصروفات</div><div class="v r">{cur(exp)}</div></div>
    <div class="card"><div class="k">المرتبات المصروفة</div><div class="v r">{cur(sal)}</div></div>
    <div class="card"><div class="k">صافي الربح (بعد المصروفات والمرتبات)</div><div class="v {'g' if net>=0 else 'r'}">{cur(net)}</div></div>
    <div class="card"><div class="k">التحصيلات من العملاء</div><div class="v b">{cur(collected)}</div></div>
    <div class="card"><div class="k">المدفوع للموردين</div><div class="v y">{cur(paid_out)}</div></div></div>"""
    body += '<div class="panel"><h3>📅 التحليل اليومي للمبيعات</h3>' + table(["اليوم", "المبيعات"], [[d["date"], cur(d["s"])] for d in daily], "لا توجد مبيعات هذا الشهر") + "</div>"
    body += '<div class="grid2"><div>'
    body += f'<div class="panel"><h3>{icon("flame", 18)} الأكثر مبيعاً</h3>' + table(["المنتج", "الكمية", "البيع", "الربح"], [[esc(b["name"]), money(num(b["q"])), cur(b["tot"]), cur(b["prof"])] for b in best], "لا توجد مبيعات") + "</div>"
    body += f'<div class="panel"><h3>{icon("snow", 18)} الراكد (لم يُبع منذ 30 يوم)</h3>' + table(["المنتج", "المخزون"], [[esc(s["name"]), money(num(s["stock"]))] for s in stagnant], "لا يوجد") + "</div></div><div>"
    body += f'<div class="panel"><h3>{icon("trophy", 18)} أكثر العملاء طلباً</h3>' + table(["العميل", "المشتريات"], [[esc(c["name"]), cur(c["tot"])] for c in top_clients], "لا يوجد") + "</div>"
    body += f'<div class="panel"><h3>{icon("truck", 18)} أكثر الموردين تعاملاً</h3>' + table(["المورد", "مشترياتنا منه"], [[esc(s["name"]), cur(s["tot"])] for s in top_suppliers], "لا يوجد") + "</div></div></div>"
    body += '<div class="panel"><h3>⚖️ مقارنة أسعار الموردين (منتج مشترك لأكثر من مورد)</h3>' + table(["المنتج", "الأسعار", "الأرخص", "فرق السعر"], cmp_rows, "لا يوجد منتج مشترك بين أكثر من مورد بعد") + "</div>"
    return layout("التقارير والتحليل", body, user, "/reports", con=con)

def activity_page(con, user, filter_user="", module="", action_q="", dfrom="", dto="", q="", page=1, rec_filter=""):
    conds, args = [], []
    if filter_user:
        conds.append("a.username=?"); args.append(filter_user)
    if module:
        conds.append("a.module=?"); args.append(module)
    if action_q:
        conds.append("a.action=?"); args.append(action_q)
    if rec_filter:
        conds.append("(COALESCE(a.record_type,'') LIKE ? OR (COALESCE(a.record_type,'') || ' #' || COALESCE(CAST(a.record_id AS TEXT),'')) LIKE ?)")
        args += ["%" + rec_filter + "%", "%" + rec_filter + "%"]
    if dfrom:
        conds.append("substr(a.ts,1,10) >= ?"); args.append(dfrom)
    if dto:
        conds.append("substr(a.ts,1,10) <= ?"); args.append(dto)
    if q:
        conds.append("(a.username LIKE ? OR a.action LIKE ? OR a.details LIKE ? OR COALESCE(a.reason,'') LIKE ? OR COALESCE(e.name,'') LIKE ? OR (COALESCE(a.record_type,'') || ' #' || COALESCE(CAST(a.record_id AS TEXT),'')) LIKE ? OR a.new_values LIKE ? OR a.old_values LIKE ?)")
        args += ["%" + q + "%"] * 8
    where_sql = (" WHERE " + " AND ".join(conds)) if conds else ""
    per_page = 50
    page = max(1, int(page or 1))
    total_cnt = con.execute(f"SELECT COUNT(*) c FROM activity a LEFT JOIN employees e ON e.id=a.employee_id {where_sql}", args).fetchone()["c"]
    total_pages = max(1, (total_cnt + per_page - 1) // per_page)
    page = min(page, total_pages)
    offset = (page - 1) * per_page
    rows = con.execute(f"""SELECT a.*, e.name ename FROM activity a
        LEFT JOIN employees e ON e.id=a.employee_id
        {where_sql} ORDER BY a.id DESC LIMIT ? OFFSET ?""", (*args, per_page, offset)).fetchall()

    names = [r["username"] for r in con.execute("SELECT DISTINCT username FROM activity WHERE username!='' ORDER BY username").fetchall()]
    mods = [r["module"] for r in con.execute("SELECT DISTINCT module FROM activity WHERE module!='' ORDER BY module").fetchall()]
    actions = [r["action"] for r in con.execute("SELECT DISTINCT action FROM activity WHERE action!='' ORDER BY action").fetchall()]
    u_opts = '<option value="">كل الحركات</option>' + "".join(
        f'<option value="{esc(n)}"{" selected" if n == filter_user else ""}>{esc(n)}</option>' for n in names)
    m_opts = '<option value="">كل الأقسام</option>' + "".join(
        f'<option value="{esc(m)}"{" selected" if m == module else ""}>{esc(m)}</option>' for m in mods)
    a_opts = '<option value="">كل أنواع الحركة</option>' + "".join(
        f'<option value="{esc(ac)}"{" selected" if ac == action_q else ""}>{esc(ac)}</option>' for ac in actions)

    trs = []
    for a in rows:
        who = f'{esc(a["ename"])} ({esc(a["username"])})' if a["ename"] else esc(a["username"])
        mod_lbl = f'<span class="tag b">{esc(a["module"])}</span>' if a["module"] else '<span class="mut">—</span>'
        rec_lbl = f'{esc(a["record_type"])} #{a["record_id"]}' if a["record_id"] else "—"
        cells = [
            f'<a href="/activity/{a["id"]}">#{a["id"]}</a>',
            esc(a["ts"]),
            who,
            mod_lbl,
            esc(a["action"]),
            rec_lbl,
            esc(a["details"]),
            f'<a class="btn blue sm" href="/activity/{a["id"]}">عرض التفاصيل</a>',
        ]
        trs.append((cells, f'data-href="/activity/{a["id"]}" class="row-link"'))

    from urllib.parse import quote
    pager_html = ""
    if total_pages > 1:
        qs_base = f"u={quote(filter_user)}&module={quote(module)}&action={quote(action_q)}&from={quote(dfrom)}&to={quote(dto)}&q={quote(q)}"
        prev_l = f'<a class="btn gray sm" href="/activity?{qs_base}&page={page-1}">‹</a>' if page > 1 else ''
        next_l = f'<a class="btn gray sm" href="/activity?{qs_base}&page={page+1}">›</a>' if page < total_pages else ''
        pager_html = f'<div class="row" style="justify-content:center;margin-top:12px">{prev_l} <span class="mut">{page} / {total_pages} ({total_cnt})</span> {next_l}</div>'

    body = f"""<div class="panel"><h3>{icon("clock", 18)} حركات كل مستخدم</h3>
    <form method="get" class="row">
      <select class="inp" name="u" style="width:auto">{u_opts}</select>
      <select class="inp" name="module" style="width:auto">{m_opts}</select>
      <select class="inp" name="action" style="width:auto">{a_opts}</select>
      <input class="search-input" name="rec" value="{esc(rec_filter)}" placeholder="السجل (invoice #1...)" style="min-width:140px">
      <input class="search-input" name="q" value="{esc(q)}" placeholder="بحث بالمستخدم أو السجل...">
      <input class="inp" name="from" type="date" value="{esc(dfrom)}" title="من تاريخ" style="width:auto">
      <input class="inp" name="to" type="date" value="{esc(dto)}" title="إلى تاريخ" style="width:auto">
      <button class="btn gray sm">{icon("search", 15)} عرض</button>
    </form></div>"""
    body += table(["رقم", "الوقت", "المستخدم", "القسم / الوحدة", "الحركة", "السجل المتأثر", "التفاصيل", ""], trs, "لا توجد حركات مسجلة بعد") + pager_html
    return layout("سجل الحركات", body, user, "/activity", con=con)

def _fmt_act_val(v):
    if v is None or v == "":
        return "—"
    if isinstance(v, list):
        if not v:
            return "—"
        if all(isinstance(x, dict) for x in v):
            parts = []
            for it in v:
                nm = esc(it.get("name", ""))
                qty = esc(it.get("qty", ""))
                un = esc(it.get("unit", ""))
                pr = esc(it.get("price", ""))
                tot = esc(it.get("total", ""))
                parts.append(f"• {nm}: {qty} {un} × {pr} = {tot}")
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
        party = con.execute(f"SELECT name, phone FROM {ptab} WHERE id=?", (v["party_id"],)).fetchone()
        items = con.execute("SELECT * FROM invoice_items WHERE invoice_id=? ORDER BY id", (rid,)).fetchall()
        pays = con.execute("SELECT * FROM payments WHERE invoice_id=? ORDER BY id", (rid,)).fetchall()
        irows = [[esc(it["name"]), f"{money(num(it['qty']))} {esc(it['unit'] or '')}", cur(it["price"]), cur((it["qty"] or 0) * (it["price"] or 0))] for it in items]
        methods = "، ".join(sorted(set(p["method"] for p in pays if p["method"]))) if pays else "—"
        rem = max(float(v["total"] or 0) - float(v["paid"] or 0), 0)
        return f"""<div class="panel" style="margin-top:14px">
          <div class="row" style="justify-content:space-between;margin-bottom:10px">
            <h3>{icon("receipt", 18)} تفاصيل السجل المرتبط — {'فاتورة بيع' if is_sale else 'فاتورة شراء'} #{v['id']}</h3>
            <a class="btn blue sm" href="/invoices/{v['id']}">{icon("external", 14)} فتح السجل</a>
          </div>
          <div class="detail-grid">
            <div class="detail-kv"><div class="dk">رقم الفاتورة</div><div class="dv">#{v['id']}</div></div>
            <div class="detail-kv"><div class="dk">{'العميل' if is_sale else 'المورد'}</div><div class="dv">{esc(party['name']) if party else '—'}</div></div>
            <div class="detail-kv"><div class="dk">التاريخ</div><div class="dv">{esc(v['date'])} ({esc(v['created_at'] or '')})</div></div>
            <div class="detail-kv"><div class="dk">الخصم</div><div class="dv">{cur(v['discount'])}</div></div>
            <div class="detail-kv"><div class="dk">الإجمالي</div><div class="dv" style="color:var(--acc)">{cur(v['total'])}</div></div>
            <div class="detail-kv"><div class="dk">المدفوع / الباقي</div><div class="dv">{cur(v['paid'])} / {cur(rem)} ({esc(methods)})</div></div>
          </div>
          {table(["الصنف", "الكمية", "السعر", "الإجمالي"], irows, "لا توجد أصناف")}
        </div>"""
    if rtype == "payment":
        p = con.execute("SELECT * FROM payments WHERE id=?", (rid,)).fetchone()
        if not p:
            return ""
        ptab = "clients" if p["party_kind"] == "client" else "suppliers"
        party = con.execute(f"SELECT name FROM {ptab} WHERE id=?", (p["party_id"],)).fetchone()
        inv_l = f'<a href="/invoices/{p["invoice_id"]}">#{p["invoice_id"]}</a>' if p["invoice_id"] else "—"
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
            <div class="detail-kv"><div class="dk">مرتبط بفاتورة</div><div class="dv">{inv_l}</div></div>
          </div>
        </div>"""
    if rtype == "product":
        p = con.execute("SELECT * FROM products WHERE id=?", (rid,)).fetchone()
        if not p:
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
        if not p:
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

def activity_detail(con, user, aid):
    a = con.execute("""SELECT a.*, e.name ename, u.id uid, u.role urole FROM activity a
        LEFT JOIN employees e ON e.id=a.employee_id
        LEFT JOIN users u ON u.username=a.username
        WHERE a.id=?""", (aid,)).fetchone()
    if not a:
        return layout("غير موجود", '<div class="msg err"><span>السجل غير موجود</span></div>', user, "/activity", back_url="/activity", con=con)
    rtype = a["record_type"] if "record_type" in a.keys() else ""
    rid = a["record_id"] if "record_id" in a.keys() else None
    state, target_url = record_state(con, rtype, rid)
    if state == "ok":
        rec_html = f'<a class="btn sm" href="{esc(target_url)}">{icon("external", 14)} فتح السجل ({esc(rtype)} #{rid})</a>'
    elif state == "missing":
        rec_html = f'<span class="tag r">السجل المرتبط لم يعد موجوداً ({esc(rtype)} #{rid})</span>'
    else:
        rec_html = '<span class="mut">—</span>'

    # Old vs New values comparison (strictly honest: never invent unrecorded history)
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

    all_keys = list(dict.fromkeys(list(old_d.keys()) + list(new_d.keys())))
    if all_keys:
        diff_rows = [[esc(k), _fmt_act_val(old_d.get(k)), _fmt_act_val(new_d.get(k))] for k in all_keys]
        diff_html = table(["الحقل", "قبل", "بعد"], diff_rows)
    else:
        diff_html = '<div class="mut">لم تُسجّل قيم قبل/بعد لهذه الحركة التاريخية</div>'

    emp_link = f'<a href="/employees/{a["employee_id"]}">{esc(a["ename"])} (#{a["employee_id"]})</a>' if a["employee_id"] and a["ename"] else (f'{esc(a["username"])} (ID: #{a["uid"]})' if a["uid"] else esc(a["username"]))
    st_val = (a["status"] if "status" in a.keys() and a["status"] else "success")
    rsn_val = (a["reason"] if "reason" in a.keys() else "") or "—"
    ip_val = (a["ip_address"] if "ip_address" in a.keys() else "") or "—"
    sid_val = (a["session_id"] if "session_id" in a.keys() else "") or "—"
    uid_val = (a["user_id"] if "user_id" in a.keys() and a["user_id"] else a["uid"])
    rel_panel = _related_record_panel(con, rtype, rid) if state == "ok" else ""
    body = f"""<div class="panel">
      <h3>{icon("clock", 18)} تفاصيل الحركة #{a["id"]} <span class="tag g">{esc(st_val)}</span></h3>
      <div class="detail-grid">
        <div class="detail-kv"><div class="dk">المستخدم</div><div class="dv">{esc(a["username"])} {f'(#{uid_val})' if uid_val else ''}{f' · {esc(a["urole"])}' if a["urole"] else ''}</div></div>
        <div class="detail-kv"><div class="dk">الموظف المرتبط</div><div class="dv">{emp_link}</div></div>
        <div class="detail-kv"><div class="dk">القسم / الوحدة</div><div class="dv">{esc(a["module"] or "—")}</div></div>
        <div class="detail-kv"><div class="dk">الحركة</div><div class="dv">{esc(a["action"])}</div></div>
        <div class="detail-kv"><div class="dk">الوقت والتاريخ</div><div class="dv">{esc(a["ts"])}</div></div>
        <div class="detail-kv"><div class="dk">السجل المتأثر</div><div class="dv">{rec_html}</div></div>
        <div class="detail-kv"><div class="dk">سبب التعديل / الحذف</div><div class="dv">{esc(rsn_val)}</div></div>
        <div class="detail-kv"><div class="dk">IP / الجلسة</div><div class="dv"><code>{esc(ip_val)}</code> · <code>{esc(sid_val)}</code></div></div>
      </div>
      <div class="detail-kv" style="margin-bottom:14px"><div class="dk">التفاصيل</div><div class="dv">{esc(a["details"] or "—")}</div></div>
      <h4 style="margin:12px 0 8px;font-size:15px">القيم السابقة / القيم الجديدة</h4>
      {diff_html}
      <div class="row noprint" style="margin-top:14px">
        <a class="btn gray sm" href="/activity">كل الحركات</a>
      </div>
    </div>{rel_panel}"""
    return layout(f"تفاصيل الحركة #{a['id']}", body, user, "/activity", back_url="/activity", con=con)

def _perms_of(u):
    try:
        return json.loads(u["perms"]) if u["perms"] else list(DEFAULT_EMP_PERMS)
    except ValueError:
        return list(DEFAULT_EMP_PERMS)

def _perm_chips(perms):
    if not perms:
        return '<span class="mut">بدون صلاحيات</span>'
    names = dict(PERMS)
    return " ".join(f'<span class="tag g" style="margin:1px">{esc(names.get(p, p))}</span>' for p in perms)

def _perm_boxes(checked):
    out = []
    for k, lbl in PERMS:
        on = "checked" if k in checked else ""
        out.append(f'<label class="permchip"><input type="checkbox" name="perms" value="{k}" {on}> {esc(lbl)}</label>')
    return '<div class="row" style="flex-wrap:wrap;gap:8px">' + "".join(out) + """</div>
    <div class="mut" style="margin-top:8px;font-size:12px"><a href="#" onclick="document.querySelectorAll('[name=perms]').forEach(function(c){c.checked=true});return false">اختار الكل</a> · <a href="#" onclick="document.querySelectorAll('[name=perms]').forEach(function(c){c.checked=false});return false">إلغاء الكل</a></div>"""

def _emp_opts(con, current_uid=None):
    emps = con.execute("SELECT id,name,user_id FROM employees WHERE active=1 ORDER BY name").fetchall()
    opts = ['<option value="">-- بدون ربط --</option>']
    for e in emps:
        sel = "selected" if current_uid and e["user_id"] == current_uid else ""
        opts.append(f'<option value="{e["id"]}" {sel}>{esc(e["name"])}</option>')
    return "".join(opts)

def users_page(con, user, msg=""):
    from urllib.parse import quote
    rows = con.execute("SELECT * FROM users WHERE COALESCE(active,1)=1 ORDER BY username").fetchall()
    emps = con.execute("SELECT id,name,user_id FROM employees WHERE active=1").fetchall()
    trs = []
    for u in rows:
        role_tag = '<span class="tag b">مدير</span>' if u["role"] == "admin" else '<span class="tag g">موظف</span>'
        chips = '<span class="tag b">كل الصلاحيات</span>' if u["role"] == "admin" else _perm_chips(_perms_of(u))
        linked = next((e["name"] for e in emps if e["user_id"] == u["id"]), "")
        act = (f'<a class="btn gray sm" href="/users/{u["id"]}/edit">تعديل الصلاحيات</a> '
               f'<a class="btn gray sm" href="/activity?u={quote(u["username"])}">الحركات</a> '
               f'<form class="inline" method="post" action="/users/{u["id"]}/reset-link" data-confirm="إنشاء رابط إعادة تعيين مؤقت لهذا المستخدم؟"><button class="btn orange sm">رابط استعادة</button></form> ')
        if u["id"] != user["id"]:
            act += del_btn(f"/users/{u['id']}/delete", u["username"], "مستخدم", "سيتم نقل حساب المستخدم إلى سلة المحذوفات وتعطيل تسجيل دخوله مع إمكانية استعادته.")
        trs.append([esc(u["username"]), role_tag, chips, esc(linked), esc(u["created_at"] or ""), act])
    boxes = _perm_boxes(DEFAULT_EMP_PERMS)
    body = f"""<div class="panel"><h3>إضافة مستخدم</h3><form method="post" action="/users"><div class="grid3">
    <div class="field"><label>اسم المستخدم *</label><input name="username" required></div>
    <div class="field"><label>كلمة السر *</label><input name="password" required></div>
    <div class="field"><label>الصلاحية</label><select name="role"><option value="employee">موظف - صلاحيات محددة</option><option value="admin">مدير (كل الصلاحيات)</option></select></div></div>
    <div class="field"><label>ربط بملف موظف (اختياري)</label><select name="employee_id">{_emp_opts(con)}</select></div>
    <div class="field"><label>الصلاحيات</label>{boxes}</div>
    <button class="btn">إضافة</button></form></div>"""
    body += table(["المستخدم", "النوع", "الصلاحيات الممنوحة", "ملف الموظف", "أُنشئ في", ""], trs)
    return layout("المستخدمون", body, user, "/users", msg, con=con)

def user_form(con, user, row):
    role = row["role"]
    perms = _perms_of(row)
    boxes = _perm_boxes(perms)
    body = f"""<div class="panel"><h3>تعديل مستخدم: {esc(row['username'])}</h3>
    <form method="post" action="/users/{row['id']}/edit"><div class="grid3">
    <div class="field"><label>الصلاحية</label><select name="role"><option value="employee" {'selected' if role != 'admin' else ''}>موظف - صلاحيات محددة</option><option value="admin" {'selected' if role == 'admin' else ''}>مدير (كل الصلاحيات)</option></select></div>
    <div class="field"><label>كلمة سر جديدة (اتركها فاضية لو مش عايز تغيير)</label><input name="password"></div>
    <div class="field"><label>ربط بملف موظف (اختياري)</label><select name="employee_id">{_emp_opts(con, row['id'])}</select></div></div>
    <div class="field"><label>الصلاحيات</label>{boxes}</div>
    <button class="btn">حفظ الصلاحيات</button> <a class="btn gray" href="/users">رجوع</a></form></div>"""
    return layout("تعديل مستخدم", body, user, "/users", back_url="/users", con=con)

def settings_page(con, user, msg=""):
    import db as _db
    cname = _db.get_setting(con, "company_name", "نظام الشركة")
    ctag = _db.get_setting(con, "company_tag", "تجارة جملة وتجزئة - مواد غذائية")
    caddr = _db.get_setting(con, "company_address", "")
    cphone = _db.get_setting(con, "company_phone", "")
    cemail = _db.get_setting(con, "company_email", "")
    cterms = _db.get_setting(con, "invoice_terms", "")
    smtp_host = _db.get_setting(con, "smtp_host", "")
    smtp_port = _db.get_setting(con, "smtp_port", "587")
    smtp_user = _db.get_setting(con, "smtp_user", "")
    smtp_from = _db.get_setting(con, "smtp_from", "")
    wh_url = _db.get_setting(con, "reminder_webhook_url", "")
    is_admin = can(user, "settings")
    body = ""
    av_src = f"/api/users/{user['id']}/avatar?v={esc((user.get('avatar') or '')[:12])}"
    body += f"""<div class="panel"><h3>{icon("badge", 18)} صورة الملف الشخصي</h3>
    <div class="profile-av-box">
      <img id="my_avatar_img" class="profile-av-lg" src="{av_src}" alt="{esc(user['username'])}">
      <div class="row" style="flex-direction:column;align-items:flex-start;gap:8px">
        <div class="mut" style="font-size:13px">تظهر صورتك في المحادثات والفريق والملف الشخصي (يتم ضغطها تلقائياً).</div>
        <div class="row">
          <label class="btn blue sm" style="cursor:pointer">{icon("image", 15)} <span>تغيير الصورة</span><input type="file" accept="image/png,image/jpeg,image/webp,image/gif" style="display:none" onchange="uploadMyAvatar(this)"></label>
          <button type="button" class="btn gray sm" onclick="removeMyAvatar()">{icon("trash", 14)} <span>حذف الصورة</span></button>
        </div>
      </div>
    </div></div>
    <script>
    function uploadMyAvatar(inp){{
     var f=inp.files&&inp.files[0];if(!f)return;
     var fd=new FormData();fd.append('action','upload');fd.append('avatar',f);
     fetch('/api/profile/avatar',{{method:'POST',body:fd}}).then(function(r){{return r.json();}}).then(function(d){{
      if(d&&d.ok){{
       document.getElementById('my_avatar_img').src=d.avatar_url+'&t='+Date.now();
       var sa=document.querySelector('.side-avatar img');if(sa)sa.src=d.avatar_url+'&t='+Date.now();
       showToast('تم الحفظ','ok');
      }}else{{showToast((d&&d.error)||'Error','err');}}
     }});
    }}
    function removeMyAvatar(){{
     fetch('/api/profile/avatar',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{action:'remove'}})}}).then(function(r){{return r.json();}}).then(function(d){{
      if(d&&d.ok){{
       document.getElementById('my_avatar_img').src=d.avatar_url+'?t='+Date.now();
       var sa=document.querySelector('.side-avatar img');if(sa)sa.src=d.avatar_url+'?t='+Date.now();
       showToast('تم الحذف','ok');
      }}
     }});
    }}
    </script>"""
    if is_admin:
        body += f"""<div class="panel"><h3>{icon("gear", 18)} إعدادات الفواتير والطباعة</h3>
    <form method="post" action="/settings/company"><div class="grid2">
    <div class="field"><label>اسم الشركة (يظهر في القائمة والفواتير)</label><input name="company_name" value="{esc(cname)}" required></div>
    <div class="field"><label>الوصف / النشاط</label><input name="company_tag" value="{esc(ctag)}"></div>
    <div class="field"><label>عنوان الشركة</label><input name="company_address" value="{esc(caddr)}"></div>
    <div class="field"><label>تليفون الشركة</label><input name="company_phone" value="{esc(cphone)}"></div>
    <div class="field"><label>بريد الشركة</label><input name="company_email" type="email" value="{esc(cemail)}"></div>
    <div class="field"><label>شروط الفاتورة</label><input name="invoice_terms" value="{esc(cterms)}"></div>
    </div>
    <button class="btn">{icon("pencil", 15)} حفظ البيانات</button></form></div>

    <div class="panel"><h3>{icon("bell", 18)} إعدادات قنوات التذكير (SMTP / Webhook)</h3>
    <form method="post" action="/settings/reminders"><div class="grid3">
    <div class="field"><label>خادم البريد</label><input name="smtp_host" value="{esc(smtp_host)}" placeholder="smtp.gmail.com"></div>
    <div class="field"><label>منفذ البريد</label><input name="smtp_port" value="{esc(smtp_port)}"></div>
    <div class="field"><label>مستخدم البريد</label><input name="smtp_user" value="{esc(smtp_user)}"></div>
    <div class="field"><label>كلمة سر البريد</label><input name="smtp_pass" type="password" placeholder="اتركها فارغة للإبقاء على المحفوظة"></div>
    <div class="field"><label>البريد الإلكتروني (From)</label><input name="smtp_from" value="{esc(smtp_from)}"></div>
    <div class="field"><label>رابط بوابة الرسائل</label><input name="reminder_webhook_url" value="{esc(wh_url)}" placeholder="https://..."></div>
    </div>
    <button class="btn blue">{icon("check", 15)} حفظ قنوات التذكير</button></form></div>"""

    if user.get("role") == "admin":
        body += f"""<div class="panel"><h3>تغيير كلمة السر</h3>
    <form method="post" action="/settings"><div class="grid3">
    <div class="field"><label>كلمة السر الحالية *</label><input name="current" type="password" required></div>
    <div class="field"><label>الجديدة *</label><input name="new" type="password" required></div>
    <div class="field"><label>تأكيد الجديدة *</label><input name="confirm" type="password" required></div></div>
    <button class="btn">تغيير</button></form></div>"""
    if is_admin:
        body += f"""<div class="panel"><h3>النسخ الاحتياطي</h3>
        <p class="mut" style="margin-bottom:10px">النظام بياخد نسخة احتياطية تلقائية كل ما يشتغل، وبتحفظ في فولدر <b>data/backups</b>. تقدر كمان تاخد نسخة دلوقتي أو تنزل قاعدة البيانات كاملة.</p>
        <div class="row"><form class="inline" method="post" action="/settings/backup"><button class="btn">{icon("box", 16)} نسخة احتياطية الآن</button></form>
        <a class="btn blue" href="/export/all">{icon("download", 16)} تنزيل كل الداتا Excel</a></div></div>"""
    if user.get("role") == "admin":
        body += f"""<div class="panel" style="border-color:rgba(239,68,68,.45)">
        <h3>{icon("alert", 18)} إعادة تعيين بيانات النظام (System Data Reset)</h3>
        <p class="mut" style="margin-bottom:12px">مسح بيانات العمل بشكل انتقائي أو كامل للبدء من الصفر مع الحفاظ على التطبيق والإعدادات وحساب المدير وأخذ نسخة احتياطية موثقة قبل التنفيذ.</p>
        <a class="btn red" href="/settings/reset">{icon("trash", 15)} فتح صفحة إعادة تعيين بيانات النظام</a>
        </div>"""
    return layout("الإعدادات", body, user, "/settings", msg, con=con)
