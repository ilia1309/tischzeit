# Research: what is missing, and why this project

Researched on 22 December 2026. Store descriptions are the developers' own claims; I did not test the paid apps.

## Three ideas compared

| | A. One plan for several recipes | B. Split a receipt by describing who had what | C. Sort laundry from photos of care labels |
|---|---|---|---|
| Everyday problem | Everything should be hot at the same time, with one oven and one pair of hands | Splitting a bill among flatmates | Which clothes can share a wash |
| Already served by | [Servd](https://play.google.com/store/apps/details?id=com.servd.app) (closed, Android), [MealTime](https://apps.apple.com/us/app/mealtime/id1016295040) (steps typed by hand), [Chef's Multi-Dish Timer](https://apps.apple.com/us/app/chefs-multi-dish-timer/id6749076260) (oven only) | Crowded: [SplitBill AI](https://apps.apple.com/bj/app/splitbill-ai/id6747373165), [SplitSnap](https://apps.apple.com/us/app/id6748861442), and the open-source [Tally](https://alternativeto.net/software/tally--group-expense-splitter/about/) already does it in plain language | [Laundry Lens](https://apps.apple.com/gb/app/laundry-lens/id1513767864) already does the "wash together" part |
| Open-source state | Weak, see below | Good enough | One scanner app, no sorting |
| AI engineering | Structured extraction, grounding, solver, independent checking, planning eval | Extraction plus arithmetic | Image classification of tiny symbols, risky with a small local model |
| Finishable in a night | Yes | Yes | Doubtful |

**Decision: A.** B is a solved, crowded market. C depends on a small model reading tiny symbols.

## What exists in open source for A

- [aomona/CookingTimeline-classic](https://github.com/aomona/CookingTimeline-classic): the closest one. Merges recipes and shows resource conflicts, with a greedy planner and a built-in recipe collection. Its README describes no way to read your own recipe text.
- [jbremz/recipe-gantt](https://github.com/jbremz/recipe-gantt): a fine-tuned model turns one recipe into a chart. One recipe, no kitchen limits.
- [ve3ndq/Recipe-Gantt-Web](https://github.com/ve3ndq/Recipe-Gantt-Web): one recipe from a URL to a chart.
- [oatzy/recipe-optimiser](https://oatzy.github.io/2026/01/04/cooking-for-software-engineers.html): dependency graph plus timeline from hand-written JSON. The post says it "kind of works".
- [Mealie discussion 3545](https://github.com/mealie-recipes/mealie/discussions/3545): a user of a popular self-hosted recipe manager asks for this and currently uses a spreadsheet.

## Why not simply ask a chatbot for the plan

[Recipe2Plan](https://arxiv.org/abs/2503.02238) (EMNLP Findings 2025) tests language models on parallel cooking with time limits between actions. State-of-the-art models had trouble being both efficient and feasible. So the model should read, and something else should plan.

## The gap

I found no open-source tool that does all of this together:

1. reads your own recipes, from text or a photo, on your own computer;
2. shows which line of the recipe each step and each duration came from, and marks guesses as guesses;
3. plans with a real constraint solver for your burners, oven temperature and number of cooks;
4. checks the finished plan with separate code, and publishes measured error rates;
5. plans again while you cook, when something takes longer.

Servd advertises much of points 1, 3 and 5. This project does not claim to beat it as a product. The difference is that this one is open, private, and shows its evidence.
