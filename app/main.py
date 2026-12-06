import json
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from app.inference import SearchEngine, UnrenderableGlyphError

APP_DIR = Path(__file__).resolve().parent
STATIC_DIR = APP_DIR / "static"
EXAMPLES_PATH = APP_DIR / "data" / "examples.json"


class Clue(BaseModel):
    glyph: str
    position: Literal["top", "bottom", "left", "right"]

    @field_validator("glyph")
    @classmethod
    def requireSingleCharacter(cls, glyph: str) -> str:
        if len(glyph) != 1:
            raise ValueError("glyph must be exactly one character")
        return glyph


class SearchRequest(BaseModel):
    clues: list[Clue] = Field(min_length=1, max_length=4)
    k: int = Field(default=10, ge=1, le=50)


class SearchResult(BaseModel):
    rank: int
    char: str
    score: float
    pinyin: list[str]
    definition: str
    decomposition: str


class SearchResponse(BaseModel):
    results: list[SearchResult]
    candidate_count: int
    latency_ms: float


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.engine = SearchEngine()
    yield


app = FastAPI(title="SiShi", lifespan=lifespan)


def describeValidationError(error: dict[str, Any]) -> str:
    location = ".".join(str(part) for part in error["loc"] if part != "body")
    message = str(error["msg"]).removeprefix("Value error, ")
    return f"{location}: {message}" if location else message


@app.exception_handler(RequestValidationError)
async def handleValidationError(_: Request, exc: RequestValidationError) -> JSONResponse:
    errors = exc.errors()
    detail = describeValidationError(errors[0]) if errors else "Invalid request"
    return JSONResponse(status_code=422, content={"detail": detail})


@app.get("/api/health")
def health(request: Request) -> dict[str, Any]:
    engine: SearchEngine = request.app.state.engine
    return {"status": "ok", "model": engine.modelName, "candidates": len(engine.candidates)}


@app.post("/api/search")
def search(body: SearchRequest, request: Request) -> SearchResponse:
    engine: SearchEngine = request.app.state.engine
    start = time.perf_counter()
    try:
        results = engine.search([(clue.glyph, clue.position) for clue in body.clues], body.k)
    except UnrenderableGlyphError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return SearchResponse(
        results=[SearchResult(**row) for row in results],
        candidate_count=len(engine.candidates),
        latency_ms=round((time.perf_counter() - start) * 1000, 2),
    )


@app.get("/api/examples")
def examples() -> list[dict[str, Any]]:
    if not EXAMPLES_PATH.is_file():
        return []
    return list(json.loads(EXAMPLES_PATH.read_text(encoding="utf-8")))


STATIC_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
