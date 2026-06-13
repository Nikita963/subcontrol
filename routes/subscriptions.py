"""Subscription CRUD routes."""

from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation

from fastapi import APIRouter, Depends, Form, HTTPException, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from database.session import get_db
from models.subscription import SubscriptionPeriod
from routes.dependencies import get_current_user
from services.subscription_service import (
    create_subscription,
    delete_subscription,
    get_subscription,
    list_subscriptions,
    update_subscription,
)

router = APIRouter(prefix="/subscriptions", tags=["subscriptions"])
templates = Jinja2Templates(directory="templates")


class SubscriptionCreate(BaseModel):
    service_name: str = Field(min_length=1, max_length=255)
    amount: Decimal = Field(gt=0)
    currency: str = Field(default="RUB", min_length=3, max_length=3)
    next_payment_date: date
    period: SubscriptionPeriod
    comment: str | None = None


class SubscriptionUpdate(BaseModel):
    service_name: str = Field(min_length=1, max_length=255)
    amount: Decimal = Field(gt=0)
    currency: str = Field(default="RUB", min_length=3, max_length=3)
    next_payment_date: date
    period: SubscriptionPeriod
    comment: str | None = None


def _parse_period(value: str) -> SubscriptionPeriod:
    try:
        return SubscriptionPeriod(value)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid period") from exc


def _parse_amount(value: str) -> Decimal:
    try:
        amount = Decimal(value.replace(",", "."))
    except (InvalidOperation, ValueError) as exc:
        raise HTTPException(status_code=400, detail="Invalid amount") from exc
    if amount <= 0:
        raise HTTPException(status_code=400, detail="Amount must be positive")
    return amount


@router.get("", response_model=None)
async def subscriptions_list(
    request: Request,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
) -> list[dict] | RedirectResponse:
    """Return subscriptions as JSON or redirect browsers to dashboard."""
    accept = request.headers.get("accept", "")
    if "text/html" in accept and "application/json" not in accept:
        return RedirectResponse(url="/dashboard")

    items = list_subscriptions(db, user.id)
    return [
        {
            "id": s.id,
            "service_name": s.service_name,
            "amount": float(s.amount),
            "currency": s.currency,
            "next_payment_date": s.next_payment_date.isoformat(),
            "period": s.period.value,
            "comment": s.comment,
            "created_at": s.created_at.isoformat(),
            "updated_at": s.updated_at.isoformat(),
        }
        for s in items
    ]


@router.get("/api")
async def subscriptions_api_legacy(
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
) -> list[dict]:
    """Legacy JSON endpoint (use GET /subscriptions)."""
    items = list_subscriptions(db, user.id)
    return [
        {
            "id": s.id,
            "service_name": s.service_name,
            "amount": float(s.amount),
            "currency": s.currency,
            "next_payment_date": s.next_payment_date.isoformat(),
            "period": s.period.value,
            "comment": s.comment,
        }
        for s in items
    ]


@router.get("/new", response_class=HTMLResponse)
async def subscription_new_page(request: Request, user=Depends(get_current_user)) -> HTMLResponse:
    """Show create subscription form."""
    return templates.TemplateResponse(
        request,
        "subscription_form.html",
        {"subscription": None, "error": None, "user": user},
    )


@router.get("/{subscription_id}/edit", response_class=HTMLResponse)
async def subscription_edit_page(
    request: Request,
    subscription_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
) -> HTMLResponse:
    """Show edit subscription form."""
    subscription = get_subscription(db, user.id, subscription_id)
    if subscription is None:
        raise HTTPException(status_code=404, detail="Subscription not found")
    return templates.TemplateResponse(
        request,
        "subscription_form.html",
        {"subscription": subscription, "error": None, "user": user},
    )


