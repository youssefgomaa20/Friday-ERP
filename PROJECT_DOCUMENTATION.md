# Friday ERP — Enterprise Project Documentation

---

## 1. Project Overview

**Friday ERP** (`نظام الشركة` / `Friday`) is an enterprise monolithic ERP web and desktop-launched business management system built in Python with SQLite. It is designed for wholesale and retail commercial operations, inventory/batch (FEFO) tracking, invoicing, collections & supplier payments, customer 360° CRM, HR/attendance/payroll, task management, internal team chat with real-time Server-Sent Events (SSE), barcode/QR scanning, analytics, global smart search, and an auditable Undo & Recovery Center.

The application supports bilingual **Arabic (RTL)** and **English (LTR)** interfaces as well as **Dark** and **Light** themes, persisted per browser via `localStorage`.

---

## 2. Main Features and Modules

| Module | Route(s) | Description |
| :--- | :--- | :--- |
| **Enterprise Dashboard** | `/` | KPI cards, time-range filtering (`today`, `7d`, `30d`, `month`, `90d`), dual Sales vs. Expenses SVG chart, Operational Pulse & Alerts widget, best sellers, top clients, low-stock & batch expiry alerts. |
| **Global Smart Search** | `/api/search`, `/search` | `Ctrl+K` Command Palette & full search page across sales invoices, purchase invoices, products, clients, suppliers, employees, payments, expenses, inventory batches, and tasks, respecting user permissions. |
| **Undo & Recovery Center** | `/recovery`, `/recovery/{id}` | Structured operation history (`operation_history`), before/after comparison, safe Undo with state drift & financial/inventory protection, Recycle Bin soft-delete restore, and admin-only confirmed permanent purge. |
| **Products & Inventory** | `/products`, `/products/{id}`, `/products/{id}/adjust` | Catalog management, wholesale/retail pricing, secondary units & conversion factors, EAN-13 barcode & HMAC-signed QR codes, FEFO batch tracking, documented stock adjustments. |
| **Clients & CRM 360°** | `/clients`, `/clients/{id}` | Client directory, debt balances, Customer 360° view (running debt timeline, notes, documents, scheduled follow-ups, segmentation & tags). |
| **Suppliers** | `/suppliers`, `/suppliers/{id}` | Supplier directory, purchase history, and payable account statements. |
| **POS (Point of Sale)** | `/pos` | Fast checkout grid with USB/camera barcode/QR scanning, cart unit switching, wholesale/retail pricing, and instant sale submission. |
| **Invoices & Audit** | `/invoices`, `/invoices/{id}`, `/invoices/{id}/edit` | Sales and purchase invoices, tax & discount calculation, invoice locking/finalization, unlock-with-reason, administrative adjustments, returns, cancellations (voids), and A4 print layout. |
| **Payments & Debt Reminders** | `/payments`, `/debts`, `/debts/{id}` | Client collections, supplier payments, compensating reversal entries, and multi-channel debt reminders (manual WhatsApp `wa.me`, SMTP email, Webhook/SMS, internal log). |
| **Expenses** | `/expenses` | Daily expense tracking by category with soft deletion and Recycle Bin recovery. |
| **HR, Attendance, Shifts & Payroll** | `/employees`, `/attendance`, `/shifts`, `/portal`, `/requests` | Employee profiles, salary payments, shift scheduling with conflict detection, PIN/manual clock-in/out with late/overtime calculation, correction requests, and employee self-service portal. |
| **Performance & Goals** | `/performance`, `/goals` | Role-weighted KPI evaluation and monthly/periodic targets. |
| **Tasks (Kanban & Table)** | `/tasks`, `/tasks/{id}` | Drag-and-drop Kanban board, subtasks, file attachments, comments, overdue reminders, and soft deletion. |
| **Team Chat** | `/chat`, `/api/chat/*` | Direct messages, groups, announcements, voice notes, image/document sharing, read receipts, message edits, and live SSE updates (`/api/events`). |
| **Knowledge Base** | `/kb`, `/kb/{id}` | Categorized policies/SOPs with versioned revisions, file attachments, and read-acknowledgement tracking. |
| **Analytics & Ask Your Business** | `/analytics`, `/reports`, `/ask` | Profit & margin analytics, sales forecasting, supplier price comparison, and bilingual natural-language business query engine. |
| **Scanner & Codes** | `/scanner` | USB & camera barcode/QR scanner and instant product/invoice lookup (`/api/codes/lookup`). |
| **Users, Activity & Settings** | `/users`, `/activity`, `/settings`, `/notifications/*` | Role/permission management, user avatars, full activity log with before/after diffs, company/print profile, encrypted SMTP/Webhook settings, and SQLite backups. |

