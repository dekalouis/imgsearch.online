import hashlib
import hmac
import logging
import uuid
from datetime import datetime, timedelta, timezone

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user_id, get_db
from app.config import settings
from app.models.enums import PlanType
from app.models.lemonsqueezy_event import LemonSqueezyEvent
from app.models.user import User
from app.services.rate_limit import check_rate_limit

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/lemonsqueezy", tags=["lemonsqueezy"])

LS_API_BASE = "https://api.lemonsqueezy.com/v1"


def _ls_headers() -> dict:
    return {
        "Authorization": f"Bearer {settings.LEMONSQUEEZY_API_KEY}",
        "Accept": "application/vnd.api+json",
        "Content-Type": "application/vnd.api+json",
    }


# ── Checkout session ──────────────────────────────────────────────────────────


@router.post("/create-checkout-session")
async def create_checkout_session(
    db: AsyncSession = Depends(get_db),
    user_id: str | None = Depends(get_current_user_id),
):
    if user_id is None:
        raise HTTPException(status_code=401, detail="Authentication required")
    if not settings.LEMONSQUEEZY_API_KEY or not settings.LEMONSQUEEZY_PRO_VARIANT_ID:
        raise HTTPException(status_code=503, detail="Payments not configured")

    allowed, _ = await check_rate_limit(f"checkout:{user_id}", settings.CHECKOUT_RATE_PER_HOUR, 3600)
    if not allowed:
        raise HTTPException(status_code=429, detail="Too many checkout requests")

    user = await db.get(User, uuid.UUID(user_id))
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    # If subscription is active (not in grace), block duplicate checkout
    if user.lemonsqueezy_subscription_id and user.plan == PlanType.PRO and not user.pro_expires_at:
        raise HTTPException(status_code=409, detail="Already subscribed to Pro")

    # Resume a canceled (grace period) subscription instead of creating a new checkout
    if (
        user.lemonsqueezy_subscription_id
        and user.plan == PlanType.PRO
        and user.pro_expires_at
        and user.pro_expires_at > datetime.now(timezone.utc)
    ):
        async with httpx.AsyncClient() as client:
            resp = await client.patch(
                f"{LS_API_BASE}/subscriptions/{user.lemonsqueezy_subscription_id}",
                headers=_ls_headers(),
                json={
                    "data": {
                        "type": "subscriptions",
                        "id": str(user.lemonsqueezy_subscription_id),
                        "attributes": {"cancelled": False},
                    }
                },
                timeout=15,
            )
        if resp.status_code not in (200, 201):
            logger.error("LS resume subscription failed: status=%s body=%s", resp.status_code, resp.text)
            raise HTTPException(status_code=502, detail="Failed to resume subscription")
        data = resp.json().get("data", {})
        checkout_url = data.get("attributes", {}).get("urls", {}).get("customer_portal") or settings.LEMONSQUEEZY_SUCCESS_URL
        user.pro_expires_at = None
        await db.commit()
        logger.info("LemonSqueezy subscription %s resumed for user %s", user.lemonsqueezy_subscription_id, user_id)
        return {"checkout_url": checkout_url}

    if not settings.LEMONSQUEEZY_SUCCESS_URL:
        raise HTTPException(status_code=503, detail="LEMONSQUEEZY_SUCCESS_URL must be configured")

    checkout_payload = {
        "data": {
            "type": "checkouts",
            "attributes": {
                "custom_price": None,
                "product_options": {
                    "redirect_url": settings.LEMONSQUEEZY_SUCCESS_URL,
                },
                "checkout_options": {
                    "embed": False,
                    "media": True,
                    "logo": True,
                },
                "checkout_data": {
                    "email": user.email,
                    "custom": {"user_id": user_id},
                },
            },
            "relationships": {
                "store": {
                    "data": {"type": "stores", "id": str(settings.LEMONSQUEEZY_STORE_ID)}
                },
                "variant": {
                    "data": {"type": "variants", "id": str(settings.LEMONSQUEEZY_PRO_VARIANT_ID)}
                },
            },
        }
    }

    async with httpx.AsyncClient() as client:
        resp = await client.post(
            f"{LS_API_BASE}/checkouts",
            headers=_ls_headers(),
            json=checkout_payload,
            timeout=15,
        )

    if resp.status_code not in (200, 201):
        logger.error("LS create checkout failed: status=%s body=%s", resp.status_code, resp.text)
        raise HTTPException(status_code=502, detail="Failed to create checkout session")

    checkout_url = resp.json().get("data", {}).get("attributes", {}).get("url")
    if not checkout_url:
        logger.error("LS create checkout response missing URL")
        raise HTTPException(status_code=502, detail="Failed to retrieve checkout URL")

    logger.info("LemonSqueezy checkout created for user %s", user_id)
    return {"checkout_url": checkout_url}


# ── Cancel subscription ───────────────────────────────────────────────────────


