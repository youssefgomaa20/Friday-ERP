# -*- coding: utf-8 -*-
"""مركز التراجع والاسترداد (Undo & Recovery Center) وسلة المحذوفات الموحدة (/trash)"""
import json
from urllib.parse import quote
from ui import layout, table, esc, icon
from db import can, can_access_trash, trash_allowed_types
from services import recovery_service as rec


def _fmt_val(v):
    if v is None or v == "":
        return "—"
    if isinstance(v, (dict, list)):
        return esc(json.dumps(v, ensure_ascii=False))
    return esc(str(v))


def _render_recycle_bin(con, user, entity_type="", module="", deleted_by="", dfrom="", dto="", q="", base_path="/trash", hidden_tab=""):
    all_deleted = rec.list_deleted_records(con, user=user)
    deleted_items = rec.list_deleted_records(
        con, entity_type=entity_type, module=module, deleted_by=deleted_by,
        dfrom=dfrom, dto=dto, q=q, user=user,
    )
    is_admin = user.get("role") == "admin"
    can_rec = can_access_trash(user)
    allowed_types = trash_allowed_types(user)
    action_base = "/trash" if base_path == "/trash" else "/recovery"
    ret_next = f"{base_path}?" + (f"tab={hidden_tab}&" if hidden_tab else "") + f"entity={quote(entity_type)}&module={quote(module)}&by={quote(deleted_by)}&from={quote(dfrom)}&to={quote(dto)}&q={quote(q)}"

    et_opts = '<option value="">كل الأنواع</option>' + "".join(
        f'<option value="{k}"{" selected" if entity_type==k else ""}>{esc(rec.ENTITY_TYPE_LABELS.get(k, k))}</option>'
        for k in rec.ENTITY_MODULE_MAP if allowed_types is None or k in allowed_types
    )
    mod_opts = '<option value="">كل الأقسام</option>' + "".join(
        f'<option value="{mk}"{" selected" if module==mk else ""}>{esc(ml)}</option>'
        for mk, ml in sorted(set(rec.ENTITY_MODULE_MAP.values()), key=lambda x: x[1])
    )
    dby_users = sorted({it["deleted_by"] for it in all_deleted if it["deleted_by"] and it["deleted_by"] != "—"})
    by_opts = '<option value="">كل المستخدمين</option>' + "".join(
        f'<option value="{esc(u2)}"{" selected" if deleted_by==u2 else ""}>{esc(u2)}</option>' for u2 in dby_users
    )

    empty_btn = ""
    restore_all_btn = ""
    if can_rec and all_deleted:
        restore_all_btn = (
            f'<form class="inline" method="post" action="{action_base}/restore-all" '
            f'data-confirm="هل تريد استعادة جميع السجلات في سلة المحذوفات ({len(all_deleted)} سجل) إلى أقسامها الأصلية؟">'
            f'<input type="hidden" name="next" value="{esc(ret_next)}">'
            f'<button class="btn sm">{icon("refresh", 14)} استعادة الكل</button></form>'
        )
    if is_admin and all_deleted:
        empty_btn = f'<button type="button" class="btn red sm" onclick="openEmptyTrashModal()">{icon("trash", 14)} إفراغ سلة المحذوفات</button>'

    hidden_inp = f'<input type="hidden" name="tab" value="{esc(hidden_tab)}">' if hidden_tab else ""
    filter_box = f"""<div class="panel">
    <div class="row" style="justify-content:space-between;margin-bottom:10px">
      <h3 style="margin:0">{icon("trash", 18)} سلة المحذوفات واستعادة السجلات</h3>
      <span class="row" style="gap:8px">{restore_all_btn}{empty_btn}</span>
    </div>
    <form method="get" action="{base_path}" class="row">
      {hidden_inp}
      <select class="inp" name="module" style="width:auto">{mod_opts}</select>
      <select class="inp" name="entity" style="width:auto">{et_opts}</select>
      <select class="inp" name="by" style="width:auto">{by_opts}</select>
      <input class="inp" name="from" type="date" value="{esc(dfrom)}" title="من تاريخ" style="width:auto">
      <input class="inp" name="to" type="date" value="{esc(dto)}" title="إلى تاريخ" style="width:auto">
      <input class="search-input" name="q" value="{esc(q)}" placeholder="بحث بالاسم أو الرقم أو السبب...">
      <button class="btn gray sm">{icon("search", 15)} تصفية</button>
    </form></div>"""

    trs = []
    for it in deleted_items:
        rec_key = f"{it['entity_type']}:{it['id']}"
        detail_u = f'/trash/{esc(it["entity_type"])}/{it["id"]}'
        view_btn = f'<a class="btn blue sm" href="{detail_u}" title="التفاصيل">{icon("eye", 13)} التفاصيل</a>'
        restore_btn = (
            f' <form class="inline" method="post" action="{action_base}/restore" '
            f'data-confirm="هل تريد استعادة {esc(it["entity_label"])} «{esc(it["name"])}»؟">'
            f'<input type="hidden" name="entity_type" value="{esc(it["entity_type"])}">'
            f'<input type="hidden" name="entity_id" value="{it["id"]}">'
            f'<input type="hidden" name="next" value="{esc(ret_next)}">'
            f'<button class="btn sm">{icon("refresh", 14)} استعادة</button></form>'
        )
        purge_btn = ""
        if is_admin:
            purge_btn = (
                f' <button type="button" class="btn red sm" '
                f'onclick="openPurgeModal(\'{esc(it["entity_type"])}\',{it["id"]},\'{esc(it["name"])}\')">'
                f'{icon("trash", 14)} حذف نهائي</button>'
            )
        row_cells = []
        if can_rec:
            row_cells.append(f'<input type="checkbox" class="bulk-chk" data-bulk-group="trash" value="{esc(rec_key)}">')
        pm = it.get("meta")
        if it["entity_type"] == "product" and pm:
            p_im = pm.get("image") or ""
            thumb_h = f'<img src="/api/products/{it["id"]}/image?v={esc(p_im[:10] or "0")}" class="prod-thumb-sm" alt="" loading="lazy">'
            spec_parts = []
            if pm.get("code"):
                spec_parts.append(f'كود: {esc(pm["code"])}')
            if pm.get("barcode"):
                spec_parts.append(f'باركود: {esc(pm["barcode"])}')
            spec_parts.append(f'بيع: {pm.get("price_retail", 0):g}')
            spec_parts.append(f'جملة: {pm.get("price_wholesale", 0):g}')
            spec_parts.append(f'شراء: {pm.get("cost", 0):g}')
            spec_parts.append(f'مخزون: {pm.get("stock", 0):g} {esc(pm.get("unit", ""))}')
            desc_s = f'<div class="mut" style="font-size:11px">{esc((pm.get("description") or "")[:70])}</div>' if pm.get("description") else ""
            name_cell = (
                f'<div class="row" style="gap:9px;flex-wrap:nowrap">{thumb_h}'
                f'<div style="min-width:0"><b><a href="{detail_u}">{esc(it["name"])}</a></b>'
                + (f' <span class="tag p">{esc(pm["category"])}</span>' if pm.get("category") else "")
                + f'<div class="mut" style="font-size:11.5px">{" · ".join(spec_parts)}</div>'
                + desc_s
                + (f'<div class="mut" style="font-size:11px">{esc(it["deletion_reason"])}</div>' if it.get("deletion_reason") else "")
                + '</div></div>'
            )
        else:
            name_cell = (
                f'<b><a href="{detail_u}">{esc(it["name"])}</a></b>'
                + (f'<div class="mut" style="font-size:11.5px">{esc(it["extra"])}</div>' if it.get("extra") else "")
                + (f'<div class="mut" style="font-size:11px">{esc(it["deletion_reason"])}</div>' if it.get("deletion_reason") else "")
            )
        row_cells.extend([
            f'<code>#{it["id"]}</code>',
            name_cell,
            f'<span class="tag p">{esc(it["original_module_label"])}</span>',
            f'<span class="tag b">{esc(it["entity_label"])}</span>',
            esc(it["deleted_by"]),
            esc(it["deleted_at"]),
            f'<span class="row" style="gap:6px;flex-wrap:nowrap">{view_btn}{restore_btn}{purge_btn}</span>',
        ])
        trs.append((row_cells, f'data-href="{detail_u}" class="row-link"'))

    bulk_bar = ""
    modals = ""
    if can_rec:
        bulk_purge_btn = '<button type="button" class="btn red sm" onclick="openBulkPurgeModal()">حذف المحدد نهائياً</button>' if is_admin else ""
        bulk_bar = f"""
        <div class="bulk-toolbar" data-bulk-toolbar="trash" data-bulk-group="trash" style="display:none">
          <span>تم تحديد <b class="bulk-cnt">0</b> عنصر</span>
          <span class="row" style="gap:8px">
            <button type="button" class="btn sm" onclick="submitBulkRestore()">{icon("refresh", 14)} استعادة المحدد</button>
            {bulk_purge_btn}
          </span>
        </div>
        <form id="bulkrestoreform" method="post" action="/trash/bulk-restore" style="display:none">
          <div id="bulkrestoreinputs"></div>
          <input type="hidden" name="next" value="{esc(ret_next)}">
        </form>
        <script>
        function submitBulkRestore(){{
          var chks=Array.from(document.querySelectorAll('.bulk-chk[data-bulk-group="trash"]:checked'));
          if(!chks.length)return;
          fridayConfirm('هل تريد استعادة السجلات المحددة إلى أقسامها الأصلية؟',function(){{
            var box=document.getElementById('bulkrestoreinputs');
            box.innerHTML='';
            chks.forEach(function(c){{
              var inp=document.createElement('input');
              inp.type='hidden';inp.name='ids';inp.value=c.value;
              box.appendChild(inp);
            }});
            document.getElementById('bulkrestoreform').submit();
          }});
        }}
        </script>
        """
    if is_admin:
        modals = f"""
        <div class="fmodal-back" id="purgemodalback">
          <div class="fmodal">
            <div class="fmodal-head"><h3>تأكيد الحذف النهائي</h3><button type="button" class="msg-x" onclick="closePurgeModal()">×</button></div>
            <p class="mut" style="margin-bottom:10px">تحذير: الحذف النهائي يزيل السجل نهائياً من قاعدة البيانات ولا يمكن التراجع عنه. (السجلات المرتبطة بفواتير أو حركات مالية محمية ولن تُحذف).</p>
            <div id="purgetarget" style="font-weight:700;margin-bottom:12px"></div>
            <form method="post" action="{action_base}/purge">
              <input type="hidden" name="entity_type" id="purge_etype">
              <input type="hidden" name="entity_id" id="purge_eid">
              <input type="hidden" name="next" value="{esc(ret_next)}">
              <div class="field"><label>اكتب <code>DELETE</code> للتأكيد *</label><input name="confirm_text" required placeholder="DELETE" autocomplete="off" style="direction:ltr"></div>
              <div class="field"><label>سبب الحذف النهائي</label><input name="reason" placeholder="سبب الحذف النهائي"></div>
              <div class="fmodal-foot">
                <button type="button" class="btn gray sm" onclick="closePurgeModal()">إلغاء</button>
                <button class="btn red sm">تأكيد الحذف النهائي</button>
              </div>
            </form>
          </div>
        </div>
        <div class="fmodal-back" id="bulkpurgemodalback">
          <div class="fmodal">
            <div class="fmodal-head"><h3>حذف المحدد نهائياً</h3><button type="button" class="msg-x" onclick="closeBulkPurgeModal()">×</button></div>
            <p class="mut" style="margin-bottom:10px">تحذير: سيتم حذف السجلات المحددة نهائياً من قاعدة البيانات (السجلات المرتبطة بفواتير أو قيود مالية محمية ولن تُحذف).</p>
            <div id="bulkpurgetarget" style="font-weight:700;margin-bottom:12px"></div>
            <form method="post" action="/trash/bulk-purge">
              <div id="bulkpurgeinputs"></div>
              <input type="hidden" name="next" value="{esc(ret_next)}">
              <div class="field"><label>اكتب <code>DELETE</code> للتأكيد *</label><input name="confirm_text" required placeholder="DELETE" autocomplete="off" style="direction:ltr"></div>
              <div class="field"><label>سبب الحذف النهائي</label><input name="reason" placeholder="سبب الحذف النهائي"></div>
              <div class="fmodal-foot">
                <button type="button" class="btn gray sm" onclick="closeBulkPurgeModal()">إلغاء</button>
                <button class="btn red sm">حذف المحدد نهائياً</button>
              </div>
            </form>
          </div>
        </div>
        <div class="fmodal-back" id="emptytrashmodalback">
          <div class="fmodal">
            <div class="fmodal-head"><h3>إفراغ سلة المحذوفات بالكامل</h3><button type="button" class="msg-x" onclick="closeEmptyTrashModal()">×</button></div>
            <p class="mut" style="margin-bottom:10px">سيتم حذف جميع السجلات في سلة المحذوفات نهائياً (عدا السجلات المحمية المرتبطة بفواتير أو قيود مالية).</p>
            <form method="post" action="/trash/empty">
              <input type="hidden" name="next" value="{esc(base_path)}">
              <div class="field"><label>اكتب <code>DELETE</code> للتأكيد *</label><input name="confirm_text" required placeholder="DELETE" autocomplete="off" style="direction:ltr"></div>
              <div class="field"><label>سبب الحذف النهائي</label><input name="reason" placeholder="إفراغ سلة المحذوفات"></div>
              <div class="fmodal-foot">
                <button type="button" class="btn gray sm" onclick="closeEmptyTrashModal()">إلغاء</button>
                <button class="btn red sm">إفراغ سلة المحذوفات</button>
              </div>
            </form>
          </div>
        </div>
        <script>
        function openPurgeModal(et, eid, name){{
          document.getElementById('purge_etype').value=et;
          document.getElementById('purge_eid').value=eid;
          document.getElementById('purgetarget').textContent=name+' (#'+eid+')';
          document.getElementById('purgemodalback').classList.add('open');
        }}
        function closePurgeModal(){{document.getElementById('purgemodalback').classList.remove('open');}}
        function openBulkPurgeModal(){{
          var chks=Array.from(document.querySelectorAll('.bulk-chk[data-bulk-group="trash"]:checked'));
          if(!chks.length)return;
          var box=document.getElementById('bulkpurgeinputs');
          box.innerHTML='';
          chks.forEach(function(c){{
            var inp=document.createElement('input');
            inp.type='hidden';inp.name='ids';inp.value=c.value;
            box.appendChild(inp);
          }});
          document.getElementById('bulkpurgetarget').textContent=chks.length+' سجل محدد للحذف النهائي';
          document.getElementById('bulkpurgemodalback').classList.add('open');
        }}
        function closeBulkPurgeModal(){{document.getElementById('bulkpurgemodalback').classList.remove('open');}}
        function openEmptyTrashModal(){{document.getElementById('emptytrashmodalback').classList.add('open');}}
        function closeEmptyTrashModal(){{document.getElementById('emptytrashmodalback').classList.remove('open');}}
        </script>
        """

    headers = []
    if can_rec:
        headers.append(("__raw__", '<input type="checkbox" class="bulk-all" data-bulk-group="trash" title="تحديد الكل">'))
    headers.extend(["المعرف", "اسم السجل", "القسم الأصلي", "النوع", "المستخدم الحاذف", "تاريخ الحذف", "الإجراءات"])

    html = filter_box + bulk_bar + table(
        headers,
        trs,
        "سلة المحذوفات فارغة حالياً",
    ) + modals
    return html, len(deleted_items)


