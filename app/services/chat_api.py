# -*- coding: utf-8 -*-
"""Advanced Internal Chat & User Profile Avatar APIs."""
import os, io, json, secrets, zipfile, urllib.parse, hashlib
import db
from db import (
    now_sec, CHAT_UPLOAD_DIR, AVATAR_DIR, can,
)

ALLOWED_IMG_MIME = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/webp": ".webp",
    "image/gif": ".gif",
}
ALLOWED_AUDIO_MIME = {
    "audio/webm": ".webm",
    "video/webm": ".webm",
    "audio/ogg": ".ogg",
    "application/ogg": ".ogg",
    "audio/wav": ".wav",
    "audio/x-wav": ".wav",
    "audio/mp4": ".m4a",
    "audio/mpeg": ".mp3",
}
ALLOWED_DOC_EXTS = {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".txt", ".csv", ".zip"}
_DANGEROUS_ZIP_EXTS = {
    ".exe", ".bat", ".cmd", ".ps1", ".vbs", ".vbe", ".js", ".jse",
    ".msi", ".scr", ".com", ".pif", ".hta", ".sh", ".dll",
}

def fnum(v, d=0.0):
    try:
        return float(str(v).replace(",", "")) if v not in (None, "") else d
    except (TypeError, ValueError):
        return d

def detect_audio_mime(data):
    if data.startswith(b"\x1a\x45\xdf\xa3"):
        return "audio/webm"
    if data.startswith(b"OggS"):
        return "audio/ogg"
    if data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return "audio/wav"
    if len(data) >= 12 and data[4:8] == b"ftyp":
        return "audio/mp4"
    if data.startswith(b"ID3") or (len(data) > 2 and data[0] == 0xff and (data[1] & 0xe0) == 0xe0):
        return "audio/mpeg"
    return None

def detect_image_mime(data):
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"GIF87a") or data.startswith(b"GIF89a"):
        return "image/gif"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None

def _validate_zip_package(data):
    if not (data.startswith(b"PK\x03\x04") or data.startswith(b"PK\x05\x06")):
        return None, "محتوى الملف لا يطابق صيغة ZIP/Office صالحة"
    try:
        with zipfile.ZipFile(io.BytesIO(data), "r") as zf:
            infos = zf.infolist()
            if len(infos) > 500:
                return None, "الأرشيف يحتوي على عدد ملفات أكبر من المسموح"
            total_uncomp = 0
            names = []
            for info in infos:
                fn = info.filename
                if fn.startswith(("/", "\\")) or ".." in fn.replace("\\", "/").split("/"):
                    return None, "مسار غير آمن داخل الملف المضغوط"
                total_uncomp += max(0, info.file_size)
                if total_uncomp > 100 * 1024 * 1024:
                    return None, "الحجم غير المضغوط يتجاوز الحد الآمن"
                names.append(fn)
            return names, None
    except zipfile.BadZipFile:
        return None, "ملف مضغوط غير صالح أو تالف"

def validate_chat_file(filename, data):
    ext = os.path.splitext((filename or "").strip())[1].lower()
    if len(data) > 20 * 1024 * 1024:
        return None, None, "حجم الملف أكبر من الحد المسموح (20 ميجابايت)"
    if len(data) == 0:
        return None, None, "الملف فارغ"
    img_m = detect_image_mime(data)
    if img_m:
        return img_m, ALLOWED_IMG_MIME[img_m], None
    aud_m = detect_audio_mime(data)
    if aud_m and ext in (".webm", ".ogg", ".wav", ".m4a", ".mp3", ".mp4"):
        return aud_m, ALLOWED_AUDIO_MIME[aud_m], None
    if ext not in ALLOWED_DOC_EXTS:
        return None, None, "صيغة الملف غير مدعومة"
    if ext == ".pdf":
        if b"%PDF-" not in data[:1024]:
            return None, None, "محتوى الملف لا يطابق صيغة PDF صالحة"
        return "application/pdf", ".pdf", None
    if ext in (".docx", ".xlsx", ".zip"):
        names, err = _validate_zip_package(data)
        if err:
            return None, None, err
        name_set = set(names)
        if ext == ".docx":
            if "[Content_Types].xml" not in name_set or not any(n.startswith("word/") for n in names):
                return None, None, "محتوى الملف لا يطابق مستند DOCX صالح"
            return "application/vnd.openxmlformats-officedocument.wordprocessingml.document", ".docx", None
        if ext == ".xlsx":
            if "[Content_Types].xml" not in name_set or not any(n.startswith("xl/") for n in names):
                return None, None, "محتوى الملف لا يطابق ملف Excel XLSX صالح"
            return "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", ".xlsx", None
        for n in names:
            if os.path.splitext(n.lower())[1] in _DANGEROUS_ZIP_EXTS:
                return None, None, "يحتوي الملف المضغوط على ملفات تنفيذية غير مسموحة"
        return "application/zip", ".zip", None
    if ext in (".doc", ".xls"):
        if not data.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
            return None, None, "محتوى الملف لا يطابق صيغة Office صالحة"
        return ("application/msword" if ext == ".doc" else "application/vnd.ms-excel"), ext, None
    if ext in (".txt", ".csv"):
        if b"\x00" in data[:8192] and not (data.startswith(b"\xff\xfe") or data.startswith(b"\xfe\xff")):
            return None, None, "الملف النصي يحتوي على بيانات ثنائية غير صالحة"
        sample = data[:16384]
        decoded = None
        for enc in ("utf-8-sig", "utf-8", "utf-16", "cp1256", "latin-1"):
            try:
                decoded = sample.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        if decoded is None:
            return None, None, "تعذر قراءة الملف النصي"
        ctrl = sum(1 for ch in decoded if ord(ch) < 32 and ch not in "\t\r\n")
        if decoded and (ctrl / len(decoded)) > 0.03:
            return None, None, "الملف يحتوي على بيانات ثنائية غير صالحة"
        return ("text/csv; charset=utf-8" if ext == ".csv" else "text/plain; charset=utf-8"), ext, None
    return None, None, "صيغة الملف غير مدعومة"

