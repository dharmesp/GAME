"""Sends email from the owner's own Google account (Settings → Email). Needs an app password: Google's 16-letter password for one app, not the account's own password."""
import os, re, smtplib, ssl
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid

class MailErr(Exception): pass

def _open(addr, key):
    """A signed-in connection. MAIL_SMTP (host:port, not encrypted) is only for the tests' stand-in."""
    fake = os.environ.get("MAIL_SMTP")
    if fake: h, p = fake.rsplit(":", 1); s = smtplib.SMTP(h, int(p), timeout=10)
    else: s = smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=20, context=ssl.create_default_context())
    try: s.login(addr, key)
    except Exception: s.close(); raise
    return s

def _why(e):
    if isinstance(e, smtplib.SMTPAuthenticationError): return "Google didn't accept that. Check the Gmail address, and use an app password (16 letters), not your normal password."
    if isinstance(e, smtplib.SMTPRecipientsRefused):
        c, t = next(iter(e.recipients.values())); e = smtplib.SMTPResponseException(c, t)
        if b"5.4.5" not in t and b"limit" not in t.lower(): return "Google says that email address can't get mail. Check it for a typing mistake."
    if isinstance(e, smtplib.SMTPResponseException):
        t = e.smtp_error.decode("utf8", "replace") if isinstance(e.smtp_error, bytes) else str(e.smtp_error)
        return "You reached Google's sending limit for today. Try again tomorrow." if "5.4.5" in t or "limit" in t.lower() else f"Google refused the email (error {e.smtp_code})."
    return "Couldn't reach Google just now. Look in your Gmail's Sent folder before you try again."

def clean(addr, key):
    addr, key = str(addr or "").strip().lower(), re.sub(r"\s", "", str(key or "")).lower()   # Google shows it in four groups with spaces
    if not re.fullmatch(r"[^\s@<>\"',]+@[^\s@<>\"',]+\.[^\s@<>\"',]+", addr) or not addr.isascii() or len(addr) > 120: raise MailErr("Please type your Gmail address.")
    if not re.fullmatch(r"[a-z]{16}", key): raise MailErr("An app password is 16 letters, like abcd efgh ijkl mnop. Your normal password doesn't work here.")
    return addr, key

def check(addr, key):
    try: _open(addr, key).quit()
    except (smtplib.SMTPException, OSError) as e: raise MailErr(_why(e))

def send(addr, key, to, subj, text, html):
    m = EmailMessage(); m["From"] = formataddr(("Dhabadhabi", addr)); m["To"] = to; m["Subject"] = " ".join(subj.split())[:150]; m["Date"] = formatdate(); m["Message-ID"] = make_msgid(domain=addr.split("@")[1])
    m.set_content(text); m.add_alternative(f'<!doctype html><html><head><meta charset="utf-8"></head><body style="margin:0">{html}</body></html>', subtype="html")
    try:
        s = _open(addr, key)
        try: s.send_message(m)
        finally: s.close()
    except (smtplib.SMTPException, OSError) as e: raise MailErr(_why(e))
