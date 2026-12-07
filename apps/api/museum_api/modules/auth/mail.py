import os
import smtplib
import ssl
from dataclasses import dataclass, field
from email.message import EmailMessage

from museum_api.core.settings import load_settings


@dataclass(frozen=True)
class SmtpMailer:
    host: str
    port: int
    security: str
    sender: str
    username: str = field(repr=False)
    password: str = field(repr=False)

    def send(self, recipient, subject, text):
        message = EmailMessage()
        message["From"] = self.sender
        message["To"] = recipient
        message["Subject"] = subject
        message.set_content(text)
        context = ssl.create_default_context()
        if self.security == "ssl":
            smtp = smtplib.SMTP_SSL(self.host, self.port, timeout=8, context=context)
        else:
            smtp = smtplib.SMTP(self.host, self.port, timeout=8)
        with smtp:
            if self.security == "starttls":
                smtp.starttls(context=context)
            if self.username:
                smtp.login(self.username, self.password)
            smtp.send_message(message)


def load_mailer():
    provider = os.getenv("AUTH_EMAIL_PROVIDER", "disabled").strip().lower()
    if provider == "disabled":
        return None
    if provider != "smtp":
        raise RuntimeError("AUTH_EMAIL_PROVIDER must be smtp or disabled.")
    host = os.getenv("AUTH_SMTP_HOST", "").strip()
    sender = os.getenv("AUTH_EMAIL_FROM", "").strip()
    security = os.getenv("AUTH_SMTP_SECURITY", "starttls").strip().lower()
    username = os.getenv("AUTH_SMTP_USERNAME", "")
    password = os.getenv("AUTH_SMTP_PASSWORD", "")
    if not host or not sender or security not in {"starttls", "ssl", "none"} or bool(username) != bool(password):
        raise RuntimeError("Configure the SMTP host, sender, security and credentials.")
    if security == "none" and (
        load_settings().app_env == "production" or host not in {"localhost", "127.0.0.1", "::1"} or username
    ):
        raise RuntimeError("Plain SMTP is only supported for a local mail catcher without credentials.")
    default_port = {"ssl": 465, "starttls": 587, "none": 1025}[security]
    try:
        port = int(os.getenv("AUTH_SMTP_PORT", str(default_port)))
    except ValueError as error:
        raise RuntimeError("AUTH_SMTP_PORT must be numeric.") from error
    if not 1 <= port <= 65535:
        raise RuntimeError("AUTH_SMTP_PORT is out of range.")
    return SmtpMailer(host, port, security, sender, username, password)