def parse_multipart(content_type, body_bytes):
    fields = {}
    files = {}
    if not content_type or "boundary=" not in content_type:
        return fields, files
    bpart = content_type.split("boundary=", 1)[1].strip()
    if ";" in bpart:
        bpart = bpart.split(";", 1)[0].strip()
    bpart = bpart.strip('"')
    boundary = ("--" + bpart).encode("latin-1")
    for part in body_bytes.split(boundary)[1:]:
        if part.startswith(b"--"):
            break
        if part.startswith(b"\r\n"):
            part = part[2:]
        elif part.startswith(b"\n"):
            part = part[1:]
        sep = b"\r\n\r\n" if b"\r\n\r\n" in part else (b"\n\n" if b"\n\n" in part else None)
        if not sep:
            continue
        raw_hdr, payload = part.split(sep, 1)
        if payload.endswith(b"\r\n"):
            payload = payload[:-2]
        elif payload.endswith(b"\n"):
            payload = payload[:-1]
        hdr_text = raw_hdr.decode("utf-8", errors="replace")
        disp = ""
        ctype = "application/octet-stream"
        for line in hdr_text.splitlines():
            low = line.lower()
            if low.startswith("content-disposition:"):
                disp = line
            elif low.startswith("content-type:"):
                ctype = line.split(":", 1)[1].strip().split(";", 1)[0].strip().lower()
        name = ""
        filename = None
        for seg in disp.split(";"):
            seg = seg.strip()
            if seg.startswith("name="):
                name = seg[5:].strip().strip('"')
            elif seg.startswith("filename*="):
                raw_fn = seg[10:].strip().strip('"')
                if "''" in raw_fn:
                    raw_fn = raw_fn.split("''", 1)[1]
                filename = urllib.parse.unquote(raw_fn)
            elif seg.startswith("filename=") and filename is None:
                filename = seg[9:].strip().strip('"')
        if not name:
            continue
        if filename is not None:
            clean_fn = filename.replace("\\", "/").rsplit("/", 1)[-1]
            files[name] = {"filename": clean_fn, "content_type": ctype, "data": payload}
        else:
            fields.setdefault(name, []).append(payload.decode("utf-8", errors="replace"))
    return fields, files

def _avatar_svg(name, uid):
    palette = [
        ("#0ea5e9", "#6366f1"), ("#22c55e", "#0ea5e9"), ("#8b5cf6", "#ec4899"),
        ("#f59e0b", "#ef4444"), ("#14b8a6", "#3b82f6"), ("#6366f1", "#22d3ee"),
    ]
    c1, c2 = palette[int(uid or 0) % len(palette)]
    ch = (name or "?").strip()[:1].upper()
    from html import escape as hesc
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">'
        f'<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0%" stop-color="{c1}"/><stop offset="100%" stop-color="{c2}"/></linearGradient></defs>'
        f'<rect width="120" height="120" rx="34" fill="url(#g)"/>'
        f'<text x="60" y="75" text-anchor="middle" font-family="Segoe UI,Tahoma,Arial,sans-serif" '
        f'font-size="52" font-weight="800" fill="#ffffff">{hesc(ch)}</text></svg>'
    )
    return svg.encode("utf-8")

def _avatar_url(uid, av_name):
    if av_name:
        return f"/api/users/{uid}/avatar?v={urllib.parse.quote(av_name[:12])}"
    return f"/api/users/{uid}/avatar"

def handle_avatar_get(h, con, u, target_uid):
    row = con.execute("""
        SELECT u.id, u.username, COALESCE(u.avatar,'') AS avatar,
               COALESCE(NULLIF(u.display_name,''), NULLIF((SELECT e.name FROM employees e WHERE e.user_id=u.id AND e.active=1 ORDER BY e.id DESC LIMIT 1),''), u.username) AS disp
        FROM users u WHERE u.id=?
    """, (target_uid,)).fetchone()
    if not row:
        h.send_html("not found", 404); return
    av = (row["avatar"] or "").strip()
    if av:
        fpath = os.path.join(AVATAR_DIR, os.path.basename(av))
        if os.path.isfile(fpath):
            with open(fpath, "rb") as fp:
                b = fp.read()
            etag = f'"{os.path.basename(av)}"'
            if h.headers.get("If-None-Match") == etag:
                h.send_response(304); h.send_header("ETag", etag); h.end_headers(); return
            h.send_response(200)
            h.send_header("Content-Type", "image/webp")
            h.send_header("ETag", etag)
            h.send_header("Cache-Control", "public, max-age=86400")
            h.send_header("X-Content-Type-Options", "nosniff")
            h.send_header("Content-Length", str(len(b)))
            h.end_headers()
            h.wfile.write(b)
            return
    svg = _avatar_svg(row["disp"], target_uid)
    etag = f'"svg-{target_uid}-{hashlib.md5(svg).hexdigest()[:8]}"'
    if h.headers.get("If-None-Match") == etag:
        h.send_response(304); h.send_header("ETag", etag); h.end_headers(); return
    h.send_response(200)
    h.send_header("Content-Type", "image/svg+xml; charset=utf-8")
    h.send_header("ETag", etag)
    h.send_header("Cache-Control", "no-cache")
    h.send_header("X-Content-Type-Options", "nosniff")
    h.send_header("Content-Length", str(len(svg)))
    h.end_headers()
    h.wfile.write(svg)

def handle_profile_avatar_post(h, con, u, target_uid=None, sessions_cache=None):
    uid = target_uid if (target_uid and can(u, "users")) else u["id"]
    ctype = h.headers.get("Content-Type", "")
    raw = h._read_body(8 * 1024 * 1024)
    if getattr(h, "_body_too_large", False):
        h.send_json({"ok": False, "error": "حجم الصورة كبير جداً"}, 413); return
    action = "upload"
    file_bytes = b""
    if "multipart/form-data" in ctype:
        fields, files = parse_multipart(ctype, raw)
        action = (fields.get("action", ["upload"])[0] or "upload").strip()
        up = files.get("avatar") or files.get("file")
        if up:
            file_bytes = up["data"]
    else:
        try:
            jd = json.loads(raw.decode("utf-8")) if raw else {}
        except ValueError:
            jd = {}
        action = (jd.get("action") or "upload").strip()

    row = con.execute("SELECT id, username, COALESCE(avatar,'') AS avatar FROM users WHERE id=?", (uid,)).fetchone()
    if not row:
        h.send_json({"ok": False, "error": "المستخدم غير موجود"}, 404); return
    old_av = row["avatar"] or ""

    if action == "remove":
        if old_av:
            try: os.remove(os.path.join(AVATAR_DIR, os.path.basename(old_av)))
            except OSError: pass
        con.execute("UPDATE users SET avatar='' WHERE id=?", (uid,))
        db.log(con, u["username"], "حذف صورة الملف الشخصي", row["username"], module="profile",
               record_type="user", record_id=uid, old_values={"avatar": old_av}, new_values={"avatar": ""})
        con.commit()
        if sessions_cache is not None:
            for k in [k for k, v in list(sessions_cache.items()) if v and v.get("id") == uid]:
                sessions_cache.pop(k, None)
        db.push_event("users_updated")
        h.send_json({"ok": True, "avatar_url": _avatar_url(uid, "")}); return

    fname, err = db.save_avatar_image(file_bytes)
    if err:
        h.send_json({"ok": False, "error": err}, 400); return
    if old_av:
        try: os.remove(os.path.join(AVATAR_DIR, os.path.basename(old_av)))
        except OSError: pass
    con.execute("UPDATE users SET avatar=? WHERE id=?", (fname, uid))
    db.log(con, u["username"], "تحديث صورة الملف الشخصي", row["username"], module="profile",
           record_type="user", record_id=uid, old_values={"avatar": old_av}, new_values={"avatar": fname})
    con.commit()
    if sessions_cache is not None:
        for k in [k for k, v in list(sessions_cache.items()) if v and v.get("id") == uid]:
            sessions_cache.pop(k, None)
    db.push_event("users_updated")
    h.send_json({"ok": True, "avatar": fname, "avatar_url": _avatar_url(uid, fname)})

