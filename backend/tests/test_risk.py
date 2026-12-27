from datetime import UTC, datetime, timedelta

from app.risk import BurstTracker, MemberFacts, assess

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def facts(**overrides):
    values = {
        "username": "alex",
        "display_name": "Alex",
        "created_at": NOW - timedelta(days=900),
        "joined_at": NOW,
        "has_avatar": True,
        "is_bot": False,
        "is_verified_bot": False,
        "is_flagged_spammer": False,
        "recent_joins": 1,
    }
    return MemberFacts(**{**values, **overrides})


def test_established_account_is_low_risk():
    assert assess(facts()) == (0, "low", [])


def test_new_account_without_avatar_is_high_risk():
    score, level, reasons = assess(facts(created_at=NOW - timedelta(hours=2), has_avatar=False))
    assert (score, level, len(reasons)) == (65, "high", 2)


def test_score_is_capped():
    score, _, _ = assess(
        facts(
            username="free_nitro_123456",
            display_name="discord.gg/abc",
            created_at=NOW,
            has_avatar=False,
            is_flagged_spammer=True,
        )
    )
    assert score == 100


def test_burst_tracker_forgets_old_joins():
    tracker = BurstTracker()
    for second in range(5):
        count = tracker.record(1, NOW + timedelta(seconds=second))
    assert count == 5
    assert tracker.record(1, NOW + timedelta(minutes=5)) == 1