---

## 3. Technology Stack

- **Runtime**: Python 3.14 (standard library `http.server.ThreadingHTTPServer`, `sqlite3`, `smtplib`, `urllib`, `zipfile`, `csv`, `gzip`)
- **Database**: SQLite 3 (WAL journal mode, foreign keys enabled, parameterized queries)
- **WSGI Adapter**: Custom PEP 3333 adapter (`app/wsgi_app.py`) wrapping `App` for hosted deployments
- **Security Libraries**:
  - `argon2-cffi` (`argon2.PasswordHasher`) for Argon2id password hashing (with backward-compatible PBKDF2-SHA256 verification and automatic upgrade)
  - `cryptography` (`cryptography.fernet.Fernet`) for encrypting sensitive settings (`smtp_pass`, `app_secret`)
  - `python-dotenv` for optional `.env` configuration loading
- **Imaging**: `Pillow` (`PIL`) for avatar cropping/WebP compression and multi-size `.ico` generation
- **Frontend**: Server-rendered HTML5, CSS3 custom design system (`app/static/app.css`), vanilla ES5/ES6 JavaScript (`app/static/app.js`, `app/static/search.js`, `app/static/codes.js`), PWA manifest & service worker (`manifest.json`, `sw.js`)
- **Testing**: `requests` + Python `unittest`/E2E scripts + Headless Chrome CDP checks
- **Desktop Integration**: PowerShell shortcut creator (`create_desktop_shortcut.ps1`), single-instance Python launcher (`scripts/launch_erp.py`), and multi-resolution Windows `.ico` (`assets/icons/erp.ico`)

---

## 4. Complete Folder and File Structure

