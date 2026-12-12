"""In-process battle sessions.

The player acts, Sakura's turn is skipped, then the enemy resolves.
Illegal calls raise before any hp change. Nothing is written to SQLite.
"""

from __future__ import annotations

import secrets
import time
from dataclasses import dataclass, field

from app.game.battle.defs import (
    ACTION_GUARD,
    ENEMY_ID,
    IDLE_SECONDS,
    PHASE_PLAYER,
    PLAYER_ID,
    SAKURA_ID,
    Unit,
    apply_damage,
    bite_target,
    opening_units,
    outcome_for,
    player_legal_actions,
    sakura_legal_actions,
)


class BattleError(ValueError):
    """A rejected battle call. `status_code` is 400 or 404."""

    def __init__(self, message: str, *, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


@dataclass
class Battle:
    battle_id: str
    session_id: str
    phase: str
    round: int
    outcome: str | None
    units: dict[str, Unit]
    guarded: bool = False
    touched_at: float = field(default_factory=time.time)


_BATTLES: dict[str, Battle] = {}


def clear_battles() -> None:
    """Drop every session. Tests use this so cases do not share memory."""
    _BATTLES.clear()


def start_battle(session_id: str, *, now: float | None = None) -> dict:
    if not session_id.strip():
        raise BattleError("session_id is required.")
    clock = time.time() if now is None else now
    battle = Battle(
        battle_id=f"b_{secrets.token_hex(4)}",
        session_id=session_id.strip(),
        phase=PHASE_PLAYER,
        round=1,
        outcome=None,
        units=opening_units(),
        touched_at=clock,
    )
    _BATTLES[battle.battle_id] = battle
    return snapshot(battle)


def act(
    battle_id: str,
    actor_id: str,
    action_id: str,
    order_text: str = "",
    *,
    now: float | None = None,
) -> dict:
    """Resolve one player action and the enemy reply.

    `order_text` is accepted so the later command slice can send it.
    This slice does not read it.
    """
    del order_text
    clock = time.time() if now is None else now
    battle = _load(battle_id, clock)
    if battle.outcome is not None:
        raise BattleError("Battle is already over.")
    if battle.phase != PHASE_PLAYER:
        raise BattleError("It is not the player's turn.")

    legal = player_legal_actions(battle.units)
    if actor_id != PLAYER_ID or action_id not in legal:
        raise BattleError(f"Illegal action: {action_id}.")

    if action_id == ACTION_GUARD:
        battle.guarded = True

    _enemy_turn(battle)
    battle.guarded = False
    battle.outcome = outcome_for(battle.units)
    if battle.outcome is None:
        battle.phase = PHASE_PLAYER
        battle.round += 1
    else:
        battle.phase = battle.outcome
    battle.touched_at = clock
    return snapshot(battle)


def snapshot(battle: Battle) -> dict:
    return {
        "battle_id": battle.battle_id,
        "phase": battle.phase,
        "round": battle.round,
        "outcome": battle.outcome,
        "units": [
            {"id": unit.id, "hp": unit.hp, "hp_max": unit.hp_max}
            for unit in (
                battle.units[PLAYER_ID],
                battle.units[SAKURA_ID],
                battle.units[ENEMY_ID],
            )
        ],
        "legal_actions": {
            "player": player_legal_actions(battle.units),
            "sakura": sakura_legal_actions(battle.units),
        },
    }


def _load(battle_id: str, now: float) -> Battle:
    battle = _BATTLES.get(battle_id)
    if battle is None:
        raise BattleError("Battle not found.", status_code=404)
    if now - battle.touched_at > IDLE_SECONDS:
        _BATTLES.pop(battle_id, None)
        raise BattleError("Battle not found.", status_code=404)
    return battle


def _enemy_turn(battle: Battle) -> None:
    chosen = bite_target(battle.units, guarded=battle.guarded)
    if chosen is None:
        return
    target, damage = chosen
    apply_damage(target, damage)
