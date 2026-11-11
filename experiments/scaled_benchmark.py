import argparse
import copy
import csv
import hashlib
import importlib.metadata
import json
import platform
import random
import time
from collections import Counter, defaultdict
from collections.abc import Callable
from datetime import UTC, datetime
from itertools import pairwise
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np

if TYPE_CHECKING:
    import torch
    from torch import Tensor

    from experiments.proxy_lab import Retriever

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent
SOURCE = REPO / "data/raw/makemeahanzi/bddc96d41bef78427ed0e034e9f7e31d71fd1b92/dictionary.txt"
OUTPUT = ROOT / "results_scaled"
CACHE = REPO / "artifacts/scaled-benchmark"
EXPERIMENT = "sishi-scaled-benchmark-v1"
FONTS = ("NotoSansSC-VF.ttf", "simhei.ttf", "NotoSerifSC-VF.ttf")
LAYOUTS = {"⿰": ("left", "right"), "⿱": ("top", "bottom")}
UNKNOWN = chr(0xFF1F)
VARIANTS = ("visual", "hard", "no_direction", "target_id")
SEEDS = (7, 19, 43)
SLICES = (
    "seen_target_new_edge",
    "new_target_canonical",
    "new_target_proxy",
    "new_family_canonical",
    "new_family_proxy",
    "new_target_proxy_font",
)
STRICT = ("new_family_canonical_strict", "new_family_proxy_strict")
REPORTED = (*SLICES, *STRICT)
CONTROLS = ("new_target_proxy_shuffled",)
CHECKPOINT_RULE = "max validation MRR; target_id uses final epoch"
CONTRASTS = (("hard", "visual"), ("visual", "target_id"), ("visual", "no_direction"))
COLORS = {"visual": "#0072B2", "hard": "#D55E00", "no_direction": "#009E73", "target_id": "#777777"}
Json = dict[str, Any]
Slot = tuple[str, str]
Targets = dict[str, tuple[Slot, Slot]]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def writeJson(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=1), encoding="utf-8")


