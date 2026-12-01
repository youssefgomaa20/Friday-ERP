# -*- coding: utf-8 -*-
"""شكل النظام: التصميم العام والقائمة الجانبية والترجمة"""
import json
from html import escape

# ---- SVG icon set (stroke style) ----
_IC = {
"dashboard": '<rect x="3" y="3" width="7" height="9" rx="1.2"/><rect x="14" y="3" width="7" height="5" rx="1.2"/><rect x="14" y="12" width="7" height="9" rx="1.2"/><rect x="3" y="16" width="7" height="5" rx="1.2"/>',
"box": '<path d="M21 8l-9-5-9 5v8l9 5 9-5V8z"/><path d="M3 8l9 5 9-5"/><path d="M12 13v8"/>',
"users": '<circle cx="9" cy="8" r="3.4"/><path d="M2.8 20c.6-3.3 3-5 6.2-5s5.6 1.7 6.2 5"/><circle cx="17.2" cy="9" r="2.4"/><path d="M16.4 15.3c2.5.3 4.2 1.9 4.6 4.2"/>',
"truck": '<rect x="1.5" y="5.5" width="12" height="10" rx="1.2"/><path d="M13.5 9h3.8l3.2 3.2v3.3h-7"/><circle cx="6" cy="18.4" r="1.9"/><circle cx="17" cy="18.4" r="1.9"/>',
"zap": '<path d="M13 2L4.5 13.5H11L9.8 22l8.7-11.5H12L13 2z"/>',
"receipt": '<path d="M5 3h14v18l-2.3-1.6-2.4 1.6-2.3-1.6-2.3 1.6-2.4-1.6L5 21V3z"/><path d="M9 8h6M9 12h6"/>',
"cart": '<circle cx="9.5" cy="20" r="1.6"/><circle cx="17" cy="20" r="1.6"/><path d="M2.5 3.5h2.6l2.5 11.5h10.7l2.2-8H6.4"/>',
"list": '<path d="M9.5 6h11M9.5 12h11M9.5 18h11"/><circle cx="4.5" cy="6" r="1.3"/><circle cx="4.5" cy="12" r="1.3"/><circle cx="4.5" cy="18" r="1.3"/>',
"coins": '<ellipse cx="12" cy="6" rx="7.5" ry="3"/><path d="M4.5 6v6c0 1.7 3.4 3 7.5 3s7.5-1.3 7.5-3V6"/><path d="M4.5 12v6c0 1.7 3.4 3 7.5 3s7.5-1.3 7.5-3v-6"/>',
"wallet": '<path d="M4 7a2 2 0 0 1 2-2h12.5v3"/><rect x="4" y="7" width="17" height="12" rx="2"/><circle cx="16.8" cy="13" r="1.3"/>',
"badge": '<rect x="4" y="3" width="16" height="18" rx="2.2"/><circle cx="12" cy="9.5" r="2.6"/><path d="M7.8 17c.8-2.2 2.3-3.2 4.2-3.2s3.4 1 4.2 3.2"/>',
"chart": '<path d="M4 4v16h16"/><rect x="7.4" y="12" width="3" height="5" rx=".7"/><rect x="12.4" y="8.5" width="3" height="8.5" rx=".7"/><rect x="17.4" y="5.5" width="3" height="11.5" rx=".7"/>',
"trend": '<path d="M3 17l6-6 4 4 8-8"/><path d="M15 7h6v6"/>',
"shield": '<path d="M12 2.5l7.5 2.8v5.6c0 4.8-3.3 8.2-7.5 10.6-4.2-2.4-7.5-5.8-7.5-10.6V5.3L12 2.5z"/><path d="M9 12l2.2 2.2L15.5 10"/>',
"clock": '<circle cx="12" cy="12" r="8.6"/><path d="M12 7.2V12l3.4 2"/>',
"gear": '<circle cx="12" cy="12" r="3.1"/><path d="M12 2.8v2.6M12 18.6v2.6M2.8 12h2.6M18.6 12h2.6M5.5 5.5l1.9 1.9M16.6 16.6l1.9 1.9M18.5 5.5l-1.9 1.9M7.4 16.6l-1.9 1.9"/>',
"pencil": '<path d="M17 3.2a2.6 2.6 0 0 1 3.8 3.8L8 19.8 2.6 21.4 4.2 16 17 3.2z"/>',
"trash": '<path d="M3.5 6.5h17"/><path d="M8.5 6.5V4.4a1 1 0 0 1 1-1h5a1 1 0 0 1 1 1v2.1"/><path d="M19 6.5l-.9 13a2 2 0 0 1-2 1.9H7.9a2 2 0 0 1-2-1.9l-.9-13"/><path d="M10 11v6M14 11v6"/>',
"plus": '<path d="M12 5v14M5 12h14"/>',
"print": '<path d="M6.5 9V3.5h11V9"/><rect x="3.5" y="9" width="17" height="7.5" rx="1.5"/><path d="M6.5 14h11v6.5h-11z"/>',
"sun": '<circle cx="12" cy="12" r="4.4"/><path d="M12 2.4v2.4M12 19.2v2.4M2.4 12h2.4M19.2 12h2.4M5 5l1.7 1.7M17.3 17.3L19 19M19 5l-1.7 1.7M6.7 17.3L5 19"/>',
"moon": '<path d="M20.5 13.2A8.7 8.7 0 1 1 10.8 3.5a7 7 0 0 0 9.7 9.7z"/>',
"logout": '<path d="M14 21H6a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h8"/><path d="M16 16.5L20.5 12 16 7.5M20.5 12H9.5"/>',
"download": '<path d="M12 3.5V15"/><path d="M6.5 10.5L12 16l5.5-5.5"/><path d="M4 20.5h16"/>',
"bell": '<path d="M18 8.5a6 6 0 1 0-12 0c0 6.5-2.8 7.8-2.8 7.8h17.6s-2.8-1.3-2.8-7.8"/><path d="M10.2 20.3a2 2 0 0 0 3.6 0"/>',
"calendar": '<rect x="3.5" y="5" width="17" height="16" rx="2"/><path d="M8 3v4M16 3v4M3.5 10.5h17"/>',
"flame": '<path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.38-.5-2-1-3-1.07-2.14-.22-4.05 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.15.43-2.3 1-3a2.5 2.5 0 0 0 2.5 2.5z"/>',
"trophy": '<path d="M8.5 21h7M12 17.5V21"/><path d="M7 4h10v5.5a5 5 0 0 1-10 0V4z"/><path d="M7 6H4.2a1 1 0 0 0-1 1c0 2.1 1.6 3.6 3.8 3.6M17 6h2.8a1 1 0 0 1 1 1c0 2.1-1.6 3.6-3.8 3.6"/>',
"snow": '<path d="M12 2.5v19M4.5 6.5l15 11M19.5 6.5l-15 11"/><path d="M9.2 4.2L12 7l2.8-2.8M9.2 19.8L12 17l2.8 2.8M3.5 10.5l3.5 1.5-3.5 1.5M20.5 10.5L17 12l3.5 1.5"/>',
"hourglass": '<path d="M5.5 2.5h13M5.5 21.5h13M7 2.5c0 4.6 5 4.9 5 9.5s-5 4.9-5 9.5M17 2.5c0 4.6-5 4.9-5 9.5s5 4.9 5 9.5"/>',
"alert": '<path d="M12 3.5L22 20H2L12 3.5z"/><path d="M12 10v4.2M12 17.3v.4"/>',
"money": '<rect x="2.5" y="6.5" width="19" height="11" rx="2"/><circle cx="12" cy="12" r="2.6"/><path d="M6 12h.01M18 12h.01"/>',
"search": '<circle cx="11" cy="11" r="6.5"/><path d="M20.5 20.5L16 16"/>',
"edit": '<path d="M17 3.5a2.8 2.8 0 1 1 4 4L8.5 20.5 3 21.5l1-5.5L17 3.5z"/>',
"userplus": '<circle cx="10" cy="8" r="3.4"/><path d="M3.8 20c.6-3.3 3-5 6.2-5s5.6 1.7 6.2 5"/><path d="M19 8v6M16 11h6"/>',
"sidebar": '<rect x="3" y="4" width="18" height="16" rx="2.5"/><path d="M9 4v16"/>',
"inbox": '<path d="M4 13h4.5l2 2.5h3l2-2.5H20"/><path d="M5.5 5h13l1.5 8v5a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2v-5L5.5 5z"/>',
"close": '<path d="M18 6L6 18M6 6l12 12"/>',
"back": '<path d="M5 12h14"/><path d="M13 6l6 6-6 6"/>',
"chat": '<path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z"/>',
"mic": '<rect x="9" y="2.5" width="6" height="11" rx="3"/><path d="M5 10.5a7 7 0 0 0 14 0M12 17.5v4M8.5 21.5h7"/>',
"send": '<path d="M22 2L11 13"/><path d="M22 2l-7 20-4-9-9-4 20-7z"/>',
"image": '<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="8.5" cy="9" r="1.5"/><path d="M21 15l-5-5L5 20"/>',
"qr": '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><path d="M14 14h3v3h-3zM18 18h3v3h-3zM14 20h2M20 14v2"/>',
"barcode": '<path d="M3 5v14M7 5v14M10 5v14M14 5v14M17 5v14M21 5v14"/>',
"scan": '<path d="M3 7V5a2 2 0 0 1 2-2h2M17 3h2a2 2 0 0 1 2 2v2M21 17v2a2 2 0 0 1-2 2h-2M7 21H5a2 2 0 0 1-2-2v-2"/><path d="M4 12h16"/>',
"eye": '<path d="M2 12s3.8-7 10-7 10 7 10 7-3.8 7-10 7-10-7-10-7z"/><circle cx="12" cy="12" r="3"/>',
"eyeoff": '<path d="M17.94 17.94A10.1 10.1 0 0 1 12 19c-6.2 0-10-7-10-7a18.5 18.5 0 0 1 5.06-5.94M9.9 4.24A9.1 9.1 0 0 1 12 4c6.2 0 10 7 10 7a18.5 18.5 0 0 1-2.16 3.19M2 2l20 20"/>',
"lock": '<rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
"unlock": '<rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 7.8-1.2"/>',
"history": '<path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5"/><path d="M12 7v5l3 2"/>',
"check": '<path d="M5 13l4 4L19 7"/>',
"check2": '<path d="M2 13l4 4L15 7"/><path d="M9 17l3 0L21 7"/>',
"play": '<polygon points="6,4 20,12 6,20"/>',
"pause": '<rect x="6" y="4" width="4" height="16"/><rect x="14" y="4" width="4" height="16"/>',
"external": '<path d="M14 3h7v7"/><path d="M10 14L21 3"/><path d="M19 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2h6"/>',
"paperclip": '<path d="M21.44 11.05l-9.19 9.19a6 6 0 0 1-8.49-8.49l9.19-9.19a4 4 0 0 1 5.66 5.66l-9.2 9.19a2 2 0 0 1-2.83-2.83l8.49-8.48"/>',
"file": '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/>',
"refresh": '<polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/>',
"mail": '<rect x="3" y="5" width="18" height="14" rx="2"/><polyline points="3 7 12 13 21 7"/>',
"phone": '<path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72c.13.96.36 1.9.7 2.81a2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45c.91.34 1.85.57 2.81.7A2 2 0 0 1 22 16.92z"/>',
}

