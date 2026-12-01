# -*- coding: utf-8 -*-
"""كتالوج أسعار المنتجات — مرجع سريع للأسعار والبحث الفوري"""
import json
from ui import layout, esc, icon, products_subnav
from db import money


def catalog_page(con, user, q="", msg="", err=""):
    rows = con.execute("SELECT * FROM product_catalog WHERE COALESCE(active,1)=1 ORDER BY id DESC").fetchall()
    items = [
        {
            "id": r["id"],
            "name": r["name"],
            "price": float(r["price"] or 0),
            "category": r["category"] or "",
            "description": r["description"] or "",
            "created_at": r["created_at"] or "",
            "updated_at": r["updated_at"] or "",
        }
        for r in rows
    ]
    cats = sorted({it["category"].strip() for it in items if it["category"].strip()})
    items_json = json.dumps(items, ensure_ascii=False).replace("</", "<\\/")

    msg_banner = f'<div class="msg err"><span>{esc(err)}</span></div>' if err else ""
    body = products_subnav(user, "/catalog", con=con) + f"""{msg_banner}
    <div class="cat-hero">
      <div>
        <h3 style="margin:0 0 4px;font-size:19px;font-weight:800;display:flex;align-items:center;gap:8px">{icon("coins", 20)} <span>كتالوج أسعار المنتجات</span></h3>
        <div class="mut" style="font-size:13px">مرجع أسعار المنتجات الشخصي — ابحث فوراً بالاسم أو التصنيف</div>
      </div>
      <div class="row" style="gap:10px;align-items:center">
        <span class="tag b" id="catTotalBadge">{icon("box", 13)} <span id="catTotalNum">{len(items)}</span> منتج</span>
        <span class="tag p" id="catCatsBadge"><span>{len(cats)}</span> <span>التصنيفات</span></span>
        <button type="button" class="btn" id="catAddBtn" onclick="openCatModal('add')">{icon("plus", 16)} <span>إضافة منتج</span></button>
      </div>
    </div>

    <div class="cat-search-bar">
      <div class="cat-search-inp-wrap">
        <span class="cat-search-ico">{icon("search", 18)}</span>
        <input type="text" id="cat_search" class="cat-search-inp" value="{esc(q)}" placeholder="بحث فوري بالاسم أو الفئة..." autocomplete="off">
        <button type="button" id="cat_clear_btn" class="cat-search-clr" onclick="clearCatSearch()" title="مسح البحث" aria-label="مسح البحث">×</button>
      </div>
      <button type="button" class="btn gray sm" id="cat_clear_txt_btn" onclick="clearCatSearch()" style="display:none">{icon("close", 14)} <span>مسح البحث</span></button>
    </div>

    <div id="cat_chips" class="cat-chips"></div>
    <div id="cat_grid" class="cat-grid"></div>
    <div id="cat_empty" class="panel emptystate" style="display:none;padding:42px 20px">
      {icon("search", 32)}
      <div id="cat_empty_txt" style="font-weight:700;font-size:15px">لا توجد منتجات مطابقة</div>
      <button type="button" id="cat_empty_clr" class="btn gray sm" onclick="clearCatSearch()" style="display:none">{icon("close", 14)} <span>مسح البحث</span></button>
    </div>

    <!-- Add / Edit Product Price Catalog Modal -->
    <div id="catModal" class="prof-modal-backdrop noprint" style="display:none" role="dialog" aria-modal="true" aria-labelledby="catModalTitle" onclick="if(event.target===this)closeCatModal()">
      <div class="prof-modal-card">
        <div class="prof-modal-head">
          <h3 id="catModalTitle">{icon("plus", 18)} <span id="catModalHeading">إضافة منتج</span></h3>
          <button type="button" class="prof-modal-close" onclick="closeCatModal()" aria-label="إغلاق">×</button>
        </div>
        <div class="prof-modal-body">
          <div id="catModalErr" class="msg err" style="display:none"><span></span></div>
          <form id="catForm" novalidate>
            <input type="hidden" id="cat_f_id" value="">
            <div class="field">
              <label for="cat_f_name">اسم المنتج *</label>
              <input id="cat_f_name" name="name" required maxlength="160" placeholder="مثال: شاشة Samsung 27 بوصة">
            </div>
            <div class="grid2">
              <div class="field">
                <label for="cat_f_price">سعر المنتج *</label>
                <input id="cat_f_price" name="price" type="number" step="any" min="0" required placeholder="أدخل السعر">
              </div>
              <div class="field">
                <label for="cat_f_cat">التصنيف (اختياري)</label>
                <input id="cat_f_cat" name="category" maxlength="100" placeholder="إلكترونيات / مواد غذائية...">
              </div>
            </div>
            <div class="field">
              <label for="cat_f_desc">وصف مختصر (اختياري)</label>
              <textarea id="cat_f_desc" name="description" rows="3" maxlength="800" placeholder="مواصفات أو ملاحظات عن المنتج والسعر..."></textarea>
            </div>
            <div class="row" style="justify-content:flex-end;gap:8px;margin-top:8px">
              <button type="button" class="btn gray" onclick="closeCatModal()">إلغاء</button>
              <button type="submit" class="btn" id="catSubmitBtn">{icon("check", 15)} <span id="catSubmitLbl">حفظ المنتج</span></button>
            </div>
          </form>
        </div>
      </div>
    </div>

    <script>
    (function(){{
      var _items = {items_json};
      var _activeCat = '';
      var _searchTimer = null;
      var _isSaving = false;

      function _t(s){{ return (window.tr ? window.tr(s) : s); }}
      function escH(s){{ var d=document.createElement('div'); d.textContent=(s==null?'':String(s)); return d.innerHTML; }}
      function fmtPrice(p){{
        var n = Number(p || 0);
        return n.toLocaleString(undefined, {{minimumFractionDigits: (n % 1 === 0 ? 0 : 2), maximumFractionDigits: 2}}) + ' ' + _t('ج.م');
      }}

      function updateCounters(){{
        var totEl=document.getElementById('catTotalNum');
        if(totEl) totEl.textContent=_items.length;
        var cats={{}};
        _items.forEach(function(it){{ if(it.category && it.category.trim()) cats[it.category.trim()]=true; }});
        var cb=document.getElementById('catCatsBadge');
        if(cb) cb.textContent=Object.keys(cats).length + ' ' + _t('التصنيفات');
      }}

      function renderChips(){{
        var box=document.getElementById('cat_chips');
        if(!box)return;
        box.innerHTML='';
        var catSet={{}};
        _items.forEach(function(it){{ if(it.category && it.category.trim()) catSet[it.category.trim()]=true; }});
        var list=Object.keys(catSet).sort();
        if(!list.length) return;
        var allBtn=document.createElement('button');
        allBtn.type='button';
        allBtn.className='cat-chip'+(_activeCat===''?' on':'');
        allBtn.dataset.catChip='';
        allBtn.textContent=_t('الكل')+' ('+_items.length+')';
        box.appendChild(allBtn);
        list.forEach(function(c){{
          var b=document.createElement('button');
          b.type='button';
          b.className='cat-chip'+(_activeCat===c?' on':'');
          b.dataset.catChip=c;
          b.textContent=c;
          box.appendChild(b);
        }});
      }}

      function renderGrid(list){{
        var grid=document.getElementById('cat_grid');
        var emp=document.getElementById('cat_empty');
        var empTxt=document.getElementById('cat_empty_txt');
        var empClr=document.getElementById('cat_empty_clr');
        var inp=document.getElementById('cat_search');
        var q=(inp?inp.value.trim():'');
        var clrBtn=document.getElementById('cat_clear_btn');
        var clrTxtBtn=document.getElementById('cat_clear_txt_btn');
        if(clrBtn) clrBtn.classList.toggle('show', !!(q || _activeCat));
        if(clrTxtBtn) clrTxtBtn.style.display=(q || _activeCat)?'inline-flex':'none';

        if(!list.length){{
          grid.innerHTML='';
          grid.style.display='none';
          emp.style.display='flex';
          if(q || _activeCat){{
            empTxt.textContent=_t('لا توجد منتجات مطابقة');
            if(empClr) empClr.style.display='inline-flex';
          }}else{{
            empTxt.textContent=_t('لا توجد منتجات في الكتالوج بعد');
            if(empClr) empClr.style.display='none';
          }}
          return;
        }}
        emp.style.display='none';
        grid.style.display='grid';
        grid.innerHTML=list.map(function(it, idx){{
          var catH = it.category ? '<span class="tag b">'+escH(it.category)+'</span>' : '';
          var descH = it.description ? '<div class="cat-card-desc">'+escH(it.description)+'</div>' : '';
          var dt = (it.updated_at || it.created_at || '').slice(0, 16);
          return '<div class="cat-card" data-cat-id="'+it.id+'" style="animation-delay:'+Math.min(idx*20, 220)+'ms">'+
            '<div class="cat-card-head">'+
              '<div style="min-width:0;flex:1">'+
                '<div class="cat-card-title">'+escH(it.name)+'</div>'+
                (catH?'<div style="margin-top:6px">'+catH+'</div>':'')+
              '</div>'+
              '<div class="cat-price-pill">'+escH(fmtPrice(it.price))+'</div>'+
            '</div>'+
            descH+
            '<div class="cat-card-foot">'+
              '<span class="mut" style="font-size:11.5px">'+escH(dt)+'</span>'+
              '<div class="row" style="gap:6px">'+
                '<button type="button" class="btn gray sm cat-edit-btn" data-cat-edit="'+it.id+'">'+escH(_t('تعديل'))+'</button>'+
                '<button type="button" class="btn red sm cat-del-btn" data-cat-del="'+it.id+'">'+escH(_t('حذف'))+'</button>'+
              '</div>'+
            '</div>'+
          '</div>';
        }}).join('');
      }}

      function applyFilter(){{
        var inp=document.getElementById('cat_search');
        var q=(inp?inp.value.trim().toLowerCase():'');
        var filtered=_items.filter(function(it){{
          if(_activeCat && (it.category||'').trim()!==_activeCat) return false;
          if(!q) return true;
          return (it.name||'').toLowerCase().indexOf(q)!==-1 || (it.category||'').toLowerCase().indexOf(q)!==-1;
        }});
        renderGrid(filtered);
      }}

      window.pickCatChip=function(c){{
        _activeCat=c||'';
        renderChips();
        applyFilter();
      }};

      window.clearCatSearch=function(){{
        var inp=document.getElementById('cat_search');
        if(inp) inp.value='';
        _activeCat='';
        renderChips();
        applyFilter();
        if(inp) inp.focus();
      }};

      window.openCatModal=function(mode, id){{
        var m=document.getElementById('catModal');
        var errEl=document.getElementById('catModalErr');
        if(errEl){{ errEl.style.display='none'; }}
        var idEl=document.getElementById('cat_f_id');
        var nmEl=document.getElementById('cat_f_name');
        var prEl=document.getElementById('cat_f_price');
        var ctEl=document.getElementById('cat_f_cat');
        var dsEl=document.getElementById('cat_f_desc');
        var hdEl=document.getElementById('catModalHeading');
        var lblEl=document.getElementById('catSubmitLbl');
        var btn=document.getElementById('catSubmitBtn');
        _isSaving=false;
        if(btn) btn.disabled=false;
        if(lblEl) lblEl.textContent=_t('حفظ المنتج');
        if(mode==='edit' && id){{
          var it=_items.find(function(x){{return Number(x.id)===Number(id);}});
          if(!it)return;
          idEl.value=String(it.id);
          nmEl.value=it.name||'';
          prEl.value=String(it.price!=null?it.price:'');
          ctEl.value=it.category||'';
          dsEl.value=it.description||'';
          if(hdEl) hdEl.textContent=_t('تعديل المنتج');
        }}else{{
          idEl.value='';
          nmEl.value='';
          prEl.value='';
          ctEl.value='';
          dsEl.value='';
          if(hdEl) hdEl.textContent=_t('إضافة منتج');
        }}
        m.classList.add('open');
        m.style.display='flex';
        setTimeout(function(){{ nmEl.focus(); }}, 40);
      }};

      window.closeCatModal=function(){{
        var m=document.getElementById('catModal');
        if(!m)return;
        m.classList.remove('open');
        m.style.display='none';
        _isSaving=false;
      }};

      window.submitCatForm=function(ev){{
        if(ev) ev.preventDefault();
        if(_isSaving) return;
        var idEl=document.getElementById('cat_f_id');
        var nmEl=document.getElementById('cat_f_name');
        var prEl=document.getElementById('cat_f_price');
        var ctEl=document.getElementById('cat_f_cat');
        var dsEl=document.getElementById('cat_f_desc');
        var errEl=document.getElementById('catModalErr');
        var btn=document.getElementById('catSubmitBtn');
        var lblEl=document.getElementById('catSubmitLbl');

        var name=nmEl.value.trim();
        var priceRaw=prEl.value.trim().replace(/[٠-٩]/g,function(d){{return '٠١٢٣٤٥٦٧٨٩'.indexOf(d);}});
        var price=Number(priceRaw);
        if(!name){{
          errEl.querySelector('span').textContent=_t('اسم المنتج مطلوب');
          errEl.style.display='flex';nmEl.focus();return;
        }}
        if(priceRaw==='' || isNaN(price) || price<0){{
          errEl.querySelector('span').textContent=_t('أدخل سعراً صحيحاً (أكبر من أو يساوي 0)');
          errEl.style.display='flex';prEl.focus();return;
        }}
        errEl.style.display='none';
        _isSaving=true;
        if(btn) btn.disabled=true;
        if(lblEl) lblEl.textContent=_t('جاري الحفظ...');

        var eid=idEl.value.trim();
        var url=eid?('/api/catalog/'+eid+'/update'):'/api/catalog';
        var hdrs={{'Content-Type':'application/json'}};
        if(window.getCsrfToken && window.getCsrfToken()){{
          hdrs['X-CSRF-Token']=window.getCsrfToken();
        }}
        fetch(url,{{
          method:'POST',
          headers:hdrs,
          body:JSON.stringify({{
            name:name,
            price:price,
            category:ctEl.value.trim(),
            description:dsEl.value.trim()
          }})
        }}).then(function(r){{
          return r.json().catch(function(){{return {{}};}}).then(function(d){{return {{ok:r.ok,d:d}};}});
        }}).then(function(res){{
          _isSaving=false;
          if(btn) btn.disabled=false;
          if(lblEl) lblEl.textContent=_t('حفظ المنتج');
          if(!res.ok || !res.d || !res.d.ok){{
            errEl.querySelector('span').textContent=(res.d&&res.d.error)||'تعذر حفظ المنتج';
            errEl.style.display='flex';
            return;
          }}
          var item=res.d.item;
          if(eid){{
            var idx=_items.findIndex(function(x){{return Number(x.id)===Number(eid);}});
            if(idx!==-1) _items[idx]=item; else _items.unshift(item);
          }}else{{
            _items.unshift(item);
          }}
          closeCatModal();
          updateCounters();
          renderChips();
          applyFilter();
          if(window.showToast) showToast('تم الحفظ','ok');
        }}).catch(function(){{
          _isSaving=false;
          if(btn) btn.disabled=false;
          if(lblEl) lblEl.textContent=_t('حفظ المنتج');
          errEl.querySelector('span').textContent='تعذر الاتصال بالخادم';
          errEl.style.display='flex';
        }});
      }};

      var formEl=document.getElementById('catForm');
      if(formEl) formEl.addEventListener('submit', window.submitCatForm);

      var chipsEl=document.getElementById('cat_chips');
      if(chipsEl){{
        chipsEl.addEventListener('click',function(e){{
          var btn=e.target.closest('[data-cat-chip]');
          if(btn) window.pickCatChip(btn.dataset.catChip||'');
        }});
      }}
      var gridEl=document.getElementById('cat_grid');
      if(gridEl){{
        gridEl.addEventListener('click',function(e){{
          var eb=e.target.closest('[data-cat-edit]');
          if(eb){{ window.openCatModal('edit', eb.dataset.catEdit); return; }}
          var db=e.target.closest('[data-cat-del]');
          if(db){{ window.deleteCatItem(db.dataset.catDel); }}
        }});
      }}

      window.deleteCatItem=function(id){{
        var it=_items.find(function(x){{return Number(x.id)===Number(id);}});
        var nm=it?it.name:('#'+id);
        window.fridayConfirm('هل أنت متأكد من حذف هذا السجل؟',function(){{
          fetch('/api/catalog/'+id+'/delete',{{method:'POST'}})
            .then(function(r){{return r.json().then(function(d){{return {{ok:r.ok,d:d}};}});}})
            .then(function(res){{
              if(!res.ok || !res.d || !res.d.ok){{
                if(window.showToast) showToast((res.d&&res.d.error)||'غير مسموح','err');
                return;
              }}
              _items=_items.filter(function(x){{return Number(x.id)!==Number(id);}});
              updateCounters();
              renderChips();
              applyFilter();
              if(window.showToast) showToast('تم الحذف','ok');
            }}).catch(function(){{
              if(window.showToast) showToast('تعذر الاتصال بالخادم','err');
            }});
        }},{{
          name:nm,
          type:_t('كتالوج أسعار المنتجات'),
          effect:_t('سيتم حذف هذا المنتج نهائياً من قاعدة البيانات.'),
          undoable:_t('حذف نهائي لا يمكن التراجع عنه')
        }});
      }};

      var sInp=document.getElementById('cat_search');
      if(sInp){{
        sInp.addEventListener('input',function(){{
          clearTimeout(_searchTimer);
          applyFilter();
          var q=sInp.value.trim();
          _searchTimer=setTimeout(function(){{
            if(!q)return;
            fetch('/api/catalog/search?q='+encodeURIComponent(q))
              .then(function(r){{return r.ok?r.json():null;}})
              .then(function(d){{
                if(d&&d.ok&&Array.isArray(d.items)&&sInp.value.trim()===q){{
                  var known={{}};
                  _items.forEach(function(x){{known[x.id]=true;}});
                  d.items.forEach(function(x){{ if(!known[x.id]) _items.push(x); }});
                  applyFilter();
                }}
              }}).catch(function(){{}});
          }},160);
        }});
      }}
      document.addEventListener('keydown',function(ev){{
        if(ev.key==='Escape') closeCatModal();
      }});

      updateCounters();
      renderChips();
      applyFilter();
    }})();
    </script>
    """
    return layout("كتالوج أسعار المنتجات", body, user, "/catalog", msg, back_url="/", con=con)
