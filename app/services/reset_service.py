# -*- coding: utf-8 -*-
"""System Data Reset Service — Selective & Complete Business Data Reset with Verified Backup & Audit."""
import os
import sqlite3
import datetime
import db
import security
from db import now_sec

CONFIRM_PHRASE = "RESET SYSTEM"

RESET_CATEGORIES = [
    ("sales_invoices", "فواتير البيع", "فواتير البيع وبنودها وسجل تدقيق الفواتير وتذكيراتها", ["invoices(sale)", "invoice_items", "invoice_audit_logs"]),
    ("purchase_invoices", "فواتير الشراء", "فواتير الشراء وبنودها وسجل تدقيقها", ["invoices(purchase)", "invoice_items", "invoice_audit_logs"]),
    ("customers", "العملاء", "ملفات العملاء والملاحظات والمتابعات والمستندات وتذكيرات الديون", ["clients", "client_notes", "client_followups", "client_documents", "debt_reminders"]),
    ("suppliers", "الموردون", "ملفات الموردين", ["suppliers"]),
    ("products", "المنتجات", "قائمة المنتجات والأسعار والباركود (مع حركات المخزون)", ["products", "batches"]),
    ("inventory_movements", "حركات المخزون", "تشغيلات المخزون (batches) وتصفير كميات المخزون الحالية", ["batches", "products.stock=0"]),
    ("payments", "التحصيلات والمدفوعات", "كافة سندات التحصيل والدفع مع تصفير المدفوع بالفواتير المتبقية", ["payments"]),
    ("expenses", "المصروفات", "سجلات المصروفات اليومية", ["expenses"]),
    ("employees", "سجلات الموظفين والتشغيل", "الموظفون، المرتبات، الحضور، الورديات، الطلبات، والأهداف", ["employees", "salary_payments", "attendance_logs", "attendance_corrections", "shifts", "shift_assignments", "employee_requests", "employee_goals"]),
    ("tasks", "المهام", "المهام والمهام الفرعية والتعليقات والمرفقات", ["tasks", "task_subtasks", "task_comments", "task_attachments"]),
    ("notifications", "الإشعارات", "جميع الإشعارات وسجلات القراءة", ["notifications", "notification_reads"]),
    ("activity", "سجل الحركات والعمليات", "سجل النشاط (activity) وسجل العمليات والتراجع (operation_history)", ["activity", "operation_history"]),
    ("chat_kb", "محادثات الفريق وقاعدة المعرفة", "المحادثات والرسائل والمرفقات ومقالات قاعدة المعرفة", ["conversations", "messages", "message_attachments", "kb_articles", "kb_categories"]),
]

CATEGORY_KEYS = [c[0] for c in RESET_CATEGORIES]
CATEGORY_LABELS = {c[0]: c[1] for c in RESET_CATEGORIES}


def get_category_counts(con):
    """Return current row counts for every resettable category."""
    def cnt(sql, args=()):
        try:
            return int(con.execute(sql, args).fetchone()[0] or 0)
        except sqlite3.OperationalError:
            return 0

    return {
        "sales_invoices": cnt("SELECT COUNT(*) FROM invoices WHERE kind='sale'"),
        "purchase_invoices": cnt("SELECT COUNT(*) FROM invoices WHERE kind='purchase'"),
        "customers": cnt("SELECT COUNT(*) FROM clients") + cnt("SELECT COUNT(*) FROM client_notes") + cnt("SELECT COUNT(*) FROM client_followups") + cnt("SELECT COUNT(*) FROM client_documents") + cnt("SELECT COUNT(*) FROM debt_reminders"),
        "suppliers": cnt("SELECT COUNT(*) FROM suppliers"),
        "products": cnt("SELECT COUNT(*) FROM products") + cnt("SELECT COUNT(*) FROM product_comments"),
        "inventory_movements": cnt("SELECT COUNT(*) FROM batches"),
        "payments": cnt("SELECT COUNT(*) FROM payments"),
        "expenses": cnt("SELECT COUNT(*) FROM expenses"),
        "employees": (
            cnt("SELECT COUNT(*) FROM employees")
            + cnt("SELECT COUNT(*) FROM salary_payments")
            + cnt("SELECT COUNT(*) FROM attendance_logs")
            + cnt("SELECT COUNT(*) FROM attendance_corrections")
            + cnt("SELECT COUNT(*) FROM shifts")
            + cnt("SELECT COUNT(*) FROM shift_assignments")
            + cnt("SELECT COUNT(*) FROM employee_requests")
            + cnt("SELECT COUNT(*) FROM employee_goals")
        ),
        "tasks": cnt("SELECT COUNT(*) FROM tasks") + cnt("SELECT COUNT(*) FROM task_subtasks") + cnt("SELECT COUNT(*) FROM task_comments") + cnt("SELECT COUNT(*) FROM task_attachments"),
        "notifications": cnt("SELECT COUNT(*) FROM notifications"),
        "activity": cnt("SELECT COUNT(*) FROM activity") + cnt("SELECT COUNT(*) FROM operation_history"),
        "chat_kb": cnt("SELECT COUNT(*) FROM conversations") + cnt("SELECT COUNT(*) FROM messages") + cnt("SELECT COUNT(*) FROM kb_articles") + cnt("SELECT COUNT(*) FROM kb_categories"),
    }


