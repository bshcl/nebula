"""HTTP shell for the battle kernel. The rules live in the service tests."""

from app.game.battle.service import clear_battles


def test_start_and_illegal_act(client) -> None:
    clear_battles()
    started = client.post("/api/v1/battle/start", json={"session_id": "unity-session-1"})
    assert started.status_code == 200
    battle_id = started.json()["data"]["battle_id"]

    rejected = client.post(
        f"/api/v1/battle/{battle_id}/act",
        json={"actor_id": "player", "action_id": "strike", "order_text": ""},
    )
    assert rejected.status_code == 400

    legal = client.post(
        f"/api/v1/battle/{battle_id}/act",
        json={"actor_id": "player", "action_id": "guard", "order_text": ""},
    )
    assert legal.status_code == 200
    player = next(unit for unit in legal.json()["data"]["units"] if unit["id"] == "player")
    assert player["hp"] == 26
    clear_battles()
