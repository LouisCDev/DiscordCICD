"""Heuristic risk scoring for a newly joined member. Pure functions, no I/O."""

import re
from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import datetime, timedelta

LINK_RE = re.compile(r"(discord\.gg/|discord(app)?\.com/invite/|https?://|www\.)", re.I)
IMPERSONATION_RE = re.compile(r"(nitro|giveaway|free|admin|moderator|support|staff|discord)", re.I)
DIGIT_RUN_RE = re.compile(r"\d{5,}")

BURST_WINDOW = timedelta(seconds=60)
BURST_THRESHOLD = 5


@dataclass(frozen=True)
class MemberFacts:
    username: str
    display_name: str
    created_at: datetime
    joined_at: datetime
    has_avatar: bool
    is_bot: bool
    is_verified_bot: bool
    is_flagged_spammer: bool
    recent_joins: int  # joins in this server within BURST_WINDOW, including this one


def assess(facts: MemberFacts) -> tuple[int, str, list[str]]:
    """Return (score 0-100, level, human readable reasons)."""
    hits: list[tuple[int, str]] = []

    age = facts.joined_at - facts.created_at
    for limit, points, label in (
        (1, 50, "Account is less than 1 day old"),
        (7, 35, "Account is less than 7 days old"),
        (30, 20, "Account is less than 30 days old"),
        (90, 10, "Account is less than 90 days old"),
    ):
        if age < timedelta(days=limit):
            hits.append((points, label))
            break

    names = f"{facts.username} {facts.display_name}"
    if facts.is_flagged_spammer:
        hits.append((60, "Discord has flagged this account as a likely spammer"))
    if not facts.has_avatar:
        hits.append((15, "Uses the default avatar"))
    if LINK_RE.search(names):
        hits.append((30, "Name contains a link or invite"))
    if IMPERSONATION_RE.search(names):
        hits.append((20, "Name contains a word often used by scammers"))
    if DIGIT_RUN_RE.search(facts.username):
        hits.append((10, "Username contains a long run of digits"))
    if facts.recent_joins >= BURST_THRESHOLD:
        hits.append((25, f"Join burst: {facts.recent_joins} joins within 60 seconds"))
    if facts.is_bot and not facts.is_verified_bot:
        hits.append((30, "Unverified bot account"))

    score = min(100, sum(points for points, _ in hits))
    level = "high" if score >= 60 else "medium" if score >= 30 else "low"
    return score, level, [reason for _, reason in hits]


class BurstTracker:
    """Counts joins per server in a sliding window. In memory, so it resets on restart."""

    def __init__(self) -> None:
        self._joins: dict[int, deque[datetime]] = defaultdict(deque)

    def record(self, guild_id: int, at: datetime) -> int:
        joins = self._joins[guild_id]
        joins.append(at)
        while joins and at - joins[0] > BURST_WINDOW:
            joins.popleft()
        return len(joins)
