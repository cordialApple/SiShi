import argparse
import csv
import importlib.metadata
import math
import time
from collections import Counter, defaultdict
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any
from unittest.mock import patch

import numpy as np

from experiments.scaled_benchmark import (
    CHECKPOINT_RULE,
    FONTS,
    REPORTED,
    SEEDS,
    SLICES,
    STRICT,
    Json,
    encodePairs,
    environment,
    epochLogger,
    evaluateSlices,
    pairedBootstrap,
    queriesBySlice,
    readJson,
    renderAll,
    scoreRows,
    sha256,
    summarizeQueryRanks,
    targetMeans,
    trainRun,
    writeJson,
)

if TYPE_CHECKING:
    from torch import Tensor

    from experiments.proxy_lab import Retriever

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent
BENCHMARK = ROOT / "results_scaled/benchmark.json"
PUBLISHED_RUNS = ROOT / "results_scaled/runs"
PUBLISHED_CHECKPOINTS = REPO / "artifacts/scaled-benchmark"
MODEL_DIR = REPO / "data/models/bert-base-chinese/8f23c25b06e129b6c986331a13d8d025a92cf0ea"
OUTPUT = ROOT / "results_scaled_bert"
CACHE = REPO / "artifacts/scaled-bert"
EXPERIMENT = "sishi-scaled-bert-v1"
BERT_WIDTH = 768
TRAINED = ("cnn_pixels_covered", "bert_frozen", "bert_shuffled", "bert_random")
FIXED = ("bert_slot_raw", "pixel_compose")
VARIANTS = ("cnn_pixels", *TRAINED, *FIXED)
FULL_POOL = "pixel_compose_full_pool"
PROVIDER_SEEDS = {"bert_shuffled": 5011, "bert_random": 5012}
CNN_CONFIG: Json = {
    "epochs": 27,
    "batch_size": 1024,
    "learning_rate": 0.01,
    "negatives": 256,
    "temperature": 0.1,
    "hard_fraction": 0.0,
    "hard_warmup_epochs": 0,
}
TUNING_GRID = (
    {"learning_rate": 0.01, "negatives": 256, "epochs": 27},
    {"learning_rate": 0.01, "negatives": 256, "epochs": 60},
    {"learning_rate": 0.003, "negatives": 256, "epochs": 60},
    {"learning_rate": 0.03, "negatives": 256, "epochs": 60},
    {"learning_rate": 0.01, "negatives": 512, "epochs": 60},
    {"learning_rate": 0.01, "negatives": 128, "epochs": 60},
)
CONTRASTS = (
    ("cnn_pixels_covered", "bert_frozen"),
    ("bert_frozen", "bert_random"),
    ("bert_frozen", "bert_shuffled"),
    ("cnn_pixels_covered", "pixel_compose"),
)
PLOTTED = {
    "cnn_pixels_covered": "#0072B2",
    "bert_frozen": "#E69F00",
    "bert_random": "#999999",
    "pixel_compose": "#009E73",
    "bert_slot_raw": "#CC79A7",
}
CODE_FILES = (
    "experiments/scaled_bert.py",
    "experiments/scaled_benchmark.py",
    "experiments/proxy_lab.py",
    "experiments/embedding_study.py",
    "experiments/hanzi_eda.py",
    "experiments/study_tracking.py",
)
MANIFEST_RUN_KEYS = (
    "variant",
    "seed",
    "pool",
    "selected_epoch",
    "validation_mrr",
    "wall_seconds",
    "train_seconds",
    "train_examples_per_second",
    "mlflow_run_id",
    "full_pool_validation_mrr_reproduced",
    "full_pool_validation_mrr_published",
)
Scorer = Callable[[list[Json]], "Tensor"]


def readVocabulary(modelDir: Path) -> dict[str, int]:
    lines = (modelDir / "vocab.txt").read_text(encoding="utf-8").splitlines()
    return {token: i for i, token in enumerate(lines) if len(token) == 1}


