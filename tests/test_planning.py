import random

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from tischzeit.checker import check
from tischzeit.models import Dish, Fixed, Kitchen, Step, Task
from tischzeit.solver import CannotPlan, make_plan


def step(id, minutes, after=(), hands=False, station="counter", oven=None, wait="can_wait"):
    return Step(id=id, title=f"s{id}", minutes=minutes, after=list(after), hands_on=hands,
                station=station, oven_c=oven, wait=wait)  # fmt: skip


def dish(id, *steps, hot=True):
    return Dish(id=id, name=id, steps=list(steps), serve_hot=hot)


def rules(problems):
    return {p["rule"] for p in problems}


def test_two_dishes_finish_together():
    ds = [
        dish("a", step(1, 60, station="oven", oven=180)),
        dish("b", step(1, 10, station="burner")),
    ]
    plan = make_plan(ds, Kitchen(), serve=0)
    assert {t.end for t in plan.tasks} == {0}
    assert plan.status == "optimal"
    assert plan.preheats[0].end == -60


def test_different_oven_temperatures_never_overlap():
    ds = [
        dish("a", step(1, 30, station="oven", oven=180)),
        dish("b", step(1, 20, station="oven", oven=220)),
    ]
    k = Kitchen()
    plan = make_plan(ds, k, serve=0)
    a, b = sorted(plan.tasks, key=lambda t: t.start)
    assert b.start >= a.end + k.oven_change
    assert len(plan.preheats) == 2


def test_near_temperatures_share_the_oven():
    ds = [
        dish("a", step(1, 30, station="oven", oven=180)),
        dish("b", step(1, 30, station="oven", oven=190)),
    ]
    assert {t.start for t in make_plan(ds, Kitchen(), serve=0).tasks} == {-30}


def test_one_cook_cannot_do_two_things():
    ds = [dish("a", step(1, 10, hands=True)), dish("b", step(1, 10, hands=True))]
    assert make_plan(ds, Kitchen(cooks=1), serve=0).start == -20
    assert make_plan(ds, Kitchen(cooks=2), serve=0).start == -10


def test_pasta_is_drained_right_away():
    ds = [dish("a", step(1, 10, station="burner", wait="right_away"), step(2, 1, [1], hands=True)),
          dish("b", step(1, 25, hands=True))]  # fmt: skip
    at = {t.key: t for t in make_plan(ds, Kitchen(), serve=0).tasks}
    assert at["a/2"].start - at["a/1"].end <= 2


def test_too_late_moves_dinner():
    plan = make_plan([dish("a", step(1, 60))], Kitchen(), serve=30, now=0)
    assert plan.serve == 60 and "30 min later" in plan.warnings[0]


def test_replan_keeps_what_already_happened():
    ds = [dish("a", step(1, 20, station="oven", oven=200), step(2, 10, [1], hands=True)),
          dish("b", step(1, 15, hands=True))]  # fmt: skip
    plan = make_plan(ds, Kitchen(), serve=40, now=25, fixed=[Fixed(key="a/1", start=0, minutes=35)])
    at = {t.key: t for t in plan.tasks}
    assert (at["a/1"].start, at["a/1"].end) == (0, 35)
    assert at["b/1"].start >= 25 and at["a/2"].start >= 35
    assert check(ds, Kitchen(), plan.tasks, plan.serve, frozenset({"a/1"})) == []


def test_replan_survives_a_cook_who_started_too_much():
    ds = [
        dish("a", step(1, 20, hands=True)),
        dish("b", step(1, 20, hands=True), step(2, 5, [1], hands=True)),
    ]
    fixed = [Fixed(key="a/1", start=0, minutes=20), Fixed(key="b/1", start=0, minutes=20)]
    plan = make_plan(ds, Kitchen(cooks=1), serve=30, now=5, fixed=fixed)
    assert next(t for t in plan.tasks if t.key == "b/2").start >= 20


