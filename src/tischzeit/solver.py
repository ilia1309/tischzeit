"""Plan all dishes at once with a constraint solver (Google OR-Tools CP-SAT).

Hard rules: step order, hands, burners, oven shelves, one oven temperature at a time.
Soft goals, most important first: serve on time, do not let food stand too long,
keep hot dishes hot, keep the whole session short.
"""

from __future__ import annotations

from ortools.sat.python import cp_model

from .models import WAIT_LIMIT, Dish, Fixed, Kitchen, Plan, Preheat, Task, key

SAME_TEMP = 10  # degrees: closer than this can share the oven


class CannotPlan(ValueError):
    """The kitchen can never cook this, however long it takes."""


def oven_groups(temps: list[int]) -> dict[int, int]:
    """Map every temperature to one the oven is really set to."""
    groups: dict[int, int] = {}
    anchor: int | None = None
    for t in sorted(set(temps)):
        if anchor is None or t - anchor > SAME_TEMP:
            anchor = t
        groups[t] = anchor
    return groups


def check_possible(dishes: list[Dish], kitchen: Kitchen) -> None:
    for dish in dishes:
        ids = {s.id for s in dish.steps}
        if not ids:
            raise CannotPlan(f"{dish.name} has no steps.")
        if len(ids) != len(dish.steps):
            raise CannotPlan(f"{dish.name} has two steps with the same number.")
        remaining = {s.id: set(s.after) for s in dish.steps}
        for s in dish.steps:
            if not set(s.after) <= ids:
                raise CannotPlan(f"In {dish.name}, “{s.title}” waits for a step that is missing.")
            if s.station == "burner" and not kitchen.burners:
                raise CannotPlan(f"{dish.name} needs a burner and the kitchen has none.")
            if s.station == "oven" and not kitchen.oven_shelves:
                raise CannotPlan(f"{dish.name} needs an oven and the kitchen has none.")
        while remaining:
            free = [i for i, needs in remaining.items() if not needs & remaining.keys()]
            if not free:
                raise CannotPlan(f"The steps of {dish.name} wait for each other in a circle.")
            for i in free:
                del remaining[i]


def make_plan(
    dishes: list[Dish],
    kitchen: Kitchen,
    serve: int,
    now: int | None = None,
    fixed: list[Fixed] | None = None,
    seconds: float = 6.0,
) -> Plan:
    """Plan backwards from `serve`. With `now`, nothing new starts earlier than that.

    If the wished time cannot be met, the plan serves as early as possible after it.
    """
    check_possible(dishes, kitchen)
    pinned = {f.key: f for f in fixed or []}
    steps = {key(d, s): (d, s) for d in dishes for s in d.steps}
    work = sum(s.minutes for _, s in steps.values()) + kitchen.oven_change * len(steps)
    work += sum(f.minutes for f in pinned.values())
    first = min([now if now is not None else serve - work, *(f.start for f in pinned.values())])
    last = max(serve, now if now is not None else serve) + work
    begin = now if now is not None else serve - work

    m = cp_model.CpModel()
    start, end, interval = {}, {}, {}
    for k, (_, s) in steps.items():
        if k in pinned:
            f = pinned[k]
            start[k], end[k] = m.new_constant(f.start), m.new_constant(f.start + f.minutes)
            interval[k] = m.new_fixed_size_interval_var(f.start, f.minutes, k)
        else:
            start[k] = m.new_int_var(begin, last, f"start {k}")
            interval[k] = m.new_fixed_size_interval_var(start[k], s.minutes, k)
            end[k] = start[k] + s.minutes

    serve_at = m.new_int_var(serve, last, "serve")
    late_waits, stands, cools = [], [], []
    for d in dishes:
        followed = {a for s in d.steps for a in s.after}
        for s in d.steps:
            k = key(d, s)
            for a in s.after:
                before = f"{d.id}/{a}"
                if k in pinned:
                    continue  # it already happened, whatever the recipe said
                m.add(start[k] >= end[before])
                gap = m.new_int_var(0, last - first, f"gap {before} {k}")
                m.add(gap == start[k] - end[before])
                stands.append(gap)
                limit = WAIT_LIMIT[next(x.wait for x in d.steps if x.id == a)]
                over = m.new_int_var(0, last - first, f"over {before} {k}")
                m.add(over >= gap - limit)
                late_waits.append(over)
            if s.id not in followed:
                gap = m.new_int_var(0, last - first, f"hold {k}")
                m.add(gap == serve_at - end[k])
                (cools if d.serve_hot else stands).append(gap)

    open_keys = [k for k in steps if k not in pinned or end_of(pinned[k]) > (now or first)]
    _limits(m, kitchen, steps, open_keys, pinned, start, end, interval)

    begin_at = m.new_int_var(first, last, "begin")
    for k in steps:
        m.add(begin_at <= start[k])
    m.minimize(
        1000 * (serve_at - serve)
        + 60 * sum(late_waits)
        + 12 * sum(cools)
        + 4 * (serve_at - begin_at)
        + sum(stands)
    )

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = seconds
    solver.parameters.num_workers = 8
    solver.parameters.random_seed = 7
    status = solver.solve(m)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        raise CannotPlan(
            "No plan fits what is already on the go. Check the steps marked as started."
        )

    tasks = [
        Task(
            key=k, dish=d.id, step=s.id, title=s.title, start=solver.value(start[k]),
            end=solver.value(end[k]), hands_on=s.hands_on, station=s.station, oven_c=s.oven_c,
        )
        for k, (d, s) in steps.items()
    ]  # fmt: skip
    tasks.sort(key=lambda t: (t.start, t.end))
    preheats = plan_preheats(tasks, kitchen, now)
    serving = solver.value(serve_at)
    return Plan(
        serve=serving,
        start=min([t.start for t in tasks] + [p.start for p in preheats]),
        tasks=tasks,
        preheats=preheats,
        status="optimal" if status == cp_model.OPTIMAL else "good",
        solve_ms=round(solver.wall_time * 1000),
        warnings=_warnings(dishes, tasks, serving, serve),
    )