def icon(name, size=18, cls=""):
    p = _IC.get(name, _IC["box"])
    c = f' class="{cls}"' if cls else ""
    return ('<svg%s viewBox="0 0 24 24" width="%d" height="%d" fill="none" stroke="currentColor" '
            'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
            'style="vertical-align:-3px;flex-shrink:0">%s</svg>') % (c, size, size, p)

NAV = [
    ("grp", "الرئيسية"),
    ("/", "لوحة التحكم", "dashboard"),
    ("/chat", "محادثات الفريق", "chat"),
    ("/tasks", "المهام", "list"),
    ("/requests", "الطلبات الرقمية", "inbox"),
    ("/kb", "قاعدة المعرفة", "receipt"),
    ("grp", "الأساسيات"),
    ("sub", "المنتجات والمخزون", "box", "products", [
        ("/catalog", "كتالوج أسعار المنتجات", "coins"),
        ("/products", "قائمة المنتجات والمخزون", "list"),
        ("/products/new", "إضافة منتج جديد", "plus"),
    ]),
    ("/trash", "سلة المحذوفات", "trash", "trash_access"),
    ("/clients", "العملاء", "users", "clients"),
    ("/suppliers", "الموردون", "truck", "suppliers"),
    ("/scanner", "الماسح والباركود", "scan"),
    ("grp", "الحركات"),
    ("/pos", "بيع سريع POS", "zap", "pos"),
    ("/invoices/new?kind=sale", "فاتورة بيع", "receipt", "invoices"),
    ("/invoices/new?kind=purchase", "فاتورة شراء", "cart", "invoices"),
    ("/invoices", "كل الفواتير", "list", "invoices"),
    ("/payments", "التحصيلات والمدفوعات", "coins", "payments"),
    ("/debts", "تذكير الديون", "bell", "payments"),
    ("grp", "الإدارة والموارد البشرية"),
    ("/attendance", "الحضور والانصراف", "clock"),
    ("/shifts", "الورديات", "clock"),
    ("/expenses", "المصروفات", "wallet", "expenses"),
    ("/employees", "الموظفون والمرتبات", "badge", "employees"),
    ("/performance", "أداء الموظفين", "trend", "reports"),
    ("/goals", "الأهداف و KPIs", "chart", "goals_manage"),
    ("/reports", "التقارير", "chart", "reports"),
    ("/analytics", "تحليل البيانات", "trend", "analytics"),
    ("/ask", "اسأل نظامك", "zap", "ai_search"),
    ("/users", "المستخدمون", "shield", "users"),
    ("/activity", "سجل الحركات", "clock", "activity"),
    ("/recovery", "مركز التراجع والاسترداد", "history", "recovery"),
    ("/settings", "الإعدادات", "gear"),
]