```text
F:\company-system\
├── .env.example                      # Sample environment configuration template
├── README.md                         # Concise introduction & quick-start guide
├── PROJECT_DOCUMENTATION.md          # Full architecture & maintenance manual
├── create_desktop_shortcut.ps1       # Creates & verifies Windows Desktop .lnk shortcut
├── تشغيل السيستم.bat                 # Windows batch launcher (delegates to launch_erp.py)
├── إيقاف السيستم.bat                 # Windows batch shutdown script (delegates to stop_erp.py)
├── تشغيل السيستم.command             # macOS/Linux shell launcher
├── اقرأني - طريقة التشغيل.txt        # Arabic user quick-start instructions
├── assets/
│   └── icons/
│       └── erp.ico                   # Multi-resolution Windows icon (16..256 px)
├── scripts/
│   ├── generate_icon.py              # Generates assets/icons/erp.ico via Pillow
│   ├── launch_erp.py                 # Single-instance launcher with HTTP readiness wait
│   └── stop_erp.py                   # Stops background ERP server cleanly via PID file
├── tests/
│   ├── test_erp_full.py              # Comprehensive regression suite (RBAC, Search, Recovery, Finance)
│   └── test_legacy_e2e.py            # Legacy E2E chat/invoice/Chrome verification script
├── data/                             # Runtime data (DB, backups, uploads, .master.key)
│   ├── company.db                    # Primary SQLite database (WAL mode)
│   ├── .master.key                   # Fernet encryption key (auto-generated if env unset)
│   ├── erp_server.pid                # Active background server PID (when launched via launcher)
│   ├── last_backup.txt               # Marker date of latest daily automatic backup
│   ├── backups/                      # Automatic and manual SQLite backup snapshots
│   ├── avatars/                      # User profile avatars (.webp)
│   ├── chat_uploads/                 # Team chat images, voice notes, and documents
│   ├── erp_uploads/                  # Client, task, and KB attachments
│   └── exports/                      # Export directory
├── logs/
│   └── erp_server.log                # Server stdout/stderr log when started via launcher
└── app/
    ├── config.py                     # Paths, host/port, session TTL, rate limit & env config
    ├── db.py                         # Schema DDL, _migrate(), connection & core DB helpers
    ├── security.py                   # Argon2id, Fernet encryption, signed tokens, SSRF & redirect guards
    ├── ui.py                         # Design shell: NAV, layout(), login_page(), table(), icons, I18N
    ├── main.py                       # Slim HTTP server entry point (App handler, _Server, run)
    ├── wsgi_app.py                   # WSGI entry point application(environ, start_response)
    ├── pages/                        # Server-rendered HTML page modules
    │   ├── __init__.py
    │   ├── core.py                   # Dashboard, products, clients/360°, suppliers, debt reminders
    │   ├── docs.py                   # Invoices & payments list/view/form/print
    │   ├── hr.py                     # Expenses, employees, reports, activity log, users, settings
    │   ├── hr2.py                    # Employee portal, digital requests, shifts, attendance, KPIs/goals
    │   ├── analytics.py              # SVG dual charts & analytics dashboard
    │   ├── pos.py                    # Point of Sale screen
    │   ├── chat.py                   # Team chat frontend shell
    │   ├── codes.py                  # Product barcode/QR view, stock adjust form, scanner page
    │   ├── tasks.py                  # Kanban & table task management
    │   ├── kb.py                     # Knowledge base pages
    │   ├── ai.py                     # "Ask Your Business" query page
    │   ├── recovery.py               # Undo & Recovery Center + Recycle Bin UI
    │   └── search.py                 # Full-page Global Smart Search results UI
    ├── routes/                       # HTTP routing & shared request helpers
    │   ├── __init__.py
    │   ├── common.py                 # SSE stream, notification drawer/pages, code lookup, attendance math
    │   ├── get_routes.py             # GET route dispatcher
    │   └── post_routes.py            # POST route dispatcher + operation logging
    ├── services/                     # Domain & business logic services
    │   ├── __init__.py
    │   ├── search_service.py         # Global Smart Search query engine with RBAC & pagination
    │   ├── recovery_service.py       # Operation history, Undo validation/execution, Recycle Bin
    │   ├── chat_api.py               # Chat & avatar APIs + strict file magic-byte validation
    │   └── export_service.py         # CSV and full ZIP export generator
    └── static/                       # Static frontend assets
        ├── app.css                   # Unified design system (Dark/Light, RTL/LTR, responsive, print)
        ├── app.js                    # Theme/lang/sidebar, SSE, table sorting/paging, modals, dropdowns
        ├── search.js                 # Ctrl+K Global Smart Search Command Palette engine
        ├── codes.js                  # Pure JS EAN-13 & QR SVG renderer + camera/USB scanner
        ├── icon-180.png / 192 / 512  # PWA app icons
        ├── manifest.json             # PWA manifest
        └── sw.js                     # Service worker
```

---

## 5. Explanation of Important Files

