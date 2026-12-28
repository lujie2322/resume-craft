#!/usr/bin/env python3
"""
Resume-Craft · Unified Local OTP Broker, Email Progress Radar & Autofill Profile Engine (otp_broker.py)

100% Python Standard Library (Zero third-party dependencies, Python 3.9+ compatible):
  1. macOS Messages `chat.db` read-only SMS/iMessage reader (WAL-safe + exact typedstream `attributedBody` UTF-8 decoder)
  2. Universal Webhook receiver queue (for iPhone Shortcuts Automation, Android SmsForwarder, Cloudflare Email Workers)
  3. On-demand IMAP OTP poller & Job Progress Radar (strictly read-only `BODY.PEEK[]` + NetEase 163/126 RFC 2971 ID fix)
  4. Local-first Autofill Profile & Q&A Memory store (auto-hydrated from active resume.json)
  5. Apply Queue & delivery status bridge for Chrome/Edge extension & Playwright runner
"""
from __future__ import annotations

import collections
import datetime
import email
import email.header
import email.utils
import imaplib
import json
import os
import platform
import re
import secrets
import socket
import sqlite3
import struct
import threading
import time
import zipfile
from io import BytesIO
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# Register RFC 2971 IMAP ID command properly (tuple required so state membership check never matches substring)
if "ID" not in imaplib.Commands:
    imaplib.Commands["ID"] = ("AUTH", "SELECTED")

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
OTP_CFG_PATH = DATA_DIR / "otp_config.json"
PROFILE_PATH = DATA_DIR / "autofill_profile.json"
QUEUE_PATH = DATA_DIR / "apply_queue.json"
EXTENSION_DIR = ROOT_DIR / "extension"

APPLE_EPOCH_OFFSET = 978307200  # 2001-01-01 00:00:00 UTC
CHAT_DB_PATH = Path.home() / "Library" / "Messages" / "chat.db"

# Major email provider presets for 1-click user setup
EMAIL_PRESETS: Dict[str, Dict[str, Any]] = {
    "qq": {
        "name": "QQ 邮箱",
        "host": "imap.qq.com",
        "port": 993,
        "needs_id": False,
        "placeholder": "123456789@qq.com",
        "guide_url": "https://mail.qq.com/",
    },
    "163": {
        "name": "网易 163 邮箱",
        "host": "imap.163.com",
        "port": 993,
        "needs_id": True,
        "placeholder": "yourname@163.com",
        "guide_url": "https://mail.163.com/",
    },
    "126": {
        "name": "网易 126 邮箱",
        "host": "imap.126.com",
        "port": 993,
        "needs_id": True,
        "placeholder": "yourname@126.com",
        "guide_url": "https://mail.126.com/",
    },
    "gmail": {
        "name": "Gmail",
        "host": "imap.gmail.com",
        "port": 993,
        "needs_id": False,
        "placeholder": "yourname@gmail.com",
        "guide_url": "https://myaccount.google.com/apppasswords",
    },
    "outlook": {
        "name": "Outlook / Hotmail",
        "host": "outlook.office365.com",
        "port": 993,
        "needs_id": False,
        "placeholder": "yourname@outlook.com",
        "guide_url": "https://account.microsoft.com/security",
    },
    "icloud": {
        "name": "iCloud 邮箱",
        "host": "imap.mail.me.com",
        "port": 993,
        "needs_id": False,
        "placeholder": "yourname@icloud.com",
        "guide_url": "https://account.apple.com/",
    },
    "custom": {
        "name": "高校教育网 / 企业邮 / 自定义 IMAP",
        "host": "",
        "port": 993,
        "needs_id": False,
        "placeholder": "name@mails.edu.cn",
        "guide_url": "",
    },
}

# OTP extraction regexes (precision-first, avoiding phone numbers / years / amounts)
OTP_KW_RE = re.compile(
    r"验证码|校验码|动态码|确认码|安全码|登录码|激活码|口令|verification\s*code|security\s*code|passcode|one[- ]time|otp|pin\s*code|\bcode\b",
    re.I,
)
OTP_AFTER_KW_RE = re.compile(
    r"(?:验证码|校验码|动态码|确认码|安全码|登录码|激活码|口令|verification\s*code|security\s*code|passcode|otp|code|pin)"
    r"(?:[\s:：,，()（）【】\[\]\"'“”\-—]|为|是|\bis\b|\bare\b){0,12}"
    r"([0-9]{4,8}|(?=[A-Za-z0-9]{4,8}\b)(?=.*\d)[A-Za-z0-9]{4,8})\b",
    re.I,
)
OTP_BEFORE_KW_RE = re.compile(
    r"\b([0-9]{4,8})\b[\s，,。\.为是]*(?:为您的|是您的|您的)?(?:验证码|校验码|动态码|确认码|登录码|verification\s*code|otp)",
    re.I,
)
OTP_FALLBACK_RE = re.compile(r"(?<![\d\.])(?!202[4-9]\b)(\d{4,6})(?![\d\.])")
SIGN_RE = re.compile(r"【([^】]{1,24})】|\[([^\]]{1,24})\]")

