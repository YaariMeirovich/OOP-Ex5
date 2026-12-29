"""Sends the sign-in codes and the updates: Brevo or Resend over HTTPS, or any SMTP server."""
import os
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import parseaddr

import httpx

from backend.core.common import valid_email


def https_provider() -> str:
    """Brevo or Resend, for hosting services that block SMTP."""
    if valid_email(parseaddr(os.getenv("EMAIL_FROM", ""))[1].lower()):
        for name in ("BREVO", "RESEND"):
            if os.getenv(name + "_API_KEY", "").strip():
                return name
    return ""


def daily_limit() -> int:
    value = os.getenv("EMAIL_DAILY_LIMIT", "").strip() or "200"
    if not value.isdigit():
        raise RuntimeError("EMAIL_DAILY_LIMIT must be a whole number")
    return int(value)


def ready() -> bool:
    return bool(https_provider()) or all(os.getenv(name) for name in ("SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD", "SMTP_FROM"))


def send_code(email: str, code: str):
    send(email, "SmartClass sign-in code", f"Your SmartClass code is {code}. It is valid for 5 minutes. Do not share it.")


def send(email: str, subject: str, text: str, html: str = ""):
    """html is the same message for programs that can show it, for example with Hebrew from right to left."""
    provider = https_provider()
    if provider == "BREVO":
        name, address = parseaddr(os.environ["EMAIL_FROM"])
        httpx.post("https://api.brevo.com/v3/smtp/email", timeout=12,
                   headers={"api-key": os.environ["BREVO_API_KEY"].strip()},
                   json={"sender": {"name": name or "SmartClass", "email": address}, "to": [{"email": email}],
                         "subject": subject, "textContent": text, **({"htmlContent": html} if html else {})}).raise_for_status()
        return
    if provider == "RESEND":
        httpx.post("https://api.resend.com/emails", timeout=12,
                   headers={"Authorization": f"Bearer {os.environ['RESEND_API_KEY'].strip()}"},
                   json={"from": os.environ["EMAIL_FROM"], "to": [email], "subject": subject, "text": text, **({"html": html} if html else {})},
                   ).raise_for_status()
        return
    message = EmailMessage()
    message["From"], message["To"] = os.environ["SMTP_FROM"], email
    message["Subject"] = subject
    message.set_content(text)
    if html:
        message.add_alternative(html, subtype="html")
    with smtplib.SMTP(os.environ["SMTP_HOST"], int(os.getenv("SMTP_PORT", "587")), timeout=12) as smtp:
        smtp.starttls(context=ssl.create_default_context())
        smtp.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
        smtp.send_message(message)