- **`app/config.py`**: Loads `.env` (without overriding explicit process environment variables) and resolves `DATA_DIR`, `DB_PATH`, `BACKUP_DIR`, `LOG_DIR`, `HOST`, `PORT`, `SESSION_TTL_SECONDS`, and optional SMTP/Webhook overrides.
- **`app/db.py`**: Owns `SCHEMA`, `_migrate(con)`, `_seed_defaults(con)`, `init_db()`, `connect()`, `PERMS`, `can(user, perm)`, session persistence, `log(...)`, `notify(...)`, `push_event(...)`, `clients_balances_map(con)`, `suppliers_balances_map(con)`, `fefo_deduct(...)`, and barcode/QR signature helpers.
- **`app/security.py`**: Implements Argon2id hashing + PBKDF2 legacy verification, Fernet key management (`FRIDAY_MASTER_KEY` or `data/.master.key`), secret encryption/decryption (`enc:v1:...`), sliding-window rate limiter, SSRF URL validator, and safe redirect guard.
- **`app/ui.py`**: Defines `NAV` (sidebar links & permission tags), `I18N` dictionary, `icon()` SVG set, `friday_logo()`, `layout()` (collapsible sidebar with expandable groups, topbar with Global Search trigger, Quick Actions menu, Notification bell, Account menu, and `Ctrl+K` Command Palette modal), `login_page()`, and `table()`.
- **`app/main.py`**: Defines `App(BaseHTTPRequestHandler)` with request parsing, gzip compression, static file serving with ETag caching, `_perm_for_link()`, `_Server(ThreadingHTTPServer)`, and `run()`. Delegates `do_GET` and `do_POST` to `routes/get_routes.py` and `routes/post_routes.py`.
- **`app/services/search_service.py`**: Executes parameterized `LIKE ... ESCAPE '\'` and exact ID queries across 10 ERP entity categories, enforcing `db.can()` and task/employee row-level scoping.
- **`app/services/recovery_service.py`**: Records structured operation snapshots in `operation_history`, performs state-drift & financial/inventory safety verification (`inspect_undo_impact`), executes safe Undo / compensating reversals (`execute_undo`), and manages soft-deleted records (`list_deleted_records`, `restore_record`, `purge_record`).

---

## 6. Backend Architecture

1. **HTTP Transport**: `ThreadingHTTPServer` (`_Server` with `daemon_threads = True`, `allow_reuse_address = True`) listens on `127.0.0.1:8080` (configurable via `FRIDAY_HOST` / `PORT`).
2. **WSGI Compatibility**: `app/wsgi_app.py` exposes `application(environ, start_response)` by synthesizing an `App` instance without socket initialization and invoking `do_GET()` / `do_POST()`.
3. **Request Lifecycle**:
   - Static files (`/static/*`, `/manifest.json`, `/sw.js`, `/static/i18n.js`) are served with ETag (`304 Not Modified`) and gzip compression where beneficial.
   - Public endpoints: `/login` (GET/POST), `/logout`.
   - Authenticated routes resolve `sid` cookie against in-memory `SESSIONS` cache backed by the SQLite `sessions` table (`db.load_session`).
   - Request context (`ip`, `session_id`, `user_id`) is stored in thread-local `_REQ_CTX` so `db.log()` captures audit metadata automatically.
   - `/api/events` streams real-time Server-Sent Events (SSE) using `threading.Condition` (`db.wait_event`) outside long-lived DB connections.
   - Every handler opens a short-lived `con = connect()`, performs atomic SQL updates, commits, and closes `con` in `finally`.

---

## 7. Frontend Architecture