I18N = {
"تصدير Excel":"Export Excel","الاسم":"Name","خصم":"Discount","المبلغ *":"Amount *","لا توجد مصروفات بعد":"No expenses yet","بيانات الشركة":"Company details","حفظ البيانات":"Save details","+ فاتورة بيع":"+ Sales invoice","+ فاتورة شراء":"+ Purchase invoice","نسخة احتياطية الآن":"Backup now","تنزيل كل الداتا Excel":"Download all data Excel","فراي داي - تجارة جملة وتجزئة":"Friday - Wholesale & retail trading","نظام الشركة":"Company System","تجارة جملة وتجزئة - مواد غذائية":"Wholesale & retail - food trading",
"الرئيسية":"Main","لوحة التحكم":"Dashboard","الأساسيات":"Basics","المنتجات":"Products","العملاء":"Clients","الموردون":"Suppliers","الحركات":"Operations","بيع سريع POS":"Quick sale POS","شاشة البيع السريع":"Quick sale","كل الفواتير":"All invoices","التحصيلات والمدفوعات":"Collections & payments","الإدارة":"Management","المصروفات":"Expenses","المصروفات اليومية":"Daily expenses","الموظفون والمرتبات":"Employees & salaries","التقارير":"Reports","التقارير والتحليل":"Reports & analysis","تحليل البيانات":"Analytics","المستخدمون":"Users","سجل الحركات":"Activity log","الإعدادات":"Settings","الحساب":"Account","تسجيل الخروج":"Logout","تسجيل الدخول":"Sign in","اسم المستخدم":"Username","كلمة السر":"Password","دخول":"Sign in","بيانات الدخول غير صحيحة":"Invalid login details",
"مبيعات اليوم":"Sales today","مبيعات الشهر":"Month sales","مديونية العملاء (لنا)":"Client debts (owed to us)","مستحق للموردين (علينا)":"Owed to suppliers","قيمة المخزون":"Stock value","مصروفات الشهر":"Month expenses","مصروفات الشهر الحالي":"Current month expenses","المنتج":"Product","المتبقي":"Remaining","الوحدة":"Unit","حد التنبيه":"Alert level","الكمية":"Qty","إجمالي البيع":"Total sales","لا توجد مبيعات هذا الشهر":"No sales this month","المخزون":"Stock","المخزون الحالي":"Current stock","أكثر العملاء طلباً":"Top clients","العميل":"Client","إجمالي المشتريات":"Total purchases","لا توجد مبيعات بعد":"No sales yet","صلاحية":"Expiry","قرب يخلص":"Low stock",
"منتج جديد":"New product","تعديل منتج":"Edit product","بحث بالاسم...":"Search by name...","بحث بالاسم أو التليفون...":"Search by name or phone...","بحث بالاسم أو امسح الباركود...":"Search by name or scan barcode...","بحث":"Search","الفئة":"Category","الصنف / الفئة":"Category","سعر الشراء":"Cost","سعر الشراء (التكلفة)":"Purchase price (cost)","سعر الجملة":"Wholesale price","سعر بيع الجملة":"Wholesale sale price","سعر التجزئة":"Retail price","سعر بيع التجزئة":"Retail sale price","سعر البيع":"Sale price","الرصيد الحالي بالمخزون":"Current stock","حد التنبيه (ينبهك لو المخزون وصله)":"Alert level (low stock warning)","الباركود (اختياري)":"Barcode (optional)","أقرب تاريخ انتهاء صلاحية (اختياري)":"Nearest expiry date (optional)","حفظ":"Save","رجوع":"Back","الاسم مطلوب":"Name is required","حذف":"Delete","اسم المنتج *":"Product name *","الوحدة (كيلو / كرتونة / قطعة...)":"Unit (kg / box / piece...)","عميل جديد":"New client","تعديل عميل":"Edit client","مورد جديد":"New supplier","تعديل مورد":"Edit supplier","الاسم *":"Name *","رقم التليفون":"Phone","تليفون":"Phone","تليفون ٢":"Phone 2","تليفون إضافي":"Extra phone","العنوان":"Address","نوع التعامل":"Deal type","ملاحظات":"Notes","النوع":"Type","جملة":"Wholesale","تجزئة":"Retail","(جملة)":"(wholesale)","(تجزئة)":"(retail)","المديونية":"Debt","لا يوجد عملاء بعد":"No clients yet","لا يوجد موردون بعد":"No موردون yet",
"الشركة":"Company","الشركة التابع لها":"Company","مستحق له (علينا)":"Owed to him","كشف حساب عميل":"Client statement","كشف حساب مورد":"Supplier statement","كشف":"Statement","الرصيد الحالي:":"Current balance:","مدين لنا":"Owes us","مستحق له":"Owed to him","تعديل البيانات":"Edit details","فاتورة جديدة":"New invoice","تحصيل":"Collect","دفع":"Pay","الفواتير":"Invoices","رقم":"No.","التاريخ":"Date","الإجمالي":"Total","المدفوع":"Paid","الباقي":"Remaining","التحصيلات":"Collections","المدفوعات":"Payments","المبلغ":"Amount","الطريقة":"Method","لا توجد فواتير":"No invoices","لا توجد حركات":"No transactions yet","لا توجد حركات بعد":"No transactions yet","السجل غير موجود":"Record not found","غير موجود":"Not found","الصفحة غير موجودة":"Page not found","غير مسموح":"Not allowed",
"فاتورة بيع جديدة":"New sales invoice","فاتورة شراء جديدة":"New purchase invoice","فاتورة بيع":"Sales invoice","فاتورة شراء":"Purchase invoice","العميل *":"Client *","المورد *":"Supplier *","المورد":"Supplier","الأصناف":"Items","السعر":"Price","-- اختر --":"-- select --","+ صنف آخر":"+ another item","خصم على الفاتورة":"Invoice discount","الخصم":"Discount","المدفوع الآن":"Paid now","حفظ الفاتورة":"Save invoice","الصافي":"Net","الصنف":"Item","طباعة / حفظ PDF":"Print / Save PDF","حذف الفاتورة":"Delete invoice","تحصيل الباقي":"Collect remainder","دفع الباقي":"Pay remainder","بيع":"Sale","شراء":"Purchase","مبيعات":"Sales","مشتريات":"Purchases","الكل":"All","بحث برقم الفاتورة أو الاسم...":"Search by invoice no. or name...","الحالة":"Status","خالص":"Paid up","لا توجد فواتير بعد":"No invoices yet","فاتورة البيع":"Sale invoice","إتمام البيع":"Complete sale","أضف منتج واحد على الأقل":"Add at least one product","مخزون:":"Stock:",
"+ تحصيل من عميل":"+ Collect from client","+ دفع لمورد":"+ Pay supplier","تحصيل من عميل":"Collect from client","دفع لمورد":"Pay supplier","طريقة الدفع":"Payment method","كاش":"Cash","فيزا":"Visa","تحويل بنكي":"Bank transfer","فودافون كاش":"Vodafone Cash","شيك":"Cheque","أخرى":"Other","فاتورة":"Invoice",
"إضافة مصروف":"Add expense","عام":"General","نقل ومواصلات":"Transport","إيجار":"Rent","كهرباء ومياه":"Utilities","أدوات وتغليف":"Packaging","صيانة":"Maintenance","موظف جديد":"New employee","الموظف":"Employee","الوظيفة":"Job","المرتب الشهري":"Monthly salary","إجمالي المدفوع":"Total paid","لا يوجد موظفون بعد":"No employees yet","تاريخ التعيين":"Hire date","صرف مرتب / دفعة":"Pay salary / payment","عن شهر":"For month","صرف":"Pay","المدفوعات السابقة":"Previous payments",
"عرض":"Show","إجمالي الربح":"Gross profit","المرتبات المصروفة":"Salaries paid","صافي الربح":"Net profit","التحصيلات من العملاء":"Collected from clients","المدفوع للموردين":"Paid to suppliers","اليوم":"Day","المبيعات":"Sales","البيع":"Sales","الربح":"Profit","المشتريات":"Purchases","الأسعار":"Prices","الأرخص":"Cheapest","فرق السعر":"Price gap","لا يوجد منتج مشترك بين أكثر من مورد بعد":"No shared products yet","لا يوجد":"None","لا توجد مبيعات":"No sales",
"توقع مبيعات الشهر الجاي":"Next month sales forecast","متوسط البيع اليومي (آخر 30 يوم)":"Avg daily sales (30 days)","أفضل يوم بيع":"Best sales day","الكمية المباعة":"Qty sold","لا توجد مبيعات كافية":"Not enough sales data","لا توجد بيانات كافية":"Not enough data",
"إضافة مستخدم":"Add user","اسم المستخدم *":"Username *","كلمة السر *":"Password *","الصلاحية":"Role","مدير":"Admin","موظف":"Employee","أُنشئ في":"Created","المستخدم":"User","تغيير كلمة السر":"Change password","انت لسه بتستخدم كلمة السر الافتراضية - غيّرها دلوقتي عشان تأمّن بياناتك":"You are still using the default password - change it now to secure your data","كلمة السر الحالية *":"Current password *","الجديدة *":"New *","تأكيد الجديدة *":"Confirm new *","تغيير":"Change","النسخ الاحتياطي":"Backup","الوقت":"Time","الحركة":"Action","التفاصيل":"Details","لا توجد حركات مسجلة بعد":"No activity logged yet","إضافة":"Add","تم الحفظ":"Saved","تم الحذف":"Deleted","تم":"Done",
"بناءً على متوسط آخر":"Based on the average of the last","شهور":"months","عميل نقدي":"Cash client","بيع سريع":"Quick sale","الأكثر مبيعاً هذا الشهر":"Best sellers this month","تعديل":"Edit","فاتورة":"Invoice","مخزون":"Stock","صافي ربح الشهر":"Net month profit","المتبقي غير المدفوع فقط":"Unpaid remainder only","المبيعات مقابل المصروفات - آخر 30 يوم":"Sales vs expenses - last 30 days","نواقص المخزون - تحتاج طلب توريد":"Low stock - needs reorder","الكمية المقترح طلبها":"Suggested reorder qty","تنبيهات الصلاحية (تشغيلات خلال 30 يوم)":"Expiry alerts (batches, 30 days)","الكمية المتبقية":"Remaining qty","تاريخ الصلاحية":"Expiry date","النهارده!":"Today!","وحدة ثانية (اختياري)":"Second unit (optional)","اسم الوحدة الثانية":"Second unit name","معامل التحويل (الوحدة الثانية = كام من الأساسية)":"Conversion factor (2nd unit = how many of the base)","سعر بيع الوحدة الثانية (تجزئة)":"2nd unit price (retail)","سعر بيع الوحدة الثانية (جملة)":"2nd unit price (wholesale)","مرتجع":"Return","حفظ التعديلات":"Save changes","ملغاة":"Cancelled","مرتجع - الفاتورة ملغاة وأثرها معكوس":"Returned - invoice cancelled and reversed","إجمالي الربح (بالتكلفة الفعلية)":"Gross profit (actual cost)","صافي الربح (بعد المصروفات والمرتبات)":"Net profit (after expenses & salaries)","اتجاه المبيعات اليومي - آخر 30 يوم":"Daily sales trend - last 30 days","ربح كل منتج (آخر 90 يوم)":"Profit per product (90 days)","ربح كل عميل (آخر 90 يوم)":"Profit per client (90 days)","بتتحرك بسرعة (آخر 30 يوم)":"Fast moving (30 days)","قاعدة في المخزن":"Sitting in stock","بعد خصم مصروفات":"After deducting expenses",
"بياناتي":"My details","الصلاحيات":"Permissions","تعديل الصلاحيات":"Edit permissions","حفظ الصلاحيات":"Save permissions","ربط بملف موظف (اختياري)":"Link to employee record (optional)","-- بدون ربط --":"-- no link --","حسابك غير مربوط بملف موظف - اطلب من المدير ربطه":"Your account is not linked to an employee record - ask the admin to link it","صفحة غير مسموحة لحسابك":"This page is not allowed for your account","إجمالي المدفوع:":"Total paid:","كل الصلاحيات":"All permissions","موظف - صلاحيات محددة":"Employee - custom permissions","تعديل مستخدم":"Edit user","كلمة سر جديدة (اتركها فاضية لو مش عايز تغيير)":"New password (leave empty to keep it)","الصلاحيات الممنوحة":"Granted permissions","بدون صلاحيات":"No permissions","بياناتي كموظف":"My employee record","الفواتير (عرض وإنشاء)":"Invoices (view & create)","تعديل / مرتجع / حذف الفواتير":"Edit / return / delete invoices","إدارة المستخدمين":"Manage users","الإعدادات والنسخ الاحتياطي":"Settings & backup","كل الحركات":"All activity","اختار الكل":"Select all","إلغاء الكل":"Clear all","حركات كل مستخدم":"Per-user activity","ملف الموظف":"Employee record","تذكير واتساب":"WhatsApp reminder","تذكير الديون":"Debt reminders","العملاء المدينون":"Debtor clients","مفيش تليفون":"No phone","مفيش عملاء عليهم ديون":"No debtors","الإشعارات":"Notifications","تحديد الكل كمقروء":"Mark all read","مفيش إشعارات":"No notifications","آخر 7 أيام":"Last 7 days","الشهر":"Month",
"محادثات الفريق":"Team Chat","الماسح والباركود":"Scanner & Codes","إنشاء مجموعات المحادثة":"Create chat groups",
"تصفية الجدول...":"Filter table...","تأكيد":"Confirm","إلغاء":"Cancel","نعم، متابعة":"Yes, proceed","هل أنت متأكد من المتابعة؟":"Are you sure you want to proceed?",
"تفاصيل الفاتورة":"Invoice Details","معلومات الفاتورة":"Invoice Information","رقم الفاتورة":"Invoice Number","المعرف الفريد":"Unique ID","تاريخ الإنشاء":"Created At","أنشئت بواسطة":"Created By","آخر تحديث":"Last Updated","حالة الفاتورة":"Invoice Status","حالة الدفع":"Payment Status","معلومات العميل":"Customer Information","معلومات المورد":"Supplier Information","بيانات غير متوفرة":"Not available","الأصناف والبنود":"Line Items","الكود / الباركود":"Code / Barcode","الإجمالي الفرعي":"Subtotal","نسبة الضريبة (%)":"Tax Rate (%)","الضريبة":"Tax","صافي الفاتورة":"Net Total","سجل التعديلات والمراجعة":"Audit History","الدفعات المرتبطة":"Linked Payments","عرض العميل":"View Client","عرض المورد":"View Supplier","كل المدفوعات":"All Payments","العودة للفواتير":"Back to Invoices","طباعة A4 احترافية":"A4 Print","تحميل PDF":"Download PDF",
"معتمدة (محمية)":"Finalized (Protected)","مدفوعة بالكامل":"Paid","مدفوعة جزئياً":"Partial","غير مدفوعة":"Unpaid","مسودة":"Draft","مفتوحة":"Open","اعتماد وحماية الفاتورة":"Finalize & Lock","فتح للتعديل (بسبب)":"Unlock with Reason","إضافة تسوية / تعديل إداري":"Admin Adjustment","هذه الفاتورة محمية (معتمدة أو مدفوعة بالكامل) ولا يمكن استبدالها بصمت. استخدم «فتح للتعديل» مع تسجيل السبب أو «مرتجع».":"This invoice is protected (finalized or fully paid) and cannot be silently overwritten. Use Unlock with Reason or Return.",
"سجل الإشعارات":"Notification History","تفاصيل الإشعار":"Notification Details","تحديد كمقروء":"Mark as read","تحديد كغير مقروء":"Mark as unread","فتح السجل المرتبط":"Open Related Record","السجل المرتبط غير موجود أو تم حذفه":"Related record no longer exists or was deleted","غير مقروء":"Unread","مقروء":"Read","الفئة:":"Category:","المستخدم المرتبط:":"Related User:",
"تفاصيل الحركة":"Activity Details","القسم / الوحدة":"Module","السجل المتأثر":"Affected Record","القيم السابقة":"Previous Values","القيم الجديدة":"New Values","الحقل":"Field","قبل":"Before","بعد":"After","لم تُسجّل قيم قبل/بعد لهذه الحركة التاريخية":"Before/after values were not recorded for this historical entry",
"تفاصيل الدفعة":"Payment Details","إدارة تذكير الديون":"Debt Reminder Management","إجمالي المديونيات":"Total Outstanding Debt","الفواتير غير الخالصة":"Unpaid / Partial Invoices","سجل التذكيرات":"Reminder History","معاينة التذكير":"Preview Reminder","إرسال عبر القناة المحددة":"Send via Selected Channel","تأكيد الإرسال":"Confirm Sent","قناة الإرسال":"Delivery Channel","واتساب (يدوي عبر wa.me)":"WhatsApp (Manual via wa.me)","بريد إلكتروني (SMTP)":"Email (SMTP)","Webhook / بوابة SMS":"Webhook / SMS Gateway","سجل داخلي فقط":"Internal Log Only","تم فتح واتساب":"WhatsApp Opened","تم الإرسال":"Sent","فشل الإرسال":"Failed","مسجل يدوياً":"Logged Manually","البريد الإلكتروني":"Email","إعدادات الفواتير والطباعة":"Invoice & Print Settings","عنوان الشركة":"Company Address","تليفون الشركة":"Company Phone","بريد الشركة":"Company Email","شروط الفاتورة":"Invoice Terms & Conditions","إعدادات قنوات التذكير (SMTP / Webhook)":"Reminder Channel Settings (SMTP / Webhook)",
"محادثة جديدة":"New Chat","مجموعة جديدة":"New Group","ابحث في المحادثات...":"Search conversations...","اكتب رسالتك هنا...":"Type your message...","متصل الآن":"Online","غير متصل":"Offline","تسجيل صوتي":"Voice Recording","إيقاف التسجيل":"Stop Recording","إرسال صورة":"Send Image","معاينة قبل الإرسال":"Preview before sending","اضغط على محادثة أو ابدأ محادثة جديدة":"Select a conversation or start a new chat","أعضاء المجموعة":"Group Members","اسم المجموعة":"Group Title","إنشاء":"Create",
"تفاصيل المنتج والباركود":"Product Details & Barcode","إنشاء باركود تلقائي":"Generate Barcode","تحميل PNG":"Download PNG","طباعة ملصق":"Print Label","رمز QR للمنتج":"Product QR Code","فتح الكاميرا":"Start Camera","إيقاف الكاميرا":"Stop Camera","مسح صورة":"Scan Image","امسح أو أدخل الكود...":"Scan or enter code...","بحث بالكود":"Lookup Code","توجيه الكاميرا نحو الباركود أو رمز QR...":"Point camera at barcode or QR code...",
"آخر 30 يوم":"Last 30 days","آخر 90 يوم":"Last 90 days","هذا الشهر":"This month","جميع الحالات":"All statuses","من تاريخ":"From date","إلى تاريخ":"To date","جاري الدخول...":"Signing in...",
"شكراً لتعاملكم معنا":"Thank you for your business","شروط وأحكام":"Terms","بيانات الشركة على الفاتورة":"Company details on the invoice","السجل المرتبط لم يعد موجوداً":"The related record is no longer available","تم حفظ الرسالة على الخادم":"Saved on the server","مقروءة":"Read","قناة البريد غير مُعدّة — لن تُعرض حالة إرسال ناجحة":"Email channel is not configured — a successful send will not be shown","قناة الرسائل غير مُعدّة — لن تُعرض حالة إرسال ناجحة":"Message gateway is not configured — a successful send will not be shown","واتساب يفتح عندك للإرسال اليدوي ولا يُعتبر مُرسلاً تلقائياً":"WhatsApp opens on your device for manual sending and is not marked as automatically delivered","حماية من التكرار":"Duplicate protection","آخر تذكير":"Last reminder","الرصيد حسب الحسابات":"Balance from the accounts","فواتير غير مسددة":"Open invoices","لا يوجد سجل تذكير":"No reminder history","القالب العربي":"Arabic template","القالب الإنجليزي":"English template","معاينة":"Preview","إرسال التذكير":"Send reminder","تم تسجيل التذكير خلال آخر 12 ساعة لهذا العميل. أعد المحاولة لاحقاً أو أكّد الإرسال مرة أخرى.":"A reminder was already recorded for this customer in the last 12 hours. Try later or confirm another send.","تأكيد الإرسال مرة أخرى":"Send again anyway","رقم الحركة":"Activity no.","بحث بالمستخدم أو السجل...":"Search by user or record...","كل الأقسام":"All modules","كل أنواع الحركة":"All action types","النتيجة":"Result","الموظف المرتبط":"Linked employee","فتح السجل":"Open record","لا توجد قيم سابقة أو جديدة مسجلة لهذه الحركة":"No previous or new values were recorded for this activity","الدفعة":"Payment","مرتبط بفاتورة":"Linked invoice","الطرف":"Party","عنوان الشركة":"Company address","تليفون الشركة":"Company phone","بريد الشركة":"Company email","شروط الفاتورة":"Invoice terms","خادم البريد":"Mail server","منفذ البريد":"Mail port","مستخدم البريد":"Mail user","كلمة سر البريد":"Mail password","رابط بوابة الرسائل":"Message gateway URL","اتركها فارغة للإبقاء على المحفوظة":"Leave blank to keep the saved value","حفظ قنوات التذكير":"Save reminder channels","البريد الإلكتروني":"Email","معرف العميل":"Customer ID","معرف المورد":"Supplier ID","وقت الإنشاء":"Created at","آخر تعديل":"Last update","بواسطة":"By","طريقة الدفع":"Payment method","لا توجد دفعات مرتبطة":"No linked payments","ملاحظات الفاتورة":"Invoice notes","صافي قبل الضريبة":"Net before tax","الإرسال الفعلي يتم من واتساب بعد فتح الرابط":"The actual send happens in WhatsApp after the link opens","تم تجهيز واتساب ولم يُؤكَّد الإرسال من مزود":"WhatsApp was prepared; delivery was not confirmed by a provider","مسجل في السجل فقط":"Logged internally only","فشل":"Failed","القناة":"Channel","المستلم":"Recipient","الرسالة":"Message","الحالة":"Status","لا توجد دفعات":"No payments","عرض التفاصيل":"View details","ساعات":"hours","مسجل منذ":"Recorded at","الإيصال / المرجع":"Receipt / Ref","القيم المسجلة":"Recorded Values","لا يوجد عملاء عليهم ديون مستحقة":"No customers with outstanding debt","المبالغ المستحقة":"Outstanding Balances","فتح رابط واتساب":"Open WhatsApp Link","قناة التذكير":"Reminder Channel","حالة القناة":"Channel Status","مُعدّ وجاهز":"Configured & Ready","غير مُعدّ":"Not Configured","ملاحظة القناة":"Channel Note","تحصيلات الفترة":"Period Collections","إجمالي الفواتير":"Total Invoiced","المدفوع":"Paid","الرصيد المتبقي":"Remaining Balance","العودة لقائمة الفواتير":"Back to Invoices","تاريخ التحديث":"Updated At","المستخدم المحدّث":"Updated By","رقم التليفون":"Phone","العنوان":"Address","نوع العميل":"Client Type","إجمالي الفاتورة":"Invoice Total","تم التوصيل":"Delivered","تمت القراءة":"Read","مُرسلة":"Sent","تحديث":"Refresh",
"معاينة الصورة قبل الإرسال":"Image preview before sending","إرسال الصورة":"Send Image","جاري التسجيل...":"Recording...","إيقاف":"Stop","معاينة التسجيل قبل الإرسال":"Voice preview before sending","إرسال الصوت":"Send Voice","إرفاق صورة":"Attach image","إرفاق ملف أو مستند":"Attach file or document","إرسال":"Send","إنشاء مجموعة":"Create Group","اسم المجموعة *":"Group Name *","الأعضاء":"Members","اختر محادثة أو ابدأ محادثة جديدة":"Select a conversation or start a new chat","لا توجد محادثات بعد":"No conversations yet","لا توجد رسائل بعد - ابدأ الحديث الآن":"No messages yet - start talking now","تم رفض إذن الميكروفون أو لا يوجد ميكروفون متصل":"Microphone permission denied or no microphone connected","الميكروفون غير مدعوم في هذا المتصفح":"Microphone is not supported in this browser","الملف غير مدعوم أو الحجم أكبر من الحد المسموح":"File type not supported or exceeds size limit","جارٍ الرفع...":"Uploading...","معاينة الملف قبل الإرسال":"File preview before sending","إرسال الملف":"Send File","تحميل الملف":"Download File","فتح الملف":"Open File","اتصال مباشر":"Live Connected","جاري إعادة الاتصال...":"Reconnecting...","غير متصل بالخادم":"Disconnected","إعادة تشغيل":"Replay","بحث في الرسائل...":"Search messages...","تحميل رسائل أقدم":"Load older messages","إلغاء التعديل":"Cancel Editing","تعديل الفاتورة":"Edit Invoice","تفاصيل السجل المرتبط":"Related Record Details","المدفوع مسبقاً (محفوظ)":"Previously Paid (Preserved)","دفعة إضافية الآن":"Additional Payment Now","لا توجد قيم مسجلة":"No values recorded","نوع الحركة":"Action Type","الأصناف والمنتجات":"Products & Line Items","إجمالي الربح":"Gross Profit","موظف":"Employee","سجل التعديل محفوظ":"Audit trail preserved","صورة":"Image","رسالة صوتية":"Voice message","مستند / ملف":"Document / File","فتح للتعديل":"Unlock for editing","تعديل":"Edit","العميل":"Client","تعديل فاتورة بيع":"Edit Sales Invoice","تعديل فاتورة شراء":"Edit Purchase Invoice","جاري الاتصال...":"Connecting...","متصل":"Online","عرض التفاصيل":"View details","فتح":"Open","المحادثات":"Conversations","فريق العمل":"Team Members","تعذر تحميل المحادثات":"Could not load chat","إعادة المحاولة":"Retry","اسم المستخدم موجود بالفعل":"Username already exists",
"تعميم":"Announcement","إنشاء قناة تعميم عام":"Create Announcement Channel","عنوان التعميم *":"Announcement Title *","القسم (اختياري)":"Department (optional)","تحديد":"Select","محدد":"selected","حذف لدي":"Delete for me","حذف للجميع":"Delete for everyone","حذف لدي فقط":"Delete for me only","حذف الرسالة":"Delete Message","اختر طريقة حذف الرسالة":"Choose how to delete this message","حذف المحادثة":"Delete Conversation","يمكنك إخفاء المحادثة لديك فقط أو حذفها للجميع حسب الصلاحية":"You can hide this conversation for yourself or delete it for everyone if permitted","سبب الحذف (اختياري)":"Deletion reason (optional)","تم حذف هذه الرسالة":"This message was deleted","معدّلة":"Edited","سجل التعديلات":"Edit History","لا توجد تعديلات":"No edits","تعديل الرسالة":"Edit message","رد":"Reply","إخفاء لدي":"Hide for me","أعضاء المجموعة":"Group Members","إزالة":"Remove","إضافة عضو":"Add member","غير مسموح بحذف رسائل الآخرين للجميع":"Not allowed to delete others' messages for everyone","صورة الملف الشخصي":"Profile Picture","تغيير الصورة":"Change Picture","حذف الصورة":"Remove Picture","بوابة الموظف":"Employee Portal","الطلبات":"Requests","الورديات":"Shifts","الحضور والانصراف":"Attendance","المهام":"Tasks","أداء الموظفين":"Employee Performance","الأهداف ومؤشرات الأداء":"Goals & KPIs","قاعدة المعرفة":"Knowledge Base","اسأل نظامك":"Ask Your Business","ملف العميل 360":"Customer 360",
"الطلبات الرقمية":"Digital Requests","الطلبات الرقمية للموظفين":"Digital Employee Requests","الحضور والانصراف الذكي":"Smart Attendance","جدولة الورديات":"Shift Scheduling","الأهداف و KPIs":"Goals & KPIs","اسأل نظامك (Ask Your Business)":"Ask Your Business","الإدارة والموارد البشرية":"Management & HR",
"ملف العميل الشامل":"Customer 360°","تفضيلات الإشعارات":"Notification Preferences","ملف التعريف الشخصي":"User Profile","إلغاء الفاتورة":"Cancel Invoice","تعديل الفاتورة":"Edit Invoice","تفاصيل المهمة":"Task Details","العودة للمهام":"Back to Tasks","العودة للطلبات":"Back to Requests","العودة لقاعدة المعرفة":"Back to Knowledge Base",
"إرسال الطلب":"Submit Request","موافقة":"Approve","رفض":"Reject","إلغاء الطلب":"Cancel Request","حفظ الوردية":"Save Shift","تعيين الوردية":"Assign Shift","لوحة Kanban":"Kanban Board","عرض الجدول":"Table View","القسم":"Department","رمز PIN للحضور (اختياري)":"Attendance PIN (optional)","رصيد الإجازات (يوم)":"Leave balance (days)",
"مركز التراجع والاسترداد":"Undo & Recovery Center","سلة المحذوفات":"Trash Bin","بحث شامل... (Ctrl+K)":"Global search... (Ctrl+K)","إجراء سريع":"Quick Action","البحث الذكي الشامل":"Global Smart Search","سجل العمليات والتراجع":"Operation History & Undo","استعادة":"Restore","تراجع":"Undo","حذف نهائي":"Permanent Delete","نظرة عامة":"Overview","النبض التشغيلي والتنبيهات":"Operational Pulse & Alerts","مبيعات الفترة":"Period sales","صافي ربح الفترة":"Period net profit","مصروفات الفترة":"Period expenses","عرض كل النتائج":"View all results","عمليات البحث الأخيرة":"Recent searches","تعديل المخزون":"Adjust Stock",
"إعادة تعيين بيانات النظام":"Reset System Data","إعادة تعيين بيانات النظام (System Data Reset)":"System Data Reset","حذف المحدد":"Delete Selected","حذف الكل":"Clear All","تحديد الكل":"Select All","تأكيد الحذف":"Confirm Delete","السجل:":"Record:","النوع:":"Type:","التأثير:":"Consequence:","الاستعادة:":"Recovery:","قابل للاستعادة من سلة المحذوفات":"Recoverable from Trash Bin","حذف نهائي لا يمكن التراجع عنه":"Permanent deletion (cannot be undone)",
"سلة المحذوفات واستعادة السجلات":"Trash Bin & Record Recovery","حذف المحدد نهائياً":"Permanently Delete Selected","إفراغ سلة المحذوفات":"Empty Trash Bin","إفراغ سلة المحذوفات بالكامل":"Empty Entire Trash Bin","سلة المحذوفات فارغة حالياً":"Trash Bin is currently empty","تشغيلات المخزون والصلاحية":"Stock Batches & Expiry","حذف التشغيلة":"Delete Batch","تصفية":"Filter","كل أنواع السجلات":"All record types","بحث بالاسم أو الرقم...":"Search by name or ID...","الاسم / السجل":"Name / Record","تفاصيل إضافية":"Extra details","تاريخ الحذف":"Deleted at","المستخدم الحاذف":"Deleted by","الإجراءات":"Actions","تأكيد الحذف النهائي":"Confirm Permanent Deletion","سبب الحذف النهائي":"Permanent deletion reason",
"نوع إعادة التعيين":"Reset mode","تنفيذ إعادة التعيين":"Execute System Reset","خيار ١ — إعادة تعيين انتقائية (تحديد الفئات)":"Option 1 — Selective Reset (Choose categories)","خيار ٢ — إعادة تعيين كاملة لجميع بيانات العمل (البدء من الصفر)":"Option 2 — Complete Reset of All Business Data (Start Fresh)","إعادة إدخال كلمة سر المدير *":"Re-enter Admin Password *","تقرير تنفيذ إعادة التعيين":"Reset Execution Report","الوضع المنفذ":"Executed mode","إجمالي السجلات المحذوفة":"Total records deleted","النسخة الاحتياطية الموثقة":"Verified backup","فحص سلامة قاعدة البيانات":"Database integrity check","العودة للإعدادات":"Back to Settings",
"اختر العميل / المورد":"Choose Customer / Supplier","اختر العميل":"Choose Customer","اختر المورد":"Choose Supplier","العميل/المورد":"Customer / Supplier","لا يوجد عملاء مسجلون بعد":"No customers registered yet","لا يوجد موردون مسجلون بعد":"No suppliers registered yet","لا توجد نتائج مطابقة":"No matching records found","إضافة عميل جديد":"+ Add New Customer","إضافة مورد جديد":"+ Add New Supplier","ابحث بالاسم أو التليفون...":"Search by name or phone...","يرجى اختيار العميل أولاً":"Please select a customer first","يرجى اختيار المورد أولاً":"Please select a supplier first","تم اختيار":"Selected",
"الملف الشخصي":"My Profile","إعدادات الحساب":"Account Settings","نشاطي":"My Activity","الأمان والجلسات":"Security","الفريق والاعتمادات":"Team & Approvals","المعلومات الشخصية والوظيفية":"Personal & Employment Information","المسؤوليات الإدارية والصلاحيات الممنوحة":"Management Responsibilities & Permissions","الجلسات النشطة":"Active Sessions","سجل تسجيل الدخول":"Login History","إنهاء الجلسة":"Revoke Session","الجلسة الحالية":"Current Session","تغيير الصورة":"Change Picture","حذف الصورة":"Remove Picture",
"القسم الأصلي":"Original Module","المعرف الأصلي":"Original ID","اسم السجل":"Record Name","سبب الحذف":"Deletion Reason","استعادة المحدد":"Restore Selected","تفاصيل السجل المحذوف":"Deleted Record Details","كل الأقسام":"All Modules","كل الأنواع":"All Types","كل المستخدمين":"All Users","كل الأدوار":"All Roles","كل مستويات الأهمية":"All Severities","كل النتائج":"All Results",
"مركز التدقيق ومراقبة النشاط":"Activity & Audit Center","إجمالي الحركات":"Total Activities","حركات اليوم":"Today's Activities","المستخدمون النشطون اليوم":"Active Users Today","عمليات الدخول":"Login Attempts","محاولات دخول فاشلة":"Failed Logins","عمليات الحذف":"Deletions","السجلات المستعادة":"Restored Records","عمليات حساسة":"Sensitive Operations","تنبيهات الأمان المفتوحة":"Open Security Alerts","تنبيهات الأمان واكتشاف الأنشطة غير المعتادة":"Security Alerts & Unusual Activity Detection","الخطورة":"Severity","مراجعة":"Mark Reviewed","إغلاق / معالجة":"Resolve","عنوان النشاط":"Activity Title","تصنيف النشاط":"Activity Category","التاريخ والوقت الدقيق":"Exact Timestamp","عنوان IP / الجلسة":"IP / Session","معلومات الجهاز والمتصفح":"Device & Browser Info","مقارنة القيم (قبل وبعد التعديل)":"Before & After Comparison","حذف الباركود":"Clear Barcode",
"تعديل الملف الشخصي":"Edit Profile","المعلومات الشخصية":"Personal Information","المهام المكتملة":"Completed Tasks","المهام المسندة":"Assigned Tasks","نسبة الحضور":"Attendance Rate","الأهداف المحققة":"Goals Achieved","نقاط الأداء":"Performance Score","المستخدمون النشطون":"Active Users","أعضاء الفريق النشطين":"Active Team Members","متوسط أداء الفريق":"Team Performance Avg","النشاط الإداري":"Administrative Activity","طلبات بانتظار الاعتماد":"Pending Approvals","نبذة ومعلومات سريعة":"About Me","آخر النشاطات":"Recent Activity","أحدث الإشعارات":"Recent Notifications","عرض الكل ›":"View All ›","وصول سريع":"Quick Access","نظرة عامة على الأمان":"Security Overview","حالة الحساب آمنة":"Your account is secure","آخر تحديث لكلمة السر":"Last Password Update","إدارة الجلسات ›":"Manage Sessions ›","تاريخ الانضمام":"Date Joined","آخر دخول":"Last Login","متصل الآن":"Online","غير متصل":"Offline","نشط":"Active","معطّل":"Inactive","تعديل البيانات الشخصية":"Edit Personal Information","تعديل الإعدادات الكاملة":"Edit Full Settings","تحديث البيانات المسموح بها":"Update Permitted Details","الاسم الكامل":"Full Name","الاسم الكامل *":"Full Name *","الاسم المعروض *":"Display Name *","المسمى الوظيفي":"Job Title","المعرف الوظيفي":"Employee ID","دور الحساب":"Account Role","حالة الحساب":"Account Status","اللغة والمظهر":"Language & Appearance","لغة الواجهة":"Interface Language","المظهر":"Theme","الداكن":"Dark","الفاتح":"Light","تحديث كلمة السر":"Update Password","سجل نشاطي":"My Activity","بحث في النشاط...":"Search activity...","العودة إلى نشاطي":"Back to My Activity","إنهاء الجلسات الأخرى":"Logout Other Sessions","آخر تسجيل دخول":"Last Login Time","محاولات الدخول المسجلة":"Recorded Login Events","الجهاز والمتصفح":"Device & Browser","وقت البدء":"Started At","آخر نشاط":"Last Active","الإجراء":"Action","حفظ التفضيلات":"Save Preferences","مدير النظام · ADMIN":"Administrator · ADMIN","مشرف / إدارة · MANAGER":"Manager · MANAGER","موظف · EMPLOYEE":"Employee · EMPLOYEE","المهام الحالية":"Current Tasks","الحضور والوردية":"Attendance & Shift","نبذة مختصرة":"Short Bio","ناجحة":"Success","فاشلة":"Failed","عرض التفاصيل":"View Details","تفاصيل":"Details","تسجيل الدخول والأمان":"Login & Security","التعديلات والتحديثات":"Updates","عمليات الاستعادة":"Restorations",
"ملخص المعلومات الشخصية":"Personal Information Summary","صيغة البريد الإلكتروني غير صحيحة":"Invalid email format","رقم التليفون غير صالح — أدخل أرقاماً صحيحة (6 إلى 16 رقم)":"Invalid phone number — enter 6 to 16 digits","البيانات الشخصية والوظيفية":"Personal & Employment Details","الوردية الحالية":"Current Shift",
"المنتجات والمخزون":"Products & Inventory","قائمة المنتجات والمخزون":"Products & Stock List","إضافة منتج جديد":"Add New Product","كتالوج أسعار المنتجات":"Product Price Catalog","جاري الحفظ...":"Saving...","إضافة منتج":"Add Product","تعديل المنتج":"Edit Product","تعديل البيانات":"Edit Information","وصف المنتج":"Product Description","صورة المنتج (اختياري)":"Product Image (optional)","بحث فوري بالاسم أو الفئة...":"Instant search by name or category...","لا توجد منتجات مطابقة لبحثك":"No matching products found","لا توجد منتجات مطابقة":"No Products Found","التعليقات والملاحظات":"Comments & Notes","أضف تعليقاً أو ملاحظة...":"Add a comment or note...","إضافة تعليق":"Add Comment","لا توجد تعليقات بعد":"No comments yet","عرض البطاقات":"Card View","عرض الجدول":"Table View","إزالة الصورة الحالية":"Remove current image","تعديل التعليق":"Edit Comment","تاريخ التسجيل":"Registration Date","مسح البحث":"Clear Search","ج.م":"EGP","نتائج البحث المباشر":"Live Search Results","تعليق":"comment","لا توجد منتجات مطابقة لعبارة البحث":"No products match your search","بحث فوري بالاسم أو الفئة أو الباركود...":"Instant search by name, category or barcode...","بطاقات":"Cards","جدول":"Table","وصف المنتج (اختياري)":"Product Description (optional)","حفظ المنتج":"Save Product","السعر:":"Price:","عرض كل السجل":"View Full History","تفضيلات":"Preferences","تعذر تحميل الإشعارات":"Failed to load notifications","إغلاق":"Close","جديد":"New","مهم":"Important","سعر المنتج *":"Product Price *","سعر المنتج":"Product Price","التصنيف (اختياري)":"Category (optional)","وصف مختصر (اختياري)":"Short description (optional)","اسم المنتج مطلوب":"Product name is required","أدخل سعراً صحيحاً (أكبر من أو يساوي 0)":"Please enter a valid price (>= 0)","لا توجد منتجات في الكتالوج بعد":"No products in the catalog yet","مرجع أسعار المنتجات الشخصي — ابحث فوراً بالاسم أو التصنيف":"Personal product & price reference — search instantly by name or category","إجمالي المنتجات":"Total Products","التصنيفات":"Categories","مسح":"Clear","سيتم حذف هذا المنتج نهائياً من قاعدة البيانات.":"This product will be permanently deleted from the database.","حذف المنتج":"Delete Product",
"معلومات الحساب":"Account Information","المعلومات الوظيفية":"Employment Information","غير محدد":"Not specified",
"إدارة كلمة مرور حساب الموظف":"Manage Employee Password","تحديث كلمة سر الموظف":"Update Employee Password",
"أدخل كلمة السر الجديدة":"Enter new password","أعد إدخال كلمة السر":"Confirm new password",
"تغيير كلمة المرور مسموح لمدير النظام فقط":"Password changes are allowed for Administrators only",
"أدخل السعر":"Enter price","أدخل سعر التجزئة":"Enter retail price","أدخل سعر الجملة":"Enter wholesale price",
"أدخل سعر الشراء":"Enter cost price","أدخل الكمية":"Enter quantity","أدخل الكمية (اختياري)":"Enter quantity (optional)",
"أدخل المبلغ":"Enter amount","أدخل المبلغ (اختياري)":"Enter amount (optional)","أدخل الخصم":"Enter discount",
"أدخل النسبة":"Enter rate (%)","أدخل المرتب":"Enter salary","أدخل القيمة المستهدفة":"Enter target value",
"أدخل حد التنبيه":"Enter alert level",
"الرصيد المالي":"Financial Balance","المرتب الشهري":"Monthly Salary",
"المعلومات الشخصية والحساب":"Personal & Account Information","بيانات الحساب والعمل":"Account & Employment Details",
"كود المنتج":"Product Code","كود المنتج (اختياري)":"Product Code (optional)",
"معلومات المنتج":"Product Information","التسعير":"Pricing","معلومات إضافية":"Additional Information",
"سعر بيع التجزئة *":"Selling Price *","الرصيد المتاح بالمخزون":"Available Quantity",
"استعادة الكل":"Restore All","المنتجات والمخزون":"Products & Inventory",
"بحث فوري بالاسم أو الكود أو الفئة أو الباركود...":"Instant search by name, code, category or barcode...",
"عرض / إخفاء قائمة المنتجات":"Toggle Products Menu",
"صحة النظام ونظرة سريعة":"System Health & Quick Insights","حالة النظام":"System Status","يعمل بكفاءة":"Operational",
"قاعدة البيانات":"Database Status","متصلة (WAL)":"Connected (WAL)","متصلة":"Connected",
"تنبيهات نقص المخزون":"Low Stock Alerts","الإشعارات المهمة":"Important Notifications",
"غير مقروءة":"Unread","آخر التحديثات":"Recent System Updates","لا توجد تحديثات إضافية":"No recent updates",
"منتج كتالوج":"Catalog Item","إشعار":"Notification","حالة المخزون":"Inventory Status",
"تحذيرات النظام":"System Warnings","آخر عمليات النظام":"Recent System Operations",
"لا توجد عمليات حديثة":"No recent operations"
}

