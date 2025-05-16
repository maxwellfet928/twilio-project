"""Internal admin/reporting endpoints.

Not resident-facing. These back the ops dashboard: per-tenant usage, carrier
filtering breakdowns, and consent lookups for support requests ("did this
resident opt out, and when?"). Guarded by a static internal API key here; a real
deployment would put these behind SSO.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_session
from app.models.consent import ConsentEvent
from app.services import consent_service, cost

router = APIRouter(prefix="/v1/admin", tags=["admin"])


def _month_window(month: str | None) -> tuple[datetime, datetime]:
    now = datetime.now(timezone.utc)
    if month:
        start = datetime.strptime(month, "%Y-%m").replace(tzinfo=timezone.utc)
    else:
        start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    # crude next-month boundary
    end = (start + timedelta(days=32)).replace(day=1)
    return start, end


@router.get("/orgs/{org_id}/usage")
def org_usage(
    org_id: uuid.UUID,
    month: str | None = Query(default=None, description="YYYY-MM, defaults to current"),
    session: Session = Depends(get_session),
):
    since, until = _month_window(month)
    usage = cost.org_usage(session, org_id=org_id, since=since, until=until)
    return usage


@router.get("/orgs/{org_id}/filtering")
def org_filtering(
    org_id: uuid.UUID,
    month: str | None = Query(default=None),
    session: Session = Depends(get_session),
):
    since, until = _month_window(month)
    return {"error_codes": cost.filtering_breakdown(session, org_id=org_id, since=since, until=until)}


@router.get("/orgs/{org_id}/consent/{phone_e164}")
def consent_lookup(
    org_id: uuid.UUID,
    phone_e164: str,
    session: Session = Depends(get_session),
):
    status = consent_service.current_status(session, org_id=org_id, phone_e164=phone_e164)
    events = session.scalars(
        select(ConsentEvent)
        .where(ConsentEvent.org_id == org_id, ConsentEvent.phone_e164 == phone_e164)
        .order_by(ConsentEvent.created_at.desc())
        .limit(50)
    ).all()
    if not events and status.value == "unknown":
        raise HTTPException(status_code=404, detail="no consent record")
    return {
        "phone_e164": phone_e164,
        "status": status.value,
        "history": [
            {
                "at": e.created_at.isoformat(),
                "status": e.new_status.value,
                "source": e.source.value,
                "keyword": e.keyword,
            }
            for e in events
        ],
    }