def handle_chat_bootstrap(h, con, u):
    uid = u["id"]
    users_rows = con.execute("""
        SELECT u.id, u.username, u.role, COALESCE(u.avatar,'') AS avatar, up.last_seen_at,
               COALESCE(NULLIF(u.display_name,''), NULLIF((SELECT e.name FROM employees e WHERE e.user_id=u.id AND e.active=1 ORDER BY e.id DESC LIMIT 1),''), u.username) AS display_name,
               COALESCE((SELECT e.department FROM employees e WHERE e.user_id=u.id AND e.active=1 ORDER BY e.id DESC LIMIT 1), '') AS department
        FROM users u
        LEFT JOIN user_presence up ON up.user_id=u.id
        ORDER BY u.role='admin' DESC, display_name
    """).fetchall()
    users_list = [{
        "id": r["id"], "username": r["username"], "display_name": r["display_name"],
        "role": r["role"], "department": r["department"],
        "avatar": r["avatar"], "avatar_url": _avatar_url(r["id"], r["avatar"]),
        "online": db.is_user_online(r["last_seen_at"], user_id=r["id"]),
    } for r in users_rows]

    convs = con.execute("""
        SELECT c.*, cp.last_read_message_id AS my_last_read, cp.role AS my_conv_role,
               COALESCE(cus.pinned, 0) AS pinned,
               COALESCE(cus.hidden_before_msg_id, 0) AS hidden_before
        FROM conversations c
        JOIN conversation_participants cp ON cp.conversation_id=c.id AND cp.user_id=?
        LEFT JOIN conversation_user_state cus ON cus.conversation_id=c.id AND cus.user_id=?
        WHERE COALESCE(c.deleted_for_all, 0)=0
        ORDER BY COALESCE(cus.pinned, 0) DESC, c.updated_at DESC, c.id DESC
    """, (uid, uid)).fetchall()
    conv_ids = [c["id"] for c in convs]
    parts_map = {}
    last_map = {}
    unread_map = {}
    if conv_ids:
        ph = ",".join("?" * len(conv_ids))
        for p in con.execute(f"""
            SELECT cp.conversation_id, cp.role AS conv_role, u.id, u.username, u.role, COALESCE(u.avatar,'') AS avatar, up.last_seen_at,
                   COALESCE(NULLIF(u.display_name,''), NULLIF((SELECT e.name FROM employees e WHERE e.user_id=u.id AND e.active=1 ORDER BY e.id DESC LIMIT 1),''), u.username) AS display_name
            FROM conversation_participants cp
            JOIN users u ON u.id=cp.user_id
            LEFT JOIN user_presence up ON up.user_id=u.id
            WHERE cp.conversation_id IN ({ph})
        """, conv_ids).fetchall():
            parts_map.setdefault(p["conversation_id"], []).append(p)
        hidden_by_c = {c["id"]: int(c["hidden_before"] or 0) for c in convs}
        for cid_i in conv_ids:
            hb = hidden_by_c.get(cid_i, 0)
            lm = con.execute("""
                SELECT m.id, m.conversation_id, m.msg_type, m.body, COALESCE(m.deleted_for_all,0) AS deleted_for_all,
                       (SELECT file_name FROM message_attachments ma WHERE ma.message_id=m.id LIMIT 1) AS file_name
                FROM messages m
                WHERE m.conversation_id=? AND m.id>?
                  AND NOT EXISTS(SELECT 1 FROM message_user_deletions mud WHERE mud.message_id=m.id AND mud.user_id=?)
                ORDER BY m.id DESC LIMIT 1
            """, (cid_i, hb, uid)).fetchone()
            if lm:
                last_map[cid_i] = lm
        for ur in con.execute(f"""
            SELECT m.conversation_id, COUNT(*) cnt
            FROM messages m
            JOIN conversation_participants cp ON cp.conversation_id=m.conversation_id AND cp.user_id=?
            LEFT JOIN conversation_user_state cus ON cus.conversation_id=m.conversation_id AND cus.user_id=?
            WHERE m.conversation_id IN ({ph}) AND m.sender_id!=?
              AND m.id > MAX(COALESCE(cp.last_read_message_id, 0), COALESCE(cus.hidden_before_msg_id, 0))
              AND COALESCE(m.deleted_for_all, 0)=0
              AND NOT EXISTS(SELECT 1 FROM message_user_deletions mud WHERE mud.message_id=m.id AND mud.user_id=?)
            GROUP BY m.conversation_id
        """, (uid, uid, *conv_ids, uid, uid)).fetchall():
            unread_map[ur["conversation_id"]] = ur["cnt"]

    conv_out = []
    for c in convs:
        cid = c["id"]
        parts_rows = parts_map.get(cid, [])
        others = [p for p in parts_rows if p["id"] != uid]
        other_role = ""
        other_uid = None
        av_url = ""
        if c["kind"] == "direct":
            other = others[0] if others else (parts_rows[0] if parts_rows else None)
            title = other["display_name"] if other else "Chat"
            other_role = other["role"] if other else ""
            other_uid = other["id"] if other else None
            av_url = _avatar_url(other["id"], other["avatar"]) if other else ""
            online = db.is_user_online(other["last_seen_at"], user_id=other["id"]) if other else False
        else:
            title = c["title"] or ("تعميم عام" if c["is_announcement"] else "Group")
            online = any(db.is_user_online(o["last_seen_at"], user_id=o["id"]) for o in others)
        last_m = last_map.get(cid)
        if not last_m and int(c["hidden_before"] or 0) > 0:
            # User cleared/deleted conversation for themselves and no newer message has arrived yet
            continue
        preview = ""
        last_type = ""
        if last_m:
            if last_m["deleted_for_all"]:
                last_type = "deleted"
                preview = "تم حذف هذه الرسالة"
            else:
                last_type = last_m["msg_type"]
                if last_m["msg_type"] == "image":
                    preview = "📷 " + (last_m["body"] or "صورة")
                elif last_m["msg_type"] == "voice":
                    preview = "🎤 رسالة صوتية"
                elif last_m["msg_type"] == "file":
                    preview = "📎 " + (last_m["file_name"] or last_m["body"] or "مستند / ملف")
                else:
                    preview = last_m["body"] or ""
        conv_out.append({
            "id": cid, "kind": c["kind"], "title": title, "online": online,
            "other_user_id": other_uid, "other_role": other_role, "avatar_url": av_url,
            "members_count": len(parts_rows), "preview": preview, "last_msg_type": last_type,
            "updated_at": c["updated_at"], "unread": unread_map.get(cid, 0),
            "pinned": bool(c["pinned"]), "is_announcement": bool(c["is_announcement"]),
            "department": c["department"] or "",
            "can_manage": bool(c["created_by"] == uid or c["my_conv_role"] == "owner" or can(u, "chat_moderate")),
        })
    h.send_json({
        "ok": True,
        "conversations": conv_out,
        "users": users_list,
        "me": {
            "id": uid, "username": u["username"], "display_name": u.get("display_name") or u["username"],
            "avatar_url": _avatar_url(uid, u.get("avatar", "")),
            "can_moderate": can(u, "chat_moderate"),
            "can_announce": can(u, "chat_announce"),
            "can_groups": can(u, "chat_groups"),
        },
    })