@router.post("/cancel-subscription")
async def cancel_subscription(
    db: AsyncSession = Depends(get_db),
    user_id: str | None = Depends(get_current_user_id),
):
    if user_id is None:
        raise HTTPException(status_code=401, detail="Authentication required")
    if not settings.LEMONSQUEEZY_API_KEY:
        raise HTTPException(status_code=503, detail="Payments not configured")

    allowed, _ = await check_rate_limit(f"cancel:{user_id}", settings.CHECKOUT_RATE_PER_HOUR, 3600)
    if not allowed:
        raise HTTPException(status_code=429, detail="Too many requests")

    user = await db.get(User, uuid.UUID(user_id))
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if not user.lemonsqueezy_subscription_id:
        raise HTTPException(status_code=400, detail="No active subscription found")

    subscription_id = user.lemonsqueezy_subscription_id

    async with httpx.AsyncClient() as client:
        resp = await client.patch(
            f"{LS_API_BASE}/subscriptions/{subscription_id}",
            headers=_ls_headers(),
            json={
                "data": {
                    "type": "subscriptions",
                    "id": str(subscription_id),
                    "attributes": {"cancelled": True},
                }
            },
            timeout=15,
        )

    if resp.status_code == 404:
        logger.warning("LS subscription %s not found during cancel; clearing locally", subscription_id)
    elif resp.status_code not in (200, 201):
        logger.error("LS cancel subscription failed: status=%s body=%s", resp.status_code, resp.text)
        raise HTTPException(status_code=502, detail="Failed to cancel subscription")

    # Keep plan=PRO until grace period expires. Cron handles the actual downgrade.
    user.lemonsqueezy_subscription_id = None
    user.pro_renews_at = None
    user.pro_expires_at = datetime.now(timezone.utc) + settings.subscription_grace_period
    await db.commit()
    logger.info("LS subscription %s canceled for user %s — Pro access until %s", subscription_id, user_id, user.pro_expires_at)
    return Response(status_code=204)


# ── Webhook ───────────────────────────────────────────────────────────────────


@router.post("/webhook")
async def lemonsqueezy_webhook(request: Request, db: AsyncSession = Depends(get_db)):
    raw_body = await request.body()
    signature = request.headers.get("x-signature", "")

    if not settings.LEMONSQUEEZY_WEBHOOK_SECRET:
        logger.error("LEMONSQUEEZY_WEBHOOK_SECRET not configured — rejecting webhook")
        return Response(status_code=400)

    expected = hmac.new(
        settings.LEMONSQUEEZY_WEBHOOK_SECRET.encode("utf-8"),
        raw_body,
        hashlib.sha256,
    ).hexdigest()

    if not hmac.compare_digest(expected, signature):
        logger.error("LemonSqueezy webhook signature mismatch")
        return Response(status_code=400)

    try:
        import json
        event = json.loads(raw_body)
    except Exception:
        logger.error("LemonSqueezy webhook JSON parse failed")
        return Response(status_code=400)

    meta = event.get("meta", {})
    event_name = meta.get("event_name", "")
    data = event.get("data", {})
    data_id = data.get("id", "")

    # Deduplication key: event_name + data_id
    dedup_id = f"{event_name}:{data_id}"
    if not dedup_id or dedup_id == ":":
        logger.error("LemonSqueezy webhook: could not build dedup key")
        return Response(status_code=400)

    if await db.get(LemonSqueezyEvent, dedup_id):
        return Response(status_code=200)  # already processed

    if event_name == "subscription_created":
        await _handle_subscription_created(db, meta, data)
    elif event_name == "subscription_payment_success":
        await _handle_payment_success(db, data)
    elif event_name == "subscription_cancelled":
        await _handle_subscription_cancelled(db, data)
    elif event_name == "subscription_expired":
        await _handle_subscription_expired(db, data)
    elif event_name == "subscription_updated":
        await _handle_subscription_updated(db, data)
    elif event_name == "subscription_payment_failed":
        await _handle_payment_failed(db, data)

    db.add(LemonSqueezyEvent(id=dedup_id))
    await db.commit()
    return Response(status_code=200)


async def _find_user_by_custom_data(db: AsyncSession, meta: dict, data: dict) -> User | None:
    """Resolve user by custom_data.user_id (set at checkout), then fall back to customer_id."""
    custom = meta.get("custom_data") or {}
    user_id_str = custom.get("user_id")
    if user_id_str:
        try:
            user = await db.get(User, uuid.UUID(user_id_str))
            if user:
                return user
        except Exception:
            pass

    # Fallback: match by lemonsqueezy_customer_id
    attributes = data.get("attributes", {})
    customer_id = str(attributes.get("customer_id", "")) if attributes.get("customer_id") else None
    if customer_id:
        result = await db.execute(select(User).where(User.lemonsqueezy_customer_id == customer_id))
        return result.scalar_one_or_none()

    return None


