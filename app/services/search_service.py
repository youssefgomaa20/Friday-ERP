# -*- coding: utf-8 -*-
"""Global Smart Search Service — parameterized SQL, strict RBAC permissions, category & date filtering."""
import db
from db import can, money, num


SEARCH_CATEGORIES = [
    ("sales_invoice", "فواتير البيع", "invoices"),
    ("purchase_invoice", "فواتير الشراء", "invoices"),
    ("product", "المنتجات", "products"),
    ("client", "العملاء", "clients"),
    ("supplier", "الموردون", "suppliers"),
    ("employee", "الموظفون", "employees"),
    ("payment", "المدفوعات والتحصيلات", "payments"),
    ("expense", "المصروفات", "expenses"),
    ("inventory", "سجلات المخزون والتشغيلات", "products"),
    ("task", "المهام", None),
]


def _escape_like(s):
    return (s or "").replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def allowed_categories_for(user):
    """Return list of (key, label) categories the user is authorized to search."""
    out = []
    for key, label, perm in SEARCH_CATEGORIES:
        if perm is None or can(user, perm):
            out.append({"key": key, "label": label})
        elif key == "employee" and user and user.get("employee_id"):
            out.append({"key": key, "label": label})
    return out


def _invoice_status_ar(status, total, paid):
    if status == "returned":
        return "مرتجع"
    if status == "cancelled":
        return "ملغاة"
    if status == "draft":
        return "مسودة"
    t = float(total or 0)
    p = float(paid or 0)
    if t > 0 and p >= t - 0.001:
        return "مدفوعة"
    if p > 0:
        return "جزئية"
    return "غير مدفوعة"


