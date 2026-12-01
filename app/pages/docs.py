# -*- coding: utf-8 -*-
"""الفواتير (بيع وشراء) والتحصيلات والمدفوعات وإدارة وتدقيق الفواتير"""
import json
from ui import layout, table, esc, icon, friday_logo, del_btn, party_picker
from db import (
    money, num, today, cur, can, client_balance, supplier_balance,
    invoice_is_locked, invoice_payment_state, invoice_audits, qr_payload, get_setting,
)

def invoice_form(con, user, kind, party_id=None, error="", edit_id=None):
    old_inv, old_items, old_pays = None, [], []
    existing_paid = 0.0
    if edit_id:
        old_inv = con.execute("SELECT * FROM invoices WHERE id=?", (edit_id,)).fetchone()
        if not old_inv or old_inv["status"] in ("returned", "cancelled"):
            return layout("غير مسموح", '<div class="msg err">الفاتورة غير موجودة أو مرتجعة أو ملغاة</div>', user, "/invoices", back_url="/invoices", con=con)
        if invoice_is_locked(old_inv):
            body = f"""<div class="inv-lock-banner">
            <div>{icon("lock", 18)} <b>هذه الفاتورة محمية (معتمدة أو مدفوعة بالكامل) ولا يمكن استبدالها بصمت. استخدم «فتح للتعديل» مع تسجيل السبب أو «مرتجع».</b></div>
            <a class="btn blue sm" href="/invoices/{edit_id}">عرض التفاصيل</a></div>"""
            return layout(f"فاتورة #{edit_id}", body, user, "/invoices", back_url=f"/invoices/{edit_id}", con=con)
        kind = old_inv["kind"]
        party_id = old_inv["party_id"]
        old_items = con.execute("SELECT * FROM invoice_items WHERE invoice_id=? ORDER BY id", (edit_id,)).fetchall()
        old_pays = con.execute("SELECT * FROM payments WHERE invoice_id=? ORDER BY id", (edit_id,)).fetchall()
        existing_paid = sum(float(p["amount"] or 0) for p in old_pays) if old_pays else float(old_inv["paid"] or 0)
    is_sale = kind == "sale"
    if is_sale:
        parties = con.execute("SELECT * FROM clients WHERE active=1 ORDER BY name").fetchall()
        title = "فاتورة بيع"
        party_label = "العميل"
    else:
        parties = con.execute("SELECT * FROM suppliers WHERE active=1 ORDER BY name").fetchall()
        title = "فاتورة شراء"
        party_label = "المورد"
    products = con.execute("SELECT * FROM products WHERE active=1 ORDER BY name").fetchall()
    prod_map = {p["id"]: p for p in products}
    popts = "".join(
        f'<option value="{p["id"]}" data-u="{esc(p["unit"] or "")}" data-u2="{esc(p["unit2"] or "")}" data-f2="{p["unit2_factor"] or ""}"'
        f' data-pw="{p["price_wholesale"]}" data-pr="{p["price_retail"]}" data-p2="{p["unit2_price"] or ""}" data-p2w="{p["unit2_price_wholesale"] or ""}" data-cost="{p["cost"]}">'
        f'{esc(p["name"])} ({esc(p["unit"])}) - مخزون: {money(num(p["stock"]))}</option>'
        for p in products)
    opts = "".join(
        f'<option value="{p["id"]}"{" selected" if party_id and int(party_id)==p["id"] else ""}>{esc(p["name"])}</option>'
        for p in parties)
    type_note = ""
    if is_sale:
        party_type_val = ""
        if edit_id and old_inv:
            pt = con.execute("SELECT type FROM clients WHERE id=?", (old_inv["party_id"],)).fetchone()
            party_type_val = pt["type"] if pt else ""
        type_note = f"""<div class="field"><label>سعر البيع</label><select id="party_type" onchange="document.querySelectorAll('.iprod').forEach(priceFor)">
        <option value="retail"{" selected" if party_type_val!="wholesale" else ""}>تجزئة</option><option value="wholesale"{" selected" if party_type_val=="wholesale" else ""}>جملة</option></select></div>"""

    can_price = can(user, "invoice_price_edit")
    def item_row(it=None):
        qty_v = esc(str(num(it["qty"]))) if it else ""
        price_v = esc(str(num(it["price"]))) if it else ""
        unit_v = (it["unit"] or "") if it else ""
        factor_v = esc(str(it["factor"] or 1)) if it else "1"
        exp_v = esc(it["expiry_date"] or "") if it else ""
        lt_v = esc(str(num((it["qty"] or 0) * (it["price"] or 0)))) if it else ""
        row_popts = popts
        u_opts_html = f'<option value="{esc(unit_v)}" selected>{esc(unit_v or "الوحدة")}</option>'
        if it and it["product_id"]:
            row_popts = popts.replace(f'<option value="{it["product_id"]}" ', f'<option value="{it["product_id"]}" selected ', 1)
            pr_obj = prod_map.get(it["product_id"])
            if pr_obj:
                u1 = pr_obj["unit"] or ""
                u2 = pr_obj["unit2"] or ""
                u_opts_html = f'<option value="{esc(u1)}"{" selected" if unit_v == u1 or not u2 or unit_v != u2 else ""}>{esc(u1 or "الوحدة")}</option>'
                if u2:
                    u_opts_html += f'<option value="{esc(u2)}"{" selected" if unit_v == u2 else ""}>{esc(u2)}</option>'
        exp_field = f'<input name="expiry_date" type="date" class="iexp" value="{exp_v}" title="تاريخ الصلاحية">' if not is_sale else f'<input name="expiry_date" type="hidden" class="iexp" value="{exp_v}">'
        unit_sel = f'<select name="unit" class="iunit" onchange="setRowPrice(this.parentElement)" title="الوحدة">{u_opts_html}</select>'
        price_ro = "" if can_price else " readonly title='تعديل السعر يتطلب صلاحية'"
        return f"""<div class="items-row{' exprow' if not is_sale else ''}">
      <select name="product_id" class="iprod" onchange="priceFor(this)"><option value="">-- اختر --</option>{row_popts}</select>
      {unit_sel}
      <input type="hidden" name="factor" class="ifactor" value="{factor_v}">
      <input name="qty" class="iqty" type="number" step="any" placeholder="الكمية" value="{qty_v}" oninput="recalcInvoiceForm()">
      <input name="price" type="number" step="any" class="iprice" placeholder="السعر" value="{price_v}" oninput="recalcInvoiceForm()"{price_ro}>
      {exp_field}
      <input name="line_total" class="ilt" readonly placeholder="0" value="{lt_v}">
      <button type="button" class="btn red sm" onclick="delItem(this)">×</button>
    </div>"""

    rows_html = "".join(item_row(it) for it in old_items) if old_items else item_row()
    exp_head = "<div>الصلاحية</div>" if not is_sale else ""
    hint = 'تاريخ الصلاحية اختياري - لو المنتج له وحدتين، اختار الوحدة وسعرها بيتحط تلقائي.' if not is_sale else 'لو المنتج له وحدتين، اختار الوحدة والسعر بيتحط تلقائي. البيع بيخصم من أقرب تشغيلة صلاحية أولاً (FEFO).'
    items = f"""<div class="field"><label>الأصناف</label>
    <div class="items-row{' exprow' if not is_sale else ''} mut" style="font-size:12px"><div>المنتج</div><div>الوحدة</div><div>الكمية</div><div>السعر</div>{exp_head}<div>الإجمالي</div><div></div></div>
    <div id="items">{rows_html}</div>
    <button type="button" class="btn gray sm" onclick="addItem()">+ صنف آخر</button></div>
    <div class="mut" style="font-size:12px;margin-top:4px">{hint}</div>"""

    disc_v = esc(str(num(old_inv["discount"]))) if old_inv else ""
    tax_r = esc(str(num(old_inv["tax_rate"]))) if old_inv and "tax_rate" in old_inv.keys() else ""
    paid_v = esc(str(num(existing_paid))) if old_inv else ""
    notes_v = esc(old_inv["notes"] or "") if old_inv else ""
    date_v = esc(old_inv["date"]) if old_inv else today()
    st_val = old_inv["status"] if old_inv else "posted"
    if st_val == "reopened":
        st_val = "posted"
    action = f"/invoices/{edit_id}/edit" if edit_id else "/invoices/new"
    heading = f"تعديل {title} #{edit_id}" if edit_id else f"{title} جديدة"
    edit_hint = '<div class="mut" style="font-size:12px;margin-top:8px">التعديل بيعكس أثر الفاتورة القديمة على المخزون ويسجل الجديدة بدلها مع الحفاظ على سجل الدفعات المالية وسجل التدقيق.</div>' if edit_id else ''
    reason_field = '<div class="field"><label>سبب التعديل أو التسوية *</label><input name="edit_reason" required placeholder="مثال: تصحيح كمية / تعديل سعر"></div>' if edit_id else ''

    edit_meta_banner = ""
    if edit_id:
        edit_meta_banner = f"""<div class="detail-grid" style="margin-bottom:14px">
          <div class="detail-kv"><div class="dk">رقم الفاتورة</div><div class="dv">#{edit_id} {_status_badge(old_inv)}</div></div>
          <div class="detail-kv"><div class="dk">أنشئت بواسطة</div><div class="dv">{esc(old_inv['created_by'] or '—')} ({esc(old_inv['created_at'] or '')})</div></div>
          <div class="detail-kv"><div class="dk">المدفوع مسبقاً (محفوظ)</div><div class="dv" style="color:var(--acc)">{cur(existing_paid)} ({len(old_pays)} دفعة)</div></div>
          <div class="detail-kv"><div class="dk">حالة الدفع</div><div class="dv">{esc(invoice_payment_state(old_inv))}</div></div>
        </div>"""

    if edit_id:
        paid_fields = f"""<div class="field"><label>المدفوع مسبقاً (محفوظ)</label><input id="inv_prev_paid" type="number" step="any" value="{paid_v}" readonly></div>
        <div class="field"><label>دفعة إضافية الآن</label><input name="extra_paid" id="inv_paid" type="number" step="any" min="0" value="" placeholder="أدخل المبلغ" oninput="recalcInvoiceForm()"></div>"""
    else:
        paid_fields = f"""<div class="field"><label>المدفوع الآن</label><input name="paid" id="inv_paid" type="number" step="any" min="0" value="" placeholder="أدخل المبلغ" oninput="recalcInvoiceForm()"></div>"""

    cancel_btn = f'<a class="btn gray" href="/invoices/{edit_id}">إلغاء التعديل</a>' if edit_id else '<a class="btn gray" href="/invoices">رجوع</a>'

    pkind = "client" if is_sale else "supplier"
    allow_qa = can(user, "clients" if is_sale else "suppliers")
    p_picker = party_picker(
        pkind, parties, selected_id=party_id, input_id="inv_party_id",
        required=True, allow_quick_add=allow_qa,
        on_change=("onInvPartyChange" if is_sale else ""),
        placeholder=("اختر العميل" if is_sale else "اختر المورد"),
    )
    body = f"""<div class="panel"><h3>{heading}</h3>
    {'<div class="msg err"><span>'+esc(error)+'</span></div>' if error else ''}
    {edit_meta_banner}
    <form method="post" action="{action}" id="invform">
    <input type="hidden" name="kind" value="{kind}">
    <div class="grid3">
    <div class="field"><label>{party_label} *</label>{p_picker}</div>
    {type_note}
    <div class="field"><label>التاريخ</label><input name="date" type="date" value="{date_v}"></div>
    </div>
    {items}
    <div class="grid4" style="margin-top:12px">
    <div class="field"><label>خصم على الفاتورة</label><input name="discount" id="inv_disc" type="number" step="any" min="0" value="{disc_v}" placeholder="أدخل الخصم" oninput="recalcInvoiceForm()"></div>
    <div class="field"><label>نسبة الضريبة (%)</label><input name="tax_rate" id="inv_tax" type="number" step="any" min="0" max="100" value="{tax_r}" placeholder="أدخل النسبة" oninput="recalcInvoiceForm()"></div>
    {paid_fields}
    <div class="field"><label>طريقة الدفع</label><select name="method"><option>كاش</option><option>فيزا</option><option>تحويل بنكي</option><option>فودافون كاش</option><option>شيك</option><option>أخرى</option></select></div>
    </div>
    <div class="grid2">
    <div class="field"><label>الحالة</label><select name="status">
      <option value="posted"{' selected' if st_val=='posted' else ''}>مفتوحة</option>
      <option value="draft"{' selected' if st_val=='draft' else ''}>مسودة</option>
      <option value="finalized"{' selected' if st_val=='finalized' else ''}>معتمدة</option>
    </select></div>
    <div class="field"><label>ملاحظات</label><input name="notes" value="{notes_v}"></div>
    </div>
    {reason_field}
    <div class="inv-summary-live">
      <div class="sbox"><div class="sk">الإجمالي الفرعي</div><div class="sv" id="sum_sub">0</div></div>
      <div class="sbox"><div class="sk">الخصم</div><div class="sv" style="color:var(--warn)" id="sum_disc">0</div></div>
      <div class="sbox"><div class="sk">الضريبة</div><div class="sv" style="color:var(--acc2)" id="sum_tax">0</div></div>
      <div class="sbox"><div class="sk">الصافي</div><div class="sv" style="color:var(--acc)" id="sum_net">0</div></div>
      <div class="sbox"><div class="sk">الباقي</div><div class="sv" style="color:var(--bad)" id="sum_rem">0</div></div>
    </div>
    <div id="inv_paid_warn" class="msg err" style="display:none"></div>
    <div class="row"><button class="btn" id="invsavebtn">{'حفظ التعديلات' if edit_id else 'حفظ الفاتورة'}</button> {cancel_btn}</div></form>
    {edit_hint}</div>
    <div class="panel mut" style="font-size:13px">💡 الباقي بعد المدفوع بينضاف تلقائياً {'لمديونية العميل' if is_sale else 'لمستحقات المورد'}. {'والمخزون بينقص مع كل بيعة.' if is_sale else 'والمخزون بيزيد مع كل شراء.'}</div>
    <script>
    window.onInvPartyChange=function(it){{
     var pt=document.getElementById('party_type');
     if(pt && it && it.type){{pt.value=it.type;document.querySelectorAll('.iprod').forEach(priceFor);}}
    }};
    window.recalcInvoiceForm=function(){{
     var sub=0;
     document.querySelectorAll('#items .items-row').forEach(function(r){{
      var q=parseFloat((r.querySelector('[name=qty]')||{{}}).value)||0;
      var p=parseFloat((r.querySelector('[name=price]')||{{}}).value)||0;
      var lt=q*p;sub+=lt;
      var lti=r.querySelector('[name=line_total]');if(lti)lti.value=lt?lt.toFixed(2).replace(/\\.00$/,''):'0';
     }});
     var d=parseFloat((document.getElementById('inv_disc')||{{}}).value)||0;
     var tr=parseFloat((document.getElementById('inv_tax')||{{}}).value)||0;
     var afterD=Math.max(sub-d,0);
     var tx=afterD*(tr/100);
     var net=Math.max(afterD+tx,0);
     var prevPaid=parseFloat((document.getElementById('inv_prev_paid')||{{}}).value)||0;
     var curPaid=parseFloat((document.getElementById('inv_paid')||{{}}).value)||0;
     var totalPaid=prevPaid+curPaid;
     var rem=Math.max(net-totalPaid,0);
     var fmt=function(n){{return n.toFixed(2).replace(/\\.00$/,'');}};
     document.getElementById('sum_sub').textContent=fmt(sub);
     document.getElementById('sum_disc').textContent=fmt(d);
     document.getElementById('sum_tax').textContent=fmt(tx);
     document.getElementById('sum_net').textContent=fmt(net);
     document.getElementById('sum_rem').textContent=fmt(rem);
     var warnEl=document.getElementById('inv_paid_warn');
     if(warnEl){{
      if(prevPaid>0 && net < prevPaid - 0.001){{
       warnEl.style.display='flex';
       warnEl.textContent='صافي الفاتورة ('+fmt(net)+') أقل من المدفوع مسبقاً ('+fmt(prevPaid)+')';
      }}else{{warnEl.style.display='none';}}
     }}
    }};
    document.addEventListener('DOMContentLoaded',window.recalcInvoiceForm);
    </script>"""
    return layout(title, body, user, "/invoices", back_url=f"/invoices/{edit_id}" if edit_id else "/invoices", con=con)

