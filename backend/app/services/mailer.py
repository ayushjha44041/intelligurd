import logging
import smtplib
from email.message import EmailMessage

from app.core.config import get_settings

log = logging.getLogger("uvicorn.error")


def send_password_reset(email: str, url: str) -> None:
    settings = get_settings()
    if not settings.smtp_host:
        if settings.environment == "development":
            log.warning("DEVELOPMENT ONLY - password reset link for %s: %s", email, url)
        else:
            log.error("Password reset requested but SMTP is not configured")
        return
    message = EmailMessage()
    message["From"] = settings.smtp_from
    message["To"] = email
    message["Subject"] = "Reset your IntelliGuard AI password"
    message.set_content(
        f"Use this link within {settings.reset_token_minutes} minutes:\n\n{url}\n\n"
        "If you did not request this, ignore this message."
    )
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
            smtp.starttls()
            if settings.smtp_user:
                smtp.login(settings.smtp_user, settings.smtp_password)
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException):
        log.exception("Password reset email could not be sent")
