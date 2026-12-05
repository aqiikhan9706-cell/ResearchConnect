from datetime import datetime

from pydantic import BaseModel, ConfigDict


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    title: str
    message: str
    notification_type: str
    link_url: str | None
    is_read: bool
    created_at: datetime


class EmailPreferenceUpdate(BaseModel):
    email_opt_in: bool
    notify_on_match: bool = True
    notify_on_application: bool = True
    notify_on_status_change: bool = True


class EmailPreferenceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    email_opt_in: bool
    notify_on_match: bool
    notify_on_application: bool
    notify_on_status_change: bool
    updated_at: datetime


class EmailLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    recipient_email: str
    subject: str
    status: str
    error_message: str | None
    created_at: datetime
