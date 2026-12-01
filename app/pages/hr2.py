# -*- coding: utf-8 -*-
"""بوابة الموظف، الطلبات الرقمية، الورديات، الحضور الذكي، وتقييم الأداء والأهداف KPIs"""
import json, datetime as _dt
from ui import layout, table, esc, icon, del_btn
import db
from db import money, num, today, cur, can, now_sec

REQ_TYPES = [
    ("leave", "طلب إجازة"),
    ("permission", "طلب إذن / انصراف مبكر"),
    ("advance", "طلب سلفة"),
    ("profile_update", "تحديث بيانات شخصية"),
    ("certificate", "شهادة عمل / مفردات مرتب"),
    ("maintenance", "طلب صيانة / دعم فني"),
    ("shift_exchange", "طلب تبديل وردية"),
]
REQ_TYPE_MAP = dict(REQ_TYPES)
REQ_STATUS_MAP = {
    "pending": ("y", "قيد المراجعة"),
    "approved": ("g", "مقبول"),
    "rejected": ("r", "مرفوض"),
    "cancelled": ("b", "ملغي"),
}

def _req_badge(st):
    cls, lbl = REQ_STATUS_MAP.get(st, ("b", st))
    return f'<span class="tag {cls}">{esc(lbl)}</span>'

def _user_emp(con, user):
    if user.get("employee_id"):
        return con.execute("SELECT * FROM employees WHERE id=? AND active=1", (user["employee_id"],)).fetchone()
    return con.execute("SELECT * FROM employees WHERE user_id=? AND active=1 ORDER BY id DESC LIMIT 1", (user["id"],)).fetchone()

