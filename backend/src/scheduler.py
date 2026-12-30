from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal, Protocol
from zoneinfo import ZoneInfo

from fsrs import Card, Rating, Scheduler
from pydantic import BaseModel, Field

Kind = Literal["Recognition", "Reading", "Production"]


class Preferences(BaseModel):
    timezone: str = "Asia/Tokyo"
    reset: int = Field(4, ge=0, le=23)
    new: int = Field(15, ge=0)
    reviews: int = Field(150, ge=0)
    retention: float = Field(0.9, ge=0.7, le=0.99)
    maximum: int = Field(36500, ge=1)
    introduce: bool = True
    batch_size: int = Field(5, ge=1, le=30)
    practice: bool = True
    show_examples: bool = True
    learning: list[Annotated[int, Field(gt=0)]] = [1, 10]
    relearning: list[Annotated[int, Field(gt=0)]] = [10]
    bury: bool = True
    types: list[Kind] = Field(default=["Recognition"], min_length=1)
    parameters: list[float] = list(Scheduler().parameters)

    def bounds(self, now: datetime):
        local = now.astimezone(ZoneInfo(self.timezone))
        start = local.replace(hour=self.reset, minute=0, second=0, microsecond=0)
        if local < start:
            start -= timedelta(days=1)
        return start, start + timedelta(days=1)


class Scheduling(Protocol):
    def grade(self, state: dict, score: int, at: datetime) -> dict: ...


class FSRS:
    def __init__(self, p: Preferences):
        self.engine = Scheduler(
            parameters=p.parameters,
            desired_retention=p.retention,
            learning_steps=[timedelta(minutes=x) for x in p.learning],
            relearning_steps=[timedelta(minutes=x) for x in p.relearning],
            maximum_interval=p.maximum,
            enable_fuzzing=False,
        )

    def grade(self, state: dict, score: int, at: datetime) -> dict:
        card = (
            Card.from_dict(state["snapshot"])
            if state["snapshot"]
            else Card(card_id=state["card_id"].int % 2**52, due=at)
        )
        after, _ = self.engine.review_card(card, Rating(score), at.astimezone(UTC))
        return {
            "snapshot": after.to_dict(),
            "state": after.state.value,
            "due_at": after.due,
            "repetitions": state["repetitions"] + 1,
            "lapses": state["lapses"] + int(state["state"] == 2 and score == 1),
        }

    def recall(self, state: dict, at: datetime):
        return (
            self.engine.get_card_retrievability(Card.from_dict(state["snapshot"]), at)
            if state["snapshot"]
            else None
        )