ICONS_CLIENT_JSON = json.dumps({
    "sun": icon("sun", 16),
    "moon": icon("moon", 16),
    "eye": icon("eye", 16),
    "eyeoff": icon("eyeoff", 16),
    "play": icon("play", 15),
    "pause": icon("pause", 15),
    "download": icon("download", 15),
    "file": icon("file", 18),
    "refresh": icon("refresh", 14),
}, ensure_ascii=False)

I18N_CLIENT_JS = (
    "window.__I18N=" + json.dumps(I18N, ensure_ascii=False) + ";"
    "window.__ICONS=" + ICONS_CLIENT_JSON + ";"
)

def friday_logo(font=58, tag=""):
    """شعار Friday ثلاثي الأبعاد - CSS/SVG مضمّن بدون ملفات"""
    depth = max(3, min(16, round(font / 4)))
    sil_cols = ["#c9d2e8","#bfc8de","#b5bed4","#abb4ca","#a1aac0","#97a0b6","#8d96ac","#838ca2","#798298","#6f788e","#656e84","#5b647a","#515a70","#475066","#3d465c","#333c52"][:depth]
    gold_cols = ["#d9a83e","#cf9e38","#c59433","#bb8a2d","#b18028","#a77622","#9d6c1d","#936217","#8a5812","#804e0d","#764409","#6c3a06"][:depth]
    sil = ",".join(f"{i}px {i}px 0 {c}" for i, c in enumerate(sil_cols, 1))
    gold = ",".join(f"{i}px {i}px 0 {c}" for i, c in enumerate(gold_cols, 1))
    big = f",{depth + 3}px {depth + 5}px {max(6, depth * 2)}px rgba(0,0,0,.5)"
    sw_w = round(font * 2.27)
    pa = "print-color-adjust:exact;-webkit-print-color-adjust:exact;"
    tag_html = (f'<div style="font-size:{max(10, round(font * 0.19))}px;color:#8f9bb3;font-weight:600;'
                f'margin-top:{round(font * 0.14)}px">{escape(tag)}</div>') if tag else ""
    return f"""<div style="text-align:center;line-height:1;direction:ltr">
<div style="font-family:'Segoe UI',Tahoma,Arial,sans-serif;font-size:{font}px;font-weight:900;font-style:italic;letter-spacing:1px;{pa}">
<span class="logo-fri" style="text-shadow:{sil}{big};{pa}">Fri</span><span style="background:linear-gradient(180deg,#FFE9A8 15%,#FFC531 45%,#E8960F 100%);-webkit-background-clip:text;background-clip:text;color:transparent;text-shadow:{gold}{big};{pa}">day</span></div>
<svg width="{sw_w}" height="{max(8, round(sw_w * 0.1))}" viewBox="0 0 340 34" style="margin-top:{round(font * 0.04)}px"><defs><linearGradient id="fridaysw" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#FFC531"/><stop offset="1" stop-color="#FF8A1E"/></linearGradient></defs><path d="M168 20 C 220 8, 290 9, 332 17" stroke="#3d2807" stroke-width="9" fill="none" stroke-linecap="round" transform="translate(4,5)" opacity=".8"/><path d="M168 20 C 220 8, 290 9, 332 17" stroke="url(#fridaysw)" stroke-width="7" fill="none" stroke-linecap="round"/></svg>
{tag_html}</div>"""

