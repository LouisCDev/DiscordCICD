"""Discord permission and role hierarchy rules, enforced for the signed-in panel user.

Moderation calls are made with the BOT token, so Discord only checks what the bot may do.
These checks are what stop a panel user doing something they could not do in Discord itself.
"""

from datetime import UTC, datetime

KICK_MEMBERS = 1 << 1
BAN_MEMBERS = 1 << 2
ADMINISTRATOR = 1 << 3
MANAGE_GUILD = 1 << 5
MODERATE_MEMBERS = 1 << 40
ALL = (1 << 64) - 1

ACTION_PERMISSION = {"kick": KICK_MEMBERS, "ban": BAN_MEMBERS, "timeout": MODERATE_MEMBERS}


class Denied(Exception):
    pass


def _is_timed_out(member: dict) -> bool:
    until = member.get("communication_disabled_until")
    return bool(until) and datetime.fromisoformat(until) > datetime.now(UTC)


def permissions_of(guild: dict, member: dict) -> int:
    if guild["owner_id"] == member["user"]["id"]:
        return ALL
    roles = {r["id"]: r for r in guild["roles"]}
    value = int(roles[guild["id"]]["permissions"])  # @everyone role id equals the guild id
    for role_id in member["roles"]:
        if role_id in roles:
            value |= int(roles[role_id]["permissions"])
    if value & ADMINISTRATOR:
        return ALL
    if _is_timed_out(member):
        return 0
    return value


def can_view(guild: dict, member: dict) -> bool:
    return bool(permissions_of(guild, member) & MANAGE_GUILD)


def allowed_actions(guild: dict, member: dict) -> list[str]:
    value = permissions_of(guild, member)
    return [name for name, bit in ACTION_PERMISSION.items() if value & bit]


def _rank(guild: dict, member: dict) -> tuple[int, int]:
    """Highest role as a comparable value. Higher position wins, then the older (lower) id."""
    roles = {r["id"]: r for r in guild["roles"]}
    ranks = [(roles[i]["position"], -int(i)) for i in member["roles"] if i in roles]
    return max(ranks, default=(0, -int(guild["id"])))


def check_action(
    action: str, guild: dict, actor: dict, target_id: str, target: dict | None, bot_id: str
) -> None:
    """Raise Denied unless `actor` may perform `action` on the target.

    `target` is None when the user has already left the server.
    """
    if action not in allowed_actions(guild, actor):
        raise Denied(f"You do not have permission to {action} members in this server")
    actor_id = actor["user"]["id"]
    if target_id == actor_id:
        raise Denied("You cannot moderate yourself")
    if target_id == guild["owner_id"]:
        raise Denied("The server owner cannot be moderated")
    if target_id == bot_id:
        raise Denied("The bot cannot moderate itself")
    if target is None:
        if action != "ban":
            raise Denied("This user is no longer in the server")
        return
    if actor_id != guild["owner_id"] and _rank(guild, target) >= _rank(guild, actor):
        raise Denied("Their highest role is equal to or above yours")