# ---------- 1. Employee Self-Service Portal (/portal) ----------
def portal_page(con, user, msg="", error=""):
    emp = _user_emp(con, user)
    av_src = f"/api/users/{user['id']}/avatar?v={esc((user.get('avatar') or '')[:12])}"
    tasks_rows = con.execute("""
        SELECT * FROM tasks WHERE COALESCE(active,1)=1 AND assigned_to=? AND status NOT IN ('completed','cancelled')
        ORDER BY due_date='', due_date ASC, id DESC LIMIT 12
    """, (user["id"],)).fetchall()
    reqs = con.execute("SELECT * FROM employee_requests WHERE user_id=? ORDER BY id DESC LIMIT 20", (user["id"],)).fetchall()
    att_rows = con.execute("""
        SELECT a.*, s.name sname FROM attendance_logs a
        LEFT JOIN shifts s ON s.id=a.shift_id
        WHERE a.user_id=? OR (? IS NOT NULL AND a.employee_id=?)
        ORDER BY a.work_date DESC, a.id DESC LIMIT 15
    """, (user["id"], emp["id"] if emp else None, emp["id"] if emp else None)).fetchall()
    pays = con.execute("SELECT * FROM salary_payments WHERE employee_id=? ORDER BY date DESC, id DESC LIMIT 12", (emp["id"],)).fetchall() if emp else []

    leave_bal = num(emp["leave_balance"]) if (emp and "leave_balance" in emp.keys() and emp["leave_balance"] is not None) else 21
    dept = (emp["department"] if emp and "department" in emp.keys() else "") or "—"
    job_r = (emp["role"] if emp else "") or ("مدير" if user["role"] == "admin" else "موظف")
    sal_val = cur(emp["salary"]) if (emp and (can(user, "employees") or emp["user_id"] == user["id"])) else "—"

    t_rows = [([f'<a href="/tasks/{t["id"]}">{esc(t["title"])}</a>', esc(t["status"]), esc(t["priority"]),
                esc(t["due_date"] or "—"), f'{t["progress"]}%'], f'data-href="/tasks/{t["id"]}" class="row-link"') for t in tasks_rows]
    r_rows = [([f'<a href="/requests/{r["id"]}">#{r["id"]}</a>', esc(REQ_TYPE_MAP.get(r["req_type"], r["req_type"])),
                esc(r["title"]), _req_badge(r["status"]), esc(r["created_at"][:16])], f'data-href="/requests/{r["id"]}" class="row-link"') for r in reqs]
    a_rows = [[a["work_date"], esc(a["sname"] or "—"), esc(a["clock_in"] or "—"), esc(a["clock_out"] or "—"),
               f'{num(a["work_hours"])} س', f'{a["late_minutes"]} د', esc(a["status"])] for a in att_rows]
    p_rows = [[p["date"], esc(p["month"]), cur(p["amount"]), esc(p["notes"])] for p in pays]

    type_opts = "".join(f'<option value="{k}">{esc(lbl)}</option>' for k, lbl in REQ_TYPES)
    err_h = f'<div class="msg err"><span>{esc(error)}</span></div>' if error else ""
    body = f"""{err_h}
    <div class="panel">
      <div class="profile-av-box">
        <img id="portal_av_img" class="profile-av-lg" src="{av_src}" alt="{esc(user['username'])}">
        <div style="flex:1;min-width:220px">
          <h3 style="margin-bottom:4px">{esc(emp["name"] if emp else (user.get("display_name") or user["username"]))}</h3>
          <div class="mut" style="font-size:13px">@{esc(user["username"])} · {esc(job_r)} · القسم: {esc(dept)}</div>
          <div class="row" style="margin-top:10px">
            <label class="btn blue sm" style="cursor:pointer">{icon("image", 14)} تغيير الصورة<input type="file" accept="image/png,image/jpeg,image/webp,image/gif" style="display:none" onchange="portalUploadAv(this)"></label>
            <button type="button" class="btn gray sm" onclick="portalRemoveAv()">{icon("trash", 14)} حذف الصورة</button>
            <a class="btn sm" href="/attendance">{icon("clock", 14)} تسجيل حضور / انصراف</a>
          </div>
        </div>
      </div>
    </div>

    <div class="cards">
      <div class="card"><div class="k">رصيد الإجازات المتاح</div><div class="v g">{leave_bal} يوم</div></div>
      <div class="card"><div class="k">المهام النشطة</div><div class="v b">{len(tasks_rows)}</div></div>
      <div class="card"><div class="k">الطلبات المسجلة</div><div class="v y">{len(reqs)}</div></div>
      <div class="card"><div class="k">المرتب الأساسي</div><div class="v g">{sal_val}</div></div>
    </div>

    <div class="grid2">
      <div class="panel">
        <h3>{icon("plus", 18)} تقديم طلب إلكتروني جديد</h3>
        <form method="post" action="/requests/new">
          <div class="grid2">
            <div class="field"><label>نوع الطلب</label><select name="req_type">{type_opts}</select></div>
            <div class="field"><label>عنوان الطلب *</label><input name="title" required placeholder="مثال: إجازة اعتيادية"></div>
            <div class="field"><label>من تاريخ</label><input name="start_date" type="date" value="{today()}"></div>
            <div class="field"><label>إلى تاريخ</label><input name="end_date" type="date" value="{today()}"></div>
            <div class="field"><label>المبلغ (للسلفة إن وجد)</label><input name="amount" type="number" step="any" min="0" value="" placeholder="أدخل المبلغ (اختياري)"></div>
            <div class="field"><label>رقم تليفون جديد (لتحديث البيانات)</label><input name="new_phone" placeholder="اختياري"></div>
          </div>
          <div class="field"><label>التفاصيل / السبب</label><textarea name="details" rows="2"></textarea></div>
          <button class="btn">إرسال الطلب</button>
        </form>
      </div>
      <div class="panel">
        <h3>{icon("list", 18)} مهامي الحالية ({len(tasks_rows)})</h3>
        {table(["المهمة", "الحالة", "الأولوية", "الاستحقاق", "الإنجاز"], t_rows, "لا توجد مهام مسندة حالياً")}
      </div>
    </div>

    <div class="panel"><h3>{icon("inbox", 18)} سجل طلباتي</h3>{table(["#", "النوع", "العنوان", "الحالة", "التاريخ"], r_rows, "لا توجد طلبات")}</div>
    <div class="grid2">
      <div class="panel"><h3>{icon("clock", 18)} سجل الحضور والانصراف</h3>{table(["التاريخ", "الوردية", "دخول", "خروج", "ساعات", "تأخير", "الحالة"], a_rows, "لا يوجد سجل حضور")}</div>
      <div class="panel"><h3>{icon("wallet", 18)} سجل المرتبات</h3>{table(["التاريخ", "الشهر", "المبلغ", "ملاحظات"], p_rows, "لا توجد دفعات مرتب")}</div>
    </div>
    <script>
    function portalUploadAv(inp){{
     var f=inp.files&&inp.files[0];if(!f)return;
     var fd=new FormData();fd.append('action','upload');fd.append('avatar',f);
     fetch('/api/profile/avatar',{{method:'POST',body:fd}}).then(function(r){{return r.json();}}).then(function(d){{
      if(d&&d.ok){{document.getElementById('portal_av_img').src=d.avatar_url+'&t='+Date.now();var sa=document.querySelector('.side-avatar img');if(sa)sa.src=d.avatar_url+'&t='+Date.now();showToast('تم الحفظ','ok');}}
      else{{showToast((d&&d.error)||'Error','err');}}
     }});
    }}
    function portalRemoveAv(){{
     fetch('/api/profile/avatar',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{action:'remove'}})}}).then(function(r){{return r.json();}}).then(function(d){{
      if(d&&d.ok){{document.getElementById('portal_av_img').src=d.avatar_url+'?t='+Date.now();var sa=document.querySelector('.side-avatar img');if(sa)sa.src=d.avatar_url+'?t='+Date.now();showToast('تم الحذف','ok');}}
     }});
    }}
    </script>"""
    return layout("بوابة الموظف", body, user, "/portal", msg, back_url="/", con=con)