_AMBIENT = ('<div class="ambient" aria-hidden="true"><div class="aurora"></div><div class="techgrid"></div>'
            '<div class="orb o1"></div><div class="orb o2"></div>'
            '<span class="pt p1"></span><span class="pt p2"></span><span class="pt p3"></span>'
            '<span class="pt p4"></span><span class="pt p5"></span><span class="pt p6"></span></div>')

def layout(title, body, user=None, active="", msg="", back_url=None, con=None):
    import db as _db
    items = []
    for item in NAV:
        if item[0] == "grp":
            items.append(item)
        elif item[0] == "sub":
            perm = item[3]
            if perm and not _db.can(user, perm):
                continue
            items.append(item)
        else:
            perm = item[3] if len(item) > 3 else None
            if perm == "trash_access":
                if not _db.can_access_trash(user):
                    continue
            elif perm and not _db.can(user, perm):
                continue
            items.append(item)
    if user and user.get("employee_id") and not _db.can(user, "employees"):
        for _i, _it in enumerate(items):
            if _it[0] == "/":
                items.insert(_i + 1, ("/employees", "بياناتي", "badge"))
                break
    ncount = 0
    chat_unread = 0
    trash_cnt = 0
    pw_warn = False
    if user:
        own_con = con is None
        try:
            _nc = con if con is not None else _db.connect()
            ncount = _db.notif_count(_nc, user)
            chat_unread = _db.chat_unread_count(_nc, user["id"])
            if _db.can_access_trash(user):
                trash_cnt = _db.trash_count(_nc, user)
            if user.get("role") == "admin":
                pw_warn = _db.get_setting(_nc, "pw_changed_" + user["username"], "") != "1"
            if own_con:
                _nc.close()
        except Exception:
            ncount = 0
            chat_unread = 0
            trash_cnt = 0

    # Group items into collapsible navigation groups
    groups = []
    cur_grp = None
    for item in items:
        if item[0] == "grp":
            cur_grp = {"title": item[1], "links": [], "has_active": False}
            groups.append(cur_grp)
        else:
            if cur_grp is None:
                cur_grp = {"title": "القائمة", "links": [], "has_active": False}
                groups.append(cur_grp)
            if item[0] == "sub":
                if active and any(active == sub_it[0] for sub_it in item[4]):
                    cur_grp["has_active"] = True
            elif active and item[0] == active:
                cur_grp["has_active"] = True
            cur_grp["links"].append(item)

    nav = ""
    for gidx, grp in enumerate(groups):
        if not grp["links"]:
            continue
        links_html = ""
        for item in grp["links"]:
            if item[0] == "sub":
                sub_lbl, sub_ic, sub_children = item[1], item[2], item[4]
                sub_key = "products"
                sub_has_on = bool(active and any(active == ch[0] for ch in sub_children))
                sub_cls = "nav-sub-wrap open" if sub_has_on else "nav-sub-wrap"
                btn_on = " on" if sub_has_on else ""
                ch_html = "".join(
                    f'<a class="nav-sub-link{" on" if active and active == ch[0] else ""}" href="{ch[0]}" data-tip="{escape(ch[1])}">'
                    f'{icon(ch[2], 15)}<span class="nav-lbl">{escape(ch[1])}</span></a>'
                    for ch in sub_children
                )
                links_html += (
                    f'<div class="{sub_cls}" data-sub="{sub_key}" data-has-active="{"1" if sub_has_on else "0"}">'
                    f'<button type="button" class="nav-sub-btn{btn_on}" onclick="toggleNavSub(\'{sub_key}\')" aria-expanded="{"true" if sub_has_on else "false"}" data-tip="{escape(sub_lbl)}">'
                    f'{icon(sub_ic, 17)}<span class="nav-lbl">{escape(sub_lbl)}</span>'
                    f'<svg class="sub-chev" viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2"><polyline points="6 9 12 15 18 9"/></svg>'
                    f'</button>'
                    f'<div class="nav-sub-items"><div class="nav-sub-inner">{ch_html}</div></div>'
                    f'</div>'
                )
                continue
            href, label, ic = item[0], item[1], item[2]
            on = "on" if active and href == active else ""
            badge_html = ""
            if href == "/chat":
                badge_html = f'<span class="nav-badge" id="chatbadge" style="display:{"inline-flex" if chat_unread else "none"}">{chat_unread}</span>'
            elif href == "/trash":
                badge_html = f'<span class="nav-badge" id="trashbadge" style="display:{"inline-flex" if trash_cnt else "none"}">{trash_cnt}</span>'
            links_html += f'<a class="{on}" href="{href}" data-tip="{escape(label)}">{icon(ic, 17)}<span class="nav-lbl">{escape(label)}</span>{badge_html}</a>'
        ha = "1" if grp["has_active"] else "0"
        nav += (
            f'<div class="nav-group" data-grp="{gidx}" data-has-active="{ha}">'
            f'<button type="button" class="grp nav-grp-btn" onclick="toggleNavGroup({gidx})" aria-expanded="true">'
            f'<span>{escape(grp["title"])}</span>'
            f'<svg class="grp-chev" viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2.2"><polyline points="6 9 12 15 18 9"/></svg>'
            f'</button><div class="nav-grp-items">{links_html}</div></div>'
        )

    msg_html = f'<div class="msg ok"><span>{escape(msg)}</span><button type="button" class="msg-x" onclick="this.parentElement.remove()" aria-label="Close">×</button></div>' if msg else ""
    uname = user["username"] if user else ""
    udisp = (user.get("display_name") or uname) if user else ""
    urole_lbl = "مدير" if (user and user.get("role") == "admin") else "موظف"
    uinit = uname[:1].upper() if uname else "U"
    uav_html = (f'<img src="/api/users/{user["id"]}/avatar?v={escape((user.get("avatar") or "")[:12])}" alt="{escape(uinit)}">'
                if user else escape(uinit))
    show_back = (active != "/") if back_url is None else bool(back_url)
    fallback_back = back_url if back_url else (active if active and active != "/" else "/")
    back_btn = (f'<button type="button" class="iconbtn sq back-btn noprint" onclick="goBack(\'{escape(fallback_back)}\')" '
                f'title="رجوع" aria-label="Back">{icon("back", 17)}</button>') if show_back else ""
    csrf_tok = (user.get("csrf_token") or "") if user else ""
    csrf_meta = f'<meta name="csrf-token" content="{escape(csrf_tok)}">' if csrf_tok else ""

    # Permission-aware quick actions menu
    qa_links = []
    if _db.can(user, "pos"):
        qa_links.append(('/pos', 'بيع سريع POS', 'zap'))
    if _db.can(user, "invoices"):
        qa_links.append(('/invoices/new?kind=sale', 'فاتورة بيع', 'receipt'))
        qa_links.append(('/invoices/new?kind=purchase', 'فاتورة شراء', 'cart'))
    if _db.can(user, "clients"):
        qa_links.append(('/clients/new', 'عميل جديد', 'userplus'))
    if _db.can(user, "products"):
        qa_links.append(('/products/new', 'منتج جديد', 'plus'))
    if _db.can(user, "expenses"):
        qa_links.append(('/expenses', 'إضافة مصروف', 'wallet'))
    qa_html = ""
    if qa_links:
        qa_items = "".join(f'<a href="{h}">{icon(ic, 15)}<span>{escape(lbl)}</span></a>' for h, lbl, ic in qa_links)
        qa_html = (
            f'<div class="qa-wrap">'
            f'<button type="button" class="btn sm qa-btn" onclick="toggleDropMenu(\'qamenu\', event)">{icon("plus", 15)}<span class="qa-lbl">إجراء سريع</span></button>'
            f'<div class="drop-menu" id="qamenu">{qa_items}</div>'
            f'</div>'
        )

    reset_menu_item = f'<a href="/settings/reset">{icon("alert", 15)}<span>إعادة تعيين بيانات النظام</span></a>' if user.get("role") == "admin" else ""
    user_menu_html = (
        f'<div class="umenu-wrap">'
        f'<button type="button" class="umenu-btn" onclick="toggleDropMenu(\'umenu\', event)" aria-label="Account menu">'
        f'<span class="umenu-av">{uav_html}</span>'
        f'<span class="umenu-info"><span class="umenu-name">{escape(udisp)}</span><span class="umenu-role">{urole_lbl}</span></span>'
        f'<svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2"><polyline points="6 9 12 15 18 9"/></svg>'
        f'</button>'
        f'<div class="drop-menu" id="umenu">'
        f'<div class="drop-head"><b>{escape(udisp)}</b><div class="mut" style="font-size:11.5px">@{escape(uname)} · {urole_lbl}</div></div>'
        f'<a href="/profile">{icon("badge", 15)}<span>الملف الشخصي</span></a>'
        f'{reset_menu_item}'
        f'<div class="drop-sep"></div>'
        f'<a href="/logout" class="danger">{icon("logout", 15)}<span>تسجيل الخروج</span></a>'
        f'</div></div>'
    ) if user else ""

    notif_menu_html = (
        f'<button class="iconbtn sq nbell" type="button" id="notifbtn" onclick="toggleNotif(event)" '
        f'title="الإشعارات" aria-label="الإشعارات" aria-haspopup="true" aria-expanded="false">'
        f'{icon("bell", 16)}'
        f'<span class="nbadge" id="nbadge" style="display:{"flex" if ncount else "none"}">{ncount}</span>'
        f'</button>'
    ) if user else ""
    notif_drawer_html = (
        '<div class="nback noprint" id="nback" onclick="closeNotif()"></div>'
        '<div class="notif-drawer noprint" id="npanel" role="dialog" aria-modal="true" aria-label="الإشعارات"></div>'
    ) if user else ""

    uid_meta = f'<meta name="current-uid" content="{user["id"]}">' if user else ""

    return f"""<!doctype html><html lang="ar" dir="rtl"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">{csrf_meta}{uid_meta}
<link rel="manifest" href="/manifest.json"><meta name="theme-color" content="#050a18" id="themecolor">
<meta name="mobile-web-app-capable" content="yes"><meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="Friday"><link rel="apple-touch-icon" href="/static/icon-180.png">
<link rel="icon" type="image/png" href="/static/icon-192.png">
<title>{escape(title)} - Friday</title>
<script>
try{{
 var th=localStorage.getItem('theme')||'dark';document.documentElement.dataset.theme=th;
 var lg=localStorage.getItem('lang')||'ar';document.documentElement.lang=lg;
 document.documentElement.dir=lg==='ar'?'rtl':'ltr';
 if(localStorage.getItem('side_col')==='1')document.documentElement.classList.add('side-col');
}}catch(e){{}}
</script>
<script src="/static/i18n.js?v=25"></script>
<link rel="stylesheet" href="/static/app.css?v=25">
</head><body>
<div id="navprogress"></div>
{_AMBIENT}
{notif_drawer_html}
<div class="chart-tip" id="charttip"></div>
<div class="side-tip" id="sidetip"></div>
<div class="fmodal-back" id="fconfirmback"><div class="fmodal">
 <div class="fmodal-head"><h3>{icon("alert", 18)} <span id="fconfirmtitle">تأكيد</span></h3></div>
 <p id="fconfirmmsg" style="margin-bottom:8px;color:var(--txt2)"></p>
 <div id="fconfirmdetails" class="fconfirm-details" style="display:none"></div>
 <div class="fmodal-foot">
  <button type="button" class="btn gray sm" id="fconfirmno">إلغاء</button>
  <button type="button" class="btn red sm" id="fconfirmok">نعم، متابعة</button>
 </div>
</div></div>

<div class="gsearch-back noprint" id="gsearchback">
 <div class="gsearch-modal" role="dialog" aria-modal="true" aria-label="Global Search">
  <div class="gsearch-head">
   {icon("search", 18)}
   <input id="gsearchinput" type="text" placeholder="ابحث في الفواتير، المنتجات، العملاء، الموظفين، المدفوعات..." autocomplete="off">
   <span class="gsearch-spin" id="gsearchspin" style="display:none"></span>
   <button type="button" class="msg-x" onclick="closeGlobalSearch()" aria-label="Close">×</button>
  </div>
  <div class="gsearch-filters" id="gsearchfilters">
   <div class="gsearch-cats" id="gsearchcats"></div>
   <div class="gsearch-dates">
    <input type="date" id="gsearchfrom" class="inp sm" title="من تاريخ">
    <input type="date" id="gsearchto" class="inp sm" title="إلى تاريخ">
   </div>
  </div>
  <div class="gsearch-body" id="gsearchbody"></div>
  <div class="gsearch-foot">
   <span class="mut" style="font-size:11.5px">↑↓ للتنقل · Enter للفتح · Esc للإغلاق</span>
   <a id="gsearchall" href="/search" class="btn gray sm">عرض كل النتائج</a>
  </div>
 </div>
</div>

<div class="layout">
<div class="sideback" id="sideback" onclick="toggleSide()"></div>
<nav class="side" id="side"><div class="side-head"><div class="side-brand"><div class="side-logo-full">{friday_logo(30)}</div><div class="side-logo-mini">F</div></div><button type="button" class="side-toggle" onclick="toggleCollapse()" title="Toggle sidebar" aria-label="Toggle sidebar">{icon("sidebar", 15)}</button></div><div class="side-scroll" style="flex:1">{nav}</div>
<div class="side-foot">
<div class="side-user"><span class="side-avatar" style="overflow:hidden">{uav_html}</span><span class="side-uname">{escape(udisp)}</span></div>
</div></nav>
<div class="main"><div class="topbar">
<div class="topbar-title"><button class="burger" type="button" onclick="toggleSide()" aria-label="Menu">☰</button>{back_btn}<div class="topbar-title-txt"><h2>{escape(title)}</h2></div></div>
<button type="button" class="gsearch-trigger noprint" id="gsearchbtn" onclick="openGlobalSearch()">
 {icon("search", 15)}<span class="gsearch-ph">بحث شامل... (Ctrl+K)</span><kbd class="kbd">Ctrl+K</kbd>
</button>
<div class="topbar-actions noprint">
{qa_html}
<button class="iconbtn" type="button" onclick="toggleLang()" id="langbtn">English</button>
<button class="iconbtn sq" type="button" onclick="toggleTheme()" id="themebtn" title="Theme">{icon("sun", 16)}</button>
{notif_menu_html}
{user_menu_html}
</div></div>
<div class="main-stage">{msg_html}{body}</div></div></div>
<script src="/static/app.js?v=25"></script>
<script src="/static/search.js?v=1"></script>
<script defer src="/static/codes.js?v=5"></script>
</body></html>"""

