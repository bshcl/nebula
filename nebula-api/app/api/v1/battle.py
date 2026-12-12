"""Battle routes. Snapshots are JSON. In-band chat tags are not used."""

from typing import Any

from fastapi import APIRouter, HTTPException

from app.game.battle.service import BattleError, act, start_battle
from app.schemas.battle import BattleActRequest, BattleStartRequest

router = APIRouter(prefix="/battle", tags=["battle"])


def _http_battle_error(exc: BattleError) -> HTTPException:
    return HTTPException(status_code=exc.status_code, detail=str(exc))


@router.post("/start")
async def start(payload: BattleStartRequest) -> dict[str, Any]:
    try:
        data = start_battle(payload.session_id)
    except BattleError as exc:
        raise _http_battle_error(exc) from exc
    return {"status": "success", "data": data}


@router.post("/{battle_id}/act")
async def take_action(battle_id: str, payload: BattleActRequest) -> dict[str, Any]:
    try:
        data = act(
            battle_id,
            payload.actor_id,
            payload.action_id,
            payload.order_text,
        )
    except BattleError as exc:
        raise _http_battle_error(exc) from exc
    return {"status": "success", "data": data}
