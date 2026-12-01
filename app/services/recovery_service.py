# -*- coding: utf-8 -*-
"""Undo & Recovery Center Service — Operation History, Safe Reversals, Financial/Inventory Protection, and Recycle Bin."""
import json
import db
from db import now, now_sec, today, money, num, can


SENSITIVE_ENTITIES = {"invoice", "payment", "inventory_adjust"}

OP_TYPE_LABELS = {
    "create": "إنشاء",
    "update": "تعديل",
    "delete": "حذف",
    "adjust": "تسوية مخزون",
    "finalize": "اعتماد",
    "reopen": "فك حماية",
    "cancel": "إلغاء",
    "return": "مرتجع",
    "reverse": "عكس عملية",
    "restore": "استعادة سجل",
    "purge": "حذف نهائي",
}

ENTITY_TYPE_LABELS = {
    "product": "منتج",
    "catalog": "منتج كتالوج",
    "client": "عميل",
    "supplier": "مورد",
    "invoice": "فاتورة",
    "payment": "حركة مالية",
    "expense": "مصروف",
    "inventory_adjust": "تعديل مخزون",
    "employee": "موظف",
    "task": "مهمة",
    "shift": "وردية",
    "goal": "هدف KPI",
    "request": "طلب رقمي",
    "kb": "مقال معرفة",
    "notification": "إشعار",
    "user": "مستخدم",
}

ENTITY_MODULE_MAP = {
    "product": ("products", "المنتجات"),
    "catalog": ("products", "كتالوج الأسعار"),
    "client": ("clients", "العملاء"),
    "supplier": ("suppliers", "الموردون"),
    "employee": ("employees", "الموظفون"),
    "expense": ("expenses", "المصروفات"),
    "task": ("tasks", "المهام"),
    "shift": ("shifts", "الورديات"),
    "goal": ("goals", "الأهداف و KPIs"),
    "request": ("requests", "الطلبات الرقمية"),
    "kb": ("kb", "قاعدة المعرفة"),
    "notification": ("notifications", "الإشعارات"),
    "user": ("users", "المستخدمون"),
}

REVERSAL_STATUS_LABELS = {
    "reversible": ("b", "قابل للتراجع"),
    "reversed": ("g", "تم التراجع / العكس"),
    "restored": ("g", "تمت الاستعادة"),
    "protected": ("y", "محمي مالياً/مخزونياً"),
    "non_reversible": ("p", "غير قابل للتراجع"),
    "purged": ("r", "محذوف نهائياً"),
}


def _json_dumps(obj):
    if obj is None or obj == "":
        return ""
    if isinstance(obj, str):
        return obj
    return json.dumps(obj, ensure_ascii=False)


def _json_loads(raw):
    if not raw:
        return {}
    if isinstance(raw, dict):
        return raw
    try:
        v = json.loads(raw)
        return v if isinstance(v, dict) else {"value": v}
    except Exception:
        return {"value": str(raw)}


def record_op(
    con,
    user,
    op_type,
    entity_type,
    entity_id=None,
    entity_label="",
    prev_vals=None,
    new_vals=None,
    status="completed",
    reversal_status="reversible",
    requires_approval=False,
    reason="",
):
    """Record a structured operation in operation_history."""
    uid = user.get("id") if isinstance(user, dict) else None
    uname = user.get("username", "") if isinstance(user, dict) else str(user or "")
    req_app = 1 if (requires_approval or entity_type in SENSITIVE_ENTITIES) else 0
    cur = con.execute(
        """
        INSERT INTO operation_history(
            user_id, username, operation_type, entity_type, entity_id, entity_label,
            previous_values, new_values, status, reversal_status,
            requires_approval, reason, created_at
        ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)
        """,
        (
            uid,
            uname,
            op_type,
            entity_type,
            entity_id,
            entity_label or "",
            _json_dumps(prev_vals),
            _json_dumps(new_vals),
            status,
            reversal_status,
            req_app,
            reason or "",
            now_sec(),
        ),
    )
    return cur.lastrowid


