import json
import random
from collections import defaultdict
from pathlib import Path
from statistics import mean

from app.inference import DIRECTIONS, SearchEngine, UnrenderableGlyphError
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
BENCHMARK = ROOT / "experiments" / "results_scaled" / "benchmark.json"
CHALLENGES = ROOT / "experiments" / "user_proxy_challenges.json"
EXAMPLES = ROOT / "app" / "data" / "examples.json"
OUT = ROOT / "artifacts" / "topk-audit"
SLICES = (
    "validation",
    "seen_target_new_edge",
    "new_target_canonical",
    "new_target_proxy",
    "new_family_canonical",
    "new_family_proxy",
)
STRATA = ((1, 1, 3), (2, 10, 3), (11, 10**9, 2))
EXTRA = [("readme-fail-chang", "场", [["土", "left"], ["勿", "right"]])]
K = 10
RANDOM_BASELINE_DRAWS = 20
LABEL_FONT = "C:/Windows/Fonts/arial.ttf"
LAYOUT = {"⿰": "L|R", "⿱": "T/B", "⿲": "L|M|R", "⿳": "T/M/B"}
CELL_W, CELL_H = 118, 150


def describeLayout(decomposition: str) -> str:
    if decomposition and decomposition[0] in LAYOUT:
        return f"{LAYOUT[decomposition[0]]} {' '.join(decomposition[1:])}"
    return decomposition or "-"


def slotMatches(slots: list[list[str]], targetSlots: list[list[str]], clues: list) -> int:
    owned = {(component, direction) for component, direction in slots}
    targetAt = {direction: component for component, direction in targetSlots}
    return sum(1 for _, direction in clues if (targetAt.get(direction), direction) in owned)


def structuralMetrics(engine: SearchEngine, benchmark: dict) -> dict:
    targets = benchmark["targets"]
    pool = list(targets)
    rng = random.Random(7)
    perSlice: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    ranked: dict[str, list[dict]] = defaultdict(list)
    for query in benchmark["queries"]:
        if query["slice"] not in SLICES:
            continue
        clues = query["inputs"]
        targetSlots = targets[query["target"]]["slots"]
        results = engine.search([(glyph, direction) for glyph, direction in clues], len(pool))
        order = [row["char"] for row in results]
        rank = order.index(query["target"]) + 1
        matches = [
            slotMatches(targets[char]["slots"], targetSlots, clues)
            for char in order[:K]
            if char != query["target"]
        ]
        full = [count == len(clues) for count in matches]
        anyMatch = [count > 0 for count in matches]
        others = [char for char in pool if char != query["target"]]
        baseline = [
            mean(
                slotMatches(targets[char]["slots"], targetSlots, clues) > 0
                for char in rng.sample(others, K - 1)
            )
            for _ in range(RANDOM_BASELINE_DRAWS)
        ]
        stats = perSlice[query["slice"]]
        stats["hit1"].append(rank == 1)
        stats["hit10"].append(rank <= K)
        stats["neighbor_full_slot_match"].append(mean(full))
        stats["neighbor_any_slot_match"].append(mean(anyMatch))
        stats["random_any_slot_match"].append(mean(baseline))
        ranked[query["slice"]].append({**query, "rank": rank})
    summary = {
        name: {"n": len(values["hit1"]), **{key: round(mean(v), 4) for key, v in values.items()}}
        for name, values in perSlice.items()
    }
    return {"summary": summary, "ranked": ranked}


def sampleAudit(ranked: dict[str, list[dict]]) -> list[dict]:
    rng = random.Random(2026)
    chosen = []
    for name in SLICES:
        rows = ranked[name]
        for low, high, count in STRATA:
            bucket = [row for row in rows if low <= row["rank"] <= high]
            chosen.extend(rng.sample(bucket, min(count, len(bucket))))
    challenges = json.loads(CHALLENGES.read_text("utf-8"))["queries"]
    chosen.extend(
        {
            "id": f"user-{row['id']}",
            "slice": "user_challenge",
            "kind": "user",
            "target": row["target"],
            "inputs": row["inputs"],
        }
        for row in challenges
    )
    chosen.extend(
        {
            "id": f"readme-{example['expected']}",
            "slice": "readme_example",
            "kind": "demo",
            "target": example["expected"],
            "inputs": [[clue["glyph"], clue["position"]] for clue in example["clues"]],
        }
        for example in json.loads(EXAMPLES.read_text("utf-8"))
    )
    chosen.extend(
        {"id": qid, "slice": "known_failure", "kind": "demo", "target": target, "inputs": inputs}
        for qid, target, inputs in EXTRA
    )
    return chosen


