import logging
import smtplib
from email.message import EmailMessage

from sqlalchemy.orm import Session

from app.config import settings
from app.models.notification import EmailLog, EmailPreference, Notification
from app.models.user import User

logger = logging.getLogger(__name__)


def create_notification(
    db: Session,
    user_id: int,
    title: str,
    message: str,
    notification_type: str = "system",
    link_url: str | None = None,
    dedupe_key: str | None = None,
) -> Notification:
    """Create an in-app notification with optional deduplication."""
    if dedupe_key:
        existing = (
            db.query(Notification)
            .filter(Notification.user_id == user_id, Notification.dedupe_key == dedupe_key)
            .first()
        )
        if existing is not None:
            return existing

    notif = Notification(
        user_id=user_id,
        title=title[:200],
        message=message,
        notification_type=notification_type,
        link_url=link_url,
        dedupe_key=dedupe_key,
    )
    db.add(notif)
    db.commit()
    db.refresh(notif)
    return notif


def get_or_create_email_preference(db: Session, user_id: int) -> EmailPreference:
    pref = db.query(EmailPreference).filter(EmailPreference.user_id == user_id).first()
    if pref is None:
        pref = EmailPreference(user_id=user_id, email_opt_in=False)
        db.add(pref)
        db.commit()
        db.refresh(pref)
    return pref


def send_notification_email(
    db: Session,
    user: User,
    subject: str,
    body_text: str,
    event_type: str,
    dedupe_key: str | None = None,
) -> EmailLog | None:
    """Send an SMTP email only when opted in, SMTP is configured, and not already sent."""
    if dedupe_key:
        already_logged = db.query(EmailLog).filter(EmailLog.dedupe_key == dedupe_key).first()
        if already_logged is not None:
            return already_logged

    pref = get_or_create_email_preference(db, user.id)
    event_allowed = (
        (event_type == "match" and pref.notify_on_match)
        or (event_type == "application" and pref.notify_on_application)
        or (event_type == "status_update" and pref.notify_on_status_change)
        or event_type == "system"
    )

    if not pref.email_opt_in or not event_allowed:
        log = EmailLog(
            user_id=user.id,
            recipient_email=user.email,
            subject=subject[:255],
            body_preview=body_text[:400],
            dedupe_key=dedupe_key,
            status="skipped_opt_out",
        )
        db.add(log)
        db.commit()
        db.refresh(log)
        return log

    if not settings.is_smtp_configured:
        log = EmailLog(
            user_id=user.id,
            recipient_email=user.email,
            subject=subject[:255],
            body_preview=body_text[:400],
            dedupe_key=dedupe_key,
            status="skipped_no_smtp",
            error_message="SMTP credentials not configured; delivered in-app notification only.",
        )
        db.add(log)
        db.commit()
        db.refresh(log)
        return log

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = settings.SMTP_FROM_EMAIL
    msg["To"] = user.email
    msg.set_content(body_text)

    status = "sent"
    err_msg = None
    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as server:
            if settings.SMTP_USE_TLS:
                server.starttls()
            server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
            server.send_message(msg)
    except Exception as exc:
        logger.warning("SMTP send failed for %s: %s", user.email, exc)
        status = "failed"
        err_msg = str(exc)[:500]

    log = EmailLog(
        user_id=user.id,
        recipient_email=user.email,
        subject=subject[:255],
        body_preview=body_text[:400],
        dedupe_key=dedupe_key,
        status=status,
        error_message=err_msg,
    )
    db.add(log)
    db.commit()
    db.refresh(log)
    return log
