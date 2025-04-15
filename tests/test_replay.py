from datetime import datetime, timedelta, timezone

import pytest

from app.config import get_settings
from app.core.idempotency import ReplayError, check_replay_window


def test_fresh_event_accepted():
    check_replay_window(datetime.now(timezone.utc))


def test_old_event_rejected():
    skew = get_settings().webhook_max_skew_seconds
    stale = datetime.now(timezone.utc) - timedelta(seconds=skew + 60)
    with pytest.raises(ReplayError):
        check_replay_window(stale)


def test_naive_timestamp_treated_as_utc():
    # should not raise on a tz-naive but recent timestamp
    naive_utc = datetime.now(timezone.utc).replace(tzinfo=None)
    check_replay_window(naive_utc)
