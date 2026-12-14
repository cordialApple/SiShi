from collections.abc import Iterator
from typing import Any

import pytest

pytest.importorskip("torch", reason="install experiment dependency group")
pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from app.inference import MODEL_DIR, resolveFontPath
from fastapi.testclient import TestClient


def isServable() -> bool:
    try:
        resolveFontPath()
    except FileNotFoundError:
        return False
    return (MODEL_DIR / "retriever.pt").is_file()


pytestmark = pytest.mark.skipif(not isServable(), reason="model font or exported assets missing")


@pytest.fixture(scope="module")
def client() -> Iterator[TestClient]:
    from app.main import app

    with TestClient(app) as testClient:
        yield testClient


def postSearch(client: TestClient, clues: list[Any], **extra: Any) -> Any:
    return client.post("/api/search", json={"clues": clues, **extra})


def test_health(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "model": "cnn-visual-seed19", "candidates": 4000}


def test_search_matches_seed19_benchmark_ranking(client: TestClient) -> None:
    clues = [{"glyph": "木", "position": "left"}, {"glyph": "寸", "position": "right"}]
    response = postSearch(client, clues, k=10)
    assert response.status_code == 200
    body = response.json()
    assert body["candidate_count"] == 4000
    assert body["latency_ms"] >= 0
    chars = "".join(row["char"] for row in body["results"])
    assert chars == "村材杉犰机林讹彬桃计"
    top = body["results"][0]
    assert top["rank"] == 1
    assert top["pinyin"] == ["cūn"]
    assert top["decomposition"] == "⿰木寸"
    scores = [row["score"] for row in body["results"]]
    assert scores == sorted(scores, reverse=True)


def test_search_default_k(client: TestClient) -> None:
    response = postSearch(client, [{"glyph": "女", "position": "left"}])
    assert response.status_code == 200
    assert len(response.json()["results"]) == 10


@pytest.mark.parametrize(
    ("payload", "fragment"),
    [
        ({"clues": [{"glyph": "木", "position": "middle"}]}, "position"),
        ({"clues": [{"glyph": "木寸", "position": "left"}]}, "exactly one character"),
        ({"clues": [{"glyph": "", "position": "left"}]}, "exactly one character"),
        ({"clues": []}, "clues"),
        ({"clues": [{"glyph": "木", "position": "left"}] * 5}, "clues"),
        ({"clues": [{"glyph": "木", "position": "left"}], "k": 0}, "k"),
        ({"clues": [{"glyph": "木", "position": "left"}], "k": 51}, "k"),
        ({}, "clues"),
    ],
)
def test_search_rejects_invalid_requests(
    client: TestClient, payload: dict[str, Any], fragment: str
) -> None:
    response = client.post("/api/search", json=payload)
    assert response.status_code == 422
    detail = response.json()["detail"]
    assert isinstance(detail, str)
    assert fragment in detail


@pytest.mark.parametrize("glyph", ["😀", "", " "])
def test_search_rejects_unrenderable_glyph(client: TestClient, glyph: str) -> None:
    response = postSearch(client, [{"glyph": glyph, "position": "left"}])
    assert response.status_code == 422
    assert response.json() == {"detail": f"Cannot render '{glyph}' in the model font"}


def test_examples_is_list(client: TestClient) -> None:
    response = client.get("/api/examples")
    assert response.status_code == 200
    assert isinstance(response.json(), list)
