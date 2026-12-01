# -*- coding: utf-8 -*-
"""لوحة التحكم والمنتجات والعملاء والموردون وإدارة تذكير الديون"""
import datetime as _dt
import json
from ui import layout, table, esc, icon, del_btn, bulk_toolbar, products_subnav
from db import (
    money, num, today, cur, client_balance, supplier_balance,
    clients_balances_map, suppliers_balances_map, can, can_access_trash, whatsapp_link,
    get_setting, recent_reminder,
)

def dashboard(con, user, range_key="30d"):
    from db import cur as _cur
    import db as _db
    t = today()
    month = t[:7]
    admin = can(user, "reports")

    if range_key == "today":
        days_n, since, period_lbl = 1, t, "اليوم"
    elif range_key == "7d":
        days_n, since, period_lbl = 7, (_dt.date.today() - _dt.timedelta(days=6)).isoformat(), "آخر 7 أيام"
    elif range_key == "month":
        days_n, since, period_lbl = _dt.date.today().day, month + "-01", "الشهر"
    elif range_key == "90d":
        days_n, since, period_lbl = 90, (_dt.date.today() - _dt.timedelta(days=89)).isoformat(), "آخر 90 يوم"
    else:
        range_key, days_n, since, period_lbl = "30d", 30, (_dt.date.today() - _dt.timedelta(days=29)).isoformat(), "آخر 30 يوم"

    sales_row = con.execute("""SELECT COALESCE(SUM(total),0) sp,
        COUNT(*) cp,
        COALESCE(SUM(CASE WHEN date=? THEN total ELSE 0 END),0) st,
        COALESCE(SUM(CASE WHEN date=? THEN 1 ELSE 0 END),0) ct
        FROM invoices WHERE kind='sale' AND date>=? AND status NOT IN ('returned','cancelled')""", (t, t, since)).fetchone()
    sales_today, sales_period = sales_row["st"], sales_row["sp"]
    inv_today_cnt, inv_period_cnt = sales_row["ct"], sales_row["cp"]
    gross_profit = con.execute("""SELECT COALESCE(SUM((i.price-i.cost)*i.qty),0) s FROM invoice_items i
        JOIN invoices v ON v.id=i.invoice_id WHERE v.kind='sale' AND v.date>=? AND v.status NOT IN ('returned','cancelled')""", (since,)).fetchone()["s"]
    exp_period = con.execute("SELECT COALESCE(SUM(amount),0) s FROM expenses WHERE COALESCE(active,1)=1 AND date>=?", (since,)).fetchone()["s"]
    net_profit = gross_profit - exp_period
    c_bals = clients_balances_map(con)
    s_bals = suppliers_balances_map(con)
    owed_clients = sum(v for v in c_bals.values() if v > 0)
    owed_suppliers = sum(v for v in s_bals.values() if v > 0)
    prod_agg = con.execute("SELECT COALESCE(SUM(stock*cost),0) s, COUNT(*) c FROM products WHERE active=1").fetchone()
    stock_val, prod_cnt = prod_agg["s"], prod_agg["c"]
    low = con.execute("SELECT * FROM products WHERE active=1 AND stock<=min_stock ORDER BY stock").fetchall()
    best = con.execute("""SELECT i.name, SUM(i.qty) q, SUM(i.qty*i.price) tot FROM invoice_items i
        JOIN invoices v ON v.id=i.invoice_id WHERE v.kind='sale' AND v.date>=? AND v.status NOT IN ('returned','cancelled')
        GROUP BY i.name ORDER BY q DESC LIMIT 5""", (since,)).fetchall()
    stagnant = con.execute("""SELECT p.* FROM products p WHERE p.active=1 AND p.stock>0 AND NOT EXISTS
        (SELECT 1 FROM invoice_items i JOIN invoices v ON v.id=i.invoice_id
         WHERE i.product_id=p.id AND v.kind='sale' AND v.status NOT IN ('returned','cancelled') AND v.date >= date('now','-30 day')) LIMIT 8""").fetchall()
    top_clients = con.execute("""SELECT c.id,c.name,SUM(v.total) tot FROM invoices v JOIN clients c ON c.id=v.party_id
        WHERE v.kind='sale' AND v.status NOT IN ('returned','cancelled') AND v.date>=? GROUP BY c.id ORDER BY tot DESC LIMIT 5""", (since,)).fetchall()

    def kpi(ic, cls, label, value, vcls="g", sub="", beam=False):
        subh = f'<div class="k" style="font-size:11px;opacity:.88">{sub}</div>' if sub else ""
        beam_cls = " beam-card" if beam else ""
        beam_ring = '<span class="beam-ring" aria-hidden="true"></span>' if beam else ""
        return f'<div class="card kpi{beam_cls}">{beam_ring}<div class="ico {cls}">{ic}</div><div class="txt"><div class="v" style="color:var(--{vcls})">{value}</div><div class="k">{label}</div>{subh}</div></div>'

    margin_pct = round((net_profit / sales_period) * 100, 1) if sales_period > 0 else 0.0
    admin_cards = ""
    if admin:
        admin_cards = (
            kpi(icon("money", 22), "g", "صافي ربح الفترة", _cur(net_profit), "acc" if net_profit >= 0 else "bad",
                f'<span>هامش {margin_pct}% · مصروفات</span> <b>{_cur(exp_period)}</b>')
            + kpi(icon("box", 22), "b", "قيمة المخزون", _cur(stock_val), "acc2", f'{prod_cnt} منتج نشط')
            + kpi(icon("wallet", 22), "r", "مصروفات الفترة", _cur(exp_period), "bad", period_lbl)
        )
    cards = ('<div class="cards">'
             + kpi(icon("cart", 22), "g", "مبيعات اليوم", _cur(sales_today), "acc", f'{inv_today_cnt} فاتورة اليوم', beam=True)
             + kpi(icon("calendar", 22), "b", "مبيعات الفترة", _cur(sales_period), "acc2", f'<span>{period_lbl}</span> · {inv_period_cnt} فاتورة')
             + admin_cards
             + kpi(icon("receipt", 22), "y", "مديونية العملاء (لنا)", _cur(owed_clients), "warn", "المتبقي غير المدفوع فقط")
             + kpi(icon("truck", 22), "r", "مستحق للموردين (علينا)", _cur(owed_suppliers), "bad", "المتبقي غير المدفوع فقط")
             + "</div>")

    range_tabs = ""
    for rk, rlbl in [("today", "اليوم"), ("7d", "آخر 7 أيام"), ("30d", "آخر 30 يوم"), ("month", "الشهر"), ("90d", "آخر 90 يوم")]:
        c = "btn blue sm" if range_key == rk else "btn gray sm"
        range_tabs += f'<a class="{c}" href="/?range={rk}">{rlbl}</a>'

    cname, ctag = _db.get_brand(con)
    udisp = user.get("display_name") or user.get("username") or ""
    hero_html = f"""
    <div class="dash-hero">
      <div>
        <div class="dash-hero-title" data-en="Welcome, {esc(udisp)}">أهلاً {esc(udisp)}</div>
        <div class="dash-hero-sub"><span>{esc(ctag)}</span> · <span class="tag b">{esc(t)}</span> · <span class="tag g">{esc(period_lbl)}</span></div>
      </div>
      <div class="tabbar noprint">{range_tabs}</div>
    </div>
    """

    chart_html = ""
    if admin:
        chart_days = min(max(days_n, 7), 90)
        chart_since = (_dt.date.today() - _dt.timedelta(days=chart_days - 1)).isoformat()
        sales_d = {r["d"]: r["s"] for r in con.execute("""SELECT date d, COALESCE(SUM(total),0) s FROM invoices
            WHERE kind='sale' AND status NOT IN ('returned','cancelled') AND date >= ? GROUP BY date""", (chart_since,)).fetchall()}
        exp_d = {r["d"]: r["s"] for r in con.execute("""SELECT date d, COALESCE(SUM(amount),0) s FROM expenses
            WHERE COALESCE(active,1)=1 AND date >= ? GROUP BY date""", (chart_since,)).fetchall()}
        days = [(_dt.date.today() - _dt.timedelta(days=i)).isoformat() for i in range(chart_days - 1, -1, -1)]
        data = [(d[5:], sales_d.get(d, 0), exp_d.get(d, 0)) for d in days]
        from pages import analytics as _an
        lbl_every = 1 if chart_days <= 10 else (3 if chart_days <= 35 else 7)
        chart = _an.dual_chart(data, "المبيعات", "المصروفات", width=760, height=205, label_every=lbl_every)
        chart_html = f'<div class="panel"><h3>{icon("trend", 18)} المبيعات مقابل المصروفات ({period_lbl})</h3>{chart}</div>'

    import time as _tm
    expb = _db.expiring_batches(con, 30)
    db_mode = "WAL"
    db_ms = 0.0
    try:
        _t0 = _tm.perf_counter()
        jm = con.execute("PRAGMA journal_mode").fetchone()
        db_ms = round((_tm.perf_counter() - _t0) * 1000, 1)
        if jm and jm[0]:
            db_mode = str(jm[0]).upper()
    except Exception:
        db_mode = "SQLite"
    active_users_cnt = int(con.execute("SELECT COUNT(*) c FROM users WHERE COALESCE(active,1)=1").fetchone()["c"] or 0)
    out_of_stock_cnt = int(con.execute("SELECT COUNT(*) c FROM products WHERE active=1 AND COALESCE(stock,0)<=0").fetchone()["c"] or 0)
    active_sess_cnt = int(con.execute("SELECT COUNT(*) c FROM sessions WHERE expires_at='' OR expires_at>=?", (_db.now_sec(),)).fetchone()["c"] or 0)
    recent_acts = con.execute("""
        SELECT id, ts, action, username, details FROM activity
        WHERE COALESCE(module,'') != 'system_reset' AND COALESCE(details,'') NOT LIKE 'mode=%'
        ORDER BY id DESC LIMIT 4
    """).fetchall() if can(user, "activity") else []

    updates_rows = [
        (
            f'<a class="sys-update-row" href="/activity/{a_it["id"]}">'
            f'<span>{icon("history", 13)} <b>{esc(a_it["action"])}</b> · <span class="mut">{esc(a_it["username"])}</span></span>'
            f'<span class="mut" style="font-size:11px">{esc((a_it["ts"] or "")[11:16])}</span></a>'
        )
        for a_it in recent_acts
    ]
    updates_html = (
        '<div class="sys-updates-list">' + "".join(updates_rows) + '</div>'
        if updates_rows else
        '<div class="sys-update-row"><span class="mut">لا توجد عمليات حديثة</span></div>'
    )

    warnings_cnt = len(low) + len(expb)
    inv_status_txt = f"{prod_cnt} نشط" + (f" · {out_of_stock_cnt} نفد" if out_of_stock_cnt else "")
    insights_panel = f"""
    <div class="panel">
      <h3>{icon("shield", 18)} صحة النظام ونظرة سريعة</h3>
      <div class="sys-insights-grid">
        <div class="sys-insight-card">
          <div class="sys-insight-ico g">{icon("check", 16)}</div>
          <div class="sys-insight-body"><div class="sys-insight-lbl">حالة النظام</div><div class="sys-insight-val">يعمل بكفاءة</div></div>
        </div>
        <div class="sys-insight-card">
          <div class="sys-insight-ico">{icon("shield", 16)}</div>
          <div class="sys-insight-body"><div class="sys-insight-lbl">قاعدة البيانات</div><div class="sys-insight-val">متصلة ({esc(db_mode)} · {db_ms}ms)</div></div>
        </div>
        <a class="sys-insight-card" href="/products">
          <div class="sys-insight-ico">{icon("box", 16)}</div>
          <div class="sys-insight-body"><div class="sys-insight-lbl">حالة المخزون</div><div class="sys-insight-val">{esc(inv_status_txt)}</div></div>
        </a>
        <div class="sys-insight-card">
          <div class="sys-insight-ico p">{icon("users", 16)}</div>
          <div class="sys-insight-body"><div class="sys-insight-lbl">المستخدمون النشطون</div><div class="sys-insight-val">{active_users_cnt} ({active_sess_cnt} جلسة)</div></div>
        </div>
        <a class="sys-insight-card" href="/products">
          <div class="sys-insight-ico {'r' if warnings_cnt else 'g'}">{icon("alert", 16)}</div>
          <div class="sys-insight-body"><div class="sys-insight-lbl">تحذيرات النظام</div><div class="sys-insight-val">{len(low)} نقص · {len(expb)} صلاحية</div></div>
        </a>
        <a class="sys-insight-card" href="/trash">
          <div class="sys-insight-ico y">{icon("trash", 16)}</div>
          <div class="sys-insight-body"><div class="sys-insight-lbl">سلة المحذوفات</div><div class="sys-insight-val">{_db.trash_count(con, user)}</div></div>
        </a>
      </div>
      <div class="mut" style="font-size:11.5px;font-weight:700;margin-bottom:7px">آخر عمليات النظام</div>
      {updates_html}
    </div>
    """
    bento_row = f'<div class="dash-bento"><div>{chart_html}</div><div>{insights_panel}</div></div>' if chart_html else insights_panel

    reorder_html = ""
    if low:
        rrows = []
        for p in low:
            suggest = max((p["min_stock"] or 0) * 2 - p["stock"], 0)
            rrows.append([f'<a href="/products/{p["id"]}">{esc(p["name"])}</a>',
                          f'<span class="tag r">{money(num(p["stock"]))} {esc(p["unit"])}</span>',
                          money(num(p["min_stock"])), money(num(suggest)) + " " + esc(p["unit"] or "")])
        reorder_html = f'<div class="panel"><h3>{icon("alert", 18)} نواقص المخزون - تحتاج طلب توريد</h3>' + table(
            ["المنتج", "المتبقي", "حد التنبيه", "الكمية المقترح طلبها"], rrows) + "</div>"

    alerts = ""
    if expb:
        arows = []
        for b in expb:
            left = (_dt.date.fromisoformat(b["expiry_date"]) - _dt.date.today()).days
            when = f'بعد {left} يوم' if left > 0 else ('النهارده!' if left == 0 else f'منتهية منذ {-left} يوم')
            tag = "r" if left <= 7 else "y"
            arows.append([icon("hourglass", 16), f'<a href="/products/{b["product_id"]}">{esc(b["pname"])}</a>',
                          f'{money(num(b["qty_remaining"]))} {esc(b["punit"])}',
                          f'<span class="tag {tag}">{esc(b["expiry_date"])} - {when}</span>'])
        alerts = f'<div class="panel"><h3>{icon("bell", 18, "bell")} تنبيهات الصلاحية (تشغيلات خلال 30 يوم)</h3>' + table(
            ["", "المنتج", "الكمية المتبقية", "الصلاحية"], arows) + "</div>"

    max_best = max((float(b["tot"] or 0) for b in best), default=1.0) or 1.0
    best_rows = []
    for b in best:
        pct = min(100, round((float(b["tot"] or 0) / max_best) * 100))
        best_rows.append([
            f'<div><b>{esc(b["name"])}</b><div class="bar-mini"><i style="width:{pct}%"></i></div></div>',
            money(num(b["q"])),
            _cur(b["tot"]),
        ])
    best_html = f'<div class="panel"><h3>{icon("flame", 18)} الأكثر مبيعاً</h3>' + table(
        ["المنتج", "الكمية", "إجمالي البيع"], best_rows, "لا توجد مبيعات") + "</div>"
    tc_html = f'<div class="panel"><h3>{icon("trophy", 18)} أكثر العملاء طلباً</h3>' + table(
        ["العميل", "إجمالي المشتريات"], [[f'<a href="/clients/{c["id"]}">{esc(c["name"])}</a>', _cur(c["tot"])] for c in top_clients], "لا توجد مبيعات بعد") + "</div>"
    stag_html = ""
    if stagnant and admin:
        stag_html = f'<div class="panel"><h3>{icon("snow", 18)} منتجات راكدة (لم تُبع منذ 30 يوم)</h3>' + table(
            ["المنتج", "المخزون", "الوحدة"], [[f'<a href="/products/{x["id"]}">{esc(x["name"])}</a>', money(num(x["stock"])), esc(x["unit"])] for x in stagnant]) + "</div>"
    act_btns = []
    if can(user, "pos"):
        act_btns.append(f'<a class="btn" href="/pos">{icon("zap", 17)} بيع سريع</a>')
    if can(user, "invoices"):
        act_btns.append(f'<a class="btn blue" href="/invoices/new?kind=sale">{icon("receipt", 17)} فاتورة بيع</a>')
        act_btns.append(f'<a class="btn blue" href="/invoices/new?kind=purchase">{icon("cart", 17)} فاتورة شراء</a>')
    if can(user, "clients"):
        act_btns.append(f'<a class="btn gray" href="/clients/new">{icon("userplus", 17)} عميل جديد</a>')
    if can(user, "products"):
        act_btns.append(f'<a class="btn gray" href="/products/new">{icon("plus", 17)} منتج جديد</a>')
    actions = f'<div class="bigactions noprint">{"".join(act_btns)}</div>' if act_btns else ""
    body = hero_html + actions + cards + bento_row + reorder_html + alerts + '<div class="grid2"><div>' + best_html + '</div><div>' + tc_html + '</div></div>' + stag_html
    return layout("لوحة التحكم", body, user, "/", back_url="", con=con)

