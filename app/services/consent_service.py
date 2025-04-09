"""Consent state transitions, written to both the fast-read state and the ledger.

The cardinal TCPA rule we encode: **opt-out is immediate and beats everything**.
Once a resident is opted_out, the only thing we'll send is the carrier-required
STOP confirmation and, if they text HELP/START, the corresponding response. No
conversational replies, no maintenance follow-ups, nothing — until they opt back
in with START.
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.consent import (
    ConsentEvent,
    ConsentSource,
    ConsentState,
    ConsentStatus,
)


def current_status(session: Session, *, org_id, phone_e164: str) -> ConsentStatus:
    state = session.scalar(
        select(ConsentState).where(
            ConsentState.org_id == org_id, ConsentState.phone_e164 == phone_e164
        )
    )
    return state.status if state else ConsentStatus.unknown


def can_send(session: Session, *, org_id, phone_e164: str) -> bool:
    """May we send a *conversational* message to this number right now?"""
    return current_status(session, org_id=org_id, phone_e164=phone_e164) != ConsentStatus.opted_out


def record_transition(
    session: Session,
    *,
    org_id,
    phone_e164: str,
    new_status: ConsentStatus,
    source: ConsentSource,
    keyword: str | None = None,
    note: str | None = None,
    message_sid: str | None = None,
) -> ConsentState:
    """Append a ledger event and upsert the current state in one unit of work."""
    session.add(
        ConsentEvent(
            org_id=org_id,
            phone_e164=phone_e164,
            new_status=new_status,
            source=source,
            keyword=keyword,
            note=note,
            message_sid=message_sid,
        )
    )

    state = session.scalar(
        select(ConsentState).where(
            ConsentState.org_id == org_id, ConsentState.phone_e164 == phone_e164
        )
    )
    if state is None:
        state = ConsentState(org_id=org_id, phone_e164=phone_e164, status=new_status)
        session.add(state)
    else:
        state.status = new_status
    session.flush()
    return state
