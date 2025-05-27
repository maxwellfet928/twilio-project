"""Seed a demo org + resident for local poking.

Usage: python -m scripts.seed
Requires a running DB and `make migrate` already applied.
"""
from __future__ import annotations

from app.db import SessionLocal
from app.models.org import Org
from app.models.resident import Resident


def main() -> None:
    with SessionLocal() as session:
        org = Org(
            name="Birch & Co Property Management",
            slug="birch-co",
            twilio_subaccount_sid="AC00000000000000000000000000000001",
            twilio_subaccount_auth_token="local_dev_token_do_not_use_in_prod",
            messaging_service_sid="MG00000000000000000000000000000001",
        )
        session.add(org)
        session.flush()

        session.add(
            Resident(
                org_id=org.id,
                phone_e164="+14155550123",
                full_name="Dana Resident",
                unit="4B",
            )
        )
        session.commit()
        print(f"seeded org {org.slug} ({org.id})")


if __name__ == "__main__":
    main()