def _serialize_msgs(con, cid, uid, rows):
    if not rows:
        return []
    msg_ids = [m["id"] for m in rows]
    ph = ",".join("?" * len(msg_ids))
    att_map = {}
    read_set = set()
    for ar in con.execute(
        f"SELECT id, message_id, file_name, mime_type, file_size, duration_sec FROM message_attachments WHERE message_id IN ({ph})",
        msg_ids).fetchall():
        if ar["message_id"] not in att_map:
            att_map[ar["message_id"]] = {
                "id": ar["id"], "file_name": ar["file_name"],
                "mime_type": ar["mime_type"], "file_size": ar["file_size"],
                "duration_sec": ar["duration_sec"],
            }
    for rr in con.execute(
        f"""SELECT DISTINCT rr.message_id FROM message_read_receipts rr
            JOIN messages m ON m.id=rr.message_id
            WHERE rr.message_id IN ({ph}) AND rr.user_id!=m.sender_id""",
        msg_ids).fetchall():
        read_set.add(rr["message_id"])

    reply_ids = list({m["reply_to_id"] for m in rows if m["reply_to_id"]})
    reply_map = {}
    if reply_ids:
        rph = ",".join("?" * len(reply_ids))
        for rrow in con.execute(f"""
            SELECT m.id, m.msg_type, m.body, COALESCE(m.deleted_for_all,0) AS deleted_for_all,
                   COALESCE(NULLIF(u.display_name,''), NULLIF((SELECT e.name FROM employees e WHERE e.user_id=u.id AND e.active=1 ORDER BY e.id DESC LIMIT 1),''), u.username) AS sender_name
            FROM messages m JOIN users u ON u.id=m.sender_id
            WHERE m.id IN ({rph})
        """, reply_ids).fetchall():
            reply_map[rrow["id"]] = {
                "id": rrow["id"],
                "sender_name": rrow["sender_name"],
                "msg_type": rrow["msg_type"],
                "body": "تم حذف هذه الرسالة" if rrow["deleted_for_all"] else (rrow["body"] or ""),
                "deleted_for_all": bool(rrow["deleted_for_all"]),
            }

    out = []
    for m in rows:
        is_del = bool(m["deleted_for_all"])
        out.append({
            "id": m["id"], "conversation_id": m["conversation_id"],
            "sender_id": m["sender_id"],
            "sender_name": m["sender_display_name"] or m["sender_name"],
            "sender_username": m["sender_name"],
            "sender_avatar": _avatar_url(m["sender_id"], m["sender_avatar"]),
            "msg_type": "deleted" if is_del else m["msg_type"],
            "body": "" if is_del else m["body"],
            "created_at": m["created_at"],
            "attachment": None if is_del else att_map.get(m["id"]),
            "read_by_other": m["id"] in read_set,
            "is_edited": bool(m["is_edited"]) and not is_del,
            "edited_at": m["edited_at"] or "",
            "deleted_for_all": is_del,
            "pinned": bool(m["pinned"]) and not is_del,
            "reply_to": reply_map.get(m["reply_to_id"]) if m["reply_to_id"] else None,
        })
    return out