- **Server-Rendered HTML + Vanilla JS**: Every page is rendered cleanly in Python via `ui.layout()` and `ui.table()`. No build step, Node.js, or SPA bundler is required.
- **Theme & Direction**: An early inline `<script>` in `<head>` reads `localStorage.theme` (`dark`/`light`), `localStorage.lang` (`ar`/`en`), and `localStorage.side_col` (`0`/`1`) before first paint to avoid theme flash or sidebar jump.
- **Client I18N (`app/static/app.js` + `/static/i18n.js`)**: When `lang === 'en'`, `translateRoot()` walks DOM text nodes, placeholders, titles, `data-tip`, and `<option>` elements using `window.__I18N`.
- **Sidebar & Navigation**: Group collapse/expand states persist in `localStorage` (`nav_grp_<idx>`), while the group containing the active route automatically expands. Collapsed desktop sidebar shows hover tooltips (`#sidetip`).
- **Global Search (`app/static/search.js`)**: Listens for `Ctrl+K` / `Cmd+K` or topbar trigger click, debounces queries (160ms) to `/api/search`, supports category & date filters, highlights matched substrings safely via DOM nodes (XSS-safe), persists recent searches per user ID in `localStorage`, and supports `ArrowUp`/`ArrowDown`/`Enter`/`Esc`.
- **Table Enhancer**: Tables with >= 12 non-server-paged rows automatically receive client-side column sorting, quick text filtering, and pagination without breaking inline forms or links.

---

## 8. Database Architecture and Main Tables

SQLite runs in **WAL mode** (`PRAGMA journal_mode=WAL`, `foreign_keys=ON`). Main table groups:

- **Identity & Auth**: `users`, `sessions`, `password_resets`, `user_presence`, `notification_preferences`
- **Core Commerce & Inventory**: `products` (`active`, `deleted_at`, `deleted_by`, `unit2*`), `batches` (FEFO cost & expiry tracking), `clients` (`active`, `deleted_at`, `deleted_by`, `segment`, `tags`), `suppliers` (`active`, `deleted_at`, `deleted_by`)
- **CRM 360°**: `client_notes`, `client_documents`, `client_followups`, `debt_reminders`
- **Financials**: `invoices` (`kind`, `status`, `locked`, `subtotal`, `discount`, `tax_rate`, `tax_amount`, `total`, `paid`), `invoice_items`, `invoice_audit_logs`, `payments` (`direction`, `party_kind`, `party_id`, `invoice_id`, `amount`, `is_reversal`, `reversed_payment_id`, `reversed_by`), `expenses` (`active`, `deleted_at`, `deleted_by`)
- **HR & Operations**: `employees` (`active`, `user_id`, `department`, `job_role`, `leave_balance`, `pin_code`, `deleted_at`, `deleted_by`), `salary_payments`, `shifts`, `shift_assignments`, `attendance_logs`, `attendance_corrections`, `employee_requests`, `kpi_role_configs`, `employee_goals`
- **Collaboration & Knowledge**: `tasks` (`active`, `deleted_at`, `deleted_by`), `task_subtasks`, `task_comments`, `task_attachments`, `conversations`, `conversation_participants`, `conversation_user_state`, `messages`, `message_attachments`, `message_read_receipts`, `message_edits`, `message_user_deletions`, `kb_categories`, `kb_articles`, `kb_revisions`, `kb_acks`
- **Audit, Recovery & System**: `activity`, `operation_history`, `notifications`, `notification_reads`, `settings`

---

## 9. How Modules Communicate

- **Routes (`routes/`) -> Services (`services/`) & Pages (`pages/`)**: HTTP dispatchers validate authentication, gate permissions (`h.gate(u, perm)`), parse form/JSON/multipart inputs, invoke business services (`recovery_service`, `search_service`, `chat_api`, `export_service`) or render HTML via `pages.*`, and return HTML, JSON, CSV/ZIP, or `303` redirects.
- **Database & Event Bus (`db.py`)**: Services and routes share SQLite connections (`con`) per request and call `db.log()`, `db.notify()`, and `db.push_event()` to trigger real-time SSE updates across connected clients.
- **No Circular Imports**: Dependency hierarchy flows downward cleanly:
  `main.py` -> `routes/` -> `pages/` & `services/` -> `ui.py` & `db.py` -> `config.py` & `security.py`.

---

## 10. Authentication and Authorization

