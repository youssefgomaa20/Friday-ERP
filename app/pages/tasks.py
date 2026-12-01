# -*- coding: utf-8 -*-
"""إدارة المهام ولوحة Kanban مع السحب والإفلات والمهام الفرعية والتعليقات والمرفقات"""
from ui import layout, table, esc, icon, del_btn, bulk_toolbar
from db import today, can

TASK_STATUSES = [
    ("todo", "قيد الانتظار", "b"),
    ("in_progress", "جاري التنفيذ", "y"),
    ("review", "تحت المراجعة", "p"),
    ("completed", "مكتملة", "g"),
    ("cancelled", "ملغاة", "r"),
]
TASK_STATUS_MAP = {k: (lbl, cls) for k, lbl, cls in TASK_STATUSES}
PRIO_MAP = {"urgent": ("عاجلة", "r"), "high": ("عالية", "y"), "medium": ("متوسطة", "b"), "low": ("منخفضة", "g")}

def _task_badge(st):
    lbl, cls = TASK_STATUS_MAP.get(st, (st, "b"))
    return f'<span class="tag {cls}">{esc(lbl)}</span>'

def _prio_badge(pr):
    lbl, cls = PRIO_MAP.get(pr, (pr, "b"))
    return f'<span class="tag {cls}">{esc(lbl)}</span>'

