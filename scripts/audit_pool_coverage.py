import json

import torch
from app.inference import DIRECTIONS, SearchEngine, UnrenderableGlyphError
from scripts.audit_topk import BENCHMARK, ROOT, K
from scripts.audit_topk import OUT as AUDIT_OUT

DICTIONARY = next((ROOT / "data" / "raw" / "makemeahanzi").glob("*/dictionary.txt"))
OUT = AUDIT_OUT / "pool_coverage.json"
SLICES = ("validation", "new_target_canonical", "new_target_proxy", "new_family_proxy")
TWO_PART = ("⿰", "⿱")


def commonCharacters() -> set[str]:
    chars = set()
    for high in range(0xB0, 0xD8):
        for low in range(0xA1, 0xFF):
            try:
                chars.add(bytes([high, low]).decode("gb2312"))
            except UnicodeDecodeError:
                continue
    return chars


def twoPartCharacters() -> list[str]:
    rows = [json.loads(line) for line in DICTIONARY.read_text("utf-8").splitlines()]
    return [
        row["character"]
        for row in rows
        if (ids := row.get("decomposition", ""))[:1] in TWO_PART
        and len(ids) == 3
        and "？" not in ids  # noqa: RUF001
    ]


def renderable(engine: SearchEngine, chars: list[str]) -> list[str]:
    kept = []
    for char in chars:
        try:
            engine.renderer.render(char)
        except UnrenderableGlyphError:
            continue
        kept.append(char)
    return kept


def extendPool(
    engine: SearchEngine, base: list[str], extra: list[str]
) -> tuple[list[str], torch.Tensor]:
    with torch.inference_mode():
        vectors = engine.model.encodeCandidates(
            engine.model.encodeGlyphs(engine.renderer.renderBatch(extra))
        )
    return base + extra, torch.cat([engine.vectors, vectors])


def encodeQueries(engine: SearchEngine, queries: list[dict]) -> list[torch.Tensor]:
    encoded = []
    with torch.inference_mode():
        for query in queries:
            images = engine.renderer.renderBatch([glyph for glyph, _ in query["inputs"]])
            directions = torch.tensor(
                [DIRECTIONS.index(direction) for _, direction in query["inputs"]]
            )
            encoded.append(engine.model.encodeQuery(engine.model.encodeGlyphs(images), directions))
    return encoded


def evaluatePool(
    chars: list[str], vectors: torch.Tensor, queries: list[dict], queryVectors: list[torch.Tensor]
) -> dict:
    index = {char: i for i, char in enumerate(chars)}
    stats = {name: [0, 0, 0] for name in SLICES}
    with torch.inference_mode():
        for query, queryVector in zip(queries, queryVectors, strict=True):
            scores = vectors @ queryVector
            rank = int((scores > scores[index[query["target"]]]).sum()) + 1
            row = stats[query["slice"]]
            row[0] += rank == 1
            row[1] += rank <= K
            row[2] += 1
    return {
        name: {"hit1": round(h1 / n, 4), "hit10": round(h10 / n, 4)}
        for name, (h1, h10, n) in stats.items()
    }


def main() -> None:
    engine = SearchEngine()
    common = commonCharacters()
    base = [row["char"] for row in engine.candidates]
    owned = set(base)
    extraAll = renderable(engine, [char for char in twoPartCharacters() if char not in owned])
    extraCommon = [char for char in extraAll if char in common]
    queries = [
        query
        for query in json.loads(BENCHMARK.read_text("utf-8"))["queries"]
        if query["slice"] in SLICES
    ]
    queryVectors = encodeQueries(engine, queries)
    pools = {
        "current": (base, engine.vectors),
        "plus_common": extendPool(engine, base, extraCommon),
        "all_two_part": extendPool(engine, base, extraAll),
    }
    report = {
        name: {
            "size": len(chars),
            "common_coverage": sum(char in common for char in chars),
            "common_total": len(common),
            "slices": evaluatePool(chars, vectors, queries, queryVectors),
        }
        for name, (chars, vectors) in pools.items()
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=1), "utf-8")
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
