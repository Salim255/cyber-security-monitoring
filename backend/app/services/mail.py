"""Offline MIME delivery with explicit loopback-only SMTP support."""

import os, smtplib
from email.message import EmailMessage
from ..core.database import DATA


def deliver(message: EmailMessage, id: int):
    transport = os.environ.get("EMAIL_TRANSPORT", "local_outbox")
    if transport not in ["local_outbox", "local_smtp"]:
        raise ValueError("Unsupported transport; external SMTP is disabled")
    out = DATA / "outbox"
    out.mkdir(exist_ok=True)
    tmp = out / f"{id}.tmp"
    tmp.write_bytes(message.as_bytes())
    tmp.replace(out / f"{id}.eml")
    if transport == "local_outbox":
        return "stored_locally"
    host = os.environ.get("LOCAL_SMTP_HOST", "127.0.0.1")
    port = int(os.environ.get("LOCAL_SMTP_PORT", "1025"))
    if host not in ["127.0.0.1", "::1"] or not 1024 <= port <= 65535:
        raise ValueError("SMTP must use an unprivileged numeric loopback destination")
    with smtplib.SMTP(host, port, timeout=5) as smtp:
        smtp.send_message(message)
    return "accepted_by_local_smtp"