def login_page(error=""):
    import db as _db
    _, brand_tag = _db.get_brand()
    err = f'<div class="msg err">{escape(error)}</div>' if error else ""
    return f"""<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="manifest" href="/manifest.json"><meta name="theme-color" content="#050a18" id="themecolor">
<meta name="mobile-web-app-capable" content="yes"><meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="Friday"><link rel="apple-touch-icon" href="/static/icon-180.png">
<link rel="icon" type="image/png" href="/static/icon-192.png">
<title>تسجيل الدخول</title>
<script>
try{{
 var th=localStorage.getItem('theme')||'dark';document.documentElement.dataset.theme=th;
 var lg=localStorage.getItem('lang')||'ar';document.documentElement.lang=lg;
 document.documentElement.dir=lg==='ar'?'rtl':'ltr';
}}catch(e){{}}
</script><script src="/static/i18n.js?v=25"></script><link rel="stylesheet" href="/static/app.css?v=25"></head><body>
{_AMBIENT}
<div class="loginwrap">
<div class="blob b1"></div><div class="blob b2"></div><div class="blob b3"></div>
<div class="logincard beam-card"><div class="beam-ring"></div>
<div class="logintools">
<button type="button" class="iconbtn" onclick="toggleLang()">English / عربي</button>
<button type="button" class="iconbtn sq" id="themebtn" onclick="toggleTheme()" title="Theme">{icon("sun", 16)}</button>
</div>
<div class="login-logo-wrap">{friday_logo(56, brand_tag)}</div>
{err}
<div class="roles">
<button type="button" class="rolebtn" data-role="admin" onclick="pickRole('admin')">{icon("shield", 30)}مدير</button>
<button type="button" class="rolebtn" data-role="employee" onclick="pickRole('employee')">{icon("badge", 30)}موظف</button>
</div>
<form method="post" action="/login" id="loginform">
<input type="hidden" name="role" id="rolefield" value="">
<div class="field"><label>اسم المستخدم</label><input name="username" required autofocus autocomplete="username"></div>
<div class="field"><label>كلمة السر</label><div class="pw-wrap"><input name="password" type="password" required autocomplete="current-password"><button type="button" class="pw-eye" onclick="togglePw(this)" aria-label="Show password">{icon("eye", 16)}</button></div></div>
<button class="btn" id="loginbtn" style="width:100%;padding:12px">دخول</button></form></div>
</div>
<script src="/static/app.js?v=25"></script>
<script>
function pickRole(r){{
 document.getElementById('rolefield').value=r;
 document.querySelectorAll('.rolebtn').forEach(function(b){{b.classList.toggle('sel',b.dataset.role===r);}});
 var f=document.getElementById('loginform');f.classList.add('show');
 var u=f.querySelector('[name=username]');if(u)u.focus();
}}
document.getElementById('loginform').addEventListener('submit',function(){{
 var b=document.getElementById('loginbtn');
 if(b){{b.disabled=true;b.textContent=window.tr('جاري الدخول...');}}
}});
</script></body></html>"""