def handle_chat_messages_get(h, con, u, cid, after_id=0, before_id=0, sync=False):
    uid = u["id"]
    if not db.is_conv_member(con, cid, uid):
        h.send_json({"ok": False, "error": "غير مسموح"}, 403); return
    conv_row = con.execute("SELECT deleted_for_all FROM conversations WHERE id=?", (cid,)).fetchone()
    if not conv_row or conv_row["deleted_for_all"]:
        h.send_json({"ok": False, "error": "المحادثة غير موجودة"}, 404); return
    cus = con.execute("SELECT hidden_before_msg_id FROM conversation_user_state WHERE conversation_id=? AND user_id=?", (cid, uid)).fetchone()
    hidden_before = int(cus["hidden_before_msg_id"] or 0) if cus else 0

    limit = 80
    has_more = False
    base_sql = """
        SELECT m.*, u.username sender_name, COALESCE(u.avatar,'') AS sender_avatar,
               COALESCE(NULLIF(u.display_name,''), NULLIF((SELECT e.name FROM employees e WHERE e.user_id=u.id AND e.active=1 ORDER BY e.id DESC LIMIT 1),''), u.username) AS sender_display_name
        FROM messages m
        JOIN users u ON u.id=m.sender_id
        WHERE m.conversation_id=? AND m.id>?
          AND NOT EXISTS(SELECT 1 FROM message_user_deletions mud WHERE mud.message_id=m.id AND mud.user_id=?)
    """
    if before_id > 0:
        rows = con.execute(base_sql + " AND m.id<? ORDER BY m.id DESC LIMIT ?",
                           (cid, hidden_before, uid, before_id, limit + 1)).fetchall()
        has_more = len(rows) > limit
        rows = list(reversed(rows[:limit]))
    elif after_id > 0 and not sync:
        rows = con.execute(base_sql + " AND m.id>? ORDER BY m.id ASC LIMIT 120",
                           (cid, hidden_before, uid, after_id)).fetchall()
    else:
        rows = con.execute(base_sql + " ORDER BY m.id DESC LIMIT ?",
                           (cid, hidden_before, uid, limit + 1)).fetchall()
        has_more = len(rows) > limit
        rows = list(reversed(rows[:limit]))

    out = _serialize_msgs(con, cid, uid, rows)
    rcps = {}
    for r in con.execute("""
        SELECT m.id, EXISTS(SELECT 1 FROM message_read_receipts rr WHERE rr.message_id=m.id AND rr.user_id!=?) rd
        FROM messages m WHERE m.conversation_id=? AND m.sender_id=? ORDER BY m.id DESC LIMIT 60
    """, (uid, cid, uid)).fetchall():
        rcps[str(r["id"])] = bool(r["rd"])
    other_online = any(
        db.is_user_online(r["last_seen_at"], user_id=r["user_id"])
        for r in con.execute("""SELECT cp.user_id, up.last_seen_at FROM conversation_participants cp
            LEFT JOIN user_presence up ON up.user_id=cp.user_id
            WHERE cp.conversation_id=? AND cp.user_id!=?""", (cid, uid)).fetchall()
    )
    pinned_rows = con.execute("""
        SELECT m.id, m.msg_type, m.body,
               COALESCE(NULLIF(u.display_name,''), u.username) AS sender_name
        FROM messages m JOIN users u ON u.id=m.sender_id
        WHERE m.conversation_id=? AND m.id>? AND COALESCE(m.pinned,0)=1 AND COALESCE(m.deleted_for_all,0)=0
          AND NOT EXISTS(SELECT 1 FROM message_user_deletions mud WHERE mud.message_id=m.id AND mud.user_id=?)
        ORDER BY m.id DESC LIMIT 5
    """, (cid, hidden_before, uid)).fetchall()
    pinned_msgs = [{
        "id": p["id"], "sender_name": p["sender_name"],
        "msg_type": p["msg_type"], "body": p["body"] or p["msg_type"],
    } for p in pinned_rows]
    h.send_json({
        "ok": True, "messages": out, "receipts": rcps,
        "delivered": other_online, "other_online": other_online,
        "has_more": has_more, "pinned_messages": pinned_msgs,
    })

def handle_chat_message_post(h, con, u, cid):
    uid = u["id"]
    if not db.is_conv_member(con, cid, uid):
        h.send_json({"ok": False, "error": "غير مسموح"}, 403); return
    conv_row = con.execute("SELECT deleted_for_all FROM conversations WHERE id=?", (cid,)).fetchone()
    if not conv_row or conv_row["deleted_for_all"]:
        h.send_json({"ok": False, "error": "المحادثة محذوفة"}, 404); return
    ctype = h.headers.get("Content-Type", "")
    raw_body = h._read_body(25 * 1024 * 1024)
    if getattr(h, "_body_too_large", False):
        h.send_json({"ok": False, "error": "الملف غير مدعوم أو الحجم أكبر من الحد المسموح"}, 413); return
    if not raw_body:
        h.send_json({"ok": False, "error": "الملف غير مدعوم أو الحجم أكبر من الحد المسموح"}, 400); return
    reply_to_id = None
    if "multipart/form-data" in ctype:
        fields, files = parse_multipart(ctype, raw_body)
        msg_type = (fields.get("msg_type", ["text"])[0] or "text").strip()
        body_txt = (fields.get("body", [""])[0] or "").strip()
        dur = fnum((fields.get("duration", ["0"])[0] or "0"))
        client_msg_id = (fields.get("client_msg_id", [""])[0] or "").strip()[:64]
        rt_raw = (fields.get("reply_to_id", [""])[0] or "").strip()
        if rt_raw.isdigit():
            reply_to_id = int(rt_raw)
        up_file = files.get("file")
    elif "application/x-www-form-urlencoded" in ctype:
        parsed = urllib.parse.parse_qs(raw_body.decode("utf-8", errors="replace"))
        msg_type = (parsed.get("msg_type", ["text"])[0] or "text").strip()
        body_txt = (parsed.get("body", [""])[0] or "").strip()
        dur = fnum((parsed.get("duration", ["0"])[0] or "0"))
        client_msg_id = (parsed.get("client_msg_id", [""])[0] or "").strip()[:64]
        rt_raw = (parsed.get("reply_to_id", [""])[0] or "").strip()
        if rt_raw.isdigit():
            reply_to_id = int(rt_raw)
        up_file = None
    else:
        try:
            jd = json.loads(raw_body.decode("utf-8"))
        except ValueError:
            jd = {}
        msg_type = (jd.get("msg_type") or "text").strip()
        body_txt = (jd.get("body") or "").strip()
        dur = fnum(jd.get("duration", 0))
        client_msg_id = (jd.get("client_msg_id") or "").strip()[:64]
        rt_raw = str(jd.get("reply_to_id") or "").strip()
        if rt_raw.isdigit():
            reply_to_id = int(rt_raw)
        up_file = None

    if reply_to_id:
        rchk = con.execute("SELECT id FROM messages WHERE id=? AND conversation_id=?", (reply_to_id, cid)).fetchone()
        if not rchk:
            reply_to_id = None

    if client_msg_id:
        dup = con.execute(
            "SELECT id FROM messages WHERE conversation_id=? AND sender_id=? AND client_msg_id=? LIMIT 1",
            (cid, uid, client_msg_id)).fetchone()
        if dup:
            h.send_json({"ok": True, "id": dup["id"], "duplicate": True}); return

    ts = now_sec()
    if msg_type == "text":
        if not body_txt:
            h.send_json({"ok": False, "error": "الرسالة فارغة"}, 400); return
        cur = con.execute(
            "INSERT INTO messages(conversation_id,sender_id,msg_type,body,created_at,client_msg_id,reply_to_id) VALUES(?,?,?,?,?,?,?)",
            (cid, uid, "text", body_txt, ts, client_msg_id, reply_to_id))
        mid = cur.lastrowid
    elif msg_type in ("image", "voice", "file"):
        if not up_file or not up_file["data"]:
            h.send_json({"ok": False, "error": "الملف غير مدعوم أو الحجم أكبر من الحد المسموح"}, 400); return
        data = up_file["data"]
        orig_name = up_file["filename"] or "file"
        if msg_type == "image":
            if len(data) > 8 * 1024 * 1024:
                h.send_json({"ok": False, "error": "الملف غير مدعوم أو الحجم أكبر من الحد المسموح"}, 400); return
            mime = detect_image_mime(data)
            if not mime:
                h.send_json({"ok": False, "error": "الملف غير مدعوم أو الحجم أكبر من الحد المسموح"}, 400); return
            ext = ALLOWED_IMG_MIME[mime]
        elif msg_type == "voice":
            if len(data) > 15 * 1024 * 1024:
                h.send_json({"ok": False, "error": "الملف غير مدعوم أو الحجم أكبر من الحد المسموح"}, 400); return
            mime = detect_audio_mime(data)
            if not mime or mime not in ALLOWED_AUDIO_MIME:
                h.send_json({"ok": False, "error": "الملف غير مدعوم أو الحجم أكبر من الحد المسموح"}, 400); return
            ext = ALLOWED_AUDIO_MIME[mime]
        else:
            mime, ext, ferr = validate_chat_file(orig_name, data)
            if ferr:
                h.send_json({"ok": False, "error": ferr}, 400); return
            if mime in ALLOWED_IMG_MIME:
                msg_type = "image"
            elif mime in ALLOWED_AUDIO_MIME:
                msg_type = "voice"
        os.makedirs(CHAT_UPLOAD_DIR, exist_ok=True)
        stored = secrets.token_hex(16) + ext
        with open(os.path.join(CHAT_UPLOAD_DIR, stored), "wb") as fp:
            fp.write(data)
        cur = con.execute(
            "INSERT INTO messages(conversation_id,sender_id,msg_type,body,created_at,client_msg_id,reply_to_id) VALUES(?,?,?,?,?,?,?)",
            (cid, uid, msg_type, body_txt, ts, client_msg_id, reply_to_id))
        mid = cur.lastrowid
        con.execute("""INSERT INTO message_attachments(message_id,file_name,stored_name,mime_type,file_size,duration_sec,created_at)
            VALUES(?,?,?,?,?,?,?)""", (mid, orig_name or ("file" + ext), stored, mime, len(data), dur, ts))
    else:
        h.send_json({"ok": False, "error": "نوع رسالة غير صالح"}, 400); return

    con.execute("UPDATE conversations SET updated_at=? WHERE id=?", (ts, cid))
    con.execute("UPDATE conversation_participants SET last_read_message_id=MAX(COALESCE(last_read_message_id,0),?) WHERE conversation_id=? AND user_id=?",
                (mid, cid, uid))
    others = con.execute("SELECT user_id FROM conversation_participants WHERE conversation_id=? AND user_id!=?", (cid, uid)).fetchall()
    if msg_type == "text":
        preview = body_txt[:80]
    elif msg_type == "voice":
        preview = "رسالة صوتية"
    elif msg_type == "image":
        preview = "صورة جديدة"
    else:
        preview = "مستند / ملف: " + (up_file["filename"][:50] if up_file else "")
    for o in others:
        db.notify(con, "chat", f"رسالة جديدة من {u['username']}", preview, f"/chat?c={cid}",
                  audience="user", target_user_id=o["user_id"], entity_type="chat", entity_id=cid,
                  group_key=f"chat:{cid}:{o['user_id']}")
    con.commit()
    db.push_event("chat_msg", conv_id=cid, message_id=mid)
    h.send_json({"ok": True, "id": mid})