# ---------- 2. Digital Employee Requests (/requests) ----------
def requests_page(con, user, status_f="", type_f="", msg="", error=""):
    can_app = can(user, "hr_approvals")
    conds, args = ["COALESCE(r.active,1)=1"], []
    if not can_app:
        conds.append("r.user_id=?"); args.append(user["id"])
    if status_f:
        conds.append("r.status=?"); args.append(status_f)
    if type_f:
        conds.append("r.req_type=?"); args.append(type_f)
    w = (" WHERE " + " AND ".join(conds)) if conds else ""
    rows = con.execute(f"""
        SELECT r.*, u.username, COALESCE(e.name, u.username) emp_name
        FROM employee_requests r JOIN users u ON u.id=r.user_id LEFT JOIN employees e ON e.id=r.employee_id
        {w} ORDER BY r.status='pending' DESC, r.id DESC LIMIT 200
    """, args).fetchall()
    trs = []
    for r in rows:
        can_del_r = can_app or (r["user_id"] == user["id"] and r["status"] == "pending")
        del_r = del_btn(f"/requests/{r['id']}/delete", f"طلب #{r['id']}: {r['title']}", "طلب موظف", "سيتم نقل الطلب إلى سلة المحذوفات.", label="") if can_del_r else ""
        trs.append(([f'<a href="/requests/{r["id"]}">#{r["id"]}</a>', esc(r["emp_name"]),
                  esc(REQ_TYPE_MAP.get(r["req_type"], r["req_type"])), esc(r["title"]),
                  f'{esc(r["start_date"] or "—")} → {esc(r["end_date"] or "—")}',
                  _req_badge(r["status"]), esc(r["created_at"][:16]),
                  f'<span class="row" style="gap:6px;flex-wrap:nowrap"><a class="btn blue sm" href="/requests/{r["id"]}">عرض</a>{del_r}</span>'], f'data-href="/requests/{r["id"]}" class="row-link"'))

    st_opts = '<option value="">كل الحالات</option>' + "".join(f'<option value="{k}"{" selected" if status_f==k else ""}>{lbl}</option>' for k, (_, lbl) in REQ_STATUS_MAP.items())
    tp_opts = '<option value="">كل الأنواع</option>' + "".join(f'<option value="{k}"{" selected" if type_f==k else ""}>{lbl}</option>' for k, lbl in REQ_TYPES)
    new_opts = "".join(f'<option value="{k}">{lbl}</option>' for k, lbl in REQ_TYPES)
    err_h = f'<div class="msg err"><span>{esc(error)}</span></div>' if error else ""
    body = f"""{err_h}
    <div class="panel"><h3>{icon("plus", 18)} تقديم طلب رقمي</h3>
      <form method="post" action="/requests/new"><div class="grid3">
        <div class="field"><label>نوع الطلب</label><select name="req_type">{new_opts}</select></div>
        <div class="field"><label>العنوان *</label><input name="title" required></div>
        <div class="field"><label>المبلغ (اختياري)</label><input name="amount" type="number" step="any" min="0" value="" placeholder="أدخل المبلغ (اختياري)"></div>
        <div class="field"><label>من تاريخ</label><input name="start_date" type="date" value="{today()}"></div>
        <div class="field"><label>إلى تاريخ</label><input name="end_date" type="date" value="{today()}"></div>
        <div class="field"><label>تفاصيل</label><input name="details"></div>
      </div><button class="btn">إرسال الطلب</button></form>
    </div>
    <div class="panel row">
      <form class="row" method="get"><select class="inp" name="status" style="width:auto">{st_opts}</select><select class="inp" name="type" style="width:auto">{tp_opts}</select><button class="btn gray sm">تصفية</button></form>
    </div>"""
    body += table(["#", "الموظف", "النوع", "العنوان", "الفترة", "الحالة", "تاريخ التقديم", ""], trs, "لا توجد طلبات")
    return layout("الطلبات الرقمية للموظفين", body, user, "/requests", msg, back_url="/", con=con)

def request_detail_page(con, user, rid, msg="", error=""):
    r = con.execute("""
        SELECT r.*, u.username, COALESCE(e.name, u.username) emp_name
        FROM employee_requests r JOIN users u ON u.id=r.user_id LEFT JOIN employees e ON e.id=r.employee_id
        WHERE r.id=? AND COALESCE(r.active,1)=1
    """, (rid,)).fetchone()
    if not r:
        return layout("غير موجود", '<div class="msg err">الطلب غير موجود</div>', user, "/requests", back_url="/requests", con=con)
    can_app = can(user, "hr_approvals")
    if not can_app and r["user_id"] != user["id"]:
        return layout("غير مسموح", '<div class="msg err">صفحة غير مسموحة لحسابك</div>', user, "/requests", con=con)
    acts = ""
    if r["status"] == "pending":
        if can_app:
            acts += f"""<div class="panel"><h3>قرار الإدارة</h3>
            <form method="post" action="/requests/{rid}/decide" class="grid2" style="align-items:end">
              <div class="field"><label>ملاحظة / سبب القرار *</label><input name="review_note" required placeholder="موافق / سبب الرفض"></div>
              <div class="row">
                <button class="btn" name="decision" value="approved">{icon("check", 15)} موافقة</button>
                <button class="btn red" name="decision" value="rejected">{icon("close", 15)} رفض</button>
              </div>
            </form></div>"""
        if r["user_id"] == user["id"]:
            acts += f'<form class="inline" method="post" action="/requests/{rid}/cancel" data-confirm="إلغاء الطلب؟"><button class="btn gray">إلغاء الطلب</button></form>'
    del_req = ""
    if can_app or (r["user_id"] == user["id"] and r["status"] == "pending"):
        del_req = del_btn(f"/requests/{rid}/delete", f"طلب #{r['id']}: {r['title']}", "طلب موظف", "سيتم نقل الطلب إلى سلة المحذوفات.")
    err_h = f'<div class="msg err"><span>{esc(error)}</span></div>' if error else ""
    body = f"""{err_h}<div class="panel">
      <h3>{icon("inbox", 18)} طلب #{r["id"]} — {esc(r["title"])} {_req_badge(r["status"])}</h3>
      <div class="detail-grid">
        <div class="detail-kv"><div class="dk">الموظف</div><div class="dv">{esc(r["emp_name"])} (@{esc(r["username"])})</div></div>
        <div class="detail-kv"><div class="dk">النوع</div><div class="dv">{esc(REQ_TYPE_MAP.get(r["req_type"], r["req_type"]))}</div></div>
        <div class="detail-kv"><div class="dk">الفترة</div><div class="dv">{esc(r["start_date"] or "—")} → {esc(r["end_date"] or "—")}</div></div>
        <div class="detail-kv"><div class="dk">المبلغ</div><div class="dv">{cur(r["amount"]) if r["amount"] else "—"}</div></div>
        <div class="detail-kv"><div class="dk">المراجع</div><div class="dv">{esc(r["reviewer_name"] or "—")} ({esc(r["reviewed_at"] or "—")})</div></div>
        <div class="detail-kv"><div class="dk">ملاحظة المراجعة</div><div class="dv">{esc(r["review_note"] or "—")}</div></div>
      </div>
      <div class="detail-kv" style="margin-bottom:14px"><div class="dk">التفاصيل</div><div class="dv">{esc(r["details"] or "—")}</div></div>
      <div class="row"><a class="btn gray" href="/requests">العودة للطلبات</a> {del_req}</div>
    </div>{acts}"""
    return layout(f"تفاصيل الطلب #{r['id']}", body, user, "/requests", msg, back_url="/requests", con=con)

