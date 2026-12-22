"""Correct answers, written by hand from the recipe texts before the model read them.

T(snippet, station, hands_on, minutes, oven) describes one step that must be found.
`snippet` is text on the recipe line the step must cite. minutes is (low, high) as stated in the
recipe, None when the recipe gives no time, or VARIES when the stated time is not a duration
for this step as written (for example "per 450 g"): then the app must not present it as certain.
`order` lists pairs of steps: the first must be finished before the second starts.
"""

from typing import NamedTuple

VARIES = "varies"


class T(NamedTuple):
    snippet: str
    station: str
    hands_on: bool
    minutes: tuple[int, int] | str | None = None
    oven: int | None = None


GOLD: dict[str, dict] = {
    "dev-roast-chicken": {
        "hot": True,
        "steps": [
            T("out of the fridge", "none", False, (30, 30)),
            T("Mix the butter", "counter", True),
            T("Put the onion wedges", "counter", True),
            T("Roast for 75", "oven", False, (75, 75), 200),
            T("rest for 15", "none", False, (15, 15)),
            T("simmer the gravy", "burner", True, (5, 5)),
        ],
        "order": [(1, 3), (2, 3), (3, 4), (3, 5)],
    },
    "dev-potatoes": {
        "hot": True,
        "steps": [
            T("peeled and cut", "counter", True),
            T("Boil the potatoes", "burner", False, (10, 10)),
            T("steam dry", "none", False, (5, 5)),
            T("heat it in the oven", "oven", False, (5, 5), 220),
            T("roast for 45", "oven", False, (45, 50), 220),
        ],
        "order": [(0, 1), (1, 2), (2, 4), (3, 4)],
    },
    "dev-beans": {
        "hot": True,
        "steps": [
            T("Toast the almonds", "burner", True, (3, 3)),
            T("Cook the beans", "burner", False, (6, 6)),
            T("fry for 1 minute", "burner", True, (1, 1)),
            T("Toss the beans", "burner", True, (2, 2)),
        ],
        "order": [(1, 3), (2, 3), (0, 3)],
    },
    "dev-rotkohl": {
        "hot": True,
        "steps": [
            T("fein hobeln", "counter", True),
            T("würfeln", "counter", True),
            T("andünsten", "burner", True, (3, 3)),
            T("mitbraten", "burner", True, (5, 5)),
            T("schmoren", "burner", False, (50, 60)),
        ],
        "order": [(0, 3), (1, 2), (2, 3), (3, 4)],
    },
    "dev-panna-cotta": {
        "hot": False,
        "steps": [
            T("Soak 3 gelatine", "none", False, (5, 5)),
            T("Warm 500 ml", "burner", False, (10, 10)),
            T("squeeze out the gelatine", "counter", True),
            T("chill in the fridge", "none", False, (240, 240)),
            T("simmer 250 g", "burner", False, (8, 8)),
            T("leave to cool", "none", False, (30, 30)),
        ],
        "order": [(0, 2), (1, 2), (2, 3), (4, 5)],
    },
    "dev-salmon": {
        "hot": True,
        "steps": [
            T("bring to the boil", "burner", False, (5, 5)),
            T("cook on low for 12", "burner", False, (12, 12)),
            T("leave it covered", "none", False, (10, 10)),
            T("marinate 15", "none", False, (15, 15)),
            T("super thin", "counter", True),
            T("Fry the salmon", "burner", True, (6, 6)),
        ],
        "order": [(0, 1), (1, 2), (3, 5)],
    },
    "wiki-roast-chicken": {
        "hot": True,
        "steps": [
            T("Rub salt in the cavity", "counter", True),
            T("Rub the chicken skin", "counter", True),
            T("Roast for 20 minutes per", "oven", False, VARIES, 200),
            T("allow to rest", "none", False, (20, 20)),
        ],
        "order": [(0, 2), (1, 2), (2, 3)],
    },
    "wiki-mashed-potatoes": {
        "hot": True,
        "steps": [
            T("Peel the potatoes", "counter", True),
            T("Boil the potatoes", "burner", False, (15, 20)),
            T("mash with a potato masher", "counter", True),
        ],
        "order": [(0, 1), (1, 2)],
    },
    "wiki-cauliflower-cheese": {
        "hot": True,
        "steps": [
            T("Cut your cauliflower", "counter", True),
            T("dress them for an hour", "none", False, (60, 60)),
            T("Cook, uncovered", "burner", False),
            T("Combine the white sauce", "counter", True),
            T("Place your dish into the oven", "oven", False, (20, 20), 200),
        ],
        "order": [(0, 1), (1, 2), (2, 3), (3, 4)],
    },
    "wiki-onion-soup": {
        "hot": True,
        "steps": [
            T("Stir in the onions", "burner", True),
            T("Stir gently for 3", "burner", True, (3, 4)),
            T("Bring to a boil", "burner", True),
            T("simmer gently", "burner", False, (10, 15)),
            T("Add port", "counter", True),
            T("Broil on low", "oven", False, (10, 10)),
        ],
        "order": [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5)],
    },
    "wiki-rice-pudding": {
        "hot": False,
        "steps": [
            T("Mix milk, eggs", "counter", True),
            T("Mix in rice", "counter", True),
            T("Bake in oven", "oven", False, (90, 90), 165),
        ],
        "order": [(0, 1), (1, 2)],
    },
    "wiki-apple-crisp": {
        "hot": True,
        "steps": [
            T("stir together flour", "counter", True),
            T("Prepare the apples", "counter", True),
            T("Add the butter", "counter", True),
            T("Sprinkle the topping", "counter", True),
            T("Bake for about 30", "oven", False, (30, 30), 190),
        ],
        "order": [(0, 2), (1, 3), (2, 3), (3, 4)],
    },
    "wiki-chocolate-mousse": {
        "hot": False,
        "steps": [
            T("Melt the chocolate", "burner", True),
            T("Separate the eggs", "counter", True),
            T("Whip the egg whites", "counter", True),
            T("Using a mixer", "counter", True),
            T("Stir the melted chocolate", "counter", True),
            T("With a whisk", "counter", True),
            T("Allow to chill", "none", False, (240, 360)),
        ],
        "order": [(0, 4), (1, 2), (1, 3), (3, 4), (2, 5), (4, 5), (5, 6)],
    },
    "wiki-yorkshire-pudding": {
        "hot": True,
        "steps": [
            T("Fill your tin", "oven", False, None, 230),
            T("Sieve flour", "counter", True),
            T("Slowly add the milk", "counter", True),
            T("rest the batter", "none", False, (60, 60)),
            T("evenly fill the holes", "counter", True),
            T("Place the tin(s) back", "oven", False, (20, 25), 230),
        ],
        "order": [(1, 2), (2, 3), (0, 4), (3, 4), (4, 5)],
    },
}