def create_verified_backup(con):
    """Create a consistent SQLite online backup and verify integrity_check == 'ok'."""
    os.makedirs(db.BACKUP_DIR, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")[:19]
    dst = os.path.join(db.BACKUP_DIR, f"company-pre-reset-{ts}.db")
    bcon = sqlite3.connect(dst)
    try:
        con.backup(bcon)
        chk = bcon.execute("PRAGMA integrity_check").fetchone()[0]
        if chk != "ok":
            raise RuntimeError(f"Backup integrity check failed: {chk}")
    finally:
        bcon.close()
    return dst


def _del_table(con, table, where="1=1", args=()):
    cur = con.execute(f"DELETE FROM {table} WHERE {where}", args)
    return cur.rowcount or 0


def _reset_seq(con, table):
    con.execute("DELETE FROM sqlite_sequence WHERE name=?", (table,))


def execute_reset(con, user, mode, categories, password, confirm_phrase, current_sid=""):
    """
    Execute selective or complete business data reset safely inside a transaction.
    Returns (ok: bool, message_or_report: dict|str).
    """
    if not user or user.get("role") != "admin":
        return False, "غير مسموح — هذه العملية مخصصة للمدير الأعلى فقط"

    if (confirm_phrase or "").strip() != CONFIRM_PHRASE:
        return False, f"عبارة التأكيد غير مطابقة. يجب كتابة: {CONFIRM_PHRASE}"

    # Verify administrator password directly against DB hash
    urow = con.execute("SELECT * FROM users WHERE id=? AND role='admin'", (user["id"],)).fetchone()
    if not urow:
        return False, "حساب المدير غير موجود"
    pw_ok, _ = security.verify_password(urow["pass_hash"], urow["salt"], password or "")
    if not pw_ok:
        return False, "كلمة سر المدير غير صحيحة"

    mode = "complete" if mode == "complete" else "selective"
    if mode == "complete":
        selected = set(CATEGORY_KEYS)
    else:
        selected = {c for c in (categories or []) if c in CATEGORY_KEYS}
        if not selected:
            return False, "اختر فئة بيانات واحدة على الأقل لإعادة التعيين الانتقائي"

    # Dependency integrity checks for selective mode to prevent orphan business records
    if mode == "selective":
        if "customers" in selected and "sales_invoices" not in selected:
            if con.execute("SELECT 1 FROM invoices WHERE kind='sale' LIMIT 1").fetchone():
                return False, "لا يمكن حذف العملاء مع بقاء فواتير البيع. حدد «فواتير البيع» معها أو استخدم إعادة التعيين الكاملة."
        if "suppliers" in selected and "purchase_invoices" not in selected:
            if con.execute("SELECT 1 FROM invoices WHERE kind='purchase' LIMIT 1").fetchone():
                return False, "لا يمكن حذف الموردين مع بقاء فواتير الشراء. حدد «فواتير الشراء» معها أو استخدم إعادة التعيين الكاملة."
        if "products" in selected:
            selected.add("inventory_movements")

    # 1. Create and verify full database backup before modifying anything
    try:
        backup_path = create_verified_backup(con)
    except Exception as exc:
        return False, f"تعذر إنشاء نسخة احتياطية موثقة قبل التنفيذ: {exc}"

    deleted = {}

    def record_del(label, n):
        if n:
            deleted[label] = deleted.get(label, 0) + n

    # 2. Execute deletion in FK-safe child-before-parent order inside an exclusive transaction
    try:
        con.execute("BEGIN IMMEDIATE")

        # Sales & Purchase Invoices
        if "sales_invoices" in selected and "purchase_invoices" in selected:
            record_del("debt_reminders (invoice links)", _del_table(con, "debt_reminders", "invoice_id IS NOT NULL"))
            if "payments" not in selected:
                con.execute("UPDATE payments SET invoice_id=NULL WHERE invoice_id IS NOT NULL")
            else:
                record_del("payments", _del_table(con, "payments"))
                _reset_seq(con, "payments")
            if "inventory_movements" not in selected:
                con.execute("UPDATE batches SET purchase_invoice_id=NULL WHERE purchase_invoice_id IS NOT NULL")
            record_del("invoice_audit_logs", _del_table(con, "invoice_audit_logs"))
            record_del("invoice_items", _del_table(con, "invoice_items"))
            record_del("invoices", _del_table(con, "invoices"))
            for t in ("invoice_audit_logs", "invoice_items", "invoices"):
                _reset_seq(con, t)
        else:
            if "sales_invoices" in selected:
                sids_sql = "SELECT id FROM invoices WHERE kind='sale'"
                record_del("debt_reminders (sales)", _del_table(con, "debt_reminders", f"invoice_id IN ({sids_sql})"))
                if "payments" in selected:
                    record_del("payments (sales)", _del_table(con, "payments", f"invoice_id IN ({sids_sql})"))
                else:
                    con.execute(f"UPDATE payments SET invoice_id=NULL WHERE invoice_id IN ({sids_sql})")
                record_del("invoice_audit_logs (sales)", _del_table(con, "invoice_audit_logs", f"invoice_id IN ({sids_sql})"))
                record_del("invoice_items (sales)", _del_table(con, "invoice_items", f"invoice_id IN ({sids_sql})"))
                record_del("invoices (sale)", _del_table(con, "invoices", "kind='sale'"))
            if "purchase_invoices" in selected:
                pids_sql = "SELECT id FROM invoices WHERE kind='purchase'"
                if "payments" in selected:
                    record_del("payments (purchase)", _del_table(con, "payments", f"invoice_id IN ({pids_sql})"))
                else:
                    con.execute(f"UPDATE payments SET invoice_id=NULL WHERE invoice_id IN ({pids_sql})")
                if "inventory_movements" not in selected:
                    con.execute(f"UPDATE batches SET purchase_invoice_id=NULL WHERE purchase_invoice_id IN ({pids_sql})")
                record_del("invoice_audit_logs (purchase)", _del_table(con, "invoice_audit_logs", f"invoice_id IN ({pids_sql})"))
                record_del("invoice_items (purchase)", _del_table(con, "invoice_items", f"invoice_id IN ({pids_sql})"))
                record_del("invoices (purchase)", _del_table(con, "invoices", "kind='purchase'"))

        # Payments (standalone & remaining)
        if "payments" in selected:
            record_del("payments", _del_table(con, "payments"))
            _reset_seq(con, "payments")
            con.execute("UPDATE invoices SET paid=0")

        # Customers
        if "customers" in selected:
            for t in ("client_notes", "client_followups", "client_documents", "debt_reminders", "clients"):
                record_del(t, _del_table(con, t))
                _reset_seq(con, t)

        # Suppliers
        if "suppliers" in selected:
            record_del("suppliers", _del_table(con, "suppliers"))
            _reset_seq(con, "suppliers")

        # Inventory Movements & Products
        if "inventory_movements" in selected:
            record_del("batches", _del_table(con, "batches"))
            _reset_seq(con, "batches")
            con.execute("UPDATE products SET stock=0")
        if "products" in selected:
            if "sales_invoices" in selected and "purchase_invoices" in selected:
                pass
            else:
                con.execute("UPDATE invoice_items SET product_id=NULL WHERE product_id IS NOT NULL")
            record_del("product_comments", _del_table(con, "product_comments"))
            _reset_seq(con, "product_comments")
            record_del("products", _del_table(con, "products"))
            _reset_seq(con, "products")

        # Expenses
        if "expenses" in selected:
            record_del("expenses", _del_table(con, "expenses"))
            _reset_seq(con, "expenses")

        # Employee operational records
        if "employees" in selected:
            for t in (
                "salary_payments", "attendance_corrections", "attendance_logs",
                "shift_assignments", "shifts", "employee_requests", "employee_goals", "employees",
            ):
                record_del(t, _del_table(con, t))
                _reset_seq(con, t)

        # Tasks
        if "tasks" in selected:
            for t in ("task_attachments", "task_comments", "task_subtasks", "tasks"):
                record_del(t, _del_table(con, t))
                _reset_seq(con, t)

        # Notifications
        if "notifications" in selected:
            record_del("notification_reads", _del_table(con, "notification_reads"))
            record_del("notifications", _del_table(con, "notifications"))
            _reset_seq(con, "notifications")

        # Chat & Knowledge Base
        if "chat_kb" in selected:
            for t in (
                "message_read_receipts", "message_edits", "message_user_deletions",
                "message_attachments", "messages", "conversation_participants",
                "conversation_user_state", "conversations",
                "kb_acks", "kb_revisions", "kb_articles", "kb_categories",
            ):
                record_del(t, _del_table(con, t))
                _reset_seq(con, t)

        # Activity & Operation History
        if "activity" in selected:
            record_del("activity", _del_table(con, "activity"))
            record_del("operation_history", _del_table(con, "operation_history"))
            record_del("security_alerts", _del_table(con, "security_alerts"))
            _reset_seq(con, "activity")
            _reset_seq(con, "operation_history")
            _reset_seq(con, "security_alerts")

        # Complete Reset: remove non-admin users & stale sessions/resets while preserving admins and current session
        if mode == "complete":
            record_del("password_resets", _del_table(con, "password_resets"))
            _reset_seq(con, "password_resets")
            if current_sid:
                _del_table(con, "sessions", "token != ?", (current_sid,))
            _del_table(con, "user_presence", "user_id NOT IN (SELECT id FROM users WHERE role='admin')")
            _del_table(con, "notification_preferences", "user_id NOT IN (SELECT id FROM users WHERE role='admin')")
            record_del("non_admin_users", _del_table(con, "users", "role != 'admin'"))
            # Ensure required default system settings exist
            if not con.execute("SELECT 1 FROM settings WHERE key='company_name'").fetchone():
                con.execute("INSERT INTO settings(key,value) VALUES('company_name','Friday')")
            if not con.execute("SELECT 1 FROM settings WHERE key='company_tag'").fetchone():
                con.execute("INSERT INTO settings(key,value) VALUES('company_tag','فراي داي - تجارة جملة وتجزئة')")
            con.execute("INSERT OR REPLACE INTO settings(key,value) VALUES('system_reset_done','1')")

        # 3. Verify database integrity & foreign keys before committing
        ic = con.execute("PRAGMA integrity_check").fetchone()[0]
        if ic != "ok":
            raise RuntimeError(f"Post-reset integrity_check failed: {ic}")
        fk_err = con.execute("PRAGMA foreign_key_check").fetchall()
        if fk_err:
            raise RuntimeError(f"Post-reset foreign_key_check failed: {len(fk_err)} violations")

        # 4. Keep operational logs empty when activity/complete reset was executed;
        # otherwise log a clean business summary without developer strings.
        cat_lbls = ", ".join(CATEGORY_LABELS[k] for k in CATEGORY_KEYS if k in selected)
        total_deleted = sum(deleted.values())
        if mode != "complete" and "activity" not in selected:
            db.log(
                con,
                user["username"],
                "إعادة تعيين انتقائي للبيانات",
                f"الفئات: {cat_lbls} ({total_deleted} سجل)",
                link="/settings/reset",
                module="system_reset",
                record_type="system_reset",
                new_values={"mode": mode, "categories": sorted(selected), "deleted": deleted},
            )
            con.execute(
                """
                INSERT INTO operation_history(
                    user_id, username, operation_type, entity_type, entity_id, entity_label,
                    previous_values, new_values, status, reversal_status, requires_approval, reason, created_at
                ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    user["id"], user["username"], "reset", "system_reset", None,
                    "Selective Data Reset",
                    "", f'{{"mode":"{mode}","total_rows":{total_deleted}}}',
                    "completed", "non_reversible", 1, "System Data Reset", now_sec(),
                ),
            )
        con.commit()
    except Exception as exc:
        con.rollback()
        return False, f"فشلت عملية إعادة التعيين وتم التراجع بالكامل دون تغيير البيانات: {exc}"

    db.push_event("reset")
    return True, {
        "mode": mode,
        "backup_file": backup_path,
        "backup_name": os.path.basename(backup_path),
        "categories": sorted(selected),
        "deleted": deleted,
        "total_deleted": sum(deleted.values()),
        "integrity_check": "ok",
        "executed_at": now_sec(),
        "executed_by": user["username"],
    }