def trash_page(con, user, entity_type="", module="", deleted_by="", dfrom="", dto="", q="", msg="", err=""):
    if not can_access_trash(user):
        return layout("غير مسموح", '<div class="msg err"><span>صفحة غير مسموحة لحسابك</span></div>', user, "/trash", con=con)
    err_html = f'<div class="msg err"><span>{esc(err)}</span><button type="button" class="msg-x" onclick="this.parentElement.remove()">×</button></div>' if err else ""
    content, shown_cnt = _render_recycle_bin(
        con, user, entity_type=entity_type, module=module, deleted_by=deleted_by,
        dfrom=dfrom, dto=dto, q=q, base_path="/trash",
    )
    all_cnt = len(rec.list_deleted_records(con, user=user))
    rec_link = '<a class="btn gray sm" href="/recovery">' + icon("history", 14) + ' مركز التراجع والاسترداد</a>' if can(user, "recovery") else '<a class="btn gray sm" href="/products">' + icon("box", 14) + ' المنتجات والمخزون</a>'
    top_bar = f"""
    <div class="cards" style="grid-template-columns:repeat(auto-fit,minmax(200px,1fr))">
      <div class="card kpi"><div class="ico r">{icon("trash", 22)}</div><div class="txt"><div class="v r">{all_cnt}</div><div class="k">سجلات في سلة المحذوفات</div></div></div>
      <div class="card kpi"><div class="ico b">{icon("search", 22)}</div><div class="txt"><div class="v b">{shown_cnt}</div><div class="k">النتائج المعروضة</div></div></div>
    </div>
    <div class="row noprint" style="justify-content:space-between;margin-bottom:14px">
      <span class="mut" style="font-size:13px">يمكنك معاينة السجلات المحذوفة أو استعادتها أو حذفها نهائياً وفق الصلاحيات.</span>
      {rec_link}
    </div>
    """
    return layout("سلة المحذوفات", err_html + top_bar + content, user, "/trash", msg, con=con)


