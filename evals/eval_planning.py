"""Who plans better: the language model, a simple countdown per dish, or the solver?

All three get the same steps and the same kitchen. The independent checker counts broken rules.
Dinners are combinations of the dishes in evals/dishes.json, cooked in different kitchens.

Usage: uv run python evals/eval_planning.py [--no-model] [--strict]
--no-model skips the language model and leaves the saved results alone.
--strict fails if any solver plan breaks a rule.
"""

from __future__ import annotations

import json
import sys
from itertools import combinations
from pathlib import Path
from statistics import mean

from eval_reading import cached

from tischzeit import llm
from tischzeit.checker import check
from tischzeit.models import Dish, Kitchen, Task, key
from tischzeit.solver import make_plan

HERE = Path(__file__).parent
KITCHENS = [
    Kitchen(cooks=1, burners=4, oven_shelves=2),
    Kitchen(cooks=1, burners=2, oven_shelves=1),
    Kitchen(cooks=2, burners=2, oven_shelves=2),
]

SCHEMA = {
    "type": "object",
    "properties": {
        "plan": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"step": {"type": "string"}, "start": {"type": "integer"}},
                "required": ["step", "start"],
            },
        }
    },
    "required": ["plan"],
}

PROMPT = """Plan a dinner. Give the start minute of every step, counting from 0.
Rules:
- A step starts only when all steps in its "after" list are finished.
- At most {cooks} step(s) with hands_on true at the same time.
- At most {burners} step(s) with station "burner" at the same time.
- At most {oven_shelves} step(s) with station "oven" at the same time, and only if their oven_c
  differs by 10 degrees or less.
- All dishes should finish at the same time, at the end. The whole dinner should be short.
List every step exactly once, with its "step" key.

Steps:
{steps}"""


def tasks_from(dishes: list[Dish], starts: dict[str, int]) -> list[Task]:
    out = []
    for d in dishes:
        for s in d.steps:
            if key(d, s) in starts:
                b = starts[key(d, s)]
                out.append(Task(key=key(d, s), dish=d.id, step=s.id, title=s.title, start=b,
                                end=b + s.minutes, hands_on=s.hands_on, station=s.station))  # fmt: skip
    return out


def ask_model(dishes: list[Dish], kitchen: Kitchen) -> list[Task]:
    rows = [
        json.dumps({"step": key(d, s), "title": s.title, "minutes": s.minutes, "hands_on": s.hands_on,
                    "station": s.station, "oven_c": s.oven_c, "after": [f"{d.id}/{a}" for a in s.after]},
                   ensure_ascii=False)
        for d in dishes for s in d.steps
    ]  # fmt: skip
    prompt = PROMPT.format(steps="\n".join(rows), **kitchen.model_dump())
    answer = cached([{"role": "user", "content": prompt}], SCHEMA)
    return tasks_from(dishes, {p["step"]: p["start"] for p in answer["plan"]})


def countdown(dishes: list[Dish], _: Kitchen) -> list[Task]:
    """What a kitchen timer app does: count each dish back from dinner, ignoring the others."""
    starts: dict[str, int] = {}
    for d in dishes:
        end = {s.id: 0 for s in d.steps}
        for _round in d.steps:
            for s in d.steps:
                for a in s.after:
                    end[a] = min(end[a], end[s.id] - s.minutes)
        starts |= {key(d, s): end[s.id] - s.minutes for s in d.steps}
    return tasks_from(dishes, starts)


def solve(dishes: list[Dish], kitchen: Kitchen) -> list[Task]:
    return make_plan(dishes, kitchen, serve=0).tasks


def main() -> None:
    dishes = [Dish(**d) for d in json.loads((HERE / "dishes.json").read_text("utf-8"))]
    dinners = [list(c) for n in (2, 3) for c in combinations(dishes, n)][::2]
    planners = {"countdown": countdown, "solver": solve}
    if "--no-model" not in sys.argv:
        planners = {"model": ask_model, **planners}
    rows = []
    for i, dinner in enumerate(dinners):
        kitchen = KITCHENS[i % len(KITCHENS)]
        for name, planner in planners.items():
            try:
                tasks = planner(dinner, kitchen)
            except llm.ModelError as e:
                rows.append(
                    {"dinner": i, "planner": name, "broken": ["no answer"], "error": str(e)}
                )
                continue
            end = max(t.end for t in tasks) if tasks else 0
            broken = [p["rule"] for p in check(dinner, kitchen, tasks, end)]
            length = end - min(t.start for t in tasks) if tasks else 0
            rows.append({"dinner": i, "dishes": [d.name for d in dinner], "planner": name,
                         "broken": broken, "length": length})  # fmt: skip
        print(f"dinner {i + 1}/{len(dinners)}", flush=True)
    (HERE / "results").mkdir(exist_ok=True)
    summary = {}
    for name in planners:
        mine = [r for r in rows if r["planner"] == name]
        summary[name] = {
            "dinners": len(mine),
            "without_a_clash": sum(not r["broken"] for r in mine),
            "broken_rules_per_dinner": round(mean(len(r["broken"]) for r in mine), 2),
            "mean_length_min": round(mean(r.get("length", 0) for r in mine)),
        }
    out = {"model": llm.MODEL, "summary": summary, "rows": rows}
    if "model" in planners:
        text = json.dumps(out, indent=1, ensure_ascii=False)
        (HERE / "results" / "planning.json").write_text(text, "utf-8")
    print(json.dumps(summary, indent=1))
    if "--strict" in sys.argv and summary["solver"]["without_a_clash"] != len(dinners):
        sys.exit("A solver plan breaks a rule.")


if __name__ == "__main__":
    main()
