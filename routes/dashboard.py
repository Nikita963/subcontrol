"""Dashboard routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from database.session import get_db
from routes.dependencies import get_current_user, get_current_user_optional
from services.stats_service import get_dashboard_stats
from services.subscription_service import list_subscriptions

router = APIRouter(tags=["dashboard"])
templates = Jinja2Templates(directory="templates")

PERIOD_LABELS = {
    "monthly": "Ежемесячно",
    "yearly": "Ежегодно",
}


def _format_currency(amount, currency: str) -> str:
    symbol = "₽" if currency == "RUB" else currency
    return f"{amount:.0f} {symbol}"


@router.get("/dashboard", response_class=HTMLResponse, response_model=None)
async def dashboard_page(
    request: Request,
    db: Session = Depends(get_db),
    user=Depends(get_current_user_optional),
) -> HTMLResponse | RedirectResponse:
    """Render dashboard with statistics and subscriptions table."""
    if user is None:
        return RedirectResponse(url="/login")

    stats = get_dashboard_stats(db, user.id)
    subscriptions = list_subscriptions(db, user.id)
    flash = request.query_params.get("flash")

    return templates.TemplateResponse(
        request,
        "dashboard.html",
        {
            "user": user,
            "stats": stats,
            "subscriptions": subscriptions,
            "period_labels": PERIOD_LABELS,
            "format_currency": _format_currency,
            "flash": flash,
        },
    )


@router.get("/dashboard/stats")
async def dashboard_stats_api(
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
) -> dict:
    """Return dashboard statistics as JSON."""
    stats = get_dashboard_stats(db, user.id)
    return {
        "monthly_total": float(stats.monthly_total),
        "yearly_total": float(stats.yearly_total),
        "active_count": stats.active_count,
        "nearest": {
            "service_name": stats.nearest_service_name,
            "amount": float(stats.nearest_amount) if stats.nearest_amount else None,
            "currency": stats.nearest_currency,
            "days_until": stats.nearest_days,
        },
    }
