# -*- coding: utf-8 -*-
"""Complete System Activity Audit & Rule-Based Security Monitoring Service."""
import json
import datetime as _dt
import db
from db import now_sec, today

MODULE_LABELS = {
    "auth": "المصادقة والأمان",
    "products": "المنتجات والمخزون",
    "clients": "العملاء",
    "suppliers": "الموردون",
    "invoices": "الفواتير والمبيعات",
    "payments": "التحصيلات والمدفوعات",
    "expenses": "المصروفات",
    "employees": "الموظفون والمرتبات",
    "attendance": "الحضور والانصراف",
    "shifts": "الورديات",
    "requests": "الطلبات الرقمية",
    "tasks": "المهام",
    "goals": "الأهداف و KPIs",
    "kb": "قاعدة المعرفة",
    "users": "إدارة المستخدمين",
    "settings": "إعدادات النظام",
    "recovery": "سلة المحذوفات والاسترداد",
    "export": "تصدير البيانات",
    "profile": "الملف الشخصي",
    "ai_search": "اسأل نظامك",
    "system_reset": "إعادة تعيين النظام",
}

CATEGORY_LABELS = {
    "security": "المصادقة والأمان",
    "inventory": "المنتجات والمخزون",
    "sales": "المبيعات والفواتير",
    "purchases": "المشتريات والموردون",
    "finance": "المالية والمدفوعات",
    "hr": "الموارد البشرية والرواتب",
    "recovery": "الحذف والاسترداد",
    "admin": "الإدارة والإعدادات",
    "operations": "العمليات التشغيلية",
}

SEVERITY_LABELS = {
    "info": ("b", "عادي"),
    "medium": ("y", "متوسط"),
    "high": ("r", "عالي"),
    "critical": ("r", "حرج"),
}

ALERT_TYPE_LABELS = {
    "failed_login_burst": "محاولات دخول فاشلة متكررة",
    "mass_deletion": "حذف متكرر خلال فترة قصيرة",
    "repeated_sensitive": "تكرار عمليات حساسة",
    "permission_change": "تعديل الصلاحيات أو الأدوار",
    "bulk_operation": "عملية جماعية أو إفراغ/إعادة تعيين",
}

SENSITIVE_KEYS = {"password", "pass", "pass_hash", "salt", "smtp_pass", "app_secret", "pin_code"}


def redact_data(obj):
    """Ensure passwords and cryptographic secrets are never stored or rendered in activity diffs."""
    if obj is None or obj == "":
        return obj
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            kl = str(k).lower()
            if kl in SENSITIVE_KEYS or "password" in kl or "secret" in kl:
                out[k] = "[تم الحماية]"
            elif isinstance(v, (dict, list)):
                out[k] = redact_data(v)
            else:
                out[k] = v
        return out
    if isinstance(obj, list):
        return [redact_data(x) for x in obj]
    return obj


def infer_category(module, action=""):
    m = (module or "").lower()
    a = (action or "").lower()
    if m in ("auth", "users", "profile") or "دخول" in a or "خروج" in a or "كلمة السر" in a:
        return "security"
    if m == "recovery" or "حذف" in a or "استعادة" in a:
        return "recovery"
    if m == "products" or "مخزون" in a or "باركود" in a:
        return "inventory"
    if m == "suppliers" or "مورد" in a or "شراء" in a:
        return "purchases"
    if m in ("invoices", "clients"):
        return "sales"
    if m in ("payments", "expenses"):
        return "finance"
    if m in ("employees", "attendance", "shifts", "requests", "goals"):
        return "hr"
    if m in ("settings", "export", "system_reset"):
        return "admin"
    return "operations"


def infer_severity(module, action="", status="success"):
    m = (module or "").lower()
    a = (action or "").lower()
    if status == "failed":
        return "high" if m == "auth" else "medium"
    if m == "system_reset" or "نهائي" in a or "إفراغ" in a:
        return "high"
    if m in ("users", "settings", "recovery") or any(w in a for w in ("حذف", "عكس", "مرتجع", "إلغاء", "تسوية", "صلاحيات", "كلمة السر", "تصدير")):
        return "medium"
    return "info"