def table(headers, rows, empty="لا توجد بيانات بعد", attrs=""):
    if not rows:
        return f'<div class="panel emptystate">{icon("inbox", 32)}<div>{escape(empty)}</div></div>'
    h = "".join(
        f"<th>{x[1]}</th>" if (isinstance(x, tuple) and len(x) == 2 and x[0] == "__raw__") else f"<th>{escape(str(x))}</th>"
        for x in headers
    )
    body = ""
    for r in rows:
        if isinstance(r, tuple):
            cells, tr_attr = r[0], r[1]
        else:
            cells, tr_attr = r, ""
        body += f"<tr {tr_attr}>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>"
    return f'<div class="tblwrap" {attrs}><table><thead><tr>{h}</tr></thead><tbody>{body}</tbody></table></div>'

def esc(x):
    return escape(str(x if x is not None else ""))


def products_subnav(user, active="/products", con=None):
    """Expandable in-page Products & Inventory submenu placed directly below the main Navbar."""
    import db as _db
    items = [
        ("/products", "قائمة المنتجات والمخزون", "list"),
        ("/products/new", "إضافة منتج جديد", "plus"),
        ("/catalog", "كتالوج أسعار المنتجات", "coins"),
        ("/scanner", "الماسح والباركود", "scan"),
    ]
    tcnt = 0
    if user and _db.can_access_trash(user):
        if con is not None:
            try:
                tcnt = _db.trash_count(con, user)
            except Exception:
                tcnt = 0
        items.append(("/trash", "سلة المحذوفات", "trash"))
    links = []
    for href, lbl, ic in items:
        on = " on" if active == href else ""
        bdg = f'<span class="prod-subnav-badge">{tcnt}</span>' if (href == "/trash" and tcnt) else ""
        links.append(f'<a class="prod-subnav-item{on}" href="{href}">{icon(ic, 15)}<span>{escape(lbl)}</span>{bdg}</a>')
    return (
        '<div class="prod-subnav-bar noprint" id="prodSubnavBar">'
        '<div class="prod-subnav-head">'
        f'<div class="prod-subnav-title">{icon("box", 16)} <span>المنتجات والمخزون</span></div>'
        '<button type="button" class="prod-subnav-toggle" onclick="toggleProdSubnav()" aria-expanded="true" title="عرض / إخفاء قائمة المنتجات">'
        '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2.2"><polyline points="6 9 12 15 18 9"/></svg>'
        '</button></div>'
        f'<div class="prod-subnav-body"><div class="prod-subnav-links">{"".join(links)}</div></div>'
        '</div>'
    )


