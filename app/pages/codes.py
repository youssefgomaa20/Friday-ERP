# -*- coding: utf-8 -*-
"""صفحة تفاصيل المنتج والباركود ورموز QR والماسح الضوئي"""
import json
from ui import layout, table, esc, icon, del_btn, products_subnav
from db import money, num, cur, qr_payload, can

def product_view(con, user, pid, msg="", err=""):
    p = con.execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
    if not p:
        return layout("غير موجود", '<div class="msg err">المنتج غير موجود</div>', user, "/products", back_url="/products", con=con)
    pk = p.keys()
    p_img = (p["image"] if "image" in pk and p["image"] else "") or ""
    p_desc = (p["description"] if "description" in pk and p["description"] else "") or ""
    batches = con.execute("SELECT * FROM batches WHERE product_id=? AND qty_remaining>0 ORDER BY expiry_date, id", (pid,)).fetchall()
    brows = []
    for b in batches:
        can_del_b = can(user, "products") and not b["purchase_invoice_id"] and float(b["qty_remaining"] or 0) == float(b["qty_in"] or 0)
        b_act = (
            del_btn(
                f"/products/{pid}/batches/{b['id']}/delete",
                f"تشغيلة {b['date']}",
                "تشغيلة مخزون",
                "سيتم حذف هذه التشغيلة اليدوية غير المستهلكة وخصم كميتها من المخزون.",
                "حذف نهائي لا يمكن التراجع عنه",
            ) if can_del_b else ('<span class="tag b">فاتورة شراء</span>' if b["purchase_invoice_id"] else '<span class="mut">مستهلكة جزئياً</span>')
        )
        brows.append([b["date"], money(num(b["qty_in"])), money(num(b["qty_remaining"])), cur(b["cost"]), esc(b["expiry_date"] or "—"), b_act])
    qr_str = qr_payload(con, "P", pid)
    bc_val = p["barcode"] or ""
    low_tag = '<span class="tag r">قرب يخلص</span>' if p["stock"] <= p["min_stock"] else '<span class="tag g">متوفر</span>'
    u2_html = ""
    if p["unit2"]:
        u2_html = f'<div class="mut" style="margin-top:6px">وحدة ثانية: <b>{esc(p["unit2"])}</b> = {num(p["unit2_factor"])} {esc(p["unit"])} · تجزئة: {cur(p["unit2_price"])} · جملة: {cur(p["unit2_price_wholesale"])}</div>'
    img_block = f'<img src="/api/products/{pid}/image?v={esc(p_img[:10])}" class="prod-thumb-lg" alt="{esc(p["name"])}">' if p_img else ""
    desc_block = f'<div style="margin:0 0 12px;padding:10px 12px;border-radius:10px;background:var(--input);border:1px solid var(--line);font-size:13.2px;line-height:1.65;white-space:pre-wrap">{esc(p_desc)}</div>' if p_desc else ""

    comments = con.execute(
        """SELECT c.*, COALESCE(NULLIF(u.display_name,''), c.username) AS author_name,
                  COALESCE(u.avatar,'') AS author_avatar
           FROM product_comments c LEFT JOIN users u ON u.id=c.user_id
           WHERE c.product_id=? ORDER BY c.id DESC LIMIT 100""",
        (pid,),
    ).fetchall()
    can_manage_p = can(user, "products") or (user.get("role") == "admin")
    cmt_cards = []
    for cm in comments:
        can_edit_cm = can_manage_p or (int(cm["user_id"] or 0) == int(user["id"]))
        edited_tag = f' <span class="tag b" title="{esc(cm["updated_at"])}">معدّل · {esc(cm["updated_at"])}</span>' if cm["updated_at"] else ""
        cm_uid = int(cm["user_id"] or 0)
        av_ver = (cm["author_avatar"] if "author_avatar" in cm.keys() else "") or ""
        cm_av_html = (
            f'<img class="prod-comment-av" src="/api/users/{cm_uid}/avatar?v={esc(av_ver[:10])}" alt="">'
            if cm_uid else ""
        )
        cm_actions = ""
        if can_edit_cm:
            cm_actions = (
                f'<div class="row" style="gap:6px">'
                f'<button type="button" class="btn gray sm" onclick="toggleProdCmtEdit({cm["id"]})">{icon("pencil", 13)} تعديل</button>'
                + del_btn(f"/products/{pid}/comments/{cm['id']}/delete", f"تعليق {cm['author_name']}", "تعليق منتج", "سيتم حذف هذا التعليق نهائياً.", "حذف نهائي لا يمكن التراجع عنه")
                + '</div>'
            )
        edit_box = ""
        if can_edit_cm:
            edit_box = f"""
            <form id="pcmt_edit_{cm['id']}" method="post" action="/products/{pid}/comments/{cm['id']}/edit" style="display:none;margin-top:8px">
              <textarea name="body" rows="2" required style="margin-bottom:6px">{esc(cm["body"])}</textarea>
              <div class="row" style="gap:6px">
                <button class="btn sm">{icon("check", 14)} حفظ التعديل</button>
                <button type="button" class="btn gray sm" onclick="toggleProdCmtEdit({cm['id']})">إلغاء</button>
              </div>
            </form>
            """
        cmt_cards.append(f"""
        <div class="prod-comment-item" id="comment-{cm['id']}">
          <div class="row" style="justify-content:space-between;align-items:center">
            <div class="row" style="gap:8px;align-items:center">
              {cm_av_html}
              <b>{esc(cm["author_name"])}</b>
              <span class="mut" style="font-size:12px" dir="ltr">@{esc(cm["username"])}</span>
              <span class="mut" style="font-size:12px">{icon("clock", 12)} {esc(cm["created_at"])}</span>{edited_tag}
            </div>
            {cm_actions}
          </div>
          <div id="pcmt_body_{cm['id']}" style="font-size:13.5px;line-height:1.65;white-space:pre-wrap">{esc(cm["body"])}</div>
          {edit_box}
        </div>
        """)
    cmt_list_html = "".join(cmt_cards) if cmt_cards else '<div class="mut" style="padding:10px 0">لا توجد تعليقات أو ملاحظات لهذا المنتج بعد.</div>'
    err_banner = f'<div class="msg err"><span>{esc(err)}</span></div>' if err else ""

    del_p = del_btn(f"/products/{pid}/delete", p["name"], "منتج", "سيتم نقل المنتج إلى سلة المحذوفات وإخفاؤه من القوائم.") if can(user, "products") else ""
    body = products_subnav(user, "/products", con=con) + err_banner + f"""
<div class="row noprint" style="margin-bottom:14px">
  <a class="btn blue sm" href="/products/{pid}/edit">{icon("pencil", 15)} تعديل المنتج</a>
  {del_p}
  <a class="btn gray sm" href="/products">رجوع</a>
</div>
<div class="grid2">
  <div class="panel">
    <h3>{icon("box", 18)} تفاصيل المنتج {low_tag}</h3>
    <div class="row" style="gap:14px;align-items:center;margin-bottom:12px">
      {img_block}
      <div>
        <div style="font-size:20px;font-weight:800;margin-bottom:4px">{esc(p["name"])}</div>
        <div class="mut">{esc(p["category"] or "—")} · {esc(p["unit"])}</div>
      </div>
    </div>
    {desc_block}
    <div class="cards" style="grid-template-columns:repeat(auto-fit,minmax(130px,1fr));margin-bottom:10px">
      <div class="card"><div class="k">سعر الشراء</div><div class="v b" style="font-size:18px">{cur(p["cost"])}</div></div>
      <div class="card"><div class="k">سعر التجزئة</div><div class="v g" style="font-size:18px">{cur(p["price_retail"])}</div></div>
      <div class="card"><div class="k">سعر الجملة</div><div class="v y" style="font-size:18px">{cur(p["price_wholesale"])}</div></div>
      <div class="card"><div class="k">المخزون</div><div class="v" style="font-size:18px">{money(num(p["stock"]))} {esc(p["unit"])}</div></div>
    </div>
    {u2_html}
    <div class="mut" style="font-size:12.5px;margin-top:8px">حد التنبيه: {money(num(p["min_stock"]))} · الصلاحية: {esc(p["expiry_date"] or "—")}</div>
  </div>

  <div class="panel">
    <h3>{icon("qr", 18)} الباركود ورمز QR للمنتج</h3>
    <div class="row" style="align-items:flex-start;justify-content:space-around;gap:16px">
      <div style="text-align:center">
        <div class="mut" style="font-size:12px;margin-bottom:6px">معاينة الباركود</div>
        <div id="prod_bc_box" class="code-box" data-no-tr="1"></div>
        <div class="row" style="margin-top:8px;justify-content:center">
          <form class="inline" method="post" action="/products/{pid}/barcode"><button class="btn sm">{icon("barcode", 14)} توليد باركود تلقائي</button></form>
          {del_btn(f"/products/{pid}/barcode/clear", bc_val, "باركود المنتج", "سيتم مسح الباركود المسجل لهذا المنتج.", "يمكن إعادة توليده لاحقاً", label="حذف الباركود") if bc_val and can(user, "products") else ""}
          <button type="button" class="btn blue sm" id="dl_bc_btn" onclick="FridayCodes.downloadSVGAsPNG(document.getElementById('prod_bc_box'),'barcode-{pid}.png')">{icon("download", 14)} تحميل PNG</button>
          <button type="button" class="btn gray sm" id="pr_bc_btn" onclick="printProdLabel()">{icon("print", 14)} طباعة ملصق</button>
        </div>
      </div>
      <div style="text-align:center">
        <div class="mut" style="font-size:12px;margin-bottom:6px">رمز QR للمنتج</div>
        <div id="prod_qr_box" class="code-box" data-no-tr="1"></div>
        <div class="row" style="margin-top:8px;justify-content:center">
          <button type="button" class="btn blue sm" onclick="FridayCodes.downloadSVGAsPNG(document.getElementById('prod_qr_box'),'qr-product-{pid}.png')">{icon("download", 14)} تحميل PNG</button>
        </div>
      </div>
    </div>
  </div>
</div>

<div class="panel" id="comments">
  <h3>{icon("chat", 18)} التعليقات والملاحظات ({len(comments)})</h3>
  <form method="post" action="/products/{pid}/comments" class="noprint" style="margin-bottom:12px">
    <div class="field" style="margin-bottom:8px">
      <textarea name="body" rows="2" required placeholder="أضف تعليقاً أو ملاحظة حول المنتج..."></textarea>
    </div>
    <button class="btn sm">{icon("send", 14)} إضافة تعليق</button>
  </form>
  <div class="prod-comment-list">{cmt_list_html}</div>
</div>

<div class="panel">
  <h3>{icon("edit", 18)} تسوية / تعديل المخزون الموثق</h3>
  <form method="post" action="/products/{pid}/adjust" class="row" style="align-items:end">
    <div class="field" style="margin:0"><label>الكمية (+/-)</label><input name="delta" type="number" step="any" required placeholder="مثال: +10 أو -2" style="width:150px"></div>
    <div class="field" style="margin:0;flex:1;min-width:200px"><label>سبب التسوية *</label><input name="reason" required placeholder="جرد فعلي / تالف / إضافة رصيد"></div>
    <button class="btn orange sm">{icon("refresh", 14)} تطبيق التسوية</button>
  </form>
</div>

<div class="panel">
  <h3>{icon("clock", 18)} تشغيلات المخزون والصلاحية</h3>
  {table(["تاريخ الشراء", "الكمية الواردة", "الكمية المتبقية", "التكلفة", "تاريخ الصلاحية", ""], brows, "لا توجد تشغيلات مسجلة")}
</div>

<script>
var _P_NAME={json.dumps(p["name"], ensure_ascii=False)};
var _P_PRICE={json.dumps(cur(p["price_retail"]), ensure_ascii=False)};
var _P_BC={json.dumps(bc_val, ensure_ascii=False)};
var _P_QR={json.dumps(qr_str, ensure_ascii=False)};
function toggleProdCmtEdit(cid){{
 var f=document.getElementById('pcmt_edit_'+cid),b=document.getElementById('pcmt_body_'+cid);
 if(!f)return;
 var show=(f.style.display==='none'||!f.style.display);
 f.style.display=show?'block':'none';
 if(b)b.style.display=show?'none':'block';
}}
document.addEventListener('DOMContentLoaded',function(){{
 var bcBox=document.getElementById('prod_bc_box');
 if(_P_BC && window.FridayCodes){{
  bcBox.innerHTML=FridayCodes.renderBarcodeSVG(_P_BC,{{height:56,scale:2}});
 }}else{{
  bcBox.innerHTML='<span class="mut" style="padding:18px 12px;font-size:12.5px">—</span>';
  var dl=document.getElementById('dl_bc_btn'),pr=document.getElementById('pr_bc_btn');
  if(dl)dl.disabled=true;if(pr)pr.disabled=true;
 }}
 if(window.FridayCodes){{
  document.getElementById('prod_qr_box').innerHTML=FridayCodes.renderQRSVG(_P_QR,{{size:128,scale:4}});
 }}
}});
function printProdLabel(){{
 var box=document.getElementById('prod_bc_box');if(!box)return;
 FridayCodes.printCodeLabel(_P_NAME,_P_PRICE,box.innerHTML);
}}
</script>
"""
    return layout(f"تفاصيل المنتج - {p['name']}", body, user, "/products", msg, back_url="/products", con=con)

