# -*- coding: utf-8 -*-
"""اسأل نظامك (Ask Your Business): محرك بحث ذكي ثنائي اللغة على قاعدة البيانات الفعلية مع احترام الصلاحيات"""
import re, datetime as _dt
from ui import layout, table, esc, icon
import db
from db import money, num, today, cur, can, clients_balances_map

_EXAMPLES = [
    "أعلى 10 منتجات مبيعاً هذا الشهر",
    "إجمالي مديونية العملاء",
    "الفواتير غير المسددة أو المتأخرة",
    "أعلى موظف مبيعاً هذا الشهر",
    "المنتجات التي قاربت على النفاد",
    "مقارنة مبيعات هذا الشهر بالشهر السابق",
    "عملاء اشتروا أكثر من 20000 ولم يشتروا آخر 60 يوم",
    "العملاء الأكثر مرتجعات",
]

def _extract_nums(q):
    return [float(x.replace(",", "")) for x in re.findall(r"\d+(?:[.,]\d+)?", q)]

def _run_business_query(con, user, query):
    q = (query or "").strip()
    ql = q.lower()
    t = today()
    month_cur = t[:7]
    d_today = _dt.date.today()
    prev_m_dt = (d_today.replace(day=1) - _dt.timedelta(days=1))
    month_prev = prev_m_dt.strftime("%Y-%m")
    nums = _extract_nums(q)

    # Audit log for privacy compliance
    db.log(con, user["username"], "بحث ذكي في بيانات النظام", q[:120], link="/ask", module="ai_search",
           new_values={"query": q})
    con.commit()

    # Safety: refuse mutation queries
    if any(w in ql for w in ["delete ", "drop ", "update ", "احذف", "امسح", "عدل ", "ادفع", "سدد"]):
        return {
            "title": "عملية غير مسموحة",
            "criteria": "المساعد الذكي للعرض والتحليل فقط ولا ينفذ حذفاً أو تعديلات مالية.",
            "range": "—",
            "summary": "لا يمكن تنفيذ عمليات حذف أو تعديل مالي من البحث الذكي. استخدم الشاشات المخصصة مع الصلاحيات المناسبة.",
            "headers": [], "rows": [],
        }

    # 1. Inactive high-value customers (e.g., > 20,000 and not purchased in last 60 days)
    if (("عميل" in ql or "عملاء" in ql or "customer" in ql) and ("لم يشت" in ql or "لم يشتر" in ql or "haven't purchased" in ql or "not purchased" in ql or "منقطع" in ql or "غير نشط" in ql)):
        if not can(user, "clients") or not can(user, "reports"):
            return {"title": "غير مسموح", "criteria": "تتطلب صلاحية العملاء والتقارير", "range": "—", "summary": "صلاحيتك الحالية لا تسمح بالاطلاع على إجماليات مبيعات العملاء.", "headers": [], "rows": []}
        min_amt = max([n for n in nums if n >= 500], default=20000)
        days_cut = int(next((n for n in nums if 1 <= n <= 365), 60))
        cut_date = (d_today - _dt.timedelta(days=days_cut)).isoformat()
        rows = con.execute("""
            SELECT c.id, c.name, c.phone, COALESCE(SUM(v.total),0) tot, MAX(v.date) last_dt, COUNT(v.id) cnt
            FROM clients c JOIN invoices v ON v.party_id=c.id
            WHERE c.active=1 AND v.kind='sale' AND v.status NOT IN ('returned','cancelled')
            GROUP BY c.id
            HAVING tot >= ? AND last_dt < ?
            ORDER BY tot DESC LIMIT 50
        """, (min_amt, cut_date)).fetchall()
        return {
            "title": f"عملاء تجاوزت مشترياتهم {money(min_amt)} ولم يشتروا منذ {days_cut} يوم",
            "criteria": f"مجموع فواتير البيع النشطة ≥ {cur(min_amt)} وآخر فاتورة قبل {cut_date}",
            "range": f"حتى {t}",
            "summary": f"تم العثور على {len(rows)} عميل مطابق للمعايير." if rows else "لا توجد بيانات كافية أو لا يوجد عملاء مطابقون حالياً في قاعدة البيانات.",
            "headers": ["العميل", "التليفون", "إجمالي المشتريات", "عدد الفواتير", "آخر شراء"],
            "rows": [[f'<a href="/clients/{r["id"]}">{esc(r["name"])}</a>', esc(r["phone"] or "—"), cur(r["tot"]), str(r["cnt"]), esc(r["last_dt"])] for r in rows],
        }

    # 2. Customers with frequent returns
    if "مرتجع" in ql or "مرتجعات" in ql or "return" in ql:
        if not can(user, "clients") or not can(user, "invoices"):
            return {"title": "غير مسموح", "criteria": "تتطلب صلاحية العملاء والفواتير", "range": "—", "summary": "غير مسموح لحسابك بعرض تقارير المرتجعات.", "headers": [], "rows": []}
        rows = con.execute("""
            SELECT c.id, c.name, COUNT(v.id) rcnt, COALESCE(SUM(v.total),0) rtot
            FROM invoices v JOIN clients c ON c.id=v.party_id
            WHERE v.kind='sale' AND v.status IN ('returned','cancelled')
            GROUP BY c.id ORDER BY rcnt DESC, rtot DESC LIMIT 30
        """).fetchall()
        return {
            "title": "العملاء الأكثر مرتجعات / إلغاءات",
            "criteria": "حصر الفواتير بحالة مرتجع أو ملغاة لكل عميل",
            "range": "كامل السجل",
            "summary": f"عدد العملاء الذين لديهم مرتجعات: {len(rows)}." if rows else "لا توجد فواتير مرتجعة أو ملغاة مسجلة حتى الآن.",
            "headers": ["العميل", "عدد المرتجعات", "إجمالي القيمة"],
            "rows": [[f'<a href="/clients/{r["id"]}">{esc(r["name"])}</a>', str(r["rcnt"]), cur(r["rtot"])] for r in rows],
        }

    # 3. Top selling products
    if ("منتج" in ql or "المنتجات" in ql or "أصناف" in ql or "product" in ql or "best-selling" in ql or "أكثر مبيع" in ql or "مبيعاً" in ql) and ("نفاد" not in ql and "نواقص" not in ql and "minimum" not in ql and "low" not in ql):
        if not can(user, "products") and not can(user, "reports"):
            return {"title": "غير مسموح", "criteria": "تتطلب صلاحية المنتجات أو التقارير", "range": "—", "summary": "غير مسموح لحسابك.", "headers": [], "rows": []}
        lim = int(next((n for n in nums if 1 <= n <= 50), 10))
        use_month = ("شهر" in ql or "month" in ql)
        dcond = "AND v.date LIKE ?" if use_month else ""
        darg = (month_cur + "%",) if use_month else ()
        rows = con.execute(f"""
            SELECT i.product_id, i.name, SUM(i.qty) q, SUM(i.qty*i.price) tot
            FROM invoice_items i JOIN invoices v ON v.id=i.invoice_id
            WHERE v.kind='sale' AND v.status NOT IN ('returned','cancelled') {dcond}
            GROUP BY i.name ORDER BY q DESC LIMIT ?
        """, (*darg, lim)).fetchall()
        return {
            "title": f"أعلى {lim} منتجات مبيعاً" + (" هذا الشهر" if use_month else ""),
            "criteria": "ترتيب حسب إجمالي الكمية المباعة في فواتير البيع النشطة",
            "range": f"شهر {month_cur}" if use_month else "كامل الفترة",
            "summary": f"تم استخراج {len(rows)} صنف." if rows else "لا توجد مبيعات مسجلة في هذه الفترة.",
            "headers": ["المنتج", "الكمية المباعة", "إجمالي البيع"],
            "rows": [[(f'<a href="/products/{r["product_id"]}">{esc(r["name"])}</a>' if r["product_id"] else esc(r["name"])), money(num(r["q"])), cur(r["tot"])] for r in rows],
        }

    # 4. Low stock / minimum stock
    if "نفاد" in ql or "نواقص" in ql or "مخزون" in ql or "حد التنبيه" in ql or "minimum stock" in ql or "low stock" in ql:
        if not can(user, "products"):
            return {"title": "غير مسموح", "criteria": "تتطلب صلاحية المنتجات", "range": "—", "summary": "غير مسموح لحسابك.", "headers": [], "rows": []}
        rows = con.execute("""
            SELECT id, name, unit, stock, min_stock FROM products
            WHERE active=1 AND (stock <= min_stock OR stock <= min_stock * 1.25)
            ORDER BY stock ASC LIMIT 50
        """).fetchall()
        return {
            "title": "المنتجات التي وصلت أو اقتربت من حد التنبيه",
            "criteria": "المنتجات النشطة التي رصيدها ≤ 125% من حد التنبيه",
            "range": f"الرصيد الحالي بتاريخ {t}",
            "summary": f"يوجد {len(rows)} منتج يحتاج متابعة أو توريد." if rows else "جميع المنتجات الحالية فوق حد التنبيه.",
            "headers": ["المنتج", "المخزون الحالي", "حد التنبيه"],
            "rows": [[f'<a href="/products/{r["id"]}">{esc(r["name"])}</a>', f'{money(num(r["stock"]))} {esc(r["unit"])}', money(num(r["min_stock"]))] for r in rows],
        }

    # 5. Overdue / unpaid invoices
    if ("فاتور" in ql or "فواتير" in ql or "invoice" in ql) and ("متأخر" in ql or "غير مسدد" in ql or "غير مدفوع" in ql or "overdue" in ql or "unpaid" in ql):
        if not can(user, "invoices"):
            return {"title": "غير مسموح", "criteria": "تتطلب صلاحية الفواتير", "range": "—", "summary": "غير مسموح لحسابك.", "headers": [], "rows": []}
        rows = con.execute("""
            SELECT v.id, v.date, v.total, v.paid, c.id cid, c.name cname
            FROM invoices v JOIN clients c ON c.id=v.party_id
            WHERE v.kind='sale' AND v.status NOT IN ('returned','cancelled','draft') AND (v.total - v.paid) > 0.001
            ORDER BY v.date ASC LIMIT 50
        """).fetchall()
        tot_rem = sum(float(r["total"] or 0) - float(r["paid"] or 0) for r in rows)
        return {
            "title": "الفواتير غير المسددة بالكامل",
            "criteria": "فواتير البيع النشطة حيث (الإجمالي - المدفوع) > 0",
            "range": f"حتى {t}",
            "summary": f"عدد الفواتير: {len(rows)} بإجمالي متبقي {cur(tot_rem)}." if rows else "لا توجد فواتير بيع متأخرة السداد.",
            "headers": ["الفاتورة", "التاريخ", "العميل", "الإجمالي", "المدفوع", "المتبقي"],
            "rows": [[f'<a href="/invoices/{r["id"]}">#{r["id"]}</a>', r["date"], f'<a href="/clients/{r["cid"]}">{esc(r["cname"])}</a>',
                      cur(r["total"]), cur(r["paid"]), cur(r["total"] - r["paid"])] for r in rows],
        }

    # 6. Total outstanding customer debt
    if "مديوني" in ql or "ديون" in ql or "debt" in ql:
        if not can(user, "payments") and not can(user, "clients"):
            return {"title": "غير مسموح", "criteria": "تتطلب صلاحية المدفوعات أو العملاء", "range": "—", "summary": "غير مسموح لحسابك.", "headers": [], "rows": []}
        bals = clients_balances_map(con)
        debtors = [(cid, b) for cid, b in bals.items() if b > 0.001]
        debtors.sort(key=lambda x: x[1], reverse=True)
        total_d = sum(b for _, b in debtors)
        cmap = {r["id"]: r for r in con.execute("SELECT id, name, phone FROM clients WHERE active=1").fetchall()}
        return {
            "title": "إجمالي مديونية العملاء",
            "criteria": "إجمالي فواتير البيع النشطة ناقص إجمالي التحصيلات لكل عميل",
            "range": f"حتى {t}",
            "summary": f"إجمالي المديونيات المستحقة لنا: {cur(total_d)} على {len(debtors)} عميل.",
            "headers": ["العميل", "تليفون", "الرصيد المستحق"],
            "rows": [[f'<a href="/clients/{cid}">{esc(cmap[cid]["name"])}</a>', esc(cmap[cid]["phone"] or "—"), cur(b)] for cid, b in debtors[:40] if cid in cmap],
        }

    # 7. Top employee by sales
    if ("موظف" in ql or "employee" in ql) and ("مبيع" in ql or "أعلى" in ql or "highest" in ql or "top" in ql):
        if not can(user, "employees") and not can(user, "reports"):
            return {"title": "غير مسموح", "criteria": "تتطلب صلاحية الموظفين أو التقارير", "range": "—", "summary": "غير مسموح لحسابك.", "headers": [], "rows": []}
        rows = con.execute("""
            SELECT v.created_by uname, COALESCE(e.id, 0) eid, COALESCE(e.name, u.username, v.created_by) dname,
                   COUNT(v.id) cnt, COALESCE(SUM(v.total),0) tot
            FROM invoices v
            LEFT JOIN users u ON u.username=v.created_by
            LEFT JOIN employees e ON e.user_id=u.id AND e.active=1
            WHERE v.kind='sale' AND v.status NOT IN ('returned','cancelled') AND v.date LIKE ?
            GROUP BY v.created_by ORDER BY tot DESC LIMIT 20
        """, (month_cur + "%",)).fetchall()
        return {
            "title": f"ترتيب الموظفين حسب المبيعات ({month_cur})",
            "criteria": "مجموع فواتير البيع النشطة المنشأة بواسطة كل مستخدم خلال الشهر",
            "range": f"شهر {month_cur}",
            "summary": (f"الأعلى مبيعاً: {rows[0]['dname']} بإجمالي {cur(rows[0]['tot'])} ({rows[0]['cnt']} فاتورة)." if rows else "لا توجد فواتير مبيعات مسجلة هذا الشهر."),
            "headers": ["الموظف / المستخدم", "عدد الفواتير", "إجمالي المبيعات"],
            "rows": [[(f'<a href="/employees/{r["eid"]}">{esc(r["dname"])}</a>' if r["eid"] else esc(r["dname"])), str(r["cnt"]), cur(r["tot"])] for r in rows],
        }

    # 8. Month-over-month sales comparison
    if "مقارن" in ql or "compare" in ql or "السابق" in ql or "previous month" in ql:
        if not can(user, "reports"):
            return {"title": "غير مسموح", "criteria": "تتطلب صلاحية التقارير", "range": "—", "summary": "غير مسموح لحسابك.", "headers": [], "rows": []}
        s_cur = con.execute("SELECT COALESCE(SUM(total),0) s, COUNT(*) c FROM invoices WHERE kind='sale' AND status NOT IN ('returned','cancelled') AND date LIKE ?", (month_cur + "%",)).fetchone()
        s_prv = con.execute("SELECT COALESCE(SUM(total),0) s, COUNT(*) c FROM invoices WHERE kind='sale' AND status NOT IN ('returned','cancelled') AND date LIKE ?", (month_prev + "%",)).fetchone()
        diff = float(s_cur["s"] or 0) - float(s_prv["s"] or 0)
        pct = round(100.0 * diff / s_prv["s"], 1) if s_prv["s"] else (100.0 if s_cur["s"] else 0.0)
        return {
            "title": "مقارنة مبيعات الشهر الحالي بالشهر السابق",
            "criteria": f"مقارنة فواتير البيع النشطة بين {month_cur} و {month_prev}",
            "range": f"{month_prev} مقابل {month_cur}",
            "summary": f"الشهر الحالي ({month_cur}): {cur(s_cur['s'])} ({s_cur['c']} فاتورة) | الشهر السابق ({month_prev}): {cur(s_prv['s'])} ({s_prv['c']} فاتورة) | التغير: {'+' if diff>=0 else ''}{cur(diff)} ({pct}%).",
            "headers": ["الشهر", "عدد الفواتير", "إجمالي المبيعات"],
            "rows": [[month_cur, str(s_cur["c"]), cur(s_cur["s"])], [month_prev, str(s_prv["c"]), cur(s_prv["s"])]],
        }

    # Fallback: honest general search over allowed entities
    results = []
    if can(user, "clients"):
        for c in con.execute("SELECT id, name, phone FROM clients WHERE active=1 AND (name LIKE ? OR phone LIKE ?) LIMIT 10", ("%" + q + "%", "%" + q + "%")).fetchall():
            results.append(["عميل", f'<a href="/clients/{c["id"]}">{esc(c["name"])}</a>', esc(c["phone"] or "—")])
    if can(user, "products"):
        for p in con.execute("SELECT id, name, stock, unit FROM products WHERE active=1 AND (name LIKE ? OR barcode LIKE ?) LIMIT 10", ("%" + q + "%", "%" + q + "%")).fetchall():
            results.append(["منتج", f'<a href="/products/{p["id"]}">{esc(p["name"])}</a>', f'{money(num(p["stock"]))} {esc(p["unit"])}'])
    if can(user, "invoices") and q.isdigit():
        for v in con.execute("SELECT id, date, total FROM invoices WHERE id=?", (int(q),)).fetchall():
            results.append(["فاتورة", f'<a href="/invoices/{v["id"]}">#{v["id"]}</a>', f'{v["date"]} · {cur(v["total"])}'])
    return {
        "title": f"نتائج البحث عن: {q}",
        "criteria": "بحث مباشر في السجلات المصرح بها لحسابك",
        "range": "كامل قاعدة البيانات",
        "summary": f"تم العثور على {len(results)} سجل مطابق." if results else "لم أتعرف على سؤال تحليلي محدد أو لم توجد سجلات مطابقة. جرّب أحد الأمثلة أدناه.",
        "headers": ["النوع", "السجل", "تفاصيل"] if results else [],
        "rows": results,
    }

