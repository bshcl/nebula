"""Deterministic battle kernel: start, legal guard, reject, win and loss."""

import pytest

from app.game.battle.defs import (
    ENEMY_ID,
    IDLE_SECONDS,
    PLAYER_ID,
    SAKURA_ID,
    bite_target,
    opening_units,
    outcome_for,
)
from app.game.battle.service import BattleError, _BATTLES, act, clear_battles, start_battle


@pytest.fixture(autouse=True)
def _isolated_battles():
    clear_battles()
    yield
    clear_battles()


def _unit(snapshot: dict, unit_id: str) -> dict:
    return next(unit for unit in snapshot["units"] if unit["id"] == unit_id)


def test_start_opens_a_player_turn_with_the_locked_table() -> None:
    snapshot = start_battle("unity-session-1")

    assert snapshot["phase"] == "player_turn"
    assert snapshot["round"] == 1
    assert snapshot["outcome"] is None
    assert _unit(snapshot, PLAYER_ID)["hp"] == 30
    assert _unit(snapshot, SAKURA_ID)["hp"] == 24
    assert _unit(snapshot, ENEMY_ID)["hp"] == 20
    assert snapshot["legal_actions"]["player"] == ["guard"]
    assert snapshot["legal_actions"]["sakura"] == ["strike", "wait"]


def test_guard_then_enemy_hits_the_player_for_four() -> None:
    started = start_battle("unity-session-1")
    resolved = act(started["battle_id"], PLAYER_ID, "guard", order_text="Don't attack. Heal.")

    assert _unit(resolved, PLAYER_ID)["hp"] == 26
    assert _unit(resolved, SAKURA_ID)["hp"] == 24
    assert _unit(resolved, ENEMY_ID)["hp"] == 20
    assert resolved["phase"] == "player_turn"
    assert resolved["round"] == 2
    assert resolved["outcome"] is None


def test_illegal_action_returns_400_and_does_not_change_hp() -> None:
    started = start_battle("unity-session-1")

    with pytest.raises(BattleError) as caught:
        act(started["battle_id"], PLAYER_ID, "strike")

    assert caught.value.status_code == 400
    stored = _BATTLES[started["battle_id"]]
    assert stored.units[PLAYER_ID].hp == 30
    assert stored.units[ENEMY_ID].hp == 20
    assert stored.round == 1
    assert stored.guarded is False


def test_wrong_actor_is_rejected() -> None:
    started = start_battle("unity-session-1")

    with pytest.raises(BattleError) as caught:
        act(started["battle_id"], SAKURA_ID, "guard")

    assert caught.value.status_code == 400
    assert _BATTLES[started["battle_id"]].units[PLAYER_ID].hp == 30


def test_unknown_battle_is_404() -> None:
    with pytest.raises(BattleError) as caught:
        act("missing", PLAYER_ID, "guard")
    assert caught.value.status_code == 404


def test_repeated_guards_end_in_a_loss() -> None:
    started = start_battle("unity-session-1")
    battle_id = started["battle_id"]
    resolved = started
    for _ in range(8):
        resolved = act(battle_id, PLAYER_ID, "guard")

    assert resolved["outcome"] == "lost"
    assert resolved["phase"] == "lost"
    assert _unit(resolved, PLAYER_ID)["hp"] == 0
    assert _unit(resolved, ENEMY_ID)["hp"] == 20

    with pytest.raises(BattleError) as caught:
        act(battle_id, PLAYER_ID, "guard")
    assert caught.value.status_code == 400
    assert _BATTLES[battle_id].units[PLAYER_ID].hp == 0


def test_enemy_already_at_zero_ends_won_without_a_bite() -> None:
    started = start_battle("unity-session-1")
    battle = _BATTLES[started["battle_id"]]
    battle.units[ENEMY_ID].hp = 0

    resolved = act(started["battle_id"], PLAYER_ID, "guard")

    assert resolved["outcome"] == "won"
    assert resolved["phase"] == "won"
    assert _unit(resolved, PLAYER_ID)["hp"] == 30


def test_idle_session_is_dropped() -> None:
    started = start_battle("unity-session-1", now=1_000.0)

    with pytest.raises(BattleError) as caught:
        act(started["battle_id"], PLAYER_ID, "guard", now=1_000.0 + IDLE_SECONDS + 1)

    assert caught.value.status_code == 404
    assert started["battle_id"] not in _BATTLES


def test_unguarded_bite_picks_the_lower_hp_ally() -> None:
    units = opening_units()
    units[SAKURA_ID].hp = 10
    units[PLAYER_ID].hp = 12

    target, damage = bite_target(units, guarded=False)

    assert target.id == SAKURA_ID
    assert damage == 7


def test_outcome_when_the_enemy_reaches_zero() -> None:
    units = opening_units()
    units[ENEMY_ID].hp = 0
    assert outcome_for(units) == "won"