def trash_detail_page(con, user, entity_type, entity_id, msg="", err=""):
    if not can_access_trash(user):
        return layout("غير مسموح", '<div class="msg err"><span>صفحة غير مسموحة لحسابك</span></div>', user, "/trash", con=con)
    allowed_types = trash_allowed_types(user)
    if allowed_types is not None and entity_type not in allowed_types:
        return layout("غير مسموح", '<div class="msg err"><span>صفحة غير مسموحة لحسابك</span></div>', user, "/trash", con=con)
    info = rec.get_deleted_record_detail(con, entity_type, entity_id)
    if not info:
        return layout("غير موجود", '<div class="msg err"><span>السجل المحذوف غير موجود أو تمت استعادته</span></div>', user, "/trash", back_url="/trash", con=con)
    if entity_type == "notification" and not can(user, "recovery") and not can(user, "notifications_manage"):
        if info["fields"].get("target_user_id") != user.get("id"):
            return layout("غير مسموح", '<div class="msg err"><span>صفحة غير مسموحة لحسابك</span></div>', user, "/trash", con=con)

    field_rows = [[esc(k), _fmt_val(v)] for k, v in info["fields"].items() if k not in ("pass_hash", "salt")]
    err_html = f'<div class="msg err"><span>{esc(err)}</span></div>' if err else ""
    is_admin = user.get("role") == "admin"

    restore_form = f"""
    <form class="inline" method="post" action="/trash/restore" data-confirm="استعادة {esc(info['entity_label'])} «{esc(info['name'])}»؟">
      <input type="hidden" name="entity_type" value="{esc(info['entity_type'])}">
      <input type="hidden" name="entity_id" value="{info['id']}">
      <input type="hidden" name="next" value="/trash">
      <button class="btn">{icon("refresh", 15)} استعادة إلى {esc(info['original_module_label'])}</button>
    </form>"""

    purge_box = ""
    if is_admin:
        purge_box = f"""
        <div class="panel" style="border-color:var(--bad)">
          <h3>{icon("trash", 18)} حذف نهائي دائم</h3>
          <p class="mut" style="margin-bottom:10px">السجلات المرتبطة بفواتير أو قيود مالية محمية ولن تُحذف حفاظاً على سلامة الحسابات.</p>
          <form method="post" action="/trash/purge" class="row" style="align-items:end">
            <input type="hidden" name="entity_type" value="{esc(info['entity_type'])}">
            <input type="hidden" name="entity_id" value="{info['id']}">
            <input type="hidden" name="next" value="/trash">
            <div class="field" style="margin:0"><label>اكتب <code>DELETE</code> للتأكيد *</label><input name="confirm_text" required placeholder="DELETE" autocomplete="off" style="direction:ltr"></div>
            <div class="field" style="margin:0;flex:1"><label>السبب</label><input name="reason" placeholder="سبب الحذف النهائي"></div>
            <button class="btn red sm">تأكيد الحذف النهائي</button>
          </form>
        </div>"""

    body = f"""{err_html}
    <div class="panel">
      <div class="row" style="justify-content:space-between;margin-bottom:12px">
        <h3 style="margin:0">{icon("trash", 18)} تفاصيل السجل المحذوف — {esc(info['name'])}</h3>
        <span class="row">{restore_form} <a class="btn gray sm" href="/trash">العودة لسلة المحذوفات</a></span>
      </div>
      <div class="detail-grid">
        <div class="detail-kv"><div class="dk">المعرف الأصلي</div><div class="dv">#{info['id']}</div></div>
        <div class="detail-kv"><div class="dk">اسم السجل</div><div class="dv">{esc(info['name'])}</div></div>
        <div class="detail-kv"><div class="dk">القسم الأصلي</div><div class="dv">{esc(info['original_module_label'])}</div></div>
        <div class="detail-kv"><div class="dk">النوع</div><div class="dv">{esc(info['entity_label'])}</div></div>
        <div class="detail-kv"><div class="dk">حُذف بواسطة</div><div class="dv">{esc(info['deleted_by'])}</div></div>
        <div class="detail-kv"><div class="dk">تاريخ ووقت الحذف</div><div class="dv">{esc(info['deleted_at'])}</div></div>
        <div class="detail-kv" style="grid-column:1/-1"><div class="dk">سبب الحذف</div><div class="dv">{esc(info['deletion_reason'])}</div></div>
      </div>
      {(f'<div style="margin:12px 0"><img src="/api/products/{info["id"]}/image?v={esc(str(info["fields"].get("image") or "")[:10] or "0")}" class="prod-thumb-lg" alt=""></div>') if (info["entity_type"] == "product" and info["fields"].get("image")) else ''}
      <h4 style="margin:12px 0 8px;font-size:15px">البيانات الأصلية المخزنة</h4>
      {table(["الحقل", "القيمة"], field_rows)}
    </div>{purge_box}"""
    return layout(f"سلة المحذوفات — {info['name']}", body, user, "/trash", msg, back_url="/trash", con=con)


