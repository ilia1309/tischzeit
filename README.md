# Tischzeit

[![CI](https://github.com/ilia1309/tischzeit/actions/workflows/ci.yml/badge.svg)](https://github.com/ilia1309/tischzeit/actions/workflows/ci.yml)

**Paste several recipes, say when you want to eat, and get one cooking plan in which nothing clashes.**
A local AI model reads the recipes, a constraint solver plans them, and separate code checks the plan.
Everything runs on your own computer, without an account or an API key.

<img src="docs/screenshots/plan-light.png" alt="A dinner of four dishes planned for 19:00" width="720">

*Tischzeit* is German for "time to eat".

## The problem

Each recipe is written as if it were the only one. When you cook three at once, you have to work out alone that the
chicken needs 200 °C while the potatoes need 220 °C, that you cannot stir two pans and carve at the same time, and
that the beans have to start at 18:41 so that everything is hot at 19:00.

## What is different here

Apps for this exist. [Servd](https://play.google.com/store/apps/details?id=com.servd.app) is a commercial one that
advertises recipe import and combined timelines. The open-source projects I found either handle one recipe at a time,
need steps typed in by hand, or do not read your own recipes. The [research notes](docs/RESEARCH.md) list them with links.

What I did not find elsewhere is a tool that shows its evidence:

- **Every step shows the recipe line it came from.** The model must cite line numbers, and code compares its times and
  temperatures with those lines.
- **Guesses are marked as guesses.** "Peel the potatoes" has no time in the recipe, so the app says *estimate* and asks
  you to check.
- **The model never plans.** Published work ([Recipe2Plan](https://arxiv.org/abs/2503.02238)) and the measurements
  below show that language models are unreliable at it. A solver does the planning.
- **The plan is checked by code that does not know the solver.** If a rule is broken, the page says so.
- **It plans again while you cook.** Press "5 more minutes" and the rest of the dinner moves around what is already in
  the oven.

| Check each step against the recipe | Cook with it |
|---|---|
| <img src="docs/screenshots/review.png" alt="Steps with their source lines" width="520"> | <img src="docs/screenshots/cook-phone.png" alt="Cooking view at phone width" width="230"> |

There is also a [dark version](docs/screenshots/plan-dark.png).

## How it works

```mermaid
flowchart TB
    P[Photo] -->|local vision model copies the text| T[Recipe text]
    T --> N[Numbered lines]
    N -->|local model, JSON schema| S[Steps with cited lines]
    S --> V{Code compares times,<br>temperatures and order<br>with the cited lines}
    V -->|mistakes found: ask once more| S
    V --> H[You check the estimates]
    H --> C[CP-SAT solver]
    K[Your kitchen:<br>cooks, burners, oven] --> C
    C --> I{Independent<br>checker}
    I --> G[Timeline and cooking view]
    G -->|something took longer| C
```

| File | What it does |
|---|---|
| [`reader.py`](src/tischzeit/reader.py) | Prompt, JSON schema, checks against the recipe lines, one repair round |
| [`durations.py`](src/tischzeit/durations.py) | Finds "1½ hours", "25–30 min" or "eine halbe Stunde" without a model |
| [`solver.py`](src/tischzeit/solver.py) | Planning as an optimisation problem with OR-Tools CP-SAT |
| [`checker.py`](src/tischzeit/checker.py) | Walks through a finished plan and lists every broken rule |
| [`app.py`](src/tischzeit/app.py) | FastAPI server, reachable only from your own computer |
| [`static/`](src/tischzeit/static) | The page: plain JavaScript modules, no build step |

**Hard rules for the solver:** the order of steps, one pair of hands per cook, the number of burners and oven shelves, and
one oven temperature at a time with ten minutes to change it. **Goals, most important first:** serve on time, do not
let food stand too long, keep hot dishes hot, keep the session short.

## Quick start

You need [uv](https://docs.astral.sh/uv/). It installs the right Python by itself.

```bash
git clone https://github.com/ilia1309/tischzeit.git
cd tischzeit
uv run tischzeit
```

Open <http://localhost:8017> and choose **Try a sample dinner**. This works without a model, because those four recipes
were read earlier. **Rehearse** plays the evening at one minute per second.

To read your own recipes, install [Ollama](https://ollama.com) and download the model (6.2 GB, needs about 7 GB of
free memory):

```bash
ollama pull qwen3-vl:8b-instruct
```

`TISCHZEIT_MODEL` selects another Ollama model. The measurements below apply only to the one above.

## Results

All numbers come from `qwen3-vl:8b-instruct` running locally on an Apple M5 with 16 GB of memory. The saved answers and
scores are in [`evals/`](evals).

### Reading recipes it has not seen

Eight recipes from the Wikibooks Cookbook, by other authors and in their original wording. I wrote the correct answers
before the model read them, then froze the prompt and rules and ran the test once.

| | Model alone | With the checks |
|---|---|---|
| Steps found, citing the right line | 38 of 39 | 38 of 39 |
| Stated time correct | 11 of 12 | **12 of 12** |
| Place correct (stove, oven, counter) | 37 of 38 | 37 of 38 |
| Hands-on or not | 37 of 38 | 37 of 38 |
| Oven temperature | 6 of 6 | 6 of 6 |
| "This must come before that" | 27 of 32 | 28 of 32 |
| Times shown as *from the recipe* that are right | not shown | **12 of 12** |

- **Order is the weak point.** Four links were missing. In the Yorkshire pudding recipe, for example, the reader does not
  know that the oil must be hot before the batter goes in. Look at the "After" lines when you check a recipe.
- The repair round, where the model sees its mistakes, changed no score in this test. The improvement came from the
  plain code.
- On the six recipes I wrote and used during development, the same version gets 25 of 25 times and 21 of 21 order links.
  Rules were tuned on those, so the table above is the fair one.
- After the test I changed one rule, so that a time stated once cannot vouch for two steps. The scores stayed the same.
- Eight recipes are a small sample. Expect other mistakes on other recipes.

### Planning: model, countdown or solver?

The same 18 dinners of two or three dishes, in three different kitchens, checked by the same independent code. All three
planners get the same steps.

| Planner | Dinners without a clash | Broken rules per dinner | Mean length |
|---|---|---|---|
| Language model, asked for start times | 0 of 18 | 6.4 | 170 min |
| Countdown, each dish on its own | 2 of 18 | 3.3 | 167 min |
| **Solver (this app)** | **18 of 18** | **0** | 175 min |

The model most often needs two pairs of hands at once or starts a step too early. This is an 8B model with one plain
prompt; a larger one would do better. The solver's dinners take 8 minutes longer than the countdown because the
countdown assumes a cook who can be in two places.

### Reading a photo

I tested one simulated photo of a printed page, tilted and unevenly lit. All ingredients, times and steps were copied
correctly. One photo shows that the path works; it is not a measurement of accuracy. The app shows you the copied text
before it goes on.

### Speed

Reading took between 23 and 114 seconds per answer (median 71) while other programs used the same model. Some recipes
need a second answer. The solver
plans the four-dish sample in about 0.2 seconds on an Apple M5 and all six development dishes in 0.5. It stops after six
seconds and then uses the best plan it has.

## Limits

- Estimated times are guesses by a language model. The plan is only as good as they are.
- The app has English labels. It was built with recipes in English and German; the held-out test is English only.
  The rules that find times and temperatures also know Spanish, French, Portuguese, Italian, Dutch, Polish and Turkish,
  but only from short test sentences, not from whole recipes.
- Oven temperatures are shown in °C or °F and times as 19:00 or 7:00 pm, depending on your browser. The plan itself
  counts in Celsius. Fahrenheit is rounded to the usual steps of 25.
- "After" links between steps can be seen but not edited in the page. You can edit times, places and who is busy.
- Putting a dish into the oven or taking it out counts as no work. Oven shelves are counted, not measured.
- It is a planner and not a food safety tool. Check meat and fish with a thermometer.
- The server has no login and listens only on your own computer. To use it on a phone, you would have to add access
  control first. The phone picture above shows the page at phone width.

## Development

```bash
uv run pytest
uv run ruff check .
cd evals && uv run python eval_reading.py wiki
```

The property tests create random dinners and kitchens, plan them, delay them halfway, and give every plan to the checker.
The model's answers are saved in `evals/cache`, so the reading scores can be recomputed without a model. CI does this on
every push.

## Credits

- [OR-Tools](https://github.com/google/or-tools) (Apache 2.0), [FastAPI](https://github.com/fastapi/fastapi) (MIT),
  [Pydantic](https://github.com/pydantic/pydantic) (MIT), [HTTPX](https://github.com/encode/httpx) (BSD),
  [Uvicorn](https://github.com/Kludex/uvicorn) (BSD), [Pillow](https://github.com/python-pillow/Pillow) (MIT-CMU),
  [python-multipart](https://github.com/Kludex/python-multipart) (Apache 2.0),
  [Hypothesis](https://github.com/HypothesisWorks/hypothesis) (MPL 2.0, tests only)
- [Qwen3-VL](https://ollama.com/library/qwen3-vl) running in [Ollama](https://github.com/ollama/ollama)
- [Barlow](https://github.com/jpt/barlow) typeface (SIL Open Font License)
- Test recipes from the [Wikibooks Cookbook](https://en.wikibooks.org/wiki/Cookbook:Table_of_Contents) (CC BY-SA 4.0),
  listed with revisions in [`evals/recipes/SOURCES.md`](evals/recipes/SOURCES.md)

Code: [MIT](LICENSE). Built with the help of Claude Code.
