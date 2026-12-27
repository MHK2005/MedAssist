"""Outgoing email and SMS.

No provider is assumed. With SMTP_HOST unset, email is only logged, and in
development the caller can show the link on screen. With SMS_PROVIDER=none
phone verification is reported as unavailable instead of pretending to work.
"""

from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage

import httpx

from app.core.config import get_settings

log = logging.getLogger("medassist.mail")


def email_configured() -> bool:
    return bool(get_settings().SMTP_HOST)


def sms_configured() -> bool:
    s = get_settings()
    return s.SMS_PROVIDER == "twilio" and bool(
        s.TWILIO_ACCOUNT_SID and s.TWILIO_AUTH_TOKEN and s.TWILIO_FROM_NUMBER
    )


def send_email(to: str, subject: str, body: str) -> bool:
    """True when handed to an SMTP server. False when email is not configured
    or the send failed; the failure is logged, never raised to the user."""
    s = get_settings()
    if not s.SMTP_HOST:
        log.info("Email not configured. Would send to %s: %s\n%s", to, subject, body)
        return False
    message = EmailMessage()
    message["From"], message["To"], message["Subject"] = s.SMTP_FROM, to, subject
    message.set_content(body)
    try:
        with smtplib.SMTP(s.SMTP_HOST, s.SMTP_PORT, timeout=10) as server:
            if s.SMTP_STARTTLS:
                server.starttls()
            if s.SMTP_USER:
                server.login(s.SMTP_USER, s.SMTP_PASSWORD)
            server.send_message(message)
        return True
    except Exception:  # noqa: BLE001
        log.exception("Sending email to %s failed", to)
        return False


def send_sms(to: str, text: str) -> bool:
    s = get_settings()
    if not sms_configured():
        return False
    try:
        response = httpx.post(
            f"https://api.twilio.com/2010-04-01/Accounts/{s.TWILIO_ACCOUNT_SID}/Messages.json",
            data={"To": to, "From": s.TWILIO_FROM_NUMBER, "Body": text},
            auth=(s.TWILIO_ACCOUNT_SID, s.TWILIO_AUTH_TOKEN),
            timeout=10,
        )
        return response.status_code < 300
    except Exception:  # noqa: BLE001
        log.exception("Sending SMS failed")
        return False