- **Password Hashing**: `security.hash_password` uses Argon2id (`time_cost=2, memory_cost=65536, parallelism=2`). `verify_password` verifies Argon2id hashes or legacy PBKDF2-SHA256 hashes (60,000 iterations) and transparently upgrades legacy hashes on login. Timing-equalized dummy work runs on unknown usernames.
- **Sessions**: Cryptographically random 128-bit `sid` cookie (`HttpOnly; SameSite=Lax`) stored in `sessions` with expiration (`SESSION_TTL_SECONDS`, default 12 hours) and per-session `csrf_token`.
- **CSRF Support**: `layout()` embeds `<meta name="csrf-token">`, and `app.js` automatically injects `csrf_token` into POST forms and `X-CSRF-Token` into same-origin `fetch()` calls.
- **Enforcement**: Every protected GET/POST/API endpoint calls `h.user()` (returning `401` on `/api/*` or redirecting to `/login` for pages) and `h.gate(u, perm)` / `db.can(u, perm)`.

---

## 11. User Roles and Permissions

- **`admin`**: Full access to all modules and system actions (including `recovery` and admin-only permanent deletion `purge`). `db.can(user, perm)` returns `True` for all permissions.
- **`employee`**: Scoped access based on the JSON `perms` array on the user record. Default employee permissions (`DEFAULT_EMP_PERMS`): `["products", "clients", "suppliers", "pos", "invoices", "payments"]`.
- **Granular Permission Keys (`db.PERMS`)**:
  - `products`, `clients`, `clients_manage`, `suppliers`, `pos`, `invoices`, `invoice_manage`, `invoice_price_edit`, `payments`, `expenses`, `employees`, `hr_approvals`, `shifts_manage`, `tasks_manage`, `goals_manage`, `kb_manage`, `reports`, `analytics`, `ai_search`, `chat_groups`, `chat_moderate`, `chat_announce`, `notifications_manage`, `users`, `activity`, `recovery`, `settings`.
- **Row-Level Scoping**: Non-manager employees only see their own tasks (unless `tasks_manage`), their own employee record (unless `employees`), their own chat conversations (`is_conv_member`), and cannot access admin-only KB articles (`min_role='admin'`). Global search respects all of these restrictions.

---

## 12. How to Install Dependencies

Python 3.10+ (tested on Python 3.14) is required. Install dependencies with:

```powershell
pip install argon2-cffi cryptography python-dotenv pillow requests
```

---

## 13. How to Configure the Application

1. Copy `.env.example` to `.env` in the project root (optional; safe defaults work out of the box).
2. Customize environment variables as needed:
   - `FRIDAY_HOST` (default `127.0.0.1`) and `FRIDAY_PORT` / `PORT` (default `8080`)
   - `FRIDAY_MASTER_KEY`: Fernet key for encrypting stored secrets (`smtp_pass`, `app_secret`). If omitted, `data/.master.key` is created automatically.
   - `FRIDAY_APP_SECRET`: HMAC signing key for QR payloads.
   - `FRIDAY_DATA_DIR`, `FRIDAY_DB_PATH`, `FRIDAY_LOG_DIR`: Custom storage locations.
   - `FRIDAY_SMTP_*` / `FRIDAY_WEBHOOK_URL`: Outbound debt reminder channel settings (can also be configured in **Settings**).

---

## 14. How to Run the Application

- **Option A — Windows Desktop Shortcut (Recommended)**: Double-click **Friday ERP** on the Windows Desktop. It starts the server silently in the background (if not already running), waits for HTTP readiness, and opens `http://localhost:8080` in your default browser.
- **Option B — Windows Batch File**: Double-click `تشغيل السيستم.bat` in `F:\company-system`.
- **Option C — Command Line (Foreground)**:
  ```powershell
  cd F:\company-system
  python app/main.py
  ```
- **Option D — WSGI Hosting**: Point your WSGI server (Gunicorn/uWSGI/PythonAnywhere) to `app.wsgi_app:application`.

---

## 15. How to Stop the Application