def _create_alert_if_new(con, alert_type, severity, username, user_id, title, explanation, recommended_action, meta=None, dedup_minutes=15):
    cut = (_dt.datetime.now() - _dt.timedelta(minutes=dedup_minutes)).strftime("%Y-%m-%d %H:%M:%S")
    existing = con.execute(
        """SELECT id FROM security_alerts
           WHERE alert_type=? AND username=? AND status='open' AND created_at>=? LIMIT 1""",
        (alert_type, username or "", cut),
    ).fetchone()
    if existing:
        return existing["id"]
    ts = now_sec()
    cur = con.execute(
        """INSERT INTO security_alerts(alert_type,severity,username,user_id,title,explanation,recommended_action,status,meta_json,created_at)
           VALUES(?,?,?,?,?,?,?,'open',?,?)""",
        (alert_type, severity, username or "", user_id, title, explanation, recommended_action, json.dumps(meta or {}, ensure_ascii=False), ts),
    )
    aid = cur.lastrowid
    db.notify(
        con,
        "system",
        f"تنبيه أمني: {title}",
        explanation,
        link="/activity#alerts",
        audience="admin",
        priority="high" if severity in ("high", "critical") else "medium",
        entity_type="activity",
        meta={"alert_id": aid, "alert_type": alert_type, "username": username or ""},
    )
    return aid


def evaluate_security_alerts(con, username="", user_id=None, action="", module="", status="success", ip_address=""):
    """Reliable rule-based unusual activity detection."""
    now_dt = _dt.datetime.now()
    uname = username or ""
    act = action or ""
    mod = module or ""

    # Rule 1: >= 3 failed login attempts within 15 minutes
    if mod == "auth" and status == "failed":
        cut15 = (now_dt - _dt.timedelta(minutes=15)).strftime("%Y-%m-%d %H:%M:%S")
        cnt_u = con.execute(
            "SELECT COUNT(*) c FROM activity WHERE module='auth' AND status='failed' AND username=? AND ts>=?",
            (uname, cut15),
        ).fetchone()["c"]
        cnt_ip = con.execute(
            "SELECT COUNT(*) c FROM activity WHERE module='auth' AND status='failed' AND ip_address=? AND ip_address!='' AND ts>=?",
            (ip_address or "", cut15),
        ).fetchone()["c"] if ip_address else 0
        if cnt_u >= 3 or cnt_ip >= 3:
            _create_alert_if_new(
                con,
                "failed_login_burst",
                "high",
                uname,
                user_id,
                f"محاولات دخول فاشلة متكررة ({uname or ip_address})",
                f"تم رصد {max(cnt_u, cnt_ip)} محاولات تسجيل دخول فاشلة خلال آخر 15 دقيقة للحساب «{uname or 'غير معروف'}» من IP: {ip_address or '—'}.",
                "تحقق من هوية المستخدم، وتأكد من عدم وجود محاولة تخمين كلمة المرور أو غيّر كلمة السر عند اللزوم.",
                meta={"count_user": cnt_u, "count_ip": cnt_ip, "ip": ip_address},
                dedup_minutes=15,
            )

    # Rule 2: >= 5 deletions within 10 minutes
    if "حذف" in act or mod == "recovery" and ("نهائي" in act or "إفراغ" in act):
        cut10 = (now_dt - _dt.timedelta(minutes=10)).strftime("%Y-%m-%d %H:%M:%S")
        del_cnt = con.execute(
            "SELECT COUNT(*) c FROM activity WHERE username=? AND action LIKE '%حذف%' AND ts>=?",
            (uname, cut10),
        ).fetchone()["c"]
        if del_cnt >= 5:
            _create_alert_if_new(
                con,
                "mass_deletion",
                "high",
                uname,
                user_id,
                f"نشاط حذف مكثف بواسطة {uname}",
                f"نفّذ المستخدم «{uname}» {del_cnt} عمليات حذف خلال آخر 10 دقائق.",
                "راجع سلة المحذوفات (/trash) وسجل الحركات للتأكد من أن عمليات الحذف مصرح بها.",
                meta={"count": del_cnt},
                dedup_minutes=15,
            )

    # Rule 3: >= 6 sensitive actions within 15 minutes
    if mod in ("invoices", "payments", "settings") or "تسوية" in act or "عكس" in act or "إلغاء" in act:
        cut15 = (now_dt - _dt.timedelta(minutes=15)).strftime("%Y-%m-%d %H:%M:%S")
        sens_cnt = con.execute(
            "SELECT COUNT(*) c FROM activity WHERE username=? AND severity IN ('medium','high','critical') AND ts>=?",
            (uname, cut15),
        ).fetchone()["c"]
        if sens_cnt >= 6:
            _create_alert_if_new(
                con,
                "repeated_sensitive",
                "medium",
                uname,
                user_id,
                f"تكرار عمليات حساسة بواسطة {uname}",
                f"تم تسجيل {sens_cnt} عمليات متتابعة عالية الأهمية خلال آخر 15 دقيقة بواسطة «{uname}».",
                "راجع تفاصيل الفواتير والقيود المالية المتأثرة في مركز التدقيق.",
                meta={"count": sens_cnt},
                dedup_minutes=20,
            )

    # Rule 4: Permission or role change
    if mod == "users" and ("صلاحيات" in act or "إضافة مستخدم" in act or "حذف مستخدم" in act):
        _create_alert_if_new(
            con,
            "permission_change",
            "medium",
            uname,
            user_id,
            f"تغيير في صلاحيات أو حسابات المستخدمين ({uname})",
            f"قام «{uname}» بتنفيذ: {act}.",
            "تأكد من مطابقة الصلاحيات الجديدة لسياسة الأمان المعتمدة.",
            meta={"action": act},
            dedup_minutes=2,
        )

    # Rule 5: Unusual bulk data operation
    if "جماعي" in act or "إفراغ سلة" in act or "تصدير" in act:
        _create_alert_if_new(
            con,
            "bulk_operation",
            "medium",
            uname,
            user_id,
            f"عملية جماعية أو تصدير بيانات ({uname})",
            f"نفّذ «{uname}» عملية واسعة النطاق: {act}.",
            "راجع النطاق المتأثر من سجل الحركات أو مركز الاسترداد.",
            meta={"action": act},
            dedup_minutes=5,
        )


