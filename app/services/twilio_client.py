"""Per-org Twilio REST client factory.

Outbound sends go through the org's subaccount so usage and price land on that
subaccount's records — the foundation of per-tenant cost attribution. We cache
clients per subaccount SID to avoid re-handshaking on every send.
"""
from __future__ import annotations

from functools import lru_cache

from twilio.rest import Client

from app.config import get_settings
from app.models.org import Org


@lru_cache(maxsize=256)
def _client(account_sid: str, auth_token: str) -> Client:
    return Client(account_sid, auth_token)


def client_for_org(org: Org) -> Client:
    settings = get_settings()
    if org.twilio_subaccount_sid and org.twilio_subaccount_auth_token:
        return _client(org.twilio_subaccount_sid, org.twilio_subaccount_auth_token)
    # Orgs that haven't been migrated to a subaccount yet fall back to master.
    return _client(settings.twilio_account_sid, settings.twilio_auth_token)