def tasks_page(con, user, view="kanban", status_f="", msg="", error=""):
    can_m = can(user, "tasks_manage")
    conds, args = ["COALESCE(t.active,1)=1"], []
    if not can_m:
        conds.append("(t.assigned_to=? OR t.created_by=?)")
        args += [user["id"], user["id"]]
    if status_f:
        conds.append("t.status=?"); args.append(status_f)
    w = " WHERE " + " AND ".join(conds)
    tasks = con.execute(f"""
        SELECT t.*, COALESCE(NULLIF(u.display_name,''), u.username, '—') assignee_name
        FROM tasks t LEFT JOIN users u ON u.id=t.assigned_to
        {w} ORDER BY t.due_date='', t.due_date ASC, t.id DESC LIMIT 200
    """, args).fetchall()
    users_rows = con.execute("SELECT id, username, COALESCE(NULLIF(display_name,''), username) dn FROM users ORDER BY dn").fetchall()
    u_opts = '<option value="">-- غير معين --</option>' + "".join(f'<option value="{u2["id"]}">{esc(u2["dn"])}</option>' for u2 in users_rows)

    t_today = today()
    overdue_cnt = sum(1 for t in tasks if t["status"] not in ("completed", "cancelled") and t["due_date"] and t["due_date"] < t_today)
    done_cnt = sum(1 for t in tasks if t["status"] == "completed")
    rate = round(100.0 * done_cnt / len(tasks), 1) if tasks else 0.0

    # Kanban Board HTML
    cols_html = []
    for st_k, st_lbl, _ in TASK_STATUSES:
        col_tasks = [t for t in tasks if t["status"] == st_k]
        cards_h = []
        for t in col_tasks:
            is_od = (t["status"] not in ("completed", "cancelled") and t["due_date"] and t["due_date"] < t_today)
            od_tag = '<span class="tag r">متأخرة</span>' if is_od else ""
            can_drag = can_m or t["assigned_to"] == user["id"]
            can_del_t = can_m or t["created_by"] == user["id"]
            kdel = del_btn(f"/tasks/{t['id']}/delete", t["title"], "مهمة", "سيتم نقل المهمة إلى سلة المحذوفات.", label="") if can_del_t else ""
            cards_h.append(
                f'<div class="kcard" draggable="{"true" if can_drag else "false"}" data-task-id="{t["id"]}">'
                f'<div class="row" style="justify-content:space-between;margin-bottom:6px"><span>{_prio_badge(t["priority"])} {od_tag}</span>{kdel}</div>'
                f'<a href="/tasks/{t["id"]}" style="font-weight:700;font-size:13.8px;display:block;margin-bottom:5px">{esc(t["title"])}</a>'
                f'<div class="mut" style="font-size:11.5px">{esc(t["assignee_name"])} · {esc(t["due_date"] or "—")}</div>'
                f'<div class="prog-track" style="height:6px;margin-top:6px"><div class="prog-fill" style="width:{t["progress"]}%;background:linear-gradient(90deg,var(--acc),var(--acc2))"></div></div>'
                f'</div>'
            )
        cols_html.append(
            f'<div class="kcol" data-status="{st_k}">'
            f'<div class="kcol-head"><b>{esc(st_lbl)}</b><span class="tag b">{len(col_tasks)}</span></div>'
            f'<div class="kcol-body">{"".join(cards_h) or "<div class=mut style=font-size:12px>—</div>"}</div></div>'
        )
    kanban_html = f'<div class="kanban-board" id="kanbanboard">{"".join(cols_html)}</div>'

    trs = []
    for t in tasks:
        can_del_t = can_m or t["created_by"] == user["id"]
        chk_t = f'<input type="checkbox" class="bulk-chk" data-bulk-group="tasks" value="{t["id"]}">' if can_del_t else ""
        del_t = del_btn(f"/tasks/{t['id']}/delete", t["title"], "مهمة", "سيتم نقل المهمة إلى سلة المحذوفات.") if can_del_t else ""
        trs.append(([
            chk_t,
            f'<a href="/tasks/{t["id"]}">#{t["id"]} {esc(t["title"])}</a>', esc(t["assignee_name"]),
            _prio_badge(t["priority"]), _task_badge(t["status"]), f'{t["progress"]}%',
            (f'<span class="tag r">{esc(t["due_date"])}</span>' if (t["status"] not in ("completed","cancelled") and t["due_date"] and t["due_date"] < t_today) else esc(t["due_date"] or "—")),
            del_t,
        ], f'data-href="/tasks/{t["id"]}" class="row-link"'))
    chk_hdr_t = ("__raw__", '<input type="checkbox" class="bulk-all" data-bulk-group="tasks" title="تحديد الكل">')
    list_html = bulk_toolbar("/tasks/bulk-delete", "مهام", "سيتم نقل المهام المحددة إلى سلة المحذوفات.", "نعم — قابل للاستعادة من مركز الاسترداد", table_id="tasks") + table([chk_hdr_t, "المهمة", "المسؤول", "الأولوية", "الحالة", "الإنجاز", "الاستحقاق", ""], trs, "لا توجد مهام")

    create_panel = ""
    if can_m or True:
        # Employees can create personal/self tasks if assigned to themselves; managers can assign anyone
        assign_field = f'<div class="field"><label>تعيين إلى</label><select name="assigned_to">{u_opts}</select></div>' if can_m else f'<input type="hidden" name="assigned_to" value="{user["id"]}">'
        create_panel = f"""<div class="panel"><h3>{icon("plus", 18)} إنشاء مهمة جديدة</h3>
        <form method="post" action="/tasks/new"><div class="grid3">
          <div class="field"><label>عنوان المهمة *</label><input name="title" required></div>
          <div class="field"><label>الأولوية</label><select name="priority"><option value="medium">متوسطة</option><option value="high">عالية</option><option value="urgent">عاجلة</option><option value="low">منخفضة</option></select></div>
          {assign_field}
          <div class="field"><label>تاريخ البدء</label><input name="start_date" type="date" value="{today()}"></div>
          <div class="field"><label>تاريخ الاستحقاق</label><input name="due_date" type="date"></div>
          <div class="field"><label>الفريق / القسم</label><input name="team_label" placeholder="المبيعات / المخازن"></div>
        </div>
        <div class="field"><label>الوصف</label><textarea name="description" rows="2"></textarea></div>
        <button class="btn">إنشاء المهمة</button></form></div>"""

    err_h = f'<div class="msg err"><span>{esc(error)}</span></div>' if error else ""
    body = f"""{err_h}
    <div class="cards">
      <div class="card"><div class="k">إجمالي المهام</div><div class="v b">{len(tasks)}</div></div>
      <div class="card"><div class="k">المكتملة</div><div class="v g">{done_cnt} ({rate}%)</div></div>
      <div class="card"><div class="k">المتأخرة</div><div class="v r">{overdue_cnt}</div></div>
    </div>
    {create_panel}
    <div class="panel row" style="justify-content:space-between">
      <span class="tabbar">
        <a class="btn {'blue' if view=='kanban' else 'gray'} sm" href="/tasks?view=kanban">لوحة Kanban</a>
        <a class="btn {'blue' if view=='list' else 'gray'} sm" href="/tasks?view=list">عرض الجدول</a>
      </span>
      {'<form class="inline" method="post" action="/tasks/remind-overdue"><button class="btn orange sm">إرسال تذكير للمهام المتأخرة</button></form>' if can_m else ''}
    </div>
    {kanban_html if view == 'kanban' else list_html}
    <script>
    (function(){{
     var dragId=null;
     document.querySelectorAll('.kcard[draggable=true]').forEach(function(c){{
      c.addEventListener('dragstart',function(){{dragId=c.dataset.taskId;c.style.opacity='.5';}});
      c.addEventListener('dragend',function(){{c.style.opacity='1';}});
     }});
     document.querySelectorAll('.kcol').forEach(function(col){{
      col.addEventListener('dragover',function(e){{e.preventDefault();col.classList.add('kdrop');}});
      col.addEventListener('dragleave',function(){{col.classList.remove('kdrop');}});
      col.addEventListener('drop',function(e){{
       e.preventDefault();col.classList.remove('kdrop');
       if(!dragId)return;
       var st=col.dataset.status;
       fetch('/api/tasks/'+dragId+'/status',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{status:st}})}})
        .then(function(r){{return r.json();}})
        .then(function(d){{if(d&&d.ok)location.reload(); else showToast((d&&d.error)||'Error','err');}});
      }});
     }});
    }})();
    </script>"""
    return layout("إدارة المهام", body, user, "/tasks", msg, back_url="/", con=con)