def isCovered(row: Json, vocabulary: set[str] | dict[str, int]) -> bool:
    return row["target"] in vocabulary and all(glyph in vocabulary for glyph, _ in row["inputs"])


def restrictCoverage(benchmark: Json, vocabulary: set[str] | dict[str, int]) -> Json:
    pool = [candidate for candidate in benchmark["candidates"] if candidate in vocabulary]
    keep = set(pool)
    queries = [row for row in benchmark["queries"] if isCovered(row, vocabulary)]
    return {
        **benchmark,
        "candidates": pool,
        "targets": {t: info for t, info in benchmark["targets"].items() if t in keep},
        "splits": {
            name: [t for t in members if t in keep] for name, members in benchmark["splits"].items()
        },
        "queries": queries,
        "query_counts": dict(sorted(Counter(row["slice"] for row in queries).items())),
    }


def countRows(rows: list[Json]) -> Json:
    return {"queries": len(rows), "targets": len({row["target"] for row in rows})}


def sliceCounts(benchmark: Json) -> Json:
    grouped = queriesBySlice(benchmark)
    counts = {name: countRows(rows) for name, rows in grouped.items()}
    for name in STRICT:
        base = grouped.get(name.removesuffix("_strict"), [])
        counts[name] = countRows([row for row in base if row["strict_family"]])
    return counts


def summarizeCoverage(benchmark: Json, covered: Json, vocabulary: dict[str, int]) -> Json:
    before, after = sliceCounts(benchmark), sliceCounts(covered)
    reasons: dict[str, Counter[str]] = defaultdict(Counter)
    droppedClues: Counter[str] = Counter()
    for row in benchmark["queries"]:
        targetMissing = row["target"] not in vocabulary
        clueMissing = [glyph for glyph, _ in row["inputs"] if glyph not in vocabulary]
        if not (targetMissing or clueMissing):
            continue
        if targetMissing and clueMissing:
            key = "target_and_clue"
        elif targetMissing:
            key = "target_only"
        else:
            key = "clue_only"
        reasons[row["slice"]][key] += 1
        if row["slice"] != "train":
            droppedClues.update(set(clueMissing))
    componentUse: Counter[str] = Counter(
        glyph for info in benchmark["targets"].values() for glyph, _ in info["slots"]
    )
    lost = [
        {
            "glyph": glyph,
            "candidates_containing": count,
            "evaluation_queries_dropped_as_clue": droppedClues[glyph],
        }
        for glyph, count in componentUse.most_common()
        if glyph not in vocabulary
    ]
    pool = covered["candidates"]
    return {
        "rule": (
            "covered pool = benchmark candidates whose own character is a single-character BERT "
            "token; covered query = target in covered pool and every clue glyph has a token"
        ),
        "candidates_before": len(benchmark["candidates"]),
        "candidates_after": len(pool),
        "chance_hit1_covered": 1 / len(pool),
        "split_sizes_before": {k: len(v) for k, v in benchmark["splits"].items()},
        "split_sizes_after": {k: len(v) for k, v in covered["splits"].items()},
        "slices": {
            name: {
                "queries_before": before[name]["queries"],
                "queries_after": after.get(name, {}).get("queries", 0),
                "targets_before": before[name]["targets"],
                "targets_after": after.get(name, {}).get("targets", 0),
                "dropped_by_reason": dict(sorted(reasons[name].items())),
            }
            for name in before
        },
        "components_without_token": len(lost),
        "covered_candidates_with_uncovered_component": sum(
            any(glyph not in vocabulary for glyph, _ in covered["targets"][c]["slots"])
            for c in pool
        ),
        "lost_components_top": lost[:30],
    }


