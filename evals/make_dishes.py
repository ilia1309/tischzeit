"""Build the dishes used by the sample dinner and the planning evaluation from cached readings.

Usage: uv run python evals/make_dishes.py
"""

import json
from pathlib import Path

from eval_reading import cached

from tischzeit import reader

HERE = Path(__file__).parent
NAMES = ["roast-chicken", "potatoes", "beans", "rotkohl", "salmon", "panna-cotta"]
SAMPLE = 4  # the first four are the sample dinner

reader.llm.ask_json = cached
dishes = []
for name in NAMES:
    text = (HERE / "recipes" / f"dev-{name}.txt").read_text("utf-8")
    dishes.append(reader.read_recipe(text, name).model_dump())
    print(name, len(dishes[-1]["steps"]))
(HERE / "dishes.json").write_text(json.dumps(dishes, ensure_ascii=False, indent=1), "utf-8")
sample = HERE.parent / "src" / "tischzeit" / "sample.json"
sample.write_text(json.dumps(dishes[:SAMPLE], ensure_ascii=False, indent=1), "utf-8")