def list_security_alerts(con, status=""):
    if status:
        return con.execute("SELECT * FROM security_alerts WHERE status=? ORDER BY id DESC LIMIT 100", (status,)).fetchall()
    return con.execute("SELECT * FROM security_alerts ORDER BY CASE WHEN status='open' THEN 0 WHEN status='reviewed' THEN 1 ELSE 2 END, id DESC LIMIT 100").fetchall()


def update_alert_status(con, user, alert_id, new_status, note=""):
    if not user or user.get("role") != "admin":
        return False, "مسموح للمدير فقط"
    if new_status not in ("open", "reviewed", "resolved"):
        return False, "حالة غير صالحة"
    row = con.execute("SELECT * FROM security_alerts WHERE id=?", (alert_id,)).fetchone()
    if not row:
        return False, "التنبيه غير موجود"
    con.execute(
        "UPDATE security_alerts SET status=?, reviewed_by=?, reviewed_at=?, review_note=? WHERE id=?",
        (new_status, user["username"], now_sec(), note or "", alert_id),
    )
    db.log(
        con, user["username"], "تحديث حالة تنبيه أمني", f"#{alert_id} → {new_status}",
        link="/activity#alerts", module="settings", record_type="activity", record_id=alert_id,
        old_values={"status": row["status"]}, new_values={"status": new_status, "note": note or ""},
        category="security", severity="info",
    )
    return True, "تم تحديث حالة التنبيه بنجاح"


def audit_dashboard_stats(con):
    td = today()
    since14 = (_dt.date.today() - _dt.timedelta(days=13)).isoformat()
    tot = con.execute("SELECT COUNT(*) c FROM activity").fetchone()["c"]
    td_cnt = con.execute("SELECT COUNT(*) c FROM activity WHERE substr(ts,1,10)=?", (td,)).fetchone()["c"]
    active_today = con.execute("SELECT COUNT(DISTINCT username) c FROM activity WHERE username!='' AND substr(ts,1,10)=?", (td,)).fetchone()["c"]
    logins = con.execute("SELECT COUNT(*) c FROM activity WHERE module='auth' AND action LIKE '%دخول%' AND status='success'").fetchone()["c"]
    failed_logins = con.execute("SELECT COUNT(*) c FROM activity WHERE module='auth' AND status='failed'").fetchone()["c"]
    deletions = con.execute("SELECT COUNT(*) c FROM activity WHERE action LIKE '%حذف%'").fetchone()["c"]
    restorations = con.execute("SELECT COUNT(*) c FROM activity WHERE action LIKE '%استعادة%'").fetchone()["c"]
    sensitive_ops = con.execute("SELECT COUNT(*) c FROM activity WHERE severity IN ('medium','high','critical')").fetchone()["c"]
    open_alerts = con.execute("SELECT COUNT(*) c FROM security_alerts WHERE status='open'").fetchone()["c"]

    day_rows = {
        r["d"]: (r["tot"], r["fl"])
        for r in con.execute(
            """SELECT substr(ts,1,10) d, COUNT(*) tot,
                      SUM(CASE WHEN module='auth' AND status='failed' THEN 1 ELSE 0 END) fl
               FROM activity WHERE substr(ts,1,10)>=? GROUP BY d""",
            (since14,),
        ).fetchall()
    }
    days14 = [(_dt.date.today() - _dt.timedelta(days=i)).isoformat() for i in range(13, -1, -1)]
    trend_14d = [(d, day_rows.get(d, (0, 0))[0], day_rows.get(d, (0, 0))[1]) for d in days14]

    by_module = [
        (r["m"], MODULE_LABELS.get(r["m"], r["m"] or "عام"), r["c"])
        for r in con.execute(
            "SELECT COALESCE(NULLIF(module,''),'general') m, COUNT(*) c FROM activity GROUP BY m ORDER BY c DESC LIMIT 8"
        ).fetchall()
    ]
    top_users = [
        (r["username"], r["c"])
        for r in con.execute(
            "SELECT username, COUNT(*) c FROM activity WHERE username!='' GROUP BY username ORDER BY c DESC LIMIT 6"
        ).fetchall()
    ]
    top_actions = [
        (r["action"], r["c"])
        for r in con.execute(
            "SELECT action, COUNT(*) c FROM activity WHERE action!='' GROUP BY action ORDER BY c DESC LIMIT 6"
        ).fetchall()
    ]
    return {
        "total": tot,
        "today": td_cnt,
        "active_users_today": active_today,
        "logins": logins,
        "failed_logins": failed_logins,
        "deletions": deletions,
        "restorations": restorations,
        "sensitive": sensitive_ops,
        "open_alerts": open_alerts,
        "trend_14d": trend_14d,
        "by_module": by_module,
        "top_users": top_users,
        "top_actions": top_actions,
    }