class SheetPainter:
    def __init__(self, fontPath: Path) -> None:
        self.glyph = ImageFont.truetype(str(fontPath), 64)
        self.glyphLarge = ImageFont.truetype(str(fontPath), 88)
        self.cjkSmall = ImageFont.truetype(str(fontPath), 16)
        self.label = ImageFont.truetype(LABEL_FONT, 15)
        self.title = ImageFont.truetype(LABEL_FONT, 18)

    def paint(self, entry: dict, path: Path) -> None:
        width = CELL_W * 5 + 40
        sheet = Image.new("RGB", (width, 210 + CELL_H * 2 + 20), "white")
        draw = ImageDraw.Draw(sheet)
        draw.text((20, 10), f"{entry['id']}  [{entry['slice']}]", font=self.title, fill="black")
        x = 20
        for glyph, direction in entry["inputs"]:
            draw.rectangle((x, 40, x + 110, 170), outline="#888")
            draw.text((x + 55, 100), glyph, font=self.glyphLarge, fill="#1d1a16", anchor="mm")
            draw.text(
                (x + 55, 185), f"clue @ {direction}", font=self.label, fill="#333", anchor="mm"
            )
            x += 130
        x += 20
        draw.rectangle((x, 40, x + 110, 170), outline="#2f6f5e", width=3)
        draw.text((x + 55, 100), entry["target"], font=self.glyphLarge, fill="#2f6f5e", anchor="mm")
        rank = entry["target_rank"]
        draw.text(
            (x + 55, 185), f"TARGET (rank {rank})", font=self.label, fill="#2f6f5e", anchor="mm"
        )
        draw.text(
            (x + 130, 90),
            describeLayout(entry["target_decomposition"]),
            font=self.cjkSmall,
            fill="#333",
        )
        for index, row in enumerate(entry["top10"]):
            cx = 20 + (index % 5) * CELL_W
            cy = 210 + (index // 5) * CELL_H
            isTarget = row["char"] == entry["target"]
            draw.rectangle(
                (cx, cy, cx + CELL_W - 8, cy + CELL_H - 8),
                outline="#2f6f5e" if isTarget else "#bbb",
                width=3 if isTarget else 1,
            )
            draw.text(
                (cx + 6, cy + 4),
                f"#{index + 1}  {row['score']:.3f}",
                font=self.label,
                fill="#b8322a",
            )
            draw.text((cx + 55, cy + 66), row["char"], font=self.glyph, fill="black", anchor="mm")
            draw.text(
                (cx + 55, cy + 122),
                describeLayout(row["decomposition"]),
                font=self.cjkSmall,
                fill="#555",
                anchor="mm",
            )
        sheet.save(path)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    engine = SearchEngine()
    benchmark = json.loads(BENCHMARK.read_text("utf-8"))
    metrics = structuralMetrics(engine, benchmark)
    (OUT / "structural_metrics.json").write_text(json.dumps(metrics["summary"], indent=1), "utf-8")
    decompositions = {row["char"]: row["decomposition"] for row in engine.candidates}
    painter = SheetPainter(engine.fontPath)
    manifest = []
    for entry in sampleAudit(metrics["ranked"]):
        clues = [(glyph, direction) for glyph, direction in entry["inputs"]]
        unsupported = {direction for _, direction in clues} - set(DIRECTIONS)
        if unsupported:
            print(f"skip {entry['id']}: unsupported positions {sorted(unsupported)}")
            continue
        try:
            results = engine.search(clues, len(engine.candidates))
        except UnrenderableGlyphError as error:
            print(f"skip {entry['id']}: {error}")
            continue
        order = [row["char"] for row in results]
        sheet = OUT / f"{entry['id']}.png"
        record = {
            "id": entry["id"],
            "slice": entry["slice"],
            "kind": entry["kind"],
            "target": entry["target"],
            "inputs": entry["inputs"],
            "target_in_candidates": entry["target"] in order,
            "target_rank": order.index(entry["target"]) + 1 if entry["target"] in order else None,
            "target_decomposition": decompositions.get(entry["target"], ""),
            "top10": [
                {"char": row["char"], "score": row["score"], "decomposition": row["decomposition"]}
                for row in results[:K]
            ],
            "sheet": str(sheet),
        }
        painter.paint(record, sheet)
        manifest.append(record)
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), "utf-8")
    print(json.dumps(metrics["summary"], indent=1))
    print(f"{len(manifest)} audit sheets in {OUT}")


if __name__ == "__main__":
    main()