# Job progress email classifier rules
PROGRESS_RULES = [
    ("Offer", re.compile(r"录用通知|offer\s*letter|恭喜.*录用|正式录用|发放\s*offer", re.I)),
    ("面试邀请", re.compile(r"面试邀请|面试通知|一面|二面|终面|hr\s*面|视频面试|预约面试|interview\s*invitation", re.I)),
    ("在线笔试", re.compile(r"笔试邀请|笔试通知|在线笔试|机试|编程测试|牛客.*笔试|赛码|codility|hackerrank", re.I)),
    ("行测测评", re.compile(r"在线测评|性格测试|人才测评|北森测评|shl|行测|职业性格|评估邀请|assessment", re.I)),
    ("感谢信", re.compile(r"感谢信|暂不匹配|未能进入下一|遗憾地通知|简历未能通过|unfortunately.*move forward", re.I)),
    ("已投递确认", re.compile(r"收到.*简历|简历投递成功|网申成功|感谢投递|application\s*received|thank you for applying", re.I)),
]
RECRUIT_SIGNAL_RE = re.compile(
    r"校招|校园招聘|春招|秋招|实习|网申|简历|面试|笔试|测评|录用|offer|招聘|hr|北森|moka|国聘|牛客|前程无忧|智联",
    re.I,
)

# Thread-safe in-memory webhook buffer & consumed code dedupe tracker
_LOCK = threading.Lock()
_WEBHOOK_ITEMS: collections.deque = collections.deque(maxlen=60)
_CONSUMED_KEYS: Dict[str, float] = {}


def _load_json(path: Path, default: Any) -> Any:
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return default


