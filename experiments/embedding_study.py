import argparse
import copy
import hashlib
import importlib.metadata
import json
import platform
import random
import time
from pathlib import Path

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from experiments.hanzi_eda import ARITY, UNKNOWN, load_rows, parse_ids

ROOT = Path(__file__).resolve().parents[1]
DIRECTIONS = ("top", "bottom", "left", "right")


def layout_label(sequence):
    if sequence[0] not in ARITY:
        return None
    return {"\u2ff0": 0, "\u2ff1": 1}.get(sequence[0], 2)


def stratified_split(labels, seed):
    rng = random.Random(seed)
    splits = {key: [] for key in ("train", "validation", "test")}
    for label in sorted(set(labels)):
        indices = [i for i, value in enumerate(labels) if value == label]
        rng.shuffle(indices)
        a, b = int(len(indices) * 0.7), int(len(indices) * 0.85)
        for key, part in zip(splits, (indices[:a], indices[a:b], indices[b:]), strict=True):
            splits[key].extend(part)
    return splits


def rank_metrics(ranks):
    if not ranks or min(ranks) < 1:
        raise ValueError("Ranks must be nonempty and positive")
    values = np.asarray(ranks)
    return {
        **{f"recall_at_{k}": float(np.mean(values <= k)) for k in (1, 5, 10)},
        "mrr": float(np.mean(1 / values)),
        "median_rank": float(np.median(values)),
    }


def score_queries(features, pairs, slots, ignore_direction=False):
    mask = pairs[:, :, 0] >= 0
    if not mask.any(1).all():
        raise ValueError("Each query needs at least one pair")
    normalized = F.normalize(features, dim=-1)
    similarity = normalized[pairs[:, :, 0].clamp_min(0)] @ normalized.T
    scores = torch.zeros((len(pairs), len(slots)), device=features.device)
    for position in range(pairs.shape[1]):
        if ignore_direction:
            contribution = similarity[:, position, slots].mean(-1)
        else:
            selected = slots[:, pairs[:, position, 1]].T
            contribution = similarity[:, position].gather(1, selected)
        scores += contribution * mask[:, position, None]
    return scores / mask.sum(1, keepdim=True)


def positive_mask(rows, candidates):
    signatures = [sorted(row["inputs"]) for row in rows]
    return torch.tensor(
        [
            [
                any(
                    other["target"] == candidate and signature == other_signature
                    for other, other_signature in zip(rows, signatures, strict=True)
                )
                for candidate in candidates
            ]
            for signature in signatures
        ]
    )


def multi_positive_loss(scores, positives):
    return (scores.logsumexp(1) - scores.masked_fill(~positives, -torch.inf).logsumexp(1)).mean()


