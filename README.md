# 🚀 Friday-ERP

Bilingual (Arabic / English) ERP system for wholesale and retail companies: invoicing, inventory, CRM, HR, tasks and team chat in one app.

---

## 📌 Table of Contents

- 📖 Overview
- 🎯 Problem Statement
- 💡 Solution
- ⭐ Project Highlights
- 🏗️ System Architecture
- 📦 Key Features
- 🛠️ Technologies Used
- 📥 Installation
- ⚙️ Environment Variables
- 🏃 Running the Application
- 💾 Database
- 🔒 Security Features
- 📂 Folder Structure
- 🧪 Testing
- Screenshots
- 🗺️ Future Improvements
- 👥 Contributors

---

# Overview

**Friday-ERP** is a full-stack business management system built with Python and SQLite. It runs as a local web app and can also be launched from a Windows desktop shortcut. The interface supports Arabic (RTL) and English (LTR), with Dark and Light themes.

- `app/` holds the server, routes, pages, services and static assets.
- `scripts/` holds the desktop launcher and stop scripts.
- `tests/` holds the regression and end-to-end tests.
- `assets/` holds the app icons.

---

# Problem Statement

Small and mid-size trading companies often run on spreadsheets and paper:
- **Scattered data:** sales, stock, debts and payroll live in different files.
- **No stock control:** expiry dates and batches are tracked by hand.
- **No audit trail:** it is hard to see who changed an invoice or why.
- **Costly software:** most ERPs are too heavy or too expensive to set up.

---

# Solution

Friday-ERP puts the daily operation in one lightweight system:
- **Sales and purchasing:** POS, invoices, returns, collections and supplier payments.
- **Inventory:** FEFO batch tracking, barcode and QR scanning, stock adjustments.
- **People:** attendance, shifts, payroll, tasks and team chat.
- **Safety net:** an Undo and Recovery Center with a full activity log.

---

# Project Highlights

* 🌐 **Bilingual UI:** Arabic (RTL) and English (LTR), Dark and Light themes.
* ⚡ **Lightweight stack:** Python standard-library web server and SQLite (WAL), plus three required packages (`argon2-cffi`, `cryptography`, `python-dotenv`).
* 🔎 **Global smart search:** press `Ctrl+K` to search invoices, products, clients, employees and more.
* ♻️ **Undo and Recovery:** before/after comparison, safe undo and a recycle bin.
* 🛡️ **Built-in security controls:** Argon2id password hashing, encrypted settings, login lockout and API rate limiting.

---

# System Architecture

```mermaid
graph TD
    Browser["💻 Browser / Desktop Shortcut"] --> Server["🐍 Python HTTP Server (app/main.py)"]
    Server --> Routes["🛣️ Routes and Pages"]
    Routes --> Services["⚙️ Services (audit, reminders, recovery)"]
    Services --> DB[("🗄️ SQLite (WAL)")]
    Server --> Static["🎨 Static assets (CSS / JS / PWA)"]
```

---

# Key Features

| Module | Description |
| :--- | :--- |
| Dashboard | KPI cards, sales vs. expenses chart, alerts, best sellers. |
| POS and Invoices | Fast checkout, sales and purchase invoices, returns, A4 print. |
| Products and Inventory | Wholesale/retail prices, units, EAN-13 and QR codes, FEFO batches. |
| Clients and Suppliers | Customer 360° view, debts, statements, reminders (WhatsApp, email, webhook). |
| HR | Employees, attendance, shifts, payroll, self-service portal. |
| Tasks | Kanban board, subtasks, attachments, comments. |
| Team Chat | Direct messages, groups, voice notes, live updates. |
| Knowledge Base | Versioned policies with read acknowledgement. |
| Analytics | Profit, margins, forecasting, "Ask Your Business". |
| Recovery Center | Operation history, undo, recycle bin. |

---

# Technologies Used

