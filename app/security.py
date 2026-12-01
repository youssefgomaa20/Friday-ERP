# -*- coding: utf-8 -*-
"""Security utilities: Argon2id password hashing, secret encryption, CSRF, rate limiting, SSRF & redirect guards."""
import os
import re
import hmac
import time
import base64
import hashlib
import secrets
import socket
import ipaddress
import threading
import urllib.parse

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, InvalidHashError
from cryptography.fernet import Fernet, InvalidToken

import config

# Argon2id password hasher (OWASP recommended algorithm)
_PH = PasswordHasher(time_cost=2, memory_cost=65536, parallelism=2, hash_len=32, salt_len=16)

_KEY_LOCK = threading.Lock()
_CACHED_FERNET = None
_CACHED_KEY_PATH = None


def legacy_pbkdf2_hash(pw, salt):
    return hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), (salt or "").encode("utf-8"), 60000).hex()


def hash_password(pw):
    return _PH.hash(pw)


def verify_password(stored_hash, salt, pw):
    """Returns (is_valid, needs_rehash_to_argon2id). Backward-compatible with PBKDF2-SHA256."""
    if not stored_hash or pw is None:
        return False, False
    if stored_hash.startswith("$argon2"):
        try:
            _PH.verify(stored_hash, pw)
            return True, _PH.check_needs_rehash(stored_hash)
        except (VerifyMismatchError, InvalidHashError):
            return False, False
    calc = legacy_pbkdf2_hash(pw, salt)
    if hmac.compare_digest(calc, stored_hash):
        return True, True
    return False, False


def validate_password_strength(pw):
    if not pw or len(pw) < 8:
        return "كلمة السر يجب أن تكون 8 أحرف على الأقل"
    if len(pw) > 128:
        return "كلمة السر طويلة جداً"
    return ""


def _derive_fernet_key(raw):
    digest = hashlib.sha256(raw.encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest)


def _get_fernet():
    global _CACHED_FERNET, _CACHED_KEY_PATH
    with _KEY_LOCK:
        env_key = (os.environ.get("FRIDAY_MASTER_KEY") or "").strip()
        if env_key:
            try:
                _CACHED_FERNET = Fernet(env_key.encode("utf-8"))
                return _CACHED_FERNET
            except Exception:
                _CACHED_FERNET = Fernet(_derive_fernet_key(env_key))
                return _CACHED_FERNET
        key_path = os.path.join(config.DATA_DIR, ".master.key")
        if _CACHED_FERNET is not None and _CACHED_KEY_PATH == key_path:
            return _CACHED_FERNET
        os.makedirs(config.DATA_DIR, exist_ok=True)
        if os.path.isfile(key_path):
            with open(key_path, "rb") as fp:
                key_bytes = fp.read().strip()
        else:
            key_bytes = Fernet.generate_key()
            tmp_p = key_path + ".tmp"
            with open(tmp_p, "wb") as fp:
                fp.write(key_bytes)
            try:
                os.chmod(tmp_p, 0o600)
            except OSError:
                pass
            os.replace(tmp_p, key_path)
        _CACHED_FERNET = Fernet(key_bytes)
        _CACHED_KEY_PATH = key_path
        return _CACHED_FERNET


def encrypt_secret(plaintext):
    if not plaintext:
        return ""
    if plaintext.startswith("enc:v1:"):
        return plaintext
    token = _get_fernet().encrypt(plaintext.encode("utf-8")).decode("ascii")
    return "enc:v1:" + token


def decrypt_secret(stored):
    if not stored:
        return ""
    if not stored.startswith("enc:v1:"):
        return stored
    try:
        return _get_fernet().decrypt(stored[7:].encode("ascii")).decode("utf-8")
    except (InvalidToken, Exception):
        return ""


def reset_key_cache():
    global _CACHED_FERNET, _CACHED_KEY_PATH
    with _KEY_LOCK:
        _CACHED_FERNET = None
        _CACHED_KEY_PATH = None