- If started via the **Desktop Shortcut** or `تشغيل السيستم.bat` / `scripts/launch_erp.py`:
  - Double-click `إيقاف السيستم.bat`, **or** run:
    ```powershell
    python F:\company-system\scripts\stop_erp.py
    ```
- If started in the foreground (`python app/main.py`): press `Ctrl+C` or close the terminal window.

---

## 16. How to Create and Restore Database Backups

- **Automatic Backups**:
  - `db.backup_db()` runs on server startup and once per day on dashboard load (`daily_backup_if_needed()`), saving timestamped copies in `data/backups/company-YYYYMMDD-HHMMSS.db` (retaining the latest 20 files).
- **Manual Backup via UI**:
  - Sign in as Admin -> **Settings (`/settings`)** -> Click **نسخة احتياطية الآن (Backup now)**, or **Download all data Excel (`/export/all`)** for CSV archive.
- **Safe CLI Backup (Hot SQLite Backup)**:
  ```powershell
  python -c "import sqlite3; s=sqlite3.connect(r'data/company.db'); d=sqlite3.connect(r'data/backups/manual_backup.db'); s.backup(d); d.close(); s.close()"
  ```
- **Restoring a Backup**:
  1. Stop the ERP server completely (`python scripts/stop_erp.py`).
  2. Back up the current `data/company.db` (and any `-wal` / `-shm` files).
  3. Copy the verified `.db` backup file over `data/company.db` and remove stale `-wal`/`-shm` sidecar files if present.
  4. Verify integrity: `python -c "import sqlite3; c=sqlite3.connect('data/company.db'); print(c.execute('PRAGMA integrity_check').fetchone())"`.
  5. Restart the ERP server.

---

## 17. How to Troubleshoot Common Errors

- **Port 8080 already in use**:
  - Check if Friday ERP is already running (`python scripts/stop_erp.py`) or set `FRIDAY_PORT=8090` in `.env`.
- **Launcher error dialog on startup**:
  - Inspect `logs/erp_server.log` for full Python tracebacks.
- **Database locked (`sqlite3.OperationalError: database is locked`)**:
  - Ensure only one server instance is running and no external SQLite GUI tool holds an exclusive write lock on `data/company.db`.
- **Missing Python / dependencies**:
  - Verify `python --version` and reinstall packages (`pip install argon2-cffi cryptography python-dotenv pillow requests`).
- **Desktop shortcut missing or moved folder**:
  - Re-run `powershell -ExecutionPolicy Bypass -File create_desktop_shortcut.ps1` from the project root.

---

## 18. How to Add a New Module

1. **Database**: Add table DDL in `app/db.py` `SCHEMA` and column/index migrations in `_migrate(con)` using `CREATE TABLE IF NOT EXISTS` / `CREATE INDEX IF NOT EXISTS`.
2. **Permissions**: Add any new permission tuple to `db.PERMS`.
3. **Service**: Create `app/services/<module>_service.py` for business rules, parameterized SQL, and `recovery_service.record_op()` calls if operations are reversible.
4. **Page Renderer**: Create `app/pages/<module>.py` returning `ui.layout(...)` HTML.
5. **Navigation & I18N**: Register the route in `app/ui.py` `NAV` and add English labels to `I18N`.
6. **Routes**: Add GET/POST handlers in `app/routes/get_routes.py` and `app/routes/post_routes.py`, plus link permission mapping in `app/main.py` `_perm_for_link()`.

---

## 19. How to Add a New Route

- **GET / JSON API**: Open `app/routes/get_routes.py`, add a branch on `r == "<prefix>"` or `parts == ["api", ...]`, enforce `h.gate(u, "<perm>")`, query via parameterized SQL, and call `h.send_html(...)` or `h.send_json(...)`.
- **POST**: Open `app/routes/post_routes.py`, add the matching branch, enforce `h.gate(u, "<perm>")`, wrap mutations in a transaction (`con.commit()` / `con.rollback()`), record `db.log(...)` and `rec_svc.record_op(...)` where appropriate, and redirect via `h.redirect(...)` (PRG pattern) or return JSON.

