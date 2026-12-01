# -*- coding: utf-8 -*-
"""Enterprise SaaS Role-Based User Profile Experience — Admin, Manager & Employee."""
import json
from ui import layout, table, esc, icon
import db
from db import today, can
from pages import hr2 as phr2


def _kpi_card(ico_name, tone, val_str, label, sub="", pct=None):
    bar_pct = max(0, min(100, int(round(pct)))) if pct is not None else 0
    bar_html = f'<div class="prof-kpi-bar"><i class="{tone}" style="width:{bar_pct}%"></i></div>' if pct is not None else ""
    sub_html = f'<span class="prof-kpi-sub">{esc(sub)}</span>' if sub else ""
    return (
        f'<div class="prof-kpi">'
        f'<div class="prof-kpi-top">'
        f'<div class="prof-kpi-ico {tone}">{icon(ico_name, 19)}</div>'
        f'<div class="prof-kpi-txt"><div class="prof-kpi-val">{esc(val_str)}</div><div class="prof-kpi-lbl">{esc(label)}</div></div>'
        f'{sub_html}'
        f'</div>{bar_html}</div>'
    )


def _achievement_cards(con, u_row, emp, viewer, role_kind, month_k):
    uid = int(u_row["id"])
    uname = u_row["username"]
    cards = []

    t_stat = con.execute(
        """SELECT COUNT(*) tot,
                  SUM(CASE WHEN status='completed' THEN 1 ELSE 0 END) done
           FROM tasks
           WHERE COALESCE(active,1)=1 AND assigned_to=? AND COALESCE(status,'')!='cancelled'""",
        (uid,),
    ).fetchone()
    t_tot = int(t_stat["tot"] or 0)
    t_done = int(t_stat["done"] or 0)
    t_pct = round(100.0 * t_done / t_tot, 1) if t_tot else 0.0

    if role_kind == "admin":
        act_tot = con.execute("SELECT COUNT(*) c FROM activity WHERE user_id=? OR username=?", (uid, uname)).fetchone()["c"]
        act_td = con.execute(
            "SELECT COUNT(*) c FROM activity WHERE (user_id=? OR username=?) AND substr(ts,1,10)=?",
            (uid, uname, today()),
        ).fetchone()["c"]
        if act_tot > 0:
            cards.append(_kpi_card("clock", "b", str(act_tot), "النشاط الإداري", f"{act_td} اليوم" if act_td else "", min(100, act_td * 10)))

        if can(viewer, "users"):
            u_tot = con.execute("SELECT COUNT(*) c FROM users").fetchone()["c"]
            u_act = con.execute("SELECT COUNT(*) c FROM users WHERE COALESCE(active,1)=1").fetchone()["c"]
            if u_tot > 0:
                u_pct = round(100.0 * u_act / max(u_tot, 1), 1)
                cards.append(_kpi_card("users", "g", f"{u_act} / {u_tot}", "المستخدمون النشطون", f"{u_pct:.0f}%", u_pct))

        if can(viewer, "hr_approvals"):
            p_reqs = con.execute("SELECT COUNT(*) c FROM employee_requests WHERE COALESCE(active,1)=1 AND status='pending'").fetchone()["c"]
            p_corr = con.execute("SELECT COUNT(*) c FROM attendance_corrections WHERE status='pending'").fetchone()["c"]
            if (p_reqs + p_corr) > 0:
                cards.append(_kpi_card("inbox", "y", str(p_reqs + p_corr), "طلبات بانتظار الاعتماد"))

        if t_tot > 0:
            cards.append(_kpi_card("trophy", "p", f"{t_done} / {t_tot}", "المهام المكتملة", f"{t_pct:.0f}%", t_pct))

    elif role_kind == "manager":
        if can(viewer, "employees") or can(viewer, "users"):
            team_cnt = con.execute("SELECT COUNT(*) c FROM employees WHERE active=1").fetchone()["c"]
            if team_cnt > 0:
                cards.append(_kpi_card("users", "b", str(team_cnt), "أعضاء الفريق النشطين"))
        if can(viewer, "hr_approvals"):
            p_reqs = con.execute("SELECT COUNT(*) c FROM employee_requests WHERE COALESCE(active,1)=1 AND status='pending'").fetchone()["c"]
            p_corr = con.execute("SELECT COUNT(*) c FROM attendance_corrections WHERE status='pending'").fetchone()["c"]
            if (p_reqs + p_corr) > 0:
                cards.append(_kpi_card("inbox", "y", str(p_reqs + p_corr), "طلبات بانتظار الاعتماد"))
        if can(viewer, "reports") or can(viewer, "hr_approvals") or can(viewer, "goals_manage"):
            emps_a = con.execute("SELECT * FROM employees WHERE active=1").fetchall()
            if emps_a:
                configs = {r["role_key"]: r for r in con.execute("SELECT * FROM kpi_role_configs").fetchall()}
                goals_m = con.execute("SELECT * FROM employee_goals WHERE COALESCE(active,1)=1 AND period_key=?", (month_k,)).fetchall()
                g_map = {}
                for gl in goals_m:
                    g_map.setdefault(gl["employee_id"], []).append(gl)
                scores = [phr2.compute_employee_kpi_summary(con, e2, month_k, configs=configs, goals_by_emp=g_map)["score"] for e2 in emps_a]
                avg_s = round(sum(scores) / len(scores), 1)
                cards.append(_kpi_card("trend", "p", f"{avg_s}%", "متوسط أداء الفريق", month_k, avg_s))
        m_done = con.execute(
            "SELECT COUNT(*) c FROM tasks WHERE COALESCE(active,1)=1 AND (assigned_to=? OR created_by=?) AND status='completed'",
            (uid, uid),
        ).fetchone()["c"]
        if m_done > 0:
            cards.append(_kpi_card("trophy", "g", str(m_done), "المهام المكتملة"))

    else:
        if t_tot > 0:
            cards.append(_kpi_card("trophy", "g", str(t_done), "المهام المكتملة", f"{t_pct:.0f}%", t_pct))
            cards.append(_kpi_card("list", "b", str(t_tot), "المهام المسندة", f"{max(t_tot - t_done, 0)} متبقية", t_pct))
        if emp:
            ks = phr2.compute_employee_kpi_summary(con, emp, month_k)
            m = ks["metrics"]
            if m["att_days"] > 0:
                cards.append(_kpi_card("calendar", "p", f"{m['attendance_rate']}%", "نسبة الحضور", f"{m['att_days']} يوم", m["attendance_rate"]))
            if ks["goals_total"] > 0:
                gpct = round(100.0 * ks["goals_achieved"] / ks["goals_total"], 1)
                cards.append(_kpi_card("chart", "y", f"{ks['goals_achieved']} / {ks['goals_total']}", "الأهداف المحققة", f"{gpct:.0f}%", gpct))
            elif m["att_days"] > 0 or t_tot > 0 or m["sales_total"] > 0:
                cards.append(_kpi_card("trend", "y", f"{ks['score']}%", "نقاط الأداء", month_k, ks["score"]))

    if not cards:
        return ""
    return '<div class="prof-kpis">' + "".join(cards[:4]) + "</div>"


