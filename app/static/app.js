/* Friday ERP Client Interactive Engine */
(function(){
 "use strict";
 var T = window.__I18N || {};
 function getCsrf(){
  var m=document.querySelector('meta[name="csrf-token"]');
  return m?(m.getAttribute('content')||''):'';
 }
 window.getCsrfToken=getCsrf;
 if(window.fetch){
  var _origFetch=window.fetch.bind(window);
  window.fetch=function(input,init){
   var opt=init?Object.assign({},init):{};
   var method=((opt.method||(input&&input.method)||'GET')+'').toUpperCase();
   var urlStr=(typeof input==='string')?input:(input&&input.url?input.url:'');
   var sameOrigin=urlStr && (urlStr.charAt(0)==='/' || urlStr.indexOf(location.origin+'/')===0);
   if(sameOrigin && method!=='GET' && method!=='HEAD' && method!=='OPTIONS'){
    var tok=getCsrf();
    if(tok){
     var h=new Headers(opt.headers||(input&&input.headers)||undefined);
     if(!h.has('X-CSRF-Token'))h.set('X-CSRF-Token',tok);
     opt.headers=h;
    }
   }
   return _origFetch(input,opt);
  };
 }
 function injectFormCsrf(root){
  var tok=getCsrf();if(!tok)return;
  (root||document).querySelectorAll('form[method="post"],form[method="POST"]').forEach(function(fm){
   var inp=fm.querySelector('input[name="csrf_token"]');
   if(!inp){inp=document.createElement('input');inp.type='hidden';inp.name='csrf_token';fm.appendChild(inp);}
   if(!inp.value)inp.value=tok;
  });
 }
 function curLang(){try{return localStorage.getItem('lang')||'ar';}catch(e){return 'ar';}}
 function tr(s){
  if(curLang()!=='en')return s;
  if(T[s])return T[s];
  return s;
 }
 function translateText(txt){
  if(!txt)return txt;
  var trimmed=txt.trim();
  if(trimmed && T[trimmed])return txt.replace(trimmed,T[trimmed]);
  if(/ج\.م/.test(txt))return txt.replace(/ج\.م/g,'EGP');
  return txt;
 }
 function translateRoot(root){
  if(curLang()!=='en')return;
  var r=root||document.body;
  if(!r)return;
  r.querySelectorAll('[data-en]').forEach(function(el){
   if(!el.dataset.ar)el.dataset.ar=el.textContent;
   el.textContent=el.dataset.en;
  });
  var walker=document.createTreeWalker(r,NodeFilter.SHOW_TEXT);
  var n,list=[];
  while((n=walker.nextNode()))list.push(n);
  list.forEach(function(t){
   var p=t.parentElement;
   if(p && (p.tagName==='SCRIPT'||p.tagName==='STYLE'||p.closest('[data-no-tr]')))return;
   var nv=translateText(t.nodeValue);
   if(nv!==t.nodeValue)t.nodeValue=nv;
  });
  r.querySelectorAll('[placeholder]').forEach(function(e){if(T[e.placeholder])e.placeholder=T[e.placeholder];});
  r.querySelectorAll('[title]').forEach(function(e){if(T[e.title])e.title=T[e.title];});
  r.querySelectorAll('[data-tip]').forEach(function(e){var v=e.getAttribute('data-tip');if(v&&T[v])e.setAttribute('data-tip',T[v]);});
  r.querySelectorAll('option').forEach(function(e){var v=e.textContent.trim();if(T[v])e.textContent=T[v];});
  if(r===document.body){
   var tp=document.title.split(' - ');
   if(tp[0]&&T[tp[0]])document.title=T[tp[0]]+(tp[1]?' - '+tp[1]:'');
  }
 }
 window.curLang=curLang;
 window.tr=tr;
 window.__translate=translateRoot;

 /* Theme & Language & Sidebar Controls */
 window.toggleCollapse=function(){
  var c=document.documentElement.classList.toggle('side-col');
  try{localStorage.setItem('side_col',c?'1':'0');}catch(e){}
  var st=document.getElementById('sidetip');if(st)st.classList.remove('show');
 };
 window.toggleNavGroup=function(idx){
  var g=document.querySelector('.nav-group[data-grp="'+idx+'"]');
  if(!g)return;
  var closed=g.classList.toggle('closed');
  var btn=g.querySelector('.nav-grp-btn');
  if(btn)btn.setAttribute('aria-expanded',closed?'false':'true');
  try{localStorage.setItem('nav_grp_'+idx,closed?'0':'1');}catch(e){}
 };
 window.toggleNavSub=function(key){
  if(document.documentElement.classList.contains('side-col')&&window.innerWidth>860){
   document.documentElement.classList.remove('side-col');
   try{localStorage.setItem('side_col','0');}catch(e){}
  }
  var w=document.querySelector('.nav-sub-wrap[data-sub="'+key+'"]');
  if(!w)return;
  var open=w.classList.toggle('open');
  var btn=w.querySelector('.nav-sub-btn');
  if(btn)btn.setAttribute('aria-expanded',open?'true':'false');
  try{localStorage.setItem('nav_sub_'+key,open?'1':'0');}catch(e){}
  if(open){
   setTimeout(function(){
    if(w.scrollIntoView)w.scrollIntoView({block:'nearest',behavior:'smooth'});
   },120);
  }
 };
 window.toggleProdSubnav=function(){
  var psn=document.getElementById('prodSubnavBar');
  if(!psn)return;
  var col=psn.classList.toggle('collapsed');
  var btn=psn.querySelector('.prod-subnav-toggle');
  if(btn)btn.setAttribute('aria-expanded',col?'false':'true');
  try{localStorage.setItem('prod_subnav_open',col?'0':'1');}catch(e){}
 };
 function initNavGroups(){
  document.querySelectorAll('.nav-group').forEach(function(g){
   var idx=g.dataset.grp;
   var hasAct=g.dataset.hasActive==='1';
   var saved=null;
   try{saved=localStorage.getItem('nav_grp_'+idx);}catch(e){}
   var open=(hasAct || saved!=='0');
   g.classList.toggle('closed',!open);
   var btn=g.querySelector('.nav-grp-btn');
   if(btn)btn.setAttribute('aria-expanded',open?'true':'false');
  });
  document.querySelectorAll('.nav-sub-wrap').forEach(function(w){
   var key=w.dataset.sub;
   var hasAct=w.dataset.hasActive==='1';
   var saved=null;
   try{saved=localStorage.getItem('nav_sub_'+key);}catch(e){}
   var open=(hasAct || saved==='1');
   w.classList.toggle('open',open);
   var btn=w.querySelector('.nav-sub-btn');
   if(btn)btn.setAttribute('aria-expanded',open?'true':'false');
  });
 }
 window.toggleDropMenu=function(id,ev){
  if(ev)ev.stopPropagation();
  var target=document.getElementById(id);
  if(!target)return;
  var wasOpen=target.classList.contains('open');
  document.querySelectorAll('.drop-menu.open').forEach(function(m){m.classList.remove('open');});
  if(typeof window.closeNotif==='function')window.closeNotif();
  if(!wasOpen)target.classList.add('open');
 };
 document.addEventListener('click',function(e){
  if(!e.target.closest('.qa-wrap,.umenu-wrap')){
   document.querySelectorAll('.drop-menu.open').forEach(function(m){m.classList.remove('open');});
  }
  if(!e.target.closest('#npanel,#notifbtn')){
   if(typeof window.closeNotif==='function')window.closeNotif();
  }
 });
 document.addEventListener('keydown',function(e){
  if(e.key==='Escape'){
   document.querySelectorAll('.drop-menu.open').forEach(function(m){m.classList.remove('open');});
   if(typeof window.closeNotif==='function')window.closeNotif();
  }
 });
 window.toggleSide=function(){
  var s=document.getElementById('side'),b=document.getElementById('sideback');
  if(!s)return;
  var on=s.classList.toggle('open');
  if(b)b.classList.toggle('open',on);
 };
 window.toggleLang=function(){
  var l=curLang()==='ar'?'en':'ar';
  try{localStorage.setItem('lang',l);}catch(e){}
  location.reload();
 };
 window.applyThemeBtn=function(t){
  var b=document.getElementById('themebtn');
  if(b && window.__ICONS)b.innerHTML=(t==='dark'?window.__ICONS.sun:window.__ICONS.moon);
  var mc=document.getElementById('themecolor');
  if(mc)mc.content=(t==='dark'?'#050a18':'#f3f7fc');
 };
 window.toggleTheme=function(){
  var t='dark';
  try{t=localStorage.getItem('theme')||'dark';t=t==='dark'?'light':'dark';localStorage.setItem('theme',t);}catch(e){}
  document.documentElement.dataset.theme=t;
  window.applyThemeBtn(t);
 };
 window.goBack=function(fallback){
  try{
   var fbPath=(fallback||'/').split('?')[0];
   var savedList=sessionStorage.getItem('last_list:'+fbPath);
   var ref=document.referrer||'';
   if(ref){
    var ru=new URL(ref,location.origin);
    var bad=(ru.pathname==='/login'||/\/edit$/.test(ru.pathname)||ru.pathname===location.pathname);
    if(ru.origin===location.origin && !bad && window.history.length>1){
     window.history.back();
     return;
    }
   }
   if(savedList && savedList.split('?')[0]!==location.pathname){
    location.href=savedList;
    return;
   }
  }catch(e){}
  location.href=fallback||'/';
 };

 /* Toast Notifications */
 window.showToast=function(msg,kind){
  var stack=document.getElementById('toaststack');
  if(!stack){
   stack=document.createElement('div');stack.id='toaststack';stack.className='toast-stack';
   document.body.appendChild(stack);
  }
  var el=document.createElement('div');
  el.className='toast '+(kind||'info');
  el.innerHTML='<span style="flex:1"></span><button type="button" class="msg-x" aria-label="Close">×</button>';
  el.firstChild.textContent=tr(msg);
  el.querySelector('.msg-x').onclick=function(){el.remove();};
  stack.appendChild(el);
  setTimeout(function(){if(el.parentNode)el.remove();},4500);
 };

 /* Accessible Confirmation Modal (replaces native confirm smoothly) */
 window.fridayConfirm=function(message,onYes,details){
  var back=document.getElementById('fconfirmback');
  if(!back){
   if(window.confirm(tr(message)))onYes();
   return;
  }
  var titleEl=document.getElementById('fconfirmtitle');
  var msgEl=document.getElementById('fconfirmmsg');
  var detEl=document.getElementById('fconfirmdetails');
  var okBtn=document.getElementById('fconfirmok');
  var noBtn=document.getElementById('fconfirmno');
  msgEl.textContent=tr(message);
  if(detEl){
   detEl.innerHTML='';
   if(details && (details.name || details.type || details.effect || details.undoable)){
    detEl.style.display='grid';
    var rows=[
     ['السجل:', details.name],
     ['النوع:', details.type],
     ['التأثير:', details.effect],
     ['الاستعادة:', details.undoable]
    ];
    rows.forEach(function(rw){
     if(!rw[1])return;
     var d=document.createElement('div');d.className='fconfirm-row';
     var k=document.createElement('span');k.className='mut';k.textContent=tr(rw[0])+' ';
     var v=document.createElement('b');v.textContent=tr(rw[1]);
     d.appendChild(k);d.appendChild(v);detEl.appendChild(d);
    });
    if(titleEl)titleEl.textContent=tr('تأكيد الحذف');
    okBtn.textContent=tr('تأكيد الحذف');
   }else{
    detEl.style.display='none';
    if(titleEl)titleEl.textContent=tr('تأكيد');
    okBtn.textContent=tr('نعم، متابعة');
   }
  }
  noBtn.textContent=tr('إلغاء');
  back.classList.add('open');
  okBtn.focus();
  function close(){back.classList.remove('open');okBtn.onclick=null;noBtn.onclick=null;}
  noBtn.onclick=close;
  back.onclick=function(e){if(e.target===back)close();};
  okBtn.onclick=function(){close();onYes();};
 };

 /* Password Visibility Toggle */
 window.togglePw=function(btn){
  var wrap=btn.closest('.pw-wrap');if(!wrap)return;
  var inp=wrap.querySelector('input');if(!inp)return;
  var show=inp.type==='password';
  inp.type=show?'text':'password';
  if(window.__ICONS){
   btn.innerHTML=show?window.__ICONS.eyeoff:window.__ICONS.eye;
  }
 };

 /* Notifications Side Drawer */
 var _notifCtrl=null;
 function setNotifBadge(n){
  var b=document.getElementById('nbadge');if(!b)return;
  var cnt=Math.max(0,parseInt(n,10)||0);
  b.textContent=cnt;
  b.style.display=cnt?'flex':'none';
 }
 window.closeNotif=function(){
  var p=document.getElementById('npanel'),bk=document.getElementById('nback'),btn=document.getElementById('notifbtn');
  if(p)p.classList.remove('open');
  if(bk)bk.classList.remove('open');
  document.body.classList.remove('nopen');
  if(btn)btn.setAttribute('aria-expanded','false');
 };
 window.toggleNotif=function(ev){
  if(ev)ev.stopPropagation();
  var p=document.getElementById('npanel'),bk=document.getElementById('nback'),btn=document.getElementById('notifbtn');
  if(!p)return;
  document.querySelectorAll('.drop-menu.open').forEach(function(m){m.classList.remove('open');});
  var willOpen=!p.classList.contains('open');
  p.classList.toggle('open',willOpen);
  if(bk)bk.classList.toggle('open',willOpen);
  document.body.classList.toggle('nopen',willOpen);
  if(btn)btn.setAttribute('aria-expanded',willOpen?'true':'false');
  if(willOpen)loadNotifs();
 };
 window.loadNotifs=function(){
  var p=document.getElementById('npanel');
  if(!p)return;
  if(_notifCtrl){try{_notifCtrl.abort();}catch(e){}}
  _notifCtrl=window.AbortController?new AbortController():null;
  p.innerHTML='<div class="nhead"><div class="nhead-top"><h3>'+tr('الإشعارات')+'</h3><button type="button" class="prof-modal-close" onclick="closeNotif()" aria-label="Close">×</button></div></div><div class="nskel"><span></span><span></span></div><div class="nskel"><span></span><span></span></div><div class="nskel"><span></span><span></span></div>';
  var opt=_notifCtrl?{signal:_notifCtrl.signal}:undefined;
  fetch('/notifications',opt).then(function(r){
   if(!r.ok)throw new Error('HTTP '+r.status);
   return r.text();
  }).then(function(h){
   var np=document.getElementById('npanel');
   if(np){np.innerHTML=h;translateRoot(np);}
  }).catch(function(err){
   if(err&&err.name==='AbortError')return;
   var np=document.getElementById('npanel');
   if(np){
    np.innerHTML='<div class="nhead"><div class="nhead-top"><h3>'+tr('الإشعارات')+'</h3><button type="button" class="prof-modal-close" onclick="closeNotif()" aria-label="Close">×</button></div></div><div class="nerr"><div>'+tr('تعذر تحميل الإشعارات')+'</div><button type="button" class="btn blue sm" onclick="loadNotifs()">'+tr('إعادة المحاولة')+'</button></div>';
   }
  });
 };
 window.readAllNotifs=function(){
  fetch('/notifications/read-all?json=1',{method:'POST'}).then(function(r){return r.json();}).then(function(d){
   if(d&&typeof d.unread==='number')setNotifBadge(d.unread);else setNotifBadge(0);
   loadNotifs();
  }).catch(function(){showToast('تعذر الاتصال بالخادم','err');});
 };
 window.deleteNotif=function(id,title){
  window.fridayConfirm('هل أنت متأكد من حذف هذا الإشعار؟',function(){
   fetch('/notifications/'+id+'/delete',{method:'POST'}).then(function(r){
    return r.json().catch(function(){return {};}).then(function(d){return {ok:r.ok,d:d};});
   }).then(function(res){
    if(!res.ok){showToast((res.d&&res.d.error)||'غير مسموح','err');return;}
    if(res.d&&typeof res.d.unread==='number')setNotifBadge(res.d.unread);else refreshBadge();
    loadNotifs();showToast('تم الحذف','ok');
   }).catch(function(){showToast('تعذر الاتصال بالخادم','err');});
  },{name:title||('#'+id),type:'إشعار',effect:'سيتم حذف الإشعار فقط دون المساس بالسجل المرتبط.',undoable:'حذف نهائي لا يمكن التراجع عنه'});
 };
 window.clearAllNotifs=function(){
  window.fridayConfirm('هل أنت متأكد من حذف جميع الإشعارات المسموح بحذفها؟',function(){
   fetch('/notifications/clear-all',{method:'POST'}).then(function(r){
    return r.json().catch(function(){return {};}).then(function(d){return {ok:r.ok,d:d};});
   }).then(function(res){
    if(!res.ok){showToast((res.d&&res.d.error)||'تعذر حذف الإشعارات','err');return;}
    if(res.d&&typeof res.d.unread==='number')setNotifBadge(res.d.unread);else refreshBadge();
    loadNotifs();showToast('تم الحذف','ok');
   }).catch(function(){showToast('تعذر الاتصال بالخادم','err');});
  },{name:'جميع الإشعارات',type:'إشعارات',effect:'سيتم مسح جميع الإشعارات دون حذف أي سجلات تجارية.',undoable:'حذف نهائي لا يمكن التراجع عنه'});
 };
 window.toggleNotifRead=function(id,markRead){
  fetch('/notifications/'+id+'/toggle?read='+(markRead?'1':'0')+'&json=1',{method:'POST'})
   .then(function(r){return r.json();})
   .then(function(d){
    if(d&&typeof d.unread==='number')setNotifBadge(d.unread);else refreshBadge();
    loadNotifs();
   }).catch(function(){showToast('تعذر الاتصال بالخادم','err');});
 };
 window.refreshBadge=function(){
  var b=document.getElementById('nbadge');if(!b)return;
  fetch('/notifications/count').then(function(r){return r.text();}).then(function(t){
   setNotifBadge(t);
  }).catch(function(){});
 };
 window.refreshChatBadge=function(){
  var b=document.getElementById('chatbadge');if(!b)return;
  fetch('/api/chat/unread').then(function(r){return r.json();}).then(function(d){
   var n=parseInt(d.count,10)||0;b.textContent=n;b.style.display=n?'inline-flex':'none';
  }).catch(function(){});
 };

 /* Real-time SSE with Automatic Reconnection & Status Events */
 window.__rtStatus='connecting';
 function emitRtStatus(st){
  window.__rtStatus=st;
  try{window.dispatchEvent(new CustomEvent('friday:rt-status',{detail:{status:st}}));}catch(e){}
 }
 function initRealtime(){
  if(!document.querySelector('meta[name="current-uid"]'))return;
  var es=null,retryMs=1500,retryTimer=null,pollTimer=null;
  function startFallbackPoll(){
   if(pollTimer)return;
   pollTimer=setInterval(function(){
    if(document.hidden||window.__rtStatus==='connected')return;
    refreshBadge();refreshChatBadge();
    if(window.__onRealtimeEvent)window.__onRealtimeEvent({fallback:true});
   },6000);
  }
  function stopFallbackPoll(){if(pollTimer){clearInterval(pollTimer);pollTimer=null;}}
  function handlePayload(ev){
   try{
    var d=JSON.parse(ev.data);
    var b=document.getElementById('nbadge');
    if(b && typeof d.notif_count==='number'){b.textContent=d.notif_count;b.style.display=d.notif_count?'flex':'none';}
    var cb=document.getElementById('chatbadge');
    if(cb && typeof d.chat_unread==='number'){cb.textContent=d.chat_unread;cb.style.display=d.chat_unread?'inline-flex':'none';}
    var tb=document.getElementById('trashbadge');
    if(tb && typeof d.trash_count==='number'){tb.textContent=d.trash_count;tb.style.display=d.trash_count?'inline-flex':'none';}
    if(window.__onRealtimeEvent)window.__onRealtimeEvent(d);
   }catch(e){}
  }
  function connectSSE(){
   if(retryTimer){clearTimeout(retryTimer);retryTimer=null;}
   if(!window.EventSource){emitRtStatus('disconnected');startFallbackPoll();return;}
   if(!navigator.onLine){emitRtStatus('disconnected');startFallbackPoll();return;}
   emitRtStatus('connecting');
   try{
    es=new EventSource('/api/events');
    es.onopen=function(){retryMs=1500;emitRtStatus('connected');stopFallbackPoll();};
    es.addEventListener('hello',function(ev){retryMs=1500;emitRtStatus('connected');stopFallbackPoll();handlePayload(ev);});
    es.addEventListener('ping',function(ev){retryMs=1500;emitRtStatus('connected');stopFallbackPoll();handlePayload(ev);});
    es.onerror=function(){
     if(es){try{es.close();}catch(e){}es=null;}
     emitRtStatus(navigator.onLine?'reconnecting':'disconnected');
     startFallbackPoll();
     if(!retryTimer){
      retryTimer=setTimeout(connectSSE,retryMs);
      retryMs=Math.min(Math.round(retryMs*1.6),15000);
     }
    };
   }catch(e){
    emitRtStatus('disconnected');startFallbackPoll();
   }
  }
  window.addEventListener('online',function(){if(window.__reconnectSSE)window.__reconnectSSE();});
  window.addEventListener('offline',function(){if(es){try{es.close();}catch(e){}es=null;}emitRtStatus('disconnected');startFallbackPoll();});
  window.addEventListener('pagehide',function(){if(es){try{es.close();}catch(e){}es=null;}if(retryTimer){clearTimeout(retryTimer);retryTimer=null;}stopFallbackPoll();});
  document.addEventListener('visibilitychange',function(){
   if(!document.hidden && navigator.onLine && (!es || es.readyState===2)){
    if(window.__reconnectSSE)window.__reconnectSSE();
   }
  });
  window.__reconnectSSE=function(){retryMs=1500;if(es){try{es.close();}catch(e){}es=null;}connectSSE();};
  connectSSE();
 }

 /* Table Enhancer: Sorting, Quick Filter & Pagination (preserves all links/forms!) */
 function enhanceTables(){
  document.querySelectorAll('.tblwrap table').forEach(function(tbl){
   if(tbl.dataset.enhanced || tbl.classList.contains('cart') || tbl.dataset.noEnhance)return;
   var tbody=tbl.querySelector('tbody');if(!tbody)return;
   var rows=Array.from(tbody.querySelectorAll('tr'));
   if(rows.length===0)return;
   tbl.dataset.enhanced='1';
   var wrap=tbl.closest('.tblwrap');
   var serverPaged=!!(wrap && wrap.dataset.serverPaged==='1');
   if(!serverPaged && rows.length>=12)rows.forEach(function(r){r._stxt=r.textContent.toLowerCase();});
   var headers=Array.from(tbl.querySelectorAll('thead th'));
   headers.forEach(function(th,idx){
    if(!th.textContent.trim())return;
    th.classList.add('sortable');
    th.addEventListener('click',function(){
     var dir=th.dataset.dir==='asc'?'desc':'asc';
     headers.forEach(function(h){delete h.dataset.dir;});
     th.dataset.dir=dir;
     rows.sort(function(a,b){
      var ac=(a.children[idx]?a.children[idx].textContent:'').trim();
      var bc=(b.children[idx]?b.children[idx].textContent:'').trim();
      var an=parseFloat(ac.replace(/[^\d.-]/g,''));
      var bn=parseFloat(bc.replace(/[^\d.-]/g,''));
      var cmp=(!isNaN(an)&&!isNaN(bn)&&/^[-+]?[\d,.\s]+/.test(ac)&&/^[-+]?[\d,.\s]+/.test(bc))
       ?(an-bn):ac.localeCompare(bc,curLang());
      return dir==='asc'?cmp:-cmp;
     });
     var frag=document.createDocumentFragment();
     rows.forEach(function(r){frag.appendChild(r);});
     tbody.appendChild(frag);
     if(renderPage)renderPage(1);
    });
   });
   /* Row click navigation or selection highlight (excluding links/buttons) */
   tbody.addEventListener('click',function(e){
    if(e.target.closest('a,button,input,select,form,.party-picker,.party-menu'))return;
    var tr=e.target.closest('tr');if(!tr)return;
    var href=tr.getAttribute('data-href');
    if(href){location.href=href;return;}
    tr.classList.toggle('tr-sel');
   });
   /* Add filter & pagination bar when table has >= 12 rows */
   var pageSize=20,curPage=1,filtered=rows.slice(),renderPage=null;
   var stateKey='tbl:'+location.pathname+location.search;
   if(!serverPaged && rows.length>=12 && wrap){
    var tools=document.createElement('div');tools.className='tbl-tools noprint';
    tools.innerHTML='<input class="inp tbl-filter" placeholder="'+tr('تصفية الجدول...')+'"><span class="tbl-count"></span>';
    wrap.insertBefore(tools,tbl);
    var foot=document.createElement('div');foot.className='tbl-foot noprint';
    foot.innerHTML='<span class="tbl-info"></span><div class="tbl-pager"></div>';
    wrap.appendChild(foot);
    var fInp=tools.querySelector('.tbl-filter');
    var cntEl=tools.querySelector('.tbl-count');
    var infoEl=foot.querySelector('.tbl-info');
    var pagerEl=foot.querySelector('.tbl-pager');
    renderPage=function(p){
     var totalP=Math.max(1,Math.ceil(filtered.length/pageSize));
     curPage=Math.max(1,Math.min(p,totalP));
     try{sessionStorage.setItem(stateKey,JSON.stringify({q:fInp.value,p:curPage}));}catch(e){}
     var s=(curPage-1)*pageSize,e=s+pageSize;
     for(var i=0;i<rows.length;i++)rows[i].style.display='none';
     for(var j=s;j<Math.min(e,filtered.length);j++)filtered[j].style.display='';
     cntEl.textContent=filtered.length+' / '+rows.length;
     infoEl.textContent=filtered.length?( (s+1)+'–'+Math.min(e,filtered.length)+' / '+filtered.length ):'0';
     pagerEl.innerHTML='';
     if(totalP>1){
      var prev=document.createElement('button');prev.type='button';prev.textContent=document.documentElement.dir==='ltr'?'‹':'›';prev.disabled=curPage===1;
      prev.onclick=function(){renderPage(curPage-1);};pagerEl.appendChild(prev);
      for(var i=1;i<=totalP;i++){
       if(totalP>7 && i>2 && i<totalP-1 && Math.abs(i-curPage)>1){
        if(i===3||i===totalP-2){var sp=document.createElement('span');sp.textContent='…';pagerEl.appendChild(sp);}
        continue;
       }
       (function(pg){
        var b=document.createElement('button');b.type='button';b.textContent=pg;if(pg===curPage)b.className='on';
        b.onclick=function(){renderPage(pg);};pagerEl.appendChild(b);
       })(i);
      }
      var nxt=document.createElement('button');nxt.type='button';nxt.textContent=document.documentElement.dir==='ltr'?'›':'‹';nxt.disabled=curPage===totalP;
      nxt.onclick=function(){renderPage(curPage+1);};pagerEl.appendChild(nxt);
     }
    };
    var fTimer=null;
    fInp.addEventListener('input',function(){
     clearTimeout(fTimer);
     fTimer=setTimeout(function(){
      var q=fInp.value.trim().toLowerCase();
      filtered=q?rows.filter(function(r){return r._stxt.indexOf(q)>-1;}):rows.slice();
      renderPage(1);
     },120);
    });
    var initP=1;
    try{
     var saved=JSON.parse(sessionStorage.getItem(stateKey)||'null');
     if(saved){
      if(saved.q){fInp.value=saved.q;var sq=saved.q.trim().toLowerCase();filtered=rows.filter(function(r){return r._stxt.indexOf(sq)>-1;});}
      if(saved.p)initP=saved.p;
     }
    }catch(e){}
    renderPage(initP);
   }
  });
 }

 /* Intercept data-confirm forms via event delegation so dynamic content works too */
 var _confirmDelegated=false;
 function enhanceConfirmForms(){
  if(_confirmDelegated)return;
  _confirmDelegated=true;
  document.addEventListener('submit',function(e){
   var form=e.target;
   if(!form||!form.matches||!form.matches('form[data-confirm]'))return;
   if(form.dataset.confirmed==='1')return;
   e.preventDefault();
   var det=(form.dataset.delName||form.dataset.delType)?{
    name:form.dataset.delName||'',
    type:form.dataset.delType||'',
    effect:form.dataset.delEffect||'',
    undoable:form.dataset.delUndoable||''
   }:null;
   window.fridayConfirm(form.dataset.confirm,function(){
    form.dataset.confirmed='1';
    injectFormCsrf(form);
    form.submit();
   },det);
  });
 }

 /* Searchable Customer / Supplier Picker backed by /api/parties */
 function initPartyPickers(){
  var pickers=Array.from(document.querySelectorAll('.party-picker'));
  if(!pickers.length)return;
  function closeAll(except){
   pickers.forEach(function(pk){
    if(pk===except)return;
    pk.classList.remove('open');
    var trBtn=pk.querySelector('.party-trigger');
    var mn=pk.querySelector('.party-menu');
    if(trBtn)trBtn.setAttribute('aria-expanded','false');
    if(mn)mn.classList.remove('open');
   });
  }
  function escHtml(s){
   var d=document.createElement('div');d.textContent=(s==null?'':String(s));return d.innerHTML;
  }
  pickers.forEach(function(pk){
   var kind=pk.dataset.kind||'client';
   var ph=pk.dataset.placeholder||(kind==='client'?'اختر العميل':'اختر المورد');
   var canAdd=pk.dataset.canAdd==='1';
   var onChange=pk.dataset.onChange||'';
   var valInp=pk.querySelector('.party-val');
   var trig=pk.querySelector('.party-trigger');
   var trigTxt=pk.querySelector('.party-trigger-txt');
   var menu=pk.querySelector('.party-menu');
   var searchInp=pk.querySelector('.party-search');
   var listBox=pk.querySelector('.party-list');
   var items=[];
   try{items=JSON.parse(pk.dataset.items||'[]');}catch(e){items=[];}

   var addWrap=null;
   if(canAdd){
    addWrap=document.createElement('div');
    addWrap.className='party-add-wrap';
    menu.appendChild(addWrap);
   }

   function positionMenu(){
    var r=trig.getBoundingClientRect();
    var w=Math.max(r.width,260);
    var left=r.left;
    if(left+w>window.innerWidth-12)left=Math.max(12,window.innerWidth-w-12);
    if(left<12)left=12;
    menu.style.width=w+'px';
    menu.style.left=left+'px';
    var spaceBelow=window.innerHeight-r.bottom-12;
    if(spaceBelow>=220||spaceBelow>=r.top){
     menu.style.top=Math.min(window.innerHeight-180,r.bottom+6)+'px';
     menu.style.bottom='auto';
    }else{
     menu.style.top='auto';
     menu.style.bottom=Math.max(12,window.innerHeight-r.top+6)+'px';
    }
   }

   function renderAddToggle(){
    if(!addWrap)return;
    var addLbl=tr(kind==='client'?'إضافة عميل جديد':'إضافة مورد جديد');
    addWrap.innerHTML='<button type="button" class="btn blue sm party-quick-btn" style="width:100%">'+escHtml(addLbl)+'</button>';
    addWrap.querySelector('.party-quick-btn').addEventListener('click',function(ev){
     ev.stopPropagation();
     var phName=tr('الاسم *');
     var phPhone=tr('رقم التليفون');
     addWrap.innerHTML=
      '<div class="party-add-form">'
      +'<input type="text" class="qa-name" placeholder="'+escHtml(phName)+'" autocomplete="off">'
      +'<input type="text" class="qa-phone" placeholder="'+escHtml(phPhone)+'" autocomplete="off">'
      +'<div class="row" style="justify-content:flex-end;gap:6px">'
      +'<button type="button" class="btn gray sm qa-cancel">'+escHtml(tr('إلغاء'))+'</button>'
      +'<button type="button" class="btn sm qa-save">'+escHtml(tr('حفظ'))+'</button>'
      +'</div></div>';
     var nInp=addWrap.querySelector('.qa-name');
     var pInp=addWrap.querySelector('.qa-phone');
     nInp.focus();
     addWrap.querySelector('.qa-cancel').addEventListener('click',function(e2){e2.stopPropagation();renderAddToggle();});
     addWrap.querySelector('.qa-save').addEventListener('click',function(e2){
      e2.stopPropagation();
      var nm=nInp.value.trim();
      if(!nm){showToast(tr('الاسم مطلوب'),'err');nInp.focus();return;}
      fetch('/api/parties',{
       method:'POST',
       headers:{'Content-Type':'application/json'},
       body:JSON.stringify({kind:kind,name:nm,phone:pInp.value.trim()})
      }).then(function(r){return r.json().then(function(d){return {ok:r.ok,d:d};});}).then(function(res){
       if(!res.ok||!res.d||!res.d.ok){
        showToast((res.d&&res.d.error)||'غير مسموح','err');return;
       }
       var it=res.d.party;
       items.unshift(it);
       selectItem(it);
       renderAddToggle();
       showToast('تم الحفظ','ok');
      }).catch(function(){showToast('تعذر الاتصال بالخادم','err');});
     });
    });
   }
   if(canAdd)renderAddToggle();

   function selectItem(it){
    valInp.value=it?String(it.id):'';
    valInp.dataset.type=(it&&it.type)?it.type:'retail';
    if(it){
     trigTxt.textContent=it.name;
     trig.classList.add('has-val');
    }else{
     trigTxt.textContent=tr(ph);
     trig.classList.remove('has-val');
    }
    closeAll(null);
    valInp.dispatchEvent(new Event('change',{bubbles:true}));
    if(onChange && typeof window[onChange]==='function'){
     try{window[onChange](it,valInp);}catch(ex){}
    }
   }

   function renderList(filterQ){
    var q=(filterQ||'').trim().toLowerCase();
    var filtered=q?items.filter(function(it){
     return (it.name&&it.name.toLowerCase().indexOf(q)>-1)||(it.phone&&it.phone.toLowerCase().indexOf(q)>-1)||(it.company&&it.company.toLowerCase().indexOf(q)>-1);
    }):items;
    listBox.innerHTML='';
    if(!items.length){
     var empty=document.createElement('div');
     empty.className='party-empty';
     empty.textContent=tr(kind==='client'?'لا يوجد عملاء مسجلون بعد':'لا يوجد موردون مسجلون بعد');
     listBox.appendChild(empty);
     return;
    }
    if(!filtered.length){
     var none=document.createElement('div');
     none.className='party-empty';
     none.textContent=tr('لا توجد نتائج مطابقة');
     listBox.appendChild(none);
     return;
    }
    filtered.forEach(function(it){
     var btn=document.createElement('button');
     btn.type='button';
     btn.className='party-item'+(String(it.id)===String(valInp.value)?' sel':'');
     btn.setAttribute('role','option');
     var main=document.createElement('span');
     main.textContent=it.name;
     btn.appendChild(main);
     var subTxt=it.phone||it.company||(it.type==='wholesale'?tr('جملة'):'');
     if(subTxt){
      var sm=document.createElement('small');
      sm.textContent=subTxt;
      btn.appendChild(sm);
     }
     btn.addEventListener('click',function(ev){
      ev.stopPropagation();
      selectItem(it);
     });
     listBox.appendChild(btn);
    });
   }

   function refreshFromServer(q){
    fetch('/api/parties?kind='+encodeURIComponent(kind)+(q?'&q='+encodeURIComponent(q):''))
     .then(function(r){return r.ok?r.json():null;})
     .then(function(d){
      if(d&&Array.isArray(d.items)){
       if(!q){items=d.items;}
       else{
        var seen={};items.forEach(function(x){seen[x.id]=true;});
        d.items.forEach(function(x){if(!seen[x.id])items.push(x);});
       }
       renderList(searchInp.value);
      }
     }).catch(function(){});
   }

   function openMenu(){
    closeAll(pk);
    pk.classList.add('open');
    trig.setAttribute('aria-expanded','true');
    positionMenu();
    menu.classList.add('open');
    renderList(searchInp.value);
    refreshFromServer('');
    setTimeout(function(){searchInp.focus();},20);
   }

   trig.addEventListener('click',function(ev){
    ev.stopPropagation();
    if(menu.classList.contains('open'))closeAll(null);
    else openMenu();
   });
   menu.addEventListener('click',function(ev){ev.stopPropagation();});
   searchInp.addEventListener('input',function(){
    renderList(searchInp.value);
   });
   searchInp.addEventListener('keydown',function(ev){
    if(ev.key==='Escape'){closeAll(null);trig.focus();}
   });

   var form=pk.closest('form');
   if(form && !form.dataset.partyBound){
    form.dataset.partyBound='1';
    form.addEventListener('submit',function(ev){
     var reqPickers=form.querySelectorAll('.party-picker[data-required="1"]');
     for(var i=0;i<reqPickers.length;i++){
      var hv=reqPickers[i].querySelector('.party-val');
      if(!hv||!hv.value){
       ev.preventDefault();
       var k=reqPickers[i].dataset.kind||'client';
       showToast(k==='client'?'يرجى اختيار العميل أولاً':'يرجى اختيار المورد أولاً','err');
       reqPickers[i].querySelector('.party-trigger').click();
       return;
      }
     }
    });
   }
  });
  document.addEventListener('click',function(e){
   if(!e.target.closest('.party-picker'))closeAll(null);
  });
  window.addEventListener('resize',function(){closeAll(null);});
 }

 /* Shared Bulk Selection & Bulk Delete Controller */
 function initBulkSelect(){
  document.querySelectorAll('.bulk-toolbar').forEach(function(tb){
   var grp=tb.dataset.bulkGroup||'main';
   var chks=function(){return Array.from(document.querySelectorAll('.bulk-chk[data-bulk-group="'+grp+'"]'));};
   var allChk=document.querySelector('.bulk-all[data-bulk-group="'+grp+'"]');
   var cntEl=tb.querySelector('.bulk-cnt');
   var form=tb.querySelector('.bulk-form');
   var hidBox=tb.querySelector('.bulk-hidden-ids');
   var delBtn=tb.querySelector('.bulk-del-btn');
   function sync(){
    var selected=chks().filter(function(c){return c.checked;});
    if(cntEl)cntEl.textContent=selected.length;
    tb.style.display=selected.length>0?'flex':'none';
    if(allChk){
     var all=chks();
     allChk.checked=all.length>0 && selected.length===all.length;
    }
   }
   document.addEventListener('change',function(e){
    var t=e.target;
    if(t===allChk){
     chks().forEach(function(c){c.checked=allChk.checked;});
     sync();
    }else if(t && t.classList && t.classList.contains('bulk-chk') && (t.dataset.bulkGroup||'main')===grp){
     sync();
    }
   });
   if(delBtn && form && hidBox){
    delBtn.addEventListener('click',function(){
     var selected=chks().filter(function(c){return c.checked;});
     if(!selected.length)return;
     window.fridayConfirm('هل أنت متأكد من حذف السجلات المحددة؟',function(){
      hidBox.innerHTML='';
      selected.forEach(function(c){
       var inp=document.createElement('input');
       inp.type='hidden';inp.name='ids';inp.value=c.value;
       hidBox.appendChild(inp);
      });
      form.submit();
     },{
      name:selected.length+' عنصر محدد',
      type:tb.dataset.bulkType||'سجلات',
      effect:tb.dataset.bulkEffect||'',
      undoable:tb.dataset.bulkUndoable||''
     });
    });
   }
  });
 }

 /* DOM Ready Initialization */
 document.addEventListener('DOMContentLoaded',function(){
  if(navigator.hardwareConcurrency && navigator.hardwareConcurrency<=2){
   document.documentElement.classList.add('low-perf');
  }
  var l=curLang();
  var lb=document.getElementById('langbtn');
  if(lb)lb.textContent=l==='ar'?'English':'عربي';
  var t='dark';try{t=localStorage.getItem('theme')||'dark';}catch(e){}
  window.applyThemeBtn(t);
  var listRoots=['/invoices','/activity','/products','/clients','/suppliers','/payments','/debts','/notifications/history'];
  if(listRoots.indexOf(location.pathname)>-1){
   try{sessionStorage.setItem('last_list:'+location.pathname,location.pathname+location.search);}catch(e){}
  }
  translateRoot(document.body);
  document.querySelectorAll('.prof-modal-backdrop,.fmodal-back').forEach(function(m){
   if(m.parentElement!==document.body)document.body.appendChild(m);
  });
  var psn=document.getElementById('prodSubnavBar');
  if(psn){
   var psOpen='1';try{psOpen=localStorage.getItem('prod_subnav_open')||'1';}catch(e){}
   psn.classList.toggle('collapsed',psOpen==='0');
   var psBtn=psn.querySelector('.prod-subnav-toggle');
   if(psBtn)psBtn.setAttribute('aria-expanded',psOpen==='0'?'false':'true');
  }
  initNavGroups();
  injectFormCsrf(document);
  document.addEventListener('submit',function(){injectFormCsrf(document);},true);
  enhanceTables();
  enhanceConfirmForms();
  initBulkSelect();
  initPartyPickers();
  initRealtime();
  if(location.hash==='#notif')window.toggleNotif();

  /* Chart Hover Tooltip */
  var tip=document.getElementById('charttip');
  if(tip){
   document.addEventListener('mouseover',function(e){
    var b=e.target&&e.target.closest&&e.target.closest('[data-tip]');
    if(!b||b.closest('#side'))return;
    tip.textContent=b.getAttribute('data-tip');
    tip.classList.add('show');
   });
   document.addEventListener('mousemove',function(e){
    if(!tip.classList.contains('show'))return;
    tip.style.left=e.clientX+'px';tip.style.top=e.clientY+'px';
   },{passive:true});
   document.addEventListener('mouseout',function(e){
    var b=e.target&&e.target.closest&&e.target.closest('[data-tip]');
    if(b&&!b.closest('#side'))tip.classList.remove('show');
   });
  }

  /* Collapsed Sidebar Hover Tooltip */
  var st=document.getElementById('sidetip');
  if(st){
   document.querySelectorAll('#side a[data-tip]').forEach(function(a){
    a.addEventListener('mouseenter',function(){
     if(!document.documentElement.classList.contains('side-col')||window.innerWidth<=860)return;
     var r=a.getBoundingClientRect();
     st.textContent=a.getAttribute('data-tip');
     st.style.top=(r.top+r.height/2)+'px';
     if(document.documentElement.dir==='ltr'){
      st.style.left=(r.right+10)+'px';st.style.right='auto';
     }else{
      st.style.right=(window.innerWidth-r.left+10)+'px';st.style.left='auto';
     }
     st.classList.add('show');
    });
    a.addEventListener('mouseleave',function(){st.classList.remove('show');});
   });
  }

  /* Lightweight Page Navigation Progress Bar */
  var bar=document.getElementById('navprogress');
  if(bar){
   document.addEventListener('click',function(e){
    var a=e.target&&e.target.closest&&e.target.closest('a[href]');
    if(!a||a.target==='_blank'||a.hasAttribute('download'))return;
    var href=a.getAttribute('href')||'';
    if(!href||href[0]==='#'||href.indexOf('javascript:')===0||href.indexOf('http')===0)return;
    bar.classList.add('active');bar.style.width='68%';
   });
  }
 });

 if('serviceWorker' in navigator){navigator.serviceWorker.register('/sw.js').catch(function(){});}
})();

