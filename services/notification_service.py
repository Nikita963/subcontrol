"""Email notification service."""

from __future__ import annotations

import logging
from datetime import date, datetime
from decimal import Decimal
from email.message import EmailMessage

import aiosmtplib
from sqlalchemy import select
from sqlalchemy.orm import Session

from config import (
    DEFAULT_NOTIFY_BEFORE_DAYS,
    SMTP_FROM,
    SMTP_HOST,
    SMTP_PASSWORD,
    SMTP_PORT,
    SMTP_USE_TLS,
    SMTP_USER,
)
from database.session import SessionLocal
from models.notification import Notification, NotificationStatus
from models.subscription import Subscription
from services.stats_service import days_until_payment

logger = logging.getLogger(__name__)


def build_notification_text(
    service_name: str,
    amount: Decimal,
    currency: str,
    days_left: int,
) -> str:
    """Build the notification message body."""
    symbol = "₽" if currency == "RUB" else currency
    return (
        f"⚠️ {service_name}\n\n"
        f"{amount:.2f} {symbol}\n\n"
        f"Списание через {days_left} {_days_word(days_left)}.\n\n"
        "Вы всё ещё пользуетесь этим сервисом?\n"
        "Возможно стоит отменить подписку."
    )


def _days_word(days: int) -> str:
    """Return grammatically correct Russian word for days."""
    if 11 <= days % 100 <= 14:
        return "дней"
    last = days % 10
    if last == 1:
        return "день"
    if 2 <= last <= 4:
        return "дня"
    return "дней"


async def send_email(to_email: str, subject: str, body: str) -> bool:
    """Send an email via SMTP or log to console if SMTP is not configured."""
    if not SMTP_HOST:
        logger.info("SMTP not configured. Email to %s:\nSubject: %s\n%s", to_email, subject, body)
        return True

    message = EmailMessage()
    message["From"] = SMTP_FROM
    message["To"] = to_email
    message["Subject"] = subject
    message.set_content(body)

    try:
        await aiosmtplib.send(
            message,
            hostname=SMTP_HOST,
            port=SMTP_PORT,
            username=SMTP_USER or None,
            password=SMTP_PASSWORD or None,
            start_tls=SMTP_USE_TLS,
        )
        return True
    except Exception:
        logger.exception("Failed to send email to %s", to_email)
        return False


def _already_notified(db: Session, subscription_id: int, payment_date: date, days_before: int) -> bool:
    """Check if a notification was already sent for this billing cycle."""
    stmt = select(Notification).where(
        Notification.subscription_id == subscription_id,
        Notification.notify_before_days == days_before,
        Notification.status == NotificationStatus.SENT,
    )
    notifications = db.scalars(stmt).all()
    for notification in notifications:
        if notification.sent_at and notification.sent_at.date() == date.today():
            return True
    return False


async def process_subscription_notifications(db: Session, subscription: Subscription) -> None:
    """Send a reminder if the subscription payment is due within notify_before_days."""
    days_left = days_until_payment(subscription)
    notify_before = DEFAULT_NOTIFY_BEFORE_DAYS

    if days_left != notify_before:
        return

    if _already_notified(db, subscription.id, subscription.next_payment_date, notify_before):
        return

    body = build_notification_text(
        subscription.service_name,
        subscription.amount,
        subscription.currency,
        days_left,
    )
    subject = f"SubControl: списание {subscription.service_name} через {days_left} дн."

    notification = Notification(
        user_id=subscription.user_id,
        subscription_id=subscription.id,
        notify_before_days=notify_before,
        status=NotificationStatus.PENDING,
    )
    db.add(notification)
    db.flush()

    success = await send_email(subscription.user.email, subject, body)
    notification.sent_at = datetime.utcnow()
    notification.status = NotificationStatus.SENT if success else NotificationStatus.FAILED
    db.commit()


async def run_daily_notifications() -> None:
    """Process all subscriptions and send due reminders."""
    db = SessionLocal()
    try:
        subscriptions = list(db.scalars(select(Subscription)).all())
        for subscription in subscriptions:
            await process_subscription_notifications(db, subscription)
    finally:
        db.close()