def recovery_page(
    con, user, tab="timeline", filter_user="", op_type="", entity_type="",
    rev_status="", dfrom="", dto="", q="", page=1, msg="", err="",
):
    if not can(user, "recovery"):
        return layout("غير مسموح", '<div class="msg err"><span>صفحة غير مسموحة لحسابك</span></div>', user, "/recovery", con=con)

    tot_ops = con.execute("SELECT COUNT(*) c FROM operation_history").fetchone()["c"]
    rev_able = con.execute("SELECT COUNT(*) c FROM operation_history WHERE reversal_status='reversible'").fetchone()["c"]
    reversed_cnt = con.execute("SELECT COUNT(*) c FROM operation_history WHERE reversal_status='reversed'").fetchone()["c"]
    all_deleted = rec.list_deleted_records(con)
    bin_total = len(all_deleted)

    kpis = f"""
    <div class="cards">
      <div class="card kpi"><div class="ico b">{icon("history", 22)}</div><div class="txt"><div class="v b">{tot_ops}</div><div class="k">إجمالي العمليات المسجلة</div></div></div>
      <div class="card kpi"><div class="ico g">{icon("refresh", 22)}</div><div class="txt"><div class="v g">{rev_able}</div><div class="k">عمليات قابلة للتراجع</div></div></div>
      <div class="card kpi"><div class="ico y">{icon("check", 22)}</div><div class="txt"><div class="v y">{reversed_cnt}</div><div class="k">عمليات تم عكسها</div></div></div>
      <div class="card kpi"><div class="ico r">{icon("trash", 22)}</div><div class="txt"><div class="v r">{bin_total}</div><div class="k">سجلات في سلة المحذوفات</div></div></div>
    </div>
    """

    tabs_html = f"""
    <div class="row noprint" style="justify-content:space-between;margin-bottom:16px">
      <span class="tabbar">
        <a class="btn {'blue' if tab!='recycle' else 'gray'} sm" href="/recovery?tab=timeline">{icon("history", 14)} سجل العمليات والتراجع</a>
        <a class="btn {'blue' if tab=='recycle' else 'gray'} sm" href="/recovery?tab=recycle">{icon("trash", 14)} سلة المحذوفات ({bin_total})</a>
      </span>
      <a class="btn gray sm" href="/activity">{icon("clock", 14)} مركز التدقيق العام</a>
    </div>
    """

    err_html = f'<div class="msg err"><span>{esc(err)}</span><button type="button" class="msg-x" onclick="this.parentElement.remove()">×</button></div>' if err else ""

    if tab == "recycle":
        content, _ = _render_recycle_bin(con, user, entity_type=entity_type, dfrom=dfrom, dto=dto, q=q, base_path="/recovery", hidden_tab="recycle")
        return layout("مركز التراجع والاسترداد", err_html + kpis + tabs_html + content, user, "/recovery", msg, con=con)

    rows, total, page, total_pages = rec.list_operations(
        con, filter_user=filter_user, op_type=op_type, entity_type=entity_type,
        rev_status=rev_status, dfrom=dfrom, dto=dto, q=q, page=page,
    )
    users_list = [r["username"] for r in con.execute("SELECT DISTINCT username FROM operation_history WHERE username!='' ORDER BY username").fetchall()]
    u_opts = '<option value="">كل المستخدمين</option>' + "".join(
        f'<option value="{esc(u2)}"{" selected" if u2==filter_user else ""}>{esc(u2)}</option>' for u2 in users_list
    )
    op_opts = '<option value="">كل العمليات</option>' + "".join(
        f'<option value="{k}"{" selected" if k==op_type else ""}>{esc(lbl)}</option>' for k, lbl in rec.OP_TYPE_LABELS.items()
    )
    en_opts = '<option value="">كل الكيانات</option>' + "".join(
        f'<option value="{k}"{" selected" if k==entity_type else ""}>{esc(lbl)}</option>' for k, lbl in rec.ENTITY_TYPE_LABELS.items()
    )
    rs_opts = '<option value="">كل حالات التراجع</option>' + "".join(
        f'<option value="{k}"{" selected" if k==rev_status else ""}>{esc(lbl)}</option>' for k, (_, lbl) in rec.REVERSAL_STATUS_LABELS.items()
    )

    filter_panel = f"""<div class="panel"><h3>{icon("history", 18)} الخط الزمني للعمليات والتراجع الآمن</h3>
    <form method="get" action="/recovery" class="row">
      <input type="hidden" name="tab" value="timeline">
      <select class="inp" name="u" style="width:auto">{u_opts}</select>
      <select class="inp" name="op" style="width:auto">{op_opts}</select>
      <select class="inp" name="entity" style="width:auto">{en_opts}</select>
      <select class="inp" name="rev" style="width:auto">{rs_opts}</select>
      <input class="search-input" name="q" value="{esc(q)}" placeholder="بحث بالرقم أو الاسم أو القيمة...">
      <input class="inp" name="from" type="date" value="{esc(dfrom)}" style="width:auto" title="من تاريخ">
      <input class="inp" name="to" type="date" value="{esc(dto)}" style="width:auto" title="إلى تاريخ">
      <button class="btn gray sm">{icon("search", 15)} عرض</button>
    </form></div>"""

    trs = []
    for r in rows:
        op_lbl = rec.OP_TYPE_LABELS.get(r["operation_type"], r["operation_type"])
        en_lbl = rec.ENTITY_TYPE_LABELS.get(r["entity_type"], r["entity_type"])
        rs_cls, rs_lbl = rec.REVERSAL_STATUS_LABELS.get(r["reversal_status"], ("b", r["reversal_status"]))
        st_tag = '<span class="tag g">ناجحة</span>' if r["status"] == "completed" else f'<span class="tag r">{esc(r["status"])}</span>'
        rev_tag = f'<span class="tag {rs_cls}">{esc(rs_lbl)}</span>'
        sens_tag = ' <span class="tag y" title="عملية حساسة تتطلب موافقة صريحة">حساسة</span>' if r["requires_approval"] else ""

        undo_btn = ""
        if r["reversal_status"] == "reversible":
            undo_btn = f'<a class="btn orange sm" href="/recovery/{r["id"]}#undo">{icon("refresh", 13)} تراجع</a> '

        cells = [
            f'<a href="/recovery/{r["id"]}">#{r["id"]}</a>',
            esc(r["created_at"]),
            esc(r["username"]),
            f'<span class="tag b">{esc(op_lbl)}</span>',
            f'{esc(en_lbl)} <span class="mut">#{r["entity_id"] or "—"}</span>',
            f'<b>{esc(r["entity_label"] or "—")}</b>' + (f'<div class="mut" style="font-size:11px">{esc(r["reason"])}</div>' if r["reason"] else ""),
            st_tag + " " + rev_tag + sens_tag,
            f'<span class="row" style="gap:6px;flex-wrap:nowrap">{undo_btn}<a class="btn blue sm" href="/recovery/{r["id"]}">التفاصيل</a></span>',
        ]
        trs.append((cells, f'data-href="/recovery/{r["id"]}" class="row-link"'))

    pager = ""
    if total_pages > 1:
        qs_base = f"tab=timeline&u={quote(filter_user)}&op={quote(op_type)}&entity={quote(entity_type)}&rev={quote(rev_status)}&from={quote(dfrom)}&to={quote(dto)}&q={quote(q)}"
        prev_l = f'<a class="btn gray sm" href="/recovery?{qs_base}&page={page-1}">‹</a>' if page > 1 else ""
        next_l = f'<a class="btn gray sm" href="/recovery?{qs_base}&page={page+1}">›</a>' if page < total_pages else ""
        pager = f'<div class="row" style="justify-content:center;margin-top:12px">{prev_l} <span class="mut">{page} / {total_pages} ({total})</span> {next_l}</div>'

    content = filter_panel + table(
        ["رقم العملية", "الوقت", "المستخدم", "نوع العملية", "الكيان", "السجل والسبب", "الحالة والتراجع", ""],
        trs,
        "لا توجد عمليات مسجلة مطابقة للبحث",
        'data-server-paged="1"',
    ) + pager
    return layout("مركز التراجع والاسترداد", err_html + kpis + tabs_html + content, user, "/recovery", msg, con=con)


