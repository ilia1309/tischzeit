"""The web app: three endpoints and a folder of static files."""

from __future__ import annotations

import argparse
import json
import queue
import re
import threading
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import llm
from .checker import check
from .models import Dish, Fixed, Kitchen, Plan
from .reader import read_recipe
from .solver import CannotPlan, make_plan

HERE = Path(__file__).parent
MAX_PHOTO = 15 * 1024 * 1024

app = FastAPI(title="Tischzeit")
# Only this computer may call the API, also when a web page tries to reach it by another name.
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])


class ReadRequest(BaseModel):
    text: str
    dish_id: str = Field(pattern=r"^[a-z0-9-]{1,40}$")


class PlanRequest(BaseModel):
    dishes: list[Dish] = Field(min_length=1, max_length=8)
    kitchen: Kitchen = Kitchen()
    serve: int
    now: int | None = None
    fixed: list[Fixed] = Field(default_factory=list)


@app.get("/api/status")
def status() -> dict:
    return llm.status()


@app.get("/api/sample")
def sample() -> list[Dish]:
    """A dinner that was read by the model earlier, so the app can be tried without one."""
    return [Dish(**d) for d in json.loads((HERE / "sample.json").read_text("utf-8"))]


@app.post("/api/photo")
def photo(file: UploadFile) -> dict[str, str]:
    data = file.file.read(MAX_PHOTO + 1)
    if len(data) > MAX_PHOTO:
        raise HTTPException(413, "The photo is larger than 15 MB.")
    try:
        return {"text": llm.read_photo(data)}
    except llm.ModelError as e:
        raise HTTPException(422, str(e)) from e


@app.post("/api/read")
def read(req: ReadRequest) -> StreamingResponse:
    """Stream the titles of the steps while the model finds them, then the checked dish."""
    events: queue.Queue[dict | None] = queue.Queue()

    def work() -> None:
        shown = 0

        def on_text(text: str) -> None:
            nonlocal shown
            titles = re.findall(r'"title":\s*"((?:[^"\\]|\\.)*)"', text)
            if len(titles) != shown:
                shown = len(titles)
                if titles:
                    events.put({"found": shown, "title": json.loads(f'"{titles[-1]}"')})

        try:
            events.put({"dish": read_recipe(req.text, req.dish_id, on_text).model_dump()})
        except llm.ModelError as e:
            events.put({"error": str(e)})
        except Exception:
            events.put({"error": "Something went wrong while reading this recipe."})
            raise
        finally:
            events.put(None)

    threading.Thread(target=work, daemon=True).start()

    def lines():
        while (event := events.get()) is not None:
            yield json.dumps(event, ensure_ascii=False) + "\n"

    return StreamingResponse(lines(), media_type="application/x-ndjson")


@app.post("/api/plan")
def plan(req: PlanRequest) -> Plan:
    if len({d.id for d in req.dishes}) != len(req.dishes):
        raise HTTPException(422, "Two dishes have the same id.")
    try:
        result = make_plan(req.dishes, req.kitchen, req.serve, req.now, req.fixed)
    except CannotPlan as e:
        raise HTTPException(422, str(e)) from e
    pinned = frozenset(f.key for f in req.fixed)
    found = check(req.dishes, req.kitchen, result.tasks, result.serve, pinned)
    result.problems = [p["detail"] for p in found]
    return result


class Fresh(StaticFiles):
    """Let the browser ask for changes every time, so an update is never half old."""

    def file_response(self, *args, **kwargs):
        response = super().file_response(*args, **kwargs)
        response.headers["Cache-Control"] = "no-cache"
        return response


app.mount("/", Fresh(directory=HERE / "static", html=True), name="static")


def main() -> None:
    parser = argparse.ArgumentParser(description="Start Tischzeit on this computer.")
    parser.add_argument("--port", type=int, default=8017)
    args = parser.parse_args()
    print(f"Tischzeit is ready: http://localhost:{args.port}")
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