def loadBertTable(modelDir: Path, glyphs: list[str]) -> tuple["Tensor", Json]:
    from safetensors import safe_open

    from experiments.embedding_study import verify_source

    manifest = verify_source(modelDir)
    vocabulary = readVocabulary(modelDir)
    with safe_open(modelDir / "model.safetensors", framework="pt") as checkpoint:
        names = checkpoint.keys()
        key = next(k for k in names if k.endswith("word_embeddings.weight"))
        table = checkpoint.get_tensor(key)[[vocabulary[g] for g in glyphs]].float()
    return table, manifest


def buildProvider(table: "Tensor", kind: str, seed: int) -> "Tensor":
    import torch

    generator = torch.Generator().manual_seed(seed)
    if kind == "shuffled":
        return table[torch.randperm(len(table), generator=generator)]
    if kind == "random":
        noise = torch.randn(table.shape, generator=generator)
        return noise * table.std(0) + table.mean(0)
    raise ValueError(f"unknown provider {kind}")


def placeHalves(images: "Tensor") -> "Tensor":
    from torch.nn import functional as F

    from experiments.proxy_lab import DIRECTIONS

    size = images.shape[-1]
    half = size // 2
    wide = F.interpolate(images, size=(half, size), mode="area")[:, 0]
    tall = F.interpolate(images, size=(size, half), mode="area")[:, 0]
    regions = {
        "top": (wide, slice(0, half), slice(None)),
        "bottom": (wide, slice(half, size), slice(None)),
        "left": (tall, slice(None), slice(0, half)),
        "right": (tall, slice(None), slice(half, size)),
    }
    placed = images.new_zeros((len(DIRECTIONS), len(images), size, size))
    for direction, (image, rows, columns) in regions.items():
        placed[DIRECTIONS.index(direction), :, rows, columns] = image
    return placed


def composeQueries(placed: "Tensor", pairs: "Tensor") -> "Tensor":
    glyphs = pairs[:, :, 0]
    parts = placed[pairs[:, :, 1], glyphs.clamp_min(0)] * (glyphs >= 0)[:, :, None, None]
    return parts.amax(1).flatten(1)


def pixelScorer(images: "Tensor", glyphIndex: dict[str, int], candidates: list[str]) -> Scorer:
    from torch.nn import functional as F

    placed = placeHalves(images)
    vectors = F.normalize(images[[glyphIndex[c] for c in candidates]].flatten(1), dim=-1)

    def score(rows: list[Json]) -> "Tensor":
        composite = composeQueries(placed, encodePairs(rows, glyphIndex))
        return F.normalize(composite, dim=-1) @ vectors.T

    return score


def slotScorer(
    table: "Tensor", glyphIndex: dict[str, int], targets: Json, candidates: list[str]
) -> Scorer:
    import torch

    from experiments.embedding_study import score_queries
    from experiments.proxy_lab import DIRECTIONS

    features = torch.cat((table, table.new_zeros((1, table.shape[1]))))
    slots = torch.full((len(candidates), len(DIRECTIONS)), len(table))
    for i, candidate in enumerate(candidates):
        for glyph, direction in targets[candidate]["slots"]:
            if glyph in glyphIndex:
                slots[i, DIRECTIONS.index(direction)] = glyphIndex[glyph]

    def score(rows: list[Json]) -> "Tensor":
        return score_queries(features, encodePairs(rows, glyphIndex), slots)

    return score


def rankRows(
    score: Scorer, rows: list[Json], candidates: list[str], chunk: int = 1024
) -> list[Json]:
    import torch

    from experiments.proxy_lab import rankTargets

    column = {candidate: i for i, candidate in enumerate(candidates)}
    results = []
    with torch.no_grad():
        for start in range(0, len(rows), chunk):
            part = rows[start : start + chunk]
            scores = score(part)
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