# ---------- 3. Shift Scheduling (/shifts) ----------
def shifts_page(con, user, msg="", error=""):
    can_m = can(user, "shifts_manage")
    shifts = con.execute("SELECT * FROM shifts WHERE active=1 ORDER BY id").fetchall()
    emps = con.execute("SELECT * FROM employees WHERE active=1 ORDER BY name").fetchall()
    assigns = con.execute("""
        SELECT sa.*, e.name ename, s.name sname, s.start_time, s.end_time
        FROM shift_assignments sa
        JOIN employees e ON e.id=sa.employee_id
        JOIN shifts s ON s.id=sa.shift_id
        ORDER BY sa.effective_from DESC, sa.id DESC LIMIT 100
    """).fetchall()
    # Compliance report (last 30d)
    comp = con.execute("""
        SELECT e.name ename, COUNT(a.id) days_cnt, SUM(CASE WHEN a.late_minutes>0 THEN 1 ELSE 0 END) late_cnt,
               COALESCE(SUM(a.work_hours),0) hrs
        FROM employees e LEFT JOIN attendance_logs a ON a.employee_id=e.id AND a.work_date>=date('now','-30 day')
        WHERE e.active=1 GROUP BY e.id ORDER BY e.name
    """).fetchall()
    s_opts = ("".join(f'<option value="{s["id"]}">{esc(s["name"])} ({s["start_time"]}-{s["end_time"]})</option>' for s in shifts)) or '<option value="">-- لا توجد ورديات --</option>'
    e_opts = ("".join(f'<option value="{e["id"]}">{esc(e["name"])}</option>' for e in emps)) or '<option value="">-- لا يوجد موظفون بعد --</option>'
    err_h = f'<div class="msg err"><span>{esc(error)}</span></div>' if error else ""
    forms_html = ""
    if can_m:
        forms_html = f"""<div class="grid2">
        <div class="panel"><h3>{icon("clock", 18)} إنشاء وردية جديدة</h3>
          <form method="post" action="/shifts/new"><div class="grid2">
            <div class="field"><label>اسم الوردية *</label><input name="name" required placeholder="الوردية المسائية"></div>
            <div class="field"><label>فترة السماح (دقيقة)</label><input name="grace_minutes" type="number" min="0" value="" placeholder="15"></div>
            <div class="field"><label>بداية العمل</label><input name="start_time" type="time" value="09:00" required></div>
            <div class="field"><label>نهاية العمل</label><input name="end_time" type="time" value="17:00" required></div>
          </div>
          <div class="field"><label>أيام العمل (0=إثنين .. 6=أحد)</label><input name="work_days" value="0,1,2,3,4,6"></div>
          <button class="btn">حفظ الوردية</button></form>
        </div>
        <div class="panel"><h3>{icon("users", 18)} تعيين موظف لوردية (مع كشف التعارض)</h3>
          <form method="post" action="/shifts/assign"><div class="grid2">
            <div class="field"><label>الموظف *</label><select name="employee_id" required>{e_opts}</select></div>
            <div class="field"><label>الوردية *</label><select name="shift_id" required>{s_opts}</select></div>
            <div class="field"><label>من تاريخ *</label><input name="effective_from" type="date" value="{today()}" required></div>
            <div class="field"><label>إلى تاريخ (اختياري)</label><input name="effective_to" type="date"></div>
          </div>
          <div class="field"><label>ملاحظات</label><input name="notes"></div>
          <button class="btn blue">تعيين الوردية</button></form>
        </div></div>"""
    s_rows = [[
        esc(s["name"]), esc(s["start_time"]), esc(s["end_time"]), f'{s["grace_minutes"]} دقيقة', esc(s["work_days"]),
        del_btn(f"/shifts/{s['id']}/delete", s["name"], "وردية", "سيتم أرشفة الوردية وإخفاؤها من التعيينات الجديدة.", "أرشفة", label="") if can_m else ""
    ] for s in shifts]
    a_rows = [[
        esc(a["ename"]), esc(a["sname"]), f'{a["start_time"]} - {a["end_time"]}', esc(a["effective_from"]), esc(a["effective_to"] or "مستمر"), esc(a["notes"]),
        del_btn(f"/shifts/assignments/{a['id']}/delete", f"{a['ename']} - {a['sname']}", "تعيين وردية", "سيتم إلغاء تعيين الوردية للموظف نهائياً.", "حذف نهائي لا يمكن التراجع عنه", label="") if can_m else ""
    ] for a in assigns]
    c_rows = [[esc(c["ename"]), str(c["days_cnt"] or 0), str(c["late_cnt"] or 0), f'{round(c["hrs"] or 0, 1)} س'] for c in comp]
    body = f"""{err_h}{forms_html}
    <div class="panel"><h3>الورديات المعرفة</h3>{table(["الاسم", "من", "إلى", "السماح", "الأيام", ""], s_rows, "لا توجد ورديات")}</div>
    <div class="panel"><h3>جدول تعيينات الموظفين</h3>{table(["الموظف", "الوردية", "المواعيد", "من", "إلى", "ملاحظات", ""], a_rows, "لا توجد تعيينات")}</div>
    <div class="panel"><h3>تقرير الالتزام بالورديات (آخر 30 يوم)</h3>{table(["الموظف", "أيام الحضور", "مرات التأخير", "إجمالي الساعات"], c_rows, "لا توجد بيانات")}</div>"""
    return layout("جدولة الورديات", body, user, "/shifts", msg, back_url="/", con=con)

