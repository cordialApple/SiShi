import argparse
import hashlib
import json
import platform
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

import numpy as np
import PIL
import torch
from PIL import Image, ImageDraw, ImageFont
from torch import Tensor, nn
from torch.nn import functional as F

ROOT = Path(__file__).resolve().parent
FONT_NAMES = ("NotoSansSC-VF.ttf", "simhei.ttf", "NotoSerifSC-VF.ttf")
DIRECTIONS = ("top", "bottom", "left", "right")
Json = dict[str, Any]


def loadCorpus() -> Json:
    corpus: Json = json.loads((ROOT / "proxy_queries.json").read_text(encoding="utf-8"))
    targets = [row["target"] for row in corpus["targets"]]
    corpus["candidates"] = list(dict.fromkeys(targets + list(corpus["distractors"])))[:96]
    return corpus


def buildRecords(corpus: Json) -> dict[str, list[Json]]:
    names = (
        "train",
        "validation",
        "unseen_target",
        "single",
        "multiple",
        "misleading",
        "reversed",
        "unseen_edge",
        "unseen_combination",
    )
    records: dict[str, list[Json]] = {name: [] for name in names}

    def add(name: str, target: str, pairs: list[tuple[str, str]]) -> None:
        records[name].append(
            {"id": f"{name}-{target}-{len(records[name])}", "target": target, "inputs": pairs}
        )

    for row in corpus["targets"]:
        target = row["target"]
        a, b = [
            (proxies[0], direction)
            for proxies, direction in zip(row["proxies"], row["directions"], strict=True)
        ]
        aliasA, aliasB = [
            (proxies[1], direction)
            for proxies, direction in zip(row["proxies"], row["directions"], strict=True)
        ]
        if row["split"] != "train":
            add("validation" if row["split"] == "validation" else "unseen_target", target, [a, b])
            continue
        for pairs in ([a], [b], [aliasB], [a, b]):
            add("train", target, pairs)
        add("single", target, [a])
        add("multiple", target, [a, b])
        add("misleading", target, [a, b, ("目" if b[0] != "目" else "木", b[1])])
        add("reversed", target, [(a[0], b[1]), (b[0], a[1])])
        add("unseen_edge", target, [aliasA, b])
        add("unseen_combination", target, [a, aliasB])
    seen = {tuple(sorted(row["inputs"])) for row in records["train"]}
    records["unseen_combination"] = [
        row for row in records["unseen_combination"] if tuple(sorted(row["inputs"])) not in seen
    ]
    return records


