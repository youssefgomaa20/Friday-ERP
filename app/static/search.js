/* Friday ERP Global Smart Search Engine (Ctrl+K Command Palette) */
(function(){
 "use strict";
 var activeCat = 'all';
 var selIdx = -1;
 var items = [];
 var allowedCats = [];
 var timer = null;
 var loadedOnce = false;

 function tr(s){ return (window.tr ? window.tr(s) : s); }
 function uid(){
  var m = document.querySelector('meta[name="current-uid"]');
  return m ? (m.getAttribute('content') || '0') : '0';
 }
 function recentKey(){ return 'friday_recent_searches:' + uid(); }
 function getRecent(){
  try{
   var a = JSON.parse(localStorage.getItem(recentKey()) || '[]');
   return Array.isArray(a) ? a : [];
  }catch(e){ return []; }
 }
 function saveRecent(q){
  q = (q || '').trim();
  if(!q || q.length < 1) return;
  var arr = getRecent().filter(function(x){ return x !== q; });
  arr.unshift(q);
  if(arr.length > 8) arr = arr.slice(0, 8);
  try{ localStorage.setItem(recentKey(), JSON.stringify(arr)); }catch(e){}
 }
 function clearRecent(){
  try{ localStorage.removeItem(recentKey()); }catch(e){}
  renderEmptyOrRecent();
 }

 function escNode(text){ return document.createTextNode(text == null ? '' : String(text)); }

 function highlightEl(text, query){
  var span = document.createElement('span');
  var s = text == null ? '' : String(text);
  var q = (query || '').trim();
  if(!q){ span.appendChild(escNode(s)); return span; }
  var low = s.toLowerCase(), ql = q.toLowerCase();
  var idx = 0, pos;
  while((pos = low.indexOf(ql, idx)) > -1){
   if(pos > idx) span.appendChild(escNode(s.slice(idx, pos)));
   var mk = document.createElement('mark');
   mk.className = 'gs-hl';
   mk.textContent = s.slice(pos, pos + q.length);
   span.appendChild(mk);
   idx = pos + q.length;
  }
  if(idx < s.length) span.appendChild(escNode(s.slice(idx)));
  return span;
 }

 function renderCategories(){
  var box = document.getElementById('gsearchcats');
  if(!box) return;
  box.innerHTML = '';
  var allBtn = document.createElement('button');
  allBtn.type = 'button';
  allBtn.className = 'gs-chip' + (activeCat === 'all' ? ' on' : '');
  allBtn.textContent = tr('الكل');
  allBtn.onclick = function(){ activeCat = 'all'; renderCategories(); runSearch(); };
  box.appendChild(allBtn);

  allowedCats.forEach(function(c){
   var b = document.createElement('button');
   b.type = 'button';
   b.className = 'gs-chip' + (activeCat === c.key ? ' on' : '');
   b.textContent = tr(c.label);
   b.onclick = function(){ activeCat = c.key; renderCategories(); runSearch(); };
   box.appendChild(b);
  });
 }

 function renderEmptyOrRecent(){
  var body = document.getElementById('gsearchbody');
  if(!body) return;
  items = [];
  selIdx = -1;
  var rec = getRecent();
  body.innerHTML = '';
  if(rec.length){
   var hdr = document.createElement('div');
   hdr.className = 'gs-sec-head';
   var t = document.createElement('span');
   t.textContent = tr('عمليات البحث الأخيرة');
   var clr = document.createElement('button');
   clr.type = 'button';
   clr.className = 'gs-clr';
   clr.textContent = tr('إلغاء الكل');
   clr.onclick = clearRecent;
   hdr.appendChild(t); hdr.appendChild(clr);
   body.appendChild(hdr);
   rec.forEach(function(q){
    var row = document.createElement('button');
    row.type = 'button';
    row.className = 'gs-recent-item';
    row.textContent = q;
    row.onclick = function(){
     var inp = document.getElementById('gsearchinput');
     if(inp){ inp.value = q; runSearch(); inp.focus(); }
    };
    body.appendChild(row);
   });
  }else{
   var emp = document.createElement('div');
   emp.className = 'gs-empty';
   emp.textContent = tr('اكتب للبحث عن الفواتير، المنتجات، العملاء، الموظفين، المدفوعات، المصروفات، المخزون، والمهام...');
   body.appendChild(emp);
  }
 }

 function updateAllLink(q){
  var a = document.getElementById('gsearchall');
  if(!a) return;
  var df = (document.getElementById('gsearchfrom') || {}).value || '';
  var dt = (document.getElementById('gsearchto') || {}).value || '';
  a.href = '/search?q=' + encodeURIComponent(q || '') + '&category=' + encodeURIComponent(activeCat) + '&from=' + encodeURIComponent(df) + '&to=' + encodeURIComponent(dt);
 }

 function renderResults(data, q){
  var body = document.getElementById('gsearchbody');
  if(!body) return;
  body.innerHTML = '';
  items = data.results || [];
  selIdx = items.length ? 0 : -1;
  if(!items.length){
   var emp = document.createElement('div');
   emp.className = 'gs-empty';
   emp.textContent = tr('لا توجد نتائج مطابقة لبحثك');
   body.appendChild(emp);
   return;
  }

  // Group results by category_label while preserving keyboard order
  var groups = {};
  var order = [];
  items.forEach(function(it, flatIdx){
   it._flatIdx = flatIdx;
   if(!groups[it.category_label]){
    groups[it.category_label] = [];
    order.push(it.category_label);
   }
   groups[it.category_label].push(it);
  });

  order.forEach(function(gLabel){
   var gh = document.createElement('div');
   gh.className = 'gs-group-lbl';
   gh.textContent = tr(gLabel) + ' (' + groups[gLabel].length + ')';
   body.appendChild(gh);

   groups[gLabel].forEach(function(it){
    var a = document.createElement('a');
    a.className = 'gs-item' + (it._flatIdx === selIdx ? ' on' : '');
    a.href = it.url;
    a.dataset.idx = String(it._flatIdx);
    a.onclick = function(){ saveRecent(q); };

    var main = document.createElement('div');
    main.className = 'gs-item-main';
    var titleEl = document.createElement('div');
    titleEl.className = 'gs-item-title';
    titleEl.appendChild(highlightEl(it.title, q));
    var subEl = document.createElement('div');
    subEl.className = 'gs-item-sub';
    subEl.appendChild(highlightEl(it.subtitle, q));
    main.appendChild(titleEl);
    main.appendChild(subEl);

    var right = document.createElement('div');
    right.className = 'gs-item-right';
    if(it.badge){
     var bd = document.createElement('span');
     bd.className = 'tag b';
     bd.textContent = tr(it.badge);
     right.appendChild(bd);
    }
    a.appendChild(main);
    a.appendChild(right);
    body.appendChild(a);
   });
  });
 }

 function runSearch(){
  var inp = document.getElementById('gsearchinput');
  var spin = document.getElementById('gsearchspin');
  var q = inp ? inp.value.trim() : '';
  updateAllLink(q);
  if(!q){
   if(spin) spin.style.display = 'none';
   if(!loadedOnce){
    fetch('/api/search?q=').then(function(r){ return r.json(); }).then(function(d){
     if(d && d.allowed_categories){ allowedCats = d.allowed_categories; loadedOnce = true; renderCategories(); }
    }).catch(function(){});
   }
   renderEmptyOrRecent();
   return;
  }
  var df = (document.getElementById('gsearchfrom') || {}).value || '';
  var dt = (document.getElementById('gsearchto') || {}).value || '';
  if(spin) spin.style.display = 'inline-block';
  var url = '/api/search?q=' + encodeURIComponent(q) + '&category=' + encodeURIComponent(activeCat) + '&from=' + encodeURIComponent(df) + '&to=' + encodeURIComponent(dt) + '&limit=30';
  fetch(url).then(function(r){ return r.json(); }).then(function(d){
   if(spin) spin.style.display = 'none';
   if(d && d.allowed_categories){ allowedCats = d.allowed_categories; loadedOnce = true; renderCategories(); }
   renderResults(d || {results: []}, q);
  }).catch(function(){
   if(spin) spin.style.display = 'none';
  });
 }

 function moveSel(delta){
  if(!items.length) return;
  selIdx = (selIdx + delta + items.length) % items.length;
  var els = document.querySelectorAll('#gsearchbody .gs-item');
  els.forEach(function(el){
   var on = parseInt(el.dataset.idx, 10) === selIdx;
   el.classList.toggle('on', on);
   if(on) el.scrollIntoView({block: 'nearest'});
  });
 }

 window.openGlobalSearch = function(){
  var back = document.getElementById('gsearchback');
  if(!back) return;
  back.classList.add('open');
  var inp = document.getElementById('gsearchinput');
  if(inp){ setTimeout(function(){ inp.focus(); inp.select(); }, 30); }
  runSearch();
 };
 window.closeGlobalSearch = function(){
  var back = document.getElementById('gsearchback');
  if(back) back.classList.remove('open');
 };

 document.addEventListener('DOMContentLoaded', function(){
  var back = document.getElementById('gsearchback');
  var inp = document.getElementById('gsearchinput');
  var df = document.getElementById('gsearchfrom');
  var dt = document.getElementById('gsearchto');
  if(!back || !inp) return;

  back.addEventListener('click', function(e){
   if(e.target === back) window.closeGlobalSearch();
  });
  inp.addEventListener('input', function(){
   clearTimeout(timer);
   timer = setTimeout(runSearch, 160);
  });
  if(df) df.addEventListener('change', runSearch);
  if(dt) dt.addEventListener('change', runSearch);

  inp.addEventListener('keydown', function(e){
   if(e.key === 'ArrowDown'){ e.preventDefault(); moveSel(1); }
   else if(e.key === 'ArrowUp'){ e.preventDefault(); moveSel(-1); }
   else if(e.key === 'Enter'){
    e.preventDefault();
    if(selIdx >= 0 && items[selIdx]){
     saveRecent(inp.value);
     location.href = items[selIdx].url;
    }else if(inp.value.trim()){
     saveRecent(inp.value);
     updateAllLink(inp.value.trim());
     location.href = document.getElementById('gsearchall').href;
    }
   }else if(e.key === 'Escape'){
    e.preventDefault();
    window.closeGlobalSearch();
   }
  });
 });

 document.addEventListener('keydown', function(e){
  if((e.ctrlKey || e.metaKey) && (e.key === 'k' || e.key === 'K')){
   e.preventDefault();
   var back = document.getElementById('gsearchback');
   if(back && back.classList.contains('open')) window.closeGlobalSearch();
   else window.openGlobalSearch();
  }else if(e.key === 'Escape'){
   var back = document.getElementById('gsearchback');
   if(back && back.classList.contains('open')) window.closeGlobalSearch();
  }
 });
})();
