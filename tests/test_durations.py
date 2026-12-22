import pytest

from tischzeit.durations import find_durations, find_oven_temps, repeats


@pytest.mark.parametrize("text,want", [
    ("Boil for 10 minutes.", [(10, 10)]),
    ("Bake 25–30 minutes", [(25, 30)]),
    ("Simmer for 1 1/2 hours", [(90, 90)]),
    ("Simmer 1½ hours", [(90, 90)]),
    ("rest for half an hour", [(30, 30)]),
    ("an hour and a half", [(90, 90)]),
    ("1 hour and 15 minutes", [(75, 75)]),
    ("two to three minutes", [(2, 3)]),
    ("Eine halbe Stunde ruhen lassen, dann 20 Min. backen", [(30, 30), (20, 20)]),
    ("20 bis 25 Minuten köcheln", [(20, 25)]),
    ("1,5 Stunden schmoren", [(90, 90)]),
    ("Fry 5 min, then a further 10 more minutes", [(5, 5), (10, 10)]),
    ("Add 200 g flour and 2 eggs", []),
    ("in a 30-minute bath", [(30, 30)]),
])  # fmt: skip
def test_durations(text, want):
    assert find_durations(text) == want


@pytest.mark.parametrize("text,want", [
    ("Heat the oven to 200 °C (400 °F)", [200]),
    ("Preheat to 350°F", [175]),
    ("Backofen auf 180 Grad vorheizen", [180]),
    ("Use 200 g butter", []),
    ("Bake 45 minutes", []),
])  # fmt: skip
def test_temperatures(text, want):
    assert find_oven_temps(text) == want


def test_repeats():
    assert repeats("3 minutes on each side") and repeats("4 Minuten pro Seite")
    assert not repeats("3 minutes")
