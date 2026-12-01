# -*- coding: utf-8 -*-
"""صفحة البحث الشامل المتقدم (Global Smart Search Page)"""
from urllib.parse import quote
from ui import layout, table, esc, icon
from services import search_service as ss


def search_page(con, user, q="", category="all", dfrom="", dto="", page=1):
    res = ss.global_search(con, user, query=q, category=category, dfrom=dfrom, dto=dto, limit=30, page=page)
    allowed = res.get("allowed_categories", [])
    cat_opts = '<option value="all">كل الفئات المسموحة</option>' + "".join(
        f'<option value="{esc(c["key"])}"{" selected" if category==c["key"] else ""}>{esc(c["label"])}</option>'
        for c in allowed
    )
    form_html = f"""
    <div class="panel">
      <h3>{icon("search", 18)} البحث الذكي الشامل</h3>
      <form method="get" action="/search" class="row">
        <input class="search-input" name="q" value="{esc(q)}" placeholder="ابحث بالاسم، الرقم، رقم الفاتورة، التليفون، الباركود..." style="flex:1;min-width:240px" autofocus>
        <select class="inp" name="category" style="width:auto">{cat_opts}</select>
        <input class="inp" name="from" type="date" value="{esc(dfrom)}" style="width:auto" title="من تاريخ">
        <input class="inp" name="to" type="date" value="{esc(dto)}" style="width:auto" title="إلى تاريخ">
        <button class="btn sm">{icon("search", 15)} بحث</button>
      </form>
    </div>
    """
    items = res.get("results", [])
    if not q.strip():
        body = form_html + f'<div class="panel emptystate">{icon("search", 34)}<div>اكتب كلمة البحث أو الرقم للبحث عبر الفواتير، المنتجات، العملاء، الموردين، الموظفين، المدفوعات، المصروفات، المخزون، والمهام.</div></div>'
    elif not items:
        body = form_html + f'<div class="panel emptystate">{icon("inbox", 34)}<div>لا توجد نتائج مطابقة لـ «{esc(q)}» ضمن صلاحياتك وفلاترك الحالية.</div></div>'
    else:
        trs = [([
            f'<span class="tag b">{esc(it["category_label"])}</span>',
            f'<a href="{esc(it["url"])}"><b>{esc(it["title"])}</b></a>',
            esc(it["subtitle"]),
            esc(it["meta"] or "—"),
            f'<span class="tag g">{esc(it["badge"])}</span>' if it["badge"] else "—",
            f'<a class="btn blue sm" href="{esc(it["url"])}">فتح</a>',
        ], f'data-href="{esc(it["url"])}" class="row-link"') for it in items]
        total = res.get("total", len(items))
        body = form_html + f'<div class="mut" style="margin-bottom:10px;font-size:13px">تم العثور على <b>{total}</b> نتيجة</div>' + table(
            ["الفئة", "السجل", "التفاصيل", "بيانات إضافية", "الحالة", ""],
            trs,
            "لا توجد نتائج",
            'data-server-paged="1"',
        )
        if category != "all" and total > 30:
            total_pages = max(1, (total + 29) // 30)
            qs_b = f"q={quote(q)}&category={quote(category)}&from={quote(dfrom)}&to={quote(dto)}"
            prev_l = f'<a class="btn gray sm" href="/search?{qs_b}&page={page-1}">‹</a>' if page > 1 else ""
            next_l = f'<a class="btn gray sm" href="/search?{qs_b}&page={page+1}">›</a>' if page < total_pages else ""
            body += f'<div class="row" style="justify-content:center;margin-top:12px">{prev_l} <span class="mut">{page} / {total_pages}</span> {next_l}</div>'
    return layout("البحث الشامل", body, user, "/", back_url="/", con=con)