- **Backend:** Python 3.14 (tested version), `http.server`, `sqlite3`
- **Frontend:** server-rendered HTML, CSS, vanilla JavaScript, PWA manifest
- **Required packages:** `argon2-cffi`, `cryptography` (Fernet), `python-dotenv`
- **Optional:** `pillow` (avatar upload and icon script), `requests` (tests)

---

# Installation

```bash
git clone https://github.com/youssefgomaa20/Friday-ERP.git
cd Friday-ERP
pip install argon2-cffi cryptography python-dotenv pillow requests
cp .env.example .env
# set FRIDAY_INITIAL_ADMIN_PASS in .env (see below)
```

---

# Environment Variables

Copy `.env.example` to `.env` and set strong values. Never commit `.env`.

| Variable | Purpose |
| :--- | :--- |
| `FRIDAY_MASTER_KEY` | Encrypts sensitive settings in the database. |
| `FRIDAY_APP_SECRET` | Signs sessions and QR codes. |
| `FRIDAY_INITIAL_ADMIN_PASS` | Password for the first `admin` user. Required on a brand-new database: without it no user is created and you cannot log in. Minimum 8 characters. |
| `FRIDAY_HOST` / `FRIDAY_PORT` | Bind address and port (default `127.0.0.1:8080`). |
| `FRIDAY_SMTP_*` | Optional email reminder settings. |
| `FRIDAY_WEBHOOK_URL` | Optional webhook for reminders. |

---

# Running the Application

```bash
python app/main.py
```

Open `http://localhost:8080` and sign in as `admin` with the password you set in `FRIDAY_INITIAL_ADMIN_PASS`. There is no built-in default password. Change it after first login. On Windows you can also run `create_desktop_shortcut.ps1` and use the desktop shortcut.

---

# Database

SQLite is created automatically in `data/` on first run. The `data/` folder is git-ignored and is never published.

---

# Security Features

- Argon2id password hashing
- Encrypted SMTP password and app secret (Fernet)
- Login lockout and API rate limiting
- Role-based access (covered by the regression tests)
- Activity log with before/after diffs

This is a small self-hosted app. Review the configuration before exposing it to the internet.

---

# Folder Structure

```text
Friday-ERP/
├── app/            # server, routes, pages, services, static files
├── assets/         # icons
├── scripts/        # launcher and stop scripts
├── tests/          # regression and E2E tests
├── .env.example
├── PROJECT_DOCUMENTATION.md
└── README.md
```

---

# Testing

```bash
python tests/test_erp_full.py
```

Tests run on temporary copies of the database. Note: the test scripts currently contain a hardcoded Windows path (`F:\company-system`) and expect an existing `data/company.db`. Edit `ROOT` at the top of each test file and start the app once so the database exists.

---

# Screenshots

All screenshots use synthetic demo data.

### Login

*Sign-in screen with an Admin and Employee role picker.*

![Login](screenshots/01-login.png)

### Dashboard

*Sales, profit, stock and debt overview with charts, shown in the dark theme.*

![Dashboard](screenshots/02-dashboard.png)

### Dashboard (Light Theme)

*The same dashboard in the light theme.*

![Dashboard (Light Theme)](screenshots/03-dashboard-light.png)

### Dashboard (Arabic)

*The dashboard in Arabic with right-to-left layout.*

![Dashboard (Arabic)](screenshots/04-dashboard-arabic.png)

### Quick Sale (POS)

*Quick sale screen with a product grid showing stock, a cart, payment method and a Complete sale button.*

![Quick Sale (POS)](screenshots/05-quick-sale-pos.png)

### New Sales Invoice

*New sales invoice form with client, price type, item lines, discount, tax, paid amount and totals.*

![New Sales Invoice](screenshots/06-new-sales-invoice.png)

### Invoices

*Invoice list with sales and purchase filters, status, totals, paid and remaining amounts.*

![Invoices](screenshots/07-invoices.png)

### Invoice Details

