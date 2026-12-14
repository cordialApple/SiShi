import argparse
import json
import random
import tempfile
from pathlib import Path

from app.inference import DIRECTIONS, SearchEngine
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
EXTENSION_DIR = ROOT / "extension"
SCORE_TOLERANCE = 2e-4

RUN_QUERIES = """
async (queries) => {
  await window.sishiReady;
  const out = [];
  for (const clues of queries) {
    const response = await fetch("/api/search", {
      method: "POST",
      body: JSON.stringify({ clues, k: 10 }),
    });
    out.push((await response.json()).results);
  }
  return out;
}
"""


def buildQueries(engine: SearchEngine, count: int) -> list[list[dict[str, str]]]:
    examples = json.loads((ROOT / "app" / "data" / "examples.json").read_text("utf-8"))
    queries = [example["clues"] for example in examples]
    pool = [row["char"] for row in engine.candidates]
    rng = random.Random(0)
    for _ in range(count):
        size = rng.randint(1, 3)
        queries.append(
            [{"glyph": rng.choice(pool), "position": rng.choice(DIRECTIONS)} for _ in range(size)]
        )
    return queries


def runExtension(queries: list[list[dict[str, str]]], screenshot: Path | None) -> list:
    with sync_playwright() as playwright, tempfile.TemporaryDirectory() as profile:
        context = playwright.chromium.launch_persistent_context(
            profile,
            channel="chromium",
            headless=True,
            viewport={"width": 420, "height": 900},
            args=[
                f"--disable-extensions-except={EXTENSION_DIR}",
                f"--load-extension={EXTENSION_DIR}",
            ],
        )
        worker = (
            context.service_workers[0]
            if context.service_workers
            else context.wait_for_event("serviceworker")
        )
        extensionId = worker.url.split("/")[2]
        page = context.new_page()
        errors: list[str] = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(f"chrome-extension://{extensionId}/panel.html")
        results = page.evaluate(RUN_QUERIES, queries)
        if screenshot:
            page.locator(".chip").first.click()
            page.locator(".result-card").first.wait_for()
            page.screenshot(path=str(screenshot), full_page=True)
        context.close()
    if errors:
        raise SystemExit(f"page errors: {errors}")
    return results


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--random", type=int, default=300)
    parser.add_argument("--screenshot", type=Path)
    args = parser.parse_args()
    engine = SearchEngine()
    queries = buildQueries(engine, args.random)
    actual = runExtension(queries, args.screenshot)
    orderMismatches = 0
    worstScore = 0.0
    for clues, got in zip(queries, actual, strict=True):
        want = engine.search([(clue["glyph"], clue["position"]) for clue in clues], 10)
        if [row["char"] for row in got] != [row["char"] for row in want]:
            orderMismatches += 1
        worstScore = max(
            worstScore, *(abs(a["score"] - b["score"]) for a, b in zip(got, want, strict=True))
        )
    print(f"{len(queries)} queries, top-10 order mismatches: {orderMismatches}")
    print(f"max score diff: {worstScore:.5f}")
    if orderMismatches or worstScore > SCORE_TOLERANCE:
        raise SystemExit("extension scores drift from the Python engine")


if __name__ == "__main__":
    main()
