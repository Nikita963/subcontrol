"""Subscription business logic."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from models.subscription import Subscription, SubscriptionPeriod


def list_subscriptions(db: Session, user_id: int) -> list[Subscription]:
    """Return all subscriptions for a user ordered by next payment date."""
    stmt = (
        select(Subscription)
        .where(Subscription.user_id == user_id)
        .order_by(Subscription.next_payment_date.asc())
    )
    return list(db.scalars(stmt).all())


def get_subscription(db: Session, user_id: int, subscription_id: int) -> Subscription | None:
    """Return a subscription if it belongs to the user."""
    return db.scalar(
        select(Subscription).where(
            Subscription.id == subscription_id,
            Subscription.user_id == user_id,
        )
    )


def create_subscription(
    db: Session,
    user_id: int,
    *,
    service_name: str,
    amount: Decimal,
    currency: str,
    next_payment_date: date,
    period: SubscriptionPeriod,
    comment: str | None,
) -> Subscription:
    """Create a new subscription for the user."""
    subscription = Subscription(
        user_id=user_id,
        service_name=service_name.strip(),
        amount=amount,
        currency=currency.upper(),
        next_payment_date=next_payment_date,
        period=period,
        comment=comment.strip() if comment else None,
    )
    db.add(subscription)
    db.commit()
    db.refresh(subscription)
    return subscription


def update_subscription(
    db: Session,
    subscription: Subscription,
    *,
    service_name: str,
    amount: Decimal,
    currency: str,
    next_payment_date: date,
    period: SubscriptionPeriod,
    comment: str | None,
) -> Subscription:
    """Update an existing subscription."""
    subscription.service_name = service_name.strip()
    subscription.amount = amount
    subscription.currency = currency.upper()
    subscription.next_payment_date = next_payment_date
    subscription.period = period
    subscription.comment = comment.strip() if comment else None
    db.commit()
    db.refresh(subscription)
    return subscription


def delete_subscription(db: Session, subscription: Subscription) -> None:
    """Delete a subscription."""
    db.delete(subscription)
    db.commit()