async def _handle_subscription_created(db: AsyncSession, meta: dict, data: dict) -> None:
    """First payment succeeded — upgrade user to PRO."""
    user = await _find_user_by_custom_data(db, meta, data)
    if not user:
        logger.warning("subscription_created: no user found for event data %s", data.get("id"))
        return

    attributes = data.get("attributes", {})
    user.lemonsqueezy_subscription_id = str(data.get("id", ""))
    user.lemonsqueezy_customer_id = str(attributes.get("customer_id", "")) or None
    user.plan = PlanType.PRO
    user.pro_expires_at = None
    renews_at_str = attributes.get("renews_at")
    try:
        user.pro_renews_at = datetime.fromisoformat(renews_at_str.replace("Z", "+00:00")) if renews_at_str else datetime.now(timezone.utc) + timedelta(days=30)
    except Exception:
        user.pro_renews_at = datetime.now(timezone.utc) + timedelta(days=30)
    logger.info("LS subscription %s created — user %s upgraded to PRO, renews %s", data.get("id"), user.id, user.pro_renews_at)


async def _handle_payment_success(db: AsyncSession, data: dict) -> None:
    """Recurring payment succeeded — confirm PRO and advance renewal date."""
    sub_id = str(data.get("id", ""))
    if not sub_id:
        return
    result = await db.execute(select(User).where(User.lemonsqueezy_subscription_id == sub_id))
    user = result.scalar_one_or_none()
    if not user:
        return
    if user.plan != PlanType.PRO:
        user.plan = PlanType.PRO
        logger.info("LS payment_success — re-confirmed PRO for subscription %s", sub_id)
    user.pro_expires_at = None
    attributes = data.get("attributes", {})
    renews_at_str = attributes.get("renews_at")
    try:
        user.pro_renews_at = datetime.fromisoformat(renews_at_str.replace("Z", "+00:00")) if renews_at_str else datetime.now(timezone.utc) + timedelta(days=30)
    except Exception:
        user.pro_renews_at = datetime.now(timezone.utc) + timedelta(days=30)
    logger.info("LS payment_success for subscription %s — next billing %s", sub_id, user.pro_renews_at)


async def _handle_payment_failed(db: AsyncSession, data: dict) -> None:
    """Recurring payment failed — cut PRO access immediately; keep subscription_id
    so a later subscription_payment_success (dunning retry succeeds) reactivates PRO."""
    sub_id = str(data.get("id", ""))
    if not sub_id:
        return
    result = await db.execute(select(User).where(User.lemonsqueezy_subscription_id == sub_id))
    user = result.scalar_one_or_none()
    if not user:
        return
    user.plan = PlanType.FREE
    user.pro_expires_at = None
    logger.warning("LS payment_failed for subscription %s — user %s downgraded to FREE pending retry", sub_id, user.id)


async def _handle_subscription_cancelled(db: AsyncSession, data: dict) -> None:
    """Subscription cancelled — set grace period if not already set; downgrade immediately otherwise."""
    sub_id = str(data.get("id", ""))
    if not sub_id:
        return
    result = await db.execute(select(User).where(User.lemonsqueezy_subscription_id == sub_id))
    user = result.scalar_one_or_none()
    if not user:
        return

    if user.pro_expires_at and user.pro_expires_at > datetime.now(timezone.utc):
        # User already cancelled via the app — grace period already in place
        user.lemonsqueezy_subscription_id = None
        user.pro_renews_at = None
        logger.info("LS subscription %s cancelled (user-initiated) — grace until %s", sub_id, user.pro_expires_at)
    else:
        # Provider-side cancellation (e.g. payment failure) — downgrade immediately
        user.plan = PlanType.FREE
        user.lemonsqueezy_subscription_id = None
        user.pro_expires_at = None
        user.pro_renews_at = None
        logger.info("LS subscription %s cancelled (provider-side) — user %s downgraded to FREE", sub_id, user.id)


async def _handle_subscription_expired(db: AsyncSession, data: dict) -> None:
    """Subscription expired — immediately downgrade to FREE."""
    sub_id = str(data.get("id", ""))
    if not sub_id:
        return
    result = await db.execute(select(User).where(User.lemonsqueezy_subscription_id == sub_id))
    user = result.scalar_one_or_none()
    if not user:
        return
    user.plan = PlanType.FREE
    user.lemonsqueezy_subscription_id = None
    user.pro_expires_at = None
    user.pro_renews_at = None
    logger.info("LS subscription %s expired — user %s downgraded to FREE", sub_id, user.id)


async def _handle_subscription_updated(db: AsyncSession, data: dict) -> None:
    """Subscription updated — sync renewal date."""
    sub_id = str(data.get("id", ""))
    if not sub_id:
        return
    result = await db.execute(select(User).where(User.lemonsqueezy_subscription_id == sub_id))
    user = result.scalar_one_or_none()
    if not user:
        return
    attributes = data.get("attributes", {})
    renews_at_str = attributes.get("renews_at")
    if renews_at_str:
        try:
            user.pro_renews_at = datetime.fromisoformat(renews_at_str.replace("Z", "+00:00"))
            logger.info("LS subscription %s updated — next billing %s", sub_id, user.pro_renews_at)
        except Exception:
            pass
