# -*- coding: utf-8 -*-
"""قسم تحليل البيانات: اتجاهات، مبيعات مقابل مصروفات، ربح المنتجات والعملاء، توقع الشهر الجاي"""
from ui import layout, table, esc, icon
from db import money, num, today, cur

def _bar_chart(points, width=560, height=195, color="#22c55e", label_every=5):
    if not points:
        return '<div class="mut">لا توجد بيانات كافية</div>'
    mx = max(v for _, v in points) or 1
    pad_l, pad_b, pad_t = 48, 26, 16
    plot_h = height - pad_b - pad_t
    bw = min(max((width - pad_l) // len(points) - 5, 6), 38)
    gap = 5
    w = max(width, pad_l + len(points) * (bw + gap) + 12)
    grid = []
    for step in (0, 0.5, 1.0):
        gy = pad_t + int((1 - step) * plot_h)
        gv = money(int(mx * step))
        grid.append(f'<line x1="{pad_l}" y1="{gy}" x2="{w}" y2="{gy}" stroke="var(--line)" stroke-dasharray="3 3" stroke-width="1"/>')
        grid.append(f'<text x="{pad_l - 6}" y="{gy + 3}" font-size="9.5" text-anchor="end" fill="var(--mut)">{gv}</text>')
    bars = []
    pts_xy = []
    for i, (label, v) in enumerate(points):
        h = max(int((v / mx) * plot_h), 3)
        op = "" if v > 0 else ' opacity="0.25"'
        x = pad_l + i * (bw + gap)
        y = pad_t + plot_h - h
        pts_xy.append((x + bw / 2, pad_t + plot_h - int((v / mx) * plot_h)))
        tip = esc(f"{label}: {cur(v)}")
        bars.append(f'<rect class="bar" data-tip="{tip}" style="animation-delay:{i*30}ms" x="{x}" y="{y}" width="{bw}" height="{h}" rx="4" fill="url(#barGradG)"{op}><title>{tip}</title></rect>')
        if i % label_every == 0 or i == len(points) - 1:
            bars.append(f'<text x="{x + bw/2}" y="{height - 6}" font-size="9.5" text-anchor="middle" fill="var(--mut)">{esc(label[5:] if len(label) > 5 else label)}</text>')
    area_svg = ""
    if len(pts_xy) > 1:
        line_d = "M " + " L ".join(f"{px:.1f},{py:.1f}" for px, py in pts_xy)
        area_d = line_d + f" L {pts_xy[-1][0]:.1f},{pad_t + plot_h} L {pts_xy[0][0]:.1f},{pad_t + plot_h} Z"
        area_svg = f'<path d="{area_d}" fill="url(#areaGlowG)" opacity=".35"/><path d="{line_d}" fill="none" stroke="#38bdf8" stroke-width="2" stroke-linecap="round" opacity=".7"/>'
    defs = ('<defs>'
            '<linearGradient id="barGradG" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#38bdf8"/><stop offset="100%" stop-color="#22c55e" stop-opacity=".82"/></linearGradient>'
            '<linearGradient id="areaGlowG" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#38bdf8" stop-opacity=".45"/><stop offset="100%" stop-color="#38bdf8" stop-opacity="0"/></linearGradient>'
            '</defs>')
    return f'<div style="overflow-x:auto"><svg viewBox="0 0 {w} {height}" style="width:100%;max-width:{max(w, width)}px;display:block" role="img">{defs}{"".join(grid)}{area_svg}{"".join(bars)}</svg></div>'

def dual_chart(data, label1, label2, width=760, height=205, color1="#22c55e", color2="#f87171", label_every=3):
    """رسم بياني بسلسلتين + منطقة تدرج: data = [(label, v1, v2), ...]"""
    if not data:
        return '<div class="mut">لا توجد بيانات كافية</div>'
    mx = max(max(v1, v2) for _, v1, v2 in data) or 1
    pad_l, pad_b, pad_t = 48, 26, 16
    plot_h = height - pad_b - pad_t
    slot = max((width - pad_l) // len(data), 10)
    bw = max((slot - 6) // 2, 3)
    w = pad_l + len(data) * slot + 10
    grid = []
    for step in (0, 0.5, 1.0):
        gy = pad_t + int((1 - step) * plot_h)
        gv = money(int(mx * step))
        grid.append(f'<line x1="{pad_l}" y1="{gy}" x2="{w}" y2="{gy}" stroke="var(--line)" stroke-dasharray="3 3" stroke-width="1"/>')
        grid.append(f'<text x="{pad_l - 6}" y="{gy + 3}" font-size="9.5" text-anchor="end" fill="var(--mut)">{gv}</text>')
    els = []
    pts1 = []
    for i, (label, v1, v2) in enumerate(data):
        x = pad_l + i * slot
        h1 = max(int((v1 / mx) * plot_h), 3)
        h2 = max(int((v2 / mx) * plot_h), 3)
        pts1.append((x + bw / 2, pad_t + plot_h - int((v1 / mx) * plot_h)))
        op1 = "" if v1 > 0 else ' opacity="0.22"'
        op2 = "" if v2 > 0 else ' opacity="0.22"'
        tip1 = esc(f"{label} · {label1}: {cur(v1)}")
        tip2 = esc(f"{label} · {label2}: {cur(v2)}")
        els.append(f'<rect class="bar" data-tip="{tip1}" style="animation-delay:{i*24}ms" x="{x}" y="{pad_t + plot_h - h1}" width="{bw}" height="{h1}" rx="3" fill="url(#dualGrad1)"{op1}><title>{tip1}</title></rect>')
        els.append(f'<rect class="bar" data-tip="{tip2}" style="animation-delay:{i*24+12}ms" x="{x + bw + 2}" y="{pad_t + plot_h - h2}" width="{bw}" height="{h2}" rx="3" fill="url(#dualGrad2)"{op2}><title>{tip2}</title></rect>')
        if i % label_every == 0 or i == len(data) - 1:
            els.append(f'<text x="{x + bw}" y="{height - 6}" font-size="9.5" text-anchor="middle" fill="var(--mut)">{esc(label)}</text>')
    area_svg = ""
    if len(pts1) > 1:
        line_d = "M " + " L ".join(f"{px:.1f},{py:.1f}" for px, py in pts1)
        area_d = line_d + f" L {pts1[-1][0]:.1f},{pad_t + plot_h} L {pts1[0][0]:.1f},{pad_t + plot_h} Z"
        area_svg = f'<path d="{area_d}" fill="url(#dualArea1)" opacity=".28"/><path d="{line_d}" fill="none" stroke="#38bdf8" stroke-width="1.6" opacity=".65"/>'
    defs = ('<defs>'
            '<linearGradient id="dualGrad1" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#38bdf8"/><stop offset="100%" stop-color="#22c55e" stop-opacity=".85"/></linearGradient>'
            '<linearGradient id="dualGrad2" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#fb7185"/><stop offset="100%" stop-color="#f43f5e" stop-opacity=".8"/></linearGradient>'
            '<linearGradient id="dualArea1" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#38bdf8" stop-opacity=".5"/><stop offset="100%" stop-color="#38bdf8" stop-opacity="0"/></linearGradient>'
            '</defs>')
    legend = (f'<div class="row" style="gap:18px;font-size:12.5px;margin-bottom:10px">'
              f'<span class="row" style="gap:6px"><span style="display:inline-block;width:11px;height:11px;border-radius:3px;background:linear-gradient(135deg,#38bdf8,#22c55e)"></span><span>{esc(label1)}</span></span>'
              f'<span class="row" style="gap:6px"><span style="display:inline-block;width:11px;height:11px;border-radius:3px;background:linear-gradient(135deg,#fb7185,#f43f5e)"></span><span>{esc(label2)}</span></span></div>')
    return legend + f'<div style="overflow-x:auto"><svg viewBox="0 0 {w} {height}" style="width:100%;max-width:{width+40}px;display:block" role="img">{defs}{"".join(grid)}{area_svg}{"".join(els)}</svg></div>'

def _progress(value, total, color="#0ea5e9"):
    pct = max(0, min(100, int(100 * value / total))) if total else 0
    grad = "linear-gradient(90deg,#22c55e,#38bdf8)" if color == "#22c55e" else "linear-gradient(90deg,#38bdf8,#818cf8)"
    return f'<div class="prog-track"><div class="progressbar prog-fill" style="width:{pct}%;background:{grad}"></div></div>'

def analytics_page(con, user):
    NR = "AND v.status NOT IN ('returned','cancelled')"
    daily = con.execute(f"""SELECT date, COALESCE(SUM(total),0) s FROM invoices v
        WHERE kind='sale' {NR} AND date >= date('now','-30 day') GROUP BY date ORDER BY date""").fetchall()
    points = [(d["date"], d["s"]) for d in daily]

    sales30 = {r["d"]: r["s"] for r in con.execute(f"""SELECT date d, COALESCE(SUM(total),0) s FROM invoices v
        WHERE kind='sale' {NR} AND date >= date('now','-29 day') GROUP BY date""").fetchall()}
    exp30 = {r["d"]: r["s"] for r in con.execute("""SELECT date d, COALESCE(SUM(amount),0) s FROM expenses
        WHERE date >= date('now','-29 day') GROUP BY date""").fetchall()}
    import datetime as _dt
    days = [(_dt.date.today() - _dt.timedelta(days=i)).isoformat() for i in range(29, -1, -1)]
    dual_data = [(d[5:], sales30.get(d, 0), exp30.get(d, 0)) for d in days]

    prof_prod = con.execute(f"""SELECT i.name, SUM((i.price-i.cost)*i.qty) prof, SUM(i.qty) q FROM invoice_items i
        JOIN invoices v ON v.id=i.invoice_id WHERE v.kind='sale' {NR} AND v.date >= date('now','-90 day')
        GROUP BY i.name ORDER BY prof DESC LIMIT 10""").fetchall()

    prof_clients = con.execute(f"""SELECT c.name, SUM(v.total) tot, SUM((i.price-i.cost)*i.qty) prof FROM invoices v
        JOIN clients c ON c.id=v.party_id JOIN invoice_items i ON i.invoice_id=v.id
        WHERE v.kind='sale' {NR} AND v.date >= date('now','-90 day')
        GROUP BY c.id ORDER BY prof DESC LIMIT 10""").fetchall()

    months = con.execute(f"""SELECT substr(date,1,7) m, SUM(total) s FROM invoices v WHERE kind='sale' {NR}
        GROUP BY m ORDER BY m DESC LIMIT 3""").fetchall()
    forecast = sum(m["s"] for m in months) / len(months) if months else 0

    fast = con.execute(f"""SELECT i.name, SUM(i.qty) q FROM invoice_items i JOIN invoices v ON v.id=i.invoice_id
        WHERE v.kind='sale' {NR} AND v.date >= date('now','-30 day') GROUP BY i.name ORDER BY q DESC LIMIT 8""").fetchall()
    slow = con.execute(f"""SELECT p.name, p.stock FROM products p WHERE p.active=1 AND p.stock>0 AND NOT EXISTS
        (SELECT 1 FROM invoice_items i JOIN invoices v ON v.id=i.invoice_id
         WHERE i.product_id=p.id AND v.kind='sale' {NR} AND v.date >= date('now','-30 day')) LIMIT 8""").fetchall()

    mxp = max((r["prof"] for r in prof_prod), default=1) or 1
    mxc = max((r["prof"] for r in prof_clients), default=1) or 1

    body = f"""
    <div class="cards">
    <div class="card beam-card"><span class="beam-ring" aria-hidden="true"></span><div class="k">توقع مبيعات الشهر الجاي</div><div class="v b">{cur(forecast)}</div>
    <div class="mut" style="font-size:12px;margin-top:4px">بناءً على متوسط آخر {len(months) or 0} شهور</div></div>
    <div class="card"><div class="k">متوسط البيع اليومي (آخر 30 يوم)</div><div class="v g">{cur(sum(v for _, v in points)/30)}</div></div>
    <div class="card"><div class="k">أفضل يوم بيع</div><div class="v y">{esc(max(points, key=lambda x: x[1])[0]) if points else '—'}</div>
    <div class="mut" style="font-size:12px;margin-top:4px">{cur(max((v for _, v in points), default=0))}</div></div>
    </div>
    <div class="panel"><h3>{icon("trend", 18)} المبيعات مقابل المصروفات - آخر 30 يوم</h3>{dual_chart(dual_data, "المبيعات", "المصروفات")}</div>
    <div class="panel"><h3>{icon("calendar", 18)} اتجاه المبيعات اليومي - آخر 30 يوم</h3>{_bar_chart(points)}</div>
    <div class="grid2"><div>
    <div class="panel"><h3>{icon("money", 18)} ربح كل منتج (آخر 90 يوم)</h3>"""
    for r in prof_prod:
        body += f'<div style="margin-bottom:10px"><div class="row" style="justify-content:space-between"><span>{esc(r["name"])}</span><b class="g" style="color:var(--acc)">{cur(r["prof"])}</b></div>{_progress(r["prof"], mxp, "#22c55e")}</div>'
    if not prof_prod:
        body += '<div class="mut">لا توجد مبيعات كافية</div>'
    body += """</div></div><div>
    <div class="panel"><h3>🏅 ربح كل عميل (آخر 90 يوم)</h3>"""
    for r in prof_clients:
        body += f'<div style="margin-bottom:10px"><div class="row" style="justify-content:space-between"><span>{esc(r["name"])}</span><b class="g" style="color:var(--acc)">{cur(r["prof"])}</b></div>{_progress(r["prof"], mxc)}</div>'
    if not prof_clients:
        body += '<div class="mut">لا توجد مبيعات كافية</div>'
    body += "</div></div></div>"
    body += f'<div class="grid2"><div><div class="panel"><h3>{icon("zap", 18)} بتتحرك بسرعة (آخر 30 يوم)</h3>' + table(
        ["المنتج", "الكمية المباعة"], [[esc(r["name"]), money(num(r["q"]))] for r in fast], "لا توجد مبيعات") + "</div></div>"
    body += f'<div><div class="panel"><h3>{icon("snow", 18)} قاعدة في المخزن</h3>' + table(
        ["المنتج", "المخزون الحالي"], [[esc(r["name"]), money(num(r["stock"]))] for r in slow], "لا يوجد") + "</div></div></div>"
    return layout("تحليل البيانات", body, user, "/analytics", con=con)