def _status_badge(v):
    st = invoice_payment_state(v)
    badges = []
    if st == "returned":
        badges.append('<span class="tag r">مرتجع</span>')
    elif st == "cancelled":
        badges.append('<span class="tag r">ملغاة</span>')
    elif st == "draft":
        badges.append('<span class="tag p">مسودة</span>')
    elif st == "paid":
        badges.append('<span class="tag g">مدفوعة بالكامل</span>')
    elif st == "partial":
        badges.append('<span class="tag y">مدفوعة جزئياً</span>')
    else:
        badges.append('<span class="tag r">غير مدفوعة</span>')
    if v["status"] == "finalized" or v["locked"]:
        badges.append('<span class="tag b">معتمدة</span>')
    return " ".join(badges)

def invoice_view(con, user, vid, msg="", error="", autoprint=False):
    v = con.execute("SELECT * FROM invoices WHERE id=?", (vid,)).fetchone()
    if not v:
        return layout("غير موجودة", '<div class="msg err"><span>الفاتورة غير موجودة</span></div>', user, "/invoices", back_url="/invoices", con=con)
    is_sale = v["kind"] == "sale"
    party = con.execute("SELECT * FROM clients WHERE id=?" if is_sale else "SELECT * FROM suppliers WHERE id=?", (v["party_id"],)).fetchone()
    items = con.execute("""SELECT i.*, p.barcode FROM invoice_items i
        LEFT JOIN products p ON p.id=i.product_id WHERE i.invoice_id=? ORDER BY i.id""", (vid,)).fetchall()
    pays = con.execute("SELECT * FROM payments WHERE invoice_id=? ORDER BY date DESC, id DESC", (vid,)).fetchall()
    audits = invoice_audits(con, vid)
    returned = v["status"] in ("returned", "cancelled")
    is_cancelled = v["status"] == "cancelled"
    locked = invoice_is_locked(v)

    # Company print profile from settings
    cname = get_setting(con, "company_name", "Friday")
    ctag = get_setting(con, "company_tag", "")
    caddr = get_setting(con, "company_address", "")
    cphone = get_setting(con, "company_phone", "")
    cemail = get_setting(con, "company_email", "")
    cterms = get_setting(con, "invoice_terms", "")

    rows = []
    for idx, i in enumerate(items, 1):
        un = i["unit"] or ""
        qty_lbl = money(num(i["qty"])) + (f' <span class="mut" style="font-size:12px">{esc(un)}</span>' if un else "")
        exp_lbl = f'<div class="mut" style="font-size:11px">صلاحية: {esc(i["expiry_date"])}</div>' if i["expiry_date"] else ""
        code_lbl = f'<code>{esc(i["barcode"])}</code>' if i["barcode"] else '<span class="mut">—</span>'
        name_cell = f'<a href="/products/{i["product_id"]}">{esc(i["name"])}</a>{exp_lbl}' if i["product_id"] else f'{esc(i["name"])}{exp_lbl}'
        rows.append([str(idx), name_cell, code_lbl, qty_lbl, cur(i["price"]), cur(i["qty"] * i["price"])])

    total_items = sum((i["qty"] or 0) * (i["price"] or 0) for i in items)
    subtotal = float(v["subtotal"] or 0) if "subtotal" in v.keys() and v["subtotal"] else total_items
    tax_rate = float(v["tax_rate"] or 0) if "tax_rate" in v.keys() else 0.0
    tax_amt = float(v["tax_amount"] or 0) if "tax_amount" in v.keys() else 0.0
    remaining = max(float(v["total"] or 0) - float(v["paid"] or 0), 0)
    party_bal = client_balance(con, party["id"]) if (party and is_sale) else (supplier_balance(con, party["id"]) if party else 0)
    party_type = ""
    if is_sale and party:
        party_type = "جملة" if party["type"] == "wholesale" else "تجزئة"
    elif party and party["company"]:
        party_type = party["company"]

    qr_code_str = qr_payload(con, "I", vid)
    pay_state = invoice_payment_state(v)
    pay_state_lbl = {"paid": "مدفوعة بالكامل", "partial": "مدفوعة جزئياً", "unpaid": "غير مدفوعة", "draft": "مسودة", "returned": "مرتجع", "cancelled": "ملغاة"}.get(pay_state, "مفتوحة")
    inv_state_lbl = "ملغاة" if is_cancelled else ("مرتجع" if returned else ("معتمدة (محمية)" if locked else ("مسودة" if v["status"] == "draft" else "مفتوحة")))
    upd_str = (f"{v['updated_at']} ({v['updated_by']})" if v["updated_at"] else "—") if "updated_at" in v.keys() else "—"
    methods_used = "، ".join(sorted(set(p["method"] for p in pays if p["method"]))) if pays else "—"

    lock_banner = ""
    if is_cancelled:
        cr = (v["cancel_reason"] if "cancel_reason" in v.keys() else "") or "—"
        cb = (v["cancelled_by"] if "cancelled_by" in v.keys() else "") or "—"
        lock_banner = f'<div class="inv-lock-banner noprint" style="border-color:var(--bad)"><div>{icon("alert", 16)} <b>فاتورة ملغاة (Voided)</b> — السبب: {esc(cr)} · بواسطة: {esc(cb)}</div><span class="tag r">ملغاة</span></div>'
    elif locked and not returned:
        lock_banner = f'<div class="inv-lock-banner noprint"><div>{icon("lock", 16)} <span>هذه الفاتورة محمية (معتمدة أو مدفوعة بالكامل) ولا يمكن استبدالها بصمت. استخدم «فتح للتعديل» مع تسجيل السبب أو «مرتجع».</span></div><span class="tag b">معتمدة</span></div>'

    err_html = f'<div class="msg err"><span>{esc(error)}</span></div>' if error else ""

    can_mgr = can(user, "invoice_manage")
    can_pay = can(user, "payments")
    manage_actions = ""
    if can_mgr and not returned:
        if not locked:
            manage_actions += (
                f'<a class="btn blue" href="/invoices/{vid}/edit">{icon("edit", 16)} تعديل الفاتورة</a>'
                f'<form class="inline" method="post" action="/invoices/{vid}/finalize" data-confirm="اعتماد الفاتورة وحمايتها من التعديل المباشر؟"><button class="btn purple">{icon("lock", 15)} اعتماد وحماية الفاتورة</button></form>'
            )
        manage_actions += f'<form class="inline" method="post" action="/invoices/{vid}/return" data-confirm="عمل مرتجع للفاتورة؟ هيتم عكس أثرها على المخزون والحسابات وحذف دفعاتها"><button class="btn orange">مرتجع</button></form>'
        manage_actions += f'<button type="button" class="btn red" onclick="document.getElementById(\'cancelinvmodal\').classList.add(\'open\')">{icon("close", 15)} إلغاء الفاتورة</button>'
    if can_mgr and not pays and float(v["paid"] or 0) <= 0.001 and not locked:
        manage_actions += del_btn(f"/invoices/{vid}/delete", f"فاتورة #{vid}", "فاتورة غير مدفوعة", "سيتم حذف الفاتورة غير المدفوعة نهائياً وعكس أثرها على المخزون وتوثيق ذلك في سجل التدقيق.", "حذف نهائي لا يمكن التراجع عنه", label="حذف نهائي", cls="btn red")

    pay_btn = ""
    if not returned and remaining > 0 and can_pay:
        pay_btn = f'<a class="btn" href="/payments/new?direction={"collect" if is_sale else "pay"}&party_kind={"client" if is_sale else "supplier"}&party_id={v["party_id"]}&invoice_id={vid}&amount={money(remaining)}">{icon("coins", 16)} {"تحصيل" if is_sale else "دفع"} الباقي</a>'

    party_link = (f'<a class="btn gray" href="/{"clients" if is_sale else "suppliers"}/{party["id"]}">{icon("users", 15)} {"عرض العميل" if is_sale else "عرض المورد"}</a>') if party else ""
    payments_link = f'<a class="btn gray" href="/payments">{icon("coins", 15)} كل المدفوعات</a>' if can_pay else ""

    # Admin correction / reopen panel for locked invoices
    adjust_panel = ""
    if can_mgr and locked and not returned:
        adjust_panel = f"""<div class="panel noprint">
        <h3>{icon("shield", 18)} تصحيح أو إعادة فتح فاتورة محمية</h3>
        <div class="grid2">
          <form method="post" action="/invoices/{vid}/adjust" style="border:1px solid var(--line);padding:14px;border-radius:14px">
            <h4 style="margin-bottom:10px;font-size:14.5px">إضافة تسوية / تعديل إداري</h4>
            <div class="field"><label>مبلغ التسوية (موجب للزيادة أو سالب للخصم)</label><input name="adj_amount" type="number" step="any" required placeholder="-50 or 50"></div>
            <div class="field"><label>سبب التعديل أو التسوية *</label><input name="reason" required placeholder="مثال: خصم إضافي متفق عليه"></div>
            <button class="btn blue sm">تطبيق التسوية</button>
          </form>
          <form method="post" action="/invoices/{vid}/reopen" data-confirm="فك حماية الفاتورة للسماح بتعديل الأصناف؟ سيتم تسجيل ذلك في سجل التدقيق." style="border:1px solid var(--line);padding:14px;border-radius:14px">
            <h4 style="margin-bottom:10px;font-size:14.5px">فتح للتعديل (بسبب)</h4>
            <div class="field"><label>سبب التعديل أو التسوية *</label><input name="reason" required placeholder="مثال: خطأ في الصنف أو الكمية"></div>
            <button class="btn orange sm">{icon("unlock", 14)} فتح للتعديل (بسبب)</button>
          </form>
        </div></div>"""

    # Audit timeline
    if audits:
        tl_items = []
        for a in audits:
            ch = ""
            if a["changes_json"]:
                try:
                    cd = json.loads(a["changes_json"])
                    if cd:
                        ch = '<div class="mut" style="font-size:12px;margin-top:4px">' + " · ".join(f"{esc(k)}: {esc(val)}" for k, val in cd.items()) + "</div>"
                except ValueError:
                    pass
            rsn = f'<div style="font-size:12.5px;margin-top:3px"><b>السبب:</b> {esc(a["reason"])}</div>' if a["reason"] else ""
            tl_items.append(f'<div class="tl-item"><div class="row" style="justify-content:space-between"><b>{esc(a["action"])}</b><span class="mut" style="font-size:11.5px">{esc(a["created_at"])} · {esc(a["username"])}</span></div>{rsn}{ch}</div>')
        audit_html = f'<div class="panel noprint"><h3>{icon("history", 18)} سجل التعديلات والمراجعة</h3><div class="timeline">{"".join(tl_items)}</div></div>'
    else:
        audit_html = f'<div class="panel noprint"><h3>{icon("history", 18)} سجل التعديلات والمراجعة</h3><div class="mut">لا توجد تعديلات مسجلة بعد</div></div>'

    if pays:
        prows = [([f'<a href="/payments/{p["id"]}">#{p["id"]}</a>', p["date"], cur(p["amount"]), esc(p["method"]), esc(p["notes"] or "—"),
                   f'<a class="btn gray sm" href="/payments/{p["id"]}">عرض التفاصيل</a>'], f'data-href="/payments/{p["id"]}" class="row-link"') for p in pays]
        pays_html = f'<div class="panel noprint"><h3>{icon("coins", 18)} الدفعات المرتبطة ({len(pays)})</h3>' + table(["رقم", "التاريخ", "المبلغ", "الطريقة", "ملاحظات", ""], prows) + "</div>"
    else:
        pays_html = f'<div class="panel noprint"><h3>{icon("coins", 18)} الدفعات المرتبطة</h3><div class="mut">لا توجد دفعات مرتبطة</div></div>'

    p_email = (party["email"] if party and "email" in party.keys() else "") or ""
    party_addr = (party["address"] if party else "") or ""
    party_phone = (party["phone"] if party else "") or ""

    comp_meta = []
    if ctag: comp_meta.append(esc(ctag))
    if caddr: comp_meta.append(f"<span>{esc(caddr)}</span>")
    if cphone: comp_meta.append(f"<span>{esc(cphone)}</span>")
    if cemail: comp_meta.append(f"<span>{esc(cemail)}</span>")

    body = f"""{err_html}{lock_banner}
    <!-- Actions Bar -->
    <div class="row noprint" style="margin-bottom:16px">
      <button type="button" class="btn blue" onclick="printA4(false)">{icon("print", 16)} طباعة A4 احترافية</button>
      <button type="button" class="btn purple" onclick="printA4(true)">{icon("download", 16)} تحميل PDF</button>
      {pay_btn}
      {manage_actions}
      {party_link}
      {payments_link}
      <a class="btn gray" href="/invoices">العودة للفواتير</a>
    </div>

    <!-- Structured Invoice Metadata & Customer Information (Screen view) -->
    <div class="grid2 noprint">
      <div class="panel">
        <h3>{icon("receipt", 18)} معلومات الفاتورة {_status_badge(v)}</h3>
        <div class="detail-grid" style="margin-bottom:0">
          <div class="detail-kv"><div class="dk">رقم الفاتورة</div><div class="dv">#{v['id']}</div></div>
          <div class="detail-kv"><div class="dk">المعرف الفريد</div><div class="dv">INV-{v['id']:05d}</div></div>
          <div class="detail-kv"><div class="dk">التاريخ</div><div class="dv">{esc(v['date'])}</div></div>
          <div class="detail-kv"><div class="dk">وقت الإنشاء</div><div class="dv">{esc(v['created_at'] or 'بيانات غير متوفرة')}</div></div>
          <div class="detail-kv"><div class="dk">النوع</div><div class="dv">{'فاتورة بيع' if is_sale else 'فاتورة شراء'}</div></div>
          <div class="detail-kv"><div class="dk">حالة الفاتورة</div><div class="dv">{esc(inv_state_lbl)}</div></div>
          <div class="detail-kv"><div class="dk">حالة الدفع</div><div class="dv">{esc(pay_state_lbl)}</div></div>
          <div class="detail-kv"><div class="dk">أنشئت بواسطة</div><div class="dv">{esc(v['created_by'] or 'بيانات غير متوفرة')}</div></div>
          <div class="detail-kv"><div class="dk">آخر تحديث</div><div class="dv">{esc(upd_str)}</div></div>
        </div>
      </div>

      <div class="panel">
        <h3>{icon("users", 18)} {'معلومات العميل' if is_sale else 'معلومات المورد'}</h3>
        <div class="detail-grid" style="margin-bottom:0">
          <div class="detail-kv"><div class="dk">الاسم</div><div class="dv">{esc(party['name']) if party else 'بيانات غير متوفرة'}</div></div>
          <div class="detail-kv"><div class="dk">{'معرف العميل' if is_sale else 'معرف المورد'}</div><div class="dv">#{v['party_id']}</div></div>
          <div class="detail-kv"><div class="dk">رقم التليفون</div><div class="dv">{esc(party_phone or 'بيانات غير متوفرة')}</div></div>
          <div class="detail-kv"><div class="dk">العنوان</div><div class="dv">{esc(party_addr or 'بيانات غير متوفرة')}</div></div>
          <div class="detail-kv"><div class="dk">النوع</div><div class="dv">{esc(party_type or 'بيانات غير متوفرة')}</div></div>
          <div class="detail-kv"><div class="dk">البريد الإلكتروني</div><div class="dv">{esc(p_email or 'بيانات غير متوفرة')}</div></div>
          <div class="detail-kv"><div class="dk">الرصيد الحالي:</div><div class="dv" style="color:var(--{'bad' if party_bal>0 else 'acc'})">{cur(party_bal)}</div></div>
        </div>
      </div>
    </div>

    <!-- A4 Commercial Print Sheet & Items/Summary -->
    <div class="inv-print-sheet" id="inv">
      <div class="inv-print-head">
        <div>
          <div style="display:flex;align-items:center;gap:14px;flex-wrap:wrap">
            <div>{friday_logo(34)}</div>
            <div>
              <div style="font-size:18px;font-weight:800">{esc(cname)}</div>
              <div class="mut" style="font-size:12.5px">{' · '.join(comp_meta) if comp_meta else ''}</div>
            </div>
          </div>
          <div style="margin-top:10px;font-size:19px;font-weight:800">{'فاتورة بيع' if is_sale else 'فاتورة شراء'} #{v['id']} {_status_badge(v)}</div>
          <div class="mut" style="font-size:12.5px">التاريخ: {esc(v['date'])} · {esc(v['created_at'] or '')}</div>
        </div>
        <div style="text-align:center">
          <div id="inv_qr" class="code-box" style="padding:7px" data-no-tr="1"></div>
          <div class="mut" style="font-size:10.5px;margin-top:3px">رمز التحقق QR</div>
        </div>
      </div>

      <div class="inv-print-parties">
        <div class="inv-info-card">
          <div class="mut" style="font-size:11.5px;font-weight:700;margin-bottom:4px">{'معلومات العميل' if is_sale else 'معلومات المورد'}</div>
          <div style="font-size:15.5px;font-weight:800">{esc(party['name']) if party else '—'}</div>
          <div><span>رقم التليفون</span>: {esc(party_phone or '—')}</div>
          <div><span>العنوان</span>: {esc(party_addr or '—')}</div>
        </div>
        <div class="inv-info-card">
          <div class="mut" style="font-size:11.5px;font-weight:700;margin-bottom:4px">معلومات الفاتورة</div>
          <div><span>رقم الفاتورة</span>: <b>#{v['id']}</b> (INV-{v['id']:05d})</div>
          <div><span>طريقة الدفع</span>: {esc(methods_used)}</div>
          <div><span>أنشئت بواسطة</span>: {esc(v['created_by'] or '—')}</div>
        </div>
      </div>

      {table(['#', 'الصنف', 'الكود / الباركود', 'الكمية', 'السعر', 'الإجمالي'], rows, "لا توجد أصناف")}

      <div class="inv-print-bottom">
        <div style="flex:1;min-width:220px">
          <div class="inv-info-card">
            <div class="mut" style="font-size:11.5px;font-weight:700;margin-bottom:4px">ملاحظات الفاتورة</div>
            <div>{esc(v['notes']) if v['notes'] else '<span class="mut">بيانات غير متوفرة</span>'}</div>
            {'<div class="tag r" style="margin-top:8px">مرتجع - الفاتورة ملغاة وأثرها معكوس</div>' if returned else ''}
          </div>
        </div>
        <div class="inv-sum-box">
          <div class="inv-sum-row"><span>الإجمالي الفرعي</span><b>{cur(subtotal)}</b></div>
          <div class="inv-sum-row"><span>الخصم</span><b>{cur(v['discount'])}</b></div>
          {f'<div class="inv-sum-row"><span>الضريبة ({num(tax_rate)}%)</span><b>{cur(tax_amt)}</b></div>' if tax_amt or tax_rate else ''}
          <div class="inv-sum-row grand"><span>صافي الفاتورة</span><b style="color:var(--acc)">{cur(v['total'])}</b></div>
          <div class="inv-sum-row"><span>المدفوع</span><b>{cur(v['paid'])}</b></div>
          <div class="inv-sum-row"><span>الباقي</span><b style="color:var(--warn)">{cur(remaining)}</b></div>
        </div>
      </div>

      <div class="inv-print-footer">
        <div>{f'<b>شروط الفاتورة:</b> {esc(cterms)}' if cterms else ''}</div>
        <div><b>شكراً لتعاملكم معنا</b> · {esc(cname)} {esc(cphone)}</div>
      </div>
    </div>

    {adjust_panel}{pays_html}{audit_html}
    <div class="fmodal-back" id="cancelinvmodal" onclick="if(event.target===this)this.classList.remove('open')"><div class="fmodal">
      <div class="fmodal-head"><h3>{icon("close", 18)} <span>إلغاء الفاتورة #{v['id']} (Void / Cancel)</span></h3><button type="button" class="msg-x" onclick="document.getElementById('cancelinvmodal').classList.remove('open')">×</button></div>
      <p class="mut" style="font-size:13px;margin-bottom:12px">سيتم عكس أثر الفاتورة على المخزون والحسابات مع الاحتفاظ بسجل الفاتورة والتدقيق كاملاً دون حذف البيانات المالية.</p>
      <form method="post" action="/invoices/{v['id']}/cancel">
        <div class="field"><label>سبب الإلغاء *</label><input name="reason" required placeholder="مثال: طلب العميل الإلغاء / خطأ في الفاتورة"></div>
        <div class="fmodal-foot">
          <button type="button" class="btn gray sm" onclick="document.getElementById('cancelinvmodal').classList.remove('open')">إلغاء</button>
          <button class="btn red sm">تأكيد إلغاء الفاتورة</button>
        </div>
      </form>
    </div></div>
    <script>
    function printA4(isPdf){{
     var orig=document.title;
     if(isPdf)document.title='Invoice-{vid}';
     window.print();
     if(isPdf)setTimeout(function(){{document.title=orig;}},500);
    }}
    document.addEventListener('DOMContentLoaded',function(){{
     var qel=document.getElementById('inv_qr');
     if(qel && window.FridayCodes)qel.innerHTML=FridayCodes.renderQRSVG({json.dumps(qr_code_str)},{{size:86,scale:3}});
     {'setTimeout(function(){printA4(true);},350);' if autoprint else ''}
    }});
    </script>"""
    return layout(f"تفاصيل الفاتورة #{v['id']}", body, user, "/invoices", msg, back_url="/invoices", con=con)