def evaluateFixed(score: Scorer, fontScore: Scorer, benchmark: Json) -> dict[str, list[Json]]:
    grouped = queriesBySlice(benchmark)
    candidates = benchmark["candidates"]
    results = {
        name: rankRows(fontScore if name.endswith("_font") else score, grouped[name], candidates)
        for name in ("validation", *SLICES)
    }
    for name in STRICT:
        base = name.removesuffix("_strict")
        strict = {row["id"] for row in grouped[base] if row["strict_family"]}
        results[name] = [row for row in results[base] if row["id"] in strict]
    return results


def withBertEncoder(model: "Retriever") -> "Retriever":
    from torch import nn

    model.encoder = nn.Sequential(nn.Linear(BERT_WIDTH, 64), nn.ReLU())
    return model


def trainVariant(
    benchmark: Json,
    features: list["Tensor"],
    glyphIndex: dict[str, int],
    bert: bool,
    seed: int,
    config: Json,
    logEpoch: Callable[[int, float | None, float], None],
) -> tuple["Retriever", Json]:
    if not bert:
        return trainRun(benchmark, features, glyphIndex, "visual", seed, config, logEpoch)
    import experiments.proxy_lab as lab

    base = lab.Retriever
    # trainRun builds its model from proxy_lab.Retriever; swapping only the glyph encoder keeps
    # heads, loss, negatives, batching and checkpoint rule byte-for-byte shared
    with patch.object(
        lab, "Retriever", lambda count, variant: withBertEncoder(base(count, variant))
    ):
        return trainRun(benchmark, features, glyphIndex, "visual", seed, config, logEpoch)


def candidateTowerIsolated(model: "Retriever", table: "Tensor", column: int) -> bool:
    import torch

    model.eval()
    with torch.no_grad():
        ids = torch.tensor([0])
        original = model.encodeCandidate(model.encodeGlyph(table)[[column]], ids)
        perturbed = table + torch.randn(table.shape, generator=torch.Generator().manual_seed(9))
        perturbed[column] = table[column]
        changed = model.encodeCandidate(model.encodeGlyph(perturbed)[[column]], ids)
    return bool(torch.equal(original, changed))


def summarize(queries: dict[str, list[Json]]) -> Json:
    return {
        name: summarizeQueryRanks([row["rank"] for row in rows]) for name, rows in queries.items()
    }


def logSummary(summary: Json, wall: float) -> None:
    import mlflow

    mlflow.log_metrics(
        {f"{name}_{k}": v for name, values in summary.items() for k, v in values.items()}
    )
    mlflow.log_metric("wall_seconds", wall)


def summarizeRuns(runs: list[Json]) -> list[Json]:
    rows = []
    for variant in (*VARIANTS, FULL_POOL):
        selected = [run for run in runs if run["variant"] == variant]
        if not selected:
            continue
        for slice in selected[0]["summary"]:
            for metric in ("n", "hit1", "hit5", "hit10", "mrr", "median_rank"):
                values = [run["summary"][slice][metric] for run in selected]
                rows.append(
                    {
                        "variant": variant,
                        "pool": selected[0]["pool"],
                        "slice": slice,
                        "metric": metric,
                        "mean": float(np.mean(values)),
                        "min": float(np.min(values)),
                        "max": float(np.max(values)),
                        "seeds": len(values),
                    }
                )
    return rows