def end_of(f: Fixed) -> int:
    return f.start + f.minutes


def _limits(m, kitchen, steps, keys, pinned, start, end, interval) -> None:
    oven = [k for k in keys if steps[k][1].station == "oven"]
    for users, limit in (
        ([k for k in keys if steps[k][1].hands_on], kitchen.cooks),
        ([k for k in keys if steps[k][1].station == "burner"], kitchen.burners),
        (oven, kitchen.oven_shelves),
    ):
        # A cook may already be doing more at once than the limit allows. That is a fact, not
        # a mistake in the plan, so only as many running steps as fit are counted.
        running = sorted((k for k in users if k in pinned), key=lambda k: -end_of(pinned[k]))
        counted = set(users) - set(running[limit:])
        if counted:
            m.add_cumulative([interval[k] for k in counted], [1] * len(counted), limit)
    groups = oven_groups([steps[k][1].oven_c or 180 for k in oven])
    for i, a in enumerate(oven):
        for b in oven[i + 1 :]:
            if a in pinned and b in pinned:
                continue
            if groups[steps[a][1].oven_c or 180] != groups[steps[b][1].oven_c or 180]:
                a_first = m.new_bool_var(f"{a} before {b}")
                m.add(start[b] >= end[a] + kitchen.oven_change).only_enforce_if(a_first)
                m.add(start[a] >= end[b] + kitchen.oven_change).only_enforce_if(a_first.Not())


def plan_preheats(tasks: list[Task], kitchen: Kitchen, now: int | None) -> list[Preheat]:
    """Say when to switch the oven on, and when to change its temperature."""
    oven = sorted((t for t in tasks if t.station == "oven"), key=lambda t: t.start)
    groups = oven_groups([t.oven_c or 180 for t in oven])
    out: list[Preheat] = []
    current, free = None, None
    for t in oven:
        temp = groups[t.oven_c or 180]
        if temp != current:
            lead = kitchen.preheat if current is None else kitchen.oven_change
            begin = t.start - lead
            if now is not None and t.start > now:
                begin = max(begin, now)
            if free is not None:
                begin = max(begin, free)
            out.append(Preheat(start=begin, end=t.start, oven_c=temp))
            current = temp
        free = max(free or t.end, t.end)
    return out


def _warnings(dishes: list[Dish], tasks: list[Task], serving: int, wished: int) -> list[str]:
    at = {t.key: t for t in tasks}
    out = []
    if serving > wished:
        out.append(f"Dinner moves {serving - wished} min later. Nothing earlier fits.")
    for d in dishes:
        followed = {a for s in d.steps for a in s.after}
        by_id = {s.id: s for s in d.steps}
        for s in d.steps:
            for a in s.after:
                gap = at[key(d, s)].start - at[f"{d.id}/{a}"].end
                if gap > WAIT_LIMIT[by_id[a].wait] + 3:
                    out.append(
                        f"{d.name}: “{by_id[a].title}” stands {gap} min before the next step."
                    )
            if s.id not in followed and d.serve_hot:
                gap = serving - at[key(d, s)].end
                if gap > 10:
                    out.append(f"{d.name} is ready {gap} min early. Keep it warm.")
    return out