def _save_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def get_local_lan_ip() -> str:
    """Detect active LAN IPv4 address so iPhone on same Wi-Fi can hit local webhook."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("8.8.8.8", 80))
        ip = sock.getsockname()[0]
        return ip
    except Exception:
        try:
            return socket.gethostbyname(socket.gethostname())
        except Exception:
            return "127.0.0.1"
    finally:
        try:
            sock.close()
        except Exception:
            pass


def _default_otp_config() -> Dict[str, Any]:
    is_mac = platform.system() == "Darwin"
    return {
        "smsMode": "mac_chatdb" if is_mac else "ios_shortcut",
        "webhookToken": secrets.token_urlsafe(18),
        "email": {
            "enabled": False,
            "provider": "qq",
            "host": "imap.qq.com",
            "port": 993,
            "user": "",
            "authCode": "",
            "mailbox": "INBOX",
        },
        "cloudflare": {
            "forwardAddress": "",
            "workerUrl": "",
        },
        "autoApply": {
            "stopBeforeSubmit": True,
            "highlightFields": True,
            "delayMs": 350,
            "chromeProfileDir": str(Path.home() / ".resume-craft" / "chrome-profile"),
        },
        "updatedAt": "",
    }


def load_otp_config(mask_secrets: bool = False) -> Dict[str, Any]:
    cfg = _load_json(OTP_CFG_PATH, None)
    defaults = _default_otp_config()
    if not isinstance(cfg, dict):
        cfg = defaults
        _save_json(OTP_CFG_PATH, cfg)
    else:
        # Ensure missing keys exist
        if not cfg.get("webhookToken"):
            cfg["webhookToken"] = secrets.token_urlsafe(18)
            _save_json(OTP_CFG_PATH, cfg)
        for k, v in defaults.items():
            if k not in cfg:
                cfg[k] = v
            elif isinstance(v, dict) and isinstance(cfg.get(k), dict):
                for sk, sv in v.items():
                    cfg[k].setdefault(sk, sv)

    if mask_secrets:
        out = json.loads(json.dumps(cfg))
        em = out.get("email") or {}
        has_secret = bool(em.get("authCode"))
        em["hasAuthCode"] = has_secret
        em["authCode"] = ""
        return out
    return cfg


def save_otp_config(patch: Dict[str, Any]) -> Dict[str, Any]:
    cur = load_otp_config(mask_secrets=False)
    if "smsMode" in patch:
        cur["smsMode"] = str(patch["smsMode"])
    if patch.get("regenerateToken"):
        cur["webhookToken"] = secrets.token_urlsafe(18)
    elif patch.get("webhookToken"):
        cur["webhookToken"] = str(patch["webhookToken"]).strip()

    if isinstance(patch.get("email"), dict):
        em_in = patch["email"]
        em_cur = cur.setdefault("email", {})
        for k in ("enabled", "provider", "host", "port", "user", "mailbox"):
            if k in em_in:
                em_cur[k] = em_in[k]
        # Keep existing authCode if user submitted empty string while updating other fields
        if em_in.get("authCode"):
            em_cur["authCode"] = str(em_in["authCode"]).strip()
        elif em_in.get("clearAuthCode"):
            em_cur["authCode"] = ""
        # Auto-fill host from preset when empty
        prov = em_cur.get("provider", "custom")
        if prov in EMAIL_PRESETS and prov != "custom" and not em_cur.get("host"):
            em_cur["host"] = EMAIL_PRESETS[prov]["host"]
            em_cur["port"] = EMAIL_PRESETS[prov]["port"]

    if isinstance(patch.get("cloudflare"), dict):
        cur.setdefault("cloudflare", {}).update(patch["cloudflare"])
    if isinstance(patch.get("autoApply"), dict):
        cur.setdefault("autoApply", {}).update(patch["autoApply"])

    cur["updatedAt"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    _save_json(OTP_CFG_PATH, cur)
    return load_otp_config(mask_secrets=True)


# ===== 1. Apple typedstream `attributedBody` UTF-8 Decoder & OTP Extractor =====

def decode_attributed_body(blob: Any) -> str:
    """
    Zero-dependency exact decoder for macOS Messages `attributedBody` (Apple NSArchiver typedstream).
    Preserves UTF-8 Chinese characters cleanly by reading the variable-length byte prefix after `NSString...\\x01+`.
    """
    if not blob:
        return ""
    if isinstance(blob, memoryview):
        blob = blob.tobytes()
    if isinstance(blob, str):
        return blob
    if not isinstance(blob, (bytes, bytearray)):
        return ""

    data = bytes(blob)
    ns_idx = data.find(b"NSString")
    if ns_idx != -1:
        plus_idx = data.find(b"\x01+", ns_idx)
        if plus_idx != -1:
            off = plus_idx + 2
            if off < len(data):
                marker = data[off]
                off += 1
                if marker == 0x81 and off + 2 <= len(data):
                    (length,) = struct.unpack_from("<H", data, off)
                    off += 2
                elif marker == 0x82 and off + 4 <= len(data):
                    (length,) = struct.unpack_from("<I", data, off)
                    off += 4
                elif marker == 0x83 and off + 8 <= len(data):
                    (length,) = struct.unpack_from("<Q", data, off)
                    off += 8
                else:
                    length = marker
                if 0 < length <= len(data) - off:
                    return data[off : off + length].decode("utf-8", errors="replace").strip()

    # Fallback: safe UTF-8 decoding extracting longest human-readable segment
    decoded = data.decode("utf-8", errors="ignore")
    chunks = [c.strip() for c in re.split(r"[\x00-\x08\x0b-\x1f\x7f]+", decoded) if len(c.strip()) >= 4]
    boilerplate = {"streamtyped", "NSAttributedString", "NSObject", "NSString", "NSMutableString", "NSDictionary", "NSNumber", "NSValue"}
    cleaned = [c for c in chunks if not any(bp in c for bp in boilerplate)]
    return max(cleaned, key=len) if cleaned else ""


def extract_otp_from_text(text: str) -> Optional[str]:
    if not text or not OTP_KW_RE.search(text):
        return None
    m1 = OTP_AFTER_KW_RE.search(text)
    if m1:
        cand = m1.group(1)
        if not (len(cand) == 11 and cand.startswith("1")):
            return cand
    m2 = OTP_BEFORE_KW_RE.search(text)
    if m2:
        return m2.group(1)
    m3 = OTP_FALLBACK_RE.search(text)
    if m3:
        return m3.group(1)
    return None


def extract_sender_brand(text: str, fallback: str = "") -> str:
    m = SIGN_RE.search(text or "")
    if m:
        return (m.group(1) or m.group(2) or "").strip()
    return fallback


def _mask_preview(text: str, code: Optional[str]) -> str:
    s = re.sub(r"\s+", " ", (text or "").strip())
    return s[:120] + ("…" if len(s) > 120 else "")


def _is_consumed(key: str) -> bool:
    now = time.time()
    with _LOCK:
        expired = [k for k, ts in _CONSUMED_KEYS.items() if now - ts > 600]
        for k in expired:
            _CONSUMED_KEYS.pop(k, None)
        return key in _CONSUMED_KEYS


def _mark_consumed(key: str) -> None:
    with _LOCK:
        _CONSUMED_KEYS[key] = time.time()


# ===== 2. macOS `chat.db` Read-Only Reader =====

def check_mac_chatdb_access() -> Dict[str, Any]:
    sys_name = platform.system()
    if sys_name != "Darwin":
        return {
            "supported": False,
            "ok": False,
            "reason": f"当前系统为 {sys_name}，直读 chat.db 仅支持 macOS；请使用「iPhone 快捷指令 Webhook」或「安卓 SmsForwarder」。",
        }
    fda_hint = "macOS 隐私拦截：请在「系统设置 → 隐私与安全性 → 完全磁盘访问权限」中勾选你启动服务的终端（Terminal / iTerm2 / VS Code / Antigravity），然后重启终端。"
    try:
        exists = CHAT_DB_PATH.exists()
    except PermissionError:
        return {"supported": True, "ok": False, "needsFullDiskAccess": True, "reason": fda_hint}
    except OSError as exc:
        return {"supported": True, "ok": False, "needsFullDiskAccess": True, "reason": f"{fda_hint} ({exc})"}

    if not exists:
        return {
            "supported": True,
            "ok": False,
            "reason": "未找到 ~/Library/Messages/chat.db。请先打开 Mac「信息」App 并登录与 iPhone 相同的 Apple ID。",
        }
    try:
        conn = sqlite3.connect(f"file:{CHAT_DB_PATH}?mode=ro", uri=True, timeout=2.0)
        try:
            conn.execute("PRAGMA query_only = ON;")
            cnt = conn.execute("SELECT COUNT(*) FROM message").fetchone()[0]
        finally:
            conn.close()
        return {
            "supported": True,
            "ok": True,
            "messageCount": int(cnt),
            "reason": f"已获得完全磁盘访问权限，chat.db 只读连通正常（历史共 {cnt:,} 条消息）。",
        }
    except PermissionError:
        return {"supported": True, "ok": False, "needsFullDiskAccess": True, "reason": fda_hint}
    except sqlite3.OperationalError as exc:
        msg = str(exc)
        if "unable to open" in msg.lower() or "authorization" in msg.lower() or "denied" in msg.lower() or "permitted" in msg.lower():
            return {"supported": True, "ok": False, "needsFullDiskAccess": True, "reason": fda_hint}
        return {"supported": True, "ok": False, "reason": f"SQLite 读取失败: {msg}"}
    except Exception as exc:
        return {"supported": True, "ok": False, "reason": f"读取异常: {exc}"}


def read_recent_mac_sms(since_unix: float = 0.0, limit: int = 20, keywords: Optional[List[str]] = None) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    if platform.system() != "Darwin":
        return [], "非 macOS 环境"
    try:
        if not CHAT_DB_PATH.exists():
            return [], "未找到 chat.db"
    except PermissionError:
        return [], "尚未授予终端「完全磁盘访问权限」"
    except OSError as exc:
        return [], str(exc)
    since_ns = 0
    if since_unix > 0:
        since_ns = int((since_unix - 5 - APPLE_EPOCH_OFFSET) * 1_000_000_000)

    try:
        conn = sqlite3.connect(f"file:{CHAT_DB_PATH}?mode=ro", uri=True, timeout=2.0)
        try:
            conn.execute("PRAGMA query_only = ON;")
            rows = conn.execute(
                """
                SELECT m.ROWID, m.date, m.text, m.attributedBody, h.id
                FROM message m
                LEFT JOIN handle h ON m.handle_id = h.rowid
                WHERE m.is_from_me = 0 AND m.date >= ?
                ORDER BY m.date DESC
                LIMIT ?
                """,
                (since_ns, limit),
            ).fetchall()
        finally:
            conn.close()
    except Exception as exc:
        return [], str(exc)

    items: List[Dict[str, Any]] = []
    for rowid, msg_date, text, attr_body, sender in rows:
        body = (text or "").strip() or decode_attributed_body(attr_body)
        if not body:
            continue
        if keywords and not any(k.lower() in body.lower() for k in keywords):
            continue
        # macOS stores nanoseconds since 2001 on modern versions, seconds on very old DBs
        ts = (msg_date / 1_000_000_000 if msg_date > 10**12 else msg_date) + APPLE_EPOCH_OFFSET
        code = extract_otp_from_text(body)
        items.append({
            "id": f"mac_{rowid}",
            "channel": "sms",
            "source": "mac_chatdb",
            "code": code,
            "brand": extract_sender_brand(body, sender or "短信"),
            "sender": sender or "",
            "body": _mask_preview(body, code),
            "ts": round(ts, 2),
            "timeStr": datetime.datetime.fromtimestamp(ts).strftime("%H:%M:%S"),
        })
    return items, None


# ===== 3. Universal Webhook Queue (iOS Shortcuts / Android SmsForwarder / Cloudflare Worker) =====

def ingest_webhook_otp(payload: Dict[str, Any], header_token: str = "", query_token: str = "") -> Dict[str, Any]:
    cfg = load_otp_config(mask_secrets=False)
    expected = (cfg.get("webhookToken") or "").strip()
    supplied = (header_token or query_token or str(payload.get("token") or "")).strip()
    if expected and supplied != expected:
        return {"ok": False, "status": 401, "error": "Webhook Token 不匹配，请从「自动投递 → 第 2 步」复制最新 Token。"}

    body = str(
        payload.get("body")
        or payload.get("text")
        or payload.get("content")
        or payload.get("message")
        or payload.get("sms")
        or ""
    ).strip()
    subject = str(payload.get("subject") or "").strip()
    sender = str(payload.get("sender") or payload.get("from") or payload.get("phone") or "").strip()
    channel = str(payload.get("channel") or ("email" if subject else "sms")).lower()
    if channel not in ("sms", "email"):
        channel = "sms"

    full_txt = f"{subject}\n{body}".strip() if subject else body
    if not full_txt:
        return {"ok": False, "status": 400, "error": "未收到短信/邮件正文内容（请确认请求 JSON 包含 body 或 text 字段）。"}

    code = str(payload.get("code") or "").strip() or extract_otp_from_text(full_txt)
    now = time.time()
    item = {
        "id": f"wh_{int(now * 1000)}_{secrets.token_hex(3)}",
        "channel": channel,
        "source": str(payload.get("source") or "webhook"),
        "code": code,
        "brand": extract_sender_brand(full_txt, sender or ("邮件推送" if channel == "email" else "手机推送")),
        "sender": sender,
        "subject": subject,
        "body": _mask_preview(full_txt, code),
        "ts": round(now, 2),
        "timeStr": datetime.datetime.fromtimestamp(now).strftime("%H:%M:%S"),
    }
    with _LOCK:
        _WEBHOOK_ITEMS.appendleft(item)
    return {"ok": True, "status": 200, "item": item}


def list_webhook_items(since_unix: float = 0.0, channel: str = "any", keywords: Optional[List[str]] = None) -> List[Dict[str, Any]]:
    now = time.time()
    out = []
    with _LOCK:
        snap = list(_WEBHOOK_ITEMS)
    for it in snap:
        if now - it["ts"] > 900:
            continue
        if since_unix > 0 and it["ts"] < since_unix - 5:
            continue
        if channel != "any" and it["channel"] != channel:
            continue
        if keywords:
            hay = f"{it.get('brand', '')} {it.get('subject', '')} {it.get('body', '')}".lower()
            if not any(k.lower() in hay for k in keywords):
                continue
        out.append(it)
    return out


# ===== 4. IMAP Read-Only OTP & Job Progress Scanner (`BODY.PEEK[]`) =====

def _decode_mime_header(val: Optional[str]) -> str:
    if not val:
        return ""
    try:
        parts = email.header.decode_header(val)
        out = []
        for p, enc in parts:
            if isinstance(p, bytes):
                out.append(p.decode(enc or "utf-8", errors="replace"))
            else:
                out.append(str(p))
        return "".join(out).strip()
    except Exception:
        return str(val)


def _extract_email_body(msg: email.message.Message) -> str:
    texts: List[str] = []
    if msg.is_multipart():
        for part in msg.walk():
            ctype = part.get_content_type()
            disp = str(part.get("Content-Disposition") or "").lower()
            if "attachment" in disp:
                continue
            if ctype in ("text/plain", "text/html"):
                payload = part.get_payload(decode=True)
                if not payload:
                    continue
                charset = part.get_content_charset() or "utf-8"
                raw = payload.decode(charset, errors="replace")
                if ctype == "text/html":
                    raw = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw, flags=re.I | re.S)
                    raw = re.sub(r"<[^>]+>", " ", raw)
                texts.append(raw)
    else:
        payload = msg.get_payload(decode=True)
        if payload:
            charset = msg.get_content_charset() or "utf-8"
            raw = payload.decode(charset, errors="replace")
            if msg.get_content_type() == "text/html":
                raw = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw, flags=re.I | re.S)
                raw = re.sub(r"<[^>]+>", " ", raw)
            texts.append(raw)
    return re.sub(r"\s+", " ", " ".join(texts)).strip()


def _open_imap(em_cfg: Dict[str, Any], timeout: int = 12) -> imaplib.IMAP4_SSL:
    host = (em_cfg.get("host") or "").strip()
    port = int(em_cfg.get("port") or 993)
    user = (em_cfg.get("user") or "").strip()
    auth = (em_cfg.get("authCode") or "").strip()
    if not (host and user and auth):
        raise ValueError("请先填写完整的邮箱地址、IMAP 服务器与授权码。")

    conn = imaplib.IMAP4_SSL(host, port, timeout=timeout)
    conn.login(user, auth)
    # RFC 2971 ID command for NetEase 163/126/yeah.net (prevents Unsafe Login)
    if any(dom in host.lower() for dom in ("163.com", "126.com", "yeah.net", "netease")):
        conn._simple_command("ID", '("name" "resume-craft" "version" "1.0" "vendor" "local")')
    mailbox = (em_cfg.get("mailbox") or "INBOX").strip() or "INBOX"
    typ, _ = conn.select(mailbox, readonly=True)
    if typ != "OK":
        raise RuntimeError(f"无法打开邮箱文件夹 {mailbox}（请确认已在网页邮箱开启 IMAP 服务）。")
    return conn


def _fetch_recent_imap_messages(em_cfg: Dict[str, Any], days: int = 2, max_count: int = 15) -> List[Dict[str, Any]]:
    conn = _open_imap(em_cfg)
    results: List[Dict[str, Any]] = []
    try:
        since_str = (datetime.date.today() - datetime.timedelta(days=max(1, days))).strftime("%d-%b-%Y")
        typ, data = conn.uid("search", None, "SINCE", since_str)
        uids = (data[0] or b"").split() if typ == "OK" and data else []
        if not uids:
            typ, data = conn.uid("search", None, "ALL")
            uids = (data[0] or b"").split() if typ == "OK" and data else []
        target_uids = list(reversed(uids[-max_count:]))

        for uid in target_uids:
            typ, msg_data = conn.uid("fetch", uid, "(BODY.PEEK[])")
            if typ != "OK" or not msg_data:
                continue
            raw_bytes = None
            for part in msg_data:
                if isinstance(part, tuple) and len(part) >= 2 and isinstance(part[1], (bytes, bytearray)):
                    raw_bytes = bytes(part[1])
                    break
            if not raw_bytes:
                continue
            msg = email.message_from_bytes(raw_bytes)
            subj = _decode_mime_header(msg.get("Subject"))
            sender = _decode_mime_header(msg.get("From"))
            body = _extract_email_body(msg)
            date_hdr = msg.get("Date")
            try:
                dt = email.utils.parsedate_to_datetime(date_hdr) if date_hdr else None
                ts = dt.timestamp() if dt else time.time()
            except Exception:
                ts = time.time()
            results.append({
                "uid": uid.decode("ascii", errors="ignore"),
                "subject": subj,
                "sender": sender,
                "body": body,
                "ts": round(ts, 2),
                "dateStr": datetime.datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M"),
            })
    finally:
        try:
            conn.logout()
        except Exception:
            pass
    return results


def test_email_connection(override: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    cfg = load_otp_config(mask_secrets=False)
    em_cfg = dict(cfg.get("email") or {})
    if override:
        for k in ("provider", "host", "port", "user", "mailbox"):
            if override.get(k):
                em_cfg[k] = override[k]
        if override.get("authCode"):
            em_cfg["authCode"] = override["authCode"]
        prov = em_cfg.get("provider", "custom")
        if prov in EMAIL_PRESETS and prov != "custom" and not em_cfg.get("host"):
            em_cfg["host"] = EMAIL_PRESETS[prov]["host"]
            em_cfg["port"] = EMAIL_PRESETS[prov]["port"]

    try:
        msgs = _fetch_recent_imap_messages(em_cfg, days=7, max_count=5)
        previews = []
        latest_code = None
        for m in msgs:
            code = extract_otp_from_text(f"{m['subject']}\n{m['body']}")
            if code and not latest_code:
                latest_code = code
            previews.append({
                "subject": m["subject"][:60],
                "sender": m["sender"][:40],
                "dateStr": m["dateStr"],
                "code": code,
            })
        return {
            "ok": True,
            "message": f"邮箱 IMAP 只读连通成功（BODY.PEEK 不标已读），拉取到最近 {len(msgs)} 封邮件。",
            "latestCode": latest_code,
            "previews": previews,
        }
    except imaplib.IMAP4.error as exc:
        err = str(exc)
        hint = "请确认填写的是邮箱网页端生成的「IMAP 授权码 / 应用专用密码」，而非登录密码，且已开启 IMAP 服务。"
        if "unsafe" in err.lower():
            hint = "网易邮箱拦截：请检查是否已在网页版开启 IMAP 并生成独立客户端授权码。"
        return {"ok": False, "error": f"IMAP 认证失败: {err}", "hint": hint}
    except Exception as exc:
        return {"ok": False, "error": f"连接失败: {exc}", "hint": "请检查网络环境（Gmail/Outlook 需可访问海外网络）与服务器地址/端口 993。"}


def read_recent_email_otps(since_unix: float = 0.0, keywords: Optional[List[str]] = None) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    cfg = load_otp_config(mask_secrets=False)
    em_cfg = cfg.get("email") or {}
    if not (em_cfg.get("user") and em_cfg.get("authCode") and em_cfg.get("host")):
        return [], "邮箱未配置"
    try:
        msgs = _fetch_recent_imap_messages(em_cfg, days=2, max_count=12)
    except Exception as exc:
        return [], str(exc)

    out: List[Dict[str, Any]] = []
    for m in msgs:
        if since_unix > 0 and m["ts"] < since_unix - 20:
            continue
        full = f"{m['subject']}\n{m['body']}"
        if keywords and not any(k.lower() in full.lower() for k in keywords):
            continue
        code = extract_otp_from_text(full)
        out.append({
            "id": f"imap_{m['uid']}",
            "channel": "email",
            "source": "imap",
            "code": code,
            "brand": extract_sender_brand(m["subject"], m["sender"].split("<")[0].strip().strip('"') or "邮箱"),
            "sender": m["sender"],
            "subject": m["subject"][:72],
            "body": _mask_preview(m["body"], code),
            "ts": m["ts"],
            "timeStr": datetime.datetime.fromtimestamp(m["ts"]).strftime("%H:%M:%S"),
        })
    return out, None


def scan_job_progress_emails(days: int = 14) -> Dict[str, Any]:
    """Read-only `BODY.PEEK` scan turning user's inbox into a recruitment stage radar."""
    cfg = load_otp_config(mask_secrets=False)
    em_cfg = cfg.get("email") or {}
    if not (em_cfg.get("user") and em_cfg.get("authCode") and em_cfg.get("host")):
        return {"ok": False, "error": "请先在第 3 步配置并保存邮箱 IMAP 授权码。"}

    try:
        msgs = _fetch_recent_imap_messages(em_cfg, days=days, max_count=40)
    except Exception as exc:
        return {"ok": False, "error": f"扫描邮箱失败: {exc}"}

    events: List[Dict[str, Any]] = []
    for m in msgs:
        hay = f"{m['subject']} {m['sender']} {m['body'][:600]}"
        if not RECRUIT_SIGNAL_RE.search(hay):
            continue
        stage = None
        for st_name, rx in PROGRESS_RULES:
            if rx.search(hay):
                stage = st_name
                break
        if not stage:
            continue
        brand = extract_sender_brand(m["subject"], m["sender"].split("<")[0].strip().strip('"')[:24])
        # Extract first relevant portal/exam link if present
        url_m = re.search(r"https?://[^\s<>\"'）)]+", m["body"])
        dl_m = re.search(r"(?:截止|有效期至|before|deadline)[^\d]{0,8}(\d{4}[-/.年]\d{1,2}[-/.月]\d{1,2}|\d{1,2}月\d{1,2}日)", m["body"], re.I)
        events.append({
            "uid": m["uid"],
            "stage": stage,
            "company": brand or "招聘通知",
            "subject": m["subject"][:80],
            "sender": m["sender"][:48],
            "dateStr": m["dateStr"],
            "deadlineHint": dl_m.group(1) if dl_m else "",
            "actionUrl": url_m.group(0) if url_m else "",
            "snippet": m["body"][:160],
        })

    return {
        "ok": True,
        "scannedCount": len(msgs),
        "matchedCount": len(events),
        "events": events,
    }