# ---------- 4. Smart Attendance (/attendance) ----------
def attendance_page(con, user, msg="", error=""):
    emp = _user_emp(con, user)
    can_app = can(user, "hr_approvals")
    emps = con.execute("SELECT id, name, pin_code FROM employees WHERE active=1 ORDER BY name").fetchall()
    if can_app:
        logs = con.execute("""
            SELECT a.*, e.name ename, s.name sname FROM attendance_logs a
            JOIN employees e ON e.id=a.employee_id LEFT JOIN shifts s ON s.id=a.shift_id
            ORDER BY a.work_date DESC, a.id DESC LIMIT 120
        """).fetchall()
        corrs = con.execute("""
            SELECT ac.*, e.name ename FROM attendance_corrections ac
            JOIN employees e ON e.id=ac.employee_id ORDER BY ac.status='pending' DESC, ac.id DESC LIMIT 50
        """).fetchall()
    else:
        eid = emp["id"] if emp else -1
        logs = con.execute("""
            SELECT a.*, e.name ename, s.name sname FROM attendance_logs a
            JOIN employees e ON e.id=a.employee_id LEFT JOIN shifts s ON s.id=a.shift_id
            WHERE a.employee_id=? ORDER BY a.work_date DESC, a.id DESC LIMIT 60
        """, (eid,)).fetchall()
        corrs = con.execute("""
            SELECT ac.*, e.name ename FROM attendance_corrections ac
            JOIN employees e ON e.id=ac.employee_id WHERE ac.employee_id=? ORDER BY ac.id DESC LIMIT 30
        """, (eid,)).fetchall()

    qr_token = db.qr_payload(con, "P", emp["id"]) if emp else ""
    l_rows = [[a["work_date"], esc(a["ename"]), esc(a["sname"] or "—"), esc(a["clock_in"] or "—"), esc(a["clock_out"] or "—"),
               f'{num(a["work_hours"])} س', f'{a["late_minutes"]} د', f'{a["early_leave_minutes"]} د', f'{a["overtime_minutes"]} د',
               esc(a["method"]), esc(a["modified_by"] or "—"),
               del_btn(f"/attendance/{a['id']}/delete", f"{a['ename']} ({a['work_date']})", "سجل حضور", "سيتم حذف سجل الحضور نهائياً.", "حذف نهائي لا يمكن التراجع عنه", label="") if can_app else ""] for a in logs]
    c_rows = []
    for c in corrs:
        act = ""
        if can_app and c["status"] == "pending":
            act = (f'<form class="inline" method="post" action="/attendance/corrections/{c["id"]}/decide">'
                   f'<button class="btn sm" name="decision" value="approved">قبول</button> '
                   f'<button class="btn red sm" name="decision" value="rejected">رفض</button></form>')
        c_rows.append([esc(c["ename"]), c["work_date"], f'{c["req_clock_in"]} → {c["req_clock_out"]}', esc(c["reason"]), _req_badge(c["status"]), act])

    emp_sel = ("".join(f'<option value="{e["id"]}">{esc(e["name"])}</option>' for e in emps) if can_app else (f'<option value="{emp["id"]}">{esc(emp["name"])}</option>' if emp else "")) or '<option value="">-- لا يوجد موظفون بعد --</option>'
    err_h = f'<div class="msg err"><span>{esc(error)}</span></div>' if error else ""
    body = f"""{err_h}
    <div class="grid2">
      <div class="panel">
        <h3>{icon("clock", 18)} تسجيل الحضور والانصراف الذكي</h3>
        {'<div class="mut" style="margin-bottom:8px">حسابك غير مربوط بملف موظف؛ اطلب من المدير ربطه أو اختر الموظف إن كنت مخولاً.</div>' if not emp and not can_app else ''}
        <form method="post" action="/attendance/punch">
          <div class="grid2">
            <div class="field"><label>الموظف</label><select name="employee_id" required>{emp_sel}</select></div>
            <div class="field"><label>رمز PIN (اختياري للتحقق)</label><input name="pin_code" type="password" placeholder="أدخل PIN الموظف إن كان مفعلاً"></div>
          </div>
          <div class="row">
            <button class="btn" name="action" value="in">{icon("check", 15)} تسجيل حضور (Clock In)</button>
            <button class="btn blue" name="action" value="out">{icon("logout", 15)} تسجيل انصراف (Clock Out)</button>
          </div>
        </form>
      </div>
      <div class="panel">
        <h3>{icon("edit", 18)} طلب تصحيح حضور / انصراف</h3>
        <form method="post" action="/attendance/correct">
          <div class="grid3">
            <div class="field"><label>التاريخ</label><input name="work_date" type="date" value="{today()}" required></div>
            <div class="field"><label>وقت الحضور</label><input name="req_clock_in" type="time" required></div>
            <div class="field"><label>وقت الانصراف</label><input name="req_clock_out" type="time" required></div>
          </div>
          <div class="field"><label>سبب التصحيح *</label><input name="reason" required placeholder="نسيان البصمة / مأمورية خارجية"></div>
          <button class="btn orange sm">إرسال طلب التصحيح</button>
        </form>
      </div>
    </div>
    <div class="panel"><h3>سجل الحضور وساعات العمل</h3>{table(["التاريخ", "الموظف", "الوردية", "دخول", "خروج", "ساعات العمل", "تأخير", "انصراف مبكر", "إضافي", "الطريقة", "تعديل بواسطة", ""], l_rows, "لا توجد سجلات حضور")}</div>
    <div class="panel"><h3>طلبات تصحيح الحضور</h3>{table(["الموظف", "التاريخ", "الأوقات المطلوبة", "السبب", "الحالة", ""], c_rows, "لا توجد طلبات تصحيح")}</div>"""
    return layout("الحضور والانصراف الذكي", body, user, "/attendance", msg, back_url="/", con=con)