def classification_metrics(logits, labels):
    predictions = logits.argmax(1)
    matrix = torch.bincount(labels * 3 + predictions, minlength=9).reshape(3, 3).float()
    recall = matrix.diag() / matrix.sum(1).clamp_min(1)
    precision = matrix.diag() / matrix.sum(0).clamp_min(1)
    f1 = 2 * precision * recall / (precision + recall).clamp_min(1e-12)
    return {
        "accuracy": float((predictions == labels).float().mean()),
        "balanced_accuracy": float(recall.mean()),
        "macro_f1": float(f1.mean()),
    }, matrix.int().tolist()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def digest(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def verify_source(directory):
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8-sig"))
    for item in manifest["files"]:
        if digest(directory / item["name"]) != item["sha256"].lower():
            raise ValueError(f"Source checksum mismatch: {item['name']}")
    return manifest


def prepare_data(source, model_dir):
    from safetensors import safe_open

    source_manifest = verify_source(source)
    model_manifest = verify_source(model_dir)
    records = load_rows(source / "dictionary.txt")
    graphics = {row["character"]: row for row in load_rows(source / "graphics.txt")}
    vocab = (model_dir / "vocab.txt").read_text(encoding="utf-8").splitlines()
    vocab_ids = {char: i for i, char in enumerate(vocab) if len(char) == 1}
    chars = sorted({row["character"] for row in records} & vocab_ids.keys())
    ids = {char: i for i, char in enumerate(chars)}
    with safe_open(model_dir / "model.safetensors", framework="pt") as checkpoint:
        keys = checkpoint.keys()
        key = next(k for k in keys if k.endswith("word_embeddings.weight"))
        embeddings = checkpoint.get_tensor(key)[[vocab_ids[c] for c in chars]].float()
    layout_chars, labels, candidates, slots = [], [], [], []
    exclusions = {"no_token": [], "unknown_or_uncovered_component": []}
    for row in records:
        char = row["character"]
        if char not in ids:
            exclusions["no_token"].append(char)
            continue
        label = layout_label(row["decomposition"])
        if label is not None:
            layout_chars.append(char)
            labels.append(label)
        nodes = parse_ids(row["decomposition"])
        leaves = {p: c for p, c in nodes.items() if c not in ARITY}
        if any(c == UNKNOWN or c not in ids for c in leaves.values()):
            exclusions["unknown_or_uncovered_component"].append(char)
            continue
        centers = {}
        for path in leaves:
            points = [
                point
                for match, median in zip(row["matches"], graphics[char]["medians"], strict=True)
                if match is not None and tuple(match) == path
                for point in median
            ]
            if points:
                centers[path] = np.mean(points, axis=0)
        if not centers:
            continue
        root = nodes[()]
        left = min(centers, key=lambda p: centers[p][0])
        right = max(centers, key=lambda p: centers[p][0])
        top = max(centers, key=lambda p: centers[p][1])
        bottom = min(centers, key=lambda p: centers[p][1])
        if root in ("\u2ff0", "\u2ff1") and all((i,) in leaves for i in (0, 1)):
            if root == "\u2ff0":
                left, right = (0,), (1,)
            else:
                top, bottom = (0,), (1,)
        paths = (top, bottom, left, right)
        candidates.append(char)
        slots.append([ids[leaves[path]] for path in paths])
    corpus = json.loads((ROOT / "experiments/proxy_queries.json").read_text(encoding="utf-8"))
    exclusions["pilot_targets"] = []
    queries = {
        key: []
        for key in ("train", "validation", "test", "test_alias", "train_alias", "test_canonical")
    }
    for row in corpus["targets"]:
        target = row["target"]
        if target not in candidates:
            exclusions["pilot_targets"].append(target)
            continue
        base = [[p[0], d] for p, d in zip(row["proxies"], row["directions"], strict=True)]
        alias = [[p[1], d] for p, d in zip(row["proxies"], row["directions"], strict=True)]
        if any(p not in ids for p, _ in base + alias):
            raise ValueError("Pilot proxy missing from pretrained vocabulary")
        split = "test" if target in "恙志" else row["split"]
        variants = (
            [base, base[:1], base[1:], [base[0], alias[1]], [*base, alias[1]]]
            if split == "train"
            else [base]
        )
        for pairs in variants:
            queries[split].append({"target": target, "inputs": pairs})
        if split in ("train", "test"):
            queries[f"{split}_alias"].append({"target": target, "inputs": alias})
        if split == "test":
            candidate_slots = slots[candidates.index(target)]
            canonical = [
                [chars[candidate_slots[DIRECTIONS.index(d)]], d] for d in row["directions"]
            ]
            queries["test_canonical"].append({"target": target, "inputs": canonical})
    queries["first_example"] = [{"target": "差", "inputs": [["美", "top"], ["工", "bottom"]]}]
    manifest = {
        "source": source_manifest,
        "model": model_manifest,
        "chars": chars,
        "layout_chars": layout_chars,
        "labels": labels,
        "candidates": candidates,
        "candidate_slots": [[chars[i] for i in row] for row in slots],
        "queries": queries,
        "exclusions": exclusions,
        "representation": "Frozen input-token table; no contextual transformer inference",
        "slot_policy": "Extreme mean stroke-median positions; binary IDS overrides its axis",
        "query_provenance": "Existing authored hypotheses; not human-rated relevance",
        "split_override": "Hold out 恙 and 志 in addition to original test targets for both axes",
    }
    return embeddings, manifest, torch.tensor(slots)


def encode_queries(rows, ids):
    pairs = torch.zeros((len(rows), max(len(row["inputs"]) for row in rows), 2), dtype=torch.long)
    pairs[:, :, 0] = -1
    for i, row in enumerate(rows):
        for j, (char, direction) in enumerate(row["inputs"]):
            pairs[i, j] = torch.tensor([ids[char], DIRECTIONS.index(direction)])
    return pairs


def ranking_details(scores, rows, candidates):
    order = scores.argsort(dim=1, descending=True, stable=True)
    details = []
    for i, row in enumerate(rows):
        target = candidates.index(row["target"])
        rank = int((order[i] == target).nonzero()[0, 0]) + 1
        target_score = scores[i, target]
        details.append(
            {
                **row,
                "rank": rank,
                "top10": [candidates[j] for j in order[i, :10].tolist()],
                "tied_score_count": int((scores[i] == target_score).sum()),
                "best_tied_rank": int((scores[i] > target_score).sum()) + 1,
                "worst_tied_rank": int((scores[i] >= target_score).sum()),
            }
        )
    return rank_metrics([row["rank"] for row in details]), details


def run_layout(features, manifest, representation, seed, epochs, output, parent):
    import mlflow

    ids = {c: i for i, c in enumerate(manifest["chars"])}
    x = features[[ids[c] for c in manifest["layout_chars"]]]
    labels = torch.tensor(manifest["labels"])
    split = stratified_split(manifest["labels"], seed)
    train, val, test = (split[key] for key in ("train", "validation", "test"))
    mean = x[train].mean(0)
    scale = x[train].std(0).clamp_min(1e-5)
    normalized = (x - mean) / scale
    results = []
    for variant in ("raw_knn", "linear", "mlp", "linear_shuffled_labels"):
        with mlflow.start_run(
            run_name=f"layout-{representation}-{variant}-{seed}", nested=True
        ) as run:
            mlflow.log_params(
                {
                    "task": "layout",
                    "representation": representation,
                    "variant": variant,
                    "seed": seed,
                    "epochs": epochs,
                    "parent": parent,
                    "train_n": len(train),
                    "validation_n": len(val),
                    "test_n": len(test),
                }
            )
            directory = output / run.info.run_id
            directory.mkdir()
            write_json(
                directory / "split.json",
                {k: [manifest["layout_chars"][i] for i in v] for k, v in split.items()},
            )
            majority = int(labels[train].bincount().argmax())
            mlflow.log_metric(
                "majority_test_accuracy", float((labels[test] == majority).float().mean())
            )
            with mlflow.start_span(name="layout_fit_and_evaluate"):
                if variant == "raw_knn":
                    similarity = F.normalize(x[test], dim=-1) @ F.normalize(x[train], dim=-1).T
                    neighbors = similarity.topk(5, dim=1).indices
                    logits = F.one_hot(labels[train][neighbors], 3).float().mean(1)
                    best_epoch = 0
                else:
                    torch.manual_seed(seed)
                    model = (
                        nn.Linear(x.shape[1], 3)
                        if variant != "mlp"
                        else nn.Sequential(nn.Linear(x.shape[1], 64), nn.ReLU(), nn.Linear(64, 3))
                    )
                    optimizer = torch.optim.AdamW(model.parameters(), lr=0.003, weight_decay=0.01)
                    y_train = labels[train].clone()
                    if variant == "linear_shuffled_labels":
                        y_train = y_train[torch.randperm(len(train))]
                    weights = len(train) / (3 * y_train.bincount(minlength=3).float())
                    best, best_epoch, state = -1, 0, None
                    for epoch in range(epochs):
                        model.train()
                        loss = F.cross_entropy(model(normalized[train]), y_train, weight=weights)
                        optimizer.zero_grad()
                        loss.backward()
                        optimizer.step()
                        model.eval()
                        with torch.no_grad():
                            val_logits = model(normalized[val])
                            metrics, _ = classification_metrics(val_logits, labels[val])
                            val_loss = float(F.cross_entropy(val_logits, labels[val]))
                        mlflow.log_metrics(
                            {
                                "train_loss": float(loss.detach()),
                                "validation_loss": val_loss,
                                **{f"validation_{k}": v for k, v in metrics.items()},
                            },
                            step=epoch,
                        )
                        if metrics["macro_f1"] > best:
                            best, best_epoch, state = (
                                metrics["macro_f1"],
                                epoch,
                                copy.deepcopy(model.state_dict()),
                            )
                    model.load_state_dict(state)
                    with torch.no_grad():
                        logits = model(normalized[test])
                    torch.save(
                        {"state_dict": state, "mean": mean, "scale": scale, "variant": variant},
                        directory / "checkpoint.pt",
                    )
                metrics, confusion = classification_metrics(logits, labels[test])
                mlflow.log_metrics({f"test_{k}": v for k, v in metrics.items()})
                mlflow.log_metric("selected_epoch", best_epoch)
            result = {
                "run_id": run.info.run_id,
                "task": "layout",
                "representation": representation,
                "variant": variant,
                "seed": seed,
                "metrics": metrics,
                "confusion": confusion,
                "selected_epoch": best_epoch,
            }
            write_json(directory / "result.json", result)
            mlflow.log_artifacts(str(directory))
            results.append(result)
    return results


def run_retrieval(features, manifest, slots, representation, seed, epochs, output):
    import mlflow

    ids = {c: i for i, c in enumerate(manifest["chars"])}
    candidates = manifest["candidates"]
    queries = manifest["queries"]
    encoded = {k: encode_queries(v, ids) for k, v in queries.items()}
    heldout = {r["target"] for k in ("validation", "test") for r in queries[k]}
    required = {r["target"] for r in queries["train"]}
    excluded = heldout | required
    pool = [c for c in candidates if c not in excluded]
    negatives = random.Random(seed).sample(pool, min(512, len(pool)))
    train_candidates = sorted(required | set(negatives))
    train_slots = slots[[candidates.index(c) for c in train_candidates]]
    positives = positive_mask(queries["train"], train_candidates)
    results = []
    for variant in ("raw_cosine", "learned_projection"):
        with mlflow.start_run(
            run_name=f"retrieval-{representation}-{variant}-{seed}", nested=True
        ) as run:
            mlflow.log_params(
                {
                    "task": "retrieval",
                    "representation": representation,
                    "variant": variant,
                    "seed": seed,
                    "epochs": epochs,
                    "candidate_n": len(candidates),
                    "training_candidate_n": len(train_candidates),
                    "temperature": 0.1,
                    "train_n": len(queries["train"]),
                    "validation_n": len(queries["validation"]),
                    "test_n": len(queries["test"]),
                    "projection_dim": 32,
                }
            )
            directory = output / run.info.run_id
            directory.mkdir()
            write_json(directory / "training_candidates.json", train_candidates)
            best_epoch = 0
            with mlflow.start_span(name="retrieval_fit"):
                if variant == "learned_projection":
                    torch.manual_seed(seed)
                    model = nn.Linear(features.shape[1], 32, bias=False)
                    optimizer = torch.optim.AdamW(model.parameters(), lr=0.002, weight_decay=0.01)
                    best, state = -1, None
                    for epoch in range(epochs):
                        transformed = model(features)
                        scores = score_queries(transformed, encoded["train"], train_slots) / 0.1
                        loss = multi_positive_loss(scores, positives)
                        optimizer.zero_grad()
                        loss.backward()
                        optimizer.step()
                        with torch.no_grad():
                            transformed = model(features)
                            val_scores = score_queries(transformed, encoded["validation"], slots)
                            metrics, _ = ranking_details(
                                val_scores, queries["validation"], candidates
                            )
                        mlflow.log_metrics(
                            {
                                "train_loss": float(loss.detach()),
                                **{f"validation_{k}": v for k, v in metrics.items()},
                            },
                            step=epoch,
                        )
                        if metrics["mrr"] > best:
                            best, best_epoch, state = (
                                metrics["mrr"],
                                epoch,
                                copy.deepcopy(model.state_dict()),
                            )
                    model.load_state_dict(state)
                    with torch.no_grad():
                        transformed = model(features)
                    torch.save(
                        {"state_dict": state, "input_dim": features.shape[1], "output_dim": 32},
                        directory / "checkpoint.pt",
                    )
                else:
                    transformed = features
            all_metrics, details = {}, {}
            with mlflow.start_span(name="retrieval_evaluation"), torch.no_grad():
                for group, pairs in encoded.items():
                    scores = score_queries(transformed, pairs, slots)
                    metrics, details[group] = ranking_details(scores, queries[group], candidates)
                    all_metrics.update({f"{group}_{k}": v for k, v in metrics.items()})
                for name, reversed_pairs, ignore in (
                    ("test_no_direction", encoded["test"], True),
                    ("test_reversed", encoded["test"].clone(), False),
                ):
                    if name == "test_reversed":
                        reversed_pairs[:, :, 1] ^= 1
                    scores = score_queries(transformed, reversed_pairs, slots, ignore)
                    evaluation_rows = queries["test"]
                    if name == "test_reversed":
                        evaluation_rows = [
                            {
                                **row,
                                "inputs": [
                                    [char, DIRECTIONS[DIRECTIONS.index(direction) ^ 1]]
                                    for char, direction in row["inputs"]
                                ],
                            }
                            for row in evaluation_rows
                        ]
                    metrics, details[name] = ranking_details(scores, evaluation_rows, candidates)
                    all_metrics.update({f"{name}_{k}": v for k, v in metrics.items()})
                for _ in range(10):
                    score_queries(transformed, encoded["first_example"], slots).topk(10)
                timings = []
                for _ in range(100):
                    start = time.perf_counter_ns()
                    score_queries(transformed, encoded["first_example"], slots).topk(10)
                    timings.append((time.perf_counter_ns() - start) / 1e6)
            all_metrics.update(
                {
                    "warm_score_top10_p50_ms": float(np.percentile(timings, 50)),
                    "warm_score_top10_p99_ms": float(np.percentile(timings, 99)),
                    "selected_epoch": best_epoch,
                }
            )
            mlflow.log_metrics(all_metrics)
            result = {
                "run_id": run.info.run_id,
                "task": "retrieval",
                "representation": representation,
                "variant": variant,
                "seed": seed,
                "metrics": all_metrics,
            }
            write_json(directory / "result.json", result)
            write_json(directory / "rankings.json", details)
            mlflow.log_artifacts(str(directory))
            results.append(result)
    return results


def main():
    import mlflow

    from experiments.study_tracking import configure_tracking, verify_tracing

    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--model-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=ROOT / "artifacts/embedding-study")
    parser.add_argument("--seeds", type=int, nargs="+", default=[7, 19, 43])
    parser.add_argument("--epochs", type=int, default=60)
    parser.add_argument(
        "--tracking-uri", default=f"sqlite:///{(ROOT / 'artifacts/mlflow/study.db').as_posix()}"
    )
    args = parser.parse_args()
    if args.epochs < 1:
        parser.error("epochs must be positive")
    torch.set_num_threads(4)
    torch.use_deterministic_algorithms(True)
    (ROOT / "artifacts/mlflow").mkdir(parents=True, exist_ok=True)
    name = "sishi-embedding-evidence-v1"
    configure_tracking(args.tracking_uri, name, ROOT / "artifacts/mlflow/runs")
    with mlflow.start_run(run_name="embedding-evidence-suite") as parent:
        mlflow.set_tag("trace_preflight", verify_tracing())
        output = args.output / parent.info.run_id
        output.mkdir(parents=True)
        mlflow.log_params(
            {
                "epochs": args.epochs,
                "seeds": str(args.seeds),
                "threads": 4,
                "python": platform.python_version(),
                "platform": platform.platform(),
                "protocol": "embedding-evidence-v1",
            }
        )
        with mlflow.start_span(name="prepare_and_verify_sources"):
            features, manifest, slots = prepare_data(args.source, args.model_dir)
        manifest["code_hashes"] = {
            p: digest(ROOT / p)
            for p in (
                "experiments/embedding_study.py",
                "experiments/study_tracking.py",
                "experiments/hanzi_eda.py",
                "experiments/proxy_queries.json",
                "uv.lock",
            )
        }
        manifest["versions"] = {
            p: importlib.metadata.version(p) for p in ("torch", "numpy", "mlflow", "safetensors")
        }
        write_json(output / "manifest.json", manifest)
        mlflow.log_artifact(str(output / "manifest.json"))
        for path in (
            "experiments/embedding_study.py",
            "experiments/study_tracking.py",
            "experiments/hanzi_eda.py",
            "experiments/proxy_queries.json",
            "uv.lock",
            "pyproject.toml",
        ):
            mlflow.log_artifact(str(ROOT / path), artifact_path="source")
        results = []
        for seed in args.seeds:
            generator = torch.Generator().manual_seed(seed)
            representations = {
                "bert_input": features,
                "shuffled_bert_ids": features[torch.randperm(len(features), generator=generator)],
                "random_ids": torch.randn(features.shape, generator=generator),
            }
            for representation, values in representations.items():
                print(f"START seed={seed} representation={representation}", flush=True)
                results.extend(
                    run_layout(
                        values,
                        manifest,
                        representation,
                        seed,
                        args.epochs,
                        output,
                        parent.info.run_id,
                    )
                )
                results.extend(
                    run_retrieval(
                        values, manifest, slots, representation, seed, args.epochs, output
                    )
                )
                write_json(output / "results.json", results)
        mlflow.log_artifact(str(output / "results.json"))
        mlflow.flush_trace_async_logging()
        print(
            json.dumps(
                {"parent_run_id": parent.info.run_id, "output": str(output), "runs": len(results)}
            ),
            flush=True,
        )


if __name__ == "__main__":
    main()