# ===== 5. Unified Latest / Blocking Wait OTP API =====

def get_latest_otps(channel: str = "any", since_unix: float = 0.0, keywords: Optional[List[str]] = None, include_non_otp: bool = False) -> Dict[str, Any]:
    cfg = load_otp_config(mask_secrets=False)
    items: List[Dict[str, Any]] = []
    errors: List[str] = []

    # 1. Webhook queue (always fast, covers iOS Shortcuts / Android / Cloudflare Worker / Test button)
    items.extend(list_webhook_items(since_unix=since_unix, channel=channel, keywords=keywords))

    # 2. macOS chat.db if channel allows sms
    if channel in ("any", "sms") and platform.system() == "Darwin" and cfg.get("smsMode") == "mac_chatdb":
        mac_items, mac_err = read_recent_mac_sms(since_unix=since_unix, limit=15, keywords=keywords)
        items.extend(mac_items)
        if mac_err:
            errors.append(f"SMS: {mac_err}")

    # 3. IMAP if channel allows email & configured
    em_cfg = cfg.get("email") or {}
    if channel in ("any", "email") and em_cfg.get("user") and em_cfg.get("authCode"):
        em_items, em_err = read_recent_email_otps(since_unix=since_unix, keywords=keywords)
        items.extend(em_items)
        if em_err:
            errors.append(f"Email: {em_err}")

    items.sort(key=lambda x: x.get("ts", 0), reverse=True)
    if not include_non_otp:
        otp_only = [it for it in items if it.get("code")]
    else:
        otp_only = items

    best = next((it for it in items if it.get("code") and not _is_consumed(it["id"])), None)
    if not best:
        best = next((it for it in items if it.get("code")), None)

    return {
        "ok": True,
        "latest": best,
        "items": otp_only[:15],
        "errors": errors,
    }


