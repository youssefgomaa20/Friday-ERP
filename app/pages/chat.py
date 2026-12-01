# -*- coding: utf-8 -*-
"""صفحة محادثات الفريق الداخلية المتقدمة: فردية وجماعية وتعميمات، تعديل وحذف، تثبيت، رد، صور شخصية"""
from ui import layout, icon
from db import can

def chat_page(con, user, active_conv_id=None):
    can_group = can(user, "chat_groups")
    can_announce = can(user, "chat_announce")
    uid = user["id"]
    init_cid = int(active_conv_id) if active_conv_id and str(active_conv_id).isdigit() else 0

    group_btn = f'<button type="button" class="btn purple sm" onclick="openGroupModal()">{icon("users", 14)} <span>مجموعة جديدة</span></button>' if can_group else ""
    ann_btn = f'<button type="button" class="btn orange sm" onclick="openAnnModal()">{icon("bell", 14)} <span>تعميم</span></button>' if can_announce else ""

    body = f"""
<div class="chat-shell" id="chatshell">
  <div class="chat-side">
    <div class="chat-side-head">
      <div class="row" style="justify-content:space-between;gap:6px">
        <button type="button" class="btn blue sm" onclick="openDmModal()">{icon("userplus", 14)} <span>محادثة جديدة</span></button>
        {group_btn}
        {ann_btn}
      </div>
      <div class="chat-rt-bar" id="chatrtbar">
        <span class="rt-dot connecting" id="rtdot"></span>
        <span id="rtlabel" style="font-size:11.5px;flex:1">جاري الاتصال...</span>
        <button type="button" class="btn gray sm" id="rtreconn" onclick="if(window.__reconnectSSE)window.__reconnectSSE();" style="display:none;padding:2px 8px;font-size:11px">تحديث</button>
      </div>
      <input class="inp" id="chatsearch" placeholder="ابحث في المحادثات..." oninput="renderConvList()">
    </div>
    <div class="chat-list" id="chatlist"><div class="nskel"><span></span><span></span></div><div class="nskel"><span></span><span></span></div></div>
  </div>

  <div class="chat-main">
    <div class="chat-head" id="chathead" style="display:none">
      <div class="row" style="gap:10px;min-width:0">
        <button type="button" class="iconbtn sq back-btn chat-back-btn" onclick="backToList()" title="رجوع" aria-label="Back">{icon("back", 16)}</button>
        <div class="conv-av" id="chathead_av">?</div>
        <div style="min-width:0">
          <div style="font-weight:700;font-size:15px" id="chathead_name">—</div>
          <div class="mut" style="font-size:12px" id="chathead_sub">—</div>
        </div>
      </div>
      <div class="row" id="chathead_extra" style="gap:6px;flex-wrap:wrap">
        <input class="inp" id="msgsearch" placeholder="بحث في الرسائل..." oninput="filterVisibleMsgs()" style="max-width:165px;padding:6px 10px;font-size:12.5px">
        <button type="button" class="btn gray sm" id="pinconvbtn" onclick="togglePinConv()" title="تثبيت المحادثة">📌</button>
        <button type="button" class="btn gray sm" id="membersbtn" onclick="openMembersModal()" style="display:none" title="إدارة الأعضاء">{icon("users", 14)}</button>
        <button type="button" class="btn gray sm" id="selmodebtn" onclick="toggleSelectMode()" title="تحديد رسائل">{icon("check2", 14)} <span id="selmodelbl">تحديد</span></button>
        <button type="button" class="btn red sm" id="delconvbtn" onclick="openDeleteConvModal()" title="حذف المحادثة">{icon("trash", 14)}</button>
      </div>
    </div>

    <div class="chat-pinned-bar" id="pinnedbar" style="display:none"></div>

    <div class="chat-bulk-bar" id="bulkbar" style="display:none">
      <span id="bulkcnt" style="font-weight:700;font-size:13px">0 محدد</span>
      <div class="row" style="gap:6px">
        <button type="button" class="btn gray sm" onclick="bulkDeleteMsgs('me')">حذف لدي</button>
        <button type="button" class="btn red sm" onclick="bulkDeleteMsgs('everyone')">حذف للجميع</button>
        <button type="button" class="btn gray sm" onclick="toggleSelectMode(false)">إلغاء</button>
      </div>
    </div>

    <div class="chat-msgs" id="chatmsgs">
      <div class="emptystate" style="margin:auto;border:none">
        {icon("chat", 42)}
        <div style="font-weight:700">اختر محادثة أو ابدأ محادثة جديدة</div>
      </div>
    </div>

    <div class="chat-compose" id="chatcompose" style="display:none">
      <div class="chat-preview" id="replybar">
        <div style="min-width:0;flex:1">
          <div style="font-size:11.5px;font-weight:700;color:var(--acc2)" id="replybar_who"></div>
          <div class="mut" style="font-size:12px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis" id="replybar_txt"></div>
        </div>
        <button type="button" class="btn gray sm" onclick="cancelReply()">×</button>
      </div>

      <div class="chat-preview" id="editbar">
        <div style="min-width:0;flex:1">
          <div style="font-size:11.5px;font-weight:700;color:var(--warn)">تعديل الرسالة</div>
          <div class="mut" style="font-size:12px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis" id="editbar_old"></div>
        </div>
        <button type="button" class="btn gray sm" onclick="cancelEditMsg()">×</button>
      </div>

      <div class="chat-preview" id="uploadprog" style="flex-direction:column;align-items:stretch;gap:6px">
        <div class="row" style="justify-content:space-between;font-size:12px">
          <b id="uploadprog_lbl">جارٍ الرفع...</b>
          <span id="uploadprog_pct">0%</span>
        </div>
        <div class="prog-track" style="margin-top:0;height:7px"><div class="prog-fill" id="uploadprog_bar" style="width:0%;background:linear-gradient(90deg,var(--acc),var(--acc2))"></div></div>
      </div>

      <div class="chat-preview" id="imgpreview">
        <div class="row" style="gap:10px">
          <img id="imgpreview_el" src="" alt="" style="width:54px;height:54px;border-radius:10px;object-fit:cover;border:1px solid var(--line)">
          <div><div style="font-size:13px;font-weight:700">معاينة الصورة قبل الإرسال</div><div class="mut" style="font-size:11.5px" id="imgpreview_name"></div></div>
        </div>
        <div class="row"><button type="button" class="btn sm" id="sendimgbtn" onclick="sendPendingImage()">{icon("send", 14)} <span>إرسال الصورة</span></button><button type="button" class="btn gray sm" onclick="cancelPendingImage()">×</button></div>
      </div>

      <div class="chat-preview" id="filepreview">
        <div class="row" style="gap:10px;min-width:0">
          <span class="file-badge" id="filepreview_ext">FILE</span>
          <div style="min-width:0">
            <div style="font-size:13px;font-weight:700">معاينة الملف قبل الإرسال</div>
            <div class="mut" style="font-size:11.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:260px" id="filepreview_name"></div>
          </div>
        </div>
        <div class="row"><button type="button" class="btn sm" id="sendfilebtn" onclick="sendPendingFile()">{icon("send", 14)} <span>إرسال الملف</span></button><button type="button" class="btn gray sm" onclick="cancelPendingFile()">×</button></div>
      </div>

      <div class="chat-preview" id="recbar">
        <div class="row" style="gap:8px"><span class="rec-dot"></span><b style="font-size:13px">جاري التسجيل...</b><span class="mut" id="rectime">00:00</span></div>
        <div class="row"><button type="button" class="btn red sm" onclick="stopRecording()">{icon("pause", 13)} <span>إيقاف</span></button><button type="button" class="btn gray sm" onclick="cancelRecording()">×</button></div>
      </div>

      <div class="chat-preview" id="voicepreview">
        <div class="row" style="gap:10px;flex:1;min-width:0">
          <span style="font-size:12.5px;font-weight:700;white-space:nowrap">معاينة التسجيل قبل الإرسال</span>
          <audio id="voicepreview_el" controls style="height:34px;max-width:240px"></audio>
          <span class="mut" id="voicepreview_dur" style="font-size:12px"></span>
        </div>
        <div class="row"><button type="button" class="btn sm" id="sendvoicebtn" onclick="sendPendingVoice()">{icon("send", 14)} <span>إرسال الصوت</span></button><button type="button" class="btn gray sm" onclick="cancelPendingVoice()">×</button></div>
      </div>

      <div class="chat-bar">
        <label class="iconbtn sq" title="إرفاق صورة" style="cursor:pointer;flex-shrink:0">{icon("image", 17)}<input type="file" id="chatimginput" accept="image/png,image/jpeg,image/webp,image/gif" style="display:none" onchange="pickChatImage(this)"></label>
        <label class="iconbtn sq" title="إرفاق ملف أو مستند" style="cursor:pointer;flex-shrink:0">{icon("paperclip", 17)}<input type="file" id="chatfileinput" accept=".pdf,.doc,.docx,.xls,.xlsx,.txt,.csv,.zip,image/*,audio/*" style="display:none" onchange="pickChatFile(this)"></label>
        <button type="button" class="iconbtn sq" id="recbtn" onclick="startRecording()" title="تسجيل صوتي" style="flex-shrink:0">{icon("mic", 17)}</button>
        <textarea id="chatinput" rows="1" placeholder="اكتب رسالتك هنا..." dir="auto"></textarea>
        <button type="button" class="btn sm" id="sendtxtbtn" onclick="sendTextMsg()" style="height:42px;padding:0 16px;flex-shrink:0">{icon("send", 15)} <span id="sendtxtlbl">إرسال</span></button>
      </div>
    </div>
  </div>
</div>

<!-- New Direct Chat Modal -->
<div class="fmodal-back" id="dmmodal" onclick="if(event.target===this)closeModal('dmmodal')"><div class="fmodal">
  <div class="fmodal-head"><h3>{icon("userplus", 18)} <span>محادثة جديدة</span></h3><button type="button" class="msg-x" onclick="closeModal('dmmodal')">×</button></div>
  <div id="dmuserlist" style="display:flex;flex-direction:column;gap:8px;max-height:55vh;overflow-y:auto"></div>
</div></div>

<!-- New Group Modal -->
<div class="fmodal-back" id="grpmodal" onclick="if(event.target===this)closeModal('grpmodal')"><div class="fmodal">
  <div class="fmodal-head"><h3>{icon("users", 18)} <span>إنشاء مجموعة</span></h3><button type="button" class="msg-x" onclick="closeModal('grpmodal')">×</button></div>
  <div class="field"><label>اسم المجموعة *</label><input id="grptitle" placeholder="..."></div>
  <div class="field"><label>القسم (اختياري)</label><input id="grpdept" placeholder="مثال: المبيعات / المخازن"></div>
  <div class="field"><label>الأعضاء</label><div id="grpmembers" class="row" style="flex-wrap:wrap;gap:8px;max-height:40vh;overflow-y:auto"></div></div>
  <div class="fmodal-foot"><button type="button" class="btn gray sm" onclick="closeModal('grpmodal')">إلغاء</button><button type="button" class="btn sm" onclick="createGroup()">إنشاء</button></div>
</div></div>

<!-- Announcement Modal -->
<div class="fmodal-back" id="annmodal" onclick="if(event.target===this)closeModal('annmodal')"><div class="fmodal">
  <div class="fmodal-head"><h3>{icon("bell", 18)} <span>إنشاء قناة تعميم عام</span></h3><button type="button" class="msg-x" onclick="closeModal('annmodal')">×</button></div>
  <div class="field"><label>عنوان التعميم *</label><input id="anntitle" placeholder="إعلانات الإدارة"></div>
  <div class="fmodal-foot"><button type="button" class="btn gray sm" onclick="closeModal('annmodal')">إلغاء</button><button type="button" class="btn sm" onclick="createAnnouncement()">إنشاء</button></div>
</div></div>

<!-- Group Members Modal -->
<div class="fmodal-back" id="membersmodal" onclick="if(event.target===this)closeModal('membersmodal')"><div class="fmodal">
  <div class="fmodal-head"><h3>{icon("users", 18)} <span>أعضاء المجموعة</span></h3><button type="button" class="msg-x" onclick="closeModal('membersmodal')">×</button></div>
  <div id="memberslist" style="display:flex;flex-direction:column;gap:8px;max-height:55vh;overflow-y:auto"></div>
</div></div>

<!-- Delete Scope Modal -->
<div class="fmodal-back" id="delmodal" onclick="if(event.target===this)closeModal('delmodal')"><div class="fmodal">
  <div class="fmodal-head"><h3>{icon("trash", 18)} <span id="delmodal_title">حذف</span></h3><button type="button" class="msg-x" onclick="closeModal('delmodal')">×</button></div>
  <p id="delmodal_desc" class="mut" style="margin-bottom:12px;font-size:13.5px"></p>
  <div class="field"><label>سبب الحذف (اختياري)</label><input id="delmodal_reason" placeholder="..."></div>
  <div class="fmodal-foot">
    <button type="button" class="btn gray sm" onclick="closeModal('delmodal')">إلغاء</button>
    <button type="button" class="btn blue sm" id="delbtn_me">حذف لدي فقط</button>
    <button type="button" class="btn red sm" id="delbtn_all">حذف للجميع</button>
  </div>
</div></div>

<!-- Edit History Modal -->
<div class="fmodal-back" id="edithistmodal" onclick="if(event.target===this)closeModal('edithistmodal')"><div class="fmodal">
  <div class="fmodal-head"><h3>{icon("history", 18)} <span>سجل التعديلات</span></h3><button type="button" class="msg-x" onclick="closeModal('edithistmodal')">×</button></div>
  <div id="edithist_body" style="display:flex;flex-direction:column;gap:8px;max-height:55vh;overflow-y:auto"></div>
</div></div>

<!-- Image Lightbox Modal -->
<div class="fmodal-back" id="imglightbox" onclick="if(event.target===this)closeModal('imglightbox')"><div class="fmodal fmodal-lg" style="text-align:center">
  <div class="fmodal-head"><h3>{icon("image", 18)} <span>معاينة</span></h3><div class="row" style="gap:6px"><a class="btn blue sm" id="lightboxdl" href="" download>{icon("download", 14)} <span>تحميل الملف</span></a><button type="button" class="msg-x" onclick="closeModal('imglightbox')">×</button></div></div>
  <img id="lightboximg" src="" alt="" style="max-width:100%;max-height:70vh;border-radius:12px">
</div></div>

<script>
(function(){{
 var MY_UID = {uid};
 var ME_META = {{can_moderate:false, can_announce:false, can_groups:false}};
 var CONVS = [];
 var USERS = [];
 var ACTIVE_CID = {init_cid};
 var FIRST_MSG_ID = 0;
 var LAST_MSG_ID = 0;
 var HAS_MORE = false;
 var MSG_IDS = {{}};
 var MSGS_MAP = {{}};
 var msgFetchGen = 0;
 var msgAbortCtrl = null;
 var fetchingCid = 0;
 var pendingFetch = false;
 var pendingScrollEnd = false;
 var pendingSync = false;
 var isSending = false;
 var bootstrapBusy = false;
 var needReloadBootstrap = false;
 var selectMode = false;
 var SELECTED_IDS = {{}};
 var REPLY_TO = null;
 var EDITING_MSG = null;
 var pendingImg = null, pendingImgUrl = '';
 var pendingFile = null;
 var pendingVoice = null, pendingVoiceUrl = '';
 var mediaRec = null, recChunks = [], recTimer = null, recSecs = 0, recStream = null, recMime = '';

 function escH(s){{var d=document.createElement('div');d.textContent=(s==null?'':String(s));return d.innerHTML;}}
 function tr(s){{return window.tr?window.tr(s):s;}}
 function fmtDur(sec){{
  sec=Math.max(0,Math.round(sec||0));
  var m=Math.floor(sec/60),s=sec%60;
  return (m<10?'0':'')+m+':'+(s<10?'0':'')+s;
 }}
 function fmtSize(bytes){{
  bytes=Number(bytes||0);
  if(bytes<1024)return bytes+' B';
  if(bytes<1024*1024)return (bytes/1024).toFixed(1).replace(/\\.0$/,'')+' KB';
  return (bytes/(1024*1024)).toFixed(2).replace(/\\.00$/,'')+' MB';
 }}
 function mkClientId(){{
  return 'c_'+Date.now()+'_'+Math.random().toString(36).slice(2,9);
 }}
 function avHtml(avUrl, name, dotHtml){{
  var img='<img src="'+escH(avUrl)+'" alt="'+escH((name||'?').slice(0,1))+'" loading="lazy">';
  return img+(dotHtml||'');
 }}

 window.closeModal=function(id){{var el=document.getElementById(id);if(el)el.classList.remove('open');}};
 window.backToList=function(){{document.getElementById('chatshell').classList.remove('in-thread');}};

 function updateRtUI(st){{
  var dot=document.getElementById('rtdot');
  var lbl=document.getElementById('rtlabel');
  var btn=document.getElementById('rtreconn');
  if(!dot||!lbl)return;
  dot.className='rt-dot '+(st||'connecting');
  if(st==='connected'){{lbl.textContent=tr('اتصال مباشر');if(btn)btn.style.display='none';}}
  else if(st==='reconnecting'){{lbl.textContent=tr('جاري إعادة الاتصال...');if(btn)btn.style.display='inline-flex';}}
  else if(st==='disconnected'){{lbl.textContent=tr('غير متصل بالخادم');if(btn)btn.style.display='inline-flex';}}
  else{{lbl.textContent=tr('جاري الاتصال...');if(btn)btn.style.display='none';}}
 }}
 window.addEventListener('friday:rt-status',function(e){{updateRtUI(e.detail&&e.detail.status);}});
 updateRtUI(window.__rtStatus||'connecting');

 function updateActiveHeader(){{
  if(!ACTIVE_CID)return;
  var c=CONVS.find(function(x){{return x.id===ACTIVE_CID;}});
  if(!c)return;
  document.getElementById('chathead').style.display='flex';
  document.getElementById('chatcompose').style.display='flex';
  var avEl=document.getElementById('chathead_av');
  var dot=c.kind==='direct'?'<span class="dot'+(c.online?' on':'')+'"></span>':'';
  if(c.avatar_url){{avEl.innerHTML=avHtml(c.avatar_url,c.title,dot);}}
  else{{avEl.innerHTML=escH((c.title||'?').slice(0,1).toUpperCase())+dot;}}
  document.getElementById('chathead_name').textContent=(c.pinned?'📌 ':'')+c.title;
  var sub=c.kind==='direct'?(c.online?tr('متصل الآن'):tr('غير متصل')):(c.members_count+' '+tr('الأعضاء')+(c.department?' · '+c.department:''));
  document.getElementById('chathead_sub').textContent=sub;
  var mb=document.getElementById('membersbtn');
  if(mb)mb.style.display=(c.kind==='group' && c.can_manage)?'inline-flex':'none';
  var pb=document.getElementById('pinconvbtn');
  if(pb)pb.style.opacity=c.pinned?'1':'0.65';
 }}

 function loadBootstrap(openFirst){{
  if(bootstrapBusy){{needReloadBootstrap=true;return;}}
  bootstrapBusy=true;
  needReloadBootstrap=false;
  fetch('/api/chat/bootstrap').then(function(r){{
   if(r.status===401){{location.href='/login';return null;}}
   return r.json();
  }}).then(function(d){{
   bootstrapBusy=false;
   if(!d||!d.ok){{
    if(!CONVS.length && !USERS.length){{
     var lst=document.getElementById('chatlist');
     if(lst)lst.innerHTML='<div class="nempty"><div>'+escH(tr('تعذر تحميل المحادثات'))+'</div><button type="button" class="btn gray sm" style="margin-top:8px" onclick="window.__retryChatLoad()">'+escH(tr('إعادة المحاولة'))+'</button></div>';
    }}
    if(needReloadBootstrap){{needReloadBootstrap=false;loadBootstrap(false);}}
    return;
   }}
   if(d.me)ME_META=d.me;
   CONVS=d.conversations||[];
   USERS=d.users||[];
   renderConvList();
   if(ACTIVE_CID){{
    var found=CONVS.find(function(c){{return c.id===ACTIVE_CID;}});
    if(found){{
     updateActiveHeader();
     if(LAST_MSG_ID===0){{fetchMessages(true);}}
    }}else{{
     ACTIVE_CID=0;
     document.getElementById('chathead').style.display='none';
     document.getElementById('chatcompose').style.display='none';
     document.getElementById('chatmsgs').innerHTML='<div class="emptystate" style="margin:auto;border:none"><div>'+escH(tr('اختر محادثة أو ابدأ محادثة جديدة'))+'</div></div>';
    }}
   }}else if(openFirst && CONVS.length && window.innerWidth>860){{
    selectConv(CONVS[0].id,false);
   }}
   if(needReloadBootstrap){{needReloadBootstrap=false;loadBootstrap(false);}}
  }}).catch(function(){{
   bootstrapBusy=false;
   if(!CONVS.length && !USERS.length){{
    var lst=document.getElementById('chatlist');
    if(lst)lst.innerHTML='<div class="nempty"><div>'+escH(tr('تعذر تحميل المحادثات'))+'</div><button type="button" class="btn gray sm" style="margin-top:8px" onclick="window.__retryChatLoad()">'+escH(tr('إعادة المحاولة'))+'</button></div>';
   }}
   if(needReloadBootstrap){{needReloadBootstrap=false;loadBootstrap(false);}}
  }});
 }}
 window.__retryChatLoad=function(){{loadBootstrap(true);}};

 function formatPreview(c){{
  if(!c.preview)return '';
  if(c.last_msg_type==='image' && c.preview==='📷 صورة')return '📷 '+tr('صورة');
  if(c.last_msg_type==='voice')return '🎤 '+tr('رسالة صوتية');
  if(c.last_msg_type==='deleted')return '🗑 '+tr('تم حذف هذه الرسالة');
  return c.preview;
 }}

 window.startDmWith=function(uid){{
  var existing=CONVS.find(function(c){{return c.kind==='direct'&&c.other_user_id===uid;}});
  if(existing){{
   closeModal('dmmodal');
   selectConv(existing.id,false);
   return;
  }}
  var uObj=USERS.find(function(x){{return x.id===uid;}});
  fetch('/api/chat/conversations',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{kind:'direct',user_id:uid}})}})
   .then(function(r){{if(r.status===401){{location.href='/login';return null;}}return r.json();}})
   .then(function(d){{
    closeModal('dmmodal');
    if(!d)return;
    if(d.id){{
     if(!CONVS.some(function(c){{return c.id===d.id;}}) && uObj){{
      CONVS.unshift({{
       id:d.id,kind:'direct',title:uObj.display_name||uObj.username,online:!!uObj.online,
       other_user_id:uObj.id,other_role:uObj.role,avatar_url:uObj.avatar_url||'',
       members_count:2,preview:'',last_msg_type:'',updated_at:'',unread:0,pinned:false,can_manage:true
      }});
     }}
     selectConv(d.id,false);
     loadBootstrap(false);
    }}else if(d.error){{showToast(d.error,'err');}}
   }}).catch(function(){{closeModal('dmmodal');showToast('فشل الاتصال بالخادم','err');}});
 }};

 window.renderConvList=function(){{
  var q=(document.getElementById('chatsearch').value||'').trim().toLowerCase();
  var list=document.getElementById('chatlist');
  var rows=CONVS.filter(function(c){{return !q||(c.title||'').toLowerCase().indexOf(q)>-1||(c.preview||'').toLowerCase().indexOf(q)>-1;}});
  var dmUids={{}};
  CONVS.forEach(function(c){{if(c.kind==='direct'&&c.other_user_id)dmUids[c.other_user_id]=true;}});
  var team=USERS.filter(function(u){{
   if(u.id===MY_UID || dmUids[u.id])return false;
   if(!q)return true;
   return (u.display_name||'').toLowerCase().indexOf(q)>-1 || (u.username||'').toLowerCase().indexOf(q)>-1;
  }});
  if(!rows.length && !team.length){{
   list.innerHTML='<div class="nempty">'+escH(tr('لا توجد محادثات بعد'))+'</div>';
   return;
  }}
  var frag=document.createDocumentFragment();
  if(rows.length){{
   if(team.length){{
    var h1=document.createElement('div');h1.className='chat-sec-lbl';h1.textContent=tr('المحادثات');
    frag.appendChild(h1);
   }}
   rows.forEach(function(c){{
    var el=document.createElement('div');
    el.className='conv-item'+(c.id===ACTIVE_CID?' on':'');
    el.dataset.convId=String(c.id);
    if(c.other_user_id)el.dataset.userId=String(c.other_user_id);
    var dot=c.kind==='direct'?'<span class="dot'+(c.online?' on':'')+'"></span>':'';
    var avInner=c.avatar_url?avHtml(c.avatar_url,c.title,dot):(escH((c.title||'?').slice(0,1).toUpperCase())+dot);
    var un=c.unread?'<span class="conv-unread">'+c.unread+'</span>':'';
    var pin=c.pinned?'📌 ':'';
    var badge=c.is_announcement?'📢 ':'';
    el.innerHTML='<div class="conv-av">'+avInner+'</div>'
     +'<div class="conv-meta"><div class="conv-top"><span class="conv-name">'+pin+badge+escH(c.title)+'</span><span class="conv-time">'+escH((c.updated_at||'').slice(11,16))+'</span></div>'
     +'<div class="conv-prev">'+escH(formatPreview(c))+'</div></div>'+un;
    el.onclick=function(){{selectConv(c.id,false);}};
    frag.appendChild(el);
   }});
  }}
  if(team.length){{
   var h2=document.createElement('div');h2.className='chat-sec-lbl';h2.textContent=tr('فريق العمل');
   frag.appendChild(h2);
   team.forEach(function(u){{
    var el=document.createElement('div');
    el.className='conv-item conv-user';
    el.dataset.userId=String(u.id);
    el.dataset.username=u.username||'';
    var disp=u.display_name||u.username;
    var roleLbl=u.role==='admin'?tr('مدير'):tr('موظف');
    var sub=u.display_name && u.display_name!==u.username ? ('@'+u.username+' · '+roleLbl) : roleLbl;
    var dot='<span class="dot'+(u.online?' on':'')+'"></span>';
    var avInner=u.avatar_url?avHtml(u.avatar_url,disp,dot):(escH((disp||'?').slice(0,1).toUpperCase())+dot);
    el.innerHTML='<div class="conv-av">'+avInner+'</div>'
     +'<div class="conv-meta"><div class="conv-top"><span class="conv-name">'+escH(disp)+'</span><span class="conv-time">'+(u.online?escH(tr('متصل الآن')):escH(tr('غير متصل')))+'</span></div>'
     +'<div class="conv-prev">'+escH(sub)+'</div></div>';
    el.onclick=function(){{startDmWith(u.id);}};
    frag.appendChild(el);
   }});
  }}
  list.innerHTML='';
  list.appendChild(frag);
 }};

 function renderPinnedBar(pins){{
  var bar=document.getElementById('pinnedbar');
  if(!bar)return;
  if(!pins || !pins.length){{bar.style.display='none';bar.innerHTML='';return;}}
  var p=pins[0];
  bar.style.display='flex';
  bar.innerHTML='<span>📌 <b>'+escH(p.sender_name)+':</b> '+escH((p.body||'').slice(0,80))+'</span><button type="button" class="btn gray sm" id="jumpPinBtn">'+escH(tr('فتح'))+'</button>';
  var btn=document.getElementById('jumpPinBtn');
  if(btn)btn.onclick=function(){{jumpToMsg(p.id);}};
 }}

 function jumpToMsg(mid){{
  var el=document.querySelector('#chatmsgs .msg-row[data-msg-id="'+mid+'"]');
  if(el){{
   el.scrollIntoView({{behavior:'smooth',block:'center'}});
   el.classList.add('msg-flash');
   setTimeout(function(){{el.classList.remove('msg-flash');}},1400);
  }}
 }}

 function selectConv(cid,keepMobileList){{
  ACTIVE_CID=cid;FIRST_MSG_ID=0;LAST_MSG_ID=0;HAS_MORE=false;MSG_IDS={{}};MSGS_MAP={{}};
  SELECTED_IDS={{}};toggleSelectMode(false);cancelReply();cancelEditMsg();
  fetchingCid=0;pendingFetch=false;pendingScrollEnd=false;pendingSync=false;
  if(msgAbortCtrl){{try{{msgAbortCtrl.abort();}}catch(e){{}}msgAbortCtrl=null;}}
  try{{history.replaceState(null,'','/chat?c='+cid);}}catch(e){{}}
  if(!keepMobileList)document.getElementById('chatshell').classList.add('in-thread');
  var ms=document.getElementById('msgsearch');if(ms)ms.value='';
  updateActiveHeader();
  document.getElementById('chatmsgs').innerHTML='<div class="nskel"><span></span><span></span></div>';
  renderConvList();
  fetchMessages(true);
 }}

 function fetchMessages(scrollEnd, syncAll){{
  if(!ACTIVE_CID)return;
  if(fetchingCid===ACTIVE_CID){{
   pendingFetch=true;
   if(scrollEnd)pendingScrollEnd=true;
   if(syncAll)pendingSync=true;
   return;
  }}
  var reqCid=ACTIVE_CID;
  fetchingCid=reqCid;
  pendingFetch=false;pendingScrollEnd=false;pendingSync=false;
  var myGen=++msgFetchGen;
  if(msgAbortCtrl){{try{{msgAbortCtrl.abort();}}catch(e){{}}}}
  msgAbortCtrl=(window.AbortController)?new AbortController():null;
  var box=document.getElementById('chatmsgs');
  var nearBottom=box?(box.scrollHeight-box.scrollTop-box.clientHeight)<120:false;
  var opts=msgAbortCtrl?{{signal:msgAbortCtrl.signal}}:{{}};
  var qStr=syncAll?'sync=1':'after_id='+LAST_MSG_ID;
  fetch('/api/chat/conversations/'+reqCid+'/messages?'+qStr,opts)
   .then(function(r){{
    if(r.status===401){{location.href='/login';return null;}}
    return r.json();
   }})
   .then(function(d){{
    if(fetchingCid===reqCid)fetchingCid=0;
    if(reqCid!==ACTIVE_CID || myGen!==msgFetchGen){{
     if(pendingFetch && ACTIVE_CID){{var se=pendingScrollEnd,sy=pendingSync;pendingFetch=false;pendingScrollEnd=false;pendingSync=false;fetchMessages(se,sy);}}
     return;
    }}
    if(!d||!d.ok){{
     if(LAST_MSG_ID===0){{
      box.innerHTML='<div class="emptystate" style="margin:auto;border:none"><div>'+escH((d&&d.error)||tr('تعذر تحميل المحادثات'))+'</div><button type="button" class="btn gray sm" onclick="window.__retryConvMsgs()">'+escH(tr('إعادة المحاولة'))+'</button></div>';
     }}else if(d&&d.error){{showToast(d.error,'err');}}
     if(pendingFetch){{var se2=pendingScrollEnd,sy2=pendingSync;pendingFetch=false;pendingScrollEnd=false;pendingSync=false;fetchMessages(se2,sy2);}}
     return;
    }}
    renderPinnedBar(d.pinned_messages||[]);
    var wasInitial=(LAST_MSG_ID===0);
    if(wasInitial)box.innerHTML='';
    var msgs=d.messages||[];
    if(wasInitial){{
     HAS_MORE=!!d.has_more;
     if(HAS_MORE && msgs.length){{
      FIRST_MSG_ID=msgs[0].id;
      var lb=document.createElement('div');lb.id='loadmorewrap';lb.style.textAlign='center';lb.style.marginBottom='8px';
      lb.innerHTML='<button type="button" class="btn gray sm" onclick="loadOlderMsgs()">'+escH(tr('تحميل رسائل أقدم'))+'</button>';
      box.appendChild(lb);
     }}
    }}
    if(wasInitial && !msgs.length){{
     box.innerHTML='<div class="emptystate" style="margin:auto;border:none"><div>'+escH(tr('لا توجد رسائل بعد - ابدأ الحديث الآن'))+'</div></div>';
    }}
    if(syncAll){{
     var aliveIds={{}};
     msgs.forEach(function(m){{aliveIds[m.id]=true;}});
     Array.from(box.querySelectorAll('.msg-row[data-msg-id]')).forEach(function(el){{
      var mid=parseInt(el.dataset.msgId,10);
      if(mid>=FIRST_MSG_ID && !aliveIds[mid]){{el.remove();delete MSG_IDS[mid];delete MSGS_MAP[mid];}}
     }});
    }}
    var added=false;
    var frag=document.createDocumentFragment();
    msgs.forEach(function(m){{
     MSGS_MAP[m.id]=m;
     if(!FIRST_MSG_ID||m.id<FIRST_MSG_ID)FIRST_MSG_ID=m.id;
     LAST_MSG_ID=Math.max(LAST_MSG_ID,m.id);
     var existingEl=box.querySelector('.msg-row[data-msg-id="'+m.id+'"]');
     if(existingEl){{
      var newNode=renderMsgNode(m);
      existingEl.replaceWith(newNode);
      return;
     }}
     if(MSG_IDS[m.id])return;
     MSG_IDS[m.id]=true;
     added=true;
     var emptyEl=box.querySelector('.emptystate');if(emptyEl)emptyEl.remove();
     frag.appendChild(renderMsgNode(m));
    }});
    if(added)box.appendChild(frag);
    if(d.receipts){{
     Object.keys(d.receipts).forEach(function(mid){{
      var rEl=document.getElementById('rcp_'+mid);
      if(rEl){{
       if(d.receipts[mid]){{rEl.textContent='✓✓';rEl.style.color='var(--acc2)';rEl.title=tr('تمت القراءة');}}
       else if(d.delivered){{rEl.textContent='✓✓';rEl.style.color='var(--mut)';rEl.title=tr('تم التوصيل');}}
      }}
     }});
    }}
    if((scrollEnd||(added&&nearBottom)) && box.scrollHeight){{box.scrollTop=box.scrollHeight;}}
    var curConv=CONVS.find(function(x){{return x.id===reqCid;}});
    if((added && msgs.some(function(m){{return m.sender_id!==MY_UID;}})) || (LAST_MSG_ID>0 && (scrollEnd || (curConv && curConv.unread>0)))){{
     if(!document.hidden)markConvRead(reqCid);
    }}
    filterVisibleMsgs();
    if(pendingFetch){{var se3=pendingScrollEnd,sy3=pendingSync;pendingFetch=false;pendingScrollEnd=false;pendingSync=false;fetchMessages(se3,sy3);}}
   }}).catch(function(err){{
    if(fetchingCid===reqCid)fetchingCid=0;
    if(err&&err.name==='AbortError')return;
    if(reqCid===ACTIVE_CID && myGen===msgFetchGen && LAST_MSG_ID===0){{
     box.innerHTML='<div class="emptystate" style="margin:auto;border:none"><div>'+escH(tr('تعذر تحميل المحادثات'))+'</div><button type="button" class="btn gray sm" onclick="window.__retryConvMsgs()">'+escH(tr('إعادة المحاولة'))+'</button></div>';
    }}
    if(pendingFetch && reqCid===ACTIVE_CID){{var se4=pendingScrollEnd,sy4=pendingSync;pendingFetch=false;pendingScrollEnd=false;pendingSync=false;fetchMessages(se4,sy4);}}
   }});
 }}
 window.__retryConvMsgs=function(){{fetchMessages(true);}};

 window.loadOlderMsgs=function(){{
  if(!ACTIVE_CID||!FIRST_MSG_ID)return;
  fetch('/api/chat/conversations/'+ACTIVE_CID+'/messages?before_id='+FIRST_MSG_ID)
   .then(function(r){{return r.json();}})
   .then(function(d){{
    if(!d||!d.ok)return;
    var box=document.getElementById('chatmsgs');
    var wrap=document.getElementById('loadmorewrap');
    var prevH=box.scrollHeight;
    var msgs=d.messages||[];
    var frag=document.createDocumentFragment();
    msgs.forEach(function(m){{
     MSGS_MAP[m.id]=m;
     if(MSG_IDS[m.id])return;
     MSG_IDS[m.id]=true;
     if(!FIRST_MSG_ID||m.id<FIRST_MSG_ID)FIRST_MSG_ID=m.id;
     frag.appendChild(renderMsgNode(m));
    }});
    if(wrap){{
     box.insertBefore(frag,wrap.nextSibling);
     if(!d.has_more)wrap.remove();
    }}else{{
     box.insertBefore(frag,box.firstChild);
    }}
    box.scrollTop=box.scrollHeight-prevH;
   }});
 }};

 window.filterVisibleMsgs=function(){{
  var inp=document.getElementById('msgsearch');
  var q=(inp?inp.value:'').trim().toLowerCase();
  document.querySelectorAll('#chatmsgs .msg-row').forEach(function(row){{
   row.style.display=(!q||row.textContent.toLowerCase().indexOf(q)>-1)?'':'none';
  }});
 }};

 function renderMsgNode(m){{
  var me=(m.sender_id===MY_UID);
  var row=document.createElement('div');
  row.className='msg-row '+(me?'me':'them')+(m.pinned?' msg-pinned':'');
  row.dataset.msgId=String(m.id);
  row.dataset.senderId=String(m.sender_id);

  var chkHtml='<input type="checkbox" class="msg-sel-chk" '+(SELECTED_IDS[m.id]?'checked':'')+' style="display:'+(selectMode?'inline-block':'none')+'">';
  var avImg=m.sender_avatar?'<img class="msg-av" src="'+escH(m.sender_avatar)+'" alt="">':'';
  var headerLine='<div class="msg-meta-top">'+chkHtml+(!me?(avImg+'<span class="msg-sender">'+escH(m.sender_name)+'</span>'):avImg)+'</div>';

  var replyHtml='';
  if(m.reply_to && !m.deleted_for_all){{
   replyHtml='<div class="msg-reply-quote" data-jump-id="'+m.reply_to.id+'"><b>'+escH(m.reply_to.sender_name)+'</b>: '+escH((m.reply_to.body||m.reply_to.msg_type||'').slice(0,70))+'</div>';
  }}

  var bodyHtml='';
  if(m.deleted_for_all || m.msg_type==='deleted'){{
   bodyHtml='<div class="mut" style="font-style:italic">🗑 '+escH(tr('تم حذف هذه الرسالة'))+'</div>';
  }}else if(m.msg_type==='image' && m.attachment){{
   var mUrl='/api/chat/media/'+m.attachment.id;
   bodyHtml+='<img class="msg-img" src="'+mUrl+'" alt="'+escH(m.attachment.file_name)+'" loading="lazy">';
   if(m.body)bodyHtml+='<div style="margin-top:6px;white-space:pre-wrap" dir="auto">'+escH(m.body)+'</div>';
  }}else if(m.msg_type==='voice' && m.attachment){{
   var vid='vp_'+m.id;
   var durSec=Number(m.attachment.duration_sec||0);
   var playIc=(window.__ICONS&&window.__ICONS.play)?window.__ICONS.play:'▶';
   var repIc=(window.__ICONS&&window.__ICONS.refresh)?window.__ICONS.refresh:'↺';
   bodyHtml+='<div class="voice-player" dir="ltr">'
    +'<button type="button" class="voice-play" id="vbtn_'+m.id+'">'+playIc+'</button>'
    +'<div class="voice-bar"><i></i></div>'
    +'<span class="voice-dur" id="vdur_'+m.id+'" data-dur="'+durSec+'">'+fmtDur(durSec)+'</span>'
    +'<button type="button" class="voice-replay" title="'+escH(tr('إعادة تشغيل'))+'">'+repIc+'</button>'
    +'<audio id="'+vid+'" src="/api/chat/media/'+m.attachment.id+'" preload="metadata" data-fallback-dur="'+durSec+'" onplay="onVoicePlay(this)" onpause="onVoicePause(this)" ontimeupdate="syncVoiceUI(this)" onloadedmetadata="syncVoiceMeta(this)" onended="endVoiceUI(this)"></audio>'
    +'</div>';
   if(m.body)bodyHtml+='<div style="margin-top:6px;white-space:pre-wrap" dir="auto">'+escH(m.body)+'</div>';
  }}else if(m.msg_type==='file' && m.attachment){{
   var att=m.attachment;
   var ext=(att.file_name||'').split('.').pop().toUpperCase().slice(0,5)||'FILE';
   var fUrl='/api/chat/media/'+att.id;
   var dlIc=(window.__ICONS&&window.__ICONS.download)?window.__ICONS.download:'⬇';
   var isPdf=(att.mime_type==='application/pdf');
   bodyHtml+='<div class="file-card">'
    +'<span class="file-badge">'+escH(ext)+'</span>'
    +'<div class="file-meta"><div class="file-name" dir="auto">'+escH(att.file_name)+'</div>'
    +'<div class="file-size">'+fmtSize(att.file_size)+'</div></div>'
    +'<div class="file-acts">'
    +(isPdf?'<a class="btn gray sm" href="'+fUrl+'" target="_blank" rel="noopener">'+escH(tr('فتح الملف'))+'</a>':'')
    +'<a class="btn blue sm" href="'+fUrl+'?download=1" download="'+escH(att.file_name)+'">'+dlIc+' <span>'+escH(tr('تحميل الملف'))+'</span></a>'
    +'</div></div>';
   if(m.body)bodyHtml+='<div style="margin-top:6px;white-space:pre-wrap" dir="auto">'+escH(m.body)+'</div>';
  }}else{{
   bodyHtml='<div dir="auto" style="white-space:pre-wrap">'+escH(m.body)+'</div>';
  }}

  var editedTag=(m.is_edited && !m.deleted_for_all)?'<button type="button" class="msg-edited-btn" title="'+escH(m.edited_at||'')+'">('+escH(tr('معدّلة'))+')</button>':'';
  var pinTag=(m.pinned && !m.deleted_for_all)?'<span title="مثبتة">📌</span>':'';
  var receipt=me?('<span class="msg-receipt" id="rcp_'+m.id+'" style="color:'+(m.read_by_other?'var(--acc2)':'var(--mut)')+'" title="'+escH(m.read_by_other?tr('تمت القراءة'):tr('مُرسلة'))+'">'+(m.read_by_other?'✓✓':'✓')+'</span>'):'';

  var acts='';
  if(!m.deleted_for_all){{
   acts+='<button type="button" class="mact" data-act="reply" title="'+escH(tr('رد'))+'">↩</button>';
   acts+='<button type="button" class="mact" data-act="pin" title="📌">📌</button>';
   if(me && (m.msg_type==='text' || m.body))acts+='<button type="button" class="mact" data-act="edit" title="'+escH(tr('تعديل'))+'">✎</button>';
   acts+='<button type="button" class="mact" data-act="del" title="'+escH(tr('حذف'))+'">🗑</button>';
  }}else{{
   acts+='<button type="button" class="mact" data-act="delme" title="'+escH(tr('إخفاء لدي'))+'">×</button>';
  }}

  row.innerHTML=headerLine
   +'<div class="msg-bubble-wrap"><div class="msg-bubble">'+replyHtml+bodyHtml+'</div><div class="msg-acts">'+acts+'</div></div>'
   +'<div class="msg-foot">'+pinTag+'<span title="'+escH(m.created_at||'')+'">'+escH((m.created_at||'').slice(11,16))+'</span>'+editedTag+receipt+'</div>';

  var chk=row.querySelector('.msg-sel-chk');
  if(chk)chk.onchange=function(){{
   if(chk.checked)SELECTED_IDS[m.id]=true; else delete SELECTED_IDS[m.id];
   updateBulkUI();
  }};
  var qEl=row.querySelector('.msg-reply-quote');
  if(qEl)qEl.onclick=function(){{jumpToMsg(m.reply_to.id);}};
  var imgEl=row.querySelector('img.msg-img');
  if(imgEl && m.attachment){{
   var u='/api/chat/media/'+m.attachment.id;
   imgEl.onclick=function(){{openLightbox(u,u+'?download=1');}};
  }}
  if(m.msg_type==='voice' && m.attachment){{
   var vid='vp_'+m.id;
   var vpBtn=row.querySelector('.voice-play');if(vpBtn)vpBtn.onclick=function(){{toggleVoicePlay(vid);}};
   var vBar=row.querySelector('.voice-bar');if(vBar)vBar.onclick=function(ev){{seekVoice(ev,vid);}};
   var vRep=row.querySelector('.voice-replay');if(vRep)vRep.onclick=function(){{replayVoice(vid);}};
  }}
  var edBtn=row.querySelector('.msg-edited-btn');
  if(edBtn)edBtn.onclick=function(){{openEditHistory(m.id);}};
  row.querySelectorAll('.mact').forEach(function(b){{
   b.onclick=function(){{
    var act=b.dataset.act;
    if(act==='reply')startReply(m);
    else if(act==='pin')togglePinMsg(m.id);
    else if(act==='edit')startEditMsg(m);
    else if(act==='del')openDeleteMsgModal(m);
    else if(act==='delme')deleteMsgs([m.id],'me','');
   }};
  }});
  return row;
 }}

 window.toggleSelectMode=function(force){{
  selectMode=(typeof force==='boolean')?force:!selectMode;
  if(!selectMode)SELECTED_IDS={{}};
  document.querySelectorAll('#chatmsgs .msg-sel-chk').forEach(function(c){{
   c.style.display=selectMode?'inline-block':'none';
   if(!selectMode)c.checked=false;
  }});
  updateBulkUI();
 }};
 function updateBulkUI(){{
  var bar=document.getElementById('bulkbar');
  var cnt=Object.keys(SELECTED_IDS).length;
  if(bar)bar.style.display=selectMode?'flex':'none';
  var lbl=document.getElementById('bulkcnt');
  if(lbl)lbl.textContent=cnt+' '+tr('محدد');
 }}

 function startReply(m){{
  cancelEditMsg();
  REPLY_TO=m;
  document.getElementById('replybar_who').textContent=m.sender_name;
  document.getElementById('replybar_txt').textContent=m.body||m.msg_type;
  document.getElementById('replybar').classList.add('show');
  document.getElementById('chatinput').focus();
 }}
 window.cancelReply=function(){{REPLY_TO=null;document.getElementById('replybar').classList.remove('show');}};

 function startEditMsg(m){{
  cancelReply();
  EDITING_MSG=m;
  document.getElementById('editbar_old').textContent=m.body||'';
  document.getElementById('editbar').classList.add('show');
  var ta=document.getElementById('chatinput');
  ta.value=m.body||'';
  ta.focus();
  var lbl=document.getElementById('sendtxtlbl');if(lbl)lbl.textContent=tr('حفظ');
 }}
 window.cancelEditMsg=function(){{
  EDITING_MSG=null;
  document.getElementById('editbar').classList.remove('show');
  var lbl=document.getElementById('sendtxtlbl');if(lbl)lbl.textContent=tr('إرسال');
 }};

 function openEditHistory(mid){{
  var box=document.getElementById('edithist_body');
  box.innerHTML='<div class="nskel"><span></span></div>';
  document.getElementById('edithistmodal').classList.add('open');
  fetch('/api/chat/messages/'+mid+'/edits').then(function(r){{return r.json();}}).then(function(d){{
   if(!d||!d.ok){{box.innerHTML='<div class="nempty">Error</div>';return;}}
   if(!d.edits.length){{box.innerHTML='<div class="nempty">'+escH(tr('لا توجد تعديلات'))+'</div>';return;}}
   box.innerHTML=d.edits.map(function(e){{
    return '<div class="tl-item"><div class="mut" style="font-size:11.5px">'+escH(e.edited_at)+' · '+escH(e.username)+'</div>'
     +'<div style="font-size:12.5px;margin-top:4px"><span class="mut">'+escH(tr('قبل'))+':</span> '+escH(e.old_body)+'</div>'
     +'<div style="font-size:12.5px;margin-top:2px"><span style="color:var(--acc)">'+escH(tr('بعد'))+':</span> '+escH(e.new_body)+'</div></div>';
   }}).join('');
  }});
 }}

 function togglePinMsg(mid){{
  fetch('/api/chat/messages/'+mid+'/pin',{{method:'POST'}}).then(function(r){{return r.json();}}).then(function(d){{
   if(d&&d.ok)fetchMessages(false,true);
   else if(d&&d.error)showToast(d.error,'err');
  }});
 }}
 window.togglePinConv=function(){{
  if(!ACTIVE_CID)return;
  fetch('/api/chat/conversations/'+ACTIVE_CID+'/pin',{{method:'POST'}}).then(function(r){{return r.json();}}).then(function(d){{
   if(d&&d.ok)loadBootstrap(false);
  }});
 }};

 function openDeleteMsgModal(m){{
  var canAll=(m.sender_id===MY_UID || ME_META.can_moderate);
  document.getElementById('delmodal_title').textContent=tr('حذف الرسالة');
  document.getElementById('delmodal_desc').textContent=tr('اختر طريقة حذف الرسالة');
  document.getElementById('delmodal_reason').value='';
  var bAll=document.getElementById('delbtn_all');
  bAll.style.display=canAll?'inline-flex':'none';
  document.getElementById('delbtn_me').onclick=function(){{closeModal('delmodal');deleteMsgs([m.id],'me',document.getElementById('delmodal_reason').value);}};
  bAll.onclick=function(){{closeModal('delmodal');deleteMsgs([m.id],'everyone',document.getElementById('delmodal_reason').value);}};
  document.getElementById('delmodal').classList.add('open');
 }}

 window.bulkDeleteMsgs=function(scope){{
  var ids=Object.keys(SELECTED_IDS).map(function(x){{return parseInt(x,10);}});
  if(!ids.length)return;
  if(scope==='everyone'){{
   var allAllowed=ids.every(function(id){{var m=MSGS_MAP[id];return m && (m.sender_id===MY_UID || ME_META.can_moderate);}});
   if(!allAllowed){{showToast(tr('غير مسموح بحذف رسائل الآخرين للجميع'),'err');return;}}
  }}
  window.fridayConfirm(tr('هل أنت متأكد من المتابعة؟'),function(){{
   deleteMsgs(ids,scope,'');
   toggleSelectMode(false);
  }});
 }};

 function deleteMsgs(ids,scope,reason){{
  var url=ids.length===1?('/api/chat/messages/'+ids[0]+'/delete'):'/api/chat/messages/bulk-delete';
  var body=ids.length===1?{{scope:scope,reason:reason}}:{{message_ids:ids,scope:scope,reason:reason}};
  fetch(url,{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify(body)}})
   .then(function(r){{return r.json();}})
   .then(function(d){{
    if(d&&d.ok){{fetchMessages(false,true);loadBootstrap(false);}}
    else if(d&&d.error)showToast(d.error,'err');
   }});
 }}

 window.openDeleteConvModal=function(){{
  if(!ACTIVE_CID)return;
  var c=CONVS.find(function(x){{return x.id===ACTIVE_CID;}});
  document.getElementById('delmodal_title').textContent=tr('حذف المحادثة');
  document.getElementById('delmodal_desc').textContent=tr('يمكنك إخفاء المحادثة لديك فقط أو حذفها للجميع حسب الصلاحية');
  document.getElementById('delmodal_reason').value='';
  var bAll=document.getElementById('delbtn_all');
  bAll.style.display=(c&&c.can_manage)?'inline-flex':'none';
  document.getElementById('delbtn_me').onclick=function(){{closeModal('delmodal');deleteConv('me',document.getElementById('delmodal_reason').value);}};
  bAll.onclick=function(){{closeModal('delmodal');deleteConv('everyone',document.getElementById('delmodal_reason').value);}};
  document.getElementById('delmodal').classList.add('open');
 }};

 function deleteConv(scope,reason){{
  var cid=ACTIVE_CID;
  fetch('/api/chat/conversations/'+cid+'/delete',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{scope:scope,reason:reason}})}})
   .then(function(r){{return r.json();}})
   .then(function(d){{
    if(d&&d.ok){{
     ACTIVE_CID=0;
     document.getElementById('chathead').style.display='none';
     document.getElementById('chatcompose').style.display='none';
     document.getElementById('pinnedbar').style.display='none';
     document.getElementById('chatmsgs').innerHTML='<div class="emptystate" style="margin:auto;border:none"><div>'+escH(tr('تم الحذف'))+'</div></div>';
     loadBootstrap(false);
    }}else if(d&&d.error)showToast(d.error,'err');
   }});
 }}

 function markConvRead(cid){{
  fetch('/api/chat/conversations/'+cid+'/read',{{method:'POST'}}).then(function(){{
   var c=CONVS.find(function(x){{return x.id===cid;}});if(c)c.unread=0;
   renderConvList();
   if(window.refreshChatBadge)window.refreshChatBadge();
  }}).catch(function(){{}});
 }}

 function audioDur(a){{var d=a.duration;if(Number.isFinite(d)&&d>0)return d;return Number(a.dataset.fallbackDur||0);}}
 window.toggleVoicePlay=function(aid){{
  var a=document.getElementById(aid);if(!a)return;
  document.querySelectorAll('audio').forEach(function(o){{if(o!==a&&!o.paused){{o.pause();}}}});
  if(a.paused){{var p=a.play();if(p&&p.catch)p.catch(function(){{showToast('تعذر تشغيل الملف الصوتي','err');}});}}
  else{{a.pause();}}
 }};
 window.replayVoice=function(aid){{
  var a=document.getElementById(aid);if(!a)return;
  document.querySelectorAll('audio').forEach(function(o){{if(o!==a&&!o.paused){{o.pause();}}}});
  a.currentTime=0;var p=a.play();if(p&&p.catch)p.catch(function(){{showToast('تعذر تشغيل الملف الصوتي','err');}});
 }};
 window.onVoicePlay=function(a){{var wrap=a.closest('.voice-player');if(!wrap)return;var btn=wrap.querySelector('.voice-play');if(btn)btn.innerHTML=(window.__ICONS&&window.__ICONS.pause)?window.__ICONS.pause:'❚❚';}};
 window.onVoicePause=function(a){{var wrap=a.closest('.voice-player');if(!wrap)return;var btn=wrap.querySelector('.voice-play');if(btn)btn.innerHTML=(window.__ICONS&&window.__ICONS.play)?window.__ICONS.play:'▶';}};
 window.syncVoiceMeta=function(a){{var wrap=a.closest('.voice-player');if(!wrap)return;var durEl=wrap.querySelector('.voice-dur');var d=audioDur(a);if(durEl&&d>0)durEl.textContent=fmtDur(d);}};
 window.syncVoiceUI=function(a){{var wrap=a.closest('.voice-player');if(!wrap)return;var bar=wrap.querySelector('.voice-bar>i');var durEl=wrap.querySelector('.voice-dur');var d=audioDur(a);if(bar&&d>0)bar.style.width=Math.min(100,(a.currentTime/d)*100)+'%';if(durEl)durEl.textContent=fmtDur(a.currentTime)+' / '+fmtDur(d);}};
 window.endVoiceUI=function(a){{onVoicePause(a);var wrap=a.closest('.voice-player');if(!wrap)return;var bar=wrap.querySelector('.voice-bar>i');if(bar)bar.style.width='0%';var durEl=wrap.querySelector('.voice-dur');var d=audioDur(a);if(durEl)durEl.textContent=fmtDur(d);}};
 window.seekVoice=function(e,aid){{var a=document.getElementById(aid);if(!a)return;var d=audioDur(a);if(!d)return;var r=e.currentTarget.getBoundingClientRect();var pct=Math.max(0,Math.min(1,(e.clientX-r.left)/r.width));a.currentTime=pct*d;}};
 window.openLightbox=function(src,dl){{document.getElementById('lightboximg').src=src;var dlEl=document.getElementById('lightboxdl');if(dlEl)dlEl.href=dl||src;document.getElementById('imglightbox').classList.add('open');}};

 function appendFailedBubble(label, onRetry){{
  var box=document.getElementById('chatmsgs');
  var row=document.createElement('div');
  row.className='msg-row me msg-failed';
  row.innerHTML='<div class="msg-bubble" style="border-color:var(--bad)"><div>'+escH(label)+'</div>'
   +'<div style="margin-top:6px"><button type="button" class="btn red sm">'+escH(tr('إعادة المحاولة'))+'</button></div></div>';
  row.querySelector('button').onclick=function(){{row.remove();onRetry();}};
  box.appendChild(row);
  box.scrollTop=box.scrollHeight;
 }}

 function uploadFormData(url, fd, onDone, onFail){{
  var prog=document.getElementById('uploadprog');
  var bar=document.getElementById('uploadprog_bar');
  var pct=document.getElementById('uploadprog_pct');
  if(prog)prog.classList.add('show');
  if(bar)bar.style.width='0%';
  if(pct)pct.textContent='0%';
  var xhr=new XMLHttpRequest();
  xhr.open('POST',url,true);
  xhr.upload.onprogress=function(e){{
   if(e.lengthComputable){{
    var p=Math.round((e.loaded/e.total)*100);
    if(bar)bar.style.width=p+'%';
    if(pct)pct.textContent=p+'%';
   }}
  }};
  xhr.onload=function(){{
   if(prog)prog.classList.remove('show');
   try{{
    var d=JSON.parse(xhr.responseText||'{{}}');
    if(xhr.status>=200&&xhr.status<300&&d.ok){{onDone(d);}}
    else{{onFail(d.error||'HTTP '+xhr.status);}}
   }}catch(e){{onFail('Error');}}
  }};
  xhr.onerror=function(){{if(prog)prog.classList.remove('show');onFail('فشل الاتصال بالخادم');}};
  xhr.send(fd);
 }}

 function sendTextPayload(txt, cid, cidMsg, replyId){{
  isSending=true;
  var btn=document.getElementById('sendtxtbtn');if(btn)btn.disabled=true;
  var fd=new FormData();
  fd.append('msg_type','text');
  fd.append('body',txt);
  fd.append('client_msg_id',cidMsg);
  if(replyId)fd.append('reply_to_id',String(replyId));
  fetch('/api/chat/conversations/'+cid+'/messages',{{method:'POST',body:fd}})
   .then(function(r){{return r.json();}})
   .then(function(d){{
    isSending=false;if(btn)btn.disabled=false;
    if(d&&d.ok){{
     var ta=document.getElementById('chatinput');ta.value='';ta.style.height='';
     cancelReply();fetchMessages(true);loadBootstrap(false);
    }}else{{showToast((d&&d.error)||'Error','err');}}
   }}).catch(function(){{
    isSending=false;if(btn)btn.disabled=false;
    showToast('فشل الاتصال بالخادم','err');
    appendFailedBubble(txt,function(){{sendTextPayload(txt,cid,cidMsg,replyId);}});
   }});
 }}

 window.sendTextMsg=function(){{
  if(!ACTIVE_CID||isSending)return;
  var ta=document.getElementById('chatinput');
  var txt=(ta.value||'').trim();
  if(!txt)return;
  if(EDITING_MSG){{
   var mid=EDITING_MSG.id;
   isSending=true;
   fetch('/api/chat/messages/'+mid+'/edit',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{body:txt}})}})
    .then(function(r){{return r.json();}})
    .then(function(d){{
     isSending=false;
     if(d&&d.ok){{ta.value='';ta.style.height='';cancelEditMsg();fetchMessages(false,true);loadBootstrap(false);}}
     else{{showToast((d&&d.error)||'Error','err');}}
    }}).catch(function(){{isSending=false;showToast('فشل الاتصال بالخادم','err');}});
   return;
  }}
  sendTextPayload(txt,ACTIVE_CID,mkClientId(),REPLY_TO?REPLY_TO.id:null);
 }};
 var chatInp=document.getElementById('chatinput');
 chatInp.addEventListener('keydown',function(e){{
  if(e.key==='Enter'&&!e.shiftKey){{e.preventDefault();window.sendTextMsg();}}
 }});
 chatInp.addEventListener('input',function(){{
  this.style.height='auto';
  this.style.height=Math.min(this.scrollHeight,110)+'px';
 }});

 /* Image Upload + Preview */
 window.pickChatImage=function(inp){{
  var f=inp.files&&inp.files[0];if(!f)return;
  if(f.size>8*1024*1024){{showToast(tr('الملف غير مدعوم أو الحجم أكبر من الحد المسموح'),'err');inp.value='';return;}}
  if(pendingImgUrl){{try{{URL.revokeObjectURL(pendingImgUrl);}}catch(e){{}}}}
  pendingImg=f;pendingImgUrl=URL.createObjectURL(f);
  document.getElementById('imgpreview_el').src=pendingImgUrl;
  document.getElementById('imgpreview_name').textContent=f.name+' ('+fmtSize(f.size)+')';
  document.getElementById('imgpreview').classList.add('show');
 }};
 window.cancelPendingImage=function(){{
  pendingImg=null;document.getElementById('chatimginput').value='';
  if(pendingImgUrl){{try{{URL.revokeObjectURL(pendingImgUrl);}}catch(e){{}}pendingImgUrl='';}}
  document.getElementById('imgpreview').classList.remove('show');
 }};
 window.sendPendingImage=function(){{
  if(!ACTIVE_CID||!pendingImg||isSending)return;
  isSending=true;
  var btn=document.getElementById('sendimgbtn');if(btn)btn.disabled=true;
  var fd=new FormData();
  fd.append('msg_type','image');
  fd.append('file',pendingImg,pendingImg.name||'image.png');
  fd.append('body',(document.getElementById('chatinput').value||'').trim());
  fd.append('client_msg_id',mkClientId());
  if(REPLY_TO)fd.append('reply_to_id',String(REPLY_TO.id));
  uploadFormData('/api/chat/conversations/'+ACTIVE_CID+'/messages',fd,function(){{
   isSending=false;if(btn)btn.disabled=false;
   document.getElementById('chatinput').value='';
   cancelPendingImage();cancelReply();fetchMessages(true);loadBootstrap(false);
  }},function(err){{isSending=false;if(btn)btn.disabled=false;showToast(err,'err');}});
 }};

 /* Document / File Upload + Preview */
 window.pickChatFile=function(inp){{
  var f=inp.files&&inp.files[0];if(!f)return;
  if(f.size>20*1024*1024){{showToast(tr('الملف غير مدعوم أو الحجم أكبر من الحد المسموح'),'err');inp.value='';return;}}
  pendingFile=f;
  var ext=(f.name||'').split('.').pop().toUpperCase().slice(0,5)||'FILE';
  document.getElementById('filepreview_ext').textContent=ext;
  document.getElementById('filepreview_name').textContent=f.name+' ('+fmtSize(f.size)+')';
  document.getElementById('filepreview').classList.add('show');
 }};
 window.cancelPendingFile=function(){{pendingFile=null;document.getElementById('chatfileinput').value='';document.getElementById('filepreview').classList.remove('show');}};
 window.sendPendingFile=function(){{
  if(!ACTIVE_CID||!pendingFile||isSending)return;
  isSending=true;
  var btn=document.getElementById('sendfilebtn');if(btn)btn.disabled=true;
  var fd=new FormData();
  fd.append('msg_type','file');
  fd.append('file',pendingFile,pendingFile.name||'document');
  fd.append('body',(document.getElementById('chatinput').value||'').trim());
  fd.append('client_msg_id',mkClientId());
  if(REPLY_TO)fd.append('reply_to_id',String(REPLY_TO.id));
  uploadFormData('/api/chat/conversations/'+ACTIVE_CID+'/messages',fd,function(){{
   isSending=false;if(btn)btn.disabled=false;
   document.getElementById('chatinput').value='';
   cancelPendingFile();cancelReply();fetchMessages(true);loadBootstrap(false);
  }},function(err){{isSending=false;if(btn)btn.disabled=false;showToast(err,'err');}});
 }};

 /* Voice Recording + Preview */
 function pickRecMime(){{
  if(!window.MediaRecorder||!MediaRecorder.isTypeSupported)return '';
  var cands=['audio/webm;codecs=opus','audio/webm','audio/ogg;codecs=opus','audio/ogg','audio/mp4'];
  for(var i=0;i<cands.length;i++){{if(MediaRecorder.isTypeSupported(cands[i]))return cands[i];}}
  return '';
 }}
 function extForAudioMime(m){{
  m=(m||'').toLowerCase();
  if(m.indexOf('ogg')>-1)return '.ogg';
  if(m.indexOf('mp4')>-1||m.indexOf('m4a')>-1)return '.m4a';
  if(m.indexOf('wav')>-1)return '.wav';
  return '.webm';
 }}
 window.startRecording=function(){{
  if(!navigator.mediaDevices||!navigator.mediaDevices.getUserMedia||!window.MediaRecorder){{
   showToast(tr('الميكروفون غير مدعوم في هذا المتصفح'),'err');return;
  }}
  if(mediaRec && mediaRec.state!=='inactive')return;
  cancelPendingVoice();
  navigator.mediaDevices.getUserMedia({{audio:true}}).then(function(stream){{
   recStream=stream;recChunks=[];recSecs=0;
   recMime=pickRecMime();
   mediaRec=recMime?new MediaRecorder(stream,{{mimeType:recMime}}):new MediaRecorder(stream);
   mediaRec.ondataavailable=function(e){{if(e.data&&e.data.size>0)recChunks.push(e.data);}};
   mediaRec.onstop=function(){{
    stream.getTracks().forEach(function(t){{t.stop();}});
    if(recTimer){{clearInterval(recTimer);recTimer=null;}}
    document.getElementById('recbar').classList.remove('show');
    if(!recChunks.length)return;
    var actualMime=mediaRec.mimeType||recMime||'audio/webm';
    var blob=new Blob(recChunks,{{type:actualMime}});
    if(pendingVoiceUrl){{try{{URL.revokeObjectURL(pendingVoiceUrl);}}catch(e){{}}}}
    pendingVoice={{blob:blob,duration:Math.max(1,recSecs),ext:extForAudioMime(actualMime)}};
    pendingVoiceUrl=URL.createObjectURL(blob);
    document.getElementById('voicepreview_el').src=pendingVoiceUrl;
    document.getElementById('voicepreview_dur').textContent=fmtDur(pendingVoice.duration);
    document.getElementById('voicepreview').classList.add('show');
   }};
   mediaRec.start(250);
   document.getElementById('rectime').textContent='00:00';
   document.getElementById('recbar').classList.add('show');
   recTimer=setInterval(function(){{recSecs++;document.getElementById('rectime').textContent=fmtDur(recSecs);}},1000);
  }}).catch(function(){{showToast(tr('تم رفض إذن الميكروفون أو لا يوجد ميكروفون متصل'),'err');}});
 }};
 window.stopRecording=function(){{if(mediaRec&&mediaRec.state!=='inactive')mediaRec.stop();}};
 window.cancelRecording=function(){{
  recChunks=[];
  if(mediaRec&&mediaRec.state!=='inactive'){{mediaRec.onstop=function(){{if(recStream)recStream.getTracks().forEach(function(t){{t.stop();}});}};mediaRec.stop();}}
  if(recTimer){{clearInterval(recTimer);recTimer=null;}}
  document.getElementById('recbar').classList.remove('show');
 }};
 window.cancelPendingVoice=function(){{
  pendingVoice=null;
  if(pendingVoiceUrl){{try{{URL.revokeObjectURL(pendingVoiceUrl);}}catch(e){{}}pendingVoiceUrl='';}}
  var vp=document.getElementById('voicepreview_el');if(vp)vp.removeAttribute('src');
  document.getElementById('voicepreview').classList.remove('show');
 }};
 window.sendPendingVoice=function(){{
  if(!ACTIVE_CID||!pendingVoice||isSending)return;
  isSending=true;
  var btn=document.getElementById('sendvoicebtn');if(btn)btn.disabled=true;
  var fd=new FormData();
  fd.append('msg_type','voice');
  fd.append('duration',String(pendingVoice.duration||1));
  fd.append('file',pendingVoice.blob,'voice'+(pendingVoice.ext||'.webm'));
  fd.append('client_msg_id',mkClientId());
  if(REPLY_TO)fd.append('reply_to_id',String(REPLY_TO.id));
  uploadFormData('/api/chat/conversations/'+ACTIVE_CID+'/messages',fd,function(){{
   isSending=false;if(btn)btn.disabled=false;
   cancelPendingVoice();cancelReply();fetchMessages(true);loadBootstrap(false);
  }},function(err){{isSending=false;if(btn)btn.disabled=false;showToast(err,'err');}});
 }};

 /* Modals: DM, Group, Announcement, Members */
 window.openDmModal=function(){{
  var box=document.getElementById('dmuserlist');box.innerHTML='';
  var others=USERS.filter(function(u){{return u.id!==MY_UID;}});
  if(!others.length){{box.innerHTML='<div class="nempty">'+escH(tr('لا توجد محادثات بعد'))+'</div>';}}
  else{{
   others.forEach(function(u){{
    var b=document.createElement('button');b.type='button';b.className='btn gray';b.style.justifyContent='space-between';
    var roleLbl=u.role==='admin'?tr('مدير'):tr('موظف');
    var unameTxt=u.display_name && u.display_name!==u.username ? (u.display_name+' ('+u.username+')') : u.username;
    b.innerHTML='<span class="row" style="gap:8px"><img class="msg-av" src="'+escH(u.avatar_url||'')+'" alt=""><span>'+escH(unameTxt)+' — '+escH(roleLbl)+'</span></span>'
     +'<span class="tag '+(u.online?'g':'b')+'">'+escH(u.online?tr('متصل الآن'):tr('غير متصل'))+'</span>';
    b.onclick=function(){{startDmWith(u.id);}};
    box.appendChild(b);
   }});
  }}
  document.getElementById('dmmodal').classList.add('open');
 }};
 window.openGroupModal=function(){{
  var box=document.getElementById('grpmembers');box.innerHTML='';
  USERS.filter(function(u){{return u.id!==MY_UID;}}).forEach(function(u){{
   var lbl=document.createElement('label');lbl.className='permchip';
   lbl.innerHTML='<input type="checkbox" value="'+u.id+'"> '+escH(u.display_name||u.username);
   box.appendChild(lbl);
  }});
  document.getElementById('grpmodal').classList.add('open');
 }};
 window.createGroup=function(){{
  var title=(document.getElementById('grptitle').value||'').trim();
  var dept=(document.getElementById('grpdept').value||'').trim();
  if(!title)return;
  var ids=Array.from(document.querySelectorAll('#grpmembers input:checked')).map(function(c){{return parseInt(c.value,10);}});
  fetch('/api/chat/conversations',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{kind:'group',title:title,department:dept,user_ids:ids}})}})
   .then(function(r){{if(r.status===401){{location.href='/login';return null;}}return r.json();}})
   .then(function(d){{
    closeModal('grpmodal');
    if(!d)return;
    if(d.id){{
     document.getElementById('grptitle').value='';
     document.getElementById('grpdept').value='';
     if(!CONVS.some(function(c){{return c.id===d.id;}})){{
      CONVS.unshift({{id:d.id,kind:'group',title:title,department:dept,online:false,members_count:ids.length+1,preview:'',last_msg_type:'',updated_at:'',unread:0,can_manage:true}});
     }}
     selectConv(d.id,false);loadBootstrap(false);
    }}else if(d.error)showToast(d.error,'err');
   }}).catch(function(){{closeModal('grpmodal');showToast('فشل الاتصال بالخادم','err');}});
 }};
 window.openAnnModal=function(){{document.getElementById('annmodal').classList.add('open');}};
 window.createAnnouncement=function(){{
  var title=(document.getElementById('anntitle').value||'').trim();
  if(!title)return;
  fetch('/api/chat/conversations',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{kind:'announcement',title:title}})}})
   .then(function(r){{return r.json();}}).then(function(d){{
    closeModal('annmodal');
    if(d&&d.id){{document.getElementById('anntitle').value='';selectConv(d.id,false);loadBootstrap(false);}}
    else if(d&&d.error)showToast(d.error,'err');
   }});
 }};
 window.openMembersModal=function(){{
  if(!ACTIVE_CID)return;
  var box=document.getElementById('memberslist');
  box.innerHTML='<div class="nskel"><span></span></div>';
  document.getElementById('membersmodal').classList.add('open');
  fetch('/api/chat/conversations/'+ACTIVE_CID+'/members').then(function(r){{return r.json();}}).then(function(d){{
   if(!d||!d.ok){{box.innerHTML='<div class="nempty">Error</div>';return;}}
   var memIds={{}};d.members.forEach(function(m){{memIds[m.id]=true;}});
   var html=d.members.map(function(m){{
    return '<div class="row" style="justify-content:space-between;padding:6px 8px;border:1px solid var(--line);border-radius:10px">'
     +'<span class="row" style="gap:8px"><img class="msg-av" src="'+escH(m.avatar_url)+'" alt=""><span>'+escH(m.display_name)+'</span></span>'
     +(m.conv_role!=='owner'?'<button type="button" class="btn red sm" data-rem="'+m.id+'">'+escH(tr('إزالة'))+'</button>':'<span class="tag b">Owner</span>')
     +'</div>';
   }}).join('');
   var notIn=USERS.filter(function(u){{return !memIds[u.id];}});
   if(notIn.length){{
    html+='<div class="chat-sec-lbl" style="margin-top:8px">'+escH(tr('إضافة عضو'))+'</div>';
    html+=notIn.map(function(u){{
     return '<div class="row" style="justify-content:space-between;padding:6px 8px;border:1px dashed var(--line);border-radius:10px">'
      +'<span>'+escH(u.display_name||u.username)+'</span><button type="button" class="btn blue sm" data-add="'+u.id+'">+</button></div>';
    }}).join('');
   }}
   box.innerHTML=html;
   box.querySelectorAll('[data-rem]').forEach(function(b){{
    b.onclick=function(){{updateMember('remove',parseInt(b.dataset.rem,10));}};
   }});
   box.querySelectorAll('[data-add]').forEach(function(b){{
    b.onclick=function(){{updateMember('add',parseInt(b.dataset.add,10));}};
   }});
  }});
 }};
 function updateMember(action, uid){{
  fetch('/api/chat/conversations/'+ACTIVE_CID+'/members',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{action:action,user_id:uid}})}})
   .then(function(r){{return r.json();}}).then(function(d){{
    if(d&&d.ok){{openMembersModal();loadBootstrap(false);}}
    else if(d&&d.error)showToast(d.error,'err');
   }});
 }}

 window.__onRealtimeEvent=function(d){{
  loadBootstrap(false);
  if(!ACTIVE_CID)return;
  var evs=(d&&d.events)||[];
  var needsSync=evs.some(function(e){{return e.type==='chat_msg_edited'||e.type==='chat_msg_deleted'||e.type==='chat_msg_pinned'||e.type==='conv_deleted'||e.type==='users_updated';}});
  var relevant=evs.some(function(e){{return !e.conv_id || e.conv_id===ACTIVE_CID;}});
  if(needsSync){{fetchMessages(false,true);}}
  else if(relevant || !evs.length || (d&&d.fallback)){{fetchMessages(false,false);}}
 }};
 document.addEventListener('visibilitychange',function(){{
  if(!document.hidden){{loadBootstrap(false);if(ACTIVE_CID)fetchMessages(false,false);}}
 }});
 setInterval(function(){{
  if(document.hidden || window.__rtStatus==='connected')return;
  loadBootstrap(false);if(ACTIVE_CID)fetchMessages(false,false);
 }},10000);
 loadBootstrap(true);
}})();
</script>
"""
    return layout("محادثات الفريق", body, user, "/chat", back_url="/", con=con)
