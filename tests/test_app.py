import json

import pytest
from fastapi.testclient import TestClient

from tischzeit import app as web
from tischzeit import llm
from tischzeit.models import Dish

client = TestClient(web.app)


def test_sample_dinner_can_be_planned_without_a_model():
    dishes = client.get("/api/sample").json()
    assert len(dishes) >= 3
    plan = client.post("/api/plan", json={"dishes": dishes, "serve": 1140}).json()
    assert plan["problems"] == [] and plan["serve"] == 1140
    assert len(plan["tasks"]) == sum(len(d["steps"]) for d in dishes)


def test_impossible_plan_gives_a_readable_reason():
    dishes = client.get("/api/sample").json()
    r = client.post("/api/plan", json={"dishes": dishes, "serve": 0, "kitchen": {"burners": 0}})
    assert r.status_code == 422 and "burner" in r.json()["detail"]


def test_reading_streams_titles_then_the_dish(monkeypatch):
    def fake(text, dish_id, on_text):
        on_text('{"steps":[{"title": "Chop \\"it\\"", ')
        return Dish(id=dish_id, name=text, steps=[])

    monkeypatch.setattr(web, "read_recipe", fake)
    r = client.post("/api/read", json={"text": "Soup", "dish_id": "a"})
    events = [json.loads(x) for x in r.text.splitlines()]
    assert events[0] == {"found": 1, "title": 'Chop "it"'}
    assert events[1]["dish"]["name"] == "Soup"


def test_reading_error_reaches_the_page(monkeypatch):
    def fake(*_):
        raise llm.ModelError("Is Ollama running?")

    monkeypatch.setattr(web, "read_recipe", fake)
    r = client.post("/api/read", json={"text": "Soup", "dish_id": "a"})
    assert json.loads(r.text) == {"error": "Is Ollama running?"}


def test_bad_photo_is_refused():
    r = client.post("/api/photo", files={"file": ("x.jpg", b"not a photo")})
    assert r.status_code == 422 and "photo" in r.json()["detail"]


def test_other_host_names_are_refused():
    assert client.get("/api/status", headers={"host": "evil.example"}).status_code == 400


@pytest.mark.parametrize("path", ["/", "/app.js", "/style.css"])
def test_pages_are_served(path):
    assert client.get(path).status_code == 200
