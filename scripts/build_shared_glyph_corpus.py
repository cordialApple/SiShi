import argparse
import csv
import gzip
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

import numpy as np
import yaml
from PIL import ImageFont
from scipy.stats import spearmanr

FONT_SIZE = 80
GROUPS = {"JFL": "expert", "CFL": "expert", "JSL": "learner", "CSL": "learner", "NON-CJK": "novice"}


def tghLevel(index: int) -> int:
    if index <= 3500:
        return 1
    if index <= 6500:
        return 2
    return 3


def loadYamlDocs(path: Path) -> list[dict]:
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as handle:
        return [doc for doc in yaml.safe_load_all(handle) if doc]


def loadTgh(unihanDir: Path) -> dict[str, int]:
    levels = {}
    for line in (unihanDir / "Unihan_OtherMappings.txt").read_text(encoding="utf-8").splitlines():
        parts = line.split("\t")
        if len(parts) == 3 and parts[1] == "kTGH":
            levels[chr(int(parts[0][2:], 16))] = tghLevel(int(parts[2].split(":")[1]))
    return levels


def loadFont(path: Path) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(path), FONT_SIZE)


def renderMask(font: ImageFont.FreeTypeFont, glyph: str) -> np.ndarray:
    mask = font.getmask(glyph)
    return np.asarray(mask, dtype=np.uint8).reshape(mask.size[1], mask.size[0])


def compareGlyphs(chars: set[str], jpFont, scFont) -> dict[str, dict]:
    result = {}
    for glyph in sorted(chars):
        jp, sc = renderMask(jpFont, glyph), renderMask(scFont, glyph)
        if jp.shape != sc.shape:
            result[glyph] = {"identical": False, "diff": 1.0}
            continue
        ink = max(int((jp > 0).sum() + (sc > 0).sum()), 1)
        diff = float((np.abs(jp.astype(int) - sc.astype(int)) > 64).sum() * 2 / ink)
        result[glyph] = {"identical": bool(np.array_equal(jp, sc)), "diff": diff}
    return result


def pairKey(a: str, b: str) -> tuple[str, str]:
    return (a, b) if a <= b else (b, a)