def writeCsv(path: Path, rows: list[Json]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def computeContrasts(runs: list[Json]) -> Json:
    effects: Json = {}
    for left, right in CONTRASTS:
        a, b = ([r for r in runs if r["variant"] == v] for v in (left, right))
        for slice in REPORTED:
            for metric in ("mrr", "hit1"):
                x, y = targetMeans(a, slice, metric), targetMeans(b, slice, metric)
                keys = sorted(x.keys() & y.keys())
                differences = np.array([x[key] - y[key] for key in keys])
                effects[f"{left}_minus_{right}:{slice}:{metric}"] = pairedBootstrap(differences)
    return effects


def plotComparison(runs: list[Json], output: Path, poolSize: int) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch
    from matplotlib.ticker import PercentFormatter

    labels = [
        "Seen target\nnew proxy edge",
        "New target\ncanonical",
        "New target\nproxy",
        "New family\ncanonical",
        "New family\nproxy",
        "New target proxy\nheld-out font",
        "New family canon.\nglyph never trained",
        "New family proxy\nglyph never trained",
    ]
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
    figure, ax = plt.subplots(figsize=(14, 5.4), layout="constrained")
    width = 0.8 / len(PLOTTED)
    handles = []
    for offset, (variant, color) in enumerate(PLOTTED.items()):
        values = np.array(
            [
                [run["summary"][s]["hit1"] for s in REPORTED]
                for run in runs
                if run["variant"] == variant
            ]
        )
        means = values.mean(0)
        oracle = variant == "bert_slot_raw"
        face = "white" if oracle else color
        hatch = "///" if oracle else None
        ax.bar(
            np.arange(len(REPORTED)) + (offset - (len(PLOTTED) - 1) / 2) * width,
            means,
            width=width * 0.95,
            color=face,
            edgecolor=color,
            hatch=hatch,
            linewidth=1.0,
            yerr=np.maximum(0, np.stack([means - values.min(0), values.max(0) - means])),
            error_kw={"linewidth": 0.8, "capsize": 2},
        )
        label = f"{variant} (oracle structure, not a peer)" if oracle else variant
        handles.append(Patch(facecolor=face, edgecolor=color, hatch=hatch, label=label))
    counts = [
        next(r for r in runs if r["variant"] == "cnn_pixels_covered")["summary"][s]["n"]
        for s in REPORTED
    ]
    ax.set(
        xticks=np.arange(len(REPORTED)),
        xticklabels=[f"{label}\nn={n}" for label, n in zip(labels, counts, strict=True)],
        ylabel="Hit@1 (queries)",
        ylim=(0, 1.0),
    )
    ax.yaxis.set_major_formatter(PercentFormatter(1))
    ax.legend(
        handles=handles, ncols=3, loc="upper center", bbox_to_anchor=(0.5, -0.2), frameon=False
    )
    ax.set_title(
        f"Hit@1 over the {poolSize}-candidate BERT-covered pool; bars = mean of seeds, "
        f"whiskers = seed range; chance {1 / poolSize:.3%}",
        fontsize=10,
    )
    figure.savefig(output / "comparison.png", dpi=160)
    plt.close(figure)


def trainingDiagnostics(run: Json) -> Json:
    history = run["history"]
    stepsPerEpoch = math.ceil(run["train_queries"] / run["config"]["batch_size"])
    return {
        "epoch_cap": run["config"]["epochs"],
        "steps_per_epoch": stepsPerEpoch,
        "optimiser_steps_at_cap": stepsPerEpoch * run["config"]["epochs"],
        "optimiser_steps_to_selected": stepsPerEpoch * run["selected_epoch"],
        "epoch0_validation_mrr": history[0]["validation"]["mrr"],
        "epoch0_validation_hit1": history[0]["validation"]["hit1"],
        "epoch1_loss": history[1]["loss"] if len(history) > 1 else None,
        "final_loss": history[-1]["loss"],
        "final_validation_mrr": history[-1]["validation"]["mrr"],
        "selected_epoch": run["selected_epoch"],
        "selected_validation_mrr": run["validation_mrr"],
    }


def runStudy(args: argparse.Namespace) -> None:
    import mlflow
    import torch

    from experiments.proxy_lab import Retriever
    from experiments.study_tracking import configure_tracking, verify_tracing

    started = time.perf_counter()
    torch.set_num_threads(args.threads)
    torch.use_deterministic_algorithms(True)
    output, cache = args.output, args.cache
    cache.mkdir(parents=True, exist_ok=True)
    benchmark = readJson(BENCHMARK)
    vocabulary = readVocabulary(args.model_dir)
    covered = restrictCoverage(benchmark, vocabulary)
    coverage = summarizeCoverage(benchmark, covered, vocabulary)
    writeJson(output / "coverage.json", coverage)
    glyphs = sorted(
        set(benchmark["candidates"]) | {g for row in benchmark["queries"] for g, _ in row["inputs"]}
    )
    images = renderAll(glyphs, [args.font_directory / name for name in FONTS])
    glyphIndex = {glyph: i for i, glyph in enumerate(glyphs)}
    components = {g for info in covered["targets"].values() for g, _ in info["slots"]}
    bertGlyphs = sorted(g for g in set(glyphs) | components if g in vocabulary)
    table, modelManifest = loadBertTable(args.model_dir, bertGlyphs)
    bertIndex = {glyph: i for i, glyph in enumerate(bertGlyphs)}
    providers = {
        "bert_frozen": table,
        "bert_shuffled": buildProvider(table, "shuffled", PROVIDER_SEEDS["bert_shuffled"]),
        "bert_random": buildProvider(table, "random", PROVIDER_SEEDS["bert_random"]),
    }
    prepareSeconds = time.perf_counter() - started
    print(f"covered pool {len(covered['candidates'])}; {covered['query_counts']}", flush=True)

    def cap(config: Json) -> Json:
        return {**config, "epochs": min(config["epochs"], args.max_epochs)}

    matched = {"epochs": min(args.matched_epochs, args.max_epochs)}
    cnnConfig = {**CNN_CONFIG, **matched}

    def features(variant: str) -> tuple[list["Tensor"], dict[str, int], bool]:
        if variant.startswith("bert"):
            return [providers[variant]] * 3, bertIndex, True
        return images, glyphIndex, False

    configure_tracking(args.tracking_uri, args.experiment, REPO / "artifacts/mlflow/runs")
    runs: list[Json] = []
    tuning: list[Json] = []
    timings: Json = {"prepare_seconds": prepareSeconds}
    isolation: Json = {}
    with mlflow.start_run(run_name="scaled-bert") as parent:
        mlflow.set_tag("trace_preflight", verify_tracing())
        mlflow.log_params(
            {
                "candidates_covered": len(covered["candidates"]),
                "seeds": str(args.seeds),
                "max_epochs": args.max_epochs,
                "threads": args.threads,
            }
        )

        def child(name: str, params: Json) -> Any:
            run = mlflow.start_run(run_name=name, nested=True)
            mlflow.log_params({**params, "parent": parent.info.run_id})
            return run

        phaseStarted = time.perf_counter()
        for number, overrides in enumerate(TUNING_GRID[: args.tuning_configs]):
            config = cap({**CNN_CONFIG, **overrides})
            with child(
                f"tune-bert_frozen-{number}-7", {**config, "variant": "bert_frozen", "seed": 7}
            ) as run:
                runStarted = time.perf_counter()
                model, stats = trainVariant(
                    covered, *features("bert_frozen"), 7, config, epochLogger("tune-bert_frozen", 7)
                )
                mlflow.log_metrics(
                    {
                        "best_validation_mrr": stats["validation_mrr"],
                        "selected_epoch": stats["selected_epoch"],
                        "train_examples_per_second": stats["train_examples_per_second"],
                        "wall_seconds": time.perf_counter() - runStarted,
                    }
                )
                tuning.append(
                    {
                        "config": config,
                        "validation_mrr": stats["validation_mrr"],
                        "selected_epoch": stats["selected_epoch"],
                        "final_loss": stats["history"][-1]["loss"],
                        "validation_mrr_by_epoch": [
                            h["validation"]["mrr"] for h in stats["history"]
                        ],
                        "seconds": time.perf_counter() - runStarted,
                        "mlflow_run_id": run.info.run_id,
                    }
                )
        bertConfig = {
            **max(tuning, key=lambda entry: entry["validation_mrr"])["config"],
            **matched,
        }
        timings["tuning_seconds"] = time.perf_counter() - phaseStarted
        print(f"bert config {bertConfig}", flush=True)

        codeHash = sha256(Path(__file__))

        def record(
            variant: str,
            seed: int | None,
            run: Any,
            queries: dict[str, list[Json]],
            runStarted: float,
            pool: str = "covered",
            **extra: Any,
        ) -> None:
            summary = summarize(queries)
            wall = time.perf_counter() - runStarted
            logSummary(summary, wall)
            result = {
                "variant": variant,
                "seed": seed,
                "pool": pool,
                "mlflow_run_id": run.info.run_id,
                "wall_seconds": wall,
                "code_sha256": codeHash,
                **extra,
                "summary": summary,
                "queries": queries,
            }
            writeJson(output / "runs" / f"{variant}-{seed or 'fixed'}.json", result)
            runs.append(result)

        phaseStarted = time.perf_counter()
        validation = queriesBySlice(benchmark)["validation"]
        for seed in args.seeds:
            with child(
                f"cnn_pixels-{seed}",
                {"variant": "cnn_pixels", "seed": seed, "source": "published checkpoint"},
            ) as run:
                runStarted = time.perf_counter()
                model = Retriever(len(benchmark["candidates"]), "visual")
                path = PUBLISHED_CHECKPOINTS / f"visual-{seed}.pt"
                model.load_state_dict(torch.load(path, weights_only=True))
                published = readJson(PUBLISHED_RUNS / f"visual-{seed}.json")
                reproduced = summarizeQueryRanks(
                    [
                        row["rank"]
                        for row in scoreRows(
                            model, images[0], glyphIndex, benchmark["candidates"], validation
                        )
                    ]
                )["mrr"]
                record(
                    "cnn_pixels",
                    seed,
                    run,
                    evaluateSlices(model, covered, images, glyphIndex),
                    runStarted=runStarted,
                    config=published["config"],
                    checkpoint_sha256=sha256(path),
                    full_pool_validation_mrr_reproduced=reproduced,
                    full_pool_validation_mrr_published=published["summary"]["validation"]["mrr"],
                    history=published["history"],
                    history_note="published full-pool training history; not retrained here",
                )
        for variant in TRAINED:
            config = cnnConfig if variant == "cnn_pixels_covered" else bertConfig
            for seed in args.seeds:
                with child(
                    f"{variant}-{seed}", {**config, "variant": variant, "seed": seed}
                ) as run:
                    runStarted = time.perf_counter()
                    values, index, bert = features(variant)
                    model, stats = trainVariant(
                        covered, values, index, bert, seed, config, epochLogger(variant, seed)
                    )
                    mlflow.log_metrics(
                        {
                            "selected_epoch": stats["selected_epoch"],
                            "best_validation_mrr": stats["validation_mrr"],
                            "train_seconds": stats["train_seconds"],
                            "train_examples_per_second": stats["train_examples_per_second"],
                        }
                    )
                    if bert:
                        isolation[f"{variant}-{seed}"] = candidateTowerIsolated(
                            model, values[0], index[covered["candidates"][0]]
                        )
                    torch.save(model.state_dict(), cache / f"{variant}-{seed}.pt")
                    record(
                        variant,
                        seed,
                        run,
                        evaluateSlices(model, covered, values, index),
                        runStarted=runStarted,
                        config=config,
                        **stats,
                    )
        timings["trained_seconds"] = time.perf_counter() - phaseStarted

        phaseStarted = time.perf_counter()
        for variant, bench in (
            ("bert_slot_raw", covered),
            ("pixel_compose", covered),
            (FULL_POOL, benchmark),
        ):
            pool = bench["candidates"]
            with child(variant, {"variant": variant, "candidates": len(pool)}) as run:
                runStarted = time.perf_counter()
                if variant == "bert_slot_raw":
                    score = fontScore = slotScorer(table, bertIndex, bench["targets"], pool)
                else:
                    score = pixelScorer(images[0], glyphIndex, pool)
                    fontScore = pixelScorer(images[2], glyphIndex, pool)
                record(
                    variant,
                    None,
                    run,
                    evaluateFixed(score, fontScore, bench),
                    runStarted,
                    pool="full" if bench is benchmark else "covered",
                )
        timings["fixed_seconds"] = time.perf_counter() - phaseStarted

        coveredRuns = [run for run in runs if run["pool"] == "covered"]
        writeCsv(output / "summary.csv", summarizeRuns(runs))
        writeJson(output / "effects.json", computeContrasts(coveredRuns))
        plotComparison(coveredRuns, output, len(covered["candidates"]))
        timings["total_seconds"] = time.perf_counter() - started
        writeJson(
            output / "manifest.json",
            {
                "status": "complete",
                "finished_utc": datetime.now(UTC).isoformat(),
                "mlflow_experiment": args.experiment,
                "mlflow_parent_run_id": parent.info.run_id,
                "cnn_config": cnnConfig,
                "matched_epoch_cap": matched["epochs"],
                "bert_config": bertConfig,
                "checkpoint_rule": CHECKPOINT_RULE,
                "tuning_rule": (
                    "bert_frozen: fixed grid of validation-only configs on seed 7, pick max "
                    "validation MRR; controls reuse it; cnn_pixels_covered keeps the CNN config; "
                    "every trained variant then runs with the same matched epoch cap"
                ),
                "tuning_log": tuning,
                "provider_seeds": PROVIDER_SEEDS,
                "seeds": args.seeds,
                "variants": [*VARIANTS, FULL_POOL],
                "coverage": {k: v for k, v in coverage.items() if k != "lost_components_top"},
                "chance_hit1_covered": 1 / len(covered["candidates"]),
                "chance_hit1_full": 1 / len(benchmark["candidates"]),
                "bert_glyphs": len(bertGlyphs),
                "candidate_tower_isolation_check": isolation,
                "training_diagnostics": {
                    f"{run['variant']}-{run['seed']}": trainingDiagnostics(run)
                    for run in runs
                    if run["variant"] in TRAINED
                },
                "runs": [{k: run.get(k) for k in MANIFEST_RUN_KEYS} for run in runs],
                "timings": timings,
                "environment": {
                    **environment(args.threads),
                    "safetensors": importlib.metadata.version("safetensors"),
                },
                "sources": {
                    "benchmark_sha256": sha256(BENCHMARK),
                    "bert_model": modelManifest,
                },
                "code_sha256": {path: sha256(REPO / path) for path in CODE_FILES},
            },
        )
        for name in (
            "manifest.json",
            "coverage.json",
            "summary.csv",
            "effects.json",
            "comparison.png",
        ):
            mlflow.log_artifact(str(output / name))
        mlflow.flush_trace_async_logging()
    print(f"finished in {time.perf_counter() - started:.1f}s", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--cache", type=Path, default=CACHE)
    parser.add_argument("--model-dir", type=Path, default=MODEL_DIR)
    parser.add_argument("--font-directory", type=Path, default=Path("C:/Windows/Fonts"))
    parser.add_argument("--seeds", type=int, nargs="+", default=list(SEEDS))
    parser.add_argument("--max-epochs", type=int, default=60)
    parser.add_argument("--matched-epochs", type=int, default=60)
    parser.add_argument("--tuning-configs", type=int, default=len(TUNING_GRID))
    parser.add_argument("--threads", type=int, default=6)
    parser.add_argument("--experiment", default=EXPERIMENT)
    parser.add_argument(
        "--tracking-uri", default=f"sqlite:///{(REPO / 'artifacts/mlflow/study.db').as_posix()}"
    )
    runStudy(parser.parse_args())