# ---------- 5. Employee Performance & Goals/KPIs (/performance, /goals) ----------
def compute_employee_metrics(con, emp_row, month_prefix):
    uid = emp_row["user_id"]
    eid = emp_row["id"]
    uname = ""
    if uid:
        ur = con.execute("SELECT username FROM users WHERE id=?", (uid,)).fetchone()
        uname = ur["username"] if ur else ""
    sales_row = con.execute("""
        SELECT COALESCE(SUM(total),0) tot, COUNT(*) cnt, COUNT(DISTINCT party_id) cl_cnt
        FROM invoices WHERE kind='sale' AND status NOT IN ('returned','cancelled')
          AND created_by=? AND date LIKE ?
    """, (uname, month_prefix + "%")).fetchone() if uname else {"tot": 0, "cnt": 0, "cl_cnt": 0}
    coll_row = con.execute("""
        SELECT COALESCE(SUM(p.amount),0) col FROM payments p
        JOIN invoices v ON v.id=p.invoice_id
        WHERE p.direction='collect' AND v.created_by=? AND p.date LIKE ?
    """, (uname, month_prefix + "%")).fetchone() if uname else {"col": 0}
    t_row = con.execute("""
        SELECT COUNT(*) tot,
               SUM(CASE WHEN status='completed' THEN 1 ELSE 0 END) done,
               SUM(CASE WHEN status NOT IN ('completed','cancelled') AND due_date!='' AND due_date<? THEN 1 ELSE 0 END) overdue
        FROM tasks WHERE COALESCE(active,1)=1 AND assigned_to=?
    """, (today(), uid)).fetchone() if uid else {"tot": 0, "done": 0, "overdue": 0}
    att_row = con.execute("""
        SELECT COUNT(*) days, COALESCE(SUM(work_hours),0) hrs,
               SUM(CASE WHEN late_minutes>0 THEN 1 ELSE 0 END) lates,
               SUM(CASE WHEN status='absent' THEN 1 ELSE 0 END) absents
        FROM attendance_logs WHERE employee_id=? AND work_date LIKE ?
    """, (eid, month_prefix + "%")).fetchone()
    task_rate = round(100.0 * (t_row["done"] or 0) / t_row["tot"], 1) if (t_row["tot"] or 0) > 0 else 100.0
    att_days = att_row["days"] or 0
    att_rate = round(max(0.0, 100.0 - ((att_row["lates"] or 0) * 5 + (att_row["absents"] or 0) * 15)), 1) if att_days else 0.0
    return {
        "sales_total": float(sales_row["tot"] or 0),
        "invoices_count": int(sales_row["cnt"] or 0),
        "clients_handled": int(sales_row["cl_cnt"] or 0),
        "collected_total": float(coll_row["col"] or 0),
        "tasks_total": int(t_row["tot"] or 0),
        "tasks_done": int(t_row["done"] or 0),
        "tasks_overdue": int(t_row["overdue"] or 0),
        "task_rate": task_rate,
        "work_hours": round(float(att_row["hrs"] or 0), 1),
        "att_days": int(att_days),
        "lates": int(att_row["lates"] or 0),
        "absents": int(att_row["absents"] or 0),
        "attendance_rate": att_rate,
    }