def renderGlyphs(glyphs: list[str], fontPath: Path) -> Tensor:
    font = ImageFont.truetype(str(fontPath), 80)
    missing = (
        font.getmask(chr(0x10FFFF)).tobytes()
        if hasattr(font.getmask("美"), "tobytes")
        else bytes(font.getmask(chr(0x10FFFF)))
    )
    images = []
    for glyph in glyphs:
        if bytes(font.getmask(glyph)) == missing:
            raise ValueError(f"missing glyph {glyph} in {fontPath.name}")
        canvas = Image.new("L", (112, 112))
        draw = ImageDraw.Draw(canvas)
        draw.text((56, 56), glyph, font=font, fill=255, anchor="mm")
        bounds = canvas.getbbox()
        if bounds is None:
            raise ValueError(f"empty glyph {glyph}")
        ink = canvas.crop(bounds)
        ink.thumbnail((28, 28), Image.Resampling.LANCZOS)
        normalized = Image.new("L", (32, 32))
        normalized.paste(ink, ((32 - ink.width) // 2, (32 - ink.height) // 2))
        images.append(np.asarray(normalized, dtype=np.float32) / 255)
    return torch.from_numpy(np.stack(images)[:, None])


class Retriever(nn.Module):
    def __init__(self, candidateCount: int, variant: str = "visual") -> None:
        super().__init__()
        self.variant = variant
        self.encoder = nn.Sequential(
            nn.Conv2d(1, 8, 5, padding=2),
            nn.ReLU(),
            nn.AvgPool2d(2),
            nn.Conv2d(8, 16, 3, padding=1),
            nn.ReLU(),
            nn.AvgPool2d(2),
            nn.Flatten(),
            nn.Linear(16 * 8 * 8, 64),
            nn.ReLU(),
        )
        self.direction = nn.Embedding(4, 8)
        self.queryHead = nn.Sequential(nn.Linear(72, 64), nn.ReLU(), nn.Linear(64, 32))
        self.candidateHead = nn.Linear(64, 32)
        self.targetIds = nn.Embedding(candidateCount, 32) if variant == "target_id" else None

    def encodeGlyph(self, images: Tensor) -> Tensor:
        return cast(Tensor, self.encoder(images))

    def encodeQuery(self, features: Tensor, pairs: Tensor) -> Tensor:
        mask = pairs[:, :, 0] >= 0
        if not mask.any(1).all():
            raise ValueError("query requires at least one pair")
        glyphs = features[pairs[:, :, 0].clamp_min(0)]
        direction = self.direction(pairs[:, :, 1])
        if self.variant == "no_direction":
            direction = torch.zeros_like(direction)
        encoded = self.queryHead(torch.cat((glyphs, direction), dim=-1))
        pooled = (encoded * mask[:, :, None]).sum(1) / mask.sum(1, keepdim=True)
        return F.normalize(pooled, dim=-1)

    def encodeCandidate(self, features: Tensor, candidateIds: Tensor) -> Tensor:
        encoded = (
            self.targetIds(candidateIds)
            if self.targetIds is not None
            else self.candidateHead(features)
        )
        return F.normalize(encoded, dim=-1)


def encodeRecords(rows: list[Json], glyphs: list[str]) -> Tensor:
    pairs = torch.zeros((len(rows), max(len(row["inputs"]) for row in rows), 2), dtype=torch.long)
    pairs[:, :, 0] = -1
    for i, row in enumerate(rows):
        for j, (glyph, direction) in enumerate(row["inputs"]):
            pairs[i, j] = torch.tensor([glyphs.index(glyph), DIRECTIONS.index(direction)])
    return pairs


def rankTargets(scores: Tensor, targetIds: list[int]) -> Tensor:
    order = torch.argsort(scores, dim=1, descending=True, stable=True)
    return (order == torch.tensor(targetIds)[:, None]).to(torch.int64).argmax(1) + 1


def selectNegatives(
    scores: Tensor, allowed: Tensor, count: int, hard: bool, generator: torch.Generator
) -> Tensor:
    if int(allowed.sum(1).min()) < count:
        raise ValueError("not enough distinct negatives")
    hardCount = count // 2 if hard else 0
    chosen = scores.detach().masked_fill(~allowed, -torch.inf).topk(hardCount, dim=1).indices
    remaining = allowed.clone().scatter(1, chosen, False)
    randomScores = torch.rand(scores.shape, generator=generator).masked_fill(~remaining, -1)
    randomIds = randomScores.topk(count - hardCount, dim=1).indices
    return torch.cat((chosen, randomIds), dim=1)


def buildTrainingMasks(
    rows: list[Json], candidates: list[str], heldout: set[str]
) -> tuple[Tensor, Tensor]:
    positives = torch.zeros((len(rows), len(candidates)), dtype=torch.bool)
    signatures = [sorted(row["inputs"]) for row in rows]
    for i, signature in enumerate(signatures):
        for other, otherSignature in zip(rows, signatures, strict=True):
            if otherSignature == signature:
                positives[i, candidates.index(other["target"])] = True
    allowed = ~positives
    allowed[:, [i for i, glyph in enumerate(candidates) if glyph in heldout]] = False
    return positives, allowed


def summarizeRanks(ranks: list[int]) -> Json:
    values = np.asarray(ranks)
    return {
        "n": len(ranks),
        "hit1": float(np.mean(values <= 1)),
        "hit5": float(np.mean(values <= 5)),
        "hit10": float(np.mean(values <= 10)),
        "mrr": float(np.mean(1 / values)),
        "median_rank": float(np.median(values)),
    }


@torch.no_grad()
def evaluate(
    model: Retriever,
    images: Tensor,
    glyphs: list[str],
    candidates: list[str],
    rows: list[Json],
    shuffle: str = "",
) -> list[Json]:
    model.eval()
    features = model.encodeGlyph(images)
    candidateFeatures = features[[glyphs.index(glyph) for glyph in candidates]]
    candidateVectors = model.encodeCandidate(candidateFeatures, torch.arange(len(candidates)))
    queryFeatures = features
    if shuffle == "proxy":
        queryFeatures = features[
            torch.randperm(len(glyphs), generator=torch.Generator().manual_seed(701))
        ]
    if shuffle == "candidate":
        candidateVectors = candidateVectors[
            torch.randperm(len(candidates), generator=torch.Generator().manual_seed(702))
        ]
    queryVectors = model.encodeQuery(queryFeatures, encodeRecords(rows, glyphs))
    scores = queryVectors @ candidateVectors.T
    targetIds = [candidates.index(row["target"]) for row in rows]
    ranks = rankTargets(scores, targetIds)
    order = torch.argsort(scores, dim=1, descending=True, stable=True)
    return [
        {
            **row,
            "rank": int(ranks[i]),
            "score": float(scores[i, targetIds[i]]),
            "top5": [candidates[j] for j in order[i, :5]],
            "ranking": [candidates[j] for j in order[i]],
        }
        for i, row in enumerate(rows)
    ]


def trainModel(
    corpus: Json,
    records: dict[str, list[Json]],
    images: list[Tensor],
    glyphs: list[str],
    seed: int,
    variant: str,
    epochs: int,
    output: Path,
) -> tuple[Retriever, list[Json]]:
    torch.manual_seed(seed)
    generator = torch.Generator().manual_seed(seed + 1000)
    model = Retriever(len(corpus["candidates"]), variant)
    optimizer = torch.optim.Adam(model.parameters(), lr=0.003)
    candidates = corpus["candidates"]
    candidateIndices = [glyphs.index(glyph) for glyph in candidates]
    rows = records["train"]
    pairs = encodeRecords(rows, glyphs)
    heldout = {row["target"] for row in corpus["targets"] if row["split"] != "train"}
    positives, allowed = buildTrainingMasks(rows, candidates, heldout)
    history = []
    for epoch in range(epochs + 1):
        lossValue = None
        if epoch:
            model.train()
            optimizer.zero_grad()
            features = model.encodeGlyph(images[(epoch - 1) % 2])
            queries = model.encodeQuery(features, pairs)
            vectors = model.encodeCandidate(
                features[candidateIndices], torch.arange(len(candidates))
            )
            logits = queries @ vectors.T / 0.1
            negatives = selectNegatives(logits, allowed, 12, variant == "hard", generator)
            positiveLogits = logits.masked_fill(~positives, -torch.inf).logsumexp(1)
            negativeLogits = logits.gather(1, negatives).logsumexp(1)
            loss = (torch.logaddexp(positiveLogits, negativeLogits) - positiveLogits).mean()
            loss.backward()
            optimizer.step()
            lossValue = float(loss.detach())
        trainResult = evaluate(model, images[0], glyphs, candidates, records["multiple"])
        validation = evaluate(model, images[0], glyphs, candidates, records["validation"])
        history.append(
            {
                "epoch": epoch,
                "loss": lossValue,
                "train": summarizeRanks([row["rank"] for row in trainResult]),
                "validation": summarizeRanks([row["rank"] for row in validation]),
                "probe_ranking": trainResult[0]["ranking"],
            }
        )
        if epoch % 20 == 0 or epoch == epochs:
            print(
                f"{variant} seed={seed} epoch={epoch} "
                f"train@5={history[-1]['train']['hit5']:.3f} "
                f"val@5={history[-1]['validation']['hit5']:.3f} "
                f"probe_top5={','.join(trainResult[0]['top5'])}",
                flush=True,
            )
    torch.save(model.state_dict(), output / f"{variant}-{seed}.pt")
    return model, history


def runExperiment(output: Path, fontDirectory: Path, epochs: int, seeds: list[int]) -> None:
    started = time.perf_counter()
    torch.set_num_threads(2)
    torch.use_deterministic_algorithms(True)
    output.mkdir(parents=True, exist_ok=True)
    corpus = loadCorpus()
    records = buildRecords(corpus)
    glyphs = sorted(
        set(corpus["candidates"])
        | {p[0] for rows in records.values() for row in rows for p in row["inputs"]}
    )
    fonts = [fontDirectory / name for name in FONT_NAMES]
    images = [renderGlyphs(glyphs, font) for font in fonts]
    manifest: Json = {
        "status": "running",
        "started_utc": datetime.now(UTC).isoformat(),
        "code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "lock_sha256": hashlib.sha256((ROOT.parent / "uv.lock").read_bytes()).hexdigest(),
        "corpus": corpus,
        "records": records,
        "glyphs": glyphs,
        "fonts": [
            {"name": font.name, "sha256": hashlib.sha256(font.read_bytes()).hexdigest()}
            for font in fonts
        ],
        "data_sha256": hashlib.sha256((ROOT / "proxy_queries.json").read_bytes()).hexdigest(),
        "config": {
            "epochs": epochs,
            "seeds": seeds,
            "negative_count": 12,
            "hard_fraction": 0.5,
            "learning_rate": 0.003,
            "temperature": 0.1,
            "checkpoint": "fixed final epoch; no test-driven selection",
        },
        "environment": {
            "python": platform.python_version(),
            "torch": torch.__version__,
            "numpy": np.__version__,
            "pillow": PIL.__version__,
            "platform": platform.platform(),
            "threads": 2,
        },
    }
    (output / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    torch.save({"glyphs": glyphs, "images": torch.stack(images)}, output / "renders.pt")
    for variant in ("visual", "hard", "no_direction", "target_id"):
        for seed in seeds:
            model, history = trainModel(
                corpus, records, images, glyphs, seed, variant, epochs, output
            )
            results = {
                name: evaluate(model, images[0], glyphs, corpus["candidates"], rows)
                for name, rows in records.items()
                if name not in ("train", "validation")
            }
            for name in ("multiple", "unseen_edge", "unseen_combination", "unseen_target"):
                results[f"{name}_font"] = evaluate(
                    model, images[2], glyphs, corpus["candidates"], records[name]
                )
            for shuffle in ("proxy", "candidate"):
                results[f"unseen_edge_{shuffle}_shuffle"] = evaluate(
                    model, images[0], glyphs, corpus["candidates"], records["unseen_edge"], shuffle
                )
            probe = [
                {"target": "差", "inputs": [("美", direction)], "id": direction}
                for direction in ("top", "bottom")
            ]
            results["mei_direction"] = evaluate(
                model, images[0], glyphs, corpus["candidates"], probe
            )
            result = {
                "variant": variant,
                "seed": seed,
                "history": history,
                "results": results,
                "summary": {
                    name: summarizeRanks([row["rank"] for row in rows])
                    for name, rows in results.items()
                },
            }
            (output / f"{variant}-{seed}.json").write_text(
                json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
            )
    manifest.update(status="complete", elapsed_seconds=time.perf_counter() - started)
    (output / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"Finished in {manifest['elapsed_seconds']:.1f}s: {output}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "results")
    parser.add_argument("--font-directory", type=Path, default=Path("C:/Windows/Fonts"))
    parser.add_argument("--epochs", type=int, default=100)
    parser.add_argument("--seeds", type=int, nargs="+", default=[7, 19, 43])
    args = parser.parse_args()
    runExperiment(args.output, args.font_directory, args.epochs, args.seeds)
