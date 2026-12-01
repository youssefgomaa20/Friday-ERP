# -*- coding: utf-8 -*-
"""Centralized configuration loader with safe defaults and environment variable overrides."""
import os
from dotenv import load_dotenv

APP_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(APP_DIR)

# Load .env if present (never commits or overwrites explicit process environment variables)
load_dotenv(os.path.join(ROOT_DIR, ".env"), override=False)

DATA_DIR = os.environ.get("FRIDAY_DATA_DIR") or os.path.join(ROOT_DIR, "data")
DB_PATH = os.environ.get("FRIDAY_DB_PATH") or os.path.join(DATA_DIR, "company.db")
BACKUP_DIR = os.path.join(DATA_DIR, "backups")
EXPORT_DIR = os.path.join(DATA_DIR, "exports")
CHAT_UPLOAD_DIR = os.path.join(DATA_DIR, "chat_uploads")
AVATAR_DIR = os.path.join(DATA_DIR, "avatars")
PRODUCT_IMG_DIR = os.path.join(DATA_DIR, "product_images")
DOCS_UPLOAD_DIR = os.path.join(DATA_DIR, "erp_uploads")
LOG_DIR = os.environ.get("FRIDAY_LOG_DIR") or os.path.join(ROOT_DIR, "logs")

HOST = os.environ.get("FRIDAY_HOST") or "127.0.0.1"
PORT = int(os.environ.get("FRIDAY_PORT") or os.environ.get("PORT") or "8080")
DEBUG = (os.environ.get("FRIDAY_DEBUG") or "").strip().lower() in ("1", "true", "yes")

SESSION_TTL_SECONDS = max(900, int(os.environ.get("FRIDAY_SESSION_TTL_HOURS") or "12") * 3600)
LOGIN_MAX_FAILURES = max(3, int(os.environ.get("FRIDAY_LOGIN_MAX_FAILURES") or "5"))
LOGIN_LOCKOUT_SECONDS = max(60, int(os.environ.get("FRIDAY_LOGIN_LOCKOUT_SECONDS") or "300"))
API_RATE_LIMIT = max(30, int(os.environ.get("FRIDAY_API_RATE_LIMIT") or "240"))
API_RATE_WINDOW = max(10, int(os.environ.get("FRIDAY_API_RATE_WINDOW") or "60"))
AUTH_RATE_LIMIT = max(5, int(os.environ.get("FRIDAY_AUTH_RATE_LIMIT") or "20"))

ALLOWED_CORS_ORIGINS = [
    o.strip() for o in (os.environ.get("FRIDAY_ALLOWED_ORIGINS") or "").split(",") if o.strip()
]
ALLOW_PRIVATE_WEBHOOKS = (os.environ.get("FRIDAY_ALLOW_PRIVATE_WEBHOOKS") or "").strip().lower() in ("1", "true", "yes")

INITIAL_ADMIN_PASS = (os.environ.get("FRIDAY_INITIAL_ADMIN_PASS") or "").strip()
ENV_APP_SECRET = (os.environ.get("FRIDAY_APP_SECRET") or "").strip()
ENV_SMTP_HOST = (os.environ.get("FRIDAY_SMTP_HOST") or "").strip()
ENV_SMTP_PORT = (os.environ.get("FRIDAY_SMTP_PORT") or "").strip()
ENV_SMTP_USER = (os.environ.get("FRIDAY_SMTP_USER") or "").strip()
ENV_SMTP_PASS = (os.environ.get("FRIDAY_SMTP_PASS") or "").strip()
ENV_SMTP_FROM = (os.environ.get("FRIDAY_SMTP_FROM") or "").strip()
ENV_WEBHOOK_URL = (os.environ.get("FRIDAY_WEBHOOK_URL") or "").strip()