def global_search(con, user, query="", category="all", dfrom="", dto="", limit=30, page=1):
    """Search across all authorized ERP entities with parameterized SQL and pagination."""
    if not user:
        return {"ok": False, "error": "Unauthorized", "results": [], "total": 0, "allowed_categories": []}

    q = (query or "").strip()
    cat = (category or "all").strip()
    dfrom = (dfrom or "").strip()[:10]
    dto = (dto or "").strip()[:10]
    limit = max(1, min(int(limit or 30), 100))
    page = max(1, int(page or 1))
    offset = (page - 1) * limit

    allowed = allowed_categories_for(user)
    allowed_keys = {c["key"] for c in allowed}
    if not q:
        return {
            "ok": True,
            "query": "",
            "category": cat,
            "page": page,
            "limit": limit,
            "total": 0,
            "results": [],
            "counts": {},
            "allowed_categories": allowed,
        }

    esc_q = _escape_like(q)
    pat = f"%{esc_q}%"
    id_q = q.lstrip("#").strip()
    exact_id = int(id_q) if id_q.isdigit() else -1

    # When searching all categories, fetch top N per category to keep results balanced and fast
    per_cat_limit = 6 if cat == "all" else (limit + offset)
    targets = [cat] if (cat != "all" and cat in allowed_keys) else [c["key"] for c in allowed]

    results = []
    counts = {}

    def _date_clause(col):
        sql = ""
        params = []
        if dfrom:
            sql += f" AND {col} >= ?"
            params.append(dfrom)
        if dto:
            sql += f" AND {col} <= ?"
            params.append(dto)
        return sql, params

    # 1. Sales Invoices
    if "sales_invoice" in targets:
        dc, dp = _date_clause("v.date")
        rows = con.execute(
            f"""
            SELECT v.id, v.date, v.total, v.paid, v.status, v.notes, v.created_by,
                   COALESCE(c.name, '—') AS party_name, COALESCE(c.phone, '') AS party_phone
            FROM invoices v
            LEFT JOIN clients c ON c.id = v.party_id
            WHERE v.kind = 'sale'
              AND (v.id = ? OR CAST(v.id AS TEXT) LIKE ? ESCAPE '\\'
                   OR COALESCE(c.name,'') LIKE ? ESCAPE '\\'
                   OR COALESCE(c.phone,'') LIKE ? ESCAPE '\\'
                   OR COALESCE(v.notes,'') LIKE ? ESCAPE '\\'
                   OR COALESCE(v.created_by,'') LIKE ? ESCAPE '\\')
              {dc}
            ORDER BY (v.id = ?) DESC, v.id DESC
            LIMIT ?
            """,
            (exact_id, pat, pat, pat, pat, pat, *dp, exact_id, per_cat_limit),
        ).fetchall()
        counts["sales_invoice"] = len(rows)
        for r in rows:
            st_lbl = _invoice_status_ar(r["status"], r["total"], r["paid"])
            results.append({
                "category": "sales_invoice",
                "category_label": "فاتورة بيع",
                "id": r["id"],
                "title": f"فاتورة بيع #{r['id']} — {r['party_name']}",
                "subtitle": f"{r['date']} · الإجمالي {money(r['total'])} ج.م · المدفوع {money(r['paid'])} ج.م · {st_lbl}",
                "meta": r["party_phone"] or r["notes"] or "",
                "date": r["date"],
                "badge": st_lbl,
                "url": f"/invoices/{r['id']}",
            })

    # 2. Purchase Invoices
    if "purchase_invoice" in targets:
        dc, dp = _date_clause("v.date")
        rows = con.execute(
            f"""
            SELECT v.id, v.date, v.total, v.paid, v.status, v.notes, v.created_by,
                   COALESCE(s.name, '—') AS party_name, COALESCE(s.phone, '') AS party_phone
            FROM invoices v
            LEFT JOIN suppliers s ON s.id = v.party_id
            WHERE v.kind = 'purchase'
              AND (v.id = ? OR CAST(v.id AS TEXT) LIKE ? ESCAPE '\\'
                   OR COALESCE(s.name,'') LIKE ? ESCAPE '\\'
                   OR COALESCE(s.phone,'') LIKE ? ESCAPE '\\'
                   OR COALESCE(v.notes,'') LIKE ? ESCAPE '\\'
                   OR COALESCE(v.created_by,'') LIKE ? ESCAPE '\\')
              {dc}
            ORDER BY (v.id = ?) DESC, v.id DESC
            LIMIT ?
            """,
            (exact_id, pat, pat, pat, pat, pat, *dp, exact_id, per_cat_limit),
        ).fetchall()
        counts["purchase_invoice"] = len(rows)
        for r in rows:
            st_lbl = _invoice_status_ar(r["status"], r["total"], r["paid"])
            results.append({
                "category": "purchase_invoice",
                "category_label": "فاتورة شراء",
                "id": r["id"],
                "title": f"فاتورة شراء #{r['id']} — {r['party_name']}",
                "subtitle": f"{r['date']} · الإجمالي {money(r['total'])} ج.م · المدفوع {money(r['paid'])} ج.م · {st_lbl}",
                "meta": r["party_phone"] or r["notes"] or "",
                "date": r["date"],
                "badge": st_lbl,
                "url": f"/invoices/{r['id']}",
            })

    # 3. Products
    if "product" in targets:
        rows = con.execute(
            """
            SELECT id, name, category, unit, barcode, price_retail, price_wholesale, stock, min_stock
            FROM products
            WHERE active = 1
              AND (id = ? OR name LIKE ? ESCAPE '\\'
                   OR COALESCE(barcode,'') LIKE ? ESCAPE '\\'
                   OR COALESCE(category,'') LIKE ? ESCAPE '\\')
            ORDER BY (id = ?) DESC, name ASC
            LIMIT ?
            """,
            (exact_id, pat, pat, pat, exact_id, per_cat_limit),
        ).fetchall()
        counts["product"] = len(rows)
        for r in rows:
            low = r["stock"] <= (r["min_stock"] or 0)
            results.append({
                "category": "product",
                "category_label": "منتج",
                "id": r["id"],
                "title": f"{r['name']} (#{r['id']})",
                "subtitle": f"مخزون: {money(num(r['stock']))} {r['unit']} · تجزئة: {money(r['price_retail'])} · جملة: {money(r['price_wholesale'])}",
                "meta": f"باركود: {r['barcode']}" if r["barcode"] else (r["category"] or ""),
                "date": "",
                "badge": "قرب يخلص" if low else "متوفر",
                "url": f"/products/{r['id']}",
            })

    # 4. Clients
    if "client" in targets:
        rows = con.execute(
            """
            SELECT id, name, phone, phone2, type, address, email
            FROM clients
            WHERE active = 1
              AND (id = ? OR name LIKE ? ESCAPE '\\'
                   OR COALESCE(phone,'') LIKE ? ESCAPE '\\'
                   OR COALESCE(phone2,'') LIKE ? ESCAPE '\\'
                   OR COALESCE(email,'') LIKE ? ESCAPE '\\'
                   OR COALESCE(address,'') LIKE ? ESCAPE '\\')
            ORDER BY (id = ?) DESC, name ASC
            LIMIT ?
            """,
            (exact_id, pat, pat, pat, pat, pat, exact_id, per_cat_limit),
        ).fetchall()
        counts["client"] = len(rows)
        for r in rows:
            typ_lbl = "جملة" if r["type"] == "wholesale" else "تجزئة"
            results.append({
                "category": "client",
                "category_label": "عميل",
                "id": r["id"],
                "title": f"{r['name']} (#{r['id']})",
                "subtitle": f"تليفون: {r['phone'] or '—'} · {typ_lbl}" + (f" · {r['address']}" if r["address"] else ""),
                "meta": r["email"] or r["phone2"] or "",
                "date": "",
                "badge": typ_lbl,
                "url": f"/clients/{r['id']}",
            })

    # 5. Suppliers
    if "supplier" in targets:
        rows = con.execute(
            """
            SELECT id, name, company, phone, phone2, address
            FROM suppliers
            WHERE active = 1
              AND (id = ? OR name LIKE ? ESCAPE '\\'
                   OR COALESCE(company,'') LIKE ? ESCAPE '\\'
                   OR COALESCE(phone,'') LIKE ? ESCAPE '\\'
                   OR COALESCE(phone2,'') LIKE ? ESCAPE '\\'
                   OR COALESCE(address,'') LIKE ? ESCAPE '\\')
            ORDER BY (id = ?) DESC, name ASC
            LIMIT ?
            """,
            (exact_id, pat, pat, pat, pat, pat, exact_id, per_cat_limit),
        ).fetchall()
        counts["supplier"] = len(rows)
        for r in rows:
            results.append({
                "category": "supplier",
                "category_label": "مورد",
                "id": r["id"],
                "title": f"{r['name']} (#{r['id']})",
                "subtitle": f"{r['company'] or 'مورد'} · تليفون: {r['phone'] or '—'}",
                "meta": r["address"] or r["phone2"] or "",
                "date": "",
                "badge": "مورد",
                "url": f"/suppliers/{r['id']}",
            })

    # 6. Employees
    if "employee" in targets:
        emp_scope = ""
        emp_args = []
        if not can(user, "employees"):
            emp_scope = " AND id = ?"
            emp_args.append(user.get("employee_id") or -1)
        rows = con.execute(
            f"""
            SELECT id, name, phone, role, department, hired
            FROM employees
            WHERE active = 1 {emp_scope}
              AND (id = ? OR name LIKE ? ESCAPE '\\'
                   OR COALESCE(phone,'') LIKE ? ESCAPE '\\'
                   OR COALESCE(role,'') LIKE ? ESCAPE '\\'
                   OR COALESCE(department,'') LIKE ? ESCAPE '\\')
            ORDER BY (id = ?) DESC, name ASC
            LIMIT ?
            """,
            (*emp_args, exact_id, pat, pat, pat, pat, exact_id, per_cat_limit),
        ).fetchall()
        counts["employee"] = len(rows)
        for r in rows:
            dept = r["department"] if "department" in r.keys() and r["department"] else ""
            results.append({
                "category": "employee",
                "category_label": "موظف",
                "id": r["id"],
                "title": f"{r['name']} (#{r['id']})",
                "subtitle": f"{r['role'] or 'موظف'}" + (f" · {dept}" if dept else "") + (f" · {r['phone']}" if r["phone"] else ""),
                "meta": r["hired"] or "",
                "date": r["hired"] or "",
                "badge": dept or "موظف",
                "url": f"/employees/{r['id']}",
            })

    # 7. Payments
    if "payment" in targets:
        dc, dp = _date_clause("p.date")
        rows = con.execute(
            f"""
            SELECT p.id, p.direction, p.party_kind, p.party_id, p.invoice_id, p.amount, p.date, p.method, p.notes,
                   COALESCE(c.name, s.name, '—') AS party_name
            FROM payments p
            LEFT JOIN clients c ON p.party_kind = 'client' AND c.id = p.party_id
            LEFT JOIN suppliers s ON p.party_kind = 'supplier' AND s.id = p.party_id
            WHERE (p.id = ? OR CAST(p.id AS TEXT) LIKE ? ESCAPE '\\'
                   OR CAST(COALESCE(p.invoice_id,'') AS TEXT) LIKE ? ESCAPE '\\'
                   OR COALESCE(c.name,'') LIKE ? ESCAPE '\\'
                   OR COALESCE(s.name,'') LIKE ? ESCAPE '\\'
                   OR COALESCE(p.method,'') LIKE ? ESCAPE '\\'
                   OR COALESCE(p.notes,'') LIKE ? ESCAPE '\\')
              {dc}
            ORDER BY (p.id = ?) DESC, p.id DESC
            LIMIT ?
            """,
            (exact_id, pat, pat, pat, pat, pat, pat, *dp, exact_id, per_cat_limit),
        ).fetchall()
        counts["payment"] = len(rows)
        for r in rows:
            kind_lbl = "تحصيل" if r["direction"] == "collect" else "دفع"
            results.append({
                "category": "payment",
                "category_label": "دفعة مالية",
                "id": r["id"],
                "title": f"{kind_lbl} #{r['id']} — {r['party_name']}",
                "subtitle": f"{r['date']} · {money(r['amount'])} ج.م · {r['method']}" + (f" · فاتورة #{r['invoice_id']}" if r["invoice_id"] else ""),
                "meta": r["notes"] or "",
                "date": r["date"],
                "badge": kind_lbl,
                "url": f"/payments/{r['id']}",
            })

    # 8. Expenses
    if "expense" in targets:
        dc, dp = _date_clause("date")
        rows = con.execute(
            f"""
            SELECT id, date, category, amount, notes
            FROM expenses
            WHERE COALESCE(active, 1) = 1
              AND (id = ? OR category LIKE ? ESCAPE '\\' OR COALESCE(notes,'') LIKE ? ESCAPE '\\' OR date LIKE ? ESCAPE '\\')
              {dc}
            ORDER BY (id = ?) DESC, date DESC, id DESC
            LIMIT ?
            """,
            (exact_id, pat, pat, pat, *dp, exact_id, per_cat_limit),
        ).fetchall()
        counts["expense"] = len(rows)
        for r in rows:
            results.append({
                "category": "expense",
                "category_label": "مصروف",
                "id": r["id"],
                "title": f"مصروف #{r['id']} — {r['category']}",
                "subtitle": f"{r['date']} · {money(r['amount'])} ج.م" + (f" · {r['notes']}" if r["notes"] else ""),
                "meta": r["notes"] or "",
                "date": r["date"],
                "badge": r["category"],
                "url": "/expenses",
            })

    # 9. Inventory Records / Batches
    if "inventory" in targets:
        dc, dp = _date_clause("b.date")
        rows = con.execute(
            f"""
            SELECT b.id, b.product_id, b.purchase_invoice_id, b.qty_in, b.qty_remaining, b.cost, b.expiry_date, b.date,
                   p.name AS prod_name, p.unit AS prod_unit, p.barcode AS prod_barcode
            FROM batches b
            JOIN products p ON p.id = b.product_id
            WHERE p.active = 1
              AND (b.id = ? OR p.name LIKE ? ESCAPE '\\' OR COALESCE(p.barcode,'') LIKE ? ESCAPE '\\' OR COALESCE(b.expiry_date,'') LIKE ? ESCAPE '\\')
              {dc}
            ORDER BY (b.id = ?) DESC, b.id DESC
            LIMIT ?
            """,
            (exact_id, pat, pat, pat, *dp, exact_id, per_cat_limit),
        ).fetchall()
        counts["inventory"] = len(rows)
        for r in rows:
            results.append({
                "category": "inventory",
                "category_label": "سجل مخزون / تشغيلة",
                "id": r["id"],
                "title": f"تشغيلة #{r['id']} — {r['prod_name']}",
                "subtitle": f"المتبقي {money(num(r['qty_remaining']))} / {money(num(r['qty_in']))} {r['prod_unit']} · {r['date']}" + (f" · صلاحية {r['expiry_date']}" if r["expiry_date"] else ""),
                "meta": r["prod_barcode"] or "",
                "date": r["date"],
                "badge": "مخزون",
                "url": f"/products/{r['product_id']}",
            })

    # 10. Tasks
    if "task" in targets:
        dc, dp = _date_clause("substr(t.created_at,1,10)")
        t_scope = ""
        t_args = []
        if not can(user, "tasks_manage"):
            t_scope = " AND (t.assigned_to = ? OR t.created_by = ?)"
            t_args = [user["id"], user["id"]]
        rows = con.execute(
            f"""
            SELECT t.id, t.title, t.status, t.priority, t.due_date, t.team_label,
                   COALESCE(NULLIF(u.display_name,''), u.username, '—') AS assignee
            FROM tasks t
            LEFT JOIN users u ON u.id = t.assigned_to
            WHERE COALESCE(t.active, 1) = 1 {t_scope}
              AND (t.id = ? OR t.title LIKE ? ESCAPE '\\' OR COALESCE(t.description,'') LIKE ? ESCAPE '\\' OR COALESCE(t.team_label,'') LIKE ? ESCAPE '\\')
              {dc}
            ORDER BY (t.id = ?) DESC, t.id DESC
            LIMIT ?
            """,
            (*t_args, exact_id, pat, pat, pat, *dp, exact_id, per_cat_limit),
        ).fetchall()
        counts["task"] = len(rows)
        st_ar = {"todo": "قيد الانتظار", "in_progress": "جاري التنفيذ", "review": "تحت المراجعة", "completed": "مكتملة", "cancelled": "ملغاة"}
        for r in rows:
            results.append({
                "category": "task",
                "category_label": "مهمة",
                "id": r["id"],
                "title": f"مهمة #{r['id']} — {r['title']}",
                "subtitle": f"{st_ar.get(r['status'], r['status'])} · المسؤول: {r['assignee']}" + (f" · استحقاق {r['due_date']}" if r["due_date"] else ""),
                "meta": r["team_label"] or "",
                "date": r["due_date"] or "",
                "badge": st_ar.get(r["status"], r["status"]),
                "url": f"/tasks/{r['id']}",
            })

    total = len(results)
    paged = results[offset:offset + limit] if cat != "all" else results[:limit]
    return {
        "ok": True,
        "query": q,
        "category": cat,
        "page": page,
        "limit": limit,
        "total": total,
        "results": paged,
        "counts": counts,
        "allowed_categories": allowed,
    }