def _field_box(label, name, val="", ico_name="badge", ftype="text", placeholder="", required=False, disabled=False, dir_ltr=False, full=False, pattern="", title=""):
    req_a = " required" if required else ""
    dis_a = " disabled readonly" if disabled else ""
    dir_a = ' dir="ltr"' if dir_ltr else ""
    pat_a = f' pattern="{esc(pattern)}"' if pattern else ""
    ttl_a = f' title="{esc(title)}"' if title else ""
    name_a = "" if disabled else f' name="{esc(name)}"'
    cls = "prof-field full" if full else "prof-field"
    return (
        f'<div class="{cls}">'
        f'<label>{esc(label)}</label>'
        f'<div class="prof-inp-wrap">'
        f'<span class="prof-inp-ico">{icon(ico_name, 16)}</span>'
        f'<input type="{esc(ftype)}"{name_a} value="{esc(val)}" placeholder="{esc(placeholder)}"{req_a}{dis_a}{dir_a}{pat_a}{ttl_a}>'
        f'</div></div>'
    )


def _render_profile_form(uid, disp_name, username, emp_id_lbl, email_v, phone_v, job_title, dept, bio_v, can_edit_job_fields, next_tab, title_txt, btn_txt, as_modal=False):
    inner = f"""
      <form method="post" action="/profile/update">
        <input type="hidden" name="target_uid" value="{uid}">
        <input type="hidden" name="next_tab" value="{esc(next_tab)}">
        <div class="prof-form-grid">
          {_field_box("الاسم الكامل *", "display_name", disp_name, "badge", required=True)}
          {_field_box("اسم المستخدم", "username_ro", "@" + username, "shield", disabled=True, dir_ltr=True)}
          {_field_box("البريد الإلكتروني", "email", email_v, "mail", ftype="email", placeholder="name@company.com", dir_ltr=True)}
          {_field_box("رقم التليفون", "phone", phone_v, "phone", ftype="tel", placeholder="+20 100 000 0000", dir_ltr=True, pattern=r"[+\d\u0660-\u0669\u06F0-\u06F9\s\-()]{6,24}", title="أدخل رقم هاتف صحيح (6 إلى 16 رقم)")}
          {_field_box("المسمى الوظيفي", "job_title", job_title, "badge", disabled=(not can_edit_job_fields))}
          {_field_box("القسم", "department", dept if dept != "—" else "", "users", disabled=(not can_edit_job_fields))}
          {_field_box("المعرف الوظيفي", "emp_id_ro", emp_id_lbl, "badge", disabled=True, dir_ltr=True)}
          {_field_box("نبذة مختصرة", "bio", bio_v, "edit", placeholder="نبذة موجزة عن المهام والخبرات...")}
        </div>
        <div class="row" style="gap:8px;justify-content:flex-start">
          <button class="btn">{icon("check", 15)} {esc(btn_txt)}</button>
          {"<button type='button' class='btn gray' onclick='closeProfEditModal()'>إلغاء</button>" if as_modal else ""}
        </div>
      </form>
    """
    if as_modal:
        return inner
    return f"""
    <div class="panel">
      <h3>{icon("pencil", 18)} {esc(title_txt)}</h3>
      {inner}
    </div>
    """