def invoices_list(con, user, kind="", q="", status_filter="", dfrom="", dto="", msg="", page=1):
    base_from = "FROM invoices v LEFT JOIN clients c ON v.kind='sale' AND c.id=v.party_id LEFT JOIN suppliers s ON v.kind='purchase' AND s.id=v.party_id"
    conds, args = [], []
    if kind in ("sale", "purchase"):
        conds.append("v.kind=?"); args.append(kind)
    if q:
        conds.append("(CAST(v.id AS TEXT) LIKE ? OR COALESCE(c.name,'') LIKE ? OR COALESCE(s.name,'') LIKE ?)")
        args += ["%" + q + "%"] * 3
    if dfrom:
        conds.append("v.date >= ?"); args.append(dfrom)
    if dto:
        conds.append("v.date <= ?"); args.append(dto)
    if status_filter == "returned":
        conds.append("v.status='returned'")
    elif status_filter == "cancelled":
        conds.append("v.status='cancelled'")
    elif status_filter == "draft":
        conds.append("v.status='draft'")
    elif status_filter == "finalized":
        conds.append("(v.status='finalized' OR (v.locked=1 AND v.status NOT IN ('returned','cancelled')))")
    elif status_filter == "paid":
        conds.append("v.status NOT IN ('returned','cancelled') AND v.total>0 AND v.paid >= v.total - 0.001")
    elif status_filter == "partial":
        conds.append("v.status NOT IN ('returned','cancelled') AND v.paid > 0 AND v.paid < v.total - 0.001")
    elif status_filter == "unpaid":
        conds.append("v.status NOT IN ('returned','cancelled') AND v.paid <= 0 AND v.total > 0")
    where_sql = (" WHERE " + " AND ".join(conds)) if conds else ""
    per_page = 50
    page = max(1, int(page or 1))
    total_cnt = con.execute(f"SELECT COUNT(*) cnt {base_from}{where_sql}", args).fetchone()["cnt"]
    total_pages = max(1, (total_cnt + per_page - 1) // per_page)
    page = min(page, total_pages)
    offset = (page - 1) * per_page
    sql = f"SELECT v.*, COALESCE(c.name, s.name) pname {base_from}{where_sql} ORDER BY v.date DESC, v.id DESC LIMIT ? OFFSET ?"
    rows = con.execute(sql, (*args, per_page, offset)).fetchall()
    trs = []
    for v in rows:
        tag = '<span class="tag g">بيع</span>' if v["kind"] == "sale" else '<span class="tag b">شراء</span>'
        rem = max((v["total"] or 0) - (v["paid"] or 0), 0) if v["status"] not in ("returned", "cancelled") else 0
        act_html = f'<span class="row" style="gap:6px;flex-wrap:nowrap"><a class="btn blue sm" href="/invoices/{v["id"]}">عرض التفاصيل</a>'
        if can(user, "invoice_manage") and v["status"] not in ("returned", "cancelled") and not invoice_is_locked(v):
            act_html += f' <a class="btn gray sm" href="/invoices/{v["id"]}/edit">{icon("edit", 13)}</a>'
        if can(user, "invoice_manage") and float(v["paid"] or 0) <= 0.001 and not invoice_is_locked(v):
            act_html += " " + del_btn(
                f"/invoices/{v['id']}/delete",
                f"فاتورة #{v['id']}",
                "فاتورة غير مدفوعة",
                "سيتم حذف الفاتورة وعكس أثرها على المخزون والحسابات.",
                "حذف نهائي للفاتورة المسودة",
            )
        act_html += "</span>"
        cells = [
            f'<a href="/invoices/{v["id"]}">#{v["id"]}</a>',
            v["date"],
            tag,
            esc(v["pname"] or "—"),
            cur(v["total"]),
            cur(v["paid"]),
            cur(rem),
            _status_badge(v),
            act_html,
        ]
        trs.append((cells, f'data-href="/invoices/{v["id"]}" class="row-link"'))
    st_opts = "".join(f'<option value="{k}"{" selected" if status_filter==k else ""}>{lbl}</option>' for k, lbl in [
        ("", "جميع الحالات"), ("paid", "مدفوعة بالكامل"), ("partial", "مدفوعة جزئياً"),
        ("unpaid", "غير مدفوعة"), ("finalized", "معتمدة"), ("draft", "مسودة"), ("returned", "مرتجع"), ("cancelled", "ملغاة")])
    body = f"""<div class="row" style="margin-bottom:14px">
    <a class="btn" href="/invoices/new?kind=sale">{icon("receipt", 16)} + فاتورة بيع</a>
    <a class="btn blue" href="/invoices/new?kind=purchase">{icon("cart", 16)} + فاتورة شراء</a>
    <span class="tabbar">
    <a class="{'btn blue sm' if not kind else 'btn gray sm'}" href="/invoices">الكل</a>
    <a class="{'btn blue sm' if kind == 'sale' else 'btn gray sm'}" href="/invoices?kind=sale">مبيعات</a>
    <a class="{'btn blue sm' if kind == 'purchase' else 'btn gray sm'}" href="/invoices?kind=purchase">مشتريات</a>
    </span></div>
    <form class="panel row" method="get" style="padding:12px 16px;margin-bottom:16px">
      <input type="hidden" name="kind" value="{esc(kind)}">
      <input class="search-input" name="q" value="{esc(q)}" placeholder="بحث برقم الفاتورة أو الاسم...">
      <select class="inp" name="status" style="width:auto">{st_opts}</select>
      <input class="inp" name="from" type="date" value="{esc(dfrom)}" title="من تاريخ" style="width:auto">
      <input class="inp" name="to" type="date" value="{esc(dto)}" title="إلى تاريخ" style="width:auto">
      <button class="btn gray sm">{icon("search", 15)} بحث</button>
    </form>"""
    from urllib.parse import quote
    pager_html = ""
    if total_pages > 1:
        qs_b = f"kind={quote(kind)}&q={quote(q)}&status={quote(status_filter)}&from={quote(dfrom)}&to={quote(dto)}"
        prev_l = f'<a class="btn gray sm" href="/invoices?{qs_b}&page={page-1}">‹</a>' if page > 1 else ''
        next_l = f'<a class="btn gray sm" href="/invoices?{qs_b}&page={page+1}">›</a>' if page < total_pages else ''
        pager_html = f'<div class="row" style="justify-content:center;margin-top:12px">{prev_l} <span class="mut">{page} / {total_pages} ({total_cnt})</span> {next_l}</div>'
    body += table(["رقم", "التاريخ", "النوع", "الاسم", "الإجمالي", "المدفوع", "الباقي", "الحالة", ""], trs, "لا توجد فواتير بعد") + pager_html
    return layout("الفواتير", body, user, "/invoices", msg, con=con)

def payments_list(con, user, msg="", page=1, per_page=40, q=""):
    from urllib.parse import quote
    page = max(1, int(page or 1))
    where, args = "", ()
    if q:
        pat = "%" + q + "%"
        where = " WHERE (c.name LIKE ? OR s.name LIKE ? OR p.notes LIKE ?)"
        args = (pat, pat, pat)
    base_from = "FROM payments p LEFT JOIN clients c ON p.party_kind='client' AND c.id=p.party_id LEFT JOIN suppliers s ON p.party_kind='supplier' AND s.id=p.party_id"
    total_cnt = con.execute(f"SELECT COUNT(*) cnt {base_from}{where}", args).fetchone()["cnt"]
    total_pages = max(1, (total_cnt + per_page - 1) // per_page)
    page = min(page, total_pages)
    rows = con.execute(f"SELECT p.*, COALESCE(c.name, s.name) pname {base_from}{where} ORDER BY p.date DESC, p.id DESC LIMIT ? OFFSET ?",
                       (*args, per_page, (page - 1) * per_page)).fetchall()
    trs = []
    for p in rows:
        is_rev = bool(p["is_reversal"]) if "is_reversal" in p.keys() else False
        tag = '<span class="tag r">قيد عكسي</span> ' if is_rev else ""
        tag += '<span class="tag g">تحصيل من عميل</span>' if p["direction"] == "collect" else '<span class="tag b">دفع لمورد</span>'
        inv = f'<a href="/invoices/{p["invoice_id"]}">#{p["invoice_id"]}</a>' if p["invoice_id"] else "—"
        del_act = "" if is_rev else del_btn(f"/payments/{p['id']}/delete", f"حركة مالية #{p['id']}", "حركة مالية", "سيتم إنشاء قيد عكسي محاسبي آمن لإلغاء أثر هذه الدفعة دون مسح التاريخ.", "عملية عكس محاسبي موثقة")
        cells = [
            f'<a href="/payments/{p["id"]}">#{p["id"]}</a>',
            p["date"], tag, esc(p["pname"] or "—"), cur(p["amount"]), esc(p["method"]), inv, esc(p["notes"]),
            f'<span class="row" style="gap:6px;flex-wrap:nowrap"><a class="btn blue sm" href="/payments/{p["id"]}">عرض التفاصيل</a>'
            f'{del_act}</span>',
        ]
        trs.append((cells, f'data-href="/payments/{p["id"]}" class="row-link"'))
    body = f"""<div class="row" style="margin-bottom:14px">
    <a class="btn" href="/payments/new?direction=collect&party_kind=client">+ تحصيل من عميل</a>
    <a class="btn blue" href="/payments/new?direction=pay&party_kind=supplier">+ دفع لمورد</a>
    <form class="inline" method="get"><input class="search-input" name="q" value="{esc(q)}" placeholder="بحث بالاسم أو الملاحظات..."> <button class="btn gray">{icon("search", 15)} بحث</button></form></div>"""
    pager = ""
    if total_pages > 1:
        qs_b = f"?q={quote(q)}&" if q else "?"
        prev_l = f'<a class="btn gray sm" href="/payments{qs_b}page={page-1}">‹</a>' if page > 1 else ""
        next_l = f'<a class="btn gray sm" href="/payments{qs_b}page={page+1}">›</a>' if page < total_pages else ""
        pager = f'<div class="row" style="justify-content:center;margin-top:12px">{prev_l} <span class="mut">{page} / {total_pages} ({total_cnt})</span> {next_l}</div>'
    body += table(["رقم", "التاريخ", "النوع", "الاسم", "المبلغ", "الطريقة", "فاتورة", "ملاحظات", ""], trs, "لا توجد حركات بعد", 'data-server-paged="1"') + pager
    return layout("التحصيلات والمدفوعات", body, user, "/payments", msg, con=con)

def payment_view(con, user, pid):
    p = con.execute("SELECT * FROM payments WHERE id=?", (pid,)).fetchone()
    if not p:
        return layout("غير موجود", '<div class="msg err"><span>السجل غير موجود</span></div>', user, "/payments", back_url="/payments", con=con)
    is_col = p["direction"] == "collect"
    ptab = "clients" if p["party_kind"] == "client" else "suppliers"
    party = con.execute(f"SELECT * FROM {ptab} WHERE id=?", (p["party_id"],)).fetchone()
    inv = con.execute("SELECT * FROM invoices WHERE id=?", (p["invoice_id"],)).fetchone() if p["invoice_id"] else None
    inv_link = f'<a href="/invoices/{inv["id"]}">#{inv["id"]} ({cur(inv["total"])})</a>' if inv else "—"
    party_link = f'<a href="/{ptab}/{party["id"]}">{esc(party["name"])}</a>' if party else "—"
    is_rev_p = bool(p["is_reversal"]) if "is_reversal" in p.keys() else False
    del_pay_btn = "" if is_rev_p else del_btn(f"/payments/{p['id']}/delete", f"حركة مالية #{p['id']}", "حركة مالية", "سيتم إنشاء قيد عكسي محاسبي آمن لإلغاء أثر هذه الدفعة دون مسح التاريخ.", "عملية عكس محاسبي موثقة")
    body = f"""<div class="panel">
      <h3>{icon("coins", 18)} تفاصيل الدفعة #{p["id"]} <span class="tag {'g' if is_col else 'b'}">{'تحصيل من عميل' if is_col else 'دفع لمورد'}</span></h3>
      <div class="detail-grid">
        <div class="detail-kv"><div class="dk">المبلغ</div><div class="dv" style="color:var(--acc)">{cur(p["amount"])}</div></div>
        <div class="detail-kv"><div class="dk">التاريخ</div><div class="dv">{esc(p["date"])}</div></div>
        <div class="detail-kv"><div class="dk">الطريقة</div><div class="dv">{esc(p["method"])}</div></div>
        <div class="detail-kv"><div class="dk">الطرف</div><div class="dv">{party_link}</div></div>
        <div class="detail-kv"><div class="dk">مرتبط بفاتورة</div><div class="dv">{inv_link}</div></div>
        <div class="detail-kv"><div class="dk">تاريخ الإنشاء</div><div class="dv">{esc(p["created_at"] or "—")}</div></div>
      </div>
      <div class="detail-kv" style="margin-bottom:16px"><div class="dk">ملاحظات</div><div class="dv">{esc(p["notes"] or "—")}</div></div>
      <div class="row noprint">
        {f'<a class="btn blue sm" href="/invoices/{inv["id"]}">فتح الفاتورة #{inv["id"]}</a>' if inv else ''}
        {f'<a class="btn gray sm" href="/{ptab}/{party["id"]}">كشف الحساب</a>' if party else ''}
        {del_pay_btn}
        <a class="btn gray sm" href="/payments">كل المدفوعات</a>
      </div>
    </div>"""
    return layout(f"تفاصيل الدفعة #{p['id']}", body, user, "/payments", back_url="/payments", con=con)

def payment_form(con, user, direction, party_kind, party_id=None, invoice_id=None, amount="", error=""):
    is_collect = direction == "collect"
    parties = con.execute("SELECT * FROM clients WHERE active=1 ORDER BY name" if party_kind == "client" else "SELECT * FROM suppliers WHERE active=1 ORDER BY name").fetchall()
    p_picker = party_picker(
        party_kind, parties, selected_id=party_id, input_id="pay_party_id",
        required=True, allow_quick_add=can(user, "clients" if party_kind == "client" else "suppliers"),
        placeholder=("اختر العميل" if party_kind == "client" else "اختر المورد"),
    )
    title = "تحصيل من عميل" if is_collect else "دفع لمورد"
    body = f"""<div class="panel"><h3>{title}</h3>
    {'<div class="msg err"><span>'+esc(error)+'</span></div>' if error else ''}
    <form method="post" action="/payments/new">
    <input type="hidden" name="direction" value="{direction}"><input type="hidden" name="party_kind" value="{party_kind}">
    <input type="hidden" name="invoice_id" value="{invoice_id or ''}">
    <div class="grid2">
    <div class="field"><label>{'العميل' if party_kind=='client' else 'المورد'} *</label>{p_picker}</div>
    <div class="field"><label>المبلغ *</label><input name="amount" type="number" step="any" min="0" value="{esc(amount)}" placeholder="أدخل المبلغ" required></div>
    <div class="field"><label>التاريخ</label><input name="date" type="date" value="{today()}"></div>
    <div class="field"><label>طريقة الدفع</label><select name="method"><option>كاش</option><option>فيزا</option><option>تحويل بنكي</option><option>فودافون كاش</option><option>شيك</option><option>أخرى</option></select></div>
    </div>
    <div class="field"><label>ملاحظات</label><input name="notes"></div>
    <button class="btn">حفظ</button> <a class="btn gray" href="/payments">رجوع</a></form></div>"""
    return layout(title, body, user, "/payments", back_url="/payments", con=con)