@pytest.mark.parametrize("d,k,words", [
    (dish("a", step(1, 5, [2]), step(2, 5, [1])), Kitchen(), "circle"),
    (dish("a", step(1, 5, [9])), Kitchen(), "missing"),
    (dish("a", step(1, 5, station="burner")), Kitchen(burners=0), "burner"),
    (dish("a", step(1, 5, station="oven")), Kitchen(oven_shelves=0), "oven"),
    (dish("a"), Kitchen(), "no steps"),
])  # fmt: skip
def test_impossible_dinners_are_explained(d, k, words):
    with pytest.raises(CannotPlan, match=words):
        make_plan([d], k, serve=0)


def test_checker_finds_every_kind_of_mistake():
    ds = [dish("a", step(1, 10, hands=True, station="burner"), step(2, 10, [1], station="oven", oven=180)),
          dish("b", step(1, 10, hands=True, station="burner"), step(2, 10, station="oven", oven=220))]  # fmt: skip

    def t(k, start, end):
        d, s = k.split("/")
        return Task(
            key=k,
            dish=d,
            step=int(s),
            title="",
            start=start,
            end=end,
            hands_on=False,
            station="none",
        )

    k = Kitchen(burners=1, oven_shelves=1)
    bad = check(
        ds, k, [t("a/1", 0, 10), t("a/2", 5, 15), t("b/1", 0, 9), t("b/2", 5, 15)], serve=12
    )
    assert rules(bad) == {
        "hands",
        "burners",
        "oven space",
        "oven temperature",
        "order",
        "serving",
        "duration",
    }
    assert rules(check(ds, k, [t("a/1", 0, 10), t("x/1", 0, 1)], serve=99)) == {"steps"}


@st.composite
def dinners(draw):
    ds = []
    for name in "abc"[: draw(st.integers(1, 3))]:
        steps = []
        for i in range(1, draw(st.integers(1, 5)) + 1):
            station = draw(st.sampled_from(["counter", "burner", "oven", "none"]))
            steps.append(step(
                i, draw(st.integers(1, 40)), draw(st.sets(st.integers(1, i - 1), max_size=2)) if i > 1 else (),
                draw(st.booleans()), station, draw(st.sampled_from([160, 180, 188, 220])) if station == "oven" else None,
                draw(st.sampled_from(["right_away", "soon", "can_wait"]))))  # fmt: skip
        ds.append(dish(name, *steps, hot=draw(st.booleans())))
    kitchen = Kitchen(
        cooks=draw(st.integers(1, 2)),
        burners=draw(st.integers(1, 3)),
        oven_shelves=draw(st.integers(1, 2)),
    )
    return ds, kitchen


@settings(max_examples=60, deadline=None)
@given(dinners())
def test_every_plan_passes_the_independent_checker(case):
    ds, kitchen = case
    plan = make_plan(ds, kitchen, serve=0, seconds=1)
    assert check(ds, kitchen, plan.tasks, plan.serve) == []


@settings(max_examples=30, deadline=None)
@given(dinners(), st.integers(0, 999), st.integers(0, 25))
def test_replanning_mid_dinner_also_passes(case, seed, delay):
    ds, kitchen = case
    first = make_plan(ds, kitchen, serve=0, seconds=1)
    now = random.Random(seed).randint(first.start, 0)
    fixed = [
        Fixed(key=t.key, start=t.start, minutes=t.end - t.start)
        for t in first.tasks
        if t.start < now
    ]
    running = [f for f in fixed if f.start + f.minutes > now]
    if running and running[0].key:  # one running step takes longer than planned
        running[0].minutes += delay
    pinned = frozenset(f.key for f in fixed)
    second = make_plan(ds, kitchen, serve=0, now=now, fixed=fixed, seconds=1)
    assert all(t.start >= now for t in second.tasks if t.key not in pinned)
    # Only clashes between steps that were already running may remain.
    late = [
        p
        for p in check(ds, kitchen, second.tasks, second.serve, pinned)
        if p["rule"] in ("order", "serving", "steps")
    ]
    assert late == []


def test_preheating_is_not_moved_into_the_past_or_shifted_after_it_happened():
    ds = [dish("a", step(1, 60, station="oven", oven=200))]
    late = make_plan(ds, Kitchen(), serve=65, now=0)
    assert late.preheats[0].start == 0
    again = make_plan(
        ds, Kitchen(), serve=65, now=30, fixed=[Fixed(key="a/1", start=5, minutes=60)]
    )
    assert again.preheats[0].start == -7