def task_detail_page(con, user, tid, msg="", error=""):
    t = con.execute("""
        SELECT t.*, COALESCE(NULLIF(u.display_name,''), u.username, '—') assignee_name,
               COALESCE(NULLIF(uc.display_name,''), uc.username, '—') creator_name
        FROM tasks t LEFT JOIN users u ON u.id=t.assigned_to LEFT JOIN users uc ON uc.id=t.created_by
        WHERE t.id=?
    """, (tid,)).fetchone()
    if not t:
        return layout("غير موجود", '<div class="msg err">المهمة غير موجودة</div>', user, "/tasks", back_url="/tasks", con=con)
    can_m = can(user, "tasks_manage")
    if not can_m and t["assigned_to"] != user["id"] and t["created_by"] != user["id"]:
        return layout("غير مسموح", '<div class="msg err">صفحة غير مسموحة لحسابك</div>', user, "/tasks", con=con)

    subs = con.execute("SELECT * FROM task_subtasks WHERE task_id=? ORDER BY id", (tid,)).fetchall()
    comms = con.execute("SELECT * FROM task_comments WHERE task_id=? ORDER BY id DESC", (tid,)).fetchall()
    atts = con.execute("SELECT * FROM task_attachments WHERE task_id=? ORDER BY id DESC", (tid,)).fetchall()

    can_edit_t = can_m or t["created_by"] == user["id"]
    st_opts = "".join(f'<option value="{k}"{" selected" if t["status"]==k else ""}>{lbl}</option>' for k, lbl, _ in TASK_STATUSES)
    sub_html = "".join(
        f'<div class="row" style="justify-content:space-between;padding:7px 10px;border:1px solid var(--line);border-radius:10px;margin-bottom:6px">'
        f'<span style="text-decoration:{"line-through" if s["done"] else "none"}">{"✓ " if s["done"] else "○ "}{esc(s["title"])}</span>'
        f'<span class="row"><form class="inline" method="post" action="/tasks/{tid}/subtasks/{s["id"]}/toggle"><button class="btn gray sm">{"إلغاء" if s["done"] else "إنجاز"}</button></form>'
        + (del_btn(f"/tasks/{tid}/subtasks/{s['id']}/delete", s["title"], "مهمة فرعية", "سيتم حذف المهمة الفرعية نهائياً.", "حذف نهائي لا يمكن التراجع عنه", label="") if can_edit_t else "")
        + '</span></div>'
        for s in subs
    ) or '<div class="mut">لا توجد مهام فرعية</div>'
    comm_html = "".join(
        f'<div class="tl-item"><div class="row" style="justify-content:space-between"><b>{esc(c["username"])}</b>'
        f'<span class="row"><span class="mut" style="font-size:11.5px">{esc(c["created_at"])}</span>'
        + (del_btn(f"/tasks/{tid}/comments/{c['id']}/delete", c["body"][:40], "تعليق مهمة", "سيتم حذف التعليق نهائياً.", "حذف نهائي لا يمكن التراجع عنه", label="") if (can_m or c["user_id"] == user["id"]) else "")
        + f'</span></div><div style="margin-top:4px">{esc(c["body"])}</div></div>'
        for c in comms
    ) or '<div class="mut">لا توجد تعليقات</div>'
    att_html = "".join(
        f'<div class="row" style="justify-content:space-between;padding:7px 10px;border:1px solid var(--line);border-radius:10px;margin-bottom:6px">'
        f'<span>{esc(a["file_name"])}</span><span class="row"><a class="btn blue sm" href="/api/tasks/attachments/{a["id"]}?download=1">تحميل</a>'
        + (del_btn(f"/tasks/{tid}/attachments/{a['id']}/delete", a["file_name"], "مرفق مهمة", "سيتم حذف المرفق نهائياً.", "حذف نهائي لا يمكن التراجع عنه", label="") if (can_m or a["uploaded_by"] == user["username"]) else "")
        + '</span></div>'
        for a in atts
    ) or '<div class="mut">لا توجد مرفقات</div>'

    err_h = f'<div class="msg err"><span>{esc(error)}</span></div>' if error else ""
    body = f"""{err_h}
    <div class="panel">
      <div class="row" style="justify-content:space-between;margin-bottom:10px">
        <h3>{icon("list", 18)} #{t["id"]} — {esc(t["title"])} {_task_badge(t["status"])} {_prio_badge(t["priority"])}</h3>
        <div class="row">
          {(del_btn(f"/tasks/{tid}/delete", t["title"], "مهمة", "سيتم نقل المهمة إلى سلة المحذوفات.")) if can_edit_t else ''}
          <a class="btn gray sm" href="/tasks">العودة للمهام</a>
        </div>
      </div>
      <div class="detail-grid">
        <div class="detail-kv"><div class="dk">المسؤول</div><div class="dv">{esc(t["assignee_name"])}</div></div>
        <div class="detail-kv"><div class="dk">أنشئت بواسطة</div><div class="dv">{esc(t["creator_name"])}</div></div>
        <div class="detail-kv"><div class="dk">تاريخ البدء / الاستحقاق</div><div class="dv">{esc(t["start_date"] or "—")} → {esc(t["due_date"] or "—")}</div></div>
        <div class="detail-kv"><div class="dk">نسبة الإنجاز</div><div class="dv">{t["progress"]}%</div></div>
      </div>
      <div class="detail-kv" style="margin-bottom:14px"><div class="dk">الوصف</div><div class="dv">{esc(t["description"] or "—")}</div></div>
      <form method="post" action="/tasks/{tid}/update" class="row" style="align-items:end">
        <div class="field" style="margin:0"><label>الحالة</label><select name="status">{st_opts}</select></div>
        <div class="field" style="margin:0"><label>نسبة الإنجاز %</label><input name="progress" type="number" min="0" max="100" value="{t["progress"]}" style="width:110px"></div>
        <button class="btn sm">تحديث الحالة</button>
      </form>
    </div>

    <div class="grid2">
      <div class="panel">
        <h3>المهام الفرعية ({len(subs)})</h3>
        <form method="post" action="/tasks/{tid}/subtasks" class="row" style="margin-bottom:10px">
          <input class="inp" name="title" required placeholder="إضافة مهمة فرعية..." style="flex:1"><button class="btn sm">+</button>
        </form>
        {sub_html}
      </div>
      <div class="panel">
        <h3>المرفقات ({len(atts)})</h3>
        <form method="post" action="/tasks/{tid}/attachments" enctype="multipart/form-data" class="row" style="margin-bottom:10px">
          <input type="file" name="file" accept=".pdf,.doc,.docx,.xls,.xlsx,.txt,.csv,.zip,image/*" required><button class="btn blue sm">رفع</button>
        </form>
        {att_html}
      </div>
    </div>

    <div class="panel">
      <h3>التعليقات ({len(comms)})</h3>
      <form method="post" action="/tasks/{tid}/comments" class="row" style="margin-bottom:12px">
        <input class="inp" name="body" required placeholder="اكتب تعليقاً..." style="flex:1"><button class="btn sm">إرسال</button>
      </form>
      <div class="timeline">{comm_html}</div>
    </div>"""
    return layout(f"المهمة #{t['id']}", body, user, "/tasks", msg, back_url="/tasks", con=con)