def handle_chat_message_edit(h, con, u, mid):
    uid = u["id"]
    data = h.parse_json()
    new_body = (data.get("body") or "").strip()
    if not new_body:
        h.send_json({"ok": False, "error": "نص الرسالة مطلوب"}, 400); return
    m = con.execute("SELECT * FROM messages WHERE id=?", (mid,)).fetchone()
    if not m or not db.is_conv_member(con, m["conversation_id"], uid):
        h.send_json({"ok": False, "error": "غير مسموح"}, 403); return
    if m["deleted_for_all"]:
        h.send_json({"ok": False, "error": "لا يمكن تعديل رسالة محذوفة"}, 400); return
    if m["sender_id"] != uid:
        h.send_json({"ok": False, "error": "يمكن تعديل رسائلك فقط"}, 403); return
    ts = now_sec()
    con.execute("INSERT INTO message_edits(message_id,old_body,new_body,edited_by,edited_at) VALUES(?,?,?,?,?)",
                (mid, m["body"] or "", new_body, uid, ts))
    con.execute("UPDATE messages SET body=?, is_edited=1, edited_at=? WHERE id=?", (new_body, ts, mid))
    db.log(con, u["username"], "تعديل رسالة محادثة", f"رسالة #{mid}", link=f"/chat?c={m['conversation_id']}",
           module="chat", record_type="message", record_id=mid,
           old_values={"body": m["body"]}, new_values={"body": new_body})
    con.commit()
    db.push_event("chat_msg_edited", conv_id=m["conversation_id"], message_id=mid)
    h.send_json({"ok": True, "id": mid, "body": new_body, "edited_at": ts})

def handle_chat_message_edits_get(h, con, u, mid):
    m = con.execute("SELECT * FROM messages WHERE id=?", (mid,)).fetchone()
    if not m or not db.is_conv_member(con, m["conversation_id"], u["id"]):
        h.send_json({"ok": False, "error": "غير مسموح"}, 403); return
    rows = con.execute("""
        SELECT me.*, u.username FROM message_edits me JOIN users u ON u.id=me.edited_by
        WHERE me.message_id=? ORDER BY me.id DESC
    """, (mid,)).fetchall()
    h.send_json({"ok": True, "edits": [{
        "old_body": r["old_body"], "new_body": r["new_body"],
        "edited_at": r["edited_at"], "username": r["username"],
    } for r in rows]})

def _delete_msgs_impl(con, u, msg_ids, scope, reason=""):
    uid = u["id"]
    can_mod = can(u, "chat_moderate")
    ts = now_sec()
    affected_cids = set()
    deleted_ids = []
    for mid in msg_ids:
        m = con.execute("SELECT * FROM messages WHERE id=?", (mid,)).fetchone()
        if not m or not db.is_conv_member(con, m["conversation_id"], uid):
            continue
        if scope == "everyone":
            if m["sender_id"] != uid and not can_mod:
                return None, "غير مسموح بحذف رسائل الآخرين للجميع"
            con.execute("UPDATE messages SET deleted_for_all=1, deleted_by=?, deleted_at=?, pinned=0 WHERE id=?",
                        (uid, ts, mid))
            db.log(con, u["username"], "حذف رسالة للجميع", f"رسالة #{mid}", link=f"/chat?c={m['conversation_id']}",
                   module="chat", record_type="message", record_id=mid,
                   old_values={"body": m["body"], "msg_type": m["msg_type"]},
                   new_values={"deleted_for_all": 1}, reason=reason)
        else:
            con.execute("INSERT OR IGNORE INTO message_user_deletions(message_id,user_id,deleted_at) VALUES(?,?,?)",
                        (mid, uid, ts))
            db.log(con, u["username"], "حذف رسالة لدي", f"رسالة #{mid}", link=f"/chat?c={m['conversation_id']}",
                   module="chat", record_type="message", record_id=mid,
                   new_values={"deleted_for_me": uid}, reason=reason)
        affected_cids.add(m["conversation_id"])
        deleted_ids.append(mid)
    return (deleted_ids, affected_cids), None

