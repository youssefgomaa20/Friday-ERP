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

# Future Improvements

- Make test paths relative to the repository
- Docker setup
- PostgreSQL option
- Mobile app
- More reports and exports

---

# Contributors

- [Youssef Gomaa](https://github.com/youssefgomaa20)
