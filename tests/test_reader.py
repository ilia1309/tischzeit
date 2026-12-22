import json

import pytest

from tischzeit import llm, reader

RECIPE = """Potatoes
1 kg potatoes, peeled
Heat the oven to 220 °C (425 °F).
Boil the potatoes for 10 minutes. Roast for 45-50 minutes, turning once.
Total time: 70 minutes"""


def s(id, title, lines, minutes, station="counter", after=(), oven=0, hands=False):
    return {"id": id, "title": title, "lines": lines, "minutes": minutes, "hands_on": hands,
            "station": station, "oven_c": oven, "after": list(after), "wait": "soon"}  # fmt: skip


def answer(*steps):
    return {"name": "Potatoes", "serve_hot": True, "steps": list(steps)}


GOOD = answer(
    s(1, "Peel the potatoes", [2], 10, hands=True),
    s(2, "Boil the potatoes", [4], 10, "burner", [1]),
    s(3, "Roast the potatoes", [5], 45, "oven", [2], 220),
)


@pytest.fixture
def model(monkeypatch):
    def use(*answers):
        calls = []
        queue = list(answers)

        def fake(messages, schema, on_text=None):
            calls.append(messages)
            return json.loads(json.dumps(queue.pop(0)))

        monkeypatch.setattr(reader.llm, "ask_json", fake)
        return calls

    return use


def test_split_lines_keeps_sentences_and_abbreviations():
    assert len(reader.split_lines(RECIPE)) == 6
    assert reader.split_lines("Ca. 20 Min. backen. Dann servieren.") == [
        "Ca. 20 Min. backen.",
        "Dann servieren.",
    ]


def test_good_answer_needs_one_call(model):
    calls = model(GOOD)
    dish = reader.read_recipe(RECIPE)
    assert len(calls) == 1
    assert [x.minutes_from for x in dish.steps] == ["guess", "recipe", "recipe"]
    assert dish.steps[2].minutes == 50  # the longer end of the range


def test_the_recipe_wins_over_a_wrong_time(model):
    bad = answer(
        GOOD["steps"][0], s(2, "Boil the potatoes", [4], 25, "burner", [1]), GOOD["steps"][2]
    )
    calls = model(bad, bad)
    dish = reader.read_recipe(RECIPE)
    assert dish.steps[1].minutes == 10
    assert "takes 25 min, but line 4 says 10" in calls[1][-1]["content"]


def test_repair_is_used_only_when_it_is_better(model):
    bad = answer(GOOD["steps"][0], s(3, "Roast", [5], 50, "oven", [1], 220))
    model(bad, GOOD)
    assert len(reader.read_recipe(RECIPE).steps) == 3
    model(bad, answer(s(1, "Something", [99], 5)))
    assert len(reader.read_recipe(RECIPE).steps) == 2


def test_missed_line_is_reported_but_summary_is_not(model):
    bad = answer(GOOD["steps"][0], s(3, "Roast", [5], 50, "oven", [1], 220))
    model(bad)
    notes = reader.read_recipe(RECIPE, repair=False).notes
    assert len(notes) == 1 and "Boil the potatoes" in notes[0]


def test_order_station_and_oven_are_corrected(model):
    model(answer(
        s(1, "Preheat the oven", [3], 10, "oven", [], 220),
        s(2, "Boil the potatoes", [4], 10, "counter", [1, 3, 77]),
        s(3, "Roast the potatoes", [5], 50, "oven", [2], 425, hands=True),
    ))  # fmt: skip
    dish = reader.read_recipe(RECIPE, repair=False)
    boil, roast = dish.steps
    assert (boil.station, boil.after) == ("burner", [])
    assert (roast.oven_c, roast.hands_on, roast.after) == (220, False, [2])


def test_loose_ends_lead_to_the_last_step(model):
    model(
        answer(
            s(1, "Chop", [2], 5),
            s(2, "Boil", [4], 10, "burner"),
            s(3, "Roast", [5], 50, "oven", [2], 220),
        )
    )
    assert reader.read_recipe(RECIPE, repair=False).steps[2].after == [2, 1]


def test_forgotten_link_is_found_by_the_food(model):
    model(answer(s(1, "Rub butter on the chicken", [2], 5), s(2, "Roast the chicken", [5], 50, "oven", [], 220),
                 s(3, "Carve", [5], 5, after=[1, 2])))  # fmt: skip
    assert reader.read_recipe(RECIPE, repair=False).steps[1].after == [1]


def test_empty_and_huge_text():
    with pytest.raises(llm.ModelError, match="no recipe"):
        reader.read_recipe("  \n ")
    with pytest.raises(llm.ModelError, match="too long"):
        reader.read_recipe("x" * 13_000)


def test_one_stated_time_is_not_used_as_proof_for_two_steps(model):
    model(answer(s(1, "Rinse the potatoes", [4], 10, hands=True), s(2, "Boil the potatoes", [4], 10, "burner", [1]),
                 s(3, "Roast", [5], 50, "oven", [2], 220)))  # fmt: skip
    dish = reader.read_recipe(RECIPE, repair=False)
    assert [x.minutes_from for x in dish.steps] == ["guess", "recipe", "recipe"]


def test_lines_broken_by_a_printed_page_are_joined():
    text = "Soup\n1 onion\n2 carrots\nFry the onion for 5\nminutes, until soft.\nBlend."
    assert reader.split_lines(text) == [
        "Soup",
        "1 onion",
        "2 carrots",
        "Fry the onion for 5 minutes, until soft.",
        "Blend.",
    ]