def list_activity(
    con, filter_user="", user_role="", module="", action_q="", severity="", status="",
    category="", dfrom="", dto="", q="", rec_filter="", page=1, per_page=40,
):
    conds, args = [], []
    if filter_user:
        conds.append("a.username=?"); args.append(filter_user)
    if user_role:
        conds.append("COALESCE(NULLIF(a.user_role,''), u.role)=?"); args.append(user_role)
    if module:
        conds.append("a.module=?"); args.append(module)
    if action_q:
        conds.append("a.action=?"); args.append(action_q)
    if severity:
        conds.append("COALESCE(NULLIF(a.severity,''),'info')=?"); args.append(severity)
    if status:
        conds.append("COALESCE(NULLIF(a.status,''),'success')=?"); args.append(status)
    if category:
        conds.append("COALESCE(a.category,'')=?"); args.append(category)
    if rec_filter:
        conds.append("(COALESCE(a.record_type,'') LIKE ? OR (COALESCE(a.record_type,'') || ' #' || COALESCE(CAST(a.record_id AS TEXT),'')) LIKE ?)")
        args += ["%" + rec_filter + "%", "%" + rec_filter + "%"]
    if dfrom:
        conds.append("substr(a.ts,1,10)>=?"); args.append(dfrom)
    if dto:
        conds.append("substr(a.ts,1,10)<=?"); args.append(dto)
    if q:
        pat = "%" + q + "%"
        q_num = q.lstrip("#")
        conds.append(
            "(a.username LIKE ? OR a.action LIKE ? OR a.details LIKE ? OR COALESCE(a.reason,'') LIKE ? "
            "OR COALESCE(a.record_label,'') LIKE ? OR COALESCE(e.name,'') LIKE ? "
            "OR CAST(a.id AS TEXT)=? OR CAST(a.record_id AS TEXT)=? "
            "OR a.new_values LIKE ? OR a.old_values LIKE ?)"
        )
        args += [pat, pat, pat, pat, pat, pat, q_num, q_num, pat, pat]

    where_sql = (" WHERE " + " AND ".join(conds)) if conds else ""
    page = max(1, int(page or 1))
    total_cnt = con.execute(
        f"SELECT COUNT(*) c FROM activity a LEFT JOIN employees e ON e.id=a.employee_id LEFT JOIN users u ON u.username=a.username {where_sql}",
        args,
    ).fetchone()["c"]
    total_pages = max(1, (total_cnt + per_page - 1) // per_page)
    page = min(page, total_pages)
    offset = (page - 1) * per_page
    rows = con.execute(
        f"""SELECT a.*, e.name ename, COALESCE(NULLIF(a.user_role,''), u.role, '') eff_role
            FROM activity a
            LEFT JOIN employees e ON e.id=a.employee_id
            LEFT JOIN users u ON u.username=a.username
            {where_sql} ORDER BY a.id DESC LIMIT ? OFFSET ?""",
        (*args, per_page, offset),
    ).fetchall()
    return rows, total_cnt, page, total_pages
