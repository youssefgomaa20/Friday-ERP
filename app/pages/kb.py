# -*- coding: utf-8 -*-
"""قاعدة المعرفة الداخلية: السياسات والإجراءات والمستندات والإصدارات وإقرارات الاطلاع"""
from ui import layout, table, esc, icon, del_btn
from db import can

def kb_page(con, user, q="", cat_id=0, msg="", error=""):
    can_m = can(user, "kb_manage")
    cats = con.execute("SELECT * FROM kb_categories ORDER BY sort_order, id").fetchall()
    conds, args = ["COALESCE(a.active,1)=1"], []
    if user.get("role") != "admin":
        conds.append("a.min_role='all'")
    if cat_id:
        conds.append("a.category_id=?"); args.append(cat_id)
    if q:
        conds.append("(a.title LIKE ? OR a.body LIKE ? OR COALESCE(a.file_name,'') LIKE ?)")
        args += ["%" + q + "%"] * 3
    w = (" WHERE " + " AND ".join(conds)) if conds else ""
    arts = con.execute(f"""
        SELECT a.*, c.name cname,
               EXISTS(SELECT 1 FROM kb_acks k WHERE k.article_id=a.id AND k.user_id=?) AS acked
        FROM kb_articles a JOIN kb_categories c ON c.id=a.category_id
        {w} ORDER BY a.pinned DESC, a.id DESC LIMIT 200
    """, (user["id"], *args)).fetchall()

    cat_pills = f'<a class="btn {"blue" if not cat_id else "gray"} sm" href="/kb">الكل</a> ' + " ".join(
        f'<span class="row" style="gap:4px"><a class="btn {"blue" if cat_id==c["id"] else "gray"} sm" href="/kb?cat={c["id"]}">{esc(c["name"])}</a>'
        + (del_btn(f"/kb/categories/{c['id']}/delete", c["name"], "تصنيف قاعدة معرفة", "سيتم حذف التصنيف الفارغ نهائياً.", "حذف نهائي لا يمكن التراجع عنه", label="") if can_m else "")
        + '</span>' for c in cats
    )
    trs = []
    for a in arts:
        pin_h = '<span class="tag y">مثبت</span> ' if a["pinned"] else ""
        ack_h = ('<span class="tag g">تم الإقرار</span>' if a["acked"] else '<span class="tag r">يتطلب إقراراً</span>') if a["requires_ack"] else '<span class="mut">—</span>'
        del_a = (" " + del_btn(f"/kb/{a['id']}/delete", a["title"], "مقال قاعدة معرفة", "سيتم نقل المقال إلى سلة المحذوفات.")) if can_m else ""
        trs.append(([
            pin_h + f'<a href="/kb/{a["id"]}">{esc(a["title"])}</a>',
            esc(a["cname"]),
            f'v{a["version"]}',
            esc(a["file_name"] or "—"),
            ack_h,
            esc(a["updated_at"][:16]),
            f'<span class="row" style="gap:6px;flex-wrap:nowrap"><a class="btn blue sm" href="/kb/{a["id"]}">فتح</a>{del_a}</span>',
        ], f'data-href="/kb/{a["id"]}" class="row-link"'))

    c_opts = "".join(f'<option value="{c["id"]}">{esc(c["name"])}</option>' for c in cats)
    err_h = f'<div class="msg err"><span>{esc(error)}</span></div>' if error else ""
    admin_forms = ""
    if can_m:
        admin_forms = f"""<div class="grid2">
        <div class="panel"><h3>{icon("plus", 18)} نشر مقال / تعليمات جديدة</h3>
          <form method="post" action="/kb/articles/new" enctype="multipart/form-data">
            <div class="grid2">
              <div class="field"><label>التصنيف *</label><select name="category_id" required>{c_opts}</select></div>
              <div class="field"><label>الصلاحية</label><select name="min_role"><option value="all">الجميع</option><option value="admin">المديرون فقط</option></select></div>
            </div>
            <div class="field"><label>العنوان *</label><input name="title" required></div>
            <div class="field"><label>المحتوى</label><textarea name="body" rows="3"></textarea></div>
            <div class="grid2">
              <div class="field"><label>مستند مرفق (PDF / Word)</label><input type="file" name="file" accept=".pdf,.doc,.docx,.txt,.xlsx,.zip"></div>
              <div class="field" style="display:flex;align-items:center;gap:12px;padding-top:22px">
                <label class="permchip"><input type="checkbox" name="pinned" value="1"> تثبيت</label>
                <label class="permchip"><input type="checkbox" name="requires_ack" value="1"> يتطلب إقرار اطلاع</label>
              </div>
            </div>
            <button class="btn">نشر</button>
          </form>
        </div>
        <div class="panel"><h3>{icon("list", 18)} إضافة قسم جديد</h3>
          <form method="post" action="/kb/categories/new">
            <div class="field"><label>اسم القسم *</label><input name="name" required></div>
            <div class="field"><label>الوصف</label><input name="description"></div>
            <button class="btn blue">إضافة القسم</button>
          </form>
        </div></div>"""

    body = f"""{err_h}{admin_forms}
    <div class="panel row" style="justify-content:space-between">
      <div class="row">{cat_pills}</div>
      <form class="row" method="get"><input class="search-input" name="q" value="{esc(q)}" placeholder="ابحث في قاعدة المعرفة..."><button class="btn gray sm">بحث</button></form>
    </div>"""
    body += table(["العنوان", "القسم", "الإصدار", "مرفق", "الإقرار", "آخر تحديث", ""], trs, "لا توجد مقالات بعد")
    return layout("قاعدة المعرفة الداخلية", body, user, "/kb", msg, back_url="/", con=con)