def writeCsv(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def addSummary(row: dict, prefix: str, values: list) -> None:
    row[f"{prefix}_n"] = len(values)
    row[f"{prefix}_mean"] = round(mean(values), 3) if values else ""


def buildCorpus(args) -> dict:
    yencken = Path(args.yencken)
    tgh = loadTgh(Path(args.unihan))
    participants = {p["id"]: p for p in loadYamlDocs(yencken / "kanjiexp_participants.yaml.gz")}
    judgements = loadYamlDocs(yencken / "kanjiexp_judgements.yaml.gz")
    pool = loadYamlDocs(yencken / "poolexp_judgements.yaml.gz")
    flashcards = []
    for line in (yencken / "flashcards.csv").read_text(encoding="utf-8").splitlines():
        _, pivot, neighbours = line.split(" ", 2)
        flashcards.extend((pivot, n) for n in neighbours.strip())

    chars = {j[k] for j in judgements for k in ("kanjiA", "kanjiB")}
    chars |= {c for p in pool for c in [p["pivot"], *p["distractors"]]}
    chars |= {c for pair in flashcards for c in pair}
    glyphs = compareGlyphs(
        chars & tgh.keys(), loadFont(Path(args.jp_font)), loadFont(Path(args.sc_font))
    )

    def tier(a: str, b: str) -> str | None:
        if a not in glyphs or b not in glyphs:
            return None
        return (
            "glyph_identical"
            if glyphs[a]["identical"] and glyphs[b]["identical"]
            else "codepoint_shared"
        )

    ratings = defaultdict(lambda: defaultdict(list))
    rawRows = []
    for j in judgements:
        group = participants.get(j["participantId"], {}).get("languageGroup")
        a, b = pairKey(j["kanjiA"], j["kanjiB"])
        pairTier = tier(a, b)
        if pairTier is None or group not in GROUPS:
            continue
        ratings[(a, b)][group].append(j["value"])
        rawRows.append(
            {
                "a": a,
                "b": b,
                "tier": pairTier,
                "participant": j["participantId"],
                "group": group,
                "rating": j["value"],
            }
        )

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    writeCsv(out / "ratings_raw.csv", rawRows)

    pairRows = []
    for (a, b), byGroup in sorted(ratings.items()):
        row = {"a": a, "b": b, "tier": tier(a, b), "tgh_level_a": tgh[a], "tgh_level_b": tgh[b]}
        for role in ("expert", "learner", "novice"):
            addSummary(row, role, [v for g, vs in byGroup.items() if GROUPS[g] == role for v in vs])
        for group in ("JFL", "CFL"):
            addSummary(row, group, byGroup.get(group, []))
        pairRows.append(row)
    writeCsv(out / "pairs.csv", pairRows)

    confusables = []
    for a, b in flashcards:
        if pairTier := tier(a, b):
            confusables.append(
                {"source": "flashcards", "a": a, "b": b, "tier": pairTier, "selected": 1}
            )
    for p in pool:
        source = "pool_participant_" + str(p["participant_id"])
        selected = p["selected"] or []
        for d in p["distractors"]:
            if pairTier := tier(p["pivot"], d):
                confusables.append(
                    {
                        "source": source,
                        "a": p["pivot"],
                        "b": d,
                        "tier": pairTier,
                        "selected": int(d in selected),
                    }
                )
    writeCsv(out / "confusables.csv", confusables)

    def agreement(rows: list[dict], left: str, right: str) -> dict:
        both = [r for r in rows if r[f"{left}_n"] and r[f"{right}_n"]]
        rho = spearmanr([r[f"{left}_mean"] for r in both], [r[f"{right}_mean"] for r in both])
        return {"pairs": len(both), "rho": round(float(rho.statistic), 3), "p": float(rho.pvalue)}

    strict = [r for r in pairRows if r["tier"] == "glyph_identical"]
    allPairs = {pairKey(j["kanjiA"], j["kanjiB"]) for j in judgements}
    groupCounts = Counter(p.get("languageGroup") for p in participants.values())
    stats = {
        "source_pairs": len(allPairs),
        "source_judgements": len(judgements),
        "participants_by_group": dict(groupCounts),
        "kanji_in_source": len(chars),
        "kanji_in_tgh": len(glyphs),
        "kanji_glyph_identical": sum(g["identical"] for g in glyphs.values()),
        "kanji_locale_variant": sorted(c for c, g in glyphs.items() if not g["identical"]),
        "pairs_codepoint_shared": len(pairRows),
        "pairs_glyph_identical": sum(r["tier"] == "glyph_identical" for r in pairRows),
        "pairs_with_expert_rating": sum(bool(r["expert_n"]) for r in pairRows),
        "judgements_kept": len(rawRows),
        "confusables_kept": len(confusables),
        "spearman_jfl_vs_cfl": agreement(pairRows, "JFL", "CFL"),
        "spearman_jfl_vs_cfl_glyph_identical": agreement(strict, "JFL", "CFL"),
        "spearman_expert_vs_novice": agreement(pairRows, "expert", "novice"),
        "spearman_expert_vs_learner": agreement(pairRows, "expert", "learner"),
    }
    (out / "stats.json").write_text(
        json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return stats


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--yencken", default="data/external/yencken")
    parser.add_argument("--unihan", default="data/external/unihan")
    parser.add_argument("--jp-font", default="data/external/noto-jp/NotoSansJP-VF.ttf")
    parser.add_argument("--sc-font", default="C:/Windows/Fonts/NotoSansSC-VF.ttf")
    parser.add_argument("--out", default="datasets/shared_glyph_similarity")
    stats = buildCorpus(parser.parse_args())
    print(
        json.dumps(
            {k: v for k, v in stats.items() if k != "kanji_locale_variant"},
            ensure_ascii=False,
            indent=2,
        )
    )
    print("locale variants:", "".join(stats["kanji_locale_variant"]))


if __name__ == "__main__":
    main()