def wait_for_otp(
    channel: str = "any",
    since_unix: Optional[float] = None,
    keywords: Optional[List[str]] = None,
    timeout: int = 60,
    consume: bool = True,
) -> Dict[str, Any]:
    since = float(since_unix) if since_unix else (time.time() - 10)
    deadline = time.time() + max(3, min(int(timeout), 120))
    while time.time() < deadline:
        res = get_latest_otps(channel=channel, since_unix=since, keywords=keywords, include_non_otp=False)
        for it in res.get("items") or []:
            if it.get("code") and not _is_consumed(it["id"]):
                if consume:
                    _mark_consumed(it["id"])
                return {"ok": True, "found": True, "otp": it}
        time.sleep(2.0)
    return {"ok": True, "found": False, "otp": None, "message": "等待超时，未收到新的验证码。"}


# ===== 6. Autofill Profile (Auto-Hydrated from resume.json) & Apply Queue =====

def build_profile_from_resume(resume_path: Path) -> Dict[str, Any]:
    raw = _load_json(resume_path, {})
    basics = raw.get("basics") or {}
    meta = basics.get("meta") or []
    meta_str = " ".join(str(x) for x in meta)

    phone_m = re.search(r"1[3-9]\d[\-\s]?\d{4}[\-\s]?\d{4}", meta_str)
    email_m = re.search(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}", meta_str)
    gender = "男" if "男" in meta_str else ("女" if "女" in meta_str else "")
    political = next((p for p in ("中共党员", "中共预备党员", "共青团员", "群众") if p in meta_str), "共青团员")

    edu_list = raw.get("education") or []
    edu0 = edu_list[0] if edu_list else {}
    edu_details_txt = " ".join(f"{d.get('label', '')} {d.get('value', '')}" for d in (edu0.get("details") or []))
    gpa_m = re.search(r"GPA\s*([0-9]\.[0-9]{1,2}(?:/[0-9]\.[0-9])?)", edu_details_txt, re.I)
    rank_m = re.search(r"排名\s*([0-9]+/[0-9]+|前\s*[0-9]+%)", edu_details_txt)
    period = str(edu0.get("period") or "2023.09 - 2027.06")
    p_parts = re.split(r"\s*[-–—~至]\s*", period)
    edu_start = p_parts[0] if len(p_parts) >= 1 else "2023-09"
    edu_end = p_parts[1] if len(p_parts) >= 2 else "2027-06"
    degree = "硕士" if "硕士" in edu_details_txt or "研究生" in str(edu0.get("major", "")) else "本科"

    experiences = []
    projects = []
    for sec in raw.get("sections") or []:
        sid = str(sec.get("id") or "").lower()
        stitle = str(sec.get("title") or "")
        is_proj = "project" in sid or "项目" in stitle or "校园" in stitle
        for item in sec.get("items") or []:
            bullets_txt = "\n".join(
                f"• {b.get('label') + '：' if b.get('label') else ''}{b.get('text', '')}"
                for b in (item.get("bullets") or [])
            )
            entry = {
                "org": item.get("org") or "",
                "role": item.get("role") or "",
                "period": item.get("period") or "",
                "description": bullets_txt,
            }
            if is_proj:
                projects.append(entry)
            else:
                experiences.append(entry)

    skills_txt = "；".join(
        f"{s.get('label')}：{s.get('text')}" if s.get("label") else str(s.get("text") or "")
        for s in (raw.get("skills") or [])
    )

    return {
        "basics": {
            "name": basics.get("name") or "",
            "gender": gender,
            "phone": re.sub(r"[\-\s]", "", phone_m.group(0)) if phone_m else "",
            "email": email_m.group(0) if email_m else "",
            "politicalStatus": political,
            "birthDate": "",
            "idCard": "",
            "currentCity": "北京",
            "expectedCities": "北京、上海、杭州、深圳",
            "expectedSalary": "面议",
            "availableDate": "随时可到岗 / 2027年毕业",
            "wechat": "",
            "portfolioUrl": "",
        },
        "education": {
            "school": edu0.get("school") or "",
            "college": str(edu0.get("major") or "").split("·")[0].strip() if "·" in str(edu0.get("major") or "") else "",
            "major": str(edu0.get("major") or "").split("·")[-1].strip(),
            "degree": degree,
            "startDate": edu_start.replace(".", "-"),
            "endDate": edu_end.replace(".", "-"),
            "gpa": gpa_m.group(1) if gpa_m else "",
            "rank": rank_m.group(1) if rank_m else "",
            "honors": next((d.get("value", "") for d in (edu0.get("details") or []) if "荣誉" in str(d.get("label", ""))), ""),
        },
        "experiences": experiences[:4],
        "projects": projects[:4],
        "skills": skills_txt,
        "selfIntro": f"具备扎实的商业分析与项目落地能力，熟悉{skills_txt[:60]}，能够快速上手业务推进并交付可量化结果。",
        "qaBank": [
            {"q": "到岗时间 / 可实习时长", "a": "一周可出勤 4-5 天，可持续实习 3-6 个月，最快 1 周内到岗。"},
            {"q": "是否接受调剂", "a": "优先意向岗位，同时也愿意根据公司业务需要接受相关方向的合理调剂。"},
            {"q": "期望薪资", "a": "遵循公司校招/实习统一职级薪酬体系（面议）。"},
            {"q": "投递渠道 / 信息来源", "a": "公司官方校园招聘网站 / 校园内推。"},
            {"q": "个人优势 / 为什么选择我们", "a": "对行业与产品有长期关注，过往经历在数据分析、内容增长与跨团队协作中均有可复用的落地成果，希望在贵司平台持续创造业务价值。"},
        ],
        "updatedAt": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


def load_autofill_profile(resume_path: Path) -> Dict[str, Any]:
    prof = _load_json(PROFILE_PATH, None)
    if not isinstance(prof, dict) or not prof.get("basics"):
        prof = build_profile_from_resume(resume_path)
        _save_json(PROFILE_PATH, prof)
    return prof


def save_autofill_profile(prof: Dict[str, Any]) -> Dict[str, Any]:
    prof["updatedAt"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    _save_json(PROFILE_PATH, prof)
    return prof


def load_apply_queue() -> List[Dict[str, Any]]:
    q = _load_json(QUEUE_PATH, [])
    return q if isinstance(q, list) else []


def upsert_apply_queue(item: Dict[str, Any]) -> List[Dict[str, Any]]:
    queue = load_apply_queue()
    jid = str(item.get("id") or f"q_{int(time.time() * 1000)}")
    item["id"] = jid
    item.setdefault("status", "待投递")
    item["updatedAt"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

    found = False
    for idx, cur in enumerate(queue):
        if cur.get("id") == jid or (item.get("url") and cur.get("url") == item.get("url")):
            queue[idx] = {**cur, **item}
            found = True
            break
    if not found:
        queue.insert(0, item)
    _save_json(QUEUE_PATH, queue[:200])
    return queue


def remove_from_apply_queue(jid: str) -> List[Dict[str, Any]]:
    queue = [x for x in load_apply_queue() if x.get("id") != jid]
    _save_json(QUEUE_PATH, queue)
    return queue


# ===== 7. Environment Diagnosis & Extension Zip Packager =====

def diagnose_environment(port: int = 8765, resume_path: Optional[Path] = None) -> Dict[str, Any]:
    cfg = load_otp_config(mask_secrets=True)
    mac_check = check_mac_chatdb_access()
    lan_ip = get_local_lan_ip()
    em = cfg.get("email") or {}
    email_ready = bool(em.get("user") and em.get("hasAuthCode"))

    try:
        import importlib.util
        has_playwright = importlib.util.find_spec("playwright") is not None
    except Exception:
        has_playwright = False

    ext_ready = (EXTENSION_DIR / "manifest.json").exists()
    prof = load_autofill_profile(resume_path) if resume_path else _load_json(PROFILE_PATH, {})
    profile_ready = bool((prof.get("basics") or {}).get("name") and (prof.get("basics") or {}).get("phone"))
    sms_ready = bool(
        (cfg.get("smsMode") == "mac_chatdb" and mac_check.get("ok"))
        or len(list_webhook_items(channel="sms")) > 0
    )

    return {
        "ok": True,
        "os": platform.system(),
        "osRelease": platform.release(),
        "pythonVersion": platform.python_version(),
        "lanIp": lan_ip,
        "port": port,
        "webhookLocalUrl": f"http://127.0.0.1:{port}/api/otp/webhook",
        "webhookLanUrl": f"http://{lan_ip}:{port}/api/otp/webhook",
        "macChatDb": mac_check,
        "hasPlaywright": has_playwright,
        "extensionReady": ext_ready,
        "extensionPath": str(EXTENSION_DIR),
        "emailPresets": EMAIL_PRESETS,
        "steps": {
            "profile": profile_ready,
            "sms": sms_ready,
            "email": email_ready,
            "extension": ext_ready,
        },
        "config": cfg,
    }


def build_extension_zip_bytes() -> bytes:
    buf = BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        if EXTENSION_DIR.exists():
            for fp in sorted(EXTENSION_DIR.rglob("*")):
                if fp.is_file() and not fp.name.startswith("."):
                    arcname = f"resume-craft-autofill/{fp.relative_to(EXTENSION_DIR).as_posix()}"
                    zf.write(fp, arcname)
    return buf.getvalue()