@router.post("", response_model=None)
async def subscription_create(
    request: Request,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
    service_name: str | None = Form(None),
    amount: str | None = Form(None),
    currency: str = Form("RUB"),
    next_payment_date: date | None = Form(None),
    period: str | None = Form(None),
    comment: str = Form(""),
) -> RedirectResponse | HTMLResponse | dict:
    """Create subscription from HTML form or JSON body."""
    content_type = request.headers.get("content-type", "")
    if "application/json" in content_type:
        payload = SubscriptionCreate.model_validate(await request.json())
        subscription = create_subscription(
            db,
            user.id,
            service_name=payload.service_name,
            amount=payload.amount,
            currency=payload.currency,
            next_payment_date=payload.next_payment_date,
            period=payload.period,
            comment=payload.comment,
        )
        return {
            "id": subscription.id,
            "service_name": subscription.service_name,
            "amount": float(subscription.amount),
            "currency": subscription.currency,
            "next_payment_date": subscription.next_payment_date.isoformat(),
            "period": subscription.period.value,
            "comment": subscription.comment,
        }

    if service_name is None or amount is None or next_payment_date is None or period is None:
        raise HTTPException(status_code=400, detail="Missing required fields")

    try:
        parsed_amount = _parse_amount(amount)
        parsed_period = _parse_period(period)
    except HTTPException as exc:
        return templates.TemplateResponse(
            request,
            "subscription_form.html",
            {"subscription": None, "error": exc.detail, "user": user},
            status_code=exc.status_code,
        )

    create_subscription(
        db,
        user.id,
        service_name=service_name,
        amount=parsed_amount,
        currency=currency,
        next_payment_date=next_payment_date,
        period=parsed_period,
        comment=comment or None,
    )
    return RedirectResponse(url="/dashboard?flash=created", status_code=status.HTTP_303_SEE_OTHER)


@router.post("/{subscription_id}/edit", response_model=None)
async def subscription_update_form(
    request: Request,
    subscription_id: int,
    service_name: str = Form(...),
    amount: str = Form(...),
    currency: str = Form("RUB"),
    next_payment_date: date = Form(...),
    period: str = Form(...),
    comment: str = Form(""),
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
) -> RedirectResponse | HTMLResponse:
    """Update subscription from HTML form."""
    subscription = get_subscription(db, user.id, subscription_id)
    if subscription is None:
        raise HTTPException(status_code=404, detail="Subscription not found")

    try:
        parsed_amount = _parse_amount(amount)
        parsed_period = _parse_period(period)
    except HTTPException as exc:
        return templates.TemplateResponse(
            request,
            "subscription_form.html",
            {"subscription": subscription, "error": exc.detail, "user": user},
            status_code=exc.status_code,
        )

    update_subscription(
        db,
        subscription,
        service_name=service_name,
        amount=parsed_amount,
        currency=currency,
        next_payment_date=next_payment_date,
        period=parsed_period,
        comment=comment or None,
    )
    return RedirectResponse(url="/dashboard?flash=updated", status_code=status.HTTP_303_SEE_OTHER)


@router.post("/{subscription_id}/delete")
async def subscription_delete_form(
    subscription_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
) -> RedirectResponse:
    """Delete subscription from HTML form."""
    subscription = get_subscription(db, user.id, subscription_id)
    if subscription is None:
        raise HTTPException(status_code=404, detail="Subscription not found")
    delete_subscription(db, subscription)
    return RedirectResponse(url="/dashboard?flash=deleted", status_code=status.HTTP_303_SEE_OTHER)


@router.post("/api", status_code=status.HTTP_201_CREATED)
async def subscription_create_api(
    payload: SubscriptionCreate,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
) -> dict:
    """Create subscription via REST API."""
    subscription = create_subscription(
        db,
        user.id,
        service_name=payload.service_name,
        amount=payload.amount,
        currency=payload.currency,
        next_payment_date=payload.next_payment_date,
        period=payload.period,
        comment=payload.comment,
    )
    return {"id": subscription.id, "message": "Subscription created"}


@router.put("/{subscription_id}")
async def subscription_update_api(
    subscription_id: int,
    payload: SubscriptionUpdate,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
) -> dict:
    """Update subscription via REST API."""
    subscription = get_subscription(db, user.id, subscription_id)
    if subscription is None:
        raise HTTPException(status_code=404, detail="Subscription not found")

    update_subscription(
        db,
        subscription,
        service_name=payload.service_name,
        amount=payload.amount,
        currency=payload.currency,
        next_payment_date=payload.next_payment_date,
        period=payload.period,
        comment=payload.comment,
    )
    return {"message": "Subscription updated"}


@router.delete("/{subscription_id}")
async def subscription_delete_api(
    subscription_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
) -> dict:
    """Delete subscription via REST API."""
    subscription = get_subscription(db, user.id, subscription_id)
    if subscription is None:
        raise HTTPException(status_code=404, detail="Subscription not found")
    delete_subscription(db, subscription)
    return {"message": "Subscription deleted"}
