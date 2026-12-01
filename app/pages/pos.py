# -*- coding: utf-8 -*-
"""شاشة البيع السريع POS مع دعم الماسح بالكاميرا وUSB"""
import json
from ui import layout, esc, icon, party_picker
from db import money, num, today, can

def pos_page(con, user, error=""):
    products = con.execute("SELECT * FROM products WHERE active=1 ORDER BY name").fetchall()
    clients = con.execute("SELECT * FROM clients WHERE active=1 ORDER BY id").fetchall()
    pdata = [{"id": p["id"], "name": p["name"], "unit": p["unit"],
              "pw": p["price_wholesale"], "pr": p["price_retail"],
              "u2": p["unit2"] or "", "f2": p["unit2_factor"] or 1,
              "p2": p["unit2_price"] or 0, "p2w": p["unit2_price_wholesale"] or 0,
              "stock": p["stock"], "barcode": p["barcode"] or ""} for p in products]
    pos_picker = party_picker(
        "client", clients, selected_id=(clients[0]["id"] if clients else None),
        input_id="posclient", required=True, allow_quick_add=can(user, "clients"),
        on_change="onPosClientChange", placeholder="اختر العميل",
    )
    body = f"""
<style>
.posgrid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:10px;margin:14px 0}}
.posbtn{{
 position:relative;overflow:hidden;
 background:var(--input);border:1px solid var(--line);border-radius:14px;
 padding:14px 10px;cursor:pointer;color:var(--txt);font-family:inherit;text-align:center;
 transition:transform .2s cubic-bezier(.22,1,.36,1),border-color .2s ease,box-shadow .2s ease,background .2s ease;
}}
.posbtn:hover{{
 transform:translateY(-3px);border-color:var(--line-strong);
 background:rgba(56,189,248,.1);
 box-shadow:0 8px 20px rgba(2,6,23,.25),0 0 14px rgba(56,189,248,.18);
}}
.posbtn:active{{transform:scale(.97)}}
.posbtn .nm{{font-weight:700;font-size:14px;display:block;margin-bottom:5px;color:var(--txt)}}
.posbtn .pr{{
 display:inline-block;padding:2px 9px;border-radius:999px;
 background:rgba(34,197,94,.14);color:var(--acc);font-weight:700;font-size:13px;margin-bottom:4px;
}}
.posbtn .st{{color:var(--mut);font-size:11.5px}}
.cart td{{padding:9px 8px}}
.poswrap{{display:grid;grid-template-columns:1.05fr 1fr;gap:18px}}
@media(max-width:900px){{.poswrap{{grid-template-columns:1fr}}}}
.qtybtn{{
 background:var(--card-solid);color:var(--txt);border:1px solid var(--line);
 border-radius:8px;width:28px;height:28px;cursor:pointer;font-size:15px;font-weight:700;
 transition:all .15s ease;
}}
.qtybtn:hover{{border-color:var(--acc2);color:var(--acc2);background:var(--chip)}}
.postotal-box{{
 display:flex;justify-content:space-between;align-items:center;
 padding:14px 16px;margin:12px 0 14px;border-radius:14px;
 background:linear-gradient(135deg,rgba(34,197,94,.12),rgba(56,189,248,.08));
 border:1px solid rgba(34,197,94,.28);font-size:18px;font-weight:700;
}}
</style>
<div class="poswrap">
<div class="panel"><h3>{icon("box", 18)} المنتجات</h3>
<div class="row" style="flex-wrap:nowrap">
  <input id="posq" placeholder="بحث بالاسم أو امسح الباركود..." autofocus>
  <button type="button" class="btn blue sm" onclick="openPosScanner()" style="white-space:nowrap">{icon("scan", 15)} مسح بالكاميرا / باركود</button>
</div>
<div class="posgrid" id="posgrid"></div></div>
<div class="panel"><h3>{icon("receipt", 18)} فاتورة البيع</h3>
{('<div class="msg err"><span>' + esc(error) + '</span></div>') if error else ''}
<form method="post" action="/invoices/new" id="posform">
<input type="hidden" name="src" value="pos">
<input type="hidden" name="kind" value="sale">
<div id="cartinputs"></div>
<div class="grid2">
<div class="field"><label>العميل</label>{pos_picker}</div>
<div class="field"><label>التاريخ</label><input name="date" type="date" value="{today()}"></div>
</div>
<div class="tblwrap" style="margin-bottom:14px"><table class="cart"><thead><tr><th>المنتج</th><th>الكمية</th><th>السعر</th><th>الإجمالي</th><th></th></tr></thead>
<tbody id="cartbody"></tbody></table></div>
<div class="grid3">
<div class="field"><label>خصم</label><input name="discount" id="posdisc" type="number" step="any" min="0" value="" placeholder="أدخل الخصم" oninput="renderCart()"></div>
<div class="field"><label>المدفوع</label><input name="paid" id="pospaid" type="number" step="any" min="0" value="" placeholder="أدخل المبلغ"></div>
<div class="field"><label>طريقة الدفع</label><select name="method"><option>كاش</option><option>فيزا</option><option>تحويل بنكي</option><option>فودافون كاش</option><option>شيك</option></select></div>
</div>
<div class="postotal-box beam-card"><span class="beam-ring" aria-hidden="true"></span><span>الإجمالي:</span> <b id="postotal" style="color:var(--acc);font-size:24px;font-variant-numeric:tabular-nums">0</b></div>
<button class="btn" style="width:100%;font-size:16.5px;padding:13px" type="submit">{icon("zap", 18)} إتمام البيع</button>
</form></div></div>

<div class="fmodal-back" id="posscanmodal"><div class="fmodal">
<div class="fmodal-head"><h3>{icon("scan", 18)} مسح بالكاميرا / باركود</h3><button type="button" class="msg-x" onclick="closePosScanner()">×</button></div>
<video id="posscanvid" class="scan-video" playsinline muted></video>
<div id="posscanmsg" class="mut" style="font-size:12.5px;margin:10px 0"></div>
<div class="row">
  <label class="btn gray sm" style="cursor:pointer">{icon("image", 15)} مسح من صورة<input type="file" accept="image/*" style="display:none" onchange="scanPosFile(this)"></label>
  <input class="inp" id="posmanualcode" placeholder="امسح أو أدخل الباركود / رمز QR..." style="flex:1" onkeydown="if(event.key==='Enter'){{event.preventDefault();handlePosScanned(this.value);this.value='';}}">
</div>
<div class="fmodal-foot"><button type="button" class="btn gray sm" onclick="closePosScanner()">إغلاق</button></div>
</div></div>

<script>
var PRODUCTS = {json.dumps(pdata, ensure_ascii=False)};
var cart = {{}};
var posCam = null;
function ptype(){{var s=document.getElementById('posclient');return (s&&s.dataset&&s.dataset.type)?s.dataset.type:'retail';}}
function onPosClientChange(){{renderGrid(document.getElementById('posq').value);renderCart();}}
function price(p,u2){{var isW=ptype()==='wholesale';if(u2&&p.u2)return isW?(p.p2w||p.p2||p.pw||p.pr):(p.p2||p.pr);return isW?(p.pw||p.pr):p.pr;}}
function _escH(s){{var d=document.createElement('div');d.textContent=(s==null?'':String(s));return d.innerHTML;}}
function renderGrid(f){{
  var g=document.getElementById('posgrid');g.innerHTML='';
  var q=(f||'').toLowerCase();
  var matches=q?PRODUCTS.filter(function(p){{return p.name.toLowerCase().indexOf(q)>-1||(p.barcode&&p.barcode.indexOf(f)>-1);}}):PRODUCTS;
  var frag=document.createDocumentFragment();
  matches.slice(0,60).forEach(function(p){{
    var b=document.createElement('button');b.type='button';b.className='posbtn';
    b.innerHTML='<span class="nm"></span><span class="pr">'+_escH(price(p,false))+'</span><br><span class="st">مخزون: '+_escH(p.stock)+' '+_escH(p.unit)+'</span>'+(p.u2?'<br><span class="st">'+_escH(p.u2)+' = '+_escH(p.f2)+' '+_escH(p.unit)+'</span>':'');
    b.querySelector('.nm').textContent=p.name;
    b.onclick=function(){{addToCart(p.id);}};frag.appendChild(b);
  }});
  g.appendChild(frag);
  if(matches.length>60){{var nt=document.createElement('div');nt.className='mut';nt.style='grid-column:1/-1;font-size:12px;text-align:center';nt.textContent='عرض أول 60 من '+matches.length+' — استخدم البحث للتصفية';g.appendChild(nt);}}
  if(window.__translate)window.__translate(g);
}}
function addToCart(id){{
  var p=PRODUCTS.find(function(x){{return x.id===id;}});if(!p)return;
  if(p.stock<=0){{showToast(p.name+' — الكمية خلصت','err');if(window.FridayCodes)FridayCodes.beep(false);return;}}
  cart[id]=cart[id]||{{p:p,qty:0,u2:false}};cart[id].qty++;renderCart();
  showToast('+ '+p.name,'ok');
}}
function chUnit(id,u2){{if(!cart[id])return;cart[id].u2=u2;renderCart();}}
function chQty(id,d){{if(!cart[id])return;cart[id].qty+=d;if(cart[id].qty<=0)delete cart[id];renderCart();}}
function renderCart(){{
  var tb=document.getElementById('cartbody');tb.innerHTML='';
  var ci=document.getElementById('cartinputs');ci.innerHTML='';
  var total=0;
  Object.keys(cart).forEach(function(id){{
    var it=cart[id];var pr=price(it.p,it.u2);var lt=pr*it.qty;total+=lt;
    var unitLbl=it.u2&&it.p.u2?it.p.u2:it.p.unit;
    var unitCell=_escH(unitLbl);
    if(it.p.u2){{
      unitCell='<select class="posunit" onchange="chUnit('+_escH(id)+',this.selectedIndex===1)" style="background:var(--input);color:var(--txt);border:1px solid var(--line);border-radius:6px;padding:3px 5px;font-family:inherit">'
        +'<option value="'+_escH(it.p.unit)+'"'+(it.u2?'':' selected')+'>'+_escH(it.p.unit)+'</option>'
        +'<option value="'+_escH(it.p.u2)+'"'+(it.u2?' selected':'')+'>'+_escH(it.p.u2)+'</option></select>';
    }}
    var tr=document.createElement('tr');
    tr.innerHTML='<td>'+_escH(it.p.name)+' '+unitCell+'</td><td><button type="button" class="qtybtn" onclick="chQty('+_escH(id)+',-1)">−</button> <b>'+_escH(it.qty)+'</b> <button type="button" class="qtybtn" onclick="chQty('+_escH(id)+',1)">+</button></td><td>'+_escH(pr)+'</td><td>'+_escH(lt.toFixed(2).replace(/\\.00$/,''))+'</td><td><button type="button" class="qtybtn" onclick="cart['+_escH(id)+'].qty=0;chQty('+_escH(id)+',0)">×</button></td>';
    tb.appendChild(tr);
    var fctr=it.u2&&it.p.u2?it.p.f2:1;
    ci.innerHTML+='<input type="hidden" name="product_id" value="'+_escH(id)+'"><input type="hidden" name="qty" value="'+_escH(it.qty)+'"><input type="hidden" name="price" value="'+_escH(pr)+'">'
      +'<input type="hidden" name="unit" value="'+_escH(unitLbl)+'"><input type="hidden" name="factor" value="'+_escH(fctr)+'"><input type="hidden" name="expiry_date" value="">';
  }});
  var d=parseFloat(document.getElementById('posdisc').value)||0;
  var t=Math.max(total-d,0);
  document.getElementById('postotal').textContent=t.toFixed(2).replace(/\\.00$/,'');
  document.getElementById('pospaid').value=t;
  if(window.__translate)window.__translate(document.querySelector('.poswrap'));
}}
function handlePosScanned(code){{
  code=(code||'').trim();if(!code)return;
  var m=PRODUCTS.find(function(p){{return p.barcode&&p.barcode===code;}});
  if(m){{addToCart(m.id);return true;}}
  fetch('/api/codes/lookup?code='+encodeURIComponent(code)).then(function(r){{return r.json();}}).then(function(d){{
    if(d.ok && d.type==='product'){{
      addToCart(d.id);
      var msg=document.getElementById('posscanmsg');if(msg)msg.textContent='✓ '+d.name;
    }}else{{
      if(window.FridayCodes)FridayCodes.beep(false);
      showToast(d.error||'الكود غير صالح أو غير موجود في النظام','err');
    }}
  }}).catch(function(){{showToast('الكود غير صالح أو غير موجود في النظام','err');}});
}}
function openPosScanner(){{
  var m=document.getElementById('posscanmodal');m.classList.add('open');
  var msg=document.getElementById('posscanmsg');
  if(window.FridayCodes){{
    posCam=FridayCodes.startCameraScanner(document.getElementById('posscanvid'),function(code){{handlePosScanned(code);}},function(txt){{if(msg)msg.textContent=txt;}});
  }}
}}
function closePosScanner(){{
  document.getElementById('posscanmodal').classList.remove('open');
  if(posCam){{posCam.stop();posCam=null;}}
}}
function scanPosFile(inp){{
  if(inp.files&&inp.files[0]&&window.FridayCodes){{
    FridayCodes.scanImageFile(inp.files[0],function(c){{handlePosScanned(c);}},function(e){{showToast(e,'err');}});
  }}
}}
var _posQTimer=null;
document.getElementById('posq').addEventListener('input',function(){{
  var inp=this,v=inp.value.trim();
  var m=v?PRODUCTS.find(function(p){{return p.barcode&&p.barcode===v;}}):null;
  if(m){{clearTimeout(_posQTimer);addToCart(m.id);inp.value='';renderGrid('');return;}}
  clearTimeout(_posQTimer);_posQTimer=setTimeout(function(){{renderGrid(inp.value.trim());}},90);
}});
document.getElementById('posq').addEventListener('keydown',function(e){{
  if(e.key==='Enter'){{e.preventDefault();var v=this.value.trim();if(v){{handlePosScanned(v);this.value='';renderGrid('');}}}}
}});
document.getElementById('posclient').addEventListener('change',function(){{renderGrid(document.getElementById('posq').value.trim());renderCart();}});
document.getElementById('posform').addEventListener('submit',function(e){{
  if(Object.keys(cart).length===0){{e.preventDefault();showToast('أضف منتج واحد على الأقل','err');}}
}});
renderGrid('');
</script>"""
    return layout("شاشة البيع السريع", body, user, "/pos", con=con)
