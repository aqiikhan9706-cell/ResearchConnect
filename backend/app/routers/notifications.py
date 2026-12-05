from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database import get_db
from app.models.notification import EmailLog, Notification
from app.models.user import User
from app.schemas.notification import (
    EmailLogOut,
    EmailPreferenceOut,
    EmailPreferenceUpdate,
    NotificationOut,
)
from app.services.email_service import get_or_create_email_preference

router = APIRouter(prefix="/api/notifications", tags=["Notifications & Email"])


@router.get("", response_model=dict)
def list_notifications(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """List in-app notifications and unread count for the authenticated user."""
    items = (
        db.query(Notification)
        .filter(Notification.user_id == current_user.id)
        .order_by(Notification.created_at.desc())
        .limit(50)
        .all()
    )
    unread_count = sum(1 for item in items if not item.is_read)
    return {
        "unread_count": unread_count,
        "items": [NotificationOut.model_validate(i) for i in items],
    }


@router.post("/{notification_id}/read", response_model=NotificationOut)
def mark_notification_read(
    notification_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationOut:
    """Mark a single notification as read."""
    notif = db.get(Notification, notification_id)
    if notif is None or notif.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")
    notif.is_read = True
    db.commit()
    db.refresh(notif)
    return NotificationOut.model_validate(notif)


@router.post("/read-all")
def mark_all_notifications_read(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Mark all notifications for the current user as read."""
    db.query(Notification).filter(
        Notification.user_id == current_user.id, Notification.is_read.is_(False)
    ).update({"is_read": True})
    db.commit()
    return {"message": "All notifications marked as read."}


@router.get("/email-preferences", response_model=EmailPreferenceOut)
def get_email_preferences(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EmailPreferenceOut:
    """Get the current user's SMTP email opt-in preferences."""
    pref = get_or_create_email_preference(db, current_user.id)
    return EmailPreferenceOut.model_validate(pref)


@router.put("/email-preferences", response_model=EmailPreferenceOut)
def update_email_preferences(
    payload: EmailPreferenceUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EmailPreferenceOut:
    """Update the current user's SMTP email opt-in preferences."""
    pref = get_or_create_email_preference(db, current_user.id)
    pref.email_opt_in = payload.email_opt_in
    pref.notify_on_match = payload.notify_on_match
    pref.notify_on_application = payload.notify_on_application
    pref.notify_on_status_change = payload.notify_on_status_change
    db.commit()
    db.refresh(pref)
    return EmailPreferenceOut.model_validate(pref)


@router.get("/email-logs", response_model=list[EmailLogOut])
def get_my_email_logs(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[EmailLogOut]:
    """List recent outbound email audit logs for the current user."""
    logs = (
        db.query(EmailLog)
        .filter(EmailLog.user_id == current_user.id)
        .order_by(EmailLog.created_at.desc())
        .limit(25)
        .all()
    )
    return [EmailLogOut.model_validate(log) for log in logs]