def profile_page(con, user, target_uid=None, tab="info", msg="", err="", current_sid="", act_mod="", act_q="", act_cat=""):
    if not user:
        return layout("غير مسموح", '<div class="msg err"><span>غير مسموح</span></div>', user, "/profile", con=con)

    uid = int(target_uid) if target_uid else int(user["id"])
    is_self = (uid == int(user["id"]))
    is_admin = (user.get("role") == "admin")
    is_mgr = is_admin or can(user, "employees") or can(user, "hr_approvals") or can(user, "users")

    if not is_self and not is_mgr:
        return layout("غير مسموح", '<div class="msg err"><span>غير مسموح بعرض ملف مستخدم آخر</span></div>', user, "/profile", con=con), 403

    u_row = con.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    if not u_row:
        return layout("غير موجود", '<div class="msg err"><span>المستخدم غير موجود</span></div>', user, "/profile", back_url="/", con=con), 404

    emp = con.execute("SELECT * FROM employees WHERE user_id=? AND active=1 ORDER BY id DESC LIMIT 1", (uid,)).fetchone()
    ek = emp.keys() if emp else []
    uk = u_row.keys()

    disp_name = (u_row["display_name"] if "display_name" in uk else "") or (emp["name"] if emp else "") or u_row["username"]
    job_title = (u_row["job_title"] if "job_title" in uk and u_row["job_title"] else "") or (emp["role"] if emp and emp["role"] else "") or ("مدير النظام" if u_row["role"] == "admin" else "موظف")
    dept = (u_row["department"] if "department" in uk and u_row["department"] else "") or (emp["department"] if emp and "department" in ek and emp["department"] else "") or "—"
    email_v = (u_row["email"] if "email" in uk else "") or ""
    phone_v = (u_row["phone"] if "phone" in uk and u_row["phone"] else "") or (emp["phone"] if emp and emp["phone"] else "") or ""
    bio_v = (u_row["bio"] if "bio" in uk else "") or ""
    joined_v = ((emp["hired"] if emp and emp["hired"] else "") or (u_row["created_at"] or ""))[:10] or "—"
    emp_id_lbl = f"EMP-{emp['id']}" if emp else f"USR-{u_row['id']}"
    is_acc_active = (1 if ("active" not in uk or u_row["active"] is None or u_row["active"]) else 0)
    last_login = (u_row["last_login_at"] if "last_login_at" in uk and u_row["last_login_at"] else "") or "—"

    try:
        target_perms = json.loads(u_row["perms"]) if u_row["perms"] else []
    except ValueError:
        target_perms = []
    if u_row["role"] == "admin":
        role_kind = "admin"
        role_pill = '<span class="profile-role-pill">مدير النظام · ADMIN</span>'
        role_lbl_text = "ADMIN — مدير النظام"
    elif any(p in target_perms for p in ("hr_approvals", "employees", "users", "tasks_manage")):
        role_kind = "manager"
        role_pill = '<span class="profile-role-pill mgr">مشرف / إدارة · MANAGER</span>'
        role_lbl_text = "MANAGER — إدارة / إشراف"
    else:
        role_kind = "employee"
        role_pill = '<span class="profile-role-pill emp">موظف · EMPLOYEE</span>'
        role_lbl_text = "EMPLOYEE — موظف"

    pres_row = con.execute("SELECT last_seen_at FROM user_presence WHERE user_id=?", (uid,)).fetchone()
    is_online = db.is_user_online(pres_row["last_seen_at"] if pres_row else "", user_id=uid)
    online_pill = '<span class="profile-state-pill">متصل الآن</span>' if is_online else '<span class="profile-state-pill off">غير متصل</span>'
    acc_status_pill = '<span class="profile-state-pill">نشط</span>' if is_acc_active else '<span class="profile-state-pill inactive">معطّل</span>'

    av_ver = (u_row["avatar"] if "avatar" in uk else "") or ""
    av_src = f"/api/users/{uid}/avatar?v={esc(av_ver[:12])}"
    base_p = "/profile" if is_self else f"/profile/{uid}"
    can_edit_profile = is_self or is_admin or can(user, "users")
    can_edit_job_fields = is_admin or can(user, "users") or can(user, "employees")
    role_is_mgr = (u_row["role"] == "admin") or (role_kind == "manager") or (is_self and is_mgr)

    # Current shift
    shift_lbl = "—"
    if emp:
        sa = con.execute(
            """SELECT s.name, s.start_time, s.end_time FROM shift_assignments sa
               JOIN shifts s ON s.id=sa.shift_id
               WHERE sa.employee_id=? AND COALESCE(s.active,1)=1
                 AND sa.effective_from<=? AND (sa.effective_to='' OR sa.effective_to>=?)
               ORDER BY sa.effective_from DESC LIMIT 1""",
            (emp["id"], today(), today()),
        ).fetchone()
        if sa:
            shift_lbl = f"{sa['name']} ({sa['start_time']} - {sa['end_time']})"

    # Notifications count & month key
    month_k = today()[:7]

    # Tab validation (Personal Information primary page; optional Team drilldown for managers)
    if tab == "team" and is_mgr:
        pass
    else:
        tab = "info"

    # 1. Premium Compact Header
    edit_cta = (
        f'<button type="button" class="btn-hero-glass" onclick="openProfEditModal()">{icon("pencil", 15)} <span>تعديل الملف الشخصي</span></button>'
        if can_edit_profile else ""
    )
    header_html = f"""
    <div class="profile-hero">
      <div class="profile-hero-top">
        <div class="profile-av-wrap">
          <img id="prof_av_img" class="profile-av-xl" src="{av_src}" alt="{esc(disp_name)}">
          <span class="profile-status-dot {'on' if is_online else 'off'}" title="{'متصل الآن' if is_online else 'غير متصل'}"></span>
        </div>
        <div class="profile-hero-main">
          <div class="profile-hero-title">
            <h2>{esc(disp_name)}</h2>
            {role_pill}
            {online_pill}
            {acc_status_pill}
          </div>
          <div class="profile-hero-sub">
            <span>{esc(job_title)}</span>
            <span>·</span>
            <span>{esc(dept)}</span>
            <span>·</span>
            <bdi dir="ltr">@{esc(u_row['username'])}</bdi>
          </div>
          <div class="profile-hero-meta">
            <span class="profile-hero-meta-item">{icon("calendar", 13)} تاريخ الانضمام: <b>{esc(joined_v)}</b></span>
            <span class="profile-hero-meta-item">{icon("clock", 13)} آخر دخول: <b>{esc(last_login)}</b></span>
            <span class="profile-hero-meta-item">{icon("badge", 13)} <b>{esc(emp_id_lbl)}</b></span>
          </div>
        </div>
        <div class="profile-hero-actions">
          {edit_cta}
        </div>
      </div>
    </div>
    """

    # 2. Personal Achievement Summary
    ach_html = _achievement_cards(con, u_row, emp, user, role_kind, month_k)

    # 3. Clean Header-only Navigation (Account Settings tab removed; back link shown only on team drilldown)
    tabs_html = (
        f'<div class="prof-tabs noprint">'
        f'<a class="prof-tab" href="{base_p}">{icon("badge", 15)}<span>المعلومات الشخصية</span></a>'
        f'<span class="prof-tab on">{icon("users", 15)}<span>الفريق والاعتمادات</span></span>'
        f'</div>'
    ) if tab == "team" else ""

    err_html = f'<div class="msg err"><span>{esc(err)}</span><button type="button" class="msg-x" onclick="this.parentElement.remove()">×</button></div>' if err else ""
    content = ""

    # ==================== PRIMARY VIEW: PERSONAL INFORMATION CARDS ====================
    def _personal_info_panel(heading_txt, include_edit_btn=True):
        emp_link_html = f'<a href="/employees/{emp["id"]}">{esc(emp_id_lbl)}</a>' if (emp and (can(user, "employees") or is_self)) else esc(emp_id_lbl)
        reg_date = (u_row["created_at"] or joined_v)[:16] or "غير محدد"
        salary_html = (
            db.cur(emp["salary"])
            if (emp and "salary" in ek and emp["salary"] is not None)
            else '<span class="prof-empty-val">غير محدد</span>'
        )
        fin_balance_html = '<span class="prof-empty-val">غير محدد</span>'
        if emp:
            sal_v = float((emp["salary"] if "salary" in ek else 0) or 0)
            paid_m = float(con.execute(
                "SELECT COALESCE(SUM(amount),0) s FROM salary_payments WHERE employee_id=? AND substr(date,1,7)=?",
                (emp["id"], month_k),
            ).fetchone()["s"] or 0)
            paid_tot = float(con.execute(
                "SELECT COALESCE(SUM(amount),0) s FROM salary_payments WHERE employee_id=?",
                (emp["id"],),
            ).fetchone()["s"] or 0)
            if sal_v > 0:
                fin_balance_html = db.cur(max(round(sal_v - paid_m, 2), 0.0))
            else:
                fin_balance_html = db.cur(paid_tot)
        email_html = f'<bdi dir="ltr">{esc(email_v)}</bdi>' if email_v else '<span class="prof-empty-val">غير محدد</span>'
        phone_html = f'<bdi dir="ltr">{esc(phone_v)}</bdi>' if phone_v else '<span class="prof-empty-val">غير محدد</span>'
        login_html = esc(last_login) if (last_login and last_login != "—") else '<span class="prof-empty-val">غير محدد</span>'

        def _icard(ico_n, lbl, val_html, tone="b"):
            t_cls = f" {tone}" if tone and tone != "b" else ""
            return (
                f'<div class="prof-info-card">'
                f'<div class="prof-info-ico{t_cls}">{icon(ico_n, 18)}</div>'
                f'<div class="prof-info-body"><div class="prof-info-lbl">{esc(lbl)}</div><div class="prof-info-val">{val_html}</div></div>'
                f'</div>'
            )

        personal_group = (
            '<div class="prof-info-section">'
            f'<div class="prof-info-sec-head">{icon("badge", 16)} <span>المعلومات الشخصية والحساب</span></div>'
            '<div class="prof-info-cards">'
            + _icard("badge", "الاسم الكامل", esc(disp_name), "c")
            + _icard("shield", "اسم المستخدم", f'<bdi dir="ltr">@{esc(u_row["username"])}</bdi>', "p")
            + _icard("mail", "البريد الإلكتروني", email_html, "b")
            + _icard("phone", "رقم التليفون", phone_html, "g")
            + _icard("trophy", "دور الحساب", esc(role_lbl_text), "y")
            + _icard("check", "حالة الحساب", '<span class="tag g">نشط</span>' if is_acc_active else '<span class="tag r">معطّل</span>', "g")
            + '</div></div>'
        )
        employment_group = (
            '<div class="prof-info-section">'
            f'<div class="prof-info-sec-head">{icon("users", 16)} <span>بيانات الحساب والعمل</span></div>'
            '<div class="prof-info-cards">'
            + _icard("calendar", "تاريخ التسجيل", esc(reg_date), "c")
            + _icard("clock", "آخر دخول", login_html, "b")
            + _icard("badge", "المعرف الوظيفي", emp_link_html, "y")
            + _icard("badge", "المسمى الوظيفي", esc(job_title), "p")
            + _icard("money", "المرتب الشهري", salary_html, "g")
            + _icard("wallet", "الرصيد المالي", fin_balance_html, "c")
            + '</div></div>'
        )
        bio_block = f'<div class="prof-info-card prof-info-bio" style="margin-top:14px"><div class="prof-info-ico p">{icon("edit", 18)}</div><div class="prof-info-body"><div class="prof-info-lbl">نبذة مختصرة</div><div class="prof-info-val">{esc(bio_v)}</div></div></div>' if bio_v else ""
        return f"""
        <div class="panel prof-info-panel">
          <div class="row" style="justify-content:space-between;margin-bottom:16px">
            <h3 style="margin:0">{icon("badge", 18)} {esc(heading_txt)}</h3>
          </div>
          {personal_group}
          {employment_group}
          {bio_block}
        </div>
        """

    if tab == "info":
        content = _personal_info_panel("المعلومات الشخصية والوظيفية")

    # ==================== INTERNAL DRILLDOWN: TEAM & APPROVALS ====================
    elif tab == "team" and is_mgr:
        emps_all = con.execute(
            """SELECT e.id, e.name, e.role, e.department, e.phone, e.user_id, u.username
               FROM employees e LEFT JOIN users u ON u.id=e.user_id
               WHERE e.active=1 ORDER BY e.name LIMIT 100"""
        ).fetchall()
        pend_reqs = con.execute(
            """SELECT r.*, COALESCE(e.name, u.username) emp_name FROM employee_requests r
               JOIN users u ON u.id=r.user_id LEFT JOIN employees e ON e.id=r.employee_id
               WHERE COALESCE(r.active,1)=1 AND r.status='pending' ORDER BY r.id DESC LIMIT 40"""
        ).fetchall()
        t_rows = []
        for em in emps_all:
            prof_l = f'<a class="btn blue sm" href="/profile/{em["user_id"]}">الملف الشخصي</a>' if em["user_id"] else f'<a class="btn gray sm" href="/employees/{em["id"]}">ملف الموظف</a>'
            t_rows.append([esc(em["name"]), esc(em["role"] or "—"), esc((em["department"] if "department" in em.keys() else "") or "—"), esc(em["phone"] or "—"), prof_l])
        pr_rows = []
        for rq in pend_reqs:
            dec_h = ""
            if can(user, "hr_approvals"):
                dec_h = (
                    f'<form class="inline" method="post" action="/requests/{rq["id"]}/decide">'
                    f'<input type="hidden" name="review_note" value="تمت المراجعة من الملف الإداري">'
                    f'<button class="btn sm" name="decision" value="approved">موافقة</button> '
                    f'<button class="btn red sm" name="decision" value="rejected">رفض</button></form>'
                )
            pr_rows.append([f'<a href="/requests/{rq["id"]}">#{rq["id"]}</a>', esc(rq["emp_name"]), esc(rq["title"]), esc(rq["start_date"] or "—"), dec_h])
        content = (
            f'<div class="panel"><h3>{icon("inbox", 18)} طلبات بانتظار الاعتماد ({len(pend_reqs)})</h3>'
            + table(["#", "الموظف", "العنوان", "التاريخ", "إجراء"], pr_rows, "لا توجد طلبات معلقة") + "</div>"
            + f'<div class="panel"><h3>{icon("users", 18)} نظرة عامة على الفريق ({len(emps_all)})</h3>'
            + table(["الموظف", "الوظيفة", "القسم", "تليفون", ""], t_rows, "لا يوجد موظفون نشطون") + "</div>"
        )

    edit_modal_html = ""
    if can_edit_profile:
        av_action_url = "/api/profile/avatar" if is_self else f"/api/users/{uid}/avatar"
        av_box_modal = f"""
        <div class="prof-av-setting" style="margin-bottom:16px;padding-bottom:14px;border-bottom:1px solid var(--line)">
          <img id="prof_av_set" class="profile-av-xl" src="{av_src}" alt="{esc(disp_name)}" style="width:64px;height:64px">
          <div>
            <div style="font-size:13px;font-weight:700;margin-bottom:6px">صورة الملف الشخصي</div>
            <div class="row">
              <label class="btn blue sm" style="cursor:pointer">{icon("image", 14)} تغيير الصورة<input type="file" accept="image/png,image/jpeg,image/webp,image/gif" style="display:none" onchange="profUploadAv(this)"></label>
              <button type="button" class="btn gray sm" onclick="profRemoveAv()">{icon("trash", 14)} حذف الصورة</button>
            </div>
          </div>
        </div>
        """
        edit_form_inner = _render_profile_form(
            uid, disp_name, u_row["username"], emp_id_lbl,
            email_v, phone_v, job_title, dept, bio_v,
            can_edit_job_fields, tab,
            "تعديل البيانات الشخصية", "حفظ التغييرات",
            as_modal=True,
        )
        edit_modal_html = f"""
        <div id="profEditModal" class="prof-modal-backdrop noprint" style="display:none" role="dialog" aria-modal="true" aria-labelledby="profEditModalTitle" onclick="if(event.target===this)closeProfEditModal()">
          <div class="prof-modal-card prof-modal-lg">
            <div class="prof-modal-head">
              <h3 id="profEditModalTitle">{icon("pencil", 18)} تعديل المعلومات الشخصية</h3>
              <button type="button" class="prof-modal-close" onclick="closeProfEditModal()" aria-label="إغلاق">×</button>
            </div>
            <div class="prof-modal-body">
              {av_box_modal}
              {edit_form_inner}
            </div>
          </div>
        </div>
        <script>
        function profSyncAv(url){{
         var sep=url.indexOf('?')>=0?'&':'?';
         var u=url+sep+'t='+Date.now();
         ['prof_av_img','prof_av_set'].forEach(function(id){{var el=document.getElementById(id);if(el)el.src=u;}});
         if({ 'true' if is_self else 'false' }){{
          var sa=document.querySelector('.side-avatar img');if(sa)sa.src=u;
          var ua=document.querySelector('.umenu-av img');if(ua)ua.src=u;
         }}
        }}
        function profUploadAv(inp){{
         var f=inp.files&&inp.files[0];if(!f)return;
         var fd=new FormData();fd.append('action','upload');fd.append('avatar',f);
         fetch('{av_action_url}',{{method:'POST',body:fd}}).then(function(r){{return r.json();}}).then(function(d){{
          if(d&&d.ok){{profSyncAv(d.avatar_url);showToast('تم الحفظ','ok');}}
          else{{showToast((d&&d.error)||'Error','err');}}
         }});
        }}
        function profRemoveAv(){{
         fetch('{av_action_url}',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{action:'remove'}})}}).then(function(r){{return r.json();}}).then(function(d){{
          if(d&&d.ok){{profSyncAv(d.avatar_url);showToast('تم الحذف','ok');}}
          else{{showToast((d&&d.error)||'Error','err');}}
         }});
        }}
        function openProfEditModal(){{
          var m=document.getElementById('profEditModal');
          if(!m)return;
          m.classList.add('open');
          m.style.display='flex';
          var inp=m.querySelector('input[name="display_name"]');
          if(inp)setTimeout(function(){{inp.focus();}},40);
        }}
        function closeProfEditModal(){{
          var m=document.getElementById('profEditModal');
          if(!m)return;
          m.classList.remove('open');
          m.style.display='none';
        }}
        document.addEventListener('keydown',function(ev){{
          if(ev.key==='Escape')closeProfEditModal();
        }});
        </script>
        """

    body = err_html + header_html + ach_html + tabs_html + f'<div class="prof-tab-pane">{content}</div>' + edit_modal_html
    return layout(f"الملف الشخصي — {disp_name}", body, user, "/profile", msg, back_url="/", con=con)
