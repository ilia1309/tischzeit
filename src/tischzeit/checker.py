"""Check a finished plan without using the solver.

This file shares no scheduling code with solver.py on purpose. It walks through the plan
minute by minute, the way a cook would, so a bug in one is unlikely to hide in the other.
"""

from __future__ import annotations

from .models import Dish, Kitchen, Task, key


def check(dishes: list[Dish], kitchen: Kitchen, tasks: list[Task], serve: int,
          pinned: frozenset[str] = frozenset()) -> list[dict[str, str]]:  # fmt: skip
    """Return every broken rule as {"rule", "detail"}. An empty list means the plan works."""
    found: list[dict[str, str]] = []

    def broken(rule: str, detail: str) -> None:
        found.append({"rule": rule, "detail": detail})

    plan: dict[str, Task] = {}
    for t in tasks:
        if t.key in plan:
            broken("steps", f"{t.key} is planned twice")
        plan[t.key] = t
    wanted = {key(d, s): (d, s) for d in dishes for s in d.steps}
    for k in wanted.keys() - plan.keys():
        broken("steps", f"{k} is missing")
    for k in plan.keys() - wanted.keys():
        broken("steps", f"{k} does not exist")
    shared = [k for k in wanted if k in plan]

    for k in shared:
        dish, step = wanted[k]
        t = plan[k]
        if k not in pinned and t.end - t.start != step.minutes:
            broken("duration", f"{k} lasts {t.end - t.start} min instead of {step.minutes}")
        if t.end > serve:
            broken("serving", f"{k} ends {t.end - serve} min after dinner starts")
        for a in step.after:
            before = plan.get(f"{dish.id}/{a}")
            if before and t.start < before.end and k not in pinned:
                broken("order", f"{k} starts before {before.key} is done")

    seen: set[str] = set()
    for minute in sorted({plan[k].start for k in shared}):
        running = [k for k in shared if plan[k].start <= minute < plan[k].end]
        hands = [k for k in running if wanted[k][1].hands_on]
        burner = [k for k in running if wanted[k][1].station == "burner"]
        oven = [k for k in running if wanted[k][1].station == "oven"]
        for rule, using, limit in (
            ("hands", hands, kitchen.cooks),
            ("burners", burner, kitchen.burners),
            ("oven space", oven, kitchen.oven_shelves),
        ):
            detail = " + ".join(sorted(using))
            if len(using) > limit and rule + detail not in seen:
                seen.add(rule + detail)
                broken(rule, f"{detail} at the same time, limit {limit}")
        temps = [wanted[k][1].oven_c or 180 for k in oven]
        if temps and max(temps) - min(temps) > 10:
            detail = " + ".join(sorted(oven))
            if "temp" + detail not in seen:
                seen.add("temp" + detail)
                broken(
                    "oven temperature", f"{detail} need {min(temps)} and {max(temps)} °C at once"
                )
    return found
