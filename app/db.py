# -*- coding: utf-8 -*-
"""قاعدة البيانات: إنشاء الجداول والدوال الأساسية. كل الداتا في فولدر data"""
import os, sqlite3, hashlib, hmac, secrets, datetime, shutil, json
import config, security

BASE_DIR = config.ROOT_DIR
DATA_DIR = config.DATA_DIR
BACKUP_DIR = config.BACKUP_DIR
EXPORT_DIR = config.EXPORT_DIR
CHAT_UPLOAD_DIR = config.CHAT_UPLOAD_DIR
AVATAR_DIR = config.AVATAR_DIR
PRODUCT_IMG_DIR = config.PRODUCT_IMG_DIR
DOCS_UPLOAD_DIR = config.DOCS_UPLOAD_DIR
DB_PATH = config.DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  username TEXT UNIQUE NOT NULL,
  pass_hash TEXT NOT NULL,
  salt TEXT NOT NULL,
  role TEXT NOT NULL DEFAULT 'admin',
  perms TEXT DEFAULT '',
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS products(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  unit TEXT DEFAULT 'قطعة',
  category TEXT DEFAULT '',
  cost REAL DEFAULT 0,
  price_wholesale REAL DEFAULT 0,
  price_retail REAL DEFAULT 0,
  stock REAL DEFAULT 0,
  min_stock REAL DEFAULT 0,
  barcode TEXT DEFAULT '',
  expiry_date TEXT DEFAULT '',
  active INTEGER DEFAULT 1,
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS clients(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  phone TEXT DEFAULT '',
  phone2 TEXT DEFAULT '',
  address TEXT DEFAULT '',
  type TEXT DEFAULT 'retail',
  notes TEXT DEFAULT '',
  active INTEGER DEFAULT 1,
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS suppliers(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  phone TEXT DEFAULT '',
  phone2 TEXT DEFAULT '',
  address TEXT DEFAULT '',
  company TEXT DEFAULT '',
  notes TEXT DEFAULT '',
  active INTEGER DEFAULT 1,
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS invoices(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  kind TEXT NOT NULL,
  party_id INTEGER NOT NULL,
  date TEXT NOT NULL,
  discount REAL DEFAULT 0,
  total REAL DEFAULT 0,
  paid REAL DEFAULT 0,
  notes TEXT DEFAULT '',
  created_by TEXT DEFAULT '',
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS invoice_items(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  invoice_id INTEGER NOT NULL,
  product_id INTEGER,
  name TEXT,
  qty REAL DEFAULT 0,
  price REAL DEFAULT 0,
  cost REAL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS payments(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  direction TEXT NOT NULL,
  party_kind TEXT NOT NULL,
  party_id INTEGER NOT NULL,
  invoice_id INTEGER,
  amount REAL NOT NULL,
  date TEXT NOT NULL,
  method TEXT DEFAULT 'كاش',
  notes TEXT DEFAULT '',
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS expenses(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  date TEXT NOT NULL,
  category TEXT DEFAULT 'عام',
  amount REAL NOT NULL,
  notes TEXT DEFAULT '',
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS employees(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  phone TEXT DEFAULT '',
  role TEXT DEFAULT '',
  salary REAL DEFAULT 0,
  hired TEXT DEFAULT '',
  notes TEXT DEFAULT '',
  active INTEGER DEFAULT 1,
  user_id INTEGER
);
CREATE TABLE IF NOT EXISTS activity(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT,
  username TEXT,
  action TEXT,
  details TEXT
);
CREATE TABLE IF NOT EXISTS batches(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  product_id INTEGER NOT NULL,
  purchase_invoice_id INTEGER,
  qty_in REAL NOT NULL,
  qty_remaining REAL NOT NULL,
  cost REAL DEFAULT 0,
  expiry_date TEXT DEFAULT '',
  date TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS settings(
  key TEXT PRIMARY KEY,
  value TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS notifications(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  kind TEXT DEFAULT 'info',
  title TEXT NOT NULL,
  body TEXT DEFAULT '',
  link TEXT DEFAULT '',
  audience TEXT DEFAULT 'admin',
  is_read INTEGER DEFAULT 0,
  created_at TEXT,
  target_user_id INTEGER DEFAULT NULL,
  entity_type TEXT DEFAULT '',
  entity_id INTEGER DEFAULT NULL,
  meta TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS notification_reads(
  notification_id INTEGER NOT NULL,
  user_id INTEGER NOT NULL,
  read_at TEXT NOT NULL,
  PRIMARY KEY(notification_id, user_id)
);
CREATE TABLE IF NOT EXISTS salary_payments(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  employee_id INTEGER NOT NULL,
  amount REAL NOT NULL,
  month TEXT DEFAULT '',
  date TEXT NOT NULL,
  notes TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS invoice_audit_logs(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  invoice_id INTEGER NOT NULL,
  username TEXT NOT NULL,
  action TEXT NOT NULL,
  reason TEXT DEFAULT '',
  changes_json TEXT DEFAULT '',
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS conversations(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  kind TEXT NOT NULL DEFAULT 'direct',
  title TEXT DEFAULT '',
  created_by INTEGER NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS conversation_participants(
  conversation_id INTEGER NOT NULL,
  user_id INTEGER NOT NULL,
  role TEXT NOT NULL DEFAULT 'member',
  joined_at TEXT NOT NULL,
  last_read_message_id INTEGER DEFAULT 0,
  PRIMARY KEY(conversation_id, user_id)
);
CREATE TABLE IF NOT EXISTS messages(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  conversation_id INTEGER NOT NULL,
  sender_id INTEGER NOT NULL,
  msg_type TEXT NOT NULL DEFAULT 'text',
  body TEXT DEFAULT '',
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS message_attachments(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  message_id INTEGER NOT NULL,
  file_name TEXT NOT NULL,
  stored_name TEXT NOT NULL,
  mime_type TEXT NOT NULL,
  file_size INTEGER DEFAULT 0,
  duration_sec REAL DEFAULT 0,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS message_read_receipts(
  message_id INTEGER NOT NULL,
  user_id INTEGER NOT NULL,
  read_at TEXT NOT NULL,
  PRIMARY KEY(message_id, user_id)
);
CREATE TABLE IF NOT EXISTS debt_reminders(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  client_id INTEGER NOT NULL,
  invoice_id INTEGER DEFAULT NULL,
  amount REAL NOT NULL DEFAULT 0,
  channel TEXT NOT NULL DEFAULT 'whatsapp_manual',
  recipient TEXT DEFAULT '',
  message TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending',
  error_msg TEXT DEFAULT '',
  sent_by TEXT DEFAULT '',
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS user_presence(
  user_id INTEGER PRIMARY KEY,
  last_seen_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions(
  token TEXT PRIMARY KEY,
  user_id INTEGER NOT NULL,
  created_at TEXT NOT NULL,
  expires_at TEXT DEFAULT '',
  csrf_token TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS password_resets(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL,
  token_hash TEXT UNIQUE NOT NULL,
  expires_at TEXT NOT NULL,
  used_at TEXT DEFAULT '',
  created_by TEXT DEFAULT '',
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS message_edits(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  message_id INTEGER NOT NULL,
  old_body TEXT DEFAULT '',
  new_body TEXT DEFAULT '',
  edited_by INTEGER NOT NULL,
  edited_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS message_user_deletions(
  message_id INTEGER NOT NULL,
  user_id INTEGER NOT NULL,
  deleted_at TEXT NOT NULL,
  PRIMARY KEY(message_id, user_id)
);
CREATE TABLE IF NOT EXISTS conversation_user_state(
  conversation_id INTEGER NOT NULL,
  user_id INTEGER NOT NULL,
  pinned INTEGER DEFAULT 0,
  hidden_before_msg_id INTEGER DEFAULT 0,
  deleted_at TEXT DEFAULT '',
  PRIMARY KEY(conversation_id, user_id)
);
CREATE TABLE IF NOT EXISTS client_notes(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  client_id INTEGER NOT NULL,
  author_id INTEGER,
  author_name TEXT DEFAULT '',
  note TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS client_documents(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  client_id INTEGER NOT NULL,
  title TEXT DEFAULT '',
  file_name TEXT NOT NULL,
  stored_name TEXT NOT NULL,
  mime_type TEXT NOT NULL,
  file_size INTEGER DEFAULT 0,
  uploaded_by TEXT DEFAULT '',
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS client_followups(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  client_id INTEGER NOT NULL,
  assigned_to INTEGER,
  due_date TEXT NOT NULL,
  note TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending',
  created_by TEXT DEFAULT '',
  created_at TEXT NOT NULL,
  completed_at TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS notification_preferences(
  user_id INTEGER PRIMARY KEY,
  prefs_json TEXT DEFAULT '{}',
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS employee_requests(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  employee_id INTEGER,
  user_id INTEGER NOT NULL,
  req_type TEXT NOT NULL,
  title TEXT NOT NULL,
  details TEXT DEFAULT '',
  start_date TEXT DEFAULT '',
  end_date TEXT DEFAULT '',
  amount REAL DEFAULT 0,
  meta_json TEXT DEFAULT '{}',
  status TEXT NOT NULL DEFAULT 'pending',
  reviewer_id INTEGER DEFAULT NULL,
  reviewer_name TEXT DEFAULT '',
  review_note TEXT DEFAULT '',
  reviewed_at TEXT DEFAULT '',
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS shifts(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  start_time TEXT NOT NULL,
  end_time TEXT NOT NULL,
  work_days TEXT DEFAULT '0,1,2,3,4,6',
  grace_minutes INTEGER DEFAULT 15,
  active INTEGER DEFAULT 1,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS shift_assignments(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  employee_id INTEGER NOT NULL,
  shift_id INTEGER NOT NULL,
  effective_from TEXT NOT NULL,
  effective_to TEXT DEFAULT '',
  notes TEXT DEFAULT '',
  created_by TEXT DEFAULT '',
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS attendance_logs(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  employee_id INTEGER NOT NULL,
  user_id INTEGER,
  shift_id INTEGER,
  work_date TEXT NOT NULL,
  clock_in TEXT DEFAULT '',
  clock_out TEXT DEFAULT '',
  status TEXT DEFAULT 'present',
  late_minutes INTEGER DEFAULT 0,
  early_leave_minutes INTEGER DEFAULT 0,
  overtime_minutes INTEGER DEFAULT 0,
  work_hours REAL DEFAULT 0,
  method TEXT DEFAULT 'manual',
  notes TEXT DEFAULT '',
  modified_by TEXT DEFAULT '',
  modified_at TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS attendance_corrections(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  attendance_id INTEGER,
  employee_id INTEGER NOT NULL,
  user_id INTEGER NOT NULL,
  work_date TEXT NOT NULL,
  req_clock_in TEXT DEFAULT '',
  req_clock_out TEXT DEFAULT '',
  reason TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending',
  reviewer_id INTEGER DEFAULT NULL,
  reviewer_name TEXT DEFAULT '',
  review_note TEXT DEFAULT '',
  created_at TEXT NOT NULL,
  reviewed_at TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS tasks(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  title TEXT NOT NULL,
  description TEXT DEFAULT '',
  status TEXT NOT NULL DEFAULT 'todo',
  priority TEXT NOT NULL DEFAULT 'medium',
  progress INTEGER DEFAULT 0,
  start_date TEXT DEFAULT '',
  due_date TEXT DEFAULT '',
  assigned_to INTEGER,
  created_by INTEGER,
  team_label TEXT DEFAULT '',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  completed_at TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS task_subtasks(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  task_id INTEGER NOT NULL,
  title TEXT NOT NULL,
  done INTEGER DEFAULT 0,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS task_comments(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  task_id INTEGER NOT NULL,
  user_id INTEGER NOT NULL,
  username TEXT NOT NULL,
  body TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS task_attachments(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  task_id INTEGER NOT NULL,
  file_name TEXT NOT NULL,
  stored_name TEXT NOT NULL,
  mime_type TEXT NOT NULL,
  file_size INTEGER DEFAULT 0,
  uploaded_by TEXT DEFAULT '',
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS kpi_role_configs(
  role_key TEXT PRIMARY KEY,
  label TEXT NOT NULL,
  weights_json TEXT NOT NULL,
  metrics_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS employee_goals(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  employee_id INTEGER,
  department TEXT DEFAULT '',
  period_type TEXT NOT NULL DEFAULT 'monthly',
  period_key TEXT NOT NULL,
  kpi_key TEXT NOT NULL,
  title TEXT NOT NULL,
  target_value REAL NOT NULL DEFAULT 0,
  current_value REAL NOT NULL DEFAULT 0,
  role_key TEXT DEFAULT 'sales',
  created_by TEXT DEFAULT '',
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS kb_categories(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  description TEXT DEFAULT '',
  sort_order INTEGER DEFAULT 0,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS kb_articles(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  category_id INTEGER NOT NULL,
  title TEXT NOT NULL,
  body TEXT DEFAULT '',
  min_role TEXT DEFAULT 'all',
  pinned INTEGER DEFAULT 0,
  version INTEGER DEFAULT 1,
  requires_ack INTEGER DEFAULT 0,
  file_name TEXT DEFAULT '',
  stored_name TEXT DEFAULT '',
  mime_type TEXT DEFAULT '',
  file_size INTEGER DEFAULT 0,
  created_by TEXT DEFAULT '',
  updated_by TEXT DEFAULT '',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS kb_revisions(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  article_id INTEGER NOT NULL,
  version INTEGER NOT NULL,
  title TEXT NOT NULL,
  body TEXT DEFAULT '',
  file_name TEXT DEFAULT '',
  stored_name TEXT DEFAULT '',
  edited_by TEXT DEFAULT '',
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS kb_acks(
  article_id INTEGER NOT NULL,
  user_id INTEGER NOT NULL,
  ack_at TEXT NOT NULL,
  PRIMARY KEY(article_id, user_id)
);
CREATE TABLE IF NOT EXISTS operation_history(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER DEFAULT NULL,
  username TEXT NOT NULL DEFAULT '',
  operation_type TEXT NOT NULL,
  entity_type TEXT NOT NULL,
  entity_id INTEGER DEFAULT NULL,
  entity_label TEXT DEFAULT '',
  previous_values TEXT DEFAULT '',
  new_values TEXT DEFAULT '',
  status TEXT NOT NULL DEFAULT 'completed',
  reversal_status TEXT NOT NULL DEFAULT 'reversible',
  reversed_by TEXT DEFAULT '',
  reversed_at TEXT DEFAULT '',
  reversal_op_id INTEGER DEFAULT NULL,
  requires_approval INTEGER DEFAULT 0,
  reason TEXT DEFAULT '',
  created_at TEXT NOT NULL
);
"""

_DIRS_READY = False

def connect():
    global _DIRS_READY
    if not _DIRS_READY:
        os.makedirs(DATA_DIR, exist_ok=True)
        os.makedirs(BACKUP_DIR, exist_ok=True)
        os.makedirs(EXPORT_DIR, exist_ok=True)
        os.makedirs(CHAT_UPLOAD_DIR, exist_ok=True)
        os.makedirs(AVATAR_DIR, exist_ok=True)
        os.makedirs(DOCS_UPLOAD_DIR, exist_ok=True)
        _DIRS_READY = True
    con = sqlite3.connect(DB_PATH, timeout=15)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    con.execute("PRAGMA synchronous=NORMAL")
    con.execute("PRAGMA temp_store=MEMORY")
    con.execute("PRAGMA cache_size=-12000")
    return con

def now():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

def now_sec():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def today():
    return datetime.date.today().isoformat()

def _migrate(con):
    ucols = [r[1] for r in con.execute("PRAGMA table_info(users)").fetchall()]
    for col, ddl in [("perms", "ALTER TABLE users ADD COLUMN perms TEXT DEFAULT ''"),
                     ("avatar", "ALTER TABLE users ADD COLUMN avatar TEXT DEFAULT ''"),
                     ("display_name", "ALTER TABLE users ADD COLUMN display_name TEXT DEFAULT ''")]:
        if col not in ucols:
            con.execute(ddl)
    ecols = [r[1] for r in con.execute("PRAGMA table_info(employees)").fetchall()]
    for col, ddl in [("user_id", "ALTER TABLE employees ADD COLUMN user_id INTEGER"),
                     ("department", "ALTER TABLE employees ADD COLUMN department TEXT DEFAULT ''"),
                     ("job_role", "ALTER TABLE employees ADD COLUMN job_role TEXT DEFAULT 'sales'"),
                     ("leave_balance", "ALTER TABLE employees ADD COLUMN leave_balance REAL DEFAULT 21"),
                     ("pin_code", "ALTER TABLE employees ADD COLUMN pin_code TEXT DEFAULT ''")]:
        if col not in ecols:
            con.execute(ddl)
    cols = [r[1] for r in con.execute("PRAGMA table_info(products)").fetchall()]
    if "barcode" not in cols:
        con.execute("ALTER TABLE products ADD COLUMN barcode TEXT DEFAULT ''")
    if "expiry_date" not in cols:
        con.execute("ALTER TABLE products ADD COLUMN expiry_date TEXT DEFAULT ''")
    for col, ddl in [("unit2", "ALTER TABLE products ADD COLUMN unit2 TEXT DEFAULT ''"),
                     ("unit2_factor", "ALTER TABLE products ADD COLUMN unit2_factor REAL DEFAULT 0"),
                     ("unit2_price", "ALTER TABLE products ADD COLUMN unit2_price REAL DEFAULT 0"),
                     ("unit2_price_wholesale", "ALTER TABLE products ADD COLUMN unit2_price_wholesale REAL DEFAULT 0"),
                     ("description", "ALTER TABLE products ADD COLUMN description TEXT DEFAULT ''"),
                     ("image", "ALTER TABLE products ADD COLUMN image TEXT DEFAULT ''")]:
        if col not in cols:
            con.execute(ddl)
    con.execute("""CREATE TABLE IF NOT EXISTS product_comments(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      product_id INTEGER NOT NULL,
      user_id INTEGER DEFAULT NULL,
      username TEXT NOT NULL DEFAULT '',
      body TEXT NOT NULL,
      created_at TEXT NOT NULL,
      updated_at TEXT DEFAULT ''
    )""")
    con.execute("CREATE INDEX IF NOT EXISTS idx_prod_comments_pid ON product_comments(product_id, id DESC)")
    con.execute("""CREATE TABLE IF NOT EXISTS product_catalog(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      name TEXT NOT NULL,
      price REAL NOT NULL DEFAULT 0,
      category TEXT DEFAULT '',
      description TEXT DEFAULT '',
      created_by TEXT DEFAULT '',
      created_at TEXT NOT NULL,
      updated_at TEXT DEFAULT ''
    )""")
    con.execute("CREATE INDEX IF NOT EXISTS idx_prod_catalog_name ON product_catalog(name)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_prod_catalog_cat ON product_catalog(category)")
    icols = [r[1] for r in con.execute("PRAGMA table_info(invoices)").fetchall()]
    for col, ddl in [("status", "ALTER TABLE invoices ADD COLUMN status TEXT DEFAULT 'posted'"),
                     ("subtotal", "ALTER TABLE invoices ADD COLUMN subtotal REAL DEFAULT 0"),
                     ("tax_rate", "ALTER TABLE invoices ADD COLUMN tax_rate REAL DEFAULT 0"),
                     ("tax_amount", "ALTER TABLE invoices ADD COLUMN tax_amount REAL DEFAULT 0"),
                     ("locked", "ALTER TABLE invoices ADD COLUMN locked INTEGER DEFAULT 0"),
                     ("updated_at", "ALTER TABLE invoices ADD COLUMN updated_at TEXT DEFAULT ''"),
                     ("updated_by", "ALTER TABLE invoices ADD COLUMN updated_by TEXT DEFAULT ''"),
                     ("cancel_reason", "ALTER TABLE invoices ADD COLUMN cancel_reason TEXT DEFAULT ''"),
                     ("cancelled_by", "ALTER TABLE invoices ADD COLUMN cancelled_by TEXT DEFAULT ''"),
                     ("cancelled_at", "ALTER TABLE invoices ADD COLUMN cancelled_at TEXT DEFAULT ''")]:
        if col not in icols:
            con.execute(ddl)
    iicols = [r[1] for r in con.execute("PRAGMA table_info(invoice_items)").fetchall()]
    if "unit" not in iicols:
        con.execute("ALTER TABLE invoice_items ADD COLUMN unit TEXT DEFAULT ''")
    if "factor" not in iicols:
        con.execute("ALTER TABLE invoice_items ADD COLUMN factor REAL DEFAULT 1")
    if "expiry_date" not in iicols:
        con.execute("ALTER TABLE invoice_items ADD COLUMN expiry_date TEXT DEFAULT ''")
    ncols = [r[1] for r in con.execute("PRAGMA table_info(notifications)").fetchall()]
    for col, ddl in [("target_user_id", "ALTER TABLE notifications ADD COLUMN target_user_id INTEGER DEFAULT NULL"),
                     ("entity_type", "ALTER TABLE notifications ADD COLUMN entity_type TEXT DEFAULT ''"),
                     ("entity_id", "ALTER TABLE notifications ADD COLUMN entity_id INTEGER DEFAULT NULL"),
                     ("meta", "ALTER TABLE notifications ADD COLUMN meta TEXT DEFAULT ''"),
                     ("priority", "ALTER TABLE notifications ADD COLUMN priority TEXT DEFAULT 'normal'"),
                     ("group_key", "ALTER TABLE notifications ADD COLUMN group_key TEXT DEFAULT ''")]:
        if col not in ncols:
            con.execute(ddl)
    clcols = [r[1] for r in con.execute("PRAGMA table_info(clients)").fetchall()]
    for col, ddl in [("email", "ALTER TABLE clients ADD COLUMN email TEXT DEFAULT ''"),
                     ("tags", "ALTER TABLE clients ADD COLUMN tags TEXT DEFAULT ''"),
                     ("segment", "ALTER TABLE clients ADD COLUMN segment TEXT DEFAULT 'regular'"),
                     ("assigned_user_id", "ALTER TABLE clients ADD COLUMN assigned_user_id INTEGER DEFAULT NULL")]:
        if col not in clcols:
            con.execute(ddl)
    acols = [r[1] for r in con.execute("PRAGMA table_info(activity)").fetchall()]
    for col, ddl in [("module", "ALTER TABLE activity ADD COLUMN module TEXT DEFAULT ''"),
                     ("record_type", "ALTER TABLE activity ADD COLUMN record_type TEXT DEFAULT ''"),
                     ("record_id", "ALTER TABLE activity ADD COLUMN record_id INTEGER DEFAULT NULL"),
                     ("old_values", "ALTER TABLE activity ADD COLUMN old_values TEXT DEFAULT ''"),
                     ("new_values", "ALTER TABLE activity ADD COLUMN new_values TEXT DEFAULT ''"),
                     ("status", "ALTER TABLE activity ADD COLUMN status TEXT DEFAULT 'success'"),
                     ("employee_id", "ALTER TABLE activity ADD COLUMN employee_id INTEGER DEFAULT NULL"),
                     ("reason", "ALTER TABLE activity ADD COLUMN reason TEXT DEFAULT ''"),
                     ("ip_address", "ALTER TABLE activity ADD COLUMN ip_address TEXT DEFAULT ''"),
                     ("session_id", "ALTER TABLE activity ADD COLUMN session_id TEXT DEFAULT ''"),
                     ("user_id", "ALTER TABLE activity ADD COLUMN user_id INTEGER DEFAULT NULL")]:
        if col not in acols:
            con.execute(ddl)
    mcols = [r[1] for r in con.execute("PRAGMA table_info(messages)").fetchall()]
    for col, ddl in [("client_msg_id", "ALTER TABLE messages ADD COLUMN client_msg_id TEXT DEFAULT ''"),
                     ("edited_at", "ALTER TABLE messages ADD COLUMN edited_at TEXT DEFAULT ''"),
                     ("is_edited", "ALTER TABLE messages ADD COLUMN is_edited INTEGER DEFAULT 0"),
                     ("deleted_for_all", "ALTER TABLE messages ADD COLUMN deleted_for_all INTEGER DEFAULT 0"),
                     ("deleted_by", "ALTER TABLE messages ADD COLUMN deleted_by INTEGER DEFAULT NULL"),
                     ("deleted_at", "ALTER TABLE messages ADD COLUMN deleted_at TEXT DEFAULT ''"),
                     ("reply_to_id", "ALTER TABLE messages ADD COLUMN reply_to_id INTEGER DEFAULT NULL"),
                     ("pinned", "ALTER TABLE messages ADD COLUMN pinned INTEGER DEFAULT 0"),
                     ("pinned_by", "ALTER TABLE messages ADD COLUMN pinned_by INTEGER DEFAULT NULL"),
                     ("pinned_at", "ALTER TABLE messages ADD COLUMN pinned_at TEXT DEFAULT ''")]:
        if col not in mcols:
            con.execute(ddl)
    ccols = [r[1] for r in con.execute("PRAGMA table_info(conversations)").fetchall()]
    for col, ddl in [("is_announcement", "ALTER TABLE conversations ADD COLUMN is_announcement INTEGER DEFAULT 0"),
                     ("department", "ALTER TABLE conversations ADD COLUMN department TEXT DEFAULT ''"),
                     ("deleted_for_all", "ALTER TABLE conversations ADD COLUMN deleted_for_all INTEGER DEFAULT 0")]:
        if col not in ccols:
            con.execute(ddl)
    # Soft-delete & financial reversal columns migration
    for tbl in ("products", "clients", "suppliers", "employees"):
        tcols = [r[1] for r in con.execute(f"PRAGMA table_info({tbl})").fetchall()]
        for col, ddl in [("deleted_at", f"ALTER TABLE {tbl} ADD COLUMN deleted_at TEXT DEFAULT ''"),
                         ("deleted_by", f"ALTER TABLE {tbl} ADD COLUMN deleted_by TEXT DEFAULT ''"),
                         ("deletion_reason", f"ALTER TABLE {tbl} ADD COLUMN deletion_reason TEXT DEFAULT ''")]:
            if col not in tcols:
                con.execute(ddl)
    pcols_code = [r[1] for r in con.execute("PRAGMA table_info(products)").fetchall()]
    if "code" not in pcols_code:
        con.execute("ALTER TABLE products ADD COLUMN code TEXT DEFAULT ''")
    cat_cols = [r[1] for r in con.execute("PRAGMA table_info(product_catalog)").fetchall()]
    for col, ddl in [("active", "ALTER TABLE product_catalog ADD COLUMN active INTEGER DEFAULT 1"),
                     ("deleted_at", "ALTER TABLE product_catalog ADD COLUMN deleted_at TEXT DEFAULT ''"),
                     ("deleted_by", "ALTER TABLE product_catalog ADD COLUMN deleted_by TEXT DEFAULT ''"),
                     ("deletion_reason", "ALTER TABLE product_catalog ADD COLUMN deletion_reason TEXT DEFAULT ''")]:
        if col not in cat_cols:
            con.execute(ddl)
    for tbl in ("expenses", "tasks", "shifts", "employee_goals", "employee_requests", "kb_articles", "notifications"):
        tcols = [r[1] for r in con.execute(f"PRAGMA table_info({tbl})").fetchall()]
        for col, ddl in [("active", f"ALTER TABLE {tbl} ADD COLUMN active INTEGER DEFAULT 1"),
                         ("deleted_at", f"ALTER TABLE {tbl} ADD COLUMN deleted_at TEXT DEFAULT ''"),
                         ("deleted_by", f"ALTER TABLE {tbl} ADD COLUMN deleted_by TEXT DEFAULT ''"),
                         ("deletion_reason", f"ALTER TABLE {tbl} ADD COLUMN deletion_reason TEXT DEFAULT ''")]:
            if col not in tcols:
                con.execute(ddl)
    # Profile & monitoring extensions on users, sessions, activity
    ucols = [r[1] for r in con.execute("PRAGMA table_info(users)").fetchall()]
    for col, ddl in [("email", "ALTER TABLE users ADD COLUMN email TEXT DEFAULT ''"),
                     ("phone", "ALTER TABLE users ADD COLUMN phone TEXT DEFAULT ''"),
                     ("department", "ALTER TABLE users ADD COLUMN department TEXT DEFAULT ''"),
                     ("job_title", "ALTER TABLE users ADD COLUMN job_title TEXT DEFAULT ''"),
                     ("bio", "ALTER TABLE users ADD COLUMN bio TEXT DEFAULT ''"),
                     ("active", "ALTER TABLE users ADD COLUMN active INTEGER DEFAULT 1"),
                     ("deleted_at", "ALTER TABLE users ADD COLUMN deleted_at TEXT DEFAULT ''"),
                     ("deleted_by", "ALTER TABLE users ADD COLUMN deleted_by TEXT DEFAULT ''"),
                     ("deletion_reason", "ALTER TABLE users ADD COLUMN deletion_reason TEXT DEFAULT ''"),
                     ("last_login_at", "ALTER TABLE users ADD COLUMN last_login_at TEXT DEFAULT ''")]:
        if col not in ucols:
            con.execute(ddl)
    act_cols = [r[1] for r in con.execute("PRAGMA table_info(activity)").fetchall()]
    for col, ddl in [("category", "ALTER TABLE activity ADD COLUMN category TEXT DEFAULT ''"),
                     ("severity", "ALTER TABLE activity ADD COLUMN severity TEXT DEFAULT 'info'"),
                     ("user_agent", "ALTER TABLE activity ADD COLUMN user_agent TEXT DEFAULT ''"),
                     ("record_label", "ALTER TABLE activity ADD COLUMN record_label TEXT DEFAULT ''"),
                     ("user_role", "ALTER TABLE activity ADD COLUMN user_role TEXT DEFAULT ''")]:
        if col not in act_cols:
            con.execute(ddl)
    con.execute("""CREATE TABLE IF NOT EXISTS security_alerts(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      alert_type TEXT NOT NULL,
      severity TEXT NOT NULL DEFAULT 'medium',
      username TEXT DEFAULT '',
      user_id INTEGER DEFAULT NULL,
      title TEXT NOT NULL,
      explanation TEXT NOT NULL,
      recommended_action TEXT DEFAULT '',
      status TEXT NOT NULL DEFAULT 'open',
      reviewed_by TEXT DEFAULT '',
      reviewed_at TEXT DEFAULT '',
      review_note TEXT DEFAULT '',
      meta_json TEXT DEFAULT '{}',
      created_at TEXT NOT NULL
    )""")
    con.execute("CREATE INDEX IF NOT EXISTS idx_sec_alerts_st ON security_alerts(status, id DESC)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_activity_sev_st ON activity(severity, status, id DESC)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_activity_cat ON activity(category, id DESC)")
    pcols = [r[1] for r in con.execute("PRAGMA table_info(payments)").fetchall()]
    for col, ddl in [("is_reversal", "ALTER TABLE payments ADD COLUMN is_reversal INTEGER DEFAULT 0"),
                     ("reversed_payment_id", "ALTER TABLE payments ADD COLUMN reversed_payment_id INTEGER DEFAULT NULL"),
                     ("reversed_by", "ALTER TABLE payments ADD COLUMN reversed_by TEXT DEFAULT ''")]:
        if col not in pcols:
            con.execute(ddl)
    # Performance & Search indexes
    con.execute("CREATE INDEX IF NOT EXISTS idx_products_barcode ON products(barcode)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_products_code ON products(code)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_products_active_name ON products(active, name)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_products_category ON products(active, category)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_inv_kind_status_date ON invoices(kind, status, date)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_inv_date_kind_status ON invoices(date, kind, status)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_inv_party ON invoices(party_id, kind, status)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_inv_created_by ON invoices(created_by, date)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_items_inv ON invoice_items(invoice_id)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_items_prod ON invoice_items(product_id, invoice_id)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_pay_party ON payments(party_kind, party_id, direction)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_pay_inv ON payments(invoice_id)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_pay_date ON payments(date, direction)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_pay_rev ON payments(reversed_payment_id)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_notif_created ON notifications(id DESC)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_notif_aud_read ON notifications(audience, is_read, target_user_id)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_notif_reads_user ON notification_reads(user_id, notification_id)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_msg_conv ON messages(conversation_id, id)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_msg_conv_sender ON messages(conversation_id, sender_id, id)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_msg_client_id ON messages(conversation_id, sender_id, client_msg_id)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_msg_att_msg ON message_attachments(message_id)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_msg_rcp_msg ON message_read_receipts(message_id, user_id)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_msg_edits_msg ON message_edits(message_id, id DESC)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_conv_part_user ON conversation_participants(user_id, conversation_id)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_inv_audit ON invoice_audit_logs(invoice_id, id DESC)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_activity_user ON activity(username, id DESC)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_activity_mod ON activity(module, id DESC)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_activity_rec ON activity(record_type, record_id)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_activity_ts ON activity(ts)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_clients_active_name ON clients(active, name)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_clients_phone ON clients(active, phone)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_suppliers_active_name ON suppliers(active, name)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_suppliers_phone ON suppliers(active, phone)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_emp_active_name ON employees(active, name)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_emp_phone ON employees(active, phone)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_expenses_active_date ON expenses(active, date DESC)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_tasks_active_st ON tasks(active, status, due_date)")
    con.execute("""CREATE TABLE IF NOT EXISTS operation_history(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      user_id INTEGER DEFAULT NULL,
      username TEXT NOT NULL DEFAULT '',
      operation_type TEXT NOT NULL,
      entity_type TEXT NOT NULL,
      entity_id INTEGER DEFAULT NULL,
      entity_label TEXT DEFAULT '',
      previous_values TEXT DEFAULT '',
      new_values TEXT DEFAULT '',
      status TEXT NOT NULL DEFAULT 'completed',
      reversal_status TEXT NOT NULL DEFAULT 'reversible',
      reversed_by TEXT DEFAULT '',
      reversed_at TEXT DEFAULT '',
      reversal_op_id INTEGER DEFAULT NULL,
      requires_approval INTEGER DEFAULT 0,
      reason TEXT DEFAULT '',
      created_at TEXT NOT NULL
    )""")
    con.execute("CREATE INDEX IF NOT EXISTS idx_op_hist_ent ON operation_history(entity_type, entity_id, id DESC)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_op_hist_user ON operation_history(username, id DESC)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_op_hist_rev ON operation_history(reversal_status, id DESC)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_op_hist_dt ON operation_history(created_at DESC)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_debt_rem ON debt_reminders(client_id, id DESC)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_batches_prod_rem ON batches(product_id, qty_remaining, expiry_date)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_client_notes_cid ON client_notes(client_id, id DESC)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_client_docs_cid ON client_documents(client_id, id DESC)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_client_fup_cid ON client_followups(client_id, due_date)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_emp_req_uid ON employee_requests(user_id, id DESC)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_emp_req_st ON employee_requests(status, id DESC)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_att_emp_date ON attendance_logs(employee_id, work_date DESC)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_tasks_st_due ON tasks(status, due_date)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_tasks_ass ON tasks(assigned_to, status)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_goals_emp ON employee_goals(employee_id, period_key)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_kb_art_cat ON kb_articles(category_id, pinned DESC, id DESC)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_pw_reset_hash ON password_resets(token_hash)")
    # Session security columns migration
    scols = [r[1] for r in con.execute("PRAGMA table_info(sessions)").fetchall()]
    for col, ddl in [("expires_at", "ALTER TABLE sessions ADD COLUMN expires_at TEXT DEFAULT ''"),
                     ("csrf_token", "ALTER TABLE sessions ADD COLUMN csrf_token TEXT DEFAULT ''"),
                     ("ip_address", "ALTER TABLE sessions ADD COLUMN ip_address TEXT DEFAULT ''"),
                     ("user_agent", "ALTER TABLE sessions ADD COLUMN user_agent TEXT DEFAULT ''"),
                     ("last_active_at", "ALTER TABLE sessions ADD COLUMN last_active_at TEXT DEFAULT ''")]:
        if col not in scols:
            con.execute(ddl)
    # Migrate plaintext sensitive settings (smtp_pass, app_secret) to Fernet encrypted format
    for skey in ("smtp_pass", "app_secret"):
        srow = con.execute("SELECT value FROM settings WHERE key=?", (skey,)).fetchone()
        if srow and srow["value"] and not str(srow["value"]).startswith("enc:v1:"):
            con.execute("UPDATE settings SET value=? WHERE key=?", (security.encrypt_secret(srow["value"]), skey))

def _seed_defaults(con):
    defaults_kpi = [
        ("sales", "مندوب / مسؤول مبيعات",
         json.dumps({"sales": 35, "collections": 25, "tasks": 20, "attendance": 20}, ensure_ascii=False),
         json.dumps(["sales_total", "invoices_count", "collected_total", "clients_handled", "task_rate", "attendance_rate"], ensure_ascii=False)),
        ("warehouse", "أمين مخزن / تشغيل",
         json.dumps({"tasks": 50, "attendance": 35, "invoices": 15}, ensure_ascii=False),
         json.dumps(["task_rate", "attendance_rate", "invoices_count"], ensure_ascii=False)),
        ("cashier", "كاشير / POS",
         json.dumps({"sales": 35, "collections": 30, "attendance": 25, "tasks": 10}, ensure_ascii=False),
         json.dumps(["sales_total", "invoices_count", "collected_total", "attendance_rate"], ensure_ascii=False)),
        ("admin_staff", "إداري / دعم",
         json.dumps({"tasks": 55, "attendance": 45}, ensure_ascii=False),
         json.dumps(["task_rate", "attendance_rate"], ensure_ascii=False)),
    ]
    for rk, lbl, wj, mj in defaults_kpi:
        con.execute("INSERT OR IGNORE INTO kpi_role_configs(role_key,label,weights_json,metrics_json) VALUES(?,?,?,?)", (rk, lbl, wj, mj))
    if get_setting(con, "system_reset_done", "") == "1":
        return
    if not con.execute("SELECT id FROM shifts LIMIT 1").fetchone():
        con.execute("INSERT INTO shifts(name,start_time,end_time,work_days,grace_minutes,active,created_at) VALUES('الوردية الصباحية','09:00','17:00','0,1,2,3,4,6',15,1,?)", (now_sec(),))
    if not con.execute("SELECT id FROM kb_categories LIMIT 1").fetchone():
        con.execute("INSERT INTO kb_categories(name,description,sort_order,created_at) VALUES('السياسات واللوائح','سياسات العمل والحضور والإجازات',1,?)", (now_sec(),))
        con.execute("INSERT INTO kb_categories(name,description,sort_order,created_at) VALUES('إجراءات التشغيل','دليل المبيعات والفواتير والمخزون',2,?)", (now_sec(),))

def init_db():
    con = connect()
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript(SCHEMA)
    _migrate(con)
    _seed_defaults(con)
    if not con.execute("SELECT id FROM users LIMIT 1").fetchone():
        init_pw = config.INITIAL_ADMIN_PASS
        if init_pw and not security.validate_password_strength(init_pw):
            create_user(con, "admin", init_pw, "admin")
            con.execute("INSERT OR REPLACE INTO settings(key,value) VALUES('pw_changed_admin','1')")
    con.execute("INSERT OR IGNORE INTO settings(key,value) VALUES('company_name','Friday')")
    con.execute("INSERT OR IGNORE INTO settings(key,value) VALUES('company_tag','فراي داي - تجارة جملة وتجزئة')")
    if not con.execute("SELECT value FROM settings WHERE key='app_secret'").fetchone():
        con.execute("INSERT OR REPLACE INTO settings(key,value) VALUES('app_secret',?)",
                    (security.encrypt_secret(secrets.token_hex(32)),))
    if get_setting(con, "system_reset_done", "") != "1" and not con.execute("SELECT id FROM clients LIMIT 1").fetchone():
        con.execute("INSERT INTO clients(name,type,notes,created_at) VALUES('عميل نقدي','retail','عميل كاش افتراضي للبيع السريع',?)", (now(),))
    con.commit()
    con.close()

# ---------- Real-time Event Bus (thread-safe for SSE) ----------
import threading, time as _time
from collections import deque
_EVT_COND = threading.Condition()
_EVT_SEQ = 0
_EVT_LOG = deque(maxlen=200)

def push_event(event_type="update", conv_id=None, message_id=None):
    global _EVT_SEQ
    with _EVT_COND:
        _EVT_SEQ += 1
        _EVT_LOG.append({
            "seq": _EVT_SEQ,
            "type": event_type,
            "conv_id": conv_id,
            "message_id": message_id,
        })
        _EVT_COND.notify_all()

def current_event_seq():
    with _EVT_COND:
        return _EVT_SEQ

def events_since(last_seq):
    with _EVT_COND:
        return [e for e in _EVT_LOG if e["seq"] > last_seq], _EVT_SEQ

def wait_event(last_seq, timeout=20.0):
    with _EVT_COND:
        if _EVT_SEQ != last_seq:
            return _EVT_SEQ
        _EVT_COND.wait(timeout=timeout)
        return _EVT_SEQ

# ---------- Request Context & Activity / Notifications ----------
_REQ_CTX = threading.local()

def set_req_context(ip_address="", session_id="", user_id=None, user_agent=""):
    _REQ_CTX.ip = ip_address or ""
    _REQ_CTX.sid = session_id or ""
    _REQ_CTX.uid = user_id
    _REQ_CTX.ua = (user_agent or "")[:240]

def get_req_context():
    return {
        "ip": getattr(_REQ_CTX, "ip", ""),
        "sid": getattr(_REQ_CTX, "sid", ""),
        "uid": getattr(_REQ_CTX, "uid", None),
        "ua": getattr(_REQ_CTX, "ua", ""),
    }

def log(con, username, action, details="", link="", kind="activity", entity_type="", entity_id=None, meta=None,
        module="", record_type="", record_id=None, old_values=None, new_values=None, status="success",
        reason="", ip_address="", session_id="", category="", severity="", record_label="", user_agent=""):
    from services import audit_service as _asvc
    row = con.execute("SELECT id, role FROM users WHERE username=?", (username,)).fetchone()
    emp = con.execute("SELECT id FROM employees WHERE user_id=? AND active=1 ORDER BY id DESC LIMIT 1", (row["id"],)).fetchone() if row else None
    emp_id = emp["id"] if emp else None
    ctx = get_req_context()
    uid_val = row["id"] if row else ctx["uid"]
    urole_val = row["role"] if row else ""
    ip_val = ip_address or ctx["ip"]
    sid_val = (session_id or ctx["sid"])[:16] if (session_id or ctx["sid"]) else ""
    ua_val = (user_agent or ctx["ua"] or "")[:240]
    rt = record_type or entity_type or ""
    rid = record_id if record_id is not None else entity_id
    ov_clean = _asvc.redact_data(old_values) if isinstance(old_values, (dict, list)) else old_values
    nv_clean = _asvc.redact_data(new_values) if isinstance(new_values, (dict, list)) else new_values
    ov = json.dumps(ov_clean, ensure_ascii=False) if isinstance(ov_clean, (dict, list)) else (ov_clean or "")
    nv = json.dumps(nv_clean, ensure_ascii=False) if isinstance(nv_clean, (dict, list)) else (nv_clean or "")
    mod_val = module or ""
    st_val = status or "success"
    cat_val = category or _asvc.infer_category(mod_val, action)
    sev_val = severity or _asvc.infer_severity(mod_val, action, st_val)
    rlbl_val = record_label or (f"{rt} #{rid}" if rt and rid else (details[:80] if details else ""))
    cur_a = con.execute(
        """INSERT INTO activity(ts,username,action,details,module,record_type,record_id,old_values,new_values,status,employee_id,reason,ip_address,session_id,user_id,category,severity,user_agent,record_label,user_role)
           VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (now_sec(), username, action, details, mod_val, rt, rid, ov, nv, st_val, emp_id, reason or "", ip_val, sid_val, uid_val, cat_val, sev_val, ua_val, rlbl_val, urole_val))
    aid = cur_a.lastrowid
    try:
        _asvc.evaluate_security_alerts(
            con, username=username, user_id=uid_val, action=action,
            module=mod_val, status=st_val, ip_address=ip_val,
        )
    except Exception:
        pass
    if row and row["role"] != "admin":
        nlink = link or f"/activity/{aid}"
        nmeta = dict(meta) if isinstance(meta, dict) else {}
        nmeta["activity_id"] = aid
        nmeta["username"] = username
        notify(con, kind, f"{username}: {action}", details, nlink, "admin",
               entity_type=rt or "activity", entity_id=rid or aid, meta=nmeta)
    return aid

def notif_prefs_get(con, user_id):
    row = con.execute("SELECT prefs_json FROM notification_preferences WHERE user_id=?", (user_id,)).fetchone()
    if not row or not row["prefs_json"]:
        return {}
    try:
        d = json.loads(row["prefs_json"])
        return d if isinstance(d, dict) else {}
    except ValueError:
        return {}

def notif_prefs_set(con, user_id, prefs):
    con.execute(
        "INSERT INTO notification_preferences(user_id,prefs_json,updated_at) VALUES(?,?,?) "
        "ON CONFLICT(user_id) DO UPDATE SET prefs_json=excluded.prefs_json, updated_at=excluded.updated_at",
        (user_id, json.dumps(prefs or {}, ensure_ascii=False), now_sec()))

def notify(con, kind, title, body="", link="", audience="admin", target_user_id=None, entity_type="", entity_id=None, meta=None,
           priority="normal", group_key=""):
    if target_user_id:
        prefs = notif_prefs_get(con, target_user_id)
        if prefs.get("mute_" + str(kind)):
            return None
    gk = group_key or f"{kind}:{entity_type}:{entity_id or 0}"
    dup = con.execute(
        "SELECT id FROM notifications WHERE is_read=0 AND COALESCE(active,1)=1 AND title=? AND body=? AND COALESCE(target_user_id,0)=?",
        (title, body, target_user_id or 0)).fetchone()
    if dup:
        return dup["id"]
    meta_s = json.dumps(meta, ensure_ascii=False) if isinstance(meta, (dict, list)) else (meta or "")
    cur = con.execute(
        """INSERT INTO notifications(kind,title,body,link,audience,is_read,created_at,target_user_id,entity_type,entity_id,meta,priority,group_key)
           VALUES(?,?,?,?,?,0,?,?,?,?,?,?,?)""",
        (kind, title, body, link, audience, now(), target_user_id, entity_type, entity_id, meta_s, priority or "normal", gk))
    push_event("notif", conv_id=entity_id if entity_type == "chat" else None)
    return cur.lastrowid

def notif_where(user):
    uid = user.get("id") or 0
    if user.get("role") == "admin":
        return (" AND COALESCE(active,1)=1 AND (target_user_id IS NULL OR target_user_id=?)", (uid,))
    return (" AND COALESCE(active,1)=1 AND ((audience='all' AND target_user_id IS NULL) OR target_user_id=?)", (uid,))

def notif_count(con, user):
    w, p = notif_where(user)
    uid = user.get("id") or 0
    sql = (f"SELECT COUNT(*) c FROM notifications n "
           f"WHERE (CASE WHEN n.audience='all' AND n.target_user_id IS NULL "
           f"THEN NOT EXISTS(SELECT 1 FROM notification_reads nr WHERE nr.notification_id=n.id AND nr.user_id=?) "
           f"ELSE n.is_read=0 END){w}")
    return con.execute(sql, (uid, *p)).fetchone()["c"]

def notif_list(con, user, limit=40, kind="", status="all", priority="all", dfrom="", dto=""):
    w, p = notif_where(user)
    uid = user.get("id") or 0
    extra = ""
    ep = []
    if kind and kind != "all":
        extra += " AND n.kind=?"
        ep.append(kind)
    if priority and priority != "all":
        extra += " AND COALESCE(n.priority,'normal')=?"
        ep.append(priority)
    if dfrom:
        extra += " AND substr(n.created_at,1,10)>=?"
        ep.append(dfrom)
    if dto:
        extra += " AND substr(n.created_at,1,10)<=?"
        ep.append(dto)
    read_expr = ("CASE WHEN n.audience='all' AND n.target_user_id IS NULL "
                 "THEN EXISTS(SELECT 1 FROM notification_reads nr WHERE nr.notification_id=n.id AND nr.user_id=?) "
                 "ELSE n.is_read END")
    if status == "unread":
        extra += f" AND ({read_expr})=0"
        ep.append(uid)
    elif status == "read":
        extra += f" AND ({read_expr})=1"
        ep.append(uid)
    sql = (f"SELECT n.*, ({read_expr}) AS user_read "
           f"FROM notifications n WHERE 1=1{w}{extra} ORDER BY n.id DESC LIMIT ?")
    return con.execute(sql, (uid, *p, *ep, limit)).fetchall()

def notif_delete(con, user, nid):
    n = notif_get(con, user, nid)
    if not n:
        return False
    if not (can(user, "notifications_manage") or n["target_user_id"] == user.get("id")):
        return False
    con.execute(
        "UPDATE notifications SET active=0, deleted_at=?, deleted_by=?, deletion_reason='حذف إشعار' WHERE id=?",
        (now_sec(), (user or {}).get("username") or "", nid),
    )
    push_event("notif")
    return True

def notif_bulk_delete(con, user, ids):
    deleted = 0
    denied = 0
    ts = now_sec()
    uname = (user or {}).get("username") or ""
    can_m = can(user, "notifications_manage")
    uid = user.get("id")
    for raw_id in (ids or []):
        try:
            nid = int(raw_id)
        except (TypeError, ValueError):
            continue
        n = notif_get(con, user, nid)
        if not n:
            denied += 1
            continue
        if not (can_m or n["target_user_id"] == uid):
            denied += 1
            continue
        con.execute(
            "UPDATE notifications SET active=0, deleted_at=?, deleted_by=?, deletion_reason='حذف جماعي للإشعارات' WHERE id=?",
            (ts, uname, nid),
        )
        deleted += 1
    if deleted:
        push_event("notif")
    return deleted, denied

def notif_clear_all(con, user):
    w, p = notif_where(user)
    uid = user.get("id") or 0
    rows = con.execute(f"SELECT id, target_user_id FROM notifications n WHERE 1=1{w}", p).fetchall()
    deleted = 0
    denied = 0
    ts = now_sec()
    uname = (user or {}).get("username") or ""
    can_m = can(user, "notifications_manage")
    for r in rows:
        if can_m or r["target_user_id"] == uid:
            con.execute(
                "UPDATE notifications SET active=0, deleted_at=?, deleted_by=?, deletion_reason='تفريغ الإشعارات' WHERE id=?",
                (ts, uname, r["id"]),
            )
            deleted += 1
        else:
            denied += 1
    if deleted:
        push_event("notif")
    return deleted, denied

def trash_allowed_types(user):
    """Return None (all trash entity types) for recovery/admin, or the set of types permitted by user's module permissions."""
    if not user:
        return set()
    if can(user, "recovery"):
        return None
    allowed = {"notification"}
    if can(user, "products"):
        allowed.update(("product", "catalog"))
    if can(user, "clients"):
        allowed.add("client")
    if can(user, "suppliers"):
        allowed.add("supplier")
    if can(user, "employees"):
        allowed.add("employee")
    if can(user, "users"):
        allowed.add("user")
    if can(user, "expenses"):
        allowed.add("expense")
    if can(user, "tasks_manage"):
        allowed.add("task")
    if can(user, "hr_approvals"):
        allowed.update(("shift", "goal", "request"))
    if can(user, "kb_manage"):
        allowed.add("kb")
    return allowed


def can_access_trash(user):
    """Return True if user has full recovery permission or permission to manage at least one soft-deletable module."""
    if not user:
        return False
    return can(user, "recovery") or bool(trash_allowed_types(user))


def trash_count(con, user=None):
    """Count soft-deleted records currently in Trash Bin visible to user (or all when user is None)."""
    allowed = trash_allowed_types(user) if user else None
    type_sqls = [
        ("product", "SELECT COUNT(*) FROM products WHERE active=0", ()),
        ("catalog", "SELECT COUNT(*) FROM product_catalog WHERE COALESCE(active,1)=0", ()),
        ("client", "SELECT COUNT(*) FROM clients WHERE active=0", ()),
        ("supplier", "SELECT COUNT(*) FROM suppliers WHERE active=0", ()),
        ("employee", "SELECT COUNT(*) FROM employees WHERE active=0", ()),
        ("user", "SELECT COUNT(*) FROM users WHERE COALESCE(active,1)=0", ()),
        ("expense", "SELECT COUNT(*) FROM expenses WHERE COALESCE(active,1)=0", ()),
        ("task", "SELECT COUNT(*) FROM tasks WHERE COALESCE(active,1)=0", ()),
        ("shift", "SELECT COUNT(*) FROM shifts WHERE COALESCE(active,1)=0", ()),
        ("goal", "SELECT COUNT(*) FROM employee_goals WHERE COALESCE(active,1)=0", ()),
        ("request", "SELECT COUNT(*) FROM employee_requests WHERE COALESCE(active,1)=0", ()),
        ("kb", "SELECT COUNT(*) FROM kb_articles WHERE COALESCE(active,1)=0", ()),
    ]
    if user and not can(user, "recovery") and not can(user, "notifications_manage"):
        type_sqls.append(("notification", "SELECT COUNT(*) FROM notifications WHERE COALESCE(active,1)=0 AND target_user_id=?", (user.get("id") or 0,)))
    else:
        type_sqls.append(("notification", "SELECT COUNT(*) FROM notifications WHERE COALESCE(active,1)=0", ()))
    total = 0
    for etype, sql, params in type_sqls:
        if allowed is not None and etype not in allowed:
            continue
        try:
            total += int(con.execute(sql, params).fetchone()[0] or 0)
        except sqlite3.OperationalError:
            pass
    return total

def notif_get(con, user, nid):
    w, p = notif_where(user)
    uid = user.get("id") or 0
    read_expr = ("CASE WHEN n.audience='all' AND n.target_user_id IS NULL "
                 "THEN EXISTS(SELECT 1 FROM notification_reads nr WHERE nr.notification_id=n.id AND nr.user_id=?) "
                 "ELSE n.is_read END")
    sql = f"SELECT n.*, ({read_expr}) AS user_read FROM notifications n WHERE n.id=?{w}"
    return con.execute(sql, (uid, nid, *p)).fetchone()

def notif_set_read(con, user, nid, is_read=True):
    n = notif_get(con, user, nid)
    if not n:
        return False
    uid = user.get("id") or 0
    if n["audience"] == "all" and not n["target_user_id"]:
        if is_read:
            con.execute("INSERT OR IGNORE INTO notification_reads(notification_id,user_id,read_at) VALUES(?,?,?)", (nid, uid, now()))
        else:
            con.execute("DELETE FROM notification_reads WHERE notification_id=? AND user_id=?", (nid, uid))
    else:
        con.execute("UPDATE notifications SET is_read=? WHERE id=?", (1 if is_read else 0, nid))
    push_event()
    return True

def notif_read_all(con, user):
    w, p = notif_where(user)
    uid = user.get("id") or 0
    rows = con.execute(f"SELECT id, audience, target_user_id FROM notifications WHERE 1=1{w}", p).fetchall()
    ts = now()
    for r in rows:
        if r["audience"] == "all" and not r["target_user_id"]:
            con.execute("INSERT OR IGNORE INTO notification_reads(notification_id,user_id,read_at) VALUES(?,?,?)", (r["id"], uid, ts))
        else:
            con.execute("UPDATE notifications SET is_read=1 WHERE id=?", (r["id"],))
    push_event()

def daily_backup_if_needed():
    marker = os.path.join(DATA_DIR, "last_backup.txt")
    t = today()
    try:
        with open(marker) as f:
            if f.read().strip() == t:
                return
    except OSError:
        pass
    backup_db()
    with open(marker, "w") as f:
        f.write(t)

def hash_pw(pw, salt=""):
    return security.hash_password(pw)

PERMS = [
    ("products", "المنتجات"),
    ("clients", "العملاء"),
    ("clients_manage", "تعديل وحذف العملاء ومتابعة ملف 360"),
    ("suppliers", "الموردون"),
    ("pos", "بيع سريع POS"),
    ("invoices", "الفواتير (عرض وإنشاء)"),
    ("invoice_manage", "تعديل / إلغاء / مرتجع / حذف الفواتير"),
    ("invoice_price_edit", "تعديل أسعار الأصناف في الفواتير"),
    ("payments", "التحصيلات والمدفوعات"),
    ("expenses", "المصروفات"),
    ("employees", "الموظفون والمرتبات"),
    ("hr_approvals", "اعتماد طلبات الموظفين والحضور"),
    ("shifts_manage", "إدارة الورديات والجداول"),
    ("tasks_manage", "إدارة وتوزيع المهام"),
    ("goals_manage", "إدارة الأهداف ومؤشرات الأداء"),
    ("kb_manage", "إدارة قاعدة المعرفة"),
    ("reports", "التقارير"),
    ("analytics", "تحليل البيانات"),
    ("ai_search", "البحث الذكي في بيانات النظام"),
    ("chat_groups", "إنشاء مجموعات المحادثة"),
    ("chat_moderate", "إدارة وحذف رسائل ومحادثات الفريق"),
    ("chat_announce", "إرسال تعميمات عامة للفريق"),
    ("notifications_manage", "إدارة وحذف الإشعارات"),
    ("users", "إدارة المستخدمين"),
    ("activity", "سجل الحركات"),
    ("recovery", "مركز التراجع والاسترداد"),
    ("settings", "الإعدادات والنسخ الاحتياطي"),
]
DEFAULT_EMP_PERMS = ["products", "clients", "suppliers", "pos", "invoices", "payments"]

def can(user, perm):
    if not user:
        return False
    if user.get("role") == "admin":
        return True
    return perm in (user.get("perms") or [])

def create_user(con, username, password, role="admin", perms=None, display_name=""):
    con.execute("INSERT INTO users(username,pass_hash,salt,role,perms,display_name,created_at) VALUES(?,?,?,?,?,?,?)",
                (username, hash_pw(password), "", role, json.dumps(perms or [], ensure_ascii=False), display_name or "", now()))

def _row_to_user_dict(con, row, csrf_token=""):
    if not row:
        return None
    er = con.execute("SELECT id, name, role, department, phone FROM employees WHERE user_id=? AND active=1 ORDER BY id DESC LIMIT 1", (row["id"],)).fetchone()
    emp_id = er["id"] if er else None
    try:
        perms = json.loads(row["perms"]) if row["perms"] else None
    except ValueError:
        perms = None
    if perms is None:
        perms = [] if row["role"] == "admin" else list(DEFAULT_EMP_PERMS)
    keys = row.keys()
    disp = (row["display_name"] if "display_name" in keys else "") or (er["name"] if er else "") or row["username"]
    av = (row["avatar"] if "avatar" in keys else "") or ""
    email_v = (row["email"] if "email" in keys else "") or ""
    phone_v = (row["phone"] if "phone" in keys else "") or (er["phone"] if er else "") or ""
    dept_v = (row["department"] if "department" in keys else "") or (er["department"] if er else "") or ""
    job_v = (row["job_title"] if "job_title" in keys else "") or (er["role"] if er else "") or ""
    is_act = 1 if ("active" not in keys or row["active"] is None or row["active"]) else 0
    d = {"id": row["id"], "username": row["username"], "display_name": disp,
         "avatar": av, "role": row["role"], "perms": perms, "employee_id": emp_id,
         "email": email_v, "phone": phone_v, "department": dept_v, "job_title": job_v,
         "active": is_act, "created_at": row["created_at"] or "",
         "last_login_at": (row["last_login_at"] if "last_login_at" in keys else "") or ""}
    if csrf_token:
        d["csrf_token"] = csrf_token
    return d

def needs_initial_setup(con):
    return con.execute("SELECT COUNT(*) c FROM users").fetchone()["c"] == 0

def check_login(username, password):
    con = connect()
    try:
        row = con.execute("SELECT * FROM users WHERE username=? AND COALESCE(active,1)=1", (username,)).fetchone()
        if not row:
            # Dummy verification work to equalize timing when username does not exist
            security.legacy_pbkdf2_hash(password or "", "dummy-salt")
            return None
        ok, needs_upgrade = security.verify_password(row["pass_hash"], row["salt"], password)
        if ok:
            if needs_upgrade:
                con.execute("UPDATE users SET pass_hash=?, salt='' WHERE id=?", (hash_pw(password), row["id"]))
                con.commit()
            return _row_to_user_dict(con, row)
        return None
    finally:
        con.close()

def save_session(token, user_id, ttl_seconds=None, ip_address="", user_agent=""):
    ttl = int(ttl_seconds or config.SESSION_TTL_SECONDS)
    exp = (datetime.datetime.now() + datetime.timedelta(seconds=ttl)).strftime("%Y-%m-%d %H:%M:%S")
    csrf_tok = secrets.token_urlsafe(32)
    ts = now_sec()
    con = connect()
    try:
        con.execute("DELETE FROM sessions WHERE expires_at!='' AND expires_at<?", (ts,))
        con.execute(
            "INSERT OR REPLACE INTO sessions(token,user_id,created_at,expires_at,csrf_token,ip_address,user_agent,last_active_at) VALUES(?,?,?,?,?,?,?,?)",
            (token, user_id, ts, exp, csrf_tok, ip_address or "", (user_agent or "")[:240], ts),
        )
        con.commit()
    finally:
        con.close()
    return csrf_tok

def load_session(token):
    if not token:
        return None
    con = connect()
    try:
        row = con.execute("""
            SELECT u.*, s.expires_at, s.csrf_token FROM sessions s
            JOIN users u ON u.id=s.user_id
            WHERE s.token=? AND COALESCE(u.active,1)=1
        """, (token,)).fetchone()
        if not row:
            return None
        exp = row["expires_at"] if "expires_at" in row.keys() else ""
        if exp and exp < now_sec():
            con.execute("DELETE FROM sessions WHERE token=?", (token,))
            con.commit()
            return None
        csrf_tok = (row["csrf_token"] if "csrf_token" in row.keys() else "") or ""
        if not csrf_tok:
            csrf_tok = secrets.token_urlsafe(32)
            con.execute("UPDATE sessions SET csrf_token=? WHERE token=?", (csrf_tok, token))
            con.commit()
        return _row_to_user_dict(con, row, csrf_token=csrf_tok)
    finally:
        con.close()

def delete_session(token):
    if not token:
        return
    con = connect()
    try:
        con.execute("DELETE FROM sessions WHERE token=?", (token,))
        con.commit()
    finally:
        con.close()

def delete_user_sessions(con, user_id, keep_token=""):
    if keep_token:
        con.execute("DELETE FROM sessions WHERE user_id=? AND token!=?", (user_id, keep_token))
    else:
        con.execute("DELETE FROM sessions WHERE user_id=?", (user_id,))

def create_password_reset(con, user_id, created_by="", ttl_minutes=30):
    raw_tok = secrets.token_urlsafe(32)
    tok_hash = hashlib.sha256(raw_tok.encode("utf-8")).hexdigest()
    exp = (datetime.datetime.now() + datetime.timedelta(minutes=ttl_minutes)).strftime("%Y-%m-%d %H:%M:%S")
    con.execute("UPDATE password_resets SET used_at=? WHERE user_id=? AND used_at=''", (now_sec(), user_id))
    con.execute("INSERT INTO password_resets(user_id,token_hash,expires_at,used_at,created_by,created_at) VALUES(?,?,?,'',?,?)",
                (user_id, tok_hash, exp, created_by or "", now_sec()))
    return raw_tok

def verify_password_reset(con, raw_token):
    if not raw_token:
        return None
    tok_hash = hashlib.sha256(raw_token.strip().encode("utf-8")).hexdigest()
    row = con.execute("""
        SELECT pr.*, u.username FROM password_resets pr JOIN users u ON u.id=pr.user_id
        WHERE pr.token_hash=? AND pr.used_at=''
    """, (tok_hash,)).fetchone()
    if not row or row["expires_at"] < now_sec():
        return None
    return row

def consume_password_reset(con, raw_token, new_password):
    row = verify_password_reset(con, raw_token)
    if not row:
        return None
    err = security.validate_password_strength(new_password)
    if err:
        raise ValueError(err)
    ts = now_sec()
    con.execute("UPDATE password_resets SET used_at=? WHERE id=?", (ts, row["id"]))
    con.execute("UPDATE users SET pass_hash=?, salt='' WHERE id=?", (hash_pw(new_password), row["user_id"]))
    set_setting(con, "pw_changed_" + row["username"], "1")
    delete_user_sessions(con, row["user_id"])
    return row

def money(x):
    try:
        v = float(x or 0)
    except (TypeError, ValueError):
        v = 0.0
    s = f"{v:,.2f}".rstrip("0").rstrip(".")
    return s if s else "0"

def num(x):
    try:
        v = float(x or 0)
    except (TypeError, ValueError):
        v = 0.0
    return int(v) if v == int(v) else v

def cur(x):
    """رقم + عملة"""
    return money(x) + " ج.م"

def client_balance(con, cid):
    t = con.execute("SELECT COALESCE(SUM(total),0) s FROM invoices WHERE kind='sale' AND party_id=? AND status NOT IN ('returned','cancelled')", (cid,)).fetchone()["s"]
    p = con.execute("SELECT COALESCE(SUM(amount),0) s FROM payments WHERE direction='collect' AND party_kind='client' AND party_id=?", (cid,)).fetchone()["s"]
    return t - p

def clients_balances_map(con):
    """حساب أرصدة جميع العملاء في استعلام واحد لتجنب مشكلة N+1"""
    invs = {r["party_id"]: r["s"] for r in con.execute(
        "SELECT party_id, COALESCE(SUM(total),0) s FROM invoices WHERE kind='sale' AND status NOT IN ('returned','cancelled') GROUP BY party_id").fetchall()}
    pays = {r["party_id"]: r["s"] for r in con.execute(
        "SELECT party_id, COALESCE(SUM(amount),0) s FROM payments WHERE direction='collect' AND party_kind='client' GROUP BY party_id").fetchall()}
    out = {}
    for cid in set(invs) | set(pays):
        out[cid] = (invs.get(cid, 0.0) or 0.0) - (pays.get(cid, 0.0) or 0.0)
    return out

def suppliers_balances_map(con):
    """حساب أرصدة جميع الموردين في استعلام واحد لتجنب مشكلة N+1"""
    invs = {r["party_id"]: r["s"] for r in con.execute(
        "SELECT party_id, COALESCE(SUM(total),0) s FROM invoices WHERE kind='purchase' AND status NOT IN ('returned','cancelled') GROUP BY party_id").fetchall()}
    pays = {r["party_id"]: r["s"] for r in con.execute(
        "SELECT party_id, COALESCE(SUM(amount),0) s FROM payments WHERE direction='pay' AND party_kind='supplier' GROUP BY party_id").fetchall()}
    out = {}
    for sid in set(invs) | set(pays):
        out[sid] = (invs.get(sid, 0.0) or 0.0) - (pays.get(sid, 0.0) or 0.0)
    return out

def send_debt_reminder(con, client_row, amount, message, channel, sent_by, invoice_id=None):
    """تنفيذ إرسال تذكير دين عبر قناة حقيقية مهيأة أو تسجيل الفتح اليدوي لواتساب، بدون تزييف حالة الإرسال."""
    ts = now_sec()
    cid = client_row["id"]
    if channel == "email":
        recipient = (client_row["email"] or "").strip() if "email" in client_row.keys() else ""
        if not recipient or "@" not in recipient:
            err = "العميل ليس لديه بريد إلكتروني مسجل"
            con.execute("INSERT INTO debt_reminders(client_id,invoice_id,amount,channel,recipient,message,status,error_msg,sent_by,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
                        (cid, invoice_id, amount, "email", recipient, message, "failed", err, sent_by, ts))
            return False, err, ""
        cname = get_setting(con, "company_name", "Friday")
        ok, err = send_email_smtp(con, recipient, f"تذكير بسداد مستحقات - {cname}", message)
        con.execute("INSERT INTO debt_reminders(client_id,invoice_id,amount,channel,recipient,message,status,error_msg,sent_by,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
                    (cid, invoice_id, amount, "email", recipient, message, "sent" if ok else "failed", err, sent_by, ts))
        return ok, ("تم إرسال التذكير بالبريد الإلكتروني بنجاح" if ok else err), ""
    elif channel == "webhook":
        recipient = client_row["phone"] or ""
        payload = {"client_id": cid, "name": client_row["name"], "phone": recipient, "amount": amount, "message": message}
        ok, err = send_webhook_reminder(con, payload)
        con.execute("INSERT INTO debt_reminders(client_id,invoice_id,amount,channel,recipient,message,status,error_msg,sent_by,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
                    (cid, invoice_id, amount, "webhook", recipient, message, "sent" if ok else "failed", err, sent_by, ts))
        return ok, ("تم الإرسال عبر البوابة بنجاح" if ok else err), ""
    elif channel == "whatsapp":
        import urllib.parse
        num_s = "".join(ch for ch in (client_row["phone"] or "") if ch.isdigit())
        if num_s.startswith("0020"):
            num_s = num_s[2:]
        if num_s.startswith("0"):
            num_s = "20" + num_s[1:]
        if len(num_s) < 10:
            err = "رقم تليفون العميل غير صالح لواتساب"
            con.execute("INSERT INTO debt_reminders(client_id,invoice_id,amount,channel,recipient,message,status,error_msg,sent_by,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
                        (cid, invoice_id, amount, "whatsapp", client_row["phone"] or "", message, "failed", err, sent_by, ts))
            return False, err, ""
        wa_url = f"https://wa.me/{num_s}?text={urllib.parse.quote(message)}"
        con.execute("INSERT INTO debt_reminders(client_id,invoice_id,amount,channel,recipient,message,status,error_msg,sent_by,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
                    (cid, invoice_id, amount, "whatsapp", client_row["phone"] or "", message, "whatsapp_opened", "", sent_by, ts))
        return True, "تم تجهيز رابط واتساب - الإرسال الفعلي يتم من واتساب بعد فتح الرابط", wa_url
    else:
        con.execute("INSERT INTO debt_reminders(client_id,invoice_id,amount,channel,recipient,message,status,error_msg,sent_by,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
                    (cid, invoice_id, amount, "manual_log", client_row["phone"] or "", message, "logged_manual", "", sent_by, ts))
        return True, "تم تسجيل التذكير في سجل المتابعة", ""

def whatsapp_link(phone, name, amount):
    import urllib.parse
    num_s = "".join(ch for ch in (phone or "") if ch.isdigit())
    if num_s.startswith("0020"):
        num_s = num_s[2:]
    if num_s.startswith("0"):
        num_s = "20" + num_s[1:]
    if len(num_s) < 10:
        return ""
    msg = (f"عميلنا العزيز {name}، تحية طيبة.\n"
           f"نود تذكيركم بسداد المديونية المستحقة لشركة Friday بقيمة {money(amount)} ج.م.\n"
           f"شاكرين حسن تعاونكم.")
    return f"https://wa.me/{num_s}?text={urllib.parse.quote(msg)}"

def supplier_balance(con, sid):
    t = con.execute("SELECT COALESCE(SUM(total),0) s FROM invoices WHERE kind='purchase' AND party_id=? AND status NOT IN ('returned','cancelled')", (sid,)).fetchone()["s"]
    p = con.execute("SELECT COALESCE(SUM(amount),0) s FROM payments WHERE direction='pay' AND party_kind='supplier' AND party_id=?", (sid,)).fetchone()["s"]
    return t - p

def fefo_deduct(con, product_id, qty):
    """يصرف الكمية (بالوحدة الأساسية) من التشغيلات الأقرب انتهاءً أولاً.
    يرجع التكلفة الفعلية للكمية المصروفة."""
    batches = con.execute("""SELECT * FROM batches WHERE product_id=? AND qty_remaining>0
        ORDER BY CASE WHEN expiry_date='' THEN 1 ELSE 0 END, expiry_date, id""", (product_id,)).fetchall()
    left = qty
    cost_total = 0.0
    for b in batches:
        if left <= 0:
            break
        take = min(b["qty_remaining"], left)
        con.execute("UPDATE batches SET qty_remaining=qty_remaining-? WHERE id=?", (take, b["id"]))
        cost_total += take * b["cost"]
        left -= take
    if left > 0:
        p = con.execute("SELECT cost FROM products WHERE id=?", (product_id,)).fetchone()
        cost_total += left * (p["cost"] if p else 0)
    return cost_total

def expiring_batches(con, within_days=30):
    """تشغيلات لسه فيها كمية وصلاحيتها قريبة، كل تشغيلة لوحدها"""
    soon = (datetime.date.today() + datetime.timedelta(days=within_days)).isoformat()
    return con.execute("""SELECT b.*, p.name pname, p.unit punit FROM batches b JOIN products p ON p.id=b.product_id
        WHERE b.qty_remaining>0 AND b.expiry_date!='' AND b.expiry_date<=? AND p.active=1
        ORDER BY b.expiry_date""", (soon,)).fetchall()

def backup_db():
    if os.path.exists(DB_PATH):
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        shutil.copy2(DB_PATH, os.path.join(BACKUP_DIR, f"company-{stamp}.db"))
        files = sorted(f for f in os.listdir(BACKUP_DIR) if f.endswith(".db"))
        for old in files[:-20]:
            try: os.remove(os.path.join(BACKUP_DIR, old))
            except OSError: pass

def get_setting(con, key, default=""):
    r = con.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return r["value"] if r and r["value"] else default

def set_setting(con, key, value):
    con.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))

def get_secret_setting(con, key, env_override=""):
    if env_override:
        return env_override
    raw = get_setting(con, key, "")
    return security.decrypt_secret(raw) if raw else ""

def set_secret_setting(con, key, plaintext):
    enc = security.encrypt_secret(plaintext) if plaintext else ""
    set_setting(con, key, enc)

def get_brand(con=None):
    try:
        own = con is None
        if own:
            con = connect()
        name = get_setting(con, "company_name", "نظام الشركة")
        tag = get_setting(con, "company_tag", "تجارة جملة وتجزئة - مواد غذائية")
        if own:
            con.close()
        return name, tag
    except Exception:
        return "نظام الشركة", "تجارة جملة وتجزئة - مواد غذائية"

def send_email_smtp(con, to_email, subject, body_text):
    """إرسال بريد فعلي عبر SMTP إذا كان مُعدّاً في البيئة أو الإعدادات المشفرة"""
    host = (config.ENV_SMTP_HOST or get_setting(con, "smtp_host", "")).strip()
    port = int((config.ENV_SMTP_PORT or get_setting(con, "smtp_port", "587") or "587"))
    user = (config.ENV_SMTP_USER or get_setting(con, "smtp_user", "")).strip()
    pw = get_secret_setting(con, "smtp_pass", config.ENV_SMTP_PASS).strip()
    sender = (config.ENV_SMTP_FROM or get_setting(con, "smtp_from", user)).strip()
    if not (host and user and pw and to_email):
        return False, "إعدادات البريد الإلكتروني (SMTP) أو بريد العميل غير مكتملة"
    import smtplib
    from email.message import EmailMessage
    try:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = sender or user
        msg["To"] = to_email
        msg.set_content(body_text)
        if port == 465:
            with smtplib.SMTP_SSL(host, port, timeout=12) as srv:
                srv.login(user, pw)
                srv.send_message(msg)
        else:
            with smtplib.SMTP(host, port, timeout=12) as srv:
                srv.starttls()
                srv.login(user, pw)
                srv.send_message(msg)
        return True, ""
    except Exception as ex:
        return False, str(ex)

def send_webhook_reminder(con, payload):
    """إرسال تذكير عبر Webhook مُعدّ في الإعدادات (SMS / WhatsApp API) مع حماية SSRF"""
    url = (config.ENV_WEBHOOK_URL or get_setting(con, "reminder_webhook_url", "")).strip()
    if not url:
        return False, "رابط Webhook (SMS/WhatsApp API) غير مُعدّ في الإعدادات"
    safe, err_msg = security.is_safe_webhook_url(url)
    if not safe:
        return False, err_msg
    import urllib.request, urllib.error
    try:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json; charset=utf-8"}, method="POST")
        with urllib.request.urlopen(req, timeout=10) as resp:
            if 200 <= resp.status < 300:
                return True, ""
            return False, f"HTTP {resp.status}"
    except Exception as ex:
        return False, str(ex)

# ---------- Invoice Audit & Protection Helpers ----------
def invoice_is_locked(inv):
    """يحدد ما إذا كانت الفاتورة محمية (معتمدة/مدفوعة/مرتجعة/ملغاة) من التعديل الصامت"""
    if not inv:
        return False
    if inv["status"] in ("returned", "cancelled"):
        return True
    if inv["status"] == "reopened":
        return False
    if inv["locked"]:
        return True
    if inv["status"] in ("finalized", "paid"):
        return True
    total = float(inv["total"] or 0)
    paid = float(inv["paid"] or 0)
    if total > 0 and paid >= total - 0.001:
        return True
    return False

def invoice_payment_state(inv):
    if inv["status"] == "returned":
        return "returned"
    if inv["status"] == "cancelled":
        return "cancelled"
    if inv["status"] == "draft":
        return "draft"
    total = float(inv["total"] or 0)
    paid = float(inv["paid"] or 0)
    if total > 0 and paid >= total - 0.001:
        return "paid"
    if paid > 0:
        return "partial"
    return "unpaid"

def log_invoice_audit(con, invoice_id, username, action, reason="", changes=None):
    cj = json.dumps(changes or {}, ensure_ascii=False)
    con.execute(
        "INSERT INTO invoice_audit_logs(invoice_id,username,action,reason,changes_json,created_at) VALUES(?,?,?,?,?,?)",
        (invoice_id, username, action, reason or "", cj, now_sec()))

def invoice_audits(con, invoice_id):
    return con.execute("SELECT * FROM invoice_audit_logs WHERE invoice_id=? ORDER BY id DESC", (invoice_id,)).fetchall()

_RECORD_MAP = {
    "invoice": ("invoices", "/invoices/{id}", False),
    "product": ("products", "/products/{id}", True),
    "client": ("clients", "/clients/{id}", True),
    "supplier": ("suppliers", "/suppliers/{id}", True),
    "payment": ("payments", "/payments/{id}", False),
    "expense": ("expenses", "/expenses", True),
    "activity": ("activity", "/activity/{id}", False),
    "employee": ("employees", "/employees/{id}", True),
    "task": ("tasks", "/tasks/{id}", True),
    "request": ("employee_requests", "/requests/{id}", True),
    "kb": ("kb_articles", "/kb/{id}", True),
    "kb_article": ("kb_articles", "/kb/{id}", True),
    "shift": ("shifts", "/shifts", True),
    "goal": ("employee_goals", "/goals", True),
}

def trash_detail_url(etype, eid):
    key = "kb" if etype == "kb_article" else etype
    if key in ("product", "client", "supplier", "employee", "expense", "task", "shift", "goal", "request", "kb") and eid:
        return f"/trash/{key}/{int(eid)}"
    return ""

def record_state(con, etype, eid):
    """('ok', url) when active, ('trashed', trash_url) when soft-deleted, ('missing', '') when purged, ('none', '')."""
    if not etype or eid in (None, "", 0):
        return "none", ""
    spec = _RECORD_MAP.get(etype)
    if not spec:
        return "none", ""
    table, tmpl, soft = spec
    try:
        eid = int(eid)
    except (TypeError, ValueError):
        return "missing", ""
    row = con.execute(f"SELECT * FROM {table} WHERE id=?", (eid,)).fetchone()
    if not row:
        return "missing", ""
    if soft and "active" in row.keys() and not row["active"]:
        return "trashed", trash_detail_url(etype, eid)
    return "ok", tmpl.format(id=eid)

def recent_reminder(con, client_id, hours=12):
    cut = (datetime.datetime.now() - datetime.timedelta(hours=hours)).strftime("%Y-%m-%d %H:%M:%S")
    return con.execute(
        """SELECT * FROM debt_reminders
           WHERE client_id=? AND status!='failed' AND created_at>=?
           ORDER BY id DESC LIMIT 1""",
        (client_id, cut)).fetchone()

# ---------- Barcode & QR Security Helpers ----------
def get_app_secret(con):
    s = get_secret_setting(con, "app_secret", config.ENV_APP_SECRET)
    if not s:
        s = secrets.token_hex(32)
        set_secret_setting(con, "app_secret", s)
        con.commit()
    return s

def qr_signature(con, kind, rec_id):
    secret = get_app_secret(con).encode("utf-8")
    msg = f"{kind}:{int(rec_id)}".encode("utf-8")
    return hmac.new(secret, msg, hashlib.sha256).hexdigest()[:10]

def qr_payload(con, kind, rec_id):
    """توليد محتوى QR آمن بمعرّف داخلي موقّع بدون أي بيانات حساسة"""
    sig = qr_signature(con, kind, rec_id)
    return f"FRIDAY:{kind}:{int(rec_id)}:{sig}"

def verify_qr_payload(con, raw):
    raw = (raw or "").strip()
    if raw.startswith("FRIDAY:"):
        parts = raw.split(":")
        if len(parts) == 4 and parts[1] in ("P", "I") and parts[2].isdigit():
            kind, rid, sig = parts[1], int(parts[2]), parts[3]
            expected = qr_signature(con, kind, rid)
            if hmac.compare_digest(sig, expected):
                return kind, rid
    return None, None

def generate_ean13(seed_num):
    """إنشاء باركود EAN-13 داخلي صالح برقم فحص صحيح"""
    body = f"200{int(seed_num):09d}"[-12:]
    s = sum(int(d) * (3 if i % 2 else 1) for i, d in enumerate(body))
    chk = (10 - (s % 10)) % 10
    return body + str(chk)

def generate_unique_barcode(con, product_id=None):
    base = product_id or ((con.execute("SELECT COALESCE(MAX(id),0) m FROM products").fetchone()["m"] or 0) + 1)
    for offset in range(1000):
        cand = generate_ean13(base + offset * 17)
        if not con.execute("SELECT id FROM products WHERE barcode=? AND active=1", (cand,)).fetchone():
            return cand
    return generate_ean13(int(secrets.randbelow(900000000) + 100000000))

# ---------- Team Chat Helpers ----------
_PRESENCE_LOCK = threading.Lock()
_PRESENCE_CACHE = {}
_PRESENCE_DB_TS = {}

def update_presence(con, user_id, force=False):
    if not user_id:
        return False
    now_mono = _time.monotonic()
    now_wall = _time.time()
    need_db = force
    with _PRESENCE_LOCK:
        _PRESENCE_CACHE[user_id] = now_wall
        last_db = _PRESENCE_DB_TS.get(user_id, 0.0)
        if force or (now_mono - last_db >= 25.0):
            _PRESENCE_DB_TS[user_id] = now_mono
            need_db = True
    if need_db and con is not None:
        ts_now = now_sec()
        con.execute(
            "INSERT INTO user_presence(user_id,last_seen_at) VALUES(?,?) ON CONFLICT(user_id) DO UPDATE SET last_seen_at=excluded.last_seen_at",
            (user_id, ts_now))
        sid = getattr(_REQ_CTX, "sid", "")
        if sid:
            con.execute("UPDATE sessions SET last_active_at=? WHERE token=?", (ts_now, sid))
        return True
    return False

def is_user_online(last_seen_str, threshold_sec=75, user_id=None):
    if user_id is not None:
        with _PRESENCE_LOCK:
            ts = _PRESENCE_CACHE.get(user_id)
        if ts and (_time.time() - ts) <= threshold_sec:
            return True
    if not last_seen_str:
        return False
    try:
        dt = datetime.datetime.strptime(last_seen_str, "%Y-%m-%d %H:%M:%S")
        return (datetime.datetime.now() - dt).total_seconds() <= threshold_sec
    except ValueError:
        return False

def get_or_create_dm(con, user_a, user_b):
    row = con.execute("""
        SELECT c.id FROM conversations c
        JOIN conversation_participants p1 ON p1.conversation_id=c.id AND p1.user_id=?
        JOIN conversation_participants p2 ON p2.conversation_id=c.id AND p2.user_id=?
        WHERE c.kind='direct' AND COALESCE(c.deleted_for_all,0)=0
        LIMIT 1
    """, (user_a, user_b)).fetchone()
    if row:
        return row["id"]
    ts = now_sec()
    cur = con.execute("INSERT INTO conversations(kind,title,created_by,created_at,updated_at) VALUES('direct','',?,?,?)",
                      (user_a, ts, ts))
    cid = cur.lastrowid
    con.execute("INSERT INTO conversation_participants(conversation_id,user_id,role,joined_at) VALUES(?,?, 'member', ?)", (cid, user_a, ts))
    if user_b != user_a:
        con.execute("INSERT INTO conversation_participants(conversation_id,user_id,role,joined_at) VALUES(?,?, 'member', ?)", (cid, user_b, ts))
    return cid

def create_group_conversation(con, creator_id, title, participant_ids):
    ts = now_sec()
    cur = con.execute("INSERT INTO conversations(kind,title,created_by,created_at,updated_at) VALUES('group',?,?,?,?)",
                      (title.strip(), creator_id, ts, ts))
    cid = cur.lastrowid
    uids = sorted(set([creator_id] + [int(x) for x in participant_ids if str(x).isdigit()]))
    for uid in uids:
        role = "owner" if uid == creator_id else "member"
        con.execute("INSERT OR IGNORE INTO conversation_participants(conversation_id,user_id,role,joined_at) VALUES(?,?,?,?)",
                    (cid, uid, role, ts))
    return cid

def is_conv_member(con, conv_id, user_id):
    return con.execute("SELECT 1 FROM conversation_participants WHERE conversation_id=? AND user_id=?",
                       (conv_id, user_id)).fetchone() is not None

def chat_unread_count(con, user_id):
    row = con.execute("""
        SELECT COUNT(*) c FROM messages m
        JOIN conversation_participants cp ON cp.conversation_id=m.conversation_id AND cp.user_id=?
        JOIN conversations c ON c.id=m.conversation_id AND COALESCE(c.deleted_for_all,0)=0
        LEFT JOIN conversation_user_state cus ON cus.conversation_id=m.conversation_id AND cus.user_id=?
        WHERE m.sender_id!=?
          AND m.id > MAX(COALESCE(cp.last_read_message_id, 0), COALESCE(cus.hidden_before_msg_id, 0))
          AND COALESCE(m.deleted_for_all, 0)=0
          AND NOT EXISTS(SELECT 1 FROM message_user_deletions mud WHERE mud.message_id=m.id AND mud.user_id=?)
    """, (user_id, user_id, user_id, user_id)).fetchone()
    return row["c"] if row else 0

def save_uploaded_image(raw_bytes, dest_dir, crop_square_size=None, max_dim=640):
    """Validate, strip EXIF, resize/crop, and save WEBP image safely."""
    if not raw_bytes or len(raw_bytes) > 6 * 1024 * 1024:
        return None, "حجم الصورة كبير جداً (الحد الأقصى 6 ميجابايت)"
    import io
    try:
        from PIL import Image, ImageOps
        with Image.open(io.BytesIO(raw_bytes)) as img:
            img.verify()
        with Image.open(io.BytesIO(raw_bytes)) as img:
            img = ImageOps.exif_transpose(img)
            if img.mode not in ("RGB", "RGBA"):
                img = img.convert("RGB")
            w, h = img.size
            if w < 16 or h < 16:
                return None, "أبعاد الصورة صغيرة جداً"
            if crop_square_size:
                side = min(w, h)
                left = (w - side) // 2
                top = (h - side) // 2
                img = img.crop((left, top, left + side, top + side)).resize((crop_square_size, crop_square_size), Image.Resampling.LANCZOS)
            elif max(w, h) > max_dim:
                img.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
            os.makedirs(dest_dir, exist_ok=True)
            if img.mode == "RGBA":
                bg = Image.new("RGB", img.size, (15, 24, 48))
                bg.paste(img, mask=img.split()[3])
                img = bg
            fname = secrets.token_hex(16) + ".webp"
            out_path = os.path.join(dest_dir, fname)
            img.save(out_path, format="WEBP", quality=82, method=4)
            return fname, None
    except Exception:
        return None, "صيغة الصورة غير صالحة"


def save_avatar_image(raw_bytes):
    """Validate, center-crop, resize (256x256), strip EXIF, and compress user profile image."""
    return save_uploaded_image(raw_bytes, AVATAR_DIR, crop_square_size=256)


def save_product_image(raw_bytes):
    """Validate, resize, strip EXIF, and compress optional product image."""
    return save_uploaded_image(raw_bytes, PRODUCT_IMG_DIR, crop_square_size=None, max_dim=640)
