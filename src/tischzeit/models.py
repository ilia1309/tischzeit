"""Data that moves between reading, planning and checking. All times are whole minutes."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Station = Literal["counter", "burner", "oven", "none"]
Wait = Literal["right_away", "soon", "can_wait"]

# How long food may stand between a step and the one that follows it.
WAIT_LIMIT: dict[str, int] = {"right_away": 2, "soon": 15, "can_wait": 24 * 60}


class Step(BaseModel):
    """One step of one dish, with the recipe lines it came from."""

    id: int
    title: str
    lines: list[int] = Field(default_factory=list)
    minutes: int = Field(ge=1, le=24 * 60)
    hands_on: bool
    station: Station
    oven_c: int | None = None
    after: list[int] = Field(default_factory=list)
    wait: Wait = "can_wait"
    minutes_from: Literal["recipe", "guess", "you"] = "guess"
    flags: list[str] = Field(default_factory=list)


class Dish(BaseModel):
    id: str
    name: str
    lines: list[str] = Field(default_factory=list)
    steps: list[Step]
    serve_hot: bool = True
    notes: list[str] = Field(default_factory=list)


class Kitchen(BaseModel):
    cooks: int = Field(1, ge=1, le=4)
    burners: int = Field(4, ge=0, le=8)
    oven_shelves: int = Field(2, ge=0, le=4)
    oven_change: int = Field(10, ge=0, le=60, description="minutes to move to a new temperature")
    preheat: int = Field(12, ge=0, le=45)


class Fixed(BaseModel):
    """A step that already started (or finished) in the real kitchen."""

    key: str
    start: int
    minutes: int


class Task(BaseModel):
    key: str
    dish: str
    step: int
    title: str
    start: int
    end: int
    hands_on: bool
    station: Station
    oven_c: int | None = None


class Preheat(BaseModel):
    start: int
    end: int
    oven_c: int


class Plan(BaseModel):
    serve: int
    start: int
    tasks: list[Task]
    preheats: list[Preheat] = Field(default_factory=list)
    status: Literal["optimal", "good"]
    solve_ms: int
    warnings: list[str] = Field(default_factory=list)
    problems: list[str] = Field(default_factory=list)


def key(dish: Dish, step: Step) -> str:
    return f"{dish.id}/{step.id}"