def handle_chat_message_delete(h, con, u, mid):
    data = h.parse_json()
    scope = (data.get("scope") or "me").strip()
    reason = (data.get("reason") or "").strip()
    if scope not in ("me", "everyone"):
        scope = "me"
    res, err = _delete_msgs_impl(con, u, [mid], scope, reason)
    if err:
        h.send_json({"ok": False, "error": err}, 403); return
    deleted_ids, affected_cids = res
    if not deleted_ids:
        h.send_json({"ok": False, "error": "غير مسموح أو الرسالة غير موجودة"}, 403); return
    con.commit()
    for cid in affected_cids:
        db.push_event("chat_msg_deleted", conv_id=cid, message_id=mid)
    h.send_json({"ok": True, "deleted": deleted_ids, "scope": scope})

def handle_chat_bulk_delete(h, con, u):
    data = h.parse_json()
    ids = [int(x) for x in (data.get("message_ids") or []) if str(x).isdigit()][:100]
    scope = (data.get("scope") or "me").strip()
    reason = (data.get("reason") or "").strip()
    if scope not in ("me", "everyone"):
        scope = "me"
    if not ids:
        h.send_json({"ok": False, "error": "اختر رسالة واحدة على الأقل"}, 400); return
    res, err = _delete_msgs_impl(con, u, ids, scope, reason)
    if err:
        h.send_json({"ok": False, "error": err}, 403); return
    deleted_ids, affected_cids = res
    if not deleted_ids:
        h.send_json({"ok": False, "error": "غير مسموح"}, 403); return
    con.commit()
    for cid in affected_cids:
        db.push_event("chat_msg_deleted", conv_id=cid)
    h.send_json({"ok": True, "deleted": deleted_ids, "scope": scope})

def handle_chat_message_pin(h, con, u, mid):
    m = con.execute("SELECT * FROM messages WHERE id=?", (mid,)).fetchone()
    if not m or not db.is_conv_member(con, m["conversation_id"], u["id"]):
        h.send_json({"ok": False, "error": "غير مسموح"}, 403); return
    if m["deleted_for_all"]:
        h.send_json({"ok": False, "error": "الرسالة محذوفة"}, 400); return
    new_pin = 0 if m["pinned"] else 1
    con.execute("UPDATE messages SET pinned=?, pinned_by=?, pinned_at=? WHERE id=?",
                (new_pin, u["id"] if new_pin else None, now_sec() if new_pin else "", mid))
    con.commit()
    db.push_event("chat_msg_pinned", conv_id=m["conversation_id"], message_id=mid)
    h.send_json({"ok": True, "pinned": bool(new_pin)})

def handle_chat_conv_pin(h, con, u, cid):
    uid = u["id"]
    if not db.is_conv_member(con, cid, uid):
        h.send_json({"ok": False, "error": "غير مسموح"}, 403); return
    cur = con.execute("SELECT pinned FROM conversation_user_state WHERE conversation_id=? AND user_id=?", (cid, uid)).fetchone()
    new_pin = 0 if (cur and cur["pinned"]) else 1
    con.execute("""INSERT INTO conversation_user_state(conversation_id,user_id,pinned) VALUES(?,?,?)
        ON CONFLICT(conversation_id,user_id) DO UPDATE SET pinned=excluded.pinned""", (cid, uid, new_pin))
    con.commit()
    db.push_event("conv_pinned", conv_id=cid)
    h.send_json({"ok": True, "pinned": bool(new_pin)})

def handle_chat_conv_delete(h, con, u, cid):
    uid = u["id"]
    if not db.is_conv_member(con, cid, uid):
        h.send_json({"ok": False, "error": "غير مسموح"}, 403); return
    c = con.execute("SELECT * FROM conversations WHERE id=?", (cid,)).fetchone()
    if not c:
        h.send_json({"ok": False, "error": "غير موجود"}, 404); return
    data = h.parse_json()
    scope = (data.get("scope") or "me").strip()
    reason = (data.get("reason") or "").strip()
    ts = now_sec()
    if scope == "everyone":
        cp = con.execute("SELECT role FROM conversation_participants WHERE conversation_id=? AND user_id=?", (cid, uid)).fetchone()
        is_owner = (c["created_by"] == uid) or (cp and cp["role"] == "owner")
        if not (is_owner or can(u, "chat_moderate")):
            h.send_json({"ok": False, "error": "غير مسموح بحذف المحادثة للجميع"}, 403); return
        con.execute("UPDATE conversations SET deleted_for_all=1 WHERE id=?", (cid,))
        con.execute("UPDATE messages SET deleted_for_all=1, deleted_by=?, deleted_at=? WHERE conversation_id=?", (uid, ts, cid))
        db.log(con, u["username"], "حذف محادثة للجميع", c["title"] or f"#{cid}", link="/chat",
               module="chat", record_type="conversation", record_id=cid,
               old_values={"title": c["title"], "kind": c["kind"]}, new_values={"deleted_for_all": 1}, reason=reason)
        con.commit()
        db.push_event("conv_deleted", conv_id=cid)
        h.send_json({"ok": True, "scope": "everyone"}); return
    max_row = con.execute("SELECT COALESCE(MAX(id),0) m FROM messages WHERE conversation_id=?", (cid,)).fetchone()
    max_id = max_row["m"] if max_row else 0
    con.execute("""INSERT INTO conversation_user_state(conversation_id,user_id,pinned,hidden_before_msg_id,deleted_at)
        VALUES(?,?,0,?,?) ON CONFLICT(conversation_id,user_id) DO UPDATE SET
        pinned=0, hidden_before_msg_id=MAX(COALESCE(hidden_before_msg_id,0),excluded.hidden_before_msg_id), deleted_at=excluded.deleted_at""",
        (cid, uid, max_id, ts))
    con.execute("UPDATE conversation_participants SET last_read_message_id=MAX(COALESCE(last_read_message_id,0),?) WHERE conversation_id=? AND user_id=?",
                (max_id, cid, uid))
    db.log(con, u["username"], "حذف محادثة لدي", c["title"] or f"#{cid}", link="/chat",
           module="chat", record_type="conversation", record_id=cid,
           new_values={"hidden_before": max_id, "user_id": uid}, reason=reason)
    con.commit()
    db.push_event("conv_deleted", conv_id=cid)
    h.send_json({"ok": True, "scope": "me"})

