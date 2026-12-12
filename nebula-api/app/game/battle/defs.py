"""Fixed roster, damage, and legality for the vertical battle slice.

Numbers are the locked table. Later slices must not retune them in passing.
"""

from __future__ import annotations

from dataclasses import dataclass

PLAYER_ID = "player"
SAKURA_ID = "sakura"
ENEMY_ID = "enemy_01"

ACTION_GUARD = "guard"
ACTION_STRIKE = "strike"
ACTION_HEAL = "heal"
ACTION_WAIT = "wait"
ACTION_BITE = "bite"

BITE_DAMAGE = 7
GUARDED_BITE_DAMAGE = 4
STRIKE_DAMAGE = 8
HEAL_AMOUNT = 6

PHASE_PLAYER = "player_turn"
OUTCOME_WON = "won"
OUTCOME_LOST = "lost"

IDLE_SECONDS = 30 * 60


@dataclass
class Unit:
    id: str
    hp: int
    hp_max: int

    def wounded(self) -> bool:
        return 0 < self.hp < self.hp_max

    def alive(self) -> bool:
        return self.hp > 0


def opening_units() -> dict[str, Unit]:
    return {
        PLAYER_ID: Unit(PLAYER_ID, 30, 30),
        SAKURA_ID: Unit(SAKURA_ID, 24, 24),
        ENEMY_ID: Unit(ENEMY_ID, 20, 20),
    }


def living_allies(units: dict[str, Unit]) -> list[Unit]:
    return [units[unit_id] for unit_id in (PLAYER_ID, SAKURA_ID) if units[unit_id].alive()]


def player_legal_actions(units: dict[str, Unit]) -> list[str]:
    if units[PLAYER_ID].alive():
        return [ACTION_GUARD]
    return []


def sakura_legal_actions(units: dict[str, Unit]) -> list[str]:
    """Listed on the snapshot. This slice does not let her act."""
    actions: list[str] = []
    sakura = units[SAKURA_ID]
    if sakura.alive() and units[ENEMY_ID].alive():
        actions.append(ACTION_STRIKE)
    allies = living_allies(units)
    if sakura.alive() and any(unit.wounded() for unit in allies):
        actions.append(ACTION_HEAL)
    actions.append(ACTION_WAIT)
    return actions


def bite_target(units: dict[str, Unit], *, guarded: bool) -> tuple[Unit, int] | None:
    """Enemy policy: forced onto the player after guard, else lowest ally hp."""
    if not units[ENEMY_ID].alive():
        return None
    allies = living_allies(units)
    if not allies:
        return None
    if guarded:
        return units[PLAYER_ID], GUARDED_BITE_DAMAGE
    target = min(allies, key=lambda unit: (unit.hp, unit.id))
    return target, BITE_DAMAGE


def apply_damage(unit: Unit, amount: int) -> None:
    unit.hp = max(0, unit.hp - amount)


def outcome_for(units: dict[str, Unit]) -> str | None:
    if units[ENEMY_ID].hp <= 0:
        return OUTCOME_WON
    if units[PLAYER_ID].hp <= 0:
        return OUTCOME_LOST
    return None