def list_operations(con, filter_user="", op_type="", entity_type="", rev_status="", dfrom="", dto="", q="", page=1, per_page=35):
    conds, args = [], []
    if filter_user:
        conds.append("username = ?")
        args.append(filter_user)
    if op_type:
        conds.append("operation_type = ?")
        args.append(op_type)
    if entity_type:
        conds.append("entity_type = ?")
        args.append(entity_type)
    if rev_status:
        conds.append("reversal_status = ?")
        args.append(rev_status)
    if dfrom:
        conds.append("substr(created_at,1,10) >= ?")
        args.append(dfrom)
    if dto:
        conds.append("substr(created_at,1,10) <= ?")
        args.append(dto)
    if q:
        pat = "%" + q + "%"
        conds.append("(username LIKE ? OR entity_label LIKE ? OR previous_values LIKE ? OR new_values LIKE ? OR reason LIKE ? OR CAST(id AS TEXT)=? OR CAST(entity_id AS TEXT)=?)")
        args += [pat, pat, pat, pat, pat, q.lstrip("#"), q.lstrip("#")]
    where = (" WHERE " + " AND ".join(conds)) if conds else ""
    page = max(1, int(page or 1))
    total = con.execute(f"SELECT COUNT(*) c FROM operation_history{where}", args).fetchone()["c"]
    total_pages = max(1, (total + per_page - 1) // per_page)
    page = min(page, total_pages)
    offset = (page - 1) * per_page
    rows = con.execute(
        f"SELECT * FROM operation_history{where} ORDER BY id DESC LIMIT ? OFFSET ?",
        (*args, per_page, offset),
    ).fetchall()
    return rows, total, page, total_pages


def get_operation(con, op_id):
    return con.execute("SELECT * FROM operation_history WHERE id=?", (op_id,)).fetchone()


def _fields_match(row_dict, expected_dict, keys):
    """Verify current DB fields match expected snapshot values so silent concurrent overwrites don't happen."""
    mismatches = []
    for k in keys:
        if k not in expected_dict or k not in row_dict:
            continue
        cur_v = row_dict[k]
        exp_v = expected_dict[k]
        if isinstance(cur_v, float) or isinstance(exp_v, float):
            try:
                if abs(float(cur_v or 0) - float(exp_v or 0)) > 0.001:
                    mismatches.append((k, exp_v, cur_v))
                continue
            except (TypeError, ValueError):
                pass
        if str(cur_v if cur_v is not None else "") != str(exp_v if exp_v is not None else ""):
            mismatches.append((k, exp_v, cur_v))
    return mismatches


def inspect_undo_impact(con, user, op_id):
    """Evaluate whether an operation can be safely undone, why, and what it will change."""
    op = get_operation(con, op_id)
    if not op:
        return {"ok": False, "can_undo": False, "message": "العملية غير موجودة", "impact": [], "requires_approval": False}

    if not can(user, "recovery"):
        return {"ok": False, "can_undo": False, "message": "صلاحيتك لا تسمح بالتراجع عن العمليات", "impact": [], "requires_approval": False}

    if op["reversal_status"] in ("reversed", "restored", "purged"):
        return {"ok": True, "can_undo": False, "message": "تم تنفيذ التراجع أو الاستعادة لهذه العملية بالفعل.", "impact": [], "requires_approval": False, "op": op}

    if op["reversal_status"] in ("non_reversible", "protected") or op["operation_type"] in ("reverse", "restore", "purge"):
        return {"ok": True, "can_undo": False, "message": "هذه العملية غير قابلة للتراجع المباشر.", "impact": [], "requires_approval": False, "op": op}

    etype = op["entity_type"]
    eid = op["entity_id"]
    otype = op["operation_type"]
    prev_d = _json_loads(op["previous_values"])
    new_d = _json_loads(op["new_values"])
    impact = []
    needs_approval = bool(op["requires_approval"] or etype in SENSITIVE_ENTITIES)

    if etype == "product":
        p = con.execute("SELECT * FROM products WHERE id=?", (eid,)).fetchone()
        if not p:
            return {"ok": True, "can_undo": False, "message": "المنتج لم يعد موجوداً في قاعدة البيانات.", "impact": [], "op": op}
        if otype == "create":
            inv_cnt = con.execute("SELECT COUNT(*) c FROM invoice_items WHERE product_id=?", (eid,)).fetchone()["c"]
            if inv_cnt > 0:
                return {"ok": True, "can_undo": False, "message": "لا يمكن التراجع عن إنشاء منتج مرتبط بفواتير مسجلة؛ يمكنك أرشفته عبر الحذف الآمن.", "impact": [], "op": op}
            if not p["active"]:
                return {"ok": True, "can_undo": False, "message": "المنتج محذوف بالفعل.", "impact": [], "op": op}
            impact.append(f"سيتم نقل المنتج «{p['name']}» إلى سلة المحذوفات (حذف ناعم).")
        elif otype == "update":
            if not p["active"]:
                return {"ok": True, "can_undo": False, "message": "المنتج محذوف حالياً؛ استعده من سلة المحذوفات أولاً.", "impact": [], "op": op}
            check_keys = [k for k in ("name", "cost", "price_wholesale", "price_retail", "barcode", "unit", "category") if k in new_d]
            mm = _fields_match(dict(p), new_d, check_keys)
            if mm:
                flds = "، ".join(m[0] for m in mm)
                return {"ok": True, "can_undo": False, "message": f"تم تعديل المنتج لاحقاً في الحقول ({flds})؛ لا يمكن التراجع الأعمى لتجنب فقدان التعديلات الأحدث.", "impact": [], "op": op}
            if "stock" in prev_d and "stock" in new_d:
                delta = float(new_d["stock"] or 0) - float(prev_d["stock"] or 0)
                if abs(delta) > 0.0001 and (float(p["stock"] or 0) - delta) < -0.0001:
                    return {"ok": True, "can_undo": False, "message": "تم صرف جزء من المخزون لاحقاً ولا يمكن عكس تعديل الرصيد لأنه سيجعل المخزون سالباً.", "impact": [], "op": op}
            impact.append(f"استعادة القيم السابقة للمنتج «{p['name']}».")
        elif otype == "delete":
            if p["active"]:
                return {"ok": True, "can_undo": False, "message": "المنتج نشط بالفعل.", "impact": [], "op": op}
            if p["barcode"]:
                dup = con.execute("SELECT id, name FROM products WHERE barcode=? AND active=1 AND id!=?", (p["barcode"], eid)).fetchone()
                if dup:
                    return {"ok": True, "can_undo": False, "message": f"لا يمكن الاستعادة لوجود منتج نشط آخر بنفس الباركود ({dup['name']}).", "impact": [], "op": op}
            impact.append(f"استعادة المنتج «{p['name']}» وتفعيله في المخزون.")

    elif etype == "inventory_adjust":
        p = con.execute("SELECT * FROM products WHERE id=?", (eid,)).fetchone()
        if not p or not p["active"]:
            return {"ok": True, "can_undo": False, "message": "المنتج غير موجود أو محذوف.", "impact": [], "op": op}
        delta = float(new_d.get("delta", 0) or 0)
        if delta == 0:
            return {"ok": True, "can_undo": False, "message": "لا يوجد فرق كمية لعكسه.", "impact": [], "op": op}
        target_stock = float(p["stock"] or 0) - delta
        if target_stock < -0.0001:
            return {"ok": True, "can_undo": False, "message": f"لا يمكن عكس تسوية المخزون لأن المخزون الحالي ({num(p['stock'])}) غير كافٍ وسيصبح سالباً ({num(target_stock)}).", "impact": [], "op": op}
        impact.append(f"تسجيل قيد عكسي للمخزون بمقدار {-num(delta):+g} {p['unit']} ليصبح الرصيد {num(target_stock)} {p['unit']}.")

    elif etype == "client":
        c = con.execute("SELECT * FROM clients WHERE id=?", (eid,)).fetchone()
        if not c:
            return {"ok": True, "can_undo": False, "message": "العميل غير موجود.", "impact": [], "op": op}
        if otype == "create":
            inv_cnt = con.execute("SELECT COUNT(*) c FROM invoices WHERE kind='sale' AND party_id=?", (eid,)).fetchone()["c"]
            pay_cnt = con.execute("SELECT COUNT(*) c FROM payments WHERE party_kind='client' AND party_id=?", (eid,)).fetchone()["c"]
            if inv_cnt > 0 or pay_cnt > 0:
                return {"ok": True, "can_undo": False, "message": "العميل مرتبط بفواتير أو مدفوعات؛ لا يمكن التراجع عن إنشائه.", "impact": [], "op": op}
            if not c["active"]:
                return {"ok": True, "can_undo": False, "message": "العميل محذوف بالفعل.", "impact": [], "op": op}
            impact.append(f"نقل العميل «{c['name']}» إلى سلة المحذوفات.")
        elif otype == "update":
            if not c["active"]:
                return {"ok": True, "can_undo": False, "message": "العميل محذوف حالياً.", "impact": [], "op": op}
            check_keys = [k for k in ("name", "phone", "type", "email", "segment", "tags") if k in new_d]
            mm = _fields_match(dict(c), new_d, check_keys)
            if mm:
                return {"ok": True, "can_undo": False, "message": "تغيرت بيانات العميل بعد هذه العملية؛ تعذر التراجع التلقائي لحماية التعديلات الأحدث.", "impact": [], "op": op}
            impact.append(f"إرجاع بيانات العميل «{c['name']}» إلى حالتها السابقة.")
        elif otype == "delete":
            if c["active"]:
                return {"ok": True, "can_undo": False, "message": "العميل نشط بالفعل.", "impact": [], "op": op}
            impact.append(f"استعادة العميل «{c['name']}» من سلة المحذوفات.")

    elif etype == "supplier":
        s = con.execute("SELECT * FROM suppliers WHERE id=?", (eid,)).fetchone()
        if not s:
            return {"ok": True, "can_undo": False, "message": "المورد غير موجود.", "impact": [], "op": op}
        if otype == "create":
            inv_cnt = con.execute("SELECT COUNT(*) c FROM invoices WHERE kind='purchase' AND party_id=?", (eid,)).fetchone()["c"]
            pay_cnt = con.execute("SELECT COUNT(*) c FROM payments WHERE party_kind='supplier' AND party_id=?", (eid,)).fetchone()["c"]
            if inv_cnt > 0 or pay_cnt > 0:
                return {"ok": True, "can_undo": False, "message": "المورد مرتبط بفواتير أو مدفوعات؛ لا يمكن التراجع عن إنشائه.", "impact": [], "op": op}
            impact.append(f"نقل المورد «{s['name']}» إلى سلة المحذوفات.")
        elif otype == "update":
            if not s["active"]:
                return {"ok": True, "can_undo": False, "message": "المورد محذوف حالياً.", "impact": [], "op": op}
            check_keys = [k for k in ("name", "phone", "company", "address") if k in new_d]
            mm = _fields_match(dict(s), new_d, check_keys)
            if mm:
                return {"ok": True, "can_undo": False, "message": "تغيرت بيانات المورد بعد هذه العملية.", "impact": [], "op": op}
            impact.append(f"إرجاع بيانات المورد «{s['name']}» إلى حالتها السابقة.")
        elif otype == "delete":
            if s["active"]:
                return {"ok": True, "can_undo": False, "message": "المورد نشط بالفعل.", "impact": [], "op": op}
            impact.append(f"استعادة المورد «{s['name']}» من سلة المحذوفات.")

    elif etype == "expense":
        ex = con.execute("SELECT * FROM expenses WHERE id=?", (eid,)).fetchone()
        if not ex:
            return {"ok": True, "can_undo": False, "message": "المصروف غير موجود.", "impact": [], "op": op}
        if otype == "create":
            if not (ex["active"] if "active" in ex.keys() else 1):
                return {"ok": True, "can_undo": False, "message": "المصروف محذوف بالفعل.", "impact": [], "op": op}
            impact.append(f"نقل المصروف ({ex['category']} - {money(ex['amount'])} ج.م) إلى سلة المحذوفات.")
        elif otype == "delete":
            impact.append(f"استعادة المصروف ({ex['category']} - {money(ex['amount'])} ج.م).")

    elif etype == "employee":
        em = con.execute("SELECT * FROM employees WHERE id=?", (eid,)).fetchone()
        if not em:
            return {"ok": True, "can_undo": False, "message": "الموظف غير موجود.", "impact": [], "op": op}
        if otype == "delete" and not em["active"]:
            impact.append(f"استعادة ملف الموظف «{em['name']}».")
        elif otype == "update" and em["active"]:
            check_keys = [k for k in ("name", "role", "department", "phone", "salary") if k in new_d]
            mm = _fields_match(dict(em), new_d, check_keys)
            if mm:
                return {"ok": True, "can_undo": False, "message": "تغيرت بيانات الموظف بعد هذه العملية.", "impact": [], "op": op}
            impact.append(f"استعادة البيانات السابقة للموظف «{em['name']}».")
        else:
            return {"ok": True, "can_undo": False, "message": "لا يمكن التراجع عن هذه العملية للموظف.", "impact": [], "op": op}

    elif etype == "task":
        t = con.execute("SELECT * FROM tasks WHERE id=?", (eid,)).fetchone()
        if not t:
            return {"ok": True, "can_undo": False, "message": "المهمة غير موجودة.", "impact": [], "op": op}
        if otype == "delete" and not (t["active"] if "active" in t.keys() else 1):
            impact.append(f"استعادة المهمة «{t['title']}».")
        elif otype == "update" and (t["active"] if "active" in t.keys() else 1):
            impact.append(f"إرجاع حالة المهمة «{t['title']}» إلى القيم السابقة.")
        else:
            return {"ok": True, "can_undo": False, "message": "هذه العملية للمهمة لا تدعم التراجع المباشر.", "impact": [], "op": op}

    elif etype == "invoice":
        v = con.execute("SELECT * FROM invoices WHERE id=?", (eid,)).fetchone()
        if not v:
            return {"ok": True, "can_undo": False, "message": "الفاتورة غير موجودة.", "impact": [], "op": op}
        if otype in ("create", "finalize", "update"):
            if v["status"] in ("returned", "cancelled"):
                return {"ok": True, "can_undo": False, "message": "الفاتورة ملغاة أو مرتجعة بالفعل ولا يمكن عكسها مرتين.", "impact": [], "op": op}
            if v["kind"] == "purchase":
                # Verify batches from this purchase invoice have NOT been sold
                for b in con.execute("SELECT b.qty_in, b.qty_remaining, p.name FROM batches b JOIN products p ON p.id=b.product_id WHERE b.purchase_invoice_id=?", (eid,)).fetchall():
                    if float(b["qty_remaining"] or 0) + 0.0001 < float(b["qty_in"] or 0):
                        return {"ok": True, "can_undo": False, "message": f"لا يمكن عكس فاتورة الشراء #{eid} لأنه تم بيع جزء من كمية «{b['name']}» بالفعل.", "impact": [], "op": op}
                for it in con.execute("SELECT it.product_id, it.qty, it.factor, p.stock, p.name FROM invoice_items it JOIN products p ON p.id=it.product_id WHERE it.invoice_id=?", (eid,)).fetchall():
                    need = float(it["qty"] or 0) * float(it["factor"] or 1)
                    if float(it["stock"] or 0) + 0.0001 < need:
                        return {"ok": True, "can_undo": False, "message": f"لا يمكن عكس فاتورة الشراء #{eid} لأن المخزون الحالي من «{it['name']}» غير كافٍ.", "impact": [], "op": op}
            pays = con.execute("SELECT COALESCE(SUM(amount),0) s FROM payments WHERE invoice_id=?", (eid,)).fetchone()["s"]
            impact.append(f"تنفيذ عكس محاسبي آمن (Void + قيد عكسي) للفاتورة #{eid} دون حذف السجل التاريخي.")
            if v["kind"] == "sale":
                impact.append("إرجاع كميات الأصناف للمخزون وإضافة تشغيلات استرجاع.")
            else:
                impact.append("خصم كميات الشراء من المخزون والتشغيلات بعد التحقق من الرصيد.")
            if float(pays or 0) > 0:
                impact.append(f"إنشاء قيد دفع عكسي بقيمة {money(pays)} ج.م للحفاظ على توازن كشف الحساب.")
            needs_approval = True
        else:
            return {"ok": True, "can_undo": False, "message": "حالة الفاتورة لا تقبل التراجع المباشر حفاظاً على سلامة الدفاتر.", "impact": [], "op": op}

    elif etype == "payment":
        p = con.execute("SELECT * FROM payments WHERE id=?", (eid,)).fetchone()
        if not p:
            return {"ok": True, "can_undo": False, "message": "الحركة المالية غير موجودة.", "impact": [], "op": op}
        if p["is_reversal"] if "is_reversal" in p.keys() else 0:
            return {"ok": True, "can_undo": False, "message": "هذا قيد عكسي بالفعل ولا يمكن عكسه.", "impact": [], "op": op}
        already_rev = con.execute("SELECT id FROM payments WHERE reversed_payment_id=?", (eid,)).fetchone()
        if already_rev:
            return {"ok": True, "can_undo": False, "message": "تم إصدار قيد عكسي لهذه الدفعة بالفعل.", "impact": [], "op": op}
        if float(p["amount"] or 0) <= 0:
            return {"ok": True, "can_undo": False, "message": "لا يمكن عكس هذه الحركة.", "impact": [], "op": op}
        impact.append(f"إنشاء قيد عكسي بقيمة -{money(p['amount'])} ج.م دون مسح السجل الأصلي للحركة #{eid}.")
        if p["invoice_id"]:
            impact.append(f"تحديث المدفوع على الفاتورة #{p['invoice_id']} بمقدار -{money(p['amount'])} ج.م.")
        needs_approval = True
    else:
        return {"ok": True, "can_undo": False, "message": "هذا النوع من العمليات غير مدعوم للتراجع.", "impact": [], "op": op}

    return {
        "ok": True,
        "can_undo": True,
        "message": "جاهز للتنفيذ الآمن",
        "impact": impact,
        "requires_approval": needs_approval,
        "op": op,
        "prev": prev_d,
        "new": new_d,
    }


def execute_undo(con, user, op_id, reason="", approval_confirmed=False):
    """Safely reverse an operation after impact & state validation, recording audit trails."""
    info = inspect_undo_impact(con, user, op_id)
    if not info.get("can_undo"):
        return False, info.get("message") or "تعذر التراجع عن العملية"
    if info.get("requires_approval") and not approval_confirmed:
        return False, "هذه العملية حساسة مالياً أو مخزونياً وتستلزم تأكيد الموافقة الصريح."

    op = info["op"]
    etype = op["entity_type"]
    eid = op["entity_id"]
    otype = op["operation_type"]
    prev_d = info["prev"]
    uname = user["username"]
    ts = now_sec()
    rsn = (reason or "").strip() or f"تراجع عن العملية #{op_id}"

    if etype == "product":
        if otype == "create":
            con.execute("UPDATE products SET active=0, deleted_at=?, deleted_by=? WHERE id=?", (ts, uname, eid))
        elif otype == "update":
            # Restore fields present in previous_values safely
            allowed_cols = [
                "name", "unit", "category", "cost", "price_wholesale", "price_retail",
                "stock", "min_stock", "barcode", "expiry_date", "unit2", "unit2_factor",
                "unit2_price", "unit2_price_wholesale",
            ]
            sets, vals = [], []
            for col in allowed_cols:
                if col in prev_d:
                    sets.append(f"{col}=?")
                    vals.append(prev_d[col])
            if sets:
                vals.append(eid)
                con.execute(f"UPDATE products SET {', '.join(sets)} WHERE id=?", vals)
        elif otype == "delete":
            con.execute("UPDATE products SET active=1, deleted_at='', deleted_by='' WHERE id=?", (eid,))

    elif etype == "inventory_adjust":
        new_d = info["new"]
        delta = float(new_d.get("delta", 0) or 0)
        p = con.execute("SELECT * FROM products WHERE id=?", (eid,)).fetchone()
        new_stock = round(float(p["stock"] or 0) - delta, 4)
        con.execute("UPDATE products SET stock=? WHERE id=?", (new_stock, eid))
        if delta > 0:
            # Original added stock -> deduct from remaining batches via FEFO
            db.fefo_deduct(con, eid, delta)
        else:
            # Original deducted stock -> add compensating batch
            con.execute(
                "INSERT INTO batches(product_id,purchase_invoice_id,qty_in,qty_remaining,cost,expiry_date,date,created_at) VALUES(?,?,?,?,?,?,?,?)",
                (eid, None, abs(delta), abs(delta), float(p["cost"] or 0), p["expiry_date"] or "", today(), now()),
            )

    elif etype == "client":
        if otype == "create":
            con.execute("UPDATE clients SET active=0, deleted_at=?, deleted_by=? WHERE id=?", (ts, uname, eid))
        elif otype == "update":
            allowed_cols = ["name", "phone", "phone2", "address", "type", "notes", "email", "segment", "tags", "assigned_user_id"]
            sets, vals = [], []
            for col in allowed_cols:
                if col in prev_d:
                    sets.append(f"{col}=?")
                    vals.append(prev_d[col])
            if sets:
                vals.append(eid)
                con.execute(f"UPDATE clients SET {', '.join(sets)} WHERE id=?", vals)
        elif otype == "delete":
            con.execute("UPDATE clients SET active=1, deleted_at='', deleted_by='' WHERE id=?", (eid,))

    elif etype == "supplier":
        if otype == "create":
            con.execute("UPDATE suppliers SET active=0, deleted_at=?, deleted_by=? WHERE id=?", (ts, uname, eid))
        elif otype == "update":
            allowed_cols = ["name", "phone", "phone2", "address", "company", "notes"]
            sets, vals = [], []
            for col in allowed_cols:
                if col in prev_d:
                    sets.append(f"{col}=?")
                    vals.append(prev_d[col])
            if sets:
                vals.append(eid)
                con.execute(f"UPDATE suppliers SET {', '.join(sets)} WHERE id=?", vals)
        elif otype == "delete":
            con.execute("UPDATE suppliers SET active=1, deleted_at='', deleted_by='' WHERE id=?", (eid,))

    elif etype == "expense":
        if otype == "create":
            con.execute("UPDATE expenses SET active=0, deleted_at=?, deleted_by=? WHERE id=?", (ts, uname, eid))
        elif otype == "delete":
            con.execute("UPDATE expenses SET active=1, deleted_at='', deleted_by='' WHERE id=?", (eid,))

    elif etype == "employee":
        if otype == "delete":
            con.execute("UPDATE employees SET active=1, deleted_at='', deleted_by=? WHERE id=?", ("", eid))
        elif otype == "update":
            allowed_cols = ["name", "phone", "role", "salary", "hired", "notes", "department", "job_role", "leave_balance"]
            sets, vals = [], []
            for col in allowed_cols:
                if col in prev_d:
                    sets.append(f"{col}=?")
                    vals.append(prev_d[col])
            if sets:
                vals.append(eid)
                con.execute(f"UPDATE employees SET {', '.join(sets)} WHERE id=?", vals)

    elif etype == "task":
        if otype == "delete":
            con.execute("UPDATE tasks SET active=1, deleted_at='', deleted_by='', updated_at=? WHERE id=?", (ts, eid))
        elif otype == "update":
            allowed_cols = ["status", "progress", "title", "priority", "due_date"]
            sets, vals = [], []
            for col in allowed_cols:
                if col in prev_d:
                    sets.append(f"{col}=?")
                    vals.append(prev_d[col])
            if sets:
                sets.append("updated_at=?")
                vals.extend([ts, eid])
                con.execute(f"UPDATE tasks SET {', '.join(sets)} WHERE id=?", vals)

    elif etype == "invoice":
        v = con.execute("SELECT * FROM invoices WHERE id=?", (eid,)).fetchone()
        for it in con.execute("SELECT * FROM invoice_items WHERE invoice_id=?", (eid,)).fetchall():
            if it["product_id"]:
                bq = float(it["qty"] or 0) * float(it["factor"] or 1)
                if v["kind"] == "sale":
                    con.execute("UPDATE products SET stock=stock+? WHERE id=?", (bq, it["product_id"]))
                    con.execute(
                        "INSERT INTO batches(product_id,purchase_invoice_id,qty_in,qty_remaining,cost,expiry_date,date,created_at) VALUES(?,?,?,?,?,?,?,?)",
                        (it["product_id"], None, bq, bq, float(it["cost"] or 0) / float(it["factor"] or 1), it["expiry_date"] or "", today(), now()),
                    )
                else:
                    con.execute("UPDATE products SET stock=stock-? WHERE id=?", (bq, it["product_id"]))
                    con.execute("UPDATE batches SET qty_remaining=MAX(qty_remaining-?,0) WHERE purchase_invoice_id=? AND product_id=?", (bq, eid, it["product_id"]))
        # Create compensating reversal payment entries for linked positive payments (never erase financial history!)
        linked_pays = con.execute("SELECT * FROM payments WHERE invoice_id=? AND COALESCE(is_reversal,0)=0 AND amount>0", (eid,)).fetchall()
        for lp in linked_pays:
            already = con.execute("SELECT id FROM payments WHERE reversed_payment_id=?", (lp["id"],)).fetchone()
            if not already:
                con.execute(
                    """INSERT INTO payments(direction,party_kind,party_id,invoice_id,amount,date,method,notes,created_at,is_reversal,reversed_payment_id,reversed_by)
                       VALUES(?,?,?,?,?,?,?,?,?,1,?,?)""",
                    (
                        lp["direction"], lp["party_kind"], lp["party_id"], eid,
                        -float(lp["amount"] or 0), today(), lp["method"],
                        f"قيد عكسي لإلغاء فاتورة #{eid} (أصل #{lp['id']}): {rsn}",
                        now(), lp["id"], uname,
                    ),
                )
        con.execute(
            "UPDATE invoices SET status='cancelled', paid=0, locked=1, cancel_reason=?, cancelled_by=?, cancelled_at=?, updated_at=?, updated_by=? WHERE id=?",
            (rsn, uname, ts, ts, uname, eid),
        )
        db.log_invoice_audit(con, eid, uname, "عكس الفاتورة من مركز الاسترداد", rsn, {"الإجمالي": money(v["total"]), "المدفوع المعكوس": money(v["paid"])})

    elif etype == "payment":
        p = con.execute("SELECT * FROM payments WHERE id=?", (eid,)).fetchone()
        amt = float(p["amount"] or 0)
        con.execute(
            """INSERT INTO payments(direction,party_kind,party_id,invoice_id,amount,date,method,notes,created_at,is_reversal,reversed_payment_id,reversed_by)
               VALUES(?,?,?,?,?,?,?,?,?,1,?,?)""",
            (
                p["direction"], p["party_kind"], p["party_id"], p["invoice_id"],
                -amt, today(), p["method"],
                f"قيد عكسي للحركة المالية #{eid}: {rsn}",
                now(), eid, uname,
            ),
        )
        if p["invoice_id"]:
            con.execute("UPDATE invoices SET paid=MAX(paid-?, 0), updated_at=?, updated_by=? WHERE id=?", (amt, ts, uname, p["invoice_id"]))
            db.log_invoice_audit(con, p["invoice_id"], uname, "قيد عكسي لدفعة", rsn, {"الدفعة": f"#{eid}", "المبلغ": money(-amt)})

    rev_op_id = record_op(
        con,
        user,
        "reverse",
        etype,
        eid,
        op["entity_label"],
        prev_vals=info["new"],
        new_vals=prev_d,
        status="completed",
        reversal_status="non_reversible",
        requires_approval=False,
        reason=rsn,
    )
    con.execute(
        "UPDATE operation_history SET reversal_status='reversed', reversed_by=?, reversed_at=?, reversal_op_id=? WHERE id=?",
        (uname, ts, rev_op_id, op_id),
    )
    db.log(
        con,
        uname,
        f"تراجع عن عملية #{op_id} ({ENTITY_TYPE_LABELS.get(etype, etype)})",
        f"{op['entity_label']} — {rsn}",
        link=f"/recovery/{rev_op_id}",
        module="recovery",
        record_type=etype,
        record_id=eid,
        old_values=info["new"],
        new_values=prev_d,
        reason=rsn,
    )
    return True, f"تم تنفيذ التراجع عن العملية #{op_id} بنجاح."


def _can_trash_entity(user, entity_type):
    if can(user, "recovery"):
        return True
    allowed = db.trash_allowed_types(user)
    return bool(allowed and entity_type in allowed)


def list_deleted_records(con, entity_type="", module="", deleted_by="", dfrom="", dto="", q="", user=None):
    """Gather all soft-deleted records across all eligible modules for the Centralized Recycle Bin."""
    items = []
    allowed_types = db.trash_allowed_types(user) if user else None
    ql = (q or "").strip().lower()
    q_id = ql.lstrip("#")
    notif_scope_sql = "SELECT id, title AS label, (kind || ' · ' || COALESCE(body,'')) AS extra, deleted_at, deleted_by, COALESCE(deletion_reason,'') AS reason FROM notifications WHERE COALESCE(active,1)=0"
    notif_scope_params = ()
    if user and not can(user, "recovery") and not can(user, "notifications_manage"):
        notif_scope_sql += " AND target_user_id=?"
        notif_scope_params = (user.get("id") or -1,)
    specs = [
        ("product", "منتج", "SELECT id, name AS label, category AS extra, deleted_at, deleted_by, COALESCE(deletion_reason,'') AS reason FROM products WHERE active=0", ()),
        ("catalog", "منتج كتالوج", "SELECT id, name AS label, (category || ' · ' || price || ' ج.م') AS extra, deleted_at, deleted_by, COALESCE(deletion_reason,'') AS reason FROM product_catalog WHERE COALESCE(active,1)=0", ()),
        ("client", "عميل", "SELECT id, name AS label, phone AS extra, deleted_at, deleted_by, COALESCE(deletion_reason,'') AS reason FROM clients WHERE active=0", ()),
        ("supplier", "مورد", "SELECT id, name AS label, company AS extra, deleted_at, deleted_by, COALESCE(deletion_reason,'') AS reason FROM suppliers WHERE active=0", ()),
        ("employee", "موظف", "SELECT id, name AS label, role AS extra, deleted_at, deleted_by, COALESCE(deletion_reason,'') AS reason FROM employees WHERE active=0", ()),
        ("expense", "مصروف", "SELECT id, (category || ' — ' || amount || ' ج.م') AS label, date || ' ' || COALESCE(notes,'') AS extra, deleted_at, deleted_by, COALESCE(deletion_reason,'') AS reason FROM expenses WHERE COALESCE(active,1)=0", ()),
        ("task", "مهمة", "SELECT id, title AS label, status AS extra, deleted_at, deleted_by, COALESCE(deletion_reason,'') AS reason FROM tasks WHERE COALESCE(active,1)=0", ()),
        ("shift", "وردية", "SELECT id, name AS label, (start_time || '-' || end_time) AS extra, deleted_at, deleted_by, COALESCE(deletion_reason,'') AS reason FROM shifts WHERE COALESCE(active,1)=0", ()),
        ("goal", "هدف KPI", "SELECT id, title AS label, period_key AS extra, deleted_at, deleted_by, COALESCE(deletion_reason,'') AS reason FROM employee_goals WHERE COALESCE(active,1)=0", ()),
        ("request", "طلب رقمي", "SELECT id, title AS label, (req_type || ' · ' || status) AS extra, deleted_at, deleted_by, COALESCE(deletion_reason,'') AS reason FROM employee_requests WHERE COALESCE(active,1)=0", ()),
        ("kb", "مقال معرفة", "SELECT id, title AS label, ('v' || version) AS extra, deleted_at, deleted_by, COALESCE(deletion_reason,'') AS reason FROM kb_articles WHERE COALESCE(active,1)=0", ()),
        ("notification", "إشعار", notif_scope_sql, notif_scope_params),
        ("user", "مستخدم", "SELECT id, username AS label, role AS extra, deleted_at, deleted_by, COALESCE(deletion_reason,'') AS reason FROM users WHERE COALESCE(active,1)=0", ()),
    ]
    prod_meta = {}
    if (not entity_type or entity_type == "product") and (allowed_types is None or "product" in allowed_types):
        for pr in con.execute("SELECT * FROM products WHERE active=0").fetchall():
            prk = pr.keys()
            prod_meta[pr["id"]] = {
                "image": (pr["image"] if "image" in prk else "") or "",
                "code": (pr["code"] if "code" in prk else "") or "",
                "barcode": pr["barcode"] or "",
                "cost": float(pr["cost"] or 0),
                "price_wholesale": float(pr["price_wholesale"] or 0),
                "price_retail": float(pr["price_retail"] or 0),
                "stock": float(pr["stock"] or 0),
                "unit": pr["unit"] or "قطعة",
                "description": (pr["description"] if "description" in prk else "") or "",
                "category": pr["category"] or "",
            }
    for etype, elabel, sql, sql_params in specs:
        if allowed_types is not None and etype not in allowed_types:
            continue
        mod_key, mod_lbl = ENTITY_MODULE_MAP.get(etype, (etype, elabel))
        if entity_type and entity_type != etype:
            continue
        if module and module != mod_key:
            continue
        for r in con.execute(sql + " ORDER BY id DESC", sql_params).fetchall():
            lbl = str(r["label"] or f"#{r['id']}")
            ext = str(r["extra"] or "")
            dat = str(r["deleted_at"] or "")
            dby = str(r["deleted_by"] or "")
            rsn = str(r["reason"] or "")
            pm = prod_meta.get(r["id"]) if etype == "product" else None
            if deleted_by and dby != deleted_by:
                continue
            if dfrom and dat and dat[:10] < dfrom:
                continue
            if dto and dat and dat[:10] > dto:
                continue
            if (dfrom or dto) and not dat:
                continue
            srch_blob = (lbl + " " + ext + " " + rsn + (" " + pm["code"] + " " + pm["barcode"] + " " + pm["description"] if pm else "")).lower()
            if ql and ql not in srch_blob and q_id != str(r["id"]):
                continue
            items.append({
                "entity_type": etype,
                "entity_label": elabel,
                "original_module": mod_key,
                "original_module_label": mod_lbl,
                "id": r["id"],
                "name": lbl,
                "extra": ext,
                "deleted_at": dat or "—",
                "deleted_by": dby or "—",
                "deletion_reason": rsn,
                "meta": pm,
            })
    items.sort(key=lambda x: (x["deleted_at"] != "—", x["deleted_at"], x["id"]), reverse=True)
    return items


def get_deleted_record_detail(con, entity_type, entity_id):
    """Fetch complete details and restoration/purge readiness of a soft-deleted record."""
    table_map = {
        "product": ("products", "active=0", "name"),
        "catalog": ("product_catalog", "COALESCE(active,1)=0", "name"),
        "client": ("clients", "active=0", "name"),
        "supplier": ("suppliers", "active=0", "name"),
        "employee": ("employees", "active=0", "name"),
        "expense": ("expenses", "COALESCE(active,1)=0", "category"),
        "task": ("tasks", "COALESCE(active,1)=0", "title"),
        "shift": ("shifts", "COALESCE(active,1)=0", "name"),
        "goal": ("employee_goals", "COALESCE(active,1)=0", "title"),
        "request": ("employee_requests", "COALESCE(active,1)=0", "title"),
        "kb": ("kb_articles", "COALESCE(active,1)=0", "title"),
        "notification": ("notifications", "COALESCE(active,1)=0", "title"),
        "user": ("users", "COALESCE(active,1)=0", "username"),
    }
    spec = table_map.get(entity_type)
    if not spec:
        return None
    tbl, cond, name_col = spec
    try:
        eid = int(entity_id)
    except (TypeError, ValueError):
        return None
    row = con.execute(f"SELECT * FROM {tbl} WHERE id=? AND {cond}", (eid,)).fetchone()
    if not row:
        return None
    d = dict(row)
    mod_key, mod_lbl = ENTITY_MODULE_MAP.get(entity_type, (entity_type, entity_type))
    label = str(d.get(name_col) or f"#{eid}")
    if entity_type == "expense":
        label = f"{d.get('category', '')} ({money(d.get('amount', 0))})"
    return {
        "entity_type": entity_type,
        "entity_label": ENTITY_TYPE_LABELS.get(entity_type, entity_type),
        "original_module": mod_key,
        "original_module_label": mod_lbl,
        "id": eid,
        "name": label,
        "deleted_at": d.get("deleted_at") or "—",
        "deleted_by": d.get("deleted_by") or "—",
        "deletion_reason": d.get("deletion_reason") or "—",
        "fields": d,
    }


def restore_record(con, user, entity_type, entity_id, reason=""):
    """Restore a soft-deleted record safely with duplicate/conflict detection."""
    if not _can_trash_entity(user, entity_type):
        return False, "غير مسموح باستعادة السجلات"
    uname = user["username"]
    ts = now_sec()
    eid = int(entity_id)

    if entity_type == "product":
        row = con.execute("SELECT * FROM products WHERE id=?", (eid,)).fetchone()
        if not row or row["active"]:
            return False, "المنتج غير موجود في سلة المحذوفات"
        if row["barcode"]:
            dup = con.execute("SELECT id, name FROM products WHERE barcode=? AND active=1 AND id!=?", (row["barcode"], eid)).fetchone()
            if dup:
                return False, f"تعارض باركود: يوجد منتج نشط آخر («{dup['name']}») بنفس الباركود {row['barcode']}."
        dup_name = con.execute("SELECT id FROM products WHERE LOWER(name)=LOWER(?) AND active=1 AND id!=?", (row["name"], eid)).fetchone()
        if dup_name:
            return False, f"يوجد منتج نشط آخر بنفس الاسم («{row['name']}»)."
        con.execute("UPDATE products SET active=1, deleted_at='', deleted_by='', deletion_reason='' WHERE id=?", (eid,))
        label = row["name"]
    elif entity_type == "catalog":
        row = con.execute("SELECT * FROM product_catalog WHERE id=?", (eid,)).fetchone()
        if not row or (row["active"] if "active" in row.keys() else 1):
            return False, "منتج الكتالوج غير موجود في سلة المحذوفات"
        con.execute("UPDATE product_catalog SET active=1, deleted_at='', deleted_by='', deletion_reason='' WHERE id=?", (eid,))
        label = row["name"]
    elif entity_type == "client":
        row = con.execute("SELECT * FROM clients WHERE id=?", (eid,)).fetchone()
        if not row or row["active"]:
            return False, "العميل غير موجود في سلة المحذوفات"
        if row["phone"]:
            dup = con.execute("SELECT id, name FROM clients WHERE name=? AND phone=? AND active=1 AND id!=?", (row["name"], row["phone"], eid)).fetchone()
            if dup:
                return False, f"يوجد عميل نشط مطابق بنفس الاسم ورقم التليفون (#{dup['id']})."
        con.execute("UPDATE clients SET active=1, deleted_at='', deleted_by='', deletion_reason='' WHERE id=?", (eid,))
        label = row["name"]
    elif entity_type == "supplier":
        row = con.execute("SELECT * FROM suppliers WHERE id=?", (eid,)).fetchone()
        if not row or row["active"]:
            return False, "المورد غير موجود في سلة المحذوفات"
        dup = con.execute("SELECT id FROM suppliers WHERE name=? AND phone=? AND active=1 AND id!=?", (row["name"], row["phone"] or "", eid)).fetchone()
        if dup:
            return False, f"يوجد مورد نشط مطابق بنفس الاسم ورقم التليفون (#{dup['id']})."
        con.execute("UPDATE suppliers SET active=1, deleted_at='', deleted_by='', deletion_reason='' WHERE id=?", (eid,))
        label = row["name"]
    elif entity_type == "employee":
        row = con.execute("SELECT * FROM employees WHERE id=?", (eid,)).fetchone()
        if not row or row["active"]:
            return False, "الموظف غير موجود في سلة المحذوفات"
        con.execute("UPDATE employees SET active=1, deleted_at='', deleted_by='', deletion_reason='' WHERE id=?", (eid,))
        label = row["name"]
    elif entity_type == "expense":
        row = con.execute("SELECT * FROM expenses WHERE id=?", (eid,)).fetchone()
        if not row or (row["active"] if "active" in row.keys() else 1):
            return False, "المصروف غير موجود في سلة المحذوفات"
        con.execute("UPDATE expenses SET active=1, deleted_at='', deleted_by='', deletion_reason='' WHERE id=?", (eid,))
        label = f"{row['category']} ({money(row['amount'])})"
    elif entity_type == "task":
        row = con.execute("SELECT * FROM tasks WHERE id=?", (eid,)).fetchone()
        if not row or (row["active"] if "active" in row.keys() else 1):
            return False, "المهمة غير موجودة في سلة المحذوفات"
        con.execute("UPDATE tasks SET active=1, deleted_at='', deleted_by='', deletion_reason='', updated_at=? WHERE id=?", (ts, eid))
        label = row["title"]
    elif entity_type == "shift":
        row = con.execute("SELECT * FROM shifts WHERE id=?", (eid,)).fetchone()
        if not row or (row["active"] if "active" in row.keys() else 1):
            return False, "الوردية غير موجودة في سلة المحذوفات"
        con.execute("UPDATE shifts SET active=1, deleted_at='', deleted_by='', deletion_reason='' WHERE id=?", (eid,))
        label = row["name"]
    elif entity_type == "goal":
        row = con.execute("SELECT * FROM employee_goals WHERE id=?", (eid,)).fetchone()
        if not row or (row["active"] if "active" in row.keys() else 1):
            return False, "الهدف غير موجود في سلة المحذوفات"
        con.execute("UPDATE employee_goals SET active=1, deleted_at='', deleted_by='', deletion_reason='' WHERE id=?", (eid,))
        label = row["title"]
    elif entity_type == "request":
        row = con.execute("SELECT * FROM employee_requests WHERE id=?", (eid,)).fetchone()
        if not row or (row["active"] if "active" in row.keys() else 1):
            return False, "الطلب غير موجود في سلة المحذوفات"
        con.execute("UPDATE employee_requests SET active=1, deleted_at='', deleted_by='', deletion_reason='' WHERE id=?", (eid,))
        label = row["title"]
    elif entity_type == "kb":
        row = con.execute("SELECT * FROM kb_articles WHERE id=?", (eid,)).fetchone()
        if not row or (row["active"] if "active" in row.keys() else 1):
            return False, "المقال غير موجود في سلة المحذوفات"
        if not con.execute("SELECT 1 FROM kb_categories WHERE id=?", (row["category_id"],)).fetchone():
            return False, "التصنيف الأصلي للمقال لم يعد موجوداً؛ أعد إنشاء التصنيف أولاً."
        con.execute("UPDATE kb_articles SET active=1, deleted_at='', deleted_by='', deletion_reason='' WHERE id=?", (eid,))
        label = row["title"]
    elif entity_type == "notification":
        row = con.execute("SELECT * FROM notifications WHERE id=?", (eid,)).fetchone()
        if not row or (row["active"] if "active" in row.keys() else 1):
            return False, "الإشعار غير موجود في سلة المحذوفات"
        if not can(user, "recovery") and not can(user, "notifications_manage") and row["target_user_id"] != user.get("id"):
            return False, "غير مسموح باستعادة هذا الإشعار"
        con.execute("UPDATE notifications SET active=1, deleted_at='', deleted_by='', deletion_reason='' WHERE id=?", (eid,))
        db.push_event("notif")
        label = row["title"]
    elif entity_type == "user":
        row = con.execute("SELECT * FROM users WHERE id=?", (eid,)).fetchone()
        if not row or (row["active"] if "active" in row.keys() else 1):
            return False, "المستخدم غير موجود في سلة المحذوفات"
        dup_u = con.execute("SELECT id FROM users WHERE LOWER(username)=LOWER(?) AND COALESCE(active,1)=1 AND id!=?", (row["username"], eid)).fetchone()
        if dup_u:
            return False, f"يوجد مستخدم نشط آخر بنفس اسم الدخول («{row['username']}»)."
        con.execute("UPDATE users SET active=1, deleted_at='', deleted_by='', deletion_reason='' WHERE id=?", (eid,))
        db.push_event("users_updated")
        label = row["username"]
    else:
        return False, "نوع السجل غير مدعوم للاستعادة"

    link_map = {
        "product": f"/products/{eid}", "catalog": "/catalog", "client": f"/clients/{eid}", "supplier": f"/suppliers/{eid}",
        "employee": f"/employees/{eid}", "expense": "/expenses", "task": f"/tasks/{eid}",
        "shift": "/shifts", "goal": "/goals", "request": f"/requests/{eid}", "kb": f"/kb/{eid}",
        "notification": f"/notifications/{eid}", "user": "/users",
    }
    record_op(
        con, user, "restore", entity_type, eid, label,
        prev_vals={"active": 0}, new_vals={"active": 1},
        reversal_status="non_reversible", reason=reason or "استعادة من سلة المحذوفات",
    )
    db.log(con, uname, f"استعادة {ENTITY_TYPE_LABELS.get(entity_type, entity_type)}", label,
           link=link_map.get(entity_type, "/trash"),
           module="recovery", record_type=entity_type, record_id=eid,
           old_values={"active": 0}, new_values={"active": 1}, reason=reason or "استعادة")
    return True, f"تمت استعادة «{label}» بنجاح."


def purge_record(con, user, entity_type, entity_id, confirm_text="", reason=""):
    """Permanently delete a soft-deleted record only for admin with explicit confirmation and zero accounting dependencies."""
    if not user or user.get("role") != "admin":
        return False, "الحذف النهائي مسموح لمدير النظام فقط."
    if (confirm_text or "").strip().upper() != "DELETE":
        return False, "يرجى كتابة كلمة DELETE للتأكيد قبل الحذف النهائي."
    eid = int(entity_id)
    uname = user["username"]

    if entity_type == "product":
        row = con.execute("SELECT * FROM products WHERE id=? AND active=0", (eid,)).fetchone()
        if not row:
            return False, "المنتج غير موجود في سلة المحذوفات"
        if con.execute("SELECT COUNT(*) c FROM invoice_items WHERE product_id=?", (eid,)).fetchone()["c"] > 0:
            return False, "لا يمكن الحذف النهائي لمنتج مستخدم في فواتير تاريخية حفاظاً على سلامة الحسابات."
        if con.execute("SELECT COUNT(*) c FROM batches WHERE product_id=?", (eid,)).fetchone()["c"] > 0:
            return False, "لا يمكن الحذف النهائي لمنتج له تشغيلات مخزون تاريخية."
        con.execute("DELETE FROM products WHERE id=?", (eid,))
        label = row["name"]
    elif entity_type == "catalog":
        row = con.execute("SELECT * FROM product_catalog WHERE id=? AND COALESCE(active,1)=0", (eid,)).fetchone()
        if not row:
            return False, "منتج الكتالوج غير موجود في سلة المحذوفات"
        con.execute("DELETE FROM product_catalog WHERE id=?", (eid,))
        label = row["name"]
    elif entity_type == "client":
        row = con.execute("SELECT * FROM clients WHERE id=? AND active=0", (eid,)).fetchone()
        if not row:
            return False, "العميل غير موجود في سلة المحذوفات"
        if con.execute("SELECT COUNT(*) c FROM invoices WHERE kind='sale' AND party_id=?", (eid,)).fetchone()["c"] > 0:
            return False, "لا يمكن الحذف النهائي لعميل له فواتير مسجلة."
        if con.execute("SELECT COUNT(*) c FROM payments WHERE party_kind='client' AND party_id=?", (eid,)).fetchone()["c"] > 0:
            return False, "لا يمكن الحذف النهائي لعميل له حركات مالية مسجلة."
        con.execute("DELETE FROM client_notes WHERE client_id=?", (eid,))
        con.execute("DELETE FROM client_followups WHERE client_id=?", (eid,))
        con.execute("DELETE FROM client_documents WHERE client_id=?", (eid,))
        con.execute("DELETE FROM clients WHERE id=?", (eid,))
        label = row["name"]
    elif entity_type == "supplier":
        row = con.execute("SELECT * FROM suppliers WHERE id=? AND active=0", (eid,)).fetchone()
        if not row:
            return False, "المورد غير موجود في سلة المحذوفات"
        if con.execute("SELECT COUNT(*) c FROM invoices WHERE kind='purchase' AND party_id=?", (eid,)).fetchone()["c"] > 0:
            return False, "لا يمكن الحذف النهائي لمورد له فواتير شراء مسجلة."
        if con.execute("SELECT COUNT(*) c FROM payments WHERE party_kind='supplier' AND party_id=?", (eid,)).fetchone()["c"] > 0:
            return False, "لا يمكن الحذف النهائي لمورد له مدفوعات مسجلة."
        con.execute("DELETE FROM suppliers WHERE id=?", (eid,))
        label = row["name"]
    elif entity_type == "employee":
        row = con.execute("SELECT * FROM employees WHERE id=? AND active=0", (eid,)).fetchone()
        if not row:
            return False, "الموظف غير موجود في سلة المحذوفات"
        if con.execute("SELECT COUNT(*) c FROM salary_payments WHERE employee_id=?", (eid,)).fetchone()["c"] > 0:
            return False, "لا يمكن الحذف النهائي لموظف له مدفوعات مرتبات مسجلة."
        con.execute("DELETE FROM employees WHERE id=?", (eid,))
        label = row["name"]
    elif entity_type == "expense":
        row = con.execute("SELECT * FROM expenses WHERE id=? AND COALESCE(active,1)=0", (eid,)).fetchone()
        if not row:
            return False, "المصروف غير موجود في سلة المحذوفات"
        con.execute("DELETE FROM expenses WHERE id=?", (eid,))
        label = f"{row['category']} ({money(row['amount'])})"
    elif entity_type == "task":
        row = con.execute("SELECT * FROM tasks WHERE id=? AND COALESCE(active,1)=0", (eid,)).fetchone()
        if not row:
            return False, "المهمة غير موجودة في سلة المحذوفات"
        con.execute("DELETE FROM task_subtasks WHERE task_id=?", (eid,))
        con.execute("DELETE FROM task_comments WHERE task_id=?", (eid,))
        con.execute("DELETE FROM task_attachments WHERE task_id=?", (eid,))
        con.execute("DELETE FROM tasks WHERE id=?", (eid,))
        label = row["title"]
    elif entity_type == "shift":
        row = con.execute("SELECT * FROM shifts WHERE id=? AND COALESCE(active,1)=0", (eid,)).fetchone()
        if not row:
            return False, "الوردية غير موجودة في سلة المحذوفات"
        if con.execute("SELECT COUNT(*) c FROM attendance_logs WHERE shift_id=?", (eid,)).fetchone()["c"] > 0:
            return False, "لا يمكن الحذف النهائي لوردية مرتبطة بسجلات حضور تاريخية."
        con.execute("DELETE FROM shift_assignments WHERE shift_id=?", (eid,))
        con.execute("DELETE FROM shifts WHERE id=?", (eid,))
        label = row["name"]
    elif entity_type == "goal":
        row = con.execute("SELECT * FROM employee_goals WHERE id=? AND COALESCE(active,1)=0", (eid,)).fetchone()
        if not row:
            return False, "الهدف غير موجود في سلة المحذوفات"
        con.execute("DELETE FROM employee_goals WHERE id=?", (eid,))
        label = row["title"]
    elif entity_type == "request":
        row = con.execute("SELECT * FROM employee_requests WHERE id=? AND COALESCE(active,1)=0", (eid,)).fetchone()
        if not row:
            return False, "الطلب غير موجود في سلة المحذوفات"
        con.execute("DELETE FROM employee_requests WHERE id=?", (eid,))
        label = row["title"]
    elif entity_type == "kb":
        row = con.execute("SELECT * FROM kb_articles WHERE id=? AND COALESCE(active,1)=0", (eid,)).fetchone()
        if not row:
            return False, "المقال غير موجود في سلة المحذوفات"
        con.execute("DELETE FROM kb_acks WHERE article_id=?", (eid,))
        con.execute("DELETE FROM kb_revisions WHERE article_id=?", (eid,))
        con.execute("DELETE FROM kb_articles WHERE id=?", (eid,))
        label = row["title"]
    elif entity_type == "notification":
        row = con.execute("SELECT * FROM notifications WHERE id=? AND COALESCE(active,1)=0", (eid,)).fetchone()
        if not row:
            return False, "الإشعار غير موجود في سلة المحذوفات"
        con.execute("DELETE FROM notification_reads WHERE notification_id=?", (eid,))
        con.execute("DELETE FROM notifications WHERE id=?", (eid,))
        db.push_event("notif")
        label = row["title"]
    elif entity_type == "user":
        row = con.execute("SELECT * FROM users WHERE id=? AND COALESCE(active,1)=0", (eid,)).fetchone()
        if not row:
            return False, "المستخدم غير موجود في سلة المحذوفات"
        if eid == user.get("id"):
            return False, "لا يمكن حذف حسابك الحالي نهائياً"
        con.execute("UPDATE employees SET user_id=NULL WHERE user_id=?", (eid,))
        con.execute("DELETE FROM sessions WHERE user_id=?", (eid,))
        con.execute("DELETE FROM password_resets WHERE user_id=?", (eid,))
        con.execute("DELETE FROM user_presence WHERE user_id=?", (eid,))
        con.execute("DELETE FROM users WHERE id=?", (eid,))
        label = row["username"]
    else:
        return False, "نوع السجل غير مدعوم للحذف النهائي"

    record_op(
        con, user, "purge", entity_type, eid, label,
        prev_vals={"id": eid, "label": label}, new_vals={"purged": True},
        reversal_status="purged", reason=reason or "حذف نهائي مؤكد",
    )
    db.log(con, uname, f"حذف نهائي ({ENTITY_TYPE_LABELS.get(entity_type, entity_type)})", label,
           link="/trash", module="recovery", record_type=entity_type, record_id=eid, reason=reason or "حذف نهائي")
    return True, f"تم الحذف النهائي لـ «{label}»."


def bulk_restore_records(con, user, keys, reason=""):
    """Restore multiple selected Trash Bin items ('etype:id')."""
    if not db.can_access_trash(user):
        return 0, 0, ["غير مسموح باستعادة السجلات"]
    restored = 0
    skipped = 0
    msgs = []
    for raw in (keys or []):
        if ":" not in str(raw):
            skipped += 1
            continue
        et, sid = str(raw).split(":", 1)
        if not sid.isdigit():
            skipped += 1
            continue
        ok, msg = restore_record(con, user, et, int(sid), reason=reason or "استعادة جماعية من سلة المحذوفات")
        if ok:
            restored += 1
        else:
            skipped += 1
            if len(msgs) < 3:
                msgs.append(msg)
    return restored, skipped, msgs


def bulk_purge_records(con, user, keys, confirm_text="", reason=""):
    """Permanently delete multiple selected Trash Bin items ('etype:id'), respecting financial protection."""
    if not user or user.get("role") != "admin":
        return 0, 0, ["الحذف النهائي مسموح لمدير النظام فقط."]
    if (confirm_text or "").strip().upper() != "DELETE":
        return 0, 0, ["يرجى كتابة كلمة DELETE للتأكيد قبل الحذف النهائي."]
    purged = 0
    skipped = 0
    msgs = []
    for raw in (keys or []):
        if ":" not in str(raw):
            skipped += 1
            continue
        et, sid = str(raw).split(":", 1)
        if not sid.isdigit():
            skipped += 1
            continue
        ok, msg = purge_record(con, user, et, int(sid), confirm_text=confirm_text, reason=reason or "حذف جماعي من سلة المحذوفات")
        if ok:
            purged += 1
        else:
            skipped += 1
            if len(msgs) < 3:
                msgs.append(msg)
    return purged, skipped, msgs


def restore_all_trash(con, user, reason=""):
    """Restore all eligible Trash Bin items back to active inventory/modules."""
    if not db.can_access_trash(user):
        return 0, 0, ["غير مسموح باستعادة السجلات"]
    items = list_deleted_records(con, user=user)
    keys = [f"{it['entity_type']}:{it['id']}" for it in items]
    return bulk_restore_records(con, user, keys, reason=reason or "استعادة جميع السجلات من سلة المحذوفات")


def empty_trash_bin(con, user, confirm_text="", reason=""):
    """Permanently delete all eligible Trash Bin items, preserving any linked to financial history."""
    if not user or user.get("role") != "admin":
        return 0, 0, ["إفراغ سلة المحذوفات مسموح لمدير النظام فقط."]
    if (confirm_text or "").strip().upper() != "DELETE":
        return 0, 0, ["يرجى كتابة كلمة DELETE للتأكيد قبل إفراغ سلة المحذوفات."]
    items = list_deleted_records(con)
    keys = [f"{it['entity_type']}:{it['id']}" for it in items]
    return bulk_purge_records(con, user, keys, confirm_text=confirm_text, reason=reason or "إفراغ سلة المحذوفات")