def handle_chat_conv_members(h, con, u, cid, is_post=False):
    uid = u["id"]
    if not db.is_conv_member(con, cid, uid):
        h.send_json({"ok": False, "error": "غير مسموح"}, 403); return
    c = con.execute("SELECT * FROM conversations WHERE id=? AND COALESCE(deleted_for_all,0)=0", (cid,)).fetchone()
    if not c or c["kind"] == "direct":
        h.send_json({"ok": False, "error": "إدارة الأعضاء متاحة للمجموعات فقط"}, 400); return
    if is_post:
        cp = con.execute("SELECT role FROM conversation_participants WHERE conversation_id=? AND user_id=?", (cid, uid)).fetchone()
        if not (c["created_by"] == uid or (cp and cp["role"] == "owner") or can(u, "chat_groups") or can(u, "chat_moderate")):
            h.send_json({"ok": False, "error": "غير مسموح"}, 403); return
        data = h.parse_json()
        action = (data.get("action") or "").strip()
        target_uid = int(data.get("user_id") or 0)
        if not target_uid or not con.execute("SELECT id FROM users WHERE id=?", (target_uid,)).fetchone():
            h.send_json({"ok": False, "error": "المستخدم غير موجود"}, 400); return
        if action == "add":
            con.execute("INSERT OR IGNORE INTO conversation_participants(conversation_id,user_id,role,joined_at) VALUES(?,?,'member',?)",
                        (cid, target_uid, now_sec()))
            db.log(con, u["username"], "إضافة عضو لمجموعة", f"مجموعة #{cid} ← مستخدم #{target_uid}", module="chat", record_type="conversation", record_id=cid)
        elif action == "remove":
            if target_uid == c["created_by"] and target_uid != uid:
                h.send_json({"ok": False, "error": "لا يمكن إزالة منشئ المجموعة"}, 400); return
            con.execute("DELETE FROM conversation_participants WHERE conversation_id=? AND user_id=?", (cid, target_uid))
            db.log(con, u["username"], "إزالة عضو من مجموعة", f"مجموعة #{cid} ← مستخدم #{target_uid}", module="chat", record_type="conversation", record_id=cid)
        con.commit()
        db.push_event("conv_members", conv_id=cid)
    rows = con.execute("""
        SELECT cp.user_id, cp.role AS conv_role, u.username, u.role, COALESCE(u.avatar,'') AS avatar,
               COALESCE(NULLIF(u.display_name,''), NULLIF((SELECT e.name FROM employees e WHERE e.user_id=u.id AND e.active=1 ORDER BY e.id DESC LIMIT 1),''), u.username) AS display_name
        FROM conversation_participants cp JOIN users u ON u.id=cp.user_id
        WHERE cp.conversation_id=? ORDER BY cp.role='owner' DESC, display_name
    """, (cid,)).fetchall()
    h.send_json({"ok": True, "members": [{
        "id": r["user_id"], "username": r["username"], "display_name": r["display_name"],
        "role": r["role"], "conv_role": r["conv_role"], "avatar_url": _avatar_url(r["user_id"], r["avatar"]),
    } for r in rows]})

def handle_chat_media_get(h, con, u, att_id):
    row = con.execute("""
        SELECT ma.*, m.conversation_id, COALESCE(m.deleted_for_all,0) AS deleted_for_all
        FROM message_attachments ma
        JOIN messages m ON m.id=ma.message_id
        WHERE ma.id=?
    """, (att_id,)).fetchone()
    if not row or row["deleted_for_all"] or not db.is_conv_member(con, row["conversation_id"], u["id"]):
        h.send_html("not found", 404); return
    fpath = os.path.join(CHAT_UPLOAD_DIR, os.path.basename(row["stored_name"]))
    if not os.path.isfile(fpath):
        h.send_html("not found", 404); return
    total = os.path.getsize(fpath)
    qs = h.parse_qs()
    force_dl = qs.get("download") == "1"
    mime = row["mime_type"] or "application/octet-stream"
    is_inline_safe = mime.startswith(("image/", "audio/", "video/")) or mime == "application/pdf"
    disp_type = "attachment" if (force_dl or not is_inline_safe) else "inline"
    orig_name = (row["file_name"] or "attachment").replace('"', "").replace("\r", "").replace("\n", "")
    ascii_fb = "".join(c if 32 <= ord(c) < 127 and c not in '\\/"' else "_" for c in orig_name) or "file"
    utf8_fn = urllib.parse.quote(orig_name, safe="")
    disp_hdr = f'{disp_type}; filename="{ascii_fb}"; filename*=UTF-8\'\'{utf8_fn}'

    rng = h.headers.get("Range", "")
    if rng.startswith("bytes=") and not force_dl:
        try:
            spec = rng[6:].split(",", 1)[0].strip()
            s_str, e_str = spec.split("-", 1)
            start = int(s_str) if s_str else 0
            end = int(e_str) if e_str else total - 1
            end = min(end, total - 1)
            if 0 <= start <= end < total:
                length = end - start + 1
                with open(fpath, "rb") as f:
                    f.seek(start)
                    chunk = f.read(length)
                h.send_response(206)
                h.send_header("Content-Type", mime)
                h.send_header("X-Content-Type-Options", "nosniff")
                h.send_header("Content-Disposition", disp_hdr)
                h.send_header("Accept-Ranges", "bytes")
                h.send_header("Content-Range", f"bytes {start}-{end}/{total}")
                h.send_header("Content-Length", str(len(chunk)))
                h.end_headers()
                h.wfile.write(chunk)
                return
        except ValueError:
            pass
    with open(fpath, "rb") as f:
        data = f.read()
    h.send_response(200)
    h.send_header("Content-Type", mime)
    h.send_header("X-Content-Type-Options", "nosniff")
    h.send_header("Content-Disposition", disp_hdr)
    h.send_header("Accept-Ranges", "bytes")
    h.send_header("Content-Length", str(total))
    h.send_header("Cache-Control", "private, max-age=3600")
    h.end_headers()
    h.wfile.write(data)
