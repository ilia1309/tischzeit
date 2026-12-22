# Tischzeit

[![CI](https://github.com/ilia1309/tischzeit/actions/workflows/ci.yml/badge.svg)](https://github.com/ilia1309/tischzeit/actions/workflows/ci.yml)

**Paste several recipes, say when you want to eat, and get one cooking plan in which nothing clashes.**
A local AI model reads the recipes, a constraint solver plans them, and separate code checks the plan.
Everything runs on your own computer, without an account or an API key.

![A dinner of four dishes planned for 19:00](docs/screenshots/plan-light.png)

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

| Check each step against the recipe | Cook with it on your phone |
|---|---|
| ![Steps with their source lines](docs/screenshots/review.png) | ![Cooking view on a phone](docs/screenshots/cook-phone.png) |

## How it works

```mermaid
flowchart LR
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

@@RESULTS@@

## Limits

- Estimated times are guesses by a language model. The plan is only as good as they are.
- The app has English labels. It was built with recipes in English and German; the held-out test is English only.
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
