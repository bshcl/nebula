"""Request bodies for the battle HTTP routes."""

from pydantic import BaseModel, Field


class BattleStartRequest(BaseModel):
    session_id: str = Field(description="Chat session that opened this fight")


class BattleActRequest(BaseModel):
    actor_id: str = Field(description="Unit that is acting")
    action_id: str = Field(description="Action id from that unit's legal list")
    order_text: str = Field(
        default="",
        description="Ignored until command text is wired into a later slice",
    )