def compute_employee_kpi_summary(con, emp_row, month_prefix, configs=None, goals_by_emp=None):
    """Compute weighted KPI score and goal progress from real DB records."""
    if configs is None:
        configs = {r["role_key"]: r for r in con.execute("SELECT * FROM kpi_role_configs").fetchall()}
    if goals_by_emp is None:
        goals = con.execute("SELECT * FROM employee_goals WHERE COALESCE(active,1)=1 AND period_key=?", (month_prefix,)).fetchall()
        goals_by_emp = {}
        for g in goals:
            goals_by_emp.setdefault(g["employee_id"], []).append(g)
    m = compute_employee_metrics(con, emp_row, month_prefix)
    jr = (emp_row["job_role"] if "job_role" in emp_row.keys() and emp_row["job_role"] else "sales")
    cfg = configs.get(jr) or configs.get("sales")
    weights = json.loads(cfg["weights_json"]) if cfg else {"tasks": 50, "attendance": 50}
    emp_goals = goals_by_emp.get(emp_row["id"], [])
    sales_target = next((g["target_value"] for g in emp_goals if g["kpi_key"] == "sales_total" and g["target_value"] > 0), 0)
    sales_ach = min(100.0, 100.0 * m["sales_total"] / sales_target) if sales_target else (100.0 if m["sales_total"] > 0 else 0.0)
    col_ach = min(100.0, 100.0 * m["collected_total"] / max(m["sales_total"], 1)) if m["sales_total"] > 0 else 0.0
    comp_map = {
        "sales": sales_ach,
        "collections": col_ach,
        "tasks": m["task_rate"],
        "attendance": m["attendance_rate"] if m["att_days"] > 0 else 100.0,
        "invoices": min(100.0, m["invoices_count"] * 10.0),
    }
    w_sum = sum(weights.values()) or 1
    score = round(sum(comp_map.get(k, 0) * w for k, w in weights.items()) / w_sum, 1)
    goals_achieved = 0
    for gl in emp_goals:
        act_v = float(m.get(gl["kpi_key"], 0) or 0)
        if gl["target_value"] and act_v >= float(gl["target_value"]):
            goals_achieved += 1
    return {
        "job_role": jr,
        "role_label": cfg["label"] if cfg else jr,
        "metrics": m,
        "sales_target": sales_target,
        "sales_ach": round(sales_ach, 1),
        "score": score,
        "goals_total": len(emp_goals),
        "goals_achieved": goals_achieved,
    }


def performance_page(con, user, month=""):
    month = month or today()[:7]
    emps = con.execute("SELECT * FROM employees WHERE active=1 ORDER BY name").fetchall()
    configs = {r["role_key"]: r for r in con.execute("SELECT * FROM kpi_role_configs").fetchall()}
    goals = con.execute("SELECT * FROM employee_goals WHERE COALESCE(active,1)=1 AND period_key=?", (month,)).fetchall()
    goals_by_emp = {}
    for g in goals:
        goals_by_emp.setdefault(g["employee_id"], []).append(g)

    rows_data = []
    for e in emps:
        ks = compute_employee_kpi_summary(con, e, month, configs=configs, goals_by_emp=goals_by_emp)
        rows_data.append((e, ks["job_role"], ks["role_label"], ks["metrics"], ks["sales_target"], ks["sales_ach"], ks["score"]))

    rows_data.sort(key=lambda x: x[6], reverse=True)
    trs = []
    for rank, (e, jr, jlbl, m, stgt, sach, score) in enumerate(rows_data, 1):
        allowed_metrics = json.loads(configs[jr]["metrics_json"]) if jr in configs else ["task_rate", "attendance_rate"]
        sales_cell = cur(m["sales_total"]) if "sales_total" in allowed_metrics else '<span class="mut">غير مرتبط بالدور</span>'
        col_cell = cur(m["collected_total"]) if "collected_total" in allowed_metrics else '<span class="mut">غير مرتبط بالدور</span>'
        trs.append([
            f'#{rank}',
            f'<a href="/employees/{e["id"]}">{esc(e["name"])}</a><div class="mut" style="font-size:11px">{esc(jlbl)}</div>',
            sales_cell,
            str(m["invoices_count"]),
            col_cell,
            f'{m["tasks_done"]}/{m["tasks_total"]} ({m["task_rate"]}%)',
            f'{m["work_hours"]} س · {m["lates"]} تأخير',
            f'{sach}%' if stgt else '—',
            f'<span class="tag {"g" if score>=75 else ("y" if score>=50 else "r")}">{score}%</span>',
        ])
    top_emp = rows_data[0][0]["name"] if rows_data else "—"
    avg_score = round(sum(x[6] for x in rows_data) / len(rows_data), 1) if rows_data else 0
    body = f"""<div class="panel row" style="justify-content:space-between">
      <form class="row" method="get"><input type="month" name="month" value="{esc(month)}"><button class="btn gray sm">عرض الشهر</button></form>
      <a class="btn blue sm" href="/goals">{icon("trend", 15)} الأهداف وإعدادات KPIs</a>
    </div>
    <div class="cards">
      <div class="card"><div class="k">متوسط الأداء العام</div><div class="v b">{avg_score}%</div></div>
      <div class="card"><div class="k">الأعلى أداءً هذا الشهر</div><div class="v g">{esc(top_emp)}</div></div>
      <div class="card"><div class="k">عدد الموظفين المقيمين</div><div class="v b">{len(rows_data)}</div></div>
    </div>
    <div class="panel"><h3>{icon("trophy", 18)} لوحة أداء الموظفين والمقارنة ({esc(month)})</h3>
    {table(["الترتيب", "الموظف والدور", "المبيعات", "الفواتير", "التحصيلات", "إنجاز المهام", "الحضور والساعات", "تحقيق الهدف", "نقاط الأداء"], trs, "لا يوجد موظفون بعد")}
    </div>"""
    return layout("أداء الموظفين", body, user, "/performance", back_url="/", con=con)