/* Invoice Line Item Helpers */
function addItem(){
 var c=document.getElementById('items');if(!c)return;
 var r=c.querySelector('.items-row');var n=r.cloneNode(true);
 n.querySelectorAll('input').forEach(function(i){if(i.type!=='hidden')i.value='';else if(!i.classList.contains('iexp'))i.value='';});
 n.querySelectorAll('input.ifactor').forEach(function(i){i.value='1';});
 n.querySelectorAll('select').forEach(function(s){s.selectedIndex=0;});
 var us=n.querySelector('.iunit');if(us){us.innerHTML='<option value="">الوحدة</option>';}
 c.appendChild(n);
 if(window.recalcInvoiceForm)window.recalcInvoiceForm();
}
function delItem(b){
 var c=document.getElementById('items');
 if(c&&c.children.length>1){b.closest('.items-row').remove();if(window.recalcInvoiceForm)window.recalcInvoiceForm();}
}
function priceFor(sel){
 var o=sel.options[sel.selectedIndex];var row=sel.closest('.items-row');
 var us=row.querySelector('.iunit');
 if(us&&o&&o.dataset){
  var h='<option value="'+(o.dataset.u||'')+'">'+(o.dataset.u||'الوحدة')+'</option>';
  if(o.dataset.u2){h+='<option value="'+o.dataset.u2+'">'+o.dataset.u2+'</option>';}
  us.innerHTML=h;
 }
 setRowPrice(row);
}
function setRowPrice(row){
 var sel=row.querySelector('.iprod');if(!sel||!sel.value)return;
 var o=sel.options[sel.selectedIndex];var us=row.querySelector('.iunit');var f=row.querySelector('.ifactor');
 var useU2=us&&us.selectedIndex===1&&o.dataset.u2;
 if(f)f.value=useU2?(o.dataset.f2||'1'):'1';
 var t=document.getElementById('party_type');var isW=t&&t.value==='wholesale';
 var p=isW?(useU2?(o.dataset.p2w||o.dataset.p2||o.dataset.pw):o.dataset.pw):(useU2?(o.dataset.p2||o.dataset.pr):o.dataset.pr);
 var prEl=row.querySelector('.iprice');if(prEl)prEl.value=p||'';
 if(window.recalcInvoiceForm)window.recalcInvoiceForm();
}
