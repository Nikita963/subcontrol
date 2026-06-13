"""Statistics calculation service for dashboard metrics."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from dateutil.relativedelta import relativedelta
from sqlalchemy.orm import Session

from models.subscription import Subscription, SubscriptionPeriod
from services.subscription_service import list_subscriptions


@dataclass
class DashboardStats:
    """Aggregated dashboard statistics."""

    monthly_total: Decimal
    yearly_total: Decimal
    active_count: int
    nearest_service_name: str | None
    nearest_amount: Decimal | None
    nearest_currency: str | None
    nearest_days: int | None


def _payments_in_month(subscription: Subscription, year: int, month: int) -> int:
    """Count how many times a subscription charges in a given calendar month."""
    month_start = date(year, month, 1)
    if month == 12:
        month_end = date(year + 1, 1, 1) - timedelta(days=1)
    else:
        month_end = date(year, month + 1, 1) - timedelta(days=1)

    payment_date = subscription.next_payment_date
    count = 0

    if subscription.period == SubscriptionPeriod.MONTHLY:
        # Walk backward to the first payment date in or before this month.
        while payment_date > month_end:
            payment_date -= relativedelta(months=1)
        while payment_date >= month_start and payment_date <= month_end:
            count += 1
            payment_date += relativedelta(months=1)
    elif subscription.period == SubscriptionPeriod.YEARLY:
        while payment_date > month_end:
            payment_date -= relativedelta(years=1)
        while payment_date >= month_start and payment_date <= month_end:
            count += 1
            payment_date += relativedelta(years=1)

    return count


def calculate_monthly_expenses(subscriptions: list[Subscription], reference: date | None = None) -> Decimal:
    """Sum all subscription charges occurring in the current month."""
    today = reference or date.today()
    total = Decimal("0.00")

    for subscription in subscriptions:
        payments = _payments_in_month(subscription, today.year, today.month)
        total += subscription.amount * payments

    return total.quantize(Decimal("0.01"))


def calculate_yearly_expenses(subscriptions: list[Subscription], reference: date | None = None) -> Decimal:
    """Sum all subscription charges from January 1 of the current year until today."""
    today = reference or date.today()
    year_start = date(today.year, 1, 1)
    total = Decimal("0.00")

    for subscription in subscriptions:
        payment_date = subscription.next_payment_date

        if subscription.period == SubscriptionPeriod.MONTHLY:
            while payment_date > today:
                payment_date -= relativedelta(months=1)
            while payment_date >= year_start:
                total += subscription.amount
                payment_date -= relativedelta(months=1)
        elif subscription.period == SubscriptionPeriod.YEARLY:
            while payment_date > today:
                payment_date -= relativedelta(years=1)
            while payment_date >= year_start:
                total += subscription.amount
                payment_date -= relativedelta(years=1)

    return total.quantize(Decimal("0.01"))


def get_nearest_subscription(subscriptions: list[Subscription], reference: date | None = None) -> Subscription | None:
    """Return the subscription with the closest upcoming payment."""
    today = reference or date.today()
    upcoming = [s for s in subscriptions if s.next_payment_date >= today]
    if not upcoming:
        return None
    return min(upcoming, key=lambda s: s.next_payment_date)


def days_until_payment(subscription: Subscription, reference: date | None = None) -> int:
    """Calculate days until the next payment date."""
    today = reference or date.today()
    return (subscription.next_payment_date - today).days


def get_dashboard_stats(db: Session, user_id: int, reference: date | None = None) -> DashboardStats:
    """Build dashboard statistics for a user."""
    subscriptions = list_subscriptions(db, user_id)
    nearest = get_nearest_subscription(subscriptions, reference)

    return DashboardStats(
        monthly_total=calculate_monthly_expenses(subscriptions, reference),
        yearly_total=calculate_yearly_expenses(subscriptions, reference),
        active_count=len(subscriptions),
        nearest_service_name=nearest.service_name if nearest else None,
        nearest_amount=nearest.amount if nearest else None,
        nearest_currency=nearest.currency if nearest else None,
        nearest_days=days_until_payment(nearest, reference) if nearest else None,
    )