*One finalized invoice with invoice and customer information, payment status and a printable layout with QR code.*

![Invoice Details](screenshots/08-invoice-details.png)

### Products and Inventory

*Product cards with category, unit, retail price, stock and low-stock flags.*

![Products and Inventory](screenshots/09-products-inventory.png)

### Product Details

*Product details with cost, retail and wholesale price, stock level, barcode and QR code.*

![Product Details](screenshots/10-product-details.png)

### Clients

*Client list with wholesale or retail type, phone numbers and outstanding debt.*

![Clients](screenshots/11-clients.png)

### Client Profile (360)

*Total purchases, order count, average order and outstanding balance, with quick actions.*

![Client Profile (360)](screenshots/12-client-360.png)

### Suppliers

*Supplier list with company, phone and the amount owed to each supplier.*

![Suppliers](screenshots/13-suppliers.png)

### Debt Reminders

*Overdue client debts, with channel status for WhatsApp, email and webhook.*

![Debt Reminders](screenshots/14-debt-reminders.png)

### Expenses

*Expense entry form, current-month total and a list of expenses.*

![Expenses](screenshots/15-expenses.png)

### Tasks

*Task management with a new-task form, completion counters and a Kanban board by status.*

![Tasks](screenshots/16-tasks.png)

### Employees

*Employee list with job title, phone, monthly salary and total paid, plus a statement action.*

![Employees](screenshots/17-employees.png)

### Employee Performance

*Monthly employee ranking with sales, invoices, collections, task completion, attendance and a performance score.*

![Employee Performance](screenshots/18-employee-performance.png)

### Reports

*Reports for a chosen day, week or month: sales, gross profit, expenses, net profit, top products and top clients.*

![Reports](screenshots/19-reports.png)

### Analytics

*Sales forecast, average daily sales and best sales day, with sales versus expenses and daily sales trend charts.*

![Analytics](screenshots/20-analytics.png)

### Users and Permissions

*Add-user form with role and per-module permission checkboxes.*

![Users and Permissions](screenshots/21-users-permissions.png)

### Team Chat

*Team chat with conversations, a group and announcement option, and message history.*

![Team Chat](screenshots/22-team-chat.png)

### Price Catalog

*Product price catalog with search, category filters and prices.*

![Price Catalog](screenshots/23-price-catalog.png)

### Knowledge Base

*Knowledge base with forms to publish articles and add categories, and a list of policies and procedures.*

![Knowledge Base](screenshots/24-knowledge-base.png)

### Attendance

*Clock in and clock out, an attendance correction request form, and a log of working hours.*

![Attendance](screenshots/25-attendance.png)

### Shift Scheduling

*Shift creation, shift assignment to employees and the list of defined shifts and assignments.*

![Shift Scheduling](screenshots/26-shift-scheduling.png)

### Goals and KPIs

*Form to add monthly or quarterly goals, a goals and KPIs table and performance criteria by role.*

![Goals and KPIs](screenshots/27-goals-kpis.png)

### Employee Requests

*Form to submit leave or salary-advance requests, with a list of requests and their review status.*

![Employee Requests](screenshots/28-employee-requests.png)

### Collections and Payments

*List of payments collected from clients and paid to suppliers, with actions to collect from a client or pay a supplier.*

![Collections and Payments](screenshots/29-collections-payments.png)

### Trash Bin

*Deleted records with module, type, who deleted them and when, with Restore and Permanent Delete actions.*

![Trash Bin](screenshots/30-trash-bin.png)

### Undo and Recovery Center

*Operation history with time, user, record and status, each with Undo and Details actions.*

![Undo and Recovery Center](screenshots/31-undo-recovery.png)

---

# Future Improvements

- Make test paths relative to the repository
- Docker setup
- PostgreSQL option
- Mobile app
- More reports and exports

---

# Contributors

- [Youssef Gomaa](https://github.com/youssefgomaa20)