---

## 20. How to Work with Database Migrations

- All schema upgrades live inside `app/db.py` (`SCHEMA` and `_migrate(con)`), invoked automatically by `init_db()` on server startup and WSGI initialization.
- Always follow backward-compatible additive migrations:
  - Check existing columns with `PRAGMA table_info(<table>)` before running `ALTER TABLE ... ADD COLUMN`.
  - Use `CREATE TABLE IF NOT EXISTS` and `CREATE INDEX IF NOT EXISTS`.
  - Test every migration on a **copy** of `data/company.db` before running against the live database.

---

## 21. Security Considerations

- **Parameterized SQL**: All user inputs in queries use `?` placeholders; `LIKE` patterns escape `%` and `_`.
- **XSS Prevention**: Server templates escape dynamic text with `ui.esc()` (`html.escape`); client JS (`search.js`, `app.js`, chat) uses `textContent` / safe DOM nodes for user-controlled values.
- **Secrets Management**: Never commit `.env`, `data/.master.key`, or real `data/company.db` to source control. Sensitive settings (`smtp_pass`, `app_secret`) are encrypted at rest with Fernet.
- **Financial & Inventory Integrity**:
  - Finalized or fully paid invoices cannot be silently overwritten (`invoice_is_locked`).
  - Reversals in Undo & Recovery Center check current state drift, verify batch/stock availability so inventory never goes negative, create compensating reversal payment entries (`is_reversal=1`), and require explicit approval confirmation for sensitive operations.
  - Permanent deletion (`purge`) is restricted to `admin`, requires typing `DELETE`, and blocks records referenced by invoices, payments, batches, or salary payments.
- **File Upload Validation**: Uploads are validated by magic bytes and ZIP/OOXML structural inspection (`services/chat_api.py`), rejecting executables and path traversal entries, and served with `X-Content-Type-Options: nosniff`.

---

## 22. Desktop Shortcut and Launcher Explanation

- **Icon**: `assets/icons/erp.ico` contains 7 embedded sizes (`16x16` through `256x256`) generated by `scripts/generate_icon.py`.
- **Shortcut Generator**: `create_desktop_shortcut.ps1` resolves the active Windows Desktop path (including redirected/OneDrive Desktop folders), verifies Python (`pythonw.exe` preferred to avoid console window flashing) and `assets/icons/erp.ico`, and writes `Friday ERP.lnk` on the Desktop pointing to `"F:\company-system\scripts\launch_erp.py"` with working directory `F:\company-system`.
- **Single-Instance Launcher (`scripts/launch_erp.py`)**:
  1. Probes `http://127.0.0.1:<PORT>/login` and checks `data/erp_server.pid`. If already running, opens the browser immediately without spawning a duplicate server.
  2. Otherwise launches `app/main.py` detached with `FRIDAY_NO_BROWSER=1`, writes `data/erp_server.pid`, redirects output to `logs/erp_server.log`, and polls until HTTP `200`/`303` is confirmed before opening the default browser.
  3. Displays a native Windows error dialog if startup fails or another application occupies the port.

---

## 23. Important Maintenance Instructions

1. **Back up before upgrading**: Always copy `data/company.db` via `sqlite3.Connection.backup` or the Settings backup button before applying code or schema updates.
2. **Monitor `logs/erp_server.log`**: Check logs periodically for unhandled exceptions or disk warnings.
3. **Preserve `data/.master.key`**: Losing `data/.master.key` (when `FRIDAY_MASTER_KEY` is unset) prevents decrypting stored `smtp_pass` and `app_secret`. Keep it backed up securely alongside database backups.
4. **Run Regression Tests After Changes**: Execute `python tests/test_erp_full.py` (which always runs against isolated temporary DB copies and never touches `data/company.db`).