# ---------- Signed Pre-Auth CSRF Tokens & Comparison ----------
def make_signed_token(secret, purpose, ttl_sec=3600):
    nonce = secrets.token_urlsafe(16)
    exp = int(time.time()) + int(ttl_sec)
    payload = f"{purpose}:{exp}:{nonce}"
    sig = hmac.new(secret.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()[:24]
    return f"{payload}:{sig}"


def verify_signed_token(secret, purpose, token):
    if not token or not secret:
        return False
    parts = str(token).split(":")
    if len(parts) != 4 or parts[0] != purpose:
        return False
    try:
        exp = int(parts[1])
    except ValueError:
        return False
    if exp < int(time.time()):
        return False
    payload = f"{parts[0]}:{parts[1]}:{parts[2]}"
    expected = hmac.new(secret.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()[:24]
    return hmac.compare_digest(expected, parts[3])


def constant_time_eq(a, b):
    if not a or not b:
        return False
    return hmac.compare_digest(str(a), str(b))


# ---------- Rate Limiting & Login Lockout ----------
class RateLimiter:
    def __init__(self):
        self._lock = threading.Lock()
        self._buckets = {}
        self._login_fails = {}
        self._lockouts = {}

    def check_rate(self, key, limit, window_sec):
        now_t = time.time()
        with self._lock:
            hits = [t for t in self._buckets.get(key, []) if t > now_t - window_sec]
            if len(hits) >= limit:
                self._buckets[key] = hits
                return False, max(1, int(hits[0] + window_sec - now_t))
            hits.append(now_t)
            self._buckets[key] = hits
            return True, 0

    def is_login_locked(self, username, ip):
        now_t = time.time()
        ukey = f"u:{(username or '').lower()}"
        ikey = f"ip:{ip or ''}"
        with self._lock:
            for k in (ukey, ikey):
                until = self._lockouts.get(k, 0)
                if until > now_t:
                    return True, int(until - now_t)
                elif until:
                    self._lockouts.pop(k, None)
        return False, 0

    def record_login_failure(self, username, ip, max_fails, lockout_sec):
        now_t = time.time()
        window = 900
        locked_now = False
        with self._lock:
            for k, mult in ((f"u:{(username or '').lower()}", 1), (f"ip:{ip or ''}", 2)):
                fails = [t for t in self._login_fails.get(k, []) if t > now_t - window]
                fails.append(now_t)
                self._login_fails[k] = fails
                if len(fails) >= max_fails * mult:
                    self._lockouts[k] = now_t + lockout_sec
                    locked_now = True
        return locked_now

    def clear_login_failures(self, username, ip):
        with self._lock:
            self._login_fails.pop(f"u:{(username or '').lower()}", None)
            self._lockouts.pop(f"u:{(username or '').lower()}", None)


LIMITER = RateLimiter()


# ---------- Redirect, SSRF & CORS Validators ----------
def is_safe_redirect(target):
    if not target or not isinstance(target, str):
        return False
    t = target.strip()
    if any(ch in t for ch in ("\r", "\n", "\x00")):
        return False
    if not t.startswith("/") or t.startswith("//") or t.startswith("/\\"):
        return False
    parsed = urllib.parse.urlparse(t)
    return parsed.scheme == "" and parsed.netloc == ""


def _is_forbidden_ip(ip_obj):
    return (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    )


def is_safe_webhook_url(url, allow_private=None):
    if allow_private is None:
        allow_private = config.ALLOW_PRIVATE_WEBHOOKS
    if not url or not isinstance(url, str):
        return False, "رابط غير صالح"
    u = url.strip()
    parsed = urllib.parse.urlparse(u)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return False, "يُسمح فقط بروابط http/https صالحة"
    if allow_private:
        return True, ""
    host = parsed.hostname.strip("[]")
    if host.lower() in ("localhost", "localhost.localdomain"):
        return False, "محظور أمنياً: لا يمكن الاتصال بعناوين محلية (SSRF protection)"
    try:
        ip_literal = ipaddress.ip_address(host)
        if _is_forbidden_ip(ip_literal):
            return False, "محظور أمنياً: عنوان IP خاص أو محلي غير مسموح به"
        return True, ""
    except ValueError:
        pass
    try:
        infos = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM)
    except OSError:
        return False, "تعذر التحقق من اسم النطاق للـ Webhook"
    for fam, _, _, _, sockaddr in infos:
        ip_s = sockaddr[0].split("%")[0]
        try:
            ip_obj = ipaddress.ip_address(ip_s)
            if _is_forbidden_ip(ip_obj):
                return False, "محظور أمنياً: النطاق يشير إلى عنوان شبكي داخلي أو محلي"
        except ValueError:
            return False, "عنوان شبكة غير صالح"
    return True, ""


def default_security_headers(is_html=False):
    hdrs = [
        ("X-Content-Type-Options", "nosniff"),
        ("X-Frame-Options", "DENY"),
        ("Referrer-Policy", "strict-origin-when-cross-origin"),
        ("Permissions-Policy", "camera=(self), microphone=(self), geolocation=()"),
    ]
    if is_html:
        hdrs.append((
            "Content-Security-Policy",
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: blob:; "
            "media-src 'self' blob:; "
            "connect-src 'self'; "
            "object-src 'none'; "
            "frame-ancestors 'none'; "
            "base-uri 'self'; "
            "form-action 'self'"
        ))
        hdrs.append(("Cache-Control", "no-store"))
    return hdrs


def cors_origin_for_request(origin_header):
    if not origin_header:
        return None
    if origin_header in config.ALLOWED_CORS_ORIGINS:
        return origin_header
    return None
