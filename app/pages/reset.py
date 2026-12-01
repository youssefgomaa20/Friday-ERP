# -*- coding: utf-8 -*-
"""صفحة إعادة تعيين بيانات النظام (System Data Reset) — للمدير الأعلى فقط"""
from ui import layout, table, esc, icon
from services import reset_service as rsvc


def reset_page(con, user, msg="", err="", report=None):
    if not user or user.get("role") != "admin":
        return layout("غير مسموح", '<div class="msg err"><span>هذه الصفحة مخصصة للمدير الأعلى فقط</span></div>', user, "/settings", back_url="/settings", con=con)

    counts = rsvc.get_category_counts(con)
    cat_cards = []
    for key, label, desc, _ in rsvc.RESET_CATEGORIES:
        cnt = counts.get(key, 0)
        cat_cards.append(
            f'<label class="reset-cat">'
            f'<input type="checkbox" name="categories" value="{esc(key)}" class="reset-chk">'
            f'<div class="reset-cat-body">'
            f'<div class="row" style="justify-content:space-between"><b>{esc(label)}</b><span class="tag {"b" if cnt else "g"}">{cnt} سجل</span></div>'
            f'<div class="mut" style="font-size:12px;margin-top:3px">{esc(desc)}</div>'
            f'</div></label>'
        )

    report_html = ""
    if report:
        rep_rows = [[esc(k), str(v)] for k, v in sorted(report["deleted"].items())]
        report_html = f"""
        <div class="panel" style="border-color:var(--acc)">
          <h3>{icon("check", 18)} تقرير تنفيذ إعادة التعيين</h3>
          <div class="detail-grid">
            <div class="detail-kv"><div class="dk">الوضع المنفذ</div><div class="dv">{'إعادة تعيين كاملة لبيانات العمل' if report['mode']=='complete' else 'إعادة تعيين انتقائية'}</div></div>
            <div class="detail-kv"><div class="dk">إجمالي السجلات المحذوفة</div><div class="dv">{report['total_deleted']}</div></div>
            <div class="detail-kv"><div class="dk">النسخة الاحتياطية الموثقة</div><div class="dv"><code>{esc(report['backup_name'])}</code></div></div>
            <div class="detail-kv"><div class="dk">فحص سلامة قاعدة البيانات</div><div class="dv"><span class="tag g">{esc(report['integrity_check'])}</span></div></div>
          </div>
          {table(["الجدول / النطاق", "عدد السجلات المحذوفة"], rep_rows, "لا توجد سجلات محذوفة (الجداول كانت فارغة بالفعل)")}
        </div>"""

    err_html = f'<div class="msg err"><span>{esc(err)}</span></div>' if err else ""
    body = f"""{err_html}{report_html}
    <div class="panel" style="border-color:var(--bad)">
      <div class="row" style="justify-content:space-between;margin-bottom:10px">
        <h3>{icon("alert", 20)} إعادة تعيين بيانات النظام (System Data Reset)</h3>
        <a class="btn gray sm" href="/settings">العودة للإعدادات</a>
      </div>
      <div class="msg err" style="margin-bottom:14px">
        <span><b>تحذير هام:</b> هذه العملية تقوم بمسح بيانات العمل المختارة نهائياً ولا يمكن التراجع عنها تلقائياً من مركز التراجع والاسترداد. يتم إنشاء نسخة احتياطية كاملة والتحقق منها تلقائياً في <code>data/backups</code> قبل التنفيذ.</span>
      </div>
      <div class="grid2" style="margin-bottom:14px">
        <div class="detail-kv">
          <div class="dk">ما سيتم الحفاظ عليه دائماً (لن يُحذف)</div>
          <div class="dv" style="font-size:13px;font-weight:500">كود التطبيق، هيكل وجداول قاعدة البيانات، الإعدادات الأساسية للنظام، شعار التطبيق والأيقونة، وحساب المدير الأعلى.</div>
        </div>
        <div class="detail-kv">
          <div class="dk">الوضع المتاح</div>
          <div class="dv" style="font-size:13px;font-weight:500">يمكنك اختيار فئات محددة (إعادة تعيين انتقائية) أو مسح جميع بيانات التشغيل والبدء من الصفر (إعادة تعيين كاملة).</div>
        </div>
      </div>

      <form method="post" action="/settings/reset" id="resetform">
        <div class="field">
          <label>نوع إعادة التعيين</label>
          <div class="row">
            <label class="permchip"><input type="radio" name="mode" value="selective" checked onchange="toggleResetMode()"> خيار ١ — إعادة تعيين انتقائية (تحديد الفئات)</label>
            <label class="permchip" style="border-color:var(--bad)"><input type="radio" name="mode" value="complete" onchange="toggleResetMode()"> خيار ٢ — إعادة تعيين كاملة لجميع بيانات العمل (البدء من الصفر)</label>
          </div>
        </div>

        <div id="selective_box" style="margin-bottom:16px">
          <div class="row" style="justify-content:space-between;margin-bottom:8px">
            <b>اختر فئات البيانات المراد مسحها:</b>
            <span class="row">
              <button type="button" class="btn gray sm" onclick="setAllResetCats(true)">تحديد الكل</button>
              <button type="button" class="btn gray sm" onclick="setAllResetCats(false)">إلغاء الكل</button>
            </span>
          </div>
          <div class="reset-grid">{''.join(cat_cards)}</div>
        </div>

        <div id="complete_note" class="msg err" style="display:none;margin-bottom:16px">
          <span>سيتم مسح جميع الفواتير، العملاء، الموردين، المنتجات، حركات المخزون، المدفوعات، المصروفات، سجلات الموظفين، المهام، الإشعارات، المحادثات، قاعدة المعرفة، وسجل الحركات، وتصفير الأرصدة مع الإبقاء على حساب المدير وإعدادات النظام.</span>
        </div>

        <div class="grid2">
          <div class="field">
            <label>إعادة إدخال كلمة سر المدير *</label>
            <input name="password" id="reset_pw" type="password" required autocomplete="current-password" placeholder="أدخل كلمة سر المدير الحالية">
          </div>
          <div class="field">
            <label>اكتب عبارة التأكيد التالية حرفياً: <code>{rsvc.CONFIRM_PHRASE}</code> *</label>
            <input name="confirm_phrase" id="reset_phrase" required autocomplete="off" placeholder="{rsvc.CONFIRM_PHRASE}" style="direction:ltr">
          </div>
        </div>

        <div class="row" style="margin-top:8px">
          <button type="button" class="btn red" onclick="submitSystemReset()">{icon("trash", 15)} تنفيذ إعادة التعيين</button>
          <a class="btn gray" href="/settings">إلغاء</a>
        </div>
      </form>
    </div>

    <script>
    function toggleResetMode(){{
     var m=document.querySelector('input[name="mode"]:checked').value;
     document.getElementById('selective_box').style.display=(m==='selective'?'block':'none');
     document.getElementById('complete_note').style.display=(m==='complete'?'flex':'none');
    }}
    function setAllResetCats(st){{
     document.querySelectorAll('.reset-chk').forEach(function(c){{c.checked=st;}});
    }}
    function submitSystemReset(){{
     var fm=document.getElementById('resetform');
     var pw=document.getElementById('reset_pw').value;
     var ph=document.getElementById('reset_phrase').value.trim();
     var m=document.querySelector('input[name="mode"]:checked').value;
     if(!pw){{showToast('أدخل كلمة سر المدير','err');return;}}
     if(ph!=='{rsvc.CONFIRM_PHRASE}'){{showToast('عبارة التأكيد غير مطابقة','err');return;}}
     if(m==='selective' && !document.querySelector('.reset-chk:checked')){{
      showToast('اختر فئة بيانات واحدة على الأقل','err');return;
     }}
     var msg=m==='complete'
      ?'سيتم مسح جميع بيانات العمل والبدء من الصفر (بعد أخذ نسخة احتياطية موثقة). هذا الإجراء لا يمكن التراجع عنه! هل تريد المتابعة؟'
      :'سيتم مسح فئات البيانات المحددة نهائياً (بعد أخذ نسخة احتياطية موثقة). هذا الإجراء لا يمكن التراجع عنه! هل تريد المتابعة؟';
     fridayConfirm(msg,function(){{fm.dataset.confirmed='1';fm.submit();}});
    }}
    document.getElementById('resetform').addEventListener('submit',function(e){{
     if(this.dataset.confirmed==='1')return;
     e.preventDefault();
     submitSystemReset();
    }});
    </script>"""
    return layout("إعادة تعيين بيانات النظام", body, user, "/settings", msg, back_url="/settings", con=con)