def goals_page(con, user, msg="", error=""):
    can_m = can(user, "goals_manage")
    emps = con.execute("SELECT * FROM employees WHERE active=1 ORDER BY name").fetchall()
    configs = con.execute("SELECT * FROM kpi_role_configs ORDER BY role_key").fetchall()
    goals = con.execute("""
        SELECT g.*, COALESCE(e.name, 'القسم: ' || g.department) target_name
        FROM employee_goals g LEFT JOIN employees e ON e.id=g.employee_id
        WHERE COALESCE(g.active,1)=1
        ORDER BY g.period_key DESC, g.id DESC LIMIT 100
    """).fetchall()
    emp_map = {e["id"]: e for e in emps}
    trs = []
    for g in goals:
        actual = 0.0
        if g["employee_id"] and g["employee_id"] in emp_map:
            m = compute_employee_metrics(con, emp_map[g["employee_id"]], g["period_key"][:7])
            actual = float(m.get(g["kpi_key"], 0))
        pct = round(min(100.0, 100.0 * actual / g["target_value"]), 1) if g["target_value"] else 0.0
        trs.append([
            esc(g["target_name"]), esc(g["title"]), esc(g["period_type"]), esc(g["period_key"]),
            money(g["target_value"]), money(actual),
            f'<span class="tag {"g" if pct>=80 else ("y" if pct>=50 else "r")}">{pct}%</span>',
            del_btn(f"/goals/{g['id']}/delete", g["title"], "هدف KPI", "سيتم نقل الهدف إلى سلة المحذوفات.", label="") if can_m else "",
        ])
    e_opts = '<option value="">-- هدف لقسم --</option>' + "".join(f'<option value="{e["id"]}">{esc(e["name"])}</option>' for e in emps)
    err_h = f'<div class="msg err"><span>{esc(error)}</span></div>' if error else ""
    create_form = ""
    if can_m:
        create_form = f"""<div class="panel"><h3>{icon("plus", 18)} إضافة هدف شهري / ربع سنوي</h3>
        <form method="post" action="/goals/new"><div class="grid3">
          <div class="field"><label>الموظف (اختياري)</label><select name="employee_id">{e_opts}</select></div>
          <div class="field"><label>القسم (إن لم يُحدد موظف)</label><input name="department" placeholder="المبيعات"></div>
          <div class="field"><label>الفترة</label><select name="period_type"><option value="monthly">شهري</option><option value="quarterly">ربع سنوي</option></select></div>
          <div class="field"><label>مفتاح الفترة</label><input name="period_key" value="{today()[:7]}" required></div>
          <div class="field"><label>مؤشر الأداء KPI</label><select name="kpi_key">
            <option value="sales_total">إجمالي المبيعات</option><option value="collected_total">إجمالي التحصيلات</option>
            <option value="invoices_count">عدد الفواتير</option><option value="task_rate">نسبة إنجاز المهام %</option>
            <option value="attendance_rate">نسبة الالتزام بالحضور %</option>
          </select></div>
          <div class="field"><label>اسم الهدف *</label><input name="title" required placeholder="تحقيق مبيعات 50,000"></div>
          <div class="field"><label>القيمة المستهدفة *</label><input name="target_value" type="number" step="any" min="0" value="" placeholder="أدخل القيمة المستهدفة" required></div>
        </div><button class="btn">حفظ الهدف</button></form></div>"""
    cfg_rows = [[esc(c["role_key"]), esc(c["label"]), esc(c["weights_json"]), esc(c["metrics_json"])] for c in configs]
    body = f"""{err_h}{create_form}
    <div class="panel"><h3>الأهداف ومؤشرات الأداء</h3>{table(["الموظف / القسم", "الهدف", "النوع", "الفترة", "المستهدف", "الفعلي", "التحقيق", ""], trs, "لا توجد أهداف محددة بعد")}</div>
    <div class="panel"><h3>معايير الأداء حسب الدور الوظيفي</h3>{table(["المفتاح", "الدور", "الأوزان", "المؤشرات الفعالة"], cfg_rows)}</div>"""
    return layout("الأهداف ومؤشرات الأداء", body, user, "/goals", msg, back_url="/performance", con=con)
