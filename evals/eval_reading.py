"""How well does the model read recipes, and what do the checks add?

Every recipe is scored three ways from the same first answer:
  model   the answer as it is
  checked the answer after the code compared it with the recipe lines
  full    the same, after the model was shown the mistakes and answered again

Usage: uv run python evals/eval_reading.py [dev|wiki]     Answers are cached in evals/cache.
"""

from __future__ import annotations

import hashlib
import json
import sys
import time
from itertools import permutations
from pathlib import Path

from gold import GOLD

from tischzeit import llm, reader

HERE = Path(__file__).parent
CACHE = HERE / "cache"
ask = llm.ask_json


def cached(messages, schema, on_text=None):
    blob = json.dumps([llm.MODEL, messages, schema], sort_keys=True, ensure_ascii=False)
    file = CACHE / (hashlib.sha256(blob.encode()).hexdigest()[:20] + ".json")
    if file.exists():
        return json.loads(file.read_text("utf-8"))["answer"]
    began = time.time()
    answer = ask(messages, schema)
    CACHE.mkdir(exist_ok=True)
    seconds = round(time.time() - began, 1)
    file.write_text(json.dumps({"seconds": seconds, "answer": answer}, ensure_ascii=False), "utf-8")
    return answer


def match(gold, dish):
    """Pair gold steps with found steps that cite the same line, in the way that fits best."""
    lines = {}
    for i, g in enumerate(gold):
        at = [n for n, line in enumerate(dish.lines, 1) if g.snippet in line]
        assert len(at) == 1, f"{g.snippet!r} is on {len(at)} lines"
        lines[i] = at[0]

    def fit(g, s):
        minutes = isinstance(g.minutes, tuple) and g.minutes[0] <= s.minutes <= g.minutes[1]
        return 1 + 3 * minutes + 2 * (g.station == s.station) + (g.hands_on == s.hands_on)

    pairs = {}
    for n in set(lines.values()):
        wanted = [i for i in lines if lines[i] == n]
        found = [s for s in dish.steps if n in s.lines]
        slots = found + [None] * max(0, len(wanted) - len(found))
        best = max(
            permutations(slots, len(wanted)),
            key=lambda p: sum(
                fit(gold[i], s) for i, s in zip(wanted, p, strict=True) if s is not None
            ),
        )
        pairs |= {i: s for i, s in zip(wanted, best, strict=True) if s is not None}
    return pairs


def before(dish, a, b):
    by_id = {s.id: s for s in dish.steps}
    todo, seen = [b], set()
    while todo:
        n = todo.pop()
        if n in seen or n not in by_id:
            continue
        seen.add(n)
        if n == a and n != b:
            return True
        todo += by_id[n].after
    return False


def score(name, dish):
    gold = GOLD[name]
    pairs = match(gold["steps"], dish)
    out = {k: [0, 0] for k in ("steps found", "time", "station", "hands", "oven", "order", "label")}

    def add(metric, ok):
        out[metric][0] += bool(ok)
        out[metric][1] += 1

    for i, g in enumerate(gold["steps"]):
        s = pairs.get(i)
        add("steps found", s)
        stated = isinstance(g.minutes, tuple)
        if stated:
            add("time", s and g.minutes[0] <= s.minutes <= g.minutes[1])
        if s:
            add("station", s.station == g.station or {s.station, g.station} == {"counter", "none"})
            add("hands", s.hands_on == g.hands_on)
            if s.minutes_from == "recipe":  # the app shows this time as certain: is it?
                add("label", stated and g.minutes[0] <= s.minutes <= g.minutes[1])
        if g.oven:
            add("oven", s and s.oven_c == g.oven)
    for a, b in gold["order"]:
        sa, sb = pairs.get(a), pairs.get(b)
        add("order", sa and sb and (sa is sb or before(dish, sa.id, sb.id)))
    return out


def main() -> None:
    which = sys.argv[1] if len(sys.argv) > 1 else "wiki"
    reader.llm.ask_json = cached
    total: dict[str, dict[str, list[int]]] = {}
    details = {}
    for name in [n for n in GOLD if n.startswith(which)]:
        text = (HERE / "recipes" / f"{name}.txt").read_text("utf-8")
        for variant, options in {
            "model": {"verify": False},
            "checked": {"repair": False},
            "full": {},
        }.items():
            result = score(name, reader.read_recipe(text, "a", **options))
            details.setdefault(name, {})[variant] = result
            for metric, (ok, n) in result.items():
                t = total.setdefault(variant, {}).setdefault(metric, [0, 0])
                t[0] += ok
                t[1] += n
        print(name, "done", flush=True)
    (HERE / "results").mkdir(exist_ok=True)
    out = {"model": llm.MODEL, "set": which, "total": total, "recipes": details}
    (HERE / "results" / f"reading-{which}.json").write_text(json.dumps(out, indent=1), "utf-8")
    print(f"\n{'':14}" + "".join(f"{v:>16}" for v in total))
    for metric in total["full"]:
        row = [
            f"{a}/{b} {100 * a / b:.0f}%" if b else "-"
            for a, b in (t[metric] for t in total.values())
        ]
        print(f"{metric:14}" + "".join(f"{r:>16}" for r in row))


if __name__ == "__main__":
    main()