def del_btn(action, name, rec_type, effect="سيتم نقل السجل إلى سلة المحذوفات.", undoable="نعم — قابل للاستعادة من مركز الاسترداد", label="حذف", cls="btn red sm"):
    """Reusable consistent delete button form with trash icon and structured confirmation metadata."""
    lbl_html = f" <span>{escape(label)}</span>" if label else ""
    return (
        f'<form class="inline" method="post" action="{escape(action)}" '
        f'data-confirm="هل أنت متأكد من حذف هذا السجل؟" '
        f'data-del-name="{escape(str(name))}" '
        f'data-del-type="{escape(str(rec_type))}" '
        f'data-del-effect="{escape(str(effect))}" '
        f'data-del-undoable="{escape(str(undoable))}">'
        f'<button type="submit" class="{escape(cls)}" title="حذف">{icon("trash", 14)}{lbl_html}</button></form>'
    )


def bulk_toolbar(action, rec_type, effect="سيتم حذف السجلات المحددة.", undoable="نعم — قابل للاستعادة من مركز الاسترداد", table_id="main"):
    """Reusable bulk selection & delete toolbar paired with .bulk-chk checkboxes."""
    return (
        f'<div class="bulk-toolbar noprint" data-bulk-group="{escape(table_id)}" data-bulk-type="{escape(rec_type)}" '
        f'data-bulk-effect="{escape(effect)}" data-bulk-undoable="{escape(undoable)}" style="display:none">'
        f'<span class="bulk-info">تم تحديد <b class="bulk-cnt">0</b> عنصر</span>'
        f'<form class="inline bulk-form" method="post" action="{escape(action)}">'
        f'<div class="bulk-hidden-ids"></div>'
        f'<button type="button" class="btn red sm bulk-del-btn" title="حذف المحدد">{icon("trash", 14)} <span>حذف المحدد</span></button>'
        f'</form></div>'
    )


def party_picker(kind, parties, selected_id=None, input_id="", required=True, allow_quick_add=True, on_change="", placeholder=""):
    """Searchable Customer/Supplier dropdown backed by live DB records + optional inline quick-add."""
    is_client = (kind == "client")
    ph = placeholder or ("اختر العميل" if is_client else "اختر المورد")
    sel_id = str(selected_id) if selected_id else ""
    sel_name = ""
    sel_type = "retail"
    items = []
    for p in (parties or []):
        k = p.keys()
        ptype = p["type"] if "type" in k and p["type"] else "retail"
        pcomp = p["company"] if "company" in k and p["company"] else ""
        pphone = p["phone"] if "phone" in k and p["phone"] else ""
        item = {"id": p["id"], "name": p["name"], "phone": pphone, "type": ptype, "company": pcomp}
        items.append(item)
        if sel_id and str(p["id"]) == sel_id:
            sel_name = p["name"]
            sel_type = ptype
    items_json = escape(json.dumps(items, ensure_ascii=False))
    id_attr = f' id="{escape(input_id)}"' if input_id else ""
    trig_cls = "party-trigger" + (" has-val" if sel_name else "")
    trig_txt = escape(sel_name) if sel_name else escape(ph)
    req_attr = ' data-required="1"' if required else ""
    return (
        f'<div class="party-picker" data-kind="{escape(kind)}" data-placeholder="{escape(ph)}" '
        f'data-can-add="{"1" if allow_quick_add else "0"}" data-on-change="{escape(on_change)}" '
        f'data-items="{items_json}"{req_attr}>'
        f'<input type="hidden" name="party_id"{id_attr} class="party-val" value="{escape(sel_id)}" data-type="{escape(sel_type)}">'
        f'<button type="button" class="{trig_cls}" aria-haspopup="listbox" aria-expanded="false">'
        f'<span class="party-trigger-txt">{trig_txt}</span>'
        f'<svg class="party-chev" viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2.2"><polyline points="6 9 12 15 18 9"/></svg>'
        f'</button>'
        f'<div class="party-menu" role="listbox">'
        f'<div class="party-search-wrap"><input type="text" class="party-search" placeholder="ابحث بالاسم أو التليفون..." autocomplete="off"></div>'
        f'<div class="party-list"></div>'
        f'</div></div>'
    )