def kb_article_page(con, user, aid, msg="", error=""):
    a = con.execute("""
        SELECT a.*, c.name cname FROM kb_articles a JOIN kb_categories c ON c.id=a.category_id WHERE a.id=? AND COALESCE(a.active,1)=1
    """, (aid,)).fetchone()
    if not a or (a["min_role"] == "admin" and user.get("role") != "admin"):
        return layout("غير موجود", '<div class="msg err">المقال غير موجود أو غير مسموح</div>', user, "/kb", back_url="/kb", con=con)
    can_m = can(user, "kb_manage")
    acked = con.execute("SELECT ack_at FROM kb_acks WHERE article_id=? AND user_id=?", (aid, user["id"])).fetchone()
    revs = con.execute("SELECT * FROM kb_revisions WHERE article_id=? ORDER BY version DESC", (aid,)).fetchall()
    acks = con.execute("SELECT k.ack_at, u.username, COALESCE(NULLIF(u.display_name,''), u.username) dn FROM kb_acks k JOIN users u ON u.id=k.user_id WHERE k.article_id=? ORDER BY k.ack_at DESC", (aid,)).fetchall()

    ack_btn = ""
    if a["requires_ack"]:
        if acked:
            ack_btn = f'<span class="tag g">تم الإقرار بالاطلاع ({esc(acked["ack_at"])})</span>'
        else:
            ack_btn = f'<form class="inline" method="post" action="/kb/{aid}/ack"><button class="btn">{icon("check", 15)} أقرّ بالاطلاع والالتزام</button></form>'

    att_btn = f'<a class="btn blue sm" href="/api/kb/{aid}/download?download=1">{icon("download", 14)} تحميل المرفق: {esc(a["file_name"])}</a>' if a["file_name"] else ""
    edit_form = ""
    if can_m:
        edit_form = f"""<div class="panel"><h3>{icon("edit", 18)} نشر إصدار محدّث (v{a["version"]+1})</h3>
        <form method="post" action="/kb/{aid}/update" enctype="multipart/form-data">
          <div class="field"><label>العنوان *</label><input name="title" value="{esc(a['title'])}" required></div>
          <div class="field"><label>المحتوى</label><textarea name="body" rows="4">{esc(a['body'])}</textarea></div>
          <div class="grid2">
            <div class="field"><label>تحديث المرفق (اختياري)</label><input type="file" name="file" accept=".pdf,.doc,.docx,.txt,.xlsx,.zip"></div>
            <div class="field" style="display:flex;align-items:center;gap:12px;padding-top:22px">
              <label class="permchip"><input type="checkbox" name="pinned" value="1" {"checked" if a["pinned"] else ""}> تثبيت</label>
              <label class="permchip"><input type="checkbox" name="requires_ack" value="1" {"checked" if a["requires_ack"] else ""}> يتطلب إقرار</label>
            </div>
          </div>
          <button class="btn">حفظ الإصدار الجديد</button>
        </form></div>"""

    rev_rows = [[f'v{r["version"]}', esc(r["title"]), esc(r["file_name"] or "—"), esc(r["edited_by"]), esc(r["created_at"])] for r in revs]
    ack_rows = [[esc(k["dn"]), esc(k["ack_at"])] for k in acks]
    err_h = f'<div class="msg err"><span>{esc(error)}</span></div>' if error else ""
    body = f"""{err_h}<div class="panel">
      <div class="row" style="justify-content:space-between;margin-bottom:10px">
        <div><span class="tag b">{esc(a["cname"])}</span> <span class="tag p">v{a["version"]}</span> {'<span class="tag y">مثبت</span>' if a["pinned"] else ''}</div>
        <span class="row">
          {del_btn(f"/kb/{aid}/delete", a["title"], "مقال قاعدة معرفة", "سيتم نقل المقال إلى سلة المحذوفات.") if can_m else ""}
          <a class="btn gray sm" href="/kb">العودة لقاعدة المعرفة</a>
        </span>
      </div>
      <h2 style="margin-bottom:10px">{esc(a["title"])}</h2>
      <div class="mut" style="font-size:12px;margin-bottom:14px">بواسطة: {esc(a["created_by"])} · آخر تحديث: {esc(a["updated_at"])} ({esc(a["updated_by"])})</div>
      <div style="white-space:pre-wrap;line-height:1.8;margin-bottom:16px">{esc(a["body"])}</div>
      <div class="row">{att_btn} {ack_btn}</div>
    </div>
    {edit_form}
    <div class="grid2">
      <div class="panel"><h3>سجل الإصدارات</h3>{table(["الإصدار", "العنوان", "المرفق", "بواسطة", "التاريخ"], rev_rows, "لا توجد مراجعات سابقة")}</div>
      <div class="panel"><h3>إقرارات الموظفين ({len(acks)})</h3>{table(["الموظف", "وقت الإقرار"], ack_rows, "لا توجد إقرارات بعد")}</div>
    </div>"""
    return layout(a["title"], body, user, "/kb", msg, back_url="/kb", con=con)