def readJson(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def loadDictionary(path: Path) -> list[Json]:
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def parseEligible(rows: list[Json]) -> Targets:
    targets: Targets = {}
    for row in rows:
        ids, character = row.get("decomposition", ""), row["character"]
        if len(ids) != 3 or ids[0] not in LAYOUTS or UNKNOWN in ids[1:] or character in ids:
            continue
        first, second = LAYOUTS[ids[0]]
        targets[character] = ((ids[1], first), (ids[2], second))
    return targets


def findRenderable(glyphs: set[str], fontPaths: list[Path]) -> set[str]:
    from PIL import ImageFont

    renderable = set(glyphs)
    for path in fontPaths:
        font = ImageFont.truetype(str(path), 80)
        missing = bytes(font.getmask(chr(0x10FFFF)))
        renderable = {glyph for glyph in renderable if bytes(font.getmask(glyph)) != missing}
    return renderable


def restrictRenderable(targets: Targets, renderable: set[str]) -> Targets:
    return {
        target: slots
        for target, slots in targets.items()
        if target in renderable and all(slot[0] in renderable for slot in slots)
    }


def capPool(targets: Targets, size: int, seed: int) -> Targets:
    if len(targets) <= size:
        return dict(targets)
    keep = set(random.Random(f"{seed}:cap").sample(sorted(targets), size))
    return {target: slots for target, slots in sorted(targets.items()) if target in keep}


def indexSlots(targets: Targets) -> dict[Slot, list[str]]:
    index: dict[Slot, list[str]] = defaultdict(list)
    for target in sorted(targets):
        for slot in targets[target]:
            index[slot].append(target)
    return dict(index)


def chooseSiblings(
    target: str,
    slot: Slot,
    index: dict[Slot, list[str]],
    allowed: set[str],
    cap: int,
    rng: random.Random,
) -> list[str]:
    options = [other for other in index.get(slot, []) if other != target and other in allowed]
    return rng.sample(options, min(cap, len(options)))


def chooseFamilies(
    targets: Targets, fraction: float, maxShare: float, rng: random.Random
) -> list[Slot]:
    index = indexSlots(targets)
    limit = max(2, int(maxShare * len(targets)))
    edges = (2, 4, 10, 30, limit + 1)
    bins = [
        sorted(slot for slot, members in index.items() if low <= len(members) < high)
        for low, high in pairwise(edges)
    ]
    for members in bins:
        rng.shuffle(members)
    goal, ceiling = fraction * len(targets), 1.25 * fraction * len(targets)
    chosen: list[Slot] = []
    covered: set[str] = set()
    while len(covered) < goal and any(bins):
        for members in bins:
            if not members or len(covered) >= goal:
                continue
            slot = members.pop()
            merged = covered | set(index[slot])
            if len(merged) <= ceiling:
                chosen.append(slot)
                covered = merged
    return sorted(chosen)


def splitTargets(
    targets: Targets, families: list[Slot], rng: random.Random
) -> dict[str, list[str]]:
    familySet = set(families)
    splits: dict[str, list[str]] = {"train": [], "validation": [], "test_target": [], "family": []}
    byLayout: dict[str, list[str]] = defaultdict(list)
    for target in sorted(targets):
        if familySet.intersection(targets[target]):
            splits["family"].append(target)
        else:
            byLayout[targets[target][0][1]].append(target)
    for layout in sorted(byLayout):
        members = byLayout[layout]
        rng.shuffle(members)
        a, b = round(0.7 * len(members)), round(0.8 * len(members))
        splits["train"] += members[:a]
        splits["validation"] += members[a:b]
        splits["test_target"] += members[b:]
    return {name: sorted(members) for name, members in splits.items()}


def signature(row: Json) -> tuple[tuple[str, str], ...]:
    return tuple(sorted((glyph, direction) for glyph, direction in row["inputs"]))


def makeQuery(
    slice: str, target: str, slots: tuple[Slot, ...], kind: str, sibling: str | None = None
) -> Json:
    return {
        "slice": slice,
        "target": target,
        "kind": kind,
        "sibling": sibling,
        "inputs": [list(slot) for slot in slots],
    }


def proxySlots(slots: tuple[Slot, Slot], position: int, sibling: str) -> tuple[Slot, Slot]:
    replaced = list(slots)
    replaced[position] = (sibling, slots[position][1])
    return replaced[0], replaced[1]


def clueComponents(glyph: str, direction: str, sibling: str | None, targets: Targets) -> set[str]:
    if glyph != sibling:
        return {glyph}
    return {glyph} | {component for component, d in targets[glyph] if d == direction}


def consistentCandidates(row: Json, targets: Targets, index: dict[Slot, list[str]]) -> set[str]:
    matches: set[str] | None = None
    for glyph, direction in row["inputs"]:
        components = clueComponents(glyph, direction, row.get("sibling"), targets)
        found = {t for c in components for t in index.get((c, direction), [])}
        matches = found if matches is None else matches & found
    return matches or set()


def targetsFromBenchmark(benchmark: Json) -> Targets:
    return {
        target: (tuple(info["slots"][0]), tuple(info["slots"][1]))
        for target, info in benchmark["targets"].items()
    }


def summarizeAmbiguity(benchmark: Json) -> Json:
    return {
        name: {
            "mean_consistent_candidates": float(
                np.mean([row["consistent_candidates"] for row in rows])
            ),
            "share_exactly_one": float(
                np.mean([row["consistent_candidates"] == 1 for row in rows])
            ),
        }
        for name, rows in queriesBySlice(benchmark).items()
        if name != "train"
    }


def buildBenchmark(
    targets: Targets,
    splitSeed: int,
    familyFraction: float = 0.12,
    maxFamilyShare: float = 0.03,
    siblingCap: int = 2,
    edgeFraction: float = 0.2,
) -> Json:
    families = chooseFamilies(
        targets, familyFraction, maxFamilyShare, random.Random(f"{splitSeed}:families")
    )
    splits = splitTargets(targets, families, random.Random(f"{splitSeed}:splits"))
    index = indexSlots(targets)
    siblingRng = random.Random(f"{splitSeed}:siblings")
    train = set(splits["train"])
    queries: list[Json] = []
    edges: list[tuple[str, int, str]] = []
    for target in splits["train"]:
        slots = targets[target]
        queries.append(makeQuery("train", target, slots, "canonical"))
        queries += [makeQuery("train", target, (slot,), "single") for slot in slots]
        for position, slot in enumerate(slots):
            for sibling in chooseSiblings(target, slot, index, train, siblingCap, siblingRng):
                edges.append((target, position, sibling))
    heldout = set(
        random.Random(f"{splitSeed}:edges").sample(
            range(len(edges)), round(edgeFraction * len(edges))
        )
    )
    for number, (target, position, sibling) in enumerate(edges):
        name = "seen_target_new_edge" if number in heldout else "train"
        queries.append(
            makeQuery(
                name, target, proxySlots(targets[target], position, sibling), "proxy", sibling
            )
        )
    training = [row for row in queries if row["slice"] == "train"]
    trainPairs = {(row["target"], row["sibling"]) for row in training if row["sibling"]}
    trainSignatures = {signature(row) for row in training}
    trainInputs = {glyph for row in training for glyph, _ in row["inputs"]}
    trainSlots = {slot for target in train for slot in targets[target]}
    excluded: Counter[str] = Counter()
    nonFamily = set(targets) - set(splits["family"])
    plans = (
        ("validation", "validation", "validation", nonFamily),
        ("test_target", "new_target_canonical", "new_target_proxy", nonFamily),
        ("family", "new_family_canonical", "new_family_proxy", set(targets)),
    )
    for split, canonicalSlice, proxySlice, pool in plans:
        for target in splits[split]:
            slots = targets[target]
            if target in trainInputs:
                excluded[f"{split}_target_is_training_input_glyph"] += 1
                continue
            if split != "family" and not set(slots) <= trainSlots:
                excluded[f"{split}_component_unseen_in_training"] += 1
                continue
            queries.append(makeQuery(canonicalSlice, target, slots, "canonical"))
            for position, slot in enumerate(slots):
                for sibling in chooseSiblings(target, slot, index, pool, siblingCap, siblingRng):
                    queries.append(
                        makeQuery(
                            proxySlice,
                            target,
                            proxySlots(slots, position, sibling),
                            "proxy",
                            sibling,
                        )
                    )
    kept = []
    for row in queries:
        if row["slice"] != "train" and signature(row) in trainSignatures:
            excluded[f"{row['slice']}_signature_equals_training_query"] += 1
            continue
        if row["slice"] == "seen_target_new_edge" and (row["target"], row["sibling"]) in trainPairs:
            excluded["seen_target_new_edge_sibling_target_pair_in_training"] += 1
            continue
        if row["slice"] != "train":
            row["consistent_candidates"] = len(consistentCandidates(row, targets, index))
        kept.append(row)
    kept += [
        {**row, "slice": "new_target_proxy_font", "font": FONTS[2]}
        for row in kept
        if row["slice"] == "new_target_proxy"
    ]
    counters: Counter[str] = Counter()
    for row in kept:
        row["id"] = f"{row['slice']}-{counters[row['slice']]:05d}"
        counters[row["slice"]] += 1
    familyCounts = {slot: len(index[slot]) for slot in families}
    familySet = set(families)
    familyGlyphs = {glyph for glyph, _ in families}
    exposed = familyGlyphs & (trainInputs | train)
    familyExposure = {
        "family_glyphs_in_training_inputs_any_direction": sorted(familyGlyphs & trainInputs),
        "family_glyphs_that_are_training_targets": sorted(familyGlyphs & train),
        "strict_families": [list(slot) for slot in families if slot[0] not in exposed],
    }
    for row in kept:
        if row["slice"].startswith("new_family"):
            held = [slot for slot in targets[row["target"]] if slot in familySet]
            row["strict_family"] = all(glyph not in exposed for glyph, _ in held)
    split = {target: name for name, members in splits.items() for target in members}
    return {
        "version": 1,
        "split_seed": splitSeed,
        "config": {
            "family_fraction_goal": familyFraction,
            "max_family_component_share": maxFamilyShare,
            "sibling_cap_per_target_slot": siblingCap,
            "heldout_edge_fraction": edgeFraction,
            "train_validation_test_fractions": [0.7, 0.1, 0.2],
        },
        "candidates": sorted(targets),
        "targets": {
            target: {"slots": [list(slot) for slot in slots], "split": split[target]}
            for target, slots in sorted(targets.items())
        },
        "families": [
            [glyph, direction, familyCounts[(glyph, direction)]] for glyph, direction in families
        ],
        "splits": splits,
        "excluded": dict(sorted(excluded.items())),
        "family_exposure": familyExposure,
        "query_counts": dict(sorted(counters.items())),
        "queries": kept,
    }


def queriesBySlice(benchmark: Json) -> dict[str, list[Json]]:
    grouped: dict[str, list[Json]] = defaultdict(list)
    for row in benchmark["queries"]:
        grouped[row["slice"]].append(row)
    return dict(grouped)


def pairedBootstrap(differences: np.ndarray, resamples: int = 10000, seed: int = 812) -> Json:
    rng = np.random.default_rng(seed)
    draws = np.concatenate(
        [
            differences[rng.integers(0, len(differences), (size, len(differences)))].mean(1)
            for size in [1000] * (resamples // 1000) + [resamples % 1000]
            if size
        ]
    )
    low, high = np.quantile(draws, [0.025, 0.975])
    return {
        "targets": len(differences),
        "difference": float(differences.mean()),
        "low": float(low),
        "high": float(high),
    }


def summarizeQueryRanks(ranks: list[int]) -> Json:
    values = np.asarray(ranks)
    return {
        "n": len(ranks),
        "hit1": float(np.mean(values <= 1)),
        "hit5": float(np.mean(values <= 5)),
        "hit10": float(np.mean(values <= 10)),
        "mrr": float(np.mean(1 / values)),
        "median_rank": float(np.median(values)),
    }


def targetMeans(runs: list[Json], slice: str, metric: str) -> dict[str, float]:
    values: dict[str, list[float]] = defaultdict(list)
    for run in runs:
        for row in run["queries"][slice]:
            values[row["target"]].append(
                float(row["rank"] == 1) if metric == "hit1" else 1 / row["rank"]
            )
    return {target: float(np.mean(scores)) for target, scores in values.items()}


def computeEffects(runs: list[Json]) -> Json:
    effects: Json = {}
    byVariant = {variant: [r for r in runs if r["variant"] == variant] for variant in VARIANTS}
    for left, right in CONTRASTS:
        for slice in REPORTED:
            for metric in ("mrr", "hit1"):
                a = targetMeans(byVariant[left], slice, metric)
                b = targetMeans(byVariant[right], slice, metric)
                keys = sorted(a.keys() & b.keys())
                differences = np.array([a[key] - b[key] for key in keys])
                effects[f"{left}_minus_{right}:{slice}:{metric}"] = pairedBootstrap(differences)
    return effects


def summarizeRuns(runs: list[Json]) -> list[Json]:
    rows = []
    for variant in VARIANTS:
        selected = [run for run in runs if run["variant"] == variant]
        for slice in ("validation", *REPORTED, *CONTROLS):
            for metric in ("n", "hit1", "hit5", "hit10", "mrr", "median_rank"):
                values = [run["summary"][slice][metric] for run in selected]
                rows.append(
                    {
                        "variant": variant,
                        "slice": slice,
                        "metric": metric,
                        "mean": float(np.mean(values)),
                        "min": float(np.min(values)),
                        "max": float(np.max(values)),
                        "seeds": len(values),
                    }
                )
    return rows


def encodePairs(rows: list[Json], glyphIndex: dict[str, int]) -> "Tensor":
    import torch

    from experiments.proxy_lab import DIRECTIONS

    directions = {direction: i for i, direction in enumerate(DIRECTIONS)}
    pairs = torch.zeros((len(rows), max(len(row["inputs"]) for row in rows), 2), dtype=torch.long)
    pairs[:, :, 0] = -1
    for i, row in enumerate(rows):
        for j, (glyph, direction) in enumerate(row["inputs"]):
            pairs[i, j, 0] = glyphIndex[glyph]
            pairs[i, j, 1] = directions[direction]
    return pairs


def buildMasks(rows: list[Json], candidates: list[str]) -> tuple["Tensor", "Tensor"]:
    import torch

    column = {candidate: i for i, candidate in enumerate(candidates)}
    targetsBySignature: dict[tuple[tuple[str, str], ...], set[int]] = defaultdict(set)
    for row in rows:
        targetsBySignature[signature(row)].add(column[row["target"]])
    positives = torch.zeros((len(rows), len(candidates)), dtype=torch.bool)
    for i, row in enumerate(rows):
        positives[i, sorted(targetsBySignature[signature(row)])] = True
    return positives, ~positives


def renderAll(glyphs: list[str], fontPaths: list[Path]) -> list["Tensor"]:
    import torch

    from experiments.proxy_lab import renderGlyphs

    key = hashlib.sha256(
        json.dumps([glyphs, [sha256(path) for path in fontPaths]]).encode()
    ).hexdigest()
    cache = CACHE / f"renders-{key[:16]}.pt"
    if cache.exists():
        return list(torch.load(cache, weights_only=True))
    images = [renderGlyphs(glyphs, path) for path in fontPaths]
    cache.parent.mkdir(parents=True, exist_ok=True)
    torch.save(images, cache)
    return images


def scoreRows(
    model: "Retriever",
    images: "Tensor",
    glyphIndex: dict[str, int],
    candidates: list[str],
    rows: list[Json],
    chunk: int = 1024,
    shuffleSeed: int | None = None,
) -> list[Json]:
    import torch

    from experiments.proxy_lab import rankTargets

    model.eval()
    column = {candidate: i for i, candidate in enumerate(candidates)}
    with torch.no_grad():
        features = model.encodeGlyph(images)
        vectors = model.encodeCandidate(
            features[[glyphIndex[c] for c in candidates]], torch.arange(len(candidates))
        )
        queryFeatures = features
        if shuffleSeed is not None:
            generator = torch.Generator().manual_seed(shuffleSeed)
            queryFeatures = features[torch.randperm(len(features), generator=generator)]
        results = []
        for start in range(0, len(rows), chunk):
            part = rows[start : start + chunk]
            scores = model.encodeQuery(queryFeatures, encodePairs(part, glyphIndex)) @ vectors.T
            ranks = rankTargets(scores, [column[row["target"]] for row in part])
            top = torch.argsort(scores, dim=1, descending=True, stable=True)[:, :10]
            results += [
                {
                    "id": row["id"],
                    "target": row["target"],
                    "rank": int(ranks[i]),
                    "top10": "".join(candidates[j] for j in top[i]),
                }
                for i, row in enumerate(part)
            ]
    return results


def selectMixedNegatives(
    scores: "Tensor", allowed: "Tensor", count: int, hardCount: int, generator: "torch.Generator"
) -> "Tensor":
    import torch

    if int(allowed.sum(1).min()) < count:
        raise ValueError("not enough distinct negatives")
    chosen = scores.detach().masked_fill(~allowed, -torch.inf).topk(hardCount, dim=1).indices
    remaining = allowed.clone().scatter(1, chosen, False)
    randomScores = torch.rand(scores.shape, generator=generator).masked_fill(~remaining, -1)
    randomIds = randomScores.topk(count - hardCount, dim=1).indices
    return torch.cat((chosen, randomIds), dim=1)


def trainRun(
    benchmark: Json,
    images: list["Tensor"],
    glyphIndex: dict[str, int],
    variant: str,
    seed: int,
    config: Json,
    logEpoch: Callable[[int, float | None, float], None],
) -> tuple["Retriever", Json]:
    import torch

    from experiments.proxy_lab import Retriever

    torch.manual_seed(seed)
    negativeGenerator = torch.Generator().manual_seed(seed + 1000)
    orderGenerator = torch.Generator().manual_seed(seed + 2000)
    candidates = benchmark["candidates"]
    candidateIndex = {candidate: i for i, candidate in enumerate(candidates)}
    grouped = queriesBySlice(benchmark)
    rows, validation = grouped["train"], grouped["validation"]
    trainCandidates = benchmark["splits"]["train"]
    local = sorted(set(trainCandidates) | {g for row in rows for g, _ in row["inputs"]})
    localIndex = {glyph: i for i, glyph in enumerate(local)}
    globalIds = torch.tensor([glyphIndex[glyph] for glyph in local])
    trainImages = [images[0][globalIds], images[1][globalIds]]
    pairs = encodePairs(rows, localIndex)
    candidateLocal = torch.tensor([localIndex[c] for c in trainCandidates])
    candidateIds = torch.tensor([candidateIndex[c] for c in trainCandidates])
    positives, allowed = buildMasks(rows, trainCandidates)
    model = Retriever(len(candidates), variant)
    optimizer = torch.optim.Adam(model.parameters(), lr=config["learning_rate"])
    history: list[Json] = []
    best: tuple[float, int, Json] = (-1.0, 0, {})
    trainSeconds, examples = 0.0, 0
    for epoch in range(config["epochs"] + 1):
        lossValue = None
        if epoch:
            model.train()
            started = time.perf_counter()
            order = torch.randperm(len(rows), generator=orderGenerator)
            mining = variant == "hard" and epoch > config["hard_warmup_epochs"]
            hardCount = round(config["negatives"] * config["hard_fraction"]) if mining else 0
            losses = []
            for start in range(0, len(rows), config["batch_size"]):
                batch = order[start : start + config["batch_size"]]
                features = model.encodeGlyph(trainImages[(epoch - 1) % 2])
                queries = model.encodeQuery(features, pairs[batch])
                vectors = model.encodeCandidate(features[candidateLocal], candidateIds)
                logits = queries @ vectors.T / config["temperature"]
                negatives = selectMixedNegatives(
                    logits, allowed[batch], config["negatives"], hardCount, negativeGenerator
                )
                positive = logits.masked_fill(~positives[batch], -torch.inf).logsumexp(1)
                negative = logits.gather(1, negatives).logsumexp(1)
                loss = (torch.logaddexp(positive, negative) - positive).mean()
                optimizer.zero_grad()
                loss.backward()
                optimizer.step()
                losses.append(float(loss.detach()) * len(batch))
            trainSeconds += time.perf_counter() - started
            examples += len(rows)
            lossValue = sum(losses) / len(rows)
        ranks = [
            row["rank"] for row in scoreRows(model, images[0], glyphIndex, candidates, validation)
        ]
        metrics = summarizeQueryRanks(ranks)
        history.append({"epoch": epoch, "loss": lossValue, "validation": metrics})
        logEpoch(epoch, lossValue, metrics["mrr"])
        # target_id never trains validation-target IDs, so its validation MRR cannot pick epochs
        if metrics["mrr"] > best[0] or variant == "target_id":
            best = (metrics["mrr"], epoch, copy.deepcopy(model.state_dict()))
    model.load_state_dict(best[2])
    return model, {
        "history": history,
        "selected_epoch": best[1],
        "validation_mrr": best[0],
        "train_seconds": trainSeconds,
        "train_examples": examples,
        "train_examples_per_second": examples / trainSeconds if trainSeconds else 0.0,
        "train_queries": len(rows),
        "train_candidates": len(trainCandidates),
        "train_glyphs": len(local),
    }


def evaluateSlices(
    model: "Retriever", benchmark: Json, images: list["Tensor"], glyphIndex: dict[str, int]
) -> dict[str, list[Json]]:
    grouped = queriesBySlice(benchmark)
    candidates = benchmark["candidates"]
    results = {
        name: scoreRows(
            model,
            images[2] if name.endswith("_font") else images[0],
            glyphIndex,
            candidates,
            grouped[name],
        )
        for name in ("validation", *SLICES)
    }
    results["new_target_proxy_shuffled"] = scoreRows(
        model, images[0], glyphIndex, candidates, grouped["new_target_proxy"], shuffleSeed=701
    )
    for name in STRICT:
        base = name.removesuffix("_strict")
        strict = {row["id"] for row in grouped[base] if row["strict_family"]}
        results[name] = [row for row in results[base] if row["id"] in strict]
    return results


def prepare(fontDirectory: Path, poolCap: int, splitSeed: int) -> tuple[Json, list[str]]:
    fontPaths = [fontDirectory / name for name in FONTS]
    parsed = parseEligible(loadDictionary(SOURCE))
    glyphs = set(parsed) | {slot[0] for slots in parsed.values() for slot in slots}
    renderable = findRenderable(glyphs, fontPaths)
    eligible = restrictRenderable(parsed, renderable)
    pool = capPool(eligible, poolCap, splitSeed)
    benchmark = buildBenchmark(pool, splitSeed)
    benchmark["sources"] = {
        "dictionary": {"path": SOURCE.relative_to(REPO).as_posix(), "sha256": sha256(SOURCE)},
        "fonts": [{"name": path.name, "sha256": sha256(path)} for path in fontPaths],
    }
    benchmark["pool"] = {
        "structural_two_part": len(parsed),
        "eligible_renderable": len(eligible),
        "eligible_layouts": dict(Counter(slots[0][1] for slots in eligible.values())),
        "cap": poolCap,
        "candidates": len(pool),
        "candidate_layouts": dict(Counter(slots[0][1] for slots in pool.values())),
    }
    used = set(benchmark["candidates"]) | {
        glyph for row in benchmark["queries"] for glyph, _ in row["inputs"]
    }
    return benchmark, sorted(used)


def environment(threads: int) -> Json:
    return {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "threads": threads,
        **{
            name: importlib.metadata.version(name)
            for name in ("torch", "numpy", "pillow", "mlflow")
        },
    }


def epochLogger(variant: str, seed: int) -> Callable[[int, float | None, float], None]:
    import mlflow

    def logEpoch(epoch: int, loss: float | None, mrr: float) -> None:
        metrics = {"validation_mrr": mrr}
        if loss is not None:
            metrics["train_loss"] = loss
        mlflow.log_metrics(metrics, step=epoch)
        print(f"{variant} seed={seed} epoch={epoch} loss={loss} val_mrr={mrr:.4f}", flush=True)

    return logEpoch


def runPhase(args: argparse.Namespace) -> None:
    import mlflow
    import torch

    from experiments.study_tracking import configure_tracking, verify_tracing

    started = time.perf_counter()
    torch.set_num_threads(args.threads)
    torch.use_deterministic_algorithms(True)
    benchmark, glyphs = prepare(args.font_directory, args.pool_cap, args.split_seed)
    writeJson(OUTPUT / "benchmark.json", benchmark)
    fontPaths = [args.font_directory / name for name in FONTS]
    images = renderAll(glyphs, fontPaths)
    glyphIndex = {glyph: i for i, glyph in enumerate(glyphs)}
    prepareSeconds = time.perf_counter() - started
    print(
        f"prepared {len(benchmark['candidates'])} candidates in {prepareSeconds:.1f}s", flush=True
    )
    print(json.dumps(benchmark["query_counts"]), json.dumps(benchmark["excluded"]), flush=True)
    if args.phase == "benchmark":
        return
    config = {
        "epochs": args.epochs,
        "batch_size": args.batch_size,
        "learning_rate": args.learning_rate,
        "negatives": args.negatives,
        "temperature": 0.1,
        "hard_fraction": args.hard_fraction,
        "hard_warmup_epochs": args.hard_warmup_epochs,
        "checkpoint": CHECKPOINT_RULE,
    }
    (REPO / "artifacts/mlflow").mkdir(parents=True, exist_ok=True)
    configure_tracking(args.tracking_uri, EXPERIMENT, REPO / "artifacts/mlflow/runs")
    tuningPath = args.tuning_log
    tuning = readJson(tuningPath) if tuningPath.exists() else []
    plan = (
        [(v, 7) for v in args.variants]
        if args.phase == "tune"
        else [(v, s) for v in args.variants for s in SEEDS]
    )
    runs: list[Json] = []
    sweepStarted = time.perf_counter()
    with mlflow.start_run(run_name=f"scaled-{args.phase}") as parent:
        mlflow.set_tag("trace_preflight", verify_tracing())
        mlflow.log_params(
            {**config, "phase": args.phase, "candidates": len(benchmark["candidates"])}
        )
        for variant, seed in plan:
            with mlflow.start_run(run_name=f"{args.phase}-{variant}-{seed}", nested=True) as child:
                mlflow.log_params(
                    {**config, "variant": variant, "seed": seed, "parent": parent.info.run_id}
                )
                runStarted = time.perf_counter()
                model, stats = trainRun(
                    benchmark, images, glyphIndex, variant, seed, config, epochLogger(variant, seed)
                )
                mlflow.log_metrics(
                    {
                        "selected_epoch": stats["selected_epoch"],
                        "best_validation_mrr": stats["validation_mrr"],
                        "train_seconds": stats["train_seconds"],
                        "train_examples_per_second": stats["train_examples_per_second"],
                    }
                )
                if args.phase == "tune":
                    tuning.append(
                        {
                            "config": config,
                            "variant": variant,
                            "seed": seed,
                            "validation_mrr": stats["validation_mrr"],
                            "selected_epoch": stats["selected_epoch"],
                            "validation_mrr_by_epoch": [
                                h["validation"]["mrr"] for h in stats["history"]
                            ],
                            "seconds": time.perf_counter() - runStarted,
                            "mlflow_run_id": child.info.run_id,
                        }
                    )
                    writeJson(tuningPath, tuning)
                    continue
                queries = evaluateSlices(model, benchmark, images, glyphIndex)
                summary = {
                    name: summarizeQueryRanks([r["rank"] for r in rows])
                    for name, rows in queries.items()
                }
                wall = time.perf_counter() - runStarted
                mlflow.log_metrics(
                    {
                        f"{name}_{k}": v
                        for name, values in summary.items()
                        for k, v in values.items()
                    }
                )
                mlflow.log_metric("wall_seconds", wall)
                run = {
                    "variant": variant,
                    "seed": seed,
                    "config": config,
                    "mlflow_run_id": child.info.run_id,
                    "wall_seconds": wall,
                    "code_sha256": sha256(Path(__file__)),
                    **stats,
                    "summary": summary,
                    "queries": queries,
                }
                writeJson(OUTPUT / "runs" / f"{variant}-{seed}.json", run)
                torch.save(model.state_dict(), CACHE / f"{variant}-{seed}.pt")
                runs.append(run)
        sweepSeconds = time.perf_counter() - sweepStarted
        mlflow.log_metric("phase_seconds", sweepSeconds)
        if args.phase == "sweep" and tuple(args.variants) == VARIANTS:
            analyze(runs, benchmark, config, tuning, args.threads, sweepSeconds, prepareSeconds)
            for name in ("manifest.json", "summary.csv", "effects.json", "comparison.png"):
                mlflow.log_artifact(str(OUTPUT / name))
        mlflow.flush_trace_async_logging()


def analyze(
    runs: list[Json],
    benchmark: Json,
    config: Json,
    tuning: list[Json],
    threads: int,
    sweepSeconds: float,
    prepareSeconds: float,
    history: list[Json] | None = None,
) -> None:
    rows = summarizeRuns(runs)
    with (OUTPUT / "summary.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    writeJson(OUTPUT / "effects.json", computeEffects(runs))
    plotComparison(runs, len(benchmark["candidates"]))
    targetCounts = {
        name: len({row["target"] for row in rows})
        for name, rows in queriesBySlice(benchmark).items()
    }
    writeJson(
        OUTPUT / "manifest.json",
        {
            "status": "complete",
            "finished_utc": datetime.now(UTC).isoformat(),
            "config": config,
            "variants": list(VARIANTS),
            "seeds": list(SEEDS),
            "tuning_log": [
                {k: v for k, v in entry.items() if k != "validation_mrr_by_epoch"}
                for entry in tuning
            ],
            "checkpoint_rule": CHECKPOINT_RULE,
            "history": history or [],
            "tuning_rule": (
                "visual tuned on seed 7 validation MRR; hard got up to 3 extra seed-7 "
                "validation-only configs after collapsing; no_direction and target_id untuned"
            ),
            "environment": environment(threads),
            "pool": benchmark["pool"],
            "split_sizes": {name: len(members) for name, members in benchmark["splits"].items()},
            "families": len(benchmark["families"]),
            "query_counts": benchmark["query_counts"],
            "target_counts": targetCounts,
            "excluded": benchmark["excluded"],
            "ambiguity": summarizeAmbiguity(benchmark),
            "chance_hit1": 1 / len(benchmark["candidates"]),
            "sources": benchmark["sources"],
            "prepare_seconds": prepareSeconds,
            "sweep_seconds": sweepSeconds,
            "runs": [
                {
                    "variant": run["variant"],
                    "seed": run["seed"],
                    "selected_epoch": run["selected_epoch"],
                    "validation_mrr": run["validation_mrr"],
                    "wall_seconds": run["wall_seconds"],
                    "train_examples_per_second": run["train_examples_per_second"],
                    "mlflow_run_id": run["mlflow_run_id"],
                    "code_sha256": run.get("code_sha256"),
                }
                for run in runs
            ],
            "code_sha256": {
                path: sha256(REPO / path)
                for path in (
                    "experiments/scaled_benchmark.py",
                    "experiments/proxy_lab.py",
                    "experiments/study_tracking.py",
                )
            },
        },
    )


def plotComparison(runs: list[Json], candidateCount: int) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter

    labels = [
        "Seen target\nnew proxy edge",
        "New target\ncanonical",
        "New target\nproxy",
        "New family\ncanonical",
        "New family\nproxy",
        "New target proxy\nheld-out font",
        "New family canonical\nglyph never trained",
        "New family proxy\nglyph never trained",
    ]
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
    figure, ax = plt.subplots(figsize=(14, 4.8), layout="constrained")
    for offset, (variant, color) in enumerate(COLORS.items()):
        values = np.array(
            [
                [run["summary"][name]["hit1"] for name in REPORTED]
                for run in runs
                if run["variant"] == variant
            ]
        )
        means = values.mean(0)
        ax.bar(
            np.arange(len(REPORTED)) + (offset - 1.5) * 0.2,
            means,
            width=0.19,
            color=color,
            label=variant,
            yerr=np.maximum(0, np.stack([means - values.min(0), values.max(0) - means])),
            error_kw={"linewidth": 0.8, "capsize": 2},
        )
    counts = [runs[0]["summary"][name]["n"] for name in REPORTED]
    top = max(run["summary"][name]["hit1"] for run in runs for name in REPORTED)
    ax.set(
        xticks=np.arange(len(REPORTED)),
        xticklabels=[f"{label}\nn={n}" for label, n in zip(labels, counts, strict=True)],
        ylabel="Hit@1 (queries)",
        ylim=(0, min(1.0, top + 0.12)),
    )
    ax.yaxis.set_major_formatter(PercentFormatter(1))
    ax.legend(ncols=4, loc="upper right", frameon=False)
    ax.set_title(
        f"Hit@1 over {candidateCount} candidates; bars = mean of 3 seeds, whiskers = seed range; "
        f"chance {1 / candidateCount:.3%}",
        fontsize=10,
    )
    figure.savefig(OUTPUT / "comparison.png", dpi=160)
    plt.close(figure)


def reanalyze(threads: int) -> None:
    benchmark = readJson(OUTPUT / "benchmark.json")
    manifest = readJson(OUTPUT / "manifest.json")
    runs = [
        readJson(OUTPUT / "runs" / f"{variant}-{seed}.json")
        for variant in VARIANTS
        for seed in SEEDS
    ]
    analyze(
        runs,
        benchmark,
        manifest["config"],
        manifest["tuning_log"],
        threads,
        manifest["sweep_seconds"],
        manifest["prepare_seconds"],
        [
            *manifest.get("history", []),
            {
                "finished_utc": manifest["finished_utc"],
                "code_sha256": manifest["code_sha256"],
                "runs": manifest["runs"],
            },
        ],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--phase", choices=("benchmark", "tune", "sweep", "analyze"), required=True)
    parser.add_argument("--font-directory", type=Path, default=Path("C:/Windows/Fonts"))
    parser.add_argument("--pool-cap", type=int, default=4000)
    parser.add_argument("--split-seed", type=int, default=2026)
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--batch-size", type=int, default=1024)
    parser.add_argument("--learning-rate", type=float, default=0.003)
    parser.add_argument("--negatives", type=int, default=12)
    parser.add_argument("--threads", type=int, default=6)
    parser.add_argument("--variants", nargs="+", choices=VARIANTS, default=list(VARIANTS))
    parser.add_argument("--hard-fraction", type=float, default=0.5)
    parser.add_argument("--hard-warmup-epochs", type=int, default=0)
    parser.add_argument(
        "--tracking-uri", default=f"sqlite:///{(REPO / 'artifacts/mlflow/study.db').as_posix()}"
    )
    parser.add_argument("--tuning-log", type=Path, default=CACHE / "tuning.json")
    arguments = parser.parse_args()
    if arguments.phase == "analyze":
        reanalyze(arguments.threads)
    else:
        runPhase(arguments)
