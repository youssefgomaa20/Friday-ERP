# -*- coding: utf-8 -*-
"""CSV and ZIP data export service."""
import io, csv
import db


def handle_export(h, what, con, user=None):
    if user:
        try:
            db.log(con, user["username"], f"تصدير بيانات ({what})", what, link="/settings", module="export", category="admin", severity="medium")
            con.commit()
        except Exception:
            pass
    def send_csv(filename, headers, rows):
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(headers)
        w.writerows(rows)
        b = b"\xef\xbb\xbf" + buf.getvalue().encode("utf-8")
        h.send_response(200)
        h.send_header("Content-Type", "text/csv; charset=utf-8")
        h.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        h.send_header("Content-Length", str(len(b)))
        h.end_headers()
        h.wfile.write(b)
    if what == "products":
        rows = con.execute("SELECT * FROM products WHERE active=1").fetchall()
        send_csv("products.csv", ["المنتج", "الفئة", "الباركود", "الوحدة", "سعر الشراء", "سعر الجملة", "سعر التجزئة", "المخزون", "حد التنبيه"],
                 [[r["name"], r["category"], r["barcode"], r["unit"], r["cost"], r["price_wholesale"], r["price_retail"], r["stock"], r["min_stock"]] for r in rows])
    elif what == "clients":
        rows = con.execute("SELECT * FROM clients WHERE active=1").fetchall()
        bals = db.clients_balances_map(con)
        send_csv("clients.csv", ["الاسم", "النوع", "تليفون", "تليفون ٢", "العنوان", "المديونية", "ملاحظات"],
                 [[r["name"], "جملة" if r["type"] == "wholesale" else "تجزئة", r["phone"], r["phone2"], r["address"], bals.get(r["id"], 0.0), r["notes"]] for r in rows])
    elif what == "suppliers":
        rows = con.execute("SELECT * FROM suppliers WHERE active=1").fetchall()
        bals = db.suppliers_balances_map(con)
        send_csv("suppliers.csv", ["الاسم", "الشركة", "تليفون", "تليفون ٢", "العنوان", "مستحق له", "ملاحظات"],
                 [[r["name"], r["company"], r["phone"], r["phone2"], r["address"], bals.get(r["id"], 0.0), r["notes"]] for r in rows])
    elif what == "all":
        import zipfile
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            for label, sql in [("products", "SELECT * FROM products WHERE active=1"),
                               ("clients", "SELECT * FROM clients WHERE active=1"),
                               ("suppliers", "SELECT * FROM suppliers WHERE active=1"),
                               ("invoices", "SELECT * FROM invoices"),
                               ("invoice_items", "SELECT * FROM invoice_items"),
                               ("payments", "SELECT * FROM payments"),
                               ("expenses", "SELECT * FROM expenses WHERE COALESCE(active,1)=1"),
                               ("employees", "SELECT * FROM employees WHERE active=1"),
                               ("salary_payments", "SELECT * FROM salary_payments")]:
                rows = con.execute(sql).fetchall()
                if rows:
                    sbuf = io.StringIO()
                    w = csv.writer(sbuf)
                    w.writerow(rows[0].keys())
                    w.writerows([list(r) for r in rows])
                    z.writestr(label + ".csv", b"\xef\xbb\xbf" + sbuf.getvalue().encode("utf-8"))
        b = buf.getvalue()
        h.send_response(200)
        h.send_header("Content-Type", "application/zip")
        h.send_header("Content-Disposition", 'attachment; filename="all-data.zip"')
        h.send_header("Content-Length", str(len(b)))
        h.end_headers()
        h.wfile.write(b)
    else:
        h.redirect("/")