def scanner_page(con, user):
    body = products_subnav(user, "/scanner", con=con) + f"""
<div class="grid2">
  <div class="panel">
    <h3>{icon("scan", 18)} دعم ماسح USB والكاميرا</h3>
    <div class="field">
      <label>امسح أو أدخل الباركود / رمز QR...</label>
      <div class="row" style="flex-wrap:nowrap">
        <input class="inp" id="scaninput" autofocus placeholder="امسح أو أدخل الباركود / رمز QR..." onkeydown="if(event.key==='Enter'){{event.preventDefault();lookupScanned(this.value);this.value='';}}">
        <button type="button" class="btn sm" onclick="lookupScanned(document.getElementById('scaninput').value)">بحث / انتقال</button>
      </div>
    </div>
    <div class="row" style="margin-bottom:12px">
      <button type="button" class="btn blue sm" id="camstartbtn" onclick="startCam()">{icon("scan", 15)} تشغيل الكاميرا</button>
      <button type="button" class="btn red sm" id="camstopbtn" onclick="stopCam()" style="display:none">{icon("close", 15)} إيقاف الكاميرا</button>
      <label class="btn gray sm" style="cursor:pointer">{icon("image", 15)} مسح من صورة<input type="file" accept="image/*" style="display:none" onchange="scanFile(this)"></label>
    </div>
    <video id="scanvideo" class="scan-video" playsinline muted style="display:none"></video>
    <div id="scanstatus" class="mut" style="font-size:13px;margin-top:10px">الماسح الضوئي جاهز - وجّه الكاميرا أو امسح بماسح USB</div>
  </div>

  <div class="panel">
    <h3>{icon("qr", 18)} النتيجة</h3>
    <div id="scanresult"><div class="emptystate">{icon("scan", 34)}<div>امسح أو أدخل الباركود / رمز QR...</div></div></div>
  </div>
</div>

<script>
var camCtrl=null;
function setStatus(txt,kind){{
 var el=document.getElementById('scanstatus');if(!el)return;
 el.textContent=txt;el.style.color=kind==='err'?'var(--bad)':(kind==='ok'?'var(--acc)':'var(--mut)');
}}
function startCam(){{
 var v=document.getElementById('scanvideo');v.style.display='block';
 document.getElementById('camstartbtn').style.display='none';
 document.getElementById('camstopbtn').style.display='inline-flex';
 camCtrl=FridayCodes.startCameraScanner(v,function(code){{lookupScanned(code);}},setStatus);
}}
function stopCam(){{
 if(camCtrl){{camCtrl.stop();camCtrl=null;}}
 document.getElementById('scanvideo').style.display='none';
 document.getElementById('camstartbtn').style.display='inline-flex';
 document.getElementById('camstopbtn').style.display='none';
}}
function scanFile(inp){{
 if(inp.files&&inp.files[0])FridayCodes.scanImageFile(inp.files[0],lookupScanned,function(e){{showToast(e,'err');setStatus(e,'err');}});
}}
function _escH(s){{var d=document.createElement('div');d.textContent=(s==null?'':String(s));return d.innerHTML;}}
function lookupScanned(code){{
 code=(code||'').trim();if(!code)return;
 fetch('/api/codes/lookup?code='+encodeURIComponent(code)).then(function(r){{return r.json();}}).then(function(d){{
  var res=document.getElementById('scanresult');
  if(!d.ok){{
   FridayCodes.beep(false);
   var errMsg=d.error||tr('الكود غير صالح أو غير موجود في النظام');
   showToast(errMsg,'err');
   res.innerHTML='<div class="msg err"><span>'+_escH(errMsg)+'</span></div>';
   return;
  }}
  FridayCodes.beep(true);
  setStatus('✓ '+d.title,'ok');
  var safeUrl=(typeof d.url==='string' && d.url.charAt(0)==='/' && d.url.indexOf('//')!==0)?d.url:'/';
  res.innerHTML='<div class="card" style="margin-bottom:10px">'
   +'<div class="tag b" style="margin-bottom:8px">'+_escH(d.badge)+'</div>'
   +'<div style="font-size:18px;font-weight:800;margin-bottom:6px">'+_escH(d.title)+'</div>'
   +'<div class="mut" style="margin-bottom:12px">'+_escH(d.subtitle||'')+'</div>'
   +'<a class="btn sm" href="'+_escH(safeUrl)+'">'+_escH(tr('فتح السجل المرتبط'))+'</a>'
   +(d.type==='product'?' <a class="btn blue sm" href="/pos">'+_escH(tr('بيع سريع'))+'</a>':'')
   +'</div>';
 }}).catch(function(){{showToast(tr('الكود غير صالح أو غير موجود في النظام'),'err');}});
}}
</script>
"""
    return layout("الماسح والباركود", body, user, "/scanner", back_url="/", con=con)
