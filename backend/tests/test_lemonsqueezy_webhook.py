"""Tests for the LemonSqueezy webhook endpoint."""
import hashlib
import hmac
import json
import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.enums import PlanType
from app.models.lemonsqueezy_event import LemonSqueezyEvent
from app.models.user import User

WEBHOOK_SECRET = "test-webhook-secret"
WEBHOOK_URL = "/api/lemonsqueezy/webhook"


def _sign(body: bytes, secret: str = WEBHOOK_SECRET) -> str:
    return hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def _make_event(event_name: str, sub_id: str, user_id: str, extra_attrs: dict | None = None) -> dict:
    attrs = {"customer_id": 999, "renews_at": "2026-05-23T00:00:00Z", **(extra_attrs or {})}
    return {
        "meta": {
            "event_name": event_name,
            "custom_data": {"user_id": user_id},
        },
        "data": {
            "id": sub_id,
            "attributes": attrs,
        },
    }


@pytest.fixture
def ls_settings(monkeypatch):
    monkeypatch.setattr(settings, "LEMONSQUEEZY_WEBHOOK_SECRET", WEBHOOK_SECRET)


class TestWebhookAuth:
    def test_missing_secret_config_rejects(self, client, monkeypatch):
        monkeypatch.setattr(settings, "LEMONSQUEEZY_WEBHOOK_SECRET", "")
        body = b'{"meta":{"event_name":"subscription_created"},"data":{}}'
        resp = client.post(WEBHOOK_URL, content=body, headers={"x-signature": "anything"})
        assert resp.status_code == 400

    def test_invalid_signature_rejects(self, client, ls_settings):
        body = b'{"meta":{"event_name":"subscription_created"},"data":{}}'
        resp = client.post(WEBHOOK_URL, content=body, headers={"x-signature": "badsig"})
        assert resp.status_code == 400

    def test_valid_signature_accepted(self, client, ls_settings, db_with_user):
        user_id, _ = db_with_user
        sub_id = "sub_001"
        event = _make_event("subscription_created", sub_id, user_id)
        body = json.dumps(event).encode()
        resp = client.post(WEBHOOK_URL, content=body, headers={"x-signature": _sign(body)})
        assert resp.status_code == 200


class TestIdempotency:
    def test_duplicate_event_returns_200_without_reprocessing(self, client, ls_settings, db_with_user):
        user_id, _ = db_with_user
        sub_id = "sub_idem"
        event = _make_event("subscription_created", sub_id, user_id)
        body = json.dumps(event).encode()
        sig = _sign(body)

        resp1 = client.post(WEBHOOK_URL, content=body, headers={"x-signature": sig})
        assert resp1.status_code == 200

        resp2 = client.post(WEBHOOK_URL, content=body, headers={"x-signature": sig})
        assert resp2.status_code == 200


class TestSubscriptionCreated:
    def test_upgrades_user_to_pro(self, client, ls_settings, db_with_user, db_session):
        user_id, _ = db_with_user
        sub_id = "sub_new"
        event = _make_event("subscription_created", sub_id, user_id)
        body = json.dumps(event).encode()
        client.post(WEBHOOK_URL, content=body, headers={"x-signature": _sign(body)})

        user = db_session.get(User, uuid.UUID(user_id))
        assert user.plan == PlanType.PRO
        assert user.lemonsqueezy_subscription_id == sub_id
        assert user.pro_expires_at is None
        assert user.pro_renews_at is not None


class TestSubscriptionCancelled:
    def test_user_initiated_cancel_keeps_grace_period(self, client, ls_settings, db_with_pro_user, db_session):
        user_id, sub_id = db_with_pro_user
        # Simulate user already cancelled via app (grace period set, sub_id cleared)
        user = db_session.get(User, uuid.UUID(user_id))
        user.pro_expires_at = datetime.now(timezone.utc) + timedelta(days=15)
        user.lemonsqueezy_subscription_id = sub_id  # webhook arrives after cancel
        db_session.commit()

        event = _make_event("subscription_cancelled", sub_id, user_id)
        body = json.dumps(event).encode()
        client.post(WEBHOOK_URL, content=body, headers={"x-signature": _sign(body)})

        user = db_session.get(User, uuid.UUID(user_id))
        assert user.plan == PlanType.PRO  # still PRO during grace
        assert user.lemonsqueezy_subscription_id is None

    def test_provider_side_cancel_downgrades_immediately(self, client, ls_settings, db_with_pro_user, db_session):
        user_id, sub_id = db_with_pro_user
        event = _make_event("subscription_cancelled", sub_id, user_id)
        body = json.dumps(event).encode()
        client.post(WEBHOOK_URL, content=body, headers={"x-signature": _sign(body)})

        user = db_session.get(User, uuid.UUID(user_id))
        assert user.plan == PlanType.FREE
        assert user.lemonsqueezy_subscription_id is None


class TestSubscriptionExpired:
    def test_immediately_downgrades_to_free(self, client, ls_settings, db_with_pro_user, db_session):
        user_id, sub_id = db_with_pro_user
        event = _make_event("subscription_expired", sub_id, user_id)
        body = json.dumps(event).encode()
        client.post(WEBHOOK_URL, content=body, headers={"x-signature": _sign(body)})

        user = db_session.get(User, uuid.UUID(user_id))
        assert user.plan == PlanType.FREE
        assert user.lemonsqueezy_subscription_id is None
        assert user.pro_expires_at is None
        assert user.pro_renews_at is None