PRODUCT_FORM = """
<div class="panel"><h3>{title}</h3><form method="post" action="{action_url}" enctype="multipart/form-data">
<input type="hidden" name="id" value="{id}">
<div class="prod-form-group">
  <h4 class="prod-form-group-title">{ico_info} معلومات المنتج</h4>
  <div class="grid2">
    <div class="field"><label>اسم المنتج *</label><input name="name" value="{name}" required placeholder="مثال: لابتوب HP ProBook"></div>
    <div class="field"><label>الصنف / الفئة</label><input name="category" value="{category}" placeholder="إلكترونيات / مواد غذائية..."></div>
    <div class="field"><label>كود المنتج (اختياري)</label><input name="code" value="{code}" placeholder="مثال: PRD-101"></div>
    <div class="field"><label>الباركود (اختياري)</label>
      <div class="row" style="flex-wrap:nowrap"><input name="barcode" id="prod_barcode" value="{barcode}" placeholder="امسح أو اكتب الباركود..."><button type="button" class="btn blue sm" onclick="genBarcodeField()" style="white-space:nowrap">توليد باركود تلقائي</button></div>
    </div>
  </div>
</div>

<div class="prod-form-group">
  <h4 class="prod-form-group-title">{ico_price} التسعير</h4>
  <div class="grid3">
    <div class="field"><label>سعر الشراء (التكلفة)</label><input name="cost" type="number" step="any" min="0" value="{cost}" placeholder="أدخل سعر الشراء"></div>
    <div class="field"><label>سعر بيع الجملة</label><input name="price_wholesale" type="number" step="any" min="0" value="{price_wholesale}" placeholder="أدخل سعر الجملة"></div>
    <div class="field"><label>سعر بيع التجزئة *</label><input name="price_retail" type="number" step="any" min="0" value="{price_retail}" placeholder="أدخل سعر التجزئة" required></div>
  </div>
</div>

<div class="prod-form-group">
  <h4 class="prod-form-group-title">{ico_stock} المخزون</h4>
  <div class="grid3">
    <div class="field"><label>الرصيد الحالي بالمخزون (اختياري)</label><input name="stock" type="number" step="any" min="0" value="{stock}" placeholder="أدخل الكمية"></div>
    <div class="field"><label>الوحدة (كيلو / كرتونة / قطعة...)</label><input name="unit" value="{unit}" placeholder="قطعة"></div>
    <div class="field"><label>حد التنبيه (ينبهك لو المخزون وصله)</label><input name="min_stock" type="number" step="any" min="0" value="{min_stock}" placeholder="أدخل حد التنبيه"></div>
  </div>
</div>

<div class="prod-form-group">
  <h4 class="prod-form-group-title">{ico_extra} معلومات إضافية</h4>
  <div class="grid2">
    <div class="field"><label>أقرب تاريخ انتهاء صلاحية (اختياري)</label><input name="expiry_date" type="date" value="{expiry_date}"></div>
    <div class="field">
      <label>صورة المنتج (اختياري)</label>
      <div class="row" style="align-items:center;gap:12px;flex-wrap:wrap">
        <div id="prod_img_preview_wrap">{img_preview_html}</div>
        <div style="flex:1;min-width:180px">
          <input type="file" name="image" accept="image/png,image/jpeg,image/webp,image/gif" onchange="previewProdImg(this)">
          <div class="mut" style="font-size:11.5px;margin-top:3px">PNG, JPG, WEBP أو GIF</div>
        </div>
      </div>
    </div>
    <div class="field" style="grid-column:1/-1"><label>وصف المنتج (اختياري)</label><textarea name="description" rows="3" placeholder="أدخل وصفاً موجزاً ومواصفات المنتج (اختياري)...">{description}</textarea></div>
  </div>
</div>

<div class="prod-form-group">
  <h4 class="prod-form-group-title">وحدة ثانية (اختياري)</h4>
  <div class="mut" style="font-size:12px;margin:-4px 0 10px">مثال: الوحدة الأساسية «كيلو» والثانية «كرتونة» فيها 12 كيلو وسعرها مختلف.</div>
  <div class="grid2">
    <div class="field"><label>اسم الوحدة الثانية</label><input name="unit2" value="{unit2}" placeholder="كرتونة"></div>
    <div class="field"><label>معامل التحويل (الوحدة الثانية = كام من الأساسية)</label><input name="unit2_factor" type="number" step="any" min="0" value="{unit2_factor}" placeholder="مثال: 12"></div>
    <div class="field"><label>سعر بيع الوحدة الثانية (تجزئة)</label><input name="unit2_price" type="number" step="any" min="0" value="{unit2_price}" placeholder="أدخل السعر"></div>
    <div class="field"><label>سعر بيع الوحدة الثانية (جملة)</label><input name="unit2_price_wholesale" type="number" step="any" min="0" value="{unit2_price_wholesale}" placeholder="أدخل السعر"></div>
  </div>
</div>
<div class="row" style="gap:8px"><button class="btn">حفظ</button> <a class="btn gray" href="/products">رجوع</a></div>
</form></div>
<script>
function genBarcodeField(){{
 var inp=document.getElementById('prod_barcode');if(!inp)return;
 fetch('/api/products/next-barcode').then(function(r){{return r.json();}}).then(function(d){{if(d.barcode)inp.value=d.barcode;}});
}}
function previewProdImg(inp){{
 var w=document.getElementById('prod_img_preview_wrap');if(!w||!inp.files||!inp.files[0])return;
 var u=URL.createObjectURL(inp.files[0]);
 w.innerHTML='<img src="'+u+'" class="prod-thumb-lg" alt="">';
}}
</script>
"""

def _pager(base_url, page, total_pages, total_cnt, sep="?"):
    if total_pages <= 1:
        return ""
    prev_l = f'<a class="btn gray sm" href="{base_url}{sep}page={page-1}">‹</a>' if page > 1 else ""
    next_l = f'<a class="btn gray sm" href="{base_url}{sep}page={page+1}">›</a>' if page < total_pages else ""
    return f'<div class="row" style="justify-content:center;margin-top:12px">{prev_l} <span class="mut">{page} / {total_pages} ({total_cnt})</span> {next_l}</div>'