def ask_page(con, user, q=""):
    if not can(user, "ai_search"):
        return layout("غير مسموح", '<div class="msg err">صفحة غير مسموحة لحسابك</div>', user, "/ask", con=con)
    res = _run_business_query(con, user, q) if q.strip() else None
    ex_btns = "".join(
        f'<a class="btn gray sm" href="/ask?q={esc(ex)}">{esc(ex)}</a>' for ex in _EXAMPLES
    )
    res_html = ""
    if res:
        tbl = table(res["headers"], res["rows"], "لا توجد نتائج") if res["headers"] else ""
        res_html = f"""<div class="panel">
          <h3>{icon("search", 18)} {esc(res["title"])}</h3>
          <div class="detail-grid" style="margin-bottom:12px">
            <div class="detail-kv"><div class="dk">معايير الحساب</div><div class="dv">{esc(res["criteria"])}</div></div>
            <div class="detail-kv"><div class="dk">النطاق الزمني</div><div class="dv">{esc(res["range"])}</div></div>
          </div>
          <div class="msg ok" style="margin-bottom:14px"><span>{esc(res["summary"])}</span></div>
          {tbl}
        </div>"""
    body = f"""<div class="panel">
      <h3>{icon("zap", 18)} اسأل نظامك (Ask Your Business)</h3>
      <p class="mut" style="margin-bottom:12px">اسأل بالعربي أو الإنجليزي عن المبيعات والعملاء والديون والمخزون والموظفين بناءً على البيانات الفعلية وصلاحياتك.</p>
      <form method="get" action="/ask" class="row" style="margin-bottom:12px">
        <input class="inp" name="q" value="{esc(q)}" placeholder="اكتب سؤالك هنا..." style="flex:1" required>
        <button class="btn">{icon("search", 15)} تحليل واستعلام</button>
      </form>
      <div class="row" style="flex-wrap:wrap;gap:6px">{ex_btns}</div>
    </div>{res_html}"""
    return layout("اسأل نظامك", body, user, "/ask", back_url="/", con=con)
