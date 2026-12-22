"""Find cooking times in recipe text without a model.

Full rules for English and German, the usual wordings for Spanish, French, Portuguese, Italian,
Dutch, Polish and Turkish.
"""

from __future__ import annotations

import re
import unicodedata

_WORDS = {
    "a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "eight": 8,
    "ten": 10, "twelve": 12, "fifteen": 15, "twenty": 20, "thirty": 30, "forty": 40,
    "eine": 1, "einer": 1, "zwei": 2, "drei": 3, "vier": 4, "fünf": 5, "zehn": 10,
    "fünfzehn": 15, "zwanzig": 20, "dreißig": 30,
    "un": 1, "una": 1, "uma": 1, "une": 1, "un'": 1, "dos": 2, "dois": 2, "duas": 2, "deux": 2,
    "due": 2, "tres": 3, "três": 3, "trois": 3, "tre": 3, "cinco": 5, "cinq": 5, "cinque": 5,
    "diez": 10, "dez": 10,
    "dix": 10, "dieci": 10, "een": 1, "twee": 2, "drie": 3, "bir": 1, "iki": 2,
}  # fmt: skip
_NUM = (
    r"(?:\d+\s+\d/\d|\d+/\d|\d+(?:[.,]\d+)?|"
    + "|".join(sorted(_WORDS, key=len, reverse=True))
    + ")"
)
_UNIT = (
    r"(?P<unit>minutes?|mins?\b|minuten?|min\b|hours?|hrs?\b|stunden?|std\b"
    r"|minut[oiaye]s?\b|minut\b|dakika|dk\b|horas?\b|heures?\b|or[ae]\b|uur\b|uren\b"
    r"|godzin[aęy]?\b|saat|h\b)"
)
_RANGE = re.compile(
    rf"\b(?P<lo>{_NUM})\s*(?:(?:-|to|or|bis|oder|a|o|à|ou|tot|of|do|ila)\s*(?P<hi>{_NUM})\s*)?(?:more\s+|weitere\s+)?-?{_UNIT}",
    re.I,
)
_HALF_HOUR = re.compile(
    r"\b(?:half an hour|half-hour|(?:eine )?halbe stunde|(?:una )?media hora"
    r"|(?:uma )?meia hora|(?:une )?demi-heure|(?:una )?mezz'?ora|half uur"
    r"|pół godziny|yarım saat)\b",
    re.I,
)
_AND_HALF = re.compile(
    r"\b(?:(?P<n>an|one|two|three)\s+(?:hours?\s+)?and\s+a\s+half(?:\s+hours?)?"
    r"|anderthalb stunden)",
    re.I,
)
_HOUR_AND_HALF = re.compile(
    rf"\b(?P<n>{_NUM})\s*(?:horas?|heures?|or[ae])\s+(?:y|et|e)\s+(?:media|demie?|mezz[ao]|meia)\b",
    re.I,
)
_COMBINED = re.compile(
    r"\b(?P<h>\d+)\s*(?:hours?|hrs?|horas?|heures?|h|stunden?|std\.?|or[ae]|uur|godzin[aęy]?|saat)\s*"
    r"(?:and|und|y|et|e|en|i)?\s*(?P<m>\d+)\s*(?:minutes?|minuten|mins?|minut[oiy]?s?|dakika|dk)\b",
    re.I,
)
_REPEAT = re.compile(
    r"(each|per|every|other|both|second) (side|batch)|on both sides|(pro|je|jeder?|andere) seite"
    r"|(por|de|cada|per) (cada )?la(do|to)\b|(par|chaque) côté|per kant"
    r"|z każdej strony|her (iki )?taraf",
    re.I,
)


def _clean(text: str) -> str:
    out = []
    for i, ch in enumerate(text):
        if unicodedata.category(ch) == "No" and "FRACTION" in unicodedata.name(ch, ""):
            value = unicodedata.normalize("NFKC", ch).replace("\u2044", "/")
            out.append((" " if i and text[i - 1].isdigit() else "") + value)
        else:
            out.append(ch)
    return re.sub("[\u2010-\u2015]", "-", "".join(out)).replace("\u00a0", " ")


def _number(raw: str) -> float:
    raw = raw.strip().lower()
    if raw in _WORDS:
        return _WORDS[raw]
    total = 0.0
    for part in raw.replace(",", ".").split():
        if "/" in part:
            top, bottom = part.split("/")
            total += float(top) / (float(bottom) or 1)
        else:
            total += float(part)
    return total


def find_durations(text: str) -> list[tuple[int, int]]:
    """Return (low, high) minutes for every duration in the text, in reading order."""
    text = _clean(text)
    found: list[tuple[int, tuple[int, int]]] = []

    def take(pattern: re.Pattern, convert) -> None:
        nonlocal text
        for m in pattern.finditer(text):
            lo, hi = convert(m)
            if hi >= 0.5:
                found.append((m.start(), (max(1, round(lo)), max(1, round(hi)))))
        text = pattern.sub(lambda m: "#" * len(m.group()), text)

    def and_half(m: re.Match) -> tuple[float, float]:
        n = _WORDS.get((m["n"] or "an").lower(), 1)
        return n * 60 + 30, n * 60 + 30

    def plain(m: re.Match) -> tuple[float, float]:
        factor = 60 if m["unit"].lower().startswith(("h", "st", "or", "u", "g", "sa")) else 1
        lo = _number(m["lo"]) * factor
        hi = _number(m["hi"]) * factor if m["hi"] else lo
        return min(lo, hi), max(lo, hi)

    take(_COMBINED, lambda m: (int(m["h"]) * 60 + int(m["m"]),) * 2)
    take(_HOUR_AND_HALF, lambda m: (_number(m["n"]) * 60 + 30,) * 2)
    take(_AND_HALF, and_half)
    take(_HALF_HOUR, lambda m: (30, 30))
    take(_RANGE, plain)
    return [value for _, value in sorted(found)]


def repeats(text: str) -> bool:
    """True for wording such as "3 minutes on each side", where the time counts twice or more."""
    return bool(_REPEAT.search(text))


_TEMP = re.compile(
    r"(\d{2,3})\s*(?:°|º|&#176;|degrees?|degrés?|grad(?:os|i|en)?|graus|stopni|derece(?:de|ye)?)?"
    r"\s*(c|f|celsius|fahrenheit)?\b",
    re.I,
)


def find_oven_temps(text: str) -> list[int]:
    """Celsius temperatures in the text. Values given only in Fahrenheit are converted."""
    celsius, fahrenheit = [], []
    for m in _TEMP.finditer(_clean(text)):
        value, unit = int(m[1]), (m[2] or "").lower()
        marked = bool(re.search(r"°|º|degr|gra[du]|stopni|derece", m[0], re.I))
        if unit.startswith("f") and 200 <= value <= 550:
            fahrenheit.append(round((value - 32) / 1.8 / 5) * 5)
        elif (unit.startswith("c") or marked) and 50 <= value <= 300:
            celsius.append(value)
    return celsius or fahrenheit