def products_list(con, user, q="", msg="", page=1, per_page=40):
    from urllib.parse import quote
    page = max(1, int(page or 1))
    if q:
        pat = "%" + q + "%"
        total_cnt = con.execute("SELECT COUNT(*) c FROM products WHERE active=1 AND (name LIKE ? OR COALESCE(code,'') LIKE ? OR barcode LIKE ? OR category LIKE ?)", (pat, pat, pat, pat)).fetchone()["c"]
        total_pages = max(1, (total_cnt + per_page - 1) // per_page)
        page = min(page, total_pages)
        rows = con.execute("SELECT * FROM products WHERE active=1 AND (name LIKE ? OR COALESCE(code,'') LIKE ? OR barcode LIKE ? OR category LIKE ?) ORDER BY name LIMIT ? OFFSET ?",
                           (pat, pat, pat, pat, per_page, (page - 1) * per_page)).fetchall()
    else:
        total_cnt = con.execute("SELECT COUNT(*) c FROM products WHERE active=1").fetchone()["c"]
        total_pages = max(1, (total_cnt + per_page - 1) // per_page)
        page = min(page, total_pages)
        rows = con.execute("SELECT * FROM products WHERE active=1 ORDER BY name LIMIT ? OFFSET ?", (per_page, (page - 1) * per_page)).fetchall()
    cmt_map = {r["product_id"]: r["c"] for r in con.execute("SELECT product_id, COUNT(*) c FROM product_comments GROUP BY product_id").fetchall()}
    trs = []
    card_items = []
    soon = (_dt.date.today() + _dt.timedelta(days=30)).isoformat()
    for p in rows:
        pk = p.keys()
        p_img = (p["image"] if "image" in pk and p["image"] else "") or ""
        p_desc = (p["description"] if "description" in pk and p["description"] else "") or ""
        p_code = (p["code"] if "code" in pk and p["code"] else "") or ""
        img_url = f"/api/products/{p['id']}/image?v={esc(p_img[:10] or '0')}"
        cm_cnt = cmt_map.get(p["id"], 0)
        warn = ' <span class="tag r">قرب يخلص</span>' if p["stock"] <= p["min_stock"] else ""
        exp = p["expiry_date"] or ""
        if exp and exp <= soon and p["stock"] > 0:
            warn += ' <span class="tag y">صلاحية ' + esc(exp) + '</span>'
        bc_lbl = f'<code>{esc(p["barcode"])}</code>' if p["barcode"] else '<span class="mut">—</span>'
        code_tag = f'<code>{esc(p_code)}</code> · ' if p_code else ''
        desc_snip = f'<div class="mut" style="font-size:12px;margin-top:2px">{esc(p_desc[:75])}{"..." if len(p_desc) > 75 else ""}</div>' if p_desc else ""
        srch_str = esc((p["name"] + " " + p_code + " " + (p["category"] or "") + " " + (p["barcode"] or "")).lower())
        actions_html = (
            f'<span class="row" style="gap:6px;flex-wrap:nowrap">'
            f'<a class="btn blue sm" href="/products/{p["id"]}" title="التفاصيل والتعليقات">{icon("qr", 14)}</a>'
            f'<a class="btn gray sm" href="/products/{p["id"]}/edit">{icon("pencil", 14)} تعديل</a>'
            + del_btn(f"/products/{p['id']}/delete", p["name"], "منتج", "سيتم نقل المنتج إلى سلة المحذوفات وإخفاؤه من القوائم.") + '</span>'
        )
        cells = [
            f'<input type="checkbox" class="bulk-chk-alt" data-bulk-group="products" value="{p["id"]}">',
            f'<div class="row" style="gap:10px;flex-wrap:nowrap"><img src="{img_url}" class="prod-thumb-sm" alt="" loading="lazy"><div style="min-width:0"><a href="/products/{p["id"]}" style="font-weight:700">{esc(p["name"])}</a>{warn}{desc_snip}</div></div>',
            esc(p["category"] or "—"),
            f'{code_tag}{bc_lbl}' if p_code else bc_lbl,
            esc(p["unit"]),
            money(p["cost"]),
            money(p["price_wholesale"]),
            f'<b>{money(p["price_retail"])}</b>',
            f'{money(num(p["stock"]))} · <a href="/products/{p["id"]}#comments" class="mut" title="التعليقات">{cm_cnt} تعليق</a>',
            actions_html,
        ]
        trs.append((cells, f'data-href="/products/{p["id"]}" class="row-link" data-prod-id="{p["id"]}" data-prod-search="{srch_str}"'))
        card_desc_html = f'<div class="mut" style="font-size:12.5px;line-height:1.5">{esc(p_desc[:105])}{"..." if len(p_desc) > 105 else ""}</div>' if p_desc else ""
        card_items.append(f"""
        <div class="prod-card" data-prod-id="{p["id"]}" data-prod-search="{srch_str}">
          <div class="prod-card-top">
            <input type="checkbox" class="bulk-chk" data-bulk-group="products" value="{p["id"]}" title="تحديد">
            <a href="/products/{p["id"]}"><img src="{img_url}" class="prod-thumb-md" alt="{esc(p["name"])}" loading="lazy"></a>
            <div style="flex:1;min-width:0">
              <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap">
                <a href="/products/{p["id"]}" style="font-weight:800;font-size:15px;color:var(--txt)">{esc(p["name"])}</a>
                {warn}
              </div>
              <div class="mut" style="font-size:12px;margin-top:2px">{code_tag}{esc(p["category"] or "عام")} · {esc(p["unit"])} {("· " + esc(p["barcode"])) if p["barcode"] else ""}</div>
            </div>
          </div>
          {card_desc_html}
          <div class="row" style="justify-content:space-between;align-items:baseline;border-top:1px solid var(--line);padding-top:10px">
            <div>
              <div class="mut" style="font-size:11px">سعر التجزئة</div>
              <div class="prod-price-main">{cur(p["price_retail"])}</div>
            </div>
            <div style="text-align:end">
              <span class="tag b">المخزون: {money(num(p["stock"]))} {esc(p["unit"])}</span>
              <a href="/products/{p["id"]}#comments" class="tag" style="margin-inline-start:4px">{icon("chat", 12)} {cm_cnt}</a>
            </div>
          </div>
          <div class="row" style="justify-content:space-between;gap:6px">
            <div class="mut" style="font-size:11.5px">جملة: {money(p["price_wholesale"])} · شراء: {money(p["cost"])}</div>
            {actions_html}
          </div>
        </div>
        """)

    cards_html = (
        f'<div id="prodCardsGrid" class="prod-cards-grid">{"".join(card_items)}</div>'
        if card_items else
        '<div class="panel" style="text-align:center;padding:28px"><div class="mut">لا توجد منتجات - ابدأ بإضافة منتج جديد</div></div>'
    )
    can_add_p = can(user, "products")
    add_btn = (
        f'<button type="button" class="btn" onclick="openProdModal()">{icon("plus", 16)} منتج جديد</button>'
        if can_add_p else ""
    )
    quick_modal = ""
    if can_add_p:
        quick_modal = f"""
        <div id="prodCreateModal" class="prof-modal-backdrop noprint" style="display:none" role="dialog" aria-modal="true" onclick="if(event.target===this)closeProdModal()">
          <div class="prof-modal-card prof-modal-lg">
            <div class="prof-modal-head">
              <h3>{icon("plus", 18)} إضافة منتج جديد</h3>
              <button type="button" class="prof-modal-close" onclick="closeProdModal()" aria-label="إغلاق">×</button>
            </div>
            <div class="prof-modal-body">
              <form id="prodCreateForm" method="post" action="/products" enctype="multipart/form-data" onsubmit="var b=this.querySelector('button[type=submit]');if(b){{if(b.dataset.submitting==='1')return false;b.dataset.submitting='1';b.disabled=true;}}">
                <div class="prod-form-group">
                  <h4 class="prod-form-group-title">{icon("box", 15)} معلومات المنتج</h4>
                  <div class="grid2">
                    <div class="field"><label>اسم المنتج *</label><input name="name" required placeholder="مثال: لابتوب HP ProBook"></div>
                    <div class="field"><label>الصنف / الفئة</label><input name="category" placeholder="إلكترونيات / أغذية..."></div>
                    <div class="field"><label>كود المنتج (اختياري)</label><input name="code" placeholder="مثال: PRD-101"></div>
                    <div class="field"><label>الباركود (اختياري)</label><input name="barcode" placeholder="يُترك فارغاً إذا لا يوجد"></div>
                  </div>
                </div>
                <div class="prod-form-group">
                  <h4 class="prod-form-group-title">{icon("coins", 15)} التسعير</h4>
                  <div class="grid3">
                    <div class="field"><label>سعر الشراء</label><input name="cost" type="number" step="any" min="0" value="" placeholder="أدخل سعر الشراء"></div>
                    <div class="field"><label>سعر الجملة</label><input name="price_wholesale" type="number" step="any" min="0" value="" placeholder="أدخل سعر الجملة"></div>
                    <div class="field"><label>سعر التجزئة *</label><input name="price_retail" type="number" step="any" min="0" value="" placeholder="أدخل سعر التجزئة" required></div>
                  </div>
                </div>
                <div class="prod-form-group">
                  <h4 class="prod-form-group-title">{icon("list", 15)} المخزون</h4>
                  <div class="grid3">
                    <div class="field"><label>الكمية بالمخزون (اختياري)</label><input name="stock" type="number" step="any" min="0" value="" placeholder="أدخل الكمية (اختياري)"></div>
                    <div class="field"><label>الوحدة</label><input name="unit" value="قطعة"></div>
                    <div class="field"><label>حد التنبيه</label><input name="min_stock" type="number" step="any" min="0" value="" placeholder="أدخل حد التنبيه"></div>
                  </div>
                </div>
                <div class="prod-form-group">
                  <h4 class="prod-form-group-title">{icon("image", 15)} معلومات إضافية</h4>
                  <div class="field"><label>وصف المنتج (اختياري)</label><textarea name="description" rows="2" placeholder="وصف قصير للمنتج..."></textarea></div>
                  <div class="field" style="margin-bottom:0">
                    <label>صورة المنتج (اختياري)</label>
                    <div class="row" style="align-items:center;gap:12px">
                      <div id="prod_modal_img_prev"></div>
                      <input type="file" name="image" accept="image/png,image/jpeg,image/webp,image/gif" onchange="previewModalProdImg(this)">
                    </div>
                  </div>
                </div>
                <div class="row" style="justify-content:space-between;margin-top:6px">
                  <div class="row" style="gap:8px"><button class="btn" type="submit">{icon("check", 15)} حفظ المنتج</button><button type="button" class="btn gray" onclick="closeProdModal()">إلغاء</button></div>
                  <a class="mut" style="font-size:12.5px" href="/products/new">نموذج كامل بالوحدة الثانية والصلاحية ←</a>
                </div>
              </form>
            </div>
          </div>
        </div>
        """

    trash_btn = f'<a class="btn gray" href="/trash">{icon("trash", 16)} سلة المحذوفات</a>' if can_access_trash(user) else ""
    body = products_subnav(user, "/products", con=con) + f"""
    <div class="row" style="margin-bottom:14px;gap:10px;align-items:center;justify-content:space-between">
      <div class="row" style="gap:8px">
        {add_btn}
        <a class="btn blue" href="/export/products">{icon("download", 16)} تصدير Excel</a>
        <a class="btn gray" href="/scanner">{icon("scan", 16)} الماسح والباركود</a>
        {trash_btn}
      </div>
      <div class="prod-live-wrap">
        <span class="prod-live-ico">{icon("search", 16)}</span>
        <form class="inline" method="get" style="display:flex;gap:6px;width:100%">
          <input id="prod_live_search" class="prod-live-input" name="q" value="{esc(q)}" placeholder="بحث فوري بالاسم أو الكود أو الفئة أو الباركود..." autocomplete="off">
          <button class="btn gray sm">{icon("search", 14)}</button>
        </form>
        <div id="prod_live_results" class="prod-live-results" aria-live="polite"></div>
      </div>
      <div class="row" style="gap:6px">
        <label class="row mut" style="gap:5px;font-size:12.5px;cursor:pointer"><input type="checkbox" class="bulk-all" data-bulk-group="products"> تحديد الكل</label>
        <button type="button" class="btn gray sm prod-view-btn" data-pview="cards" onclick="setProdView('cards')">{icon("dashboard", 14)} بطاقات</button>
        <button type="button" class="btn gray sm prod-view-btn" data-pview="table" onclick="setProdView('table')">{icon("list", 14)} جدول</button>
      </div>
    </div>
    """
    base_u = f"/products?q={quote(q)}" if q else "/products"
    pager = _pager(base_u, page, total_pages, total_cnt, "&" if q else "?")
    body += bulk_toolbar("/products/bulk-delete", "منتجات", "سيتم نقل المنتجات المحددة إلى سلة المحذوفات.", "نعم — قابل للاستعادة من مركز الاسترداد", table_id="products")
    chk_hdr = ("__raw__", '<input type="checkbox" class="bulk-all" data-bulk-group="products" title="تحديد الكل">')
    tbl_html = table([chk_hdr, "المنتج", "الفئة", "الباركود", "الوحدة", "سعر الشراء", "سعر الجملة", "سعر التجزئة", "المخزون", ""], trs, "لا توجد منتجات - ابدأ بإضافة منتج جديد", 'data-server-paged="1"')
    body += f"""
    <div id="prod_live_empty" class="panel emptystate" style="display:none;padding:28px">
      {icon("search", 30)}
      <div id="prod_live_empty_msg">لا توجد منتجات مطابقة لعبارة البحث</div>
      <button type="button" class="btn gray sm" onclick="clearProdSearch()">مسح البحث</button>
    </div>
    <div id="prodLiveCardsWrap" style="display:none"></div>
    <div id="prodCardsWrap">{cards_html}</div>
    <div id="prodTableWrap" style="display:none">{tbl_html}</div>
    {pager}
    {quick_modal}
    <script>
    function openProdModal(){{var m=document.getElementById('prodCreateModal');if(!m)return;m.classList.add('open');m.style.display='flex';var i=m.querySelector('input[name="name"]');if(i)setTimeout(function(){{i.focus();}},40);}}
    function closeProdModal(){{var m=document.getElementById('prodCreateModal');if(!m)return;m.classList.remove('open');m.style.display='none';}}
    function previewModalProdImg(inp){{var w=document.getElementById('prod_modal_img_prev');if(!w)return;if(!inp.files||!inp.files[0]){{w.innerHTML='';return;}}var u=URL.createObjectURL(inp.files[0]);w.innerHTML='<img src="'+u+'" class="prod-thumb-md" alt="">';}}
    document.addEventListener('keydown',function(ev){{if(ev.key==='Escape'){{closeProdModal();var b=document.getElementById('prod_live_results');if(b)b.classList.remove('open');}}}});
    function setProdView(mode){{
      var cw=document.getElementById('prodCardsWrap'),tw=document.getElementById('prodTableWrap');
      if(!cw||!tw)return;
      var isT=(mode==='table');
      var liveWrap=document.getElementById('prodLiveCardsWrap');
      var liveEmpty=document.getElementById('prod_live_empty');
      var liveActive=(liveWrap && liveWrap.style.display==='block') || (liveEmpty && liveEmpty.style.display==='flex');
      if(!liveActive){{
        cw.style.display=isT?'none':'block';
        tw.style.display=isT?'block':'none';
      }}
      (isT?cw:tw).querySelectorAll('.bulk-chk').forEach(function(c){{c.classList.remove('bulk-chk');c.classList.add('bulk-chk-alt');}});
      (isT?tw:cw).querySelectorAll('.bulk-chk-alt').forEach(function(c){{c.classList.remove('bulk-chk-alt');c.classList.add('bulk-chk');}});
      document.querySelectorAll('.prod-view-btn').forEach(function(b){{
        b.classList.toggle('blue',b.dataset.pview===mode);
        b.classList.toggle('gray',b.dataset.pview!==mode);
      }});
      try{{localStorage.setItem('prod_view',mode);}}catch(e){{}}
    }}
    function clearProdSearch(){{
      var inp=document.getElementById('prod_live_search');
      if(inp){{inp.value='';inp.dispatchEvent(new Event('input'));inp.focus();}}
      if(location.search && location.search.indexOf('q=')!==-1){{location.href='/products';}}
    }}
    document.addEventListener('change',function(ev){{
      var t=ev.target;
      if(t && (t.classList.contains('bulk-chk')||t.classList.contains('bulk-chk-alt'))){{
        document.querySelectorAll('input[value="'+t.value+'"][data-bulk-group="products"]').forEach(function(o){{if(o!==t)o.checked=t.checked;}});
      }}
    }});
    (function(){{
      var saved='cards';try{{saved=localStorage.getItem('prod_view')||'cards';}}catch(e){{}}
      if(saved==='table')setProdView('table');else setProdView('cards');
      var inp=document.getElementById('prod_live_search'),box=document.getElementById('prod_live_results'),emp=document.getElementById('prod_live_empty'),liveWrap=document.getElementById('prodLiveCardsWrap'),cw=document.getElementById('prodCardsWrap'),tw=document.getElementById('prodTableWrap');
      if(!inp||!box)return;
      var timer=null,hadServerQ=location.search.indexOf('q=')!==-1;
      function _t(s){{return (window.tr?window.tr(s):s);}}
      function escH(s){{var d=document.createElement('div');d.textContent=(s==null?'':String(s));return d.innerHTML;}}
      function restoreView(){{
        if(liveWrap){{liveWrap.style.display='none';liveWrap.innerHTML='';}}
        if(emp)emp.style.display='none';
        var cur='cards';try{{cur=localStorage.getItem('prod_view')||'cards';}}catch(e){{}}
        if(cw)cw.style.display=(cur==='table'?'none':'block');
        if(tw)tw.style.display=(cur==='table'?'block':'none');
        document.querySelectorAll('#prodCardsGrid .prod-card,#prodTableWrap tbody tr').forEach(function(el){{el.style.display='';}});
      }}
      function renderLive(items,q){{
        if(!q){{
          box.classList.remove('open');box.innerHTML='';
          if(hadServerQ){{location.href='/products';return;}}
          restoreView();
          return;
        }}
        if(!items.length){{
          if(cw)cw.style.display='none';
          if(tw)tw.style.display='none';
          if(liveWrap){{liveWrap.style.display='none';liveWrap.innerHTML='';}}
          if(emp){{
            var em=document.getElementById('prod_live_empty_msg');
            if(em)em.textContent=_t('لا توجد منتجات مطابقة لعبارة البحث')+' «'+q+'»';
            emp.style.display='flex';
          }}
          box.innerHTML='<div class="mut" style="padding:12px;text-align:center;font-size:13px">'+escH(_t('لا توجد منتجات مطابقة لبحثك'))+'</div>';
          box.classList.add('open');
          return;
        }}
        if(emp)emp.style.display='none';
        var ids={{}},allInDom=true;
        items.forEach(function(it){{
          ids[String(it.id)]=true;
          if(!document.querySelector('#prodCardsGrid .prod-card[data-prod-id="'+it.id+'"]'))allInDom=false;
        }});
        if(allInDom){{
          if(liveWrap){{liveWrap.style.display='none';liveWrap.innerHTML='';}}
          var cur='cards';try{{cur=localStorage.getItem('prod_view')||'cards';}}catch(e){{}}
          if(cw)cw.style.display=(cur==='table'?'none':'block');
          if(tw)tw.style.display=(cur==='table'?'block':'none');
          document.querySelectorAll('#prodCardsGrid .prod-card,#prodTableWrap tbody tr').forEach(function(el){{
            var pid=el.getAttribute('data-prod-id')||'';
            var ds=el.getAttribute('data-prod-search')||'';
            el.style.display=(ids[pid]||ds.indexOf(q.toLowerCase())!==-1)?'':'none';
          }});
        }}else if(liveWrap){{
          if(cw)cw.style.display='none';
          if(tw)tw.style.display='none';
          liveWrap.innerHTML='<div class="prod-cards-grid">'+items.map(function(it){{
            var descH=it.description?'<div class="mut" style="font-size:12.5px;line-height:1.5">'+escH(it.description.slice(0,105))+(it.description.length>105?'...':'')+'</div>':'';
            return '<div class="prod-card">'+
              '<div class="prod-card-top">'+
                '<a href="/products/'+it.id+'"><img src="'+escH(it.image_url)+'" class="prod-thumb-md" alt="" loading="lazy"></a>'+
                '<div style="flex:1;min-width:0"><a href="/products/'+it.id+'" style="font-weight:800;font-size:15px;color:var(--txt)">'+escH(it.name)+'</a>'+
                '<div class="mut" style="font-size:12px;margin-top:2px">'+(it.code?'<code>'+escH(it.code)+'</code> · ':'')+escH(it.category||_t('عام'))+' · '+escH(it.unit)+(it.barcode?' · '+escH(it.barcode):'')+'</div></div>'+
              '</div>'+descH+
              '<div class="row" style="justify-content:space-between;align-items:baseline;border-top:1px solid var(--line);padding-top:10px">'+
                '<div><div class="mut" style="font-size:11px">'+escH(_t('سعر التجزئة'))+'</div><div class="prod-price-main">'+Number(it.price_retail||0).toFixed(2)+' '+escH(_t('ج.م'))+'</div></div>'+
                '<span class="tag b">'+escH(_t('المخزون:'))+' '+Number(it.stock||0)+' '+escH(it.unit)+'</span>'+
              '</div>'+
              '<div class="row" style="justify-content:flex-end;gap:6px">'+
                '<a class="btn blue sm" href="/products/'+it.id+'">'+escH(_t('عرض التفاصيل'))+'</a>'+
                '<a class="btn gray sm" href="/products/'+it.id+'/edit">'+escH(_t('تعديل'))+'</a>'+
                '<form class="inline" method="post" action="/products/'+it.id+'/delete" data-confirm="هل أنت متأكد من حذف هذا السجل؟" data-del-name="'+escH(it.name)+'" data-del-type="منتج" data-del-effect="سيتم نقل المنتج إلى سلة المحذوفات وإخفاؤه من القوائم." data-del-undoable="نعم — قابل للاستعادة من مركز الاسترداد"><button type="submit" class="btn red sm">'+escH(_t('حذف'))+'</button></form>'+
              '</div>'+
            '</div>';
          }}).join('')+'</div>';
          liveWrap.style.display='block';
        }}
        box.innerHTML=items.slice(0,8).map(function(it){{
          return '<a class="prod-live-item" href="/products/'+it.id+'">'+
            '<img class="prod-thumb-sm" src="'+escH(it.image_url)+'" alt="">'+
            '<div style="flex:1;min-width:0"><div style="font-weight:700;font-size:13.5px">'+escH(it.name)+'</div>'+
            '<div class="mut" style="font-size:11.5px">'+(it.code?escH(it.code)+' · ':'')+escH(it.category||_t('عام'))+(it.barcode?' · '+escH(it.barcode):'')+' · '+escH(_t('المخزون:'))+' '+it.stock+' '+escH(it.unit)+'</div></div>'+
            '<b style="color:var(--acc);font-size:13px;white-space:nowrap">'+Number(it.price_retail||0).toFixed(2)+' '+escH(_t('ج.م'))+'</b></a>';
        }}).join('');
        box.classList.add('open');
      }}
      inp.addEventListener('input',function(){{
        var q=inp.value.trim();
        clearTimeout(timer);
        if(!q){{renderLive([], '');return;}}
        timer=setTimeout(function(){{
          fetch('/api/products/search?q='+encodeURIComponent(q)).then(function(r){{return r.json();}}).then(function(d){{
            if(inp.value.trim()===q && d && d.ok)renderLive(d.items||[],q);
          }}).catch(function(){{}});
        }},140);
      }});
      document.addEventListener('click',function(e){{
        if(!e.target.closest('.prod-live-wrap'))box.classList.remove('open');
      }});
    }})();
    </script>
    """
    return layout("المنتجات والمخزون", body, user, "/products", msg, con=con)

def product_form(user, p=None, error=""):
    p = p or {}
    pk = p.keys() if hasattr(p, "keys") else p
    g = lambda k, d="": esc(p[k]) if (p and k in pk and p[k] is not None) else d
    pid = g("id")
    cur_img = g("image")
    img_preview_html = (
        f'<div class="row" style="gap:10px;align-items:center">'
        f'<img src="/api/products/{pid}/image?v={esc(cur_img[:10])}" class="prod-thumb-lg" alt="">'
        f'<label class="permchip"><input type="checkbox" name="remove_image" value="1"> إزالة الصورة الحالية</label>'
        f'</div>'
        if (pid and cur_img) else '<span class="mut" style="font-size:12.5px">لا توجد صورة</span>'
    )
    body = products_subnav(user, "/products/new") + PRODUCT_FORM.format(
        title="تعديل منتج" if p else "منتج جديد",
        action_url=f"/products/{pid}" if pid else "/products",
        id=pid, name=g("name"), code=g("code"), unit=g("unit", "قطعة"), category=g("category"),
        cost=(esc(num(p["cost"])) if (p and "cost" in pk and p["cost"] is not None) else ""),
        price_wholesale=(esc(num(p["price_wholesale"])) if (p and "price_wholesale" in pk and p["price_wholesale"] is not None) else ""),
        price_retail=(esc(num(p["price_retail"])) if (p and "price_retail" in pk and p["price_retail"] is not None) else ""),
        stock=(esc(num(p["stock"])) if (p and "stock" in pk and p["stock"] is not None) else ""),
        min_stock=(esc(num(p["min_stock"])) if (p and "min_stock" in pk and p["min_stock"] is not None) else ""),
        barcode=g("barcode"), expiry_date=g("expiry_date"),
        description=g("description"), img_preview_html=img_preview_html,
        ico_info=icon("box", 15), ico_price=icon("coins", 15), ico_stock=icon("list", 15), ico_extra=icon("image", 15),
        unit2=g("unit2"), unit2_factor=g("unit2_factor", ""), unit2_price=g("unit2_price", ""), unit2_price_wholesale=g("unit2_price_wholesale", "")
    )
    if error:
        body = f'<div class="msg err"><span>{esc(error)}</span></div>' + body
    return layout("منتج", body, user, "/products", back_url=f"/products/{pid}" if pid else "/products")

PARTY_FORM = """
<div class="panel"><h3>{title}</h3><form method="post">
<input type="hidden" name="id" value="{id}">
<div class="grid2">
<div class="field"><label>الاسم *</label><input name="name" value="{name}" required></div>
<div class="field"><label>رقم التليفون</label><input name="phone" value="{phone}"></div>
<div class="field"><label>تليفون إضافي</label><input name="phone2" value="{phone2}"></div>
<div class="field"><label>العنوان</label><input name="address" value="{address}"></div>
{extra}
</div>
<div class="field"><label>ملاحظات</label><textarea name="notes" rows="2">{notes}</textarea></div>
<button class="btn">حفظ</button> <a class="btn gray" href="/{kind}s">رجوع</a></form></div>
"""

def clients_list(con, user, q="", msg="", page=1, per_page=40):
    from urllib.parse import quote
    page = max(1, int(page or 1))
    if q:
        pat = "%" + q + "%"
        total_cnt = con.execute("SELECT COUNT(*) c FROM clients WHERE active=1 AND (name LIKE ? OR phone LIKE ?)", (pat, pat)).fetchone()["c"]
        total_pages = max(1, (total_cnt + per_page - 1) // per_page)
        page = min(page, total_pages)
        rows = con.execute("SELECT * FROM clients WHERE active=1 AND (name LIKE ? OR phone LIKE ?) ORDER BY name LIMIT ? OFFSET ?",
                           (pat, pat, per_page, (page - 1) * per_page)).fetchall()
    else:
        total_cnt = con.execute("SELECT COUNT(*) c FROM clients WHERE active=1").fetchone()["c"]
        total_pages = max(1, (total_cnt + per_page - 1) // per_page)
        page = min(page, total_pages)
        rows = con.execute("SELECT * FROM clients WHERE active=1 ORDER BY name LIMIT ? OFFSET ?", (per_page, (page - 1) * per_page)).fetchall()
    bals = clients_balances_map(con)
    trs = []
    for c in rows:
        bal = bals.get(c["id"], 0.0)
        bal_html = f'<span class="tag r">{money(bal)}</span>' if bal > 0 else f'<span class="tag g">{money(bal)}</span>'
        typ = '<span class="tag b">جملة</span>' if c["type"] == "wholesale" else '<span class="tag g">تجزئة</span>'
        wa = f'<a class="btn blue sm" href="/debts/{c["id"]}">معاينة وإرسال التذكير</a> ' if bal > 0 else ""
        cells = [
            f'<input type="checkbox" class="bulk-chk" data-bulk-group="clients" value="{c["id"]}">',
            f'<a href="/clients/{c["id"]}">{esc(c["name"])}</a>', typ, esc(c["phone"]), esc(c["phone2"]), bal_html,
            wa + del_btn(f"/clients/{c['id']}/delete", c["name"], "عميل", "سيتم نقل العميل إلى سلة المحذوفات مع الحفاظ على الفواتير."),
        ]
        trs.append((cells, f'data-href="/clients/{c["id"]}" class="row-link"'))
    body = f"""<div class="row" style="margin-bottom:14px"><a class="btn" href="/clients/new">{icon("userplus", 16)} عميل جديد</a>
    <a class="btn blue" href="/export/clients">{icon("download", 16)} تصدير Excel</a>
    <form class="inline" method="get"><input class="search-input" name="q" value="{esc(q)}" placeholder="بحث بالاسم أو التليفون..."> <button class="btn gray">{icon("search", 15)} بحث</button></form></div>"""
    base_u = f"/clients?q={quote(q)}" if q else "/clients"
    pager = _pager(base_u, page, total_pages, total_cnt, "&" if q else "?")
    body += bulk_toolbar("/clients/bulk-delete", "عملاء", "سيتم نقل العملاء المحددين إلى سلة المحذوفات.", "نعم — قابل للاستعادة من مركز الاسترداد", table_id="clients")
    chk_hdr = ("__raw__", '<input type="checkbox" class="bulk-all" data-bulk-group="clients" title="تحديد الكل">')
    body += table([chk_hdr, "العميل", "النوع", "تليفون", "تليفون ٢", "المديونية", ""], trs, "لا يوجد عملاء بعد", 'data-server-paged="1"') + pager
    return layout("العملاء", body, user, "/clients", msg, con=con)

def client_form(user, c=None, error=""):
    c = c or {}
    g = lambda k, d="": esc(c[k]) if c and k in c.keys() and c[k] is not None else d
    typ = c["type"] if c and "type" in c.keys() else "retail"
    extra = f"""<div class="field"><label>نوع التعامل</label><select name="type">
    <option value="retail"{' selected' if typ=='retail' else ''}>تجزئة</option>
    <option value="wholesale"{' selected' if typ=='wholesale' else ''}>جملة</option></select></div>
    <div class="field"><label>البريد الإلكتروني</label><input name="email" type="email" value="{g('email')}"></div>"""
    body = PARTY_FORM.format(title="تعديل عميل" if c else "عميل جديد", kind="client",
        id=g("id"), name=g("name"), phone=g("phone"), phone2=g("phone2"), address=g("address"),
        extra=extra, notes=g("notes"))
    if error:
        body = f'<div class="msg err"><span>{esc(error)}</span></div>' + body
    return layout("عميل", body, user, "/clients", back_url=f"/clients/{g('id')}" if g("id") else "/clients")

def suppliers_list(con, user, q="", msg="", page=1, per_page=40):
    from urllib.parse import quote
    page = max(1, int(page or 1))
    if q:
        pat = "%" + q + "%"
        total_cnt = con.execute("SELECT COUNT(*) c FROM suppliers WHERE active=1 AND (name LIKE ? OR company LIKE ?)", (pat, pat)).fetchone()["c"]
        total_pages = max(1, (total_cnt + per_page - 1) // per_page)
        page = min(page, total_pages)
        rows = con.execute("SELECT * FROM suppliers WHERE active=1 AND (name LIKE ? OR company LIKE ?) ORDER BY name LIMIT ? OFFSET ?",
                           (pat, pat, per_page, (page - 1) * per_page)).fetchall()
    else:
        total_cnt = con.execute("SELECT COUNT(*) c FROM suppliers WHERE active=1").fetchone()["c"]
        total_pages = max(1, (total_cnt + per_page - 1) // per_page)
        page = min(page, total_pages)
        rows = con.execute("SELECT * FROM suppliers WHERE active=1 ORDER BY name LIMIT ? OFFSET ?", (per_page, (page - 1) * per_page)).fetchall()
    bals = suppliers_balances_map(con)
    trs = []
    for s in rows:
        bal = bals.get(s["id"], 0.0)
        bal_html = f'<span class="tag r">{money(bal)}</span>' if bal > 0 else f'<span class="tag g">{money(bal)}</span>'
        cells = [
            f'<input type="checkbox" class="bulk-chk" data-bulk-group="suppliers" value="{s["id"]}">',
            f'<a href="/suppliers/{s["id"]}">{esc(s["name"])}</a>', esc(s["company"]), esc(s["phone"]), esc(s["phone2"]), bal_html,
            del_btn(f"/suppliers/{s['id']}/delete", s["name"], "مورد", "سيتم نقل المورد إلى سلة المحذوفات مع الحفاظ على فواتير الشراء."),
        ]
        trs.append((cells, f'data-href="/suppliers/{s["id"]}" class="row-link"'))
    body = f"""<div class="row" style="margin-bottom:14px"><a class="btn" href="/suppliers/new">{icon("plus", 16)} مورد جديد</a>
    <a class="btn blue" href="/export/suppliers">{icon("download", 16)} تصدير Excel</a>
    <form class="inline" method="get"><input class="search-input" name="q" value="{esc(q)}" placeholder="بحث بالاسم..."> <button class="btn gray">{icon("search", 15)} بحث</button></form></div>"""
    base_u = f"/suppliers?q={quote(q)}" if q else "/suppliers"
    pager = _pager(base_u, page, total_pages, total_cnt, "&" if q else "?")
    body += bulk_toolbar("/suppliers/bulk-delete", "موردون", "سيتم نقل الموردين المحددين إلى سلة المحذوفات.", "نعم — قابل للاستعادة من مركز الاسترداد", table_id="suppliers")
    chk_hdr = ("__raw__", '<input type="checkbox" class="bulk-all" data-bulk-group="suppliers" title="تحديد الكل">')
    body += table([chk_hdr, "المورد", "الشركة", "تليفون", "تليفون ٢", "مستحق له (علينا)", ""], trs, "لا يوجد موردون بعد", 'data-server-paged="1"') + pager
    return layout("الموردون", body, user, "/suppliers", msg, con=con)

def supplier_form(user, s=None, error=""):
    s = s or {}
    g = lambda k, d="": esc(s[k]) if s and s[k] is not None else d
    extra = f'<div class="field"><label>الشركة التابع لها</label><input name="company" value="{g("company")}"></div><div></div>'
    body = PARTY_FORM.format(title="تعديل مورد" if s else "مورد جديد", kind="supplier",
        id=g("id"), name=g("name"), phone=g("phone"), phone2=g("phone2"), address=g("address"),
        extra=extra, notes=g("notes"))
    if error:
        body = f'<div class="msg err"><span>{esc(error)}</span></div>' + body
    return layout("مورد", body, user, "/suppliers", back_url=f"/suppliers/{g('id')}" if g("id") else "/suppliers")

DEBT_TEMPLATE_AR = "عميلنا العزيز {name}، تحية طيبة.\nنود تذكيركم بسداد المديونية المستحقة لشركة Friday بقيمة {amount} ج.م.\nشاكرين حسن تعاونكم."
DEBT_TEMPLATE_EN = "Dear {name}, this is a friendly reminder that your outstanding balance is {amount} EGP. Please contact us if you have already completed your payment. Thank you."

def _channel_status_badges(con):
    smtp_ok = bool(get_setting(con, "smtp_host", "") and get_setting(con, "smtp_user", "") and get_setting(con, "smtp_pass", ""))
    wh_ok = bool(get_setting(con, "reminder_webhook_url", "").startswith(("http://", "https://")))
    return smtp_ok, wh_ok

def _rem_status_badge(status):
    m = {
        "sent": ('g', 'تم الإرسال'),
        "whatsapp_opened": ('b', 'تم تجهيز واتساب ولم يُؤكَّد الإرسال من مزود'),
        "logged_manual": ('y', 'مسجل يدوياً'),
        "failed": ('r', 'فشل الإرسال'),
    }
    cls, lbl = m.get(status, ('b', status))
    return f'<span class="tag {cls}">{esc(lbl)}</span>'

def debts_page(con, user, msg="", error=""):
    clients = con.execute("SELECT * FROM clients WHERE active=1 ORDER BY name").fetchall()
    # Aggregate invoices & payments in 2 fast queries (zero N+1)
    inv_agg = {r["party_id"]: (r["tot"], r["cnt"]) for r in con.execute("""
        SELECT party_id, COALESCE(SUM(total),0) tot,
               SUM(CASE WHEN total - paid > 0.001 THEN 1 ELSE 0 END) cnt
        FROM invoices WHERE kind='sale' AND status NOT IN ('returned','cancelled') GROUP BY party_id""").fetchall()}
    pay_agg = {r["party_id"]: r["s"] for r in con.execute("""
        SELECT party_id, COALESCE(SUM(amount),0) s
        FROM payments WHERE direction='collect' AND party_kind='client' GROUP BY party_id""").fetchall()}
    last_rem = {}
    for r in con.execute("SELECT * FROM debt_reminders ORDER BY id DESC LIMIT 500").fetchall():
        if r["client_id"] not in last_rem:
            last_rem[r["client_id"]] = r

    debtors = []
    open_inv_total = 0
    for c in clients:
        tot_inv, open_cnt = inv_agg.get(c["id"], (0.0, 0))
        tot_paid = pay_agg.get(c["id"], 0.0)
        bal = tot_inv - tot_paid
        if bal > 0.001:
            open_inv_total += open_cnt
            debtors.append((c, tot_inv, tot_paid, bal, open_cnt))

    total_debt = sum(d[3] for d in debtors)
    smtp_ok, wh_ok = _channel_status_badges(con)
    sent_today = con.execute("SELECT COUNT(*) c FROM debt_reminders WHERE created_at LIKE ? AND status IN ('sent','whatsapp_opened','logged_manual')", (today() + "%",)).fetchone()["c"]

    trs = []
    for c, tot_inv, tot_paid, bal, open_cnt in debtors:
        lr = last_rem.get(c["id"])
        lr_html = (f'{esc(lr["created_at"][:16])} {_rem_status_badge(lr["status"])}') if lr else '<span class="mut">—</span>'
        email_v = (c["email"] if "email" in c.keys() else "") or "—"
        cells = [
            f'<a href="/clients/{c["id"]}">{esc(c["name"])}</a>',
            esc(c["phone"] or "—"),
            esc(email_v),
            str(open_cnt),
            cur(tot_inv),
            cur(tot_paid),
            f'<span class="tag r">{cur(bal)}</span>',
            lr_html,
            f'<a class="btn blue sm" href="/debts/{c["id"]}">معاينة وإرسال التذكير</a>',
        ]
        trs.append((cells, f'data-href="/debts/{c["id"]}" class="row-link"'))

    hist_rows = con.execute("""SELECT d.*, c.name cname FROM debt_reminders d
        LEFT JOIN clients c ON c.id=d.client_id ORDER BY d.id DESC LIMIT 50""").fetchall()
    h_trs = [[
        esc(r["created_at"]),
        f'<a href="/debts/{r["client_id"]}">{esc(r["cname"] or "#" + str(r["client_id"]))}</a>',
        cur(r["amount"]),
        esc(r["channel"]),
        esc(r["recipient"] or "—"),
        _rem_status_badge(r["status"]) + (f'<div class="mut" style="font-size:11px">{esc(r["error_msg"])}</div>' if r["error_msg"] else ""),
        esc(r["sent_by"]),
    ] for r in hist_rows]

    err_html = f'<div class="msg err"><span>{esc(error)}</span></div>' if error else ""
    body = f"""{err_html}
    <div class="cards">
      <div class="card beam-card"><span class="beam-ring" aria-hidden="true"></span><div class="k">إجمالي المديونيات</div><div class="v r">{cur(total_debt)}</div></div>
      <div class="card"><div class="k">العملاء المدينون</div><div class="v y">{len(debtors)}</div></div>
      <div class="card"><div class="k">الفواتير غير الخالصة</div><div class="v b">{open_inv_total}</div></div>
      <div class="card"><div class="k">تذكيرات اليوم</div><div class="v g">{sent_today}</div></div>
    </div>

    <div class="panel">
      <h3>{icon("bell", 18)} حالة قنوات التذكير</h3>
      <div class="detail-grid" style="margin-bottom:8px">
        <div class="detail-kv"><div class="dk">واتساب (يدوي عبر wa.me)</div><div class="dv"><span class="tag b">مُعدّ وجاهز</span><div class="mut" style="font-size:11.5px;margin-top:4px">واتساب يفتح عندك للإرسال اليدوي ولا يُعتبر مُرسلاً تلقائياً</div></div></div>
        <div class="detail-kv"><div class="dk">بريد إلكتروني (SMTP)</div><div class="dv">{'<span class="tag g">مُعدّ وجاهز</span>' if smtp_ok else '<span class="tag r">غير مُعدّ</span> <a href="/settings" style="font-size:12px">الإعدادات</a>'}<div class="mut" style="font-size:11.5px;margin-top:4px">{'جاهز للإرسال' if smtp_ok else 'قناة البريد غير مُعدّة — لن تُعرض حالة إرسال ناجحة'}</div></div></div>
        <div class="detail-kv"><div class="dk">Webhook / بوابة SMS</div><div class="dv">{'<span class="tag g">مُعدّ وجاهز</span>' if wh_ok else '<span class="tag r">غير مُعدّ</span> <a href="/settings" style="font-size:12px">الإعدادات</a>'}<div class="mut" style="font-size:11.5px;margin-top:4px">{'جاهز للإرسال' if wh_ok else 'قناة الرسائل غير مُعدّة — لن تُعرض حالة إرسال ناجحة'}</div></div></div>
        <div class="detail-kv"><div class="dk">سجل داخلي فقط</div><div class="dv"><span class="tag g">مُعدّ وجاهز</span></div></div>
      </div>
    </div>

    <div class="panel">
      <h3>العملاء المدينون ({len(debtors)}) - {cur(total_debt)}</h3>
      {table(["العميل", "تليفون", "البريد الإلكتروني", "فواتير غير مسددة", "إجمالي الفواتير", "المدفوع", "الرصيد المتبقي", "آخر تذكير", ""], trs, "لا يوجد عملاء عليهم ديون مستحقة")}
    </div>

    <div class="panel">
      <h3>{icon("history", 18)} سجل التذكيرات</h3>
      {table(["التاريخ", "العميل", "المبلغ", "القناة", "المستلم", "الحالة", "بواسطة"], h_trs, "لا يوجد سجل تذكير")}
    </div>"""
    return layout("إدارة تذكير الديون", body, user, "/debts", msg, con=con)

def debt_client_page(con, user, cid, msg="", error="", wa_open_url=""):
    c = con.execute("SELECT * FROM clients WHERE id=? AND active=1", (cid,)).fetchone()
    if not c:
        return layout("غير موجود", '<div class="msg err"><span>السجل غير موجود</span></div>', user, "/debts", back_url="/debts", con=con)
    tot_inv = con.execute("SELECT COALESCE(SUM(total),0) s FROM invoices WHERE kind='sale' AND party_id=? AND status NOT IN ('returned','cancelled')", (cid,)).fetchone()["s"]
    tot_paid = con.execute("SELECT COALESCE(SUM(amount),0) s FROM payments WHERE direction='collect' AND party_kind='client' AND party_id=?", (cid,)).fetchone()["s"]
    bal = tot_inv - tot_paid
    open_invs = con.execute("""SELECT * FROM invoices WHERE kind='sale' AND party_id=? AND status NOT IN ('returned','cancelled')
        AND total - paid > 0.001 ORDER BY date DESC, id DESC""", (cid,)).fetchall()
    pays = con.execute("SELECT * FROM payments WHERE direction='collect' AND party_kind='client' AND party_id=? ORDER BY date DESC, id DESC LIMIT 50", (cid,)).fetchall()
    rems = con.execute("SELECT * FROM debt_reminders WHERE client_id=? ORDER BY id DESC LIMIT 50", (cid,)).fetchall()
    rec = recent_reminder(con, cid, hours=12)
    smtp_ok, wh_ok = _channel_status_badges(con)

    inv_rows = [([f'<a href="/invoices/{v["id"]}">#{v["id"]}</a>', v["date"], cur(v["total"]), cur(v["paid"]),
                  f'<span class="tag r">{cur(v["total"] - v["paid"])}</span>', esc(v["notes"] or "—")],
                 f'data-href="/invoices/{v["id"]}" class="row-link"') for v in open_invs]
    pay_rows = [([f'<a href="/payments/{p["id"]}">#{p["id"]}</a>', p["date"], cur(p["amount"]), esc(p["method"]), esc(p["notes"] or "—")],
                 f'data-href="/payments/{p["id"]}" class="row-link"') for p in pays]
    rem_rows = [[esc(r["created_at"]), cur(r["amount"]), esc(r["channel"]), esc(r["recipient"] or "—"),
                 _rem_status_badge(r["status"]) + (f'<div class="mut" style="font-size:11px">{esc(r["error_msg"])}</div>' if r["error_msg"] else ""),
                 esc(r["sent_by"]), esc(r["message"]),
                 del_btn(f"/debts/{cid}/reminders/{r['id']}/delete", f"تذكير #{r['id']}", "تذكير دين", "سيتم حذف سجل التذكير فقط دون تغيير رصيد العميل.", "حذف نهائي لا يمكن التراجع عنه", label="") if user.get("role") == "admin" else ""] for r in rems]

    c_email = (c["email"] if "email" in c.keys() else "") or ""
    dup_warn = ""
    if rec:
        dup_warn = f"""<div class="msg err" style="margin-bottom:12px">
          <span>تم تسجيل تذكير خلال آخر 12 ساعة لهذا العميل. ({esc(rec["created_at"])})</span>
          <label class="permchip"><input type="checkbox" name="force_resend" value="1"> تأكيد الإرسال مرة أخرى</label>
        </div>"""

    wa_box = ""
    if wa_open_url:
        wa_box = f"""<div class="msg ok">
          <span>تم تجهيز رابط واتساب - الإرسال الفعلي يتم من واتساب بعد فتح الرابط</span>
          <a class="btn blue sm" href="{esc(wa_open_url)}" target="_blank" rel="noopener">{icon("external", 14)} فتح رابط واتساب</a>
        </div>"""

    err_html = f'<div class="msg err"><span>{esc(error)}</span></div>' if error else ""
    body = f"""{err_html}{wa_box}
    <div class="panel">
      <div class="row" style="justify-content:space-between;margin-bottom:10px">
        <h3>{icon("users", 18)} {esc(c["name"])}</h3>
        <div class="row">
          <a class="btn gray sm" href="/clients/{cid}">كشف حساب عميل</a>
          <a class="btn gray sm" href="/clients/{cid}/edit">تعديل البيانات</a>
        </div>
      </div>
      <div class="detail-grid" style="margin-bottom:0">
        <div class="detail-kv"><div class="dk">رقم التليفون</div><div class="dv">{esc(c["phone"] or "بيانات غير متوفرة")}</div></div>
        <div class="detail-kv"><div class="dk">البريد الإلكتروني</div><div class="dv">{esc(c_email or "بيانات غير متوفرة")}</div></div>
        <div class="detail-kv"><div class="dk">إجمالي الفواتير</div><div class="dv">{cur(tot_inv)}</div></div>
        <div class="detail-kv"><div class="dk">المدفوع</div><div class="dv" style="color:var(--acc)">{cur(tot_paid)}</div></div>
        <div class="detail-kv"><div class="dk">الرصيد المتبقي</div><div class="dv" style="color:var(--{'bad' if bal>0 else 'acc'})">{cur(bal)}</div></div>
      </div>
    </div>

    <div class="panel">
      <h3>{icon("send", 18)} معاينة وإرسال التذكير</h3>
      <div class="row" style="margin-bottom:10px">
        <button type="button" class="btn gray sm" onclick="applyRemTpl('ar')">القالب العربي</button>
        <button type="button" class="btn gray sm" onclick="applyRemTpl('en')">القالب الإنجليزي</button>
      </div>
      <form method="post" action="/debts/{cid}/remind">
        {dup_warn}
        <div class="grid2">
          <div class="field"><label>قناة الإرسال</label>
            <select name="channel" id="rem_channel">
              <option value="whatsapp">واتساب (يدوي عبر wa.me)</option>
              <option value="email">بريد إلكتروني (SMTP) — {'مُعدّ وجاهز' if smtp_ok else 'غير مُعدّ'}</option>
              <option value="webhook">Webhook / بوابة SMS — {'مُعدّ وجاهز' if wh_ok else 'غير مُعدّ'}</option>
              <option value="manual_log">سجل داخلي فقط</option>
            </select>
          </div>
          <div class="field"><label>المبلغ</label><input name="amount" id="rem_amount" type="number" step="any" value="{money(max(bal, 0)).replace(',', '')}" oninput="updateRemPreview()"></div>
        </div>
        <div class="field"><label>الرسالة ({'{name}'}, {'{amount}'})</label>
          <textarea name="template" id="rem_tpl" rows="3" oninput="updateRemPreview()">{esc(DEBT_TEMPLATE_AR)}</textarea>
        </div>
        <div class="inv-info-card" style="margin-bottom:14px">
          <div class="mut" style="font-size:11.5px;font-weight:700;margin-bottom:4px">معاينة التذكير</div>
          <div id="rem_preview_box" style="white-space:pre-wrap"></div>
        </div>
        <button class="btn" {'disabled' if bal <= 0 else ''}>{icon("send", 15)} إرسال التذكير</button>
        <a class="btn gray" href="/debts">رجوع</a>
      </form>
    </div>

    <div class="grid2">
      <div class="panel"><h3>{icon("receipt", 18)} الفواتير غير الخالصة ({len(open_invs)})</h3>
        {table(["رقم", "التاريخ", "الإجمالي", "المدفوع", "الباقي", "ملاحظات"], inv_rows, "لا توجد فواتير مفتوحة")}
      </div>
      <div class="panel"><h3>{icon("coins", 18)} التحصيلات</h3>
        {table(["رقم", "التاريخ", "المبلغ", "الطريقة", "ملاحظات"], pay_rows, "لا توجد دفعات")}
      </div>
    </div>

    <div class="panel"><h3>{icon("history", 18)} سجل التذكيرات</h3>
      {table(["التاريخ", "المبلغ", "القناة", "المستلم", "الحالة", "بواسطة", "الرسالة", ""], rem_rows, "لا يوجد سجل تذكير")}
    </div>

    <script>
    var _C_NAME={json.dumps(c["name"], ensure_ascii=False)};
    var _TPL_AR={json.dumps(DEBT_TEMPLATE_AR, ensure_ascii=False)};
    var _TPL_EN={json.dumps(DEBT_TEMPLATE_EN, ensure_ascii=False)};
    function applyRemTpl(lang){{
     document.getElementById('rem_tpl').value=(lang==='en'?_TPL_EN:_TPL_AR);
     updateRemPreview();
    }}
    function updateRemPreview(){{
     var t=document.getElementById('rem_tpl').value||'';
     var a=document.getElementById('rem_amount').value||'0';
     document.getElementById('rem_preview_box').textContent=t.split('{{name}}').join(_C_NAME).split('{{amount}}').join(a);
    }}
    document.addEventListener('DOMContentLoaded',updateRemPreview);
    </script>"""
    return layout(f"إدارة تذكير الديون - {c['name']}", body, user, "/debts", msg, back_url="/debts", con=con)

def party_statement(con, user, kind, pid, msg="", error=""):
    if kind == "client":
        p = con.execute("SELECT * FROM clients WHERE id=?", (pid,)).fetchone()
        if not p:
            return layout("غير موجود", '<div class="msg err">السجل غير موجود</div>', user, "/clients", back_url="/clients", con=con)
        return client_360_page(con, user, p, msg=msg, error=error)
    p = con.execute("SELECT * FROM suppliers WHERE id=?", (pid,)).fetchone()
    if not p:
        return layout("غير موجود", '<div class="msg err">السجل غير موجود</div>', user, "/suppliers", back_url="/suppliers", con=con)
    bal = supplier_balance(con, pid)
    invs = con.execute("SELECT * FROM invoices WHERE kind='purchase' AND party_id=? ORDER BY date DESC, id DESC", (pid,)).fetchall()
    pays = con.execute("SELECT * FROM payments WHERE direction='pay' AND party_kind='supplier' AND party_id=? ORDER BY date DESC, id DESC", (pid,)).fetchall()
    info = f"""<div class="panel"><h3>{esc(p['name'])}</h3>
    <div class="row mut">تليفون: {esc(p['phone'] or '—')} {('/ ' + esc(p['phone2'])) if p['phone2'] else ''} | عنوان: {esc(p['address'] or '—')}</div>
    <div style="margin-top:10px">الرصيد الحالي: <b style="font-size:20px">{cur(bal)}</b>
    {'<span class="tag r">مستحق له</span>' if bal>0 else ''}</div>
    <div class="row" style="margin-top:12px"><a class="btn sm" href="/suppliers/{pid}/edit">{icon("pencil", 15)} تعديل البيانات</a>
    <a class="btn blue sm" href="/invoices/new?kind=purchase&party={pid}">+ فاتورة جديدة</a>
    <a class="btn gray sm" href="/payments/new?direction=pay&party_kind=supplier&party_id={pid}">+ دفع</a>
    {del_btn(f"/suppliers/{pid}/delete", p["name"], "مورد", "سيتم نقل المورد إلى سلة المحذوفات مع الحفاظ على فواتير الشراء.")}</div></div>"""
    inv_rows = [([f'<a href="/invoices/{v["id"]}">#{v["id"]}</a>' + (' <span class="tag r">مرتجع</span>' if v["status"] == "returned" else (' <span class="tag r">ملغاة</span>' if v["status"] == "cancelled" else "")), v["date"],
                 cur(v["total"]), cur(v["paid"]),
                 cur(0) if v["status"] in ("returned", "cancelled") else cur(v["total"] - v["paid"]), esc(v["notes"])],
                 f'data-href="/invoices/{v["id"]}" class="row-link"') for v in invs]
    pay_rows = [([f'<a href="/payments/{p2["id"]}">#{p2["id"]}</a>', p2["date"], cur(p2["amount"]), esc(p2["method"]), esc(p2["notes"])],
                 f'data-href="/payments/{p2["id"]}" class="row-link"') for p2 in pays]
    body = info + '<div class="panel"><h3>الفواتير</h3>' + table(["رقم", "التاريخ", "الإجمالي", "المدفوع", "الباقي", "ملاحظات"], inv_rows, "لا توجد فواتير") + "</div>"
    body += '<div class="panel"><h3>المدفوعات</h3>' + table(["رقم", "التاريخ", "المبلغ", "الطريقة", "ملاحظات"], pay_rows, "لا توجد حركات") + "</div>"
    body += '<a class="btn gray" href="/suppliers">رجوع</a>'
    return layout("كشف حساب مورد", body, user, "/suppliers", msg, back_url="/suppliers", con=con)

def client_360_page(con, user, p, msg="", error=""):
    cid = p["id"]
    bal = client_balance(con, cid)
    invs = con.execute("SELECT * FROM invoices WHERE kind='sale' AND party_id=? ORDER BY date DESC, id DESC", (cid,)).fetchall()
    pays = con.execute("SELECT * FROM payments WHERE direction='collect' AND party_kind='client' AND party_id=? ORDER BY date DESC, id DESC", (cid,)).fetchall()
    active_invs = [v for v in invs if v["status"] not in ("returned", "cancelled")]
    ret_invs = [v for v in invs if v["status"] in ("returned", "cancelled")]
    total_purchases = sum(float(v["total"] or 0) for v in active_invs)
    total_payments = sum(float(py["amount"] or 0) for py in pays)
    aov = (total_purchases / len(active_invs)) if active_invs else 0.0
    last_purchase = active_invs[0]["date"] if active_invs else "—"

    top_prods = con.execute("""
        SELECT i.name, i.product_id, SUM(i.qty) q, SUM(i.qty*i.price) tot
        FROM invoice_items i JOIN invoices v ON v.id=i.invoice_id
        WHERE v.kind='sale' AND v.party_id=? AND v.status NOT IN ('returned','cancelled')
        GROUP BY i.name ORDER BY q DESC LIMIT 8
    """, (cid,)).fetchall()

    users_rows = con.execute("SELECT id, username, COALESCE(NULLIF(display_name,''), username) dn FROM users ORDER BY dn").fetchall()
    assigned_uid = p["assigned_user_id"] if "assigned_user_id" in p.keys() else None
    assigned_name = next((u2["dn"] for u2 in users_rows if u2["id"] == assigned_uid), "—")
    seg_val = (p["segment"] if "segment" in p.keys() and p["segment"] else ("vip" if total_purchases >= 20000 else ("debtor" if bal > 0 else "regular")))
    tags_val = (p["tags"] if "tags" in p.keys() else "") or ""

    # Running Debt Timeline (oldest -> newest, then reverse for display)
    events = []
    for v in active_invs:
        events.append((v["date"], v["id"], "invoice", f"فاتورة بيع #{v['id']}", float(v["total"] or 0), f"/invoices/{v['id']}"))
    for py in pays:
        events.append((py["date"], py["id"], "payment", f"دفعة #{py['id']} ({py['method']})", -float(py["amount"] or 0), f"/payments/{py['id']}"))
    events.sort(key=lambda x: (x[0], 0 if x[2] == "invoice" else 1, x[1]))
    running = 0.0
    debt_tl = []
    for dt, eid, etp, lbl, delta, url in events:
        running += delta
        debt_tl.append((dt, lbl, delta, running, url))
    debt_tl.reverse()

    notes_rows = con.execute("SELECT * FROM client_notes WHERE client_id=? ORDER BY id DESC LIMIT 50", (cid,)).fetchall()
    docs_rows = con.execute("SELECT * FROM client_documents WHERE client_id=? ORDER BY id DESC LIMIT 50", (cid,)).fetchall()
    fups_rows = con.execute("""
        SELECT cf.*, COALESCE(NULLIF(u.display_name,''), u.username, '—') uname
        FROM client_followups cf LEFT JOIN users u ON u.id=cf.assigned_to
        WHERE cf.client_id=? ORDER BY cf.status='pending' DESC, cf.due_date ASC, cf.id DESC LIMIT 50
    """, (cid,)).fetchall()
    act_rows = con.execute("""
        SELECT * FROM activity
        WHERE (record_type='client' AND record_id=?)
           OR (record_type='invoice' AND record_id IN (SELECT id FROM invoices WHERE kind='sale' AND party_id=?))
           OR (record_type='payment' AND record_id IN (SELECT id FROM payments WHERE party_kind='client' AND party_id=?))
        ORDER BY id DESC LIMIT 40
    """, (cid, cid, cid)).fetchall()

    p_email = (p["email"] if "email" in p.keys() else "") or ""
    seg_opts = "".join(f'<option value="{k}"{" selected" if seg_val==k else ""}>{lbl}</option>' for k, lbl in [
        ("regular", "منتظم"), ("vip", "VIP / كبار العملاء"), ("wholesale", "جملة"), ("debtor", "متابعة مديونية"), ("inactive", "غير نشط")])
    ass_opts = '<option value="">-- غير معين --</option>' + "".join(
        f'<option value="{u2["id"]}"{" selected" if assigned_uid==u2["id"] else ""}>{esc(u2["dn"])}</option>' for u2 in users_rows)
    tags_html = " ".join(f'<span class="tag b">{esc(t.strip())}</span>' for t in tags_val.split(",") if t.strip()) if tags_val else '<span class="mut">—</span>'

    inv_rows = [([f'<a href="/invoices/{v["id"]}">#{v["id"]}</a>' + (' <span class="tag r">مرتجع</span>' if v["status"] == "returned" else (' <span class="tag r">ملغاة</span>' if v["status"] == "cancelled" else "")),
                  v["date"], cur(v["total"]), cur(v["paid"]),
                  cur(0) if v["status"] in ("returned", "cancelled") else cur(v["total"] - v["paid"]), esc(v["notes"])],
                 f'data-href="/invoices/{v["id"]}" class="row-link"') for v in invs]
    ret_rows = [([f'<a href="/invoices/{v["id"]}">#{v["id"]}</a>', v["date"], '<span class="tag r">' + ('ملغاة' if v["status"] == 'cancelled' else 'مرتجع') + '</span>',
                  cur(v["total"]), esc((v["cancel_reason"] if "cancel_reason" in v.keys() else "") or v["notes"] or "—")],
                 f'data-href="/invoices/{v["id"]}" class="row-link"') for v in ret_invs]
    pay_rows = [([f'<a href="/payments/{p2["id"]}">#{p2["id"]}</a>', p2["date"], cur(p2["amount"]), esc(p2["method"]),
                  (f'<a href="/invoices/{p2["invoice_id"]}">#{p2["invoice_id"]}</a>' if p2["invoice_id"] else "—"), esc(p2["notes"])],
                 f'data-href="/payments/{p2["id"]}" class="row-link"') for p2 in pays]
    top_p_rows = [[(f'<a href="/products/{tp["product_id"]}">{esc(tp["name"])}</a>' if tp["product_id"] else esc(tp["name"])),
                   money(num(tp["q"])), cur(tp["tot"])] for tp in top_prods]
    debt_tl_rows = [([d[0], f'<a href="{d[4]}">{esc(d[1])}</a>',
                      f'<span class="tag {"r" if d[2]>0 else "g"}">{"+" if d[2]>0 else ""}{cur(d[2])}</span>',
                      f'<b>{cur(d[3])}</b>'], f'data-href="{d[4]}" class="row-link"') for d in debt_tl[:40]]
    act_tl_rows = [([a["ts"], esc(a["username"]), esc(a["action"]), esc(a["details"]),
                     f'<a class="btn gray sm" href="/activity/{a["id"]}">عرض</a>'], f'data-href="/activity/{a["id"]}" class="row-link"') for a in act_rows]

    notes_html = "".join(
        f'<div class="tl-item"><div class="row" style="justify-content:space-between"><b>{esc(n["author_name"])}</b>'
        f'<span class="row"><span class="mut" style="font-size:11.5px">{esc(n["created_at"])}</span>'
        + (del_btn(f"/clients/{cid}/notes/{n['id']}/delete", n["note"][:40], "ملاحظة عميل", "سيتم حذف الملاحظة نهائياً.", "حذف نهائي لا يمكن التراجع عنه", label="") if (can(user, "clients_manage") or n["author_id"] == user["id"]) else "")
        + f'</span></div><div style="margin-top:4px">{esc(n["note"])}</div></div>'
        for n in notes_rows
    ) or '<div class="mut">لا توجد ملاحظات مسجلة</div>'
    docs_html = "".join(
        f'<div class="row" style="justify-content:space-between;padding:8px 10px;border:1px solid var(--line);border-radius:10px;margin-bottom:6px">'
        f'<div><b>{esc(d["title"] or d["file_name"])}</b><div class="mut" style="font-size:11.5px">{esc(d["file_name"])} · {esc(d["created_at"])} · {esc(d["uploaded_by"])}</div></div>'
        f'<span class="row"><a class="btn blue sm" href="/api/clients/documents/{d["id"]}?download=1">{icon("download", 14)} تحميل</a>'
        + (del_btn(f"/clients/{cid}/documents/{d['id']}/delete", d["title"] or d["file_name"], "مستند عميل", "سيتم حذف المستند المرفق نهائياً.", "حذف نهائي لا يمكن التراجع عنه", label="") if (can(user, "clients_manage") or d["uploaded_by"] == user["username"]) else "")
        + '</span></div>'
        for d in docs_rows
    ) or '<div class="mut">لا توجد مستندات مرفوعة</div>'
    fups_html = "".join(
        f'<div class="row" style="justify-content:space-between;padding:8px 10px;border:1px solid var(--line);border-radius:10px;margin-bottom:6px">'
        f'<div><span class="tag {"g" if fu["status"]=="done" else "y"}">{esc("تمت" if fu["status"]=="done" else "قيد المتابعة")}</span> <b>{esc(fu["due_date"])}</b> — {esc(fu["note"])}'
        f'<div class="mut" style="font-size:11.5px">المسؤول: {esc(fu["uname"])}</div></div>'
        f'<span class="row">'
        + (f'<form class="inline" method="post" action="/clients/followups/{fu["id"]}/done?cid={cid}"><button class="btn sm">تم</button></form>' if fu["status"] != "done" else "")
        + (del_btn(f"/clients/{cid}/followups/{fu['id']}/delete", fu["note"][:40], "تذكير متابعة", "سيتم حذف تذكير المتابعة نهائياً.", "حذف نهائي لا يمكن التراجع عنه", label="") if (can(user, "clients_manage") or fu["created_by"] == user["username"]) else "")
        + '</span></div>' for fu in fups_rows
    ) or '<div class="mut">لا توجد تذكيرات متابعة</div>'

    err_html = f'<div class="msg err"><span>{esc(error)}</span></div>' if error else ""
    chat_emp_btn = f'<a class="btn purple sm" href="/chat">{icon("chat", 14)} محادثات الفريق</a>'
    body = f"""{err_html}
    <div class="panel">
      <div class="row" style="justify-content:space-between;margin-bottom:12px">
        <div>
          <h3 style="font-size:20px">{icon("users", 20)} ملف العميل 360° — {esc(p['name'])} <span class="tag b">{esc(seg_val.upper())}</span></h3>
          <div class="row" style="margin-top:6px">{tags_html}</div>
        </div>
        <div class="row">
          <a class="btn sm" href="/clients/{cid}/edit">{icon("pencil", 15)} تعديل البيانات</a>
          {f'<a class="btn blue sm" href="/debts/{cid}">{icon("bell", 15)} معاينة وإرسال التذكير</a>' if bal > 0 else ''}
          <a class="btn blue sm" href="/invoices/new?kind=sale&party={cid}">+ فاتورة بيع</a>
          <a class="btn gray sm" href="/payments/new?direction=collect&party_kind=client&party_id={cid}">+ تحصيل</a>
          {chat_emp_btn}
          {del_btn(f"/clients/{cid}/delete", p["name"], "عميل", "سيتم نقل العميل إلى سلة المحذوفات مع الحفاظ على الفواتير.")}
        </div>
      </div>
      <div class="detail-grid" style="margin-bottom:0">
        <div class="detail-kv"><div class="dk">تليفون</div><div class="dv">{esc(p['phone'] or '—')} {('/ ' + esc(p['phone2'])) if p['phone2'] else ''}</div></div>
        <div class="detail-kv"><div class="dk">البريد الإلكتروني</div><div class="dv">{esc(p_email or '—')}</div></div>
        <div class="detail-kv"><div class="dk">العنوان</div><div class="dv">{esc(p['address'] or '—')}</div></div>
        <div class="detail-kv"><div class="dk">تاريخ الإنشاء</div><div class="dv">{esc(p['created_at'] or '—')}</div></div>
        <div class="detail-kv"><div class="dk">الموظف المسؤول</div><div class="dv">{esc(assigned_name)}</div></div>
        <div class="detail-kv"><div class="dk">آخر عملية شراء</div><div class="dv">{esc(last_purchase)}</div></div>
      </div>
    </div>

    <div class="cards">
      <div class="card"><div class="k">إجمالي المشتريات</div><div class="v b">{cur(total_purchases)}</div></div>
      <div class="card"><div class="k">عدد الفواتير</div><div class="v g">{len(active_invs)}</div></div>
      <div class="card"><div class="k">إجمالي المدفوعات</div><div class="v g">{cur(total_payments)}</div></div>
      <div class="card"><div class="k">الرصيد المتبقي (المديونية)</div><div class="v {'r' if bal>0 else 'g'}">{cur(bal)}</div></div>
      <div class="card"><div class="k">متوسط قيمة الطلب</div><div class="v b">{cur(aov)}</div></div>
      <div class="card"><div class="k">المرتجعات / الملغاة</div><div class="v y">{len(ret_invs)}</div></div>
    </div>

    <div class="panel">
      <h3>{icon("edit", 17)} التصنيف والوسوم والموظف المسؤول</h3>
      <form method="post" action="/clients/{cid}/meta" class="grid3" style="align-items:end">
        <div class="field"><label>الشريحة / التصنيف</label><select name="segment">{seg_opts}</select></div>
        <div class="field"><label>الوسوم (مفصولة بفاصلة)</label><input name="tags" value="{esc(tags_val)}" placeholder="VIP, جملة, ملتزم"></div>
        <div class="field"><label>الموظف المسؤول</label><select name="assigned_user_id">{ass_opts}</select></div>
        <div><button class="btn sm">حفظ التصنيف</button></div>
      </form>
      {f'<div class="mut" style="margin-top:8px;font-size:13px"><b>ملاحظات داخلية:</b> {esc(p["notes"])}</div>' if p["notes"] else ''}
    </div>

    <div class="grid2">
      <div class="panel"><h3>{icon("flame", 18)} أكثر المنتجات شراءً</h3>{table(["المنتج", "الكمية", "الإجمالي"], top_p_rows, "لا توجد مشتريات")}</div>
      <div class="panel"><h3>{icon("clock", 18)} الخط الزمني للمديونية</h3>{table(["التاريخ", "الحركة", "التغير", "الرصيد التراكمي"], debt_tl_rows, "لا توجد حركات")}</div>
    </div>

    <div class="grid2">
      <div class="panel">
        <h3>{icon("edit", 18)} الملاحظات الداخلية ({len(notes_rows)})</h3>
        <form method="post" action="/clients/{cid}/notes" class="row" style="margin-bottom:12px">
          <input class="inp" name="note" required placeholder="أضف ملاحظة متابعة..." style="flex:1">
          <button class="btn sm">إضافة</button>
        </form>
        <div class="timeline">{notes_html}</div>
      </div>
      <div class="panel">
        <h3>{icon("bell", 18)} تذكيرات المتابعة ({len(fups_rows)})</h3>
        <form method="post" action="/clients/{cid}/followups" class="grid2" style="margin-bottom:12px">
          <div class="field"><label>تاريخ المتابعة</label><input name="due_date" type="date" value="{today()}" required></div>
          <div class="field"><label>الموظف</label><select name="assigned_to">{ass_opts}</select></div>
          <div class="field" style="grid-column:1/-1"><label>تفاصيل المتابعة *</label><input name="note" required placeholder="اتصال لتحصيل دفعة / عرض سعر"></div>
          <div><button class="btn blue sm">جدولة متابعة</button></div>
        </form>
        {fups_html}
      </div>
    </div>

    <div class="panel">
      <h3>{icon("file", 18)} مستندات العميل ({len(docs_rows)})</h3>
      <form method="post" action="/clients/{cid}/documents" enctype="multipart/form-data" class="row" style="margin-bottom:12px">
        <input class="inp" name="title" placeholder="عنوان المستند (عقد / بطاقة ضريبية...)" style="max-width:240px">
        <input type="file" name="file" accept=".pdf,.doc,.docx,.xls,.xlsx,.txt,.csv,.zip,image/*" required>
        <button class="btn blue sm">رفع مستند</button>
      </form>
      {docs_html}
    </div>

    <div class="panel"><h3>{icon("receipt", 18)} سجل الفواتير والمشتريات ({len(invs)})</h3>{table(["رقم", "التاريخ", "الإجمالي", "المدفوع", "الباقي", "ملاحظات"], inv_rows, "لا توجد فواتير")}</div>
    <div class="grid2">
      <div class="panel"><h3>{icon("coins", 18)} سجل التحصيلات ({len(pays)})</h3>{table(["رقم", "التاريخ", "المبلغ", "الطريقة", "الفاتورة", "ملاحظات"], pay_rows, "لا توجد دفعات")}</div>
      <div class="panel"><h3>{icon("alert", 18)} المرتجعات والفواتير الملغاة ({len(ret_invs)})</h3>{table(["رقم", "التاريخ", "الحالة", "الإجمالي", "السبب / ملاحظات"], ret_rows, "لا توجد مرتجعات")}</div>
    </div>
    <div class="panel"><h3>{icon("history", 18)} سجل نشاط العميل</h3>{table(["الوقت", "المستخدم", "الحركة", "التفاصيل", ""], act_tl_rows, "لا يوجد نشاط مسجل")}</div>
    <a class="btn gray" href="/clients">رجوع</a>"""
    return layout(f"ملف العميل 360° - {p['name']}", body, user, "/clients", msg, back_url="/clients", con=con)