def recovery_detail_page(con, user, op_id, msg="", err=""):
    if not can(user, "recovery"):
        return layout("غير مسموح", '<div class="msg err"><span>صفحة غير مسموحة لحسابك</span></div>', user, "/recovery", con=con)
    info = rec.inspect_undo_impact(con, user, op_id)
    op = info.get("op")
    if not op:
        return layout("غير موجود", '<div class="msg err"><span>العملية غير موجودة</span></div>', user, "/recovery", back_url="/recovery", con=con)

    op_lbl = rec.OP_TYPE_LABELS.get(op["operation_type"], op["operation_type"])
    en_lbl = rec.ENTITY_TYPE_LABELS.get(op["entity_type"], op["entity_type"])
    rs_cls, rs_lbl = rec.REVERSAL_STATUS_LABELS.get(op["reversal_status"], ("b", op["reversal_status"]))
    prev_d = rec._json_loads(op["previous_values"])
    new_d = rec._json_loads(op["new_values"])
    all_keys = list(dict.fromkeys(list(prev_d.keys()) + list(new_d.keys())))
    if all_keys:
        diff_rows = [[esc(k), _fmt_val(prev_d.get(k)), _fmt_val(new_d.get(k))] for k in all_keys]
        diff_html = table(["الحقل", "القيم السابقة (قبل)", "القيم الجديدة (بعد)"], diff_rows)
    else:
        diff_html = '<div class="mut">لم تُسجّل قيم تفصيلية قبل/بعد لهذه العملية.</div>'

    err_html = f'<div class="msg err"><span>{esc(err)}</span></div>' if err else ""

    undo_section = ""
    if info.get("can_undo"):
        impact_lis = "".join(f"<li>{esc(x)}</li>" for x in info.get("impact", []))
        app_chk = ""
        if info.get("requires_approval"):
            app_chk = """
            <div class="inv-lock-banner" style="margin:12px 0">
              <div><label class="permchip"><input type="checkbox" name="approval_confirmed" value="1" required> أؤكد موافقتي الصريحة على تنفيذ هذا التراجع الحساس</label></div>
              <span class="tag y">عملية حساسة</span>
            </div>"""
        undo_section = f"""
        <div class="panel" id="undo" style="border-color:var(--warn)">
          <h3>{icon("refresh", 18)} معاينة الأثر قبل التراجع</h3>
          <ul style="padding-inline-start:20px;line-height:1.8;margin-bottom:12px">{impact_lis}</ul>
          <form method="post" action="/recovery/{op['id']}/undo" data-confirm="تأكيد تنفيذ التراجع عن العملية #{op['id']}؟">
            {app_chk}
            <div class="field"><label>سبب التراجع *</label><input name="reason" required placeholder="مثال: تصحيح إدخال خاطئ"></div>
            <button class="btn orange">{icon("refresh", 15)} تنفيذ التراجع الآن</button>
          </form>
        </div>"""
    else:
        undo_section = f'<div class="panel"><div class="mut">{esc(info.get("message", "غير قابل للتراجع"))}</div></div>'

    body = f"""{err_html}
    <div class="panel">
      <div class="row" style="justify-content:space-between;margin-bottom:10px">
        <h3 style="margin:0">{icon("history", 18)} تفاصيل العملية #{op['id']}</h3>
        <span class="tag {rs_cls}">{esc(rs_lbl)}</span>
      </div>
      <div class="detail-grid">
        <div class="detail-kv"><div class="dk">نوع العملية</div><div class="dv">{esc(op_lbl)}</div></div>
        <div class="detail-kv"><div class="dk">الكيان</div><div class="dv">{esc(en_lbl)} #{op['entity_id'] or '—'}</div></div>
        <div class="detail-kv"><div class="dk">السجل</div><div class="dv">{esc(op['entity_label'] or '—')}</div></div>
        <div class="detail-kv"><div class="dk">المستخدم</div><div class="dv">{esc(op['username'])}</div></div>
        <div class="detail-kv"><div class="dk">وقت التنفيذ</div><div class="dv">{esc(op['created_at'])}</div></div>
        <div class="detail-kv"><div class="dk">السبب / الملاحظات</div><div class="dv">{esc(op['reason'] or '—')}</div></div>
      </div>
      <h4 style="margin:12px 0 8px">مقارنة الحالة (قبل وبعد)</h4>
      {diff_html}
      <div class="row" style="margin-top:12px"><a class="btn gray sm" href="/recovery">العودة لمركز الاسترداد</a></div>
    </div>
    {undo_section}
    """
    return layout(f"تفاصيل العملية #{op['id']}", body, user, "/recovery", msg, back_url="/recovery", con=con)
