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


@pytest.mark.parametrize("text,want", [
    ("Hornear de 25 a 30 minutos", [(25, 30)]),
    ("Cocer durante media hora y luego 1 hora y 15 minutos", [(30, 30), (75, 75)]),
    ("Dejar reposar una hora y media", [(90, 90)]),
    ("Laisser mijoter 20 à 25 minutes", [(20, 25)]),
    ("Cuire une heure et demie", [(90, 90)]),
    ("Laisser reposer une demi-heure", [(30, 30)]),
    ("1 h 30 min au four", [(90, 90)]),
    ("Asse por 40 minutos e descanse duas horas", [(40, 40), (120, 120)]),
    ("Cuocere per un'ora", [(60, 60)]),
    ("Cuocere 2 ore e mezza, poi 10 minuti", [(150, 150), (10, 10)]),
    ("Bak 10 tot 12 minuten, laat 2 uur rusten", [(10, 12), (120, 120)]),
    ("Piec 45 minut, potem 1 godzinę", [(45, 45), (60, 60)]),
    ("20 dakika pişirin, 1 saat bekletin", [(20, 20), (60, 60)]),
    ("Añadir 200 g de harina y 2 huevos", []),
    ("Ajouter 3 œufs et 100 g de sucre", []),
    ("Aggiungere 2 uova e 1 oca", []),
])  # fmt: skip
def test_durations_in_other_languages(text, want):
    assert find_durations(text) == want


@pytest.mark.parametrize("text,want", [
    ("Precalentar el horno a 180 grados", [180]),
    ("Préchauffer le four à 200 degrés", [200]),
    ("Scaldare il forno a 220 gradi", [220]),
    ("Preaqueça o forno a 190 graus", [190]),
    ("Fırını 175 derecede ısıtın", [175]),
])  # fmt: skip
def test_temperatures_in_other_languages(text, want):
    assert find_oven_temps(text) == want


def test_repeats_in_other_languages():
    for text in (
        "3 minutos por cada lado",
        "3 minutos de cada lado",
        "2 minutes de chaque côté",
        "3 minuti per lato",
    ):
        assert repeats(text), text
    assert not repeats("Dejar a un lado 3 minutos")


def test_repeats():
    assert repeats("3 minutes on each side") and repeats("4 Minuten pro Seite")
    assert not repeats("3 minutes")
