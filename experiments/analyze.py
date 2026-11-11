import csv
import json
from pathlib import Path
from typing import Any

import matplotlib
import numpy as np
import torch

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
from matplotlib.ticker import PercentFormatter

from experiments.proxy_lab import ROOT, Retriever, evaluate, summarizeRanks

Json = dict[str, Any]
COLORS = {"visual": "#0072B2", "hard": "#D55E00", "no_direction": "#009E73", "target_id": "#777777"}


def pairedEffect(
    left: list[Json], leftSlice: str, right: list[Json], rightSlice: str, metric: str
) -> Json:
    def collect(runs: list[Json], name: str) -> dict[tuple[int, str], float]:
        return {
            (run["seed"], row["target"]): float(row["rank"] <= 5)
            if metric == "hit5"
            else 1 / row["rank"]
            for run in runs
            for row in run["results"][name]
        }

    a, b = collect(left, leftSlice), collect(right, rightSlice)
    keys = sorted(a.keys() & b.keys())
    targets = sorted({key[1] for key in keys})
    differences = np.array(
        [np.mean([a[key] - b[key] for key in keys if key[1] == target]) for target in targets]
    )
    sampled = np.random.default_rng(812).choice(differences, (10000, len(targets))).mean(1)
    low, high = np.quantile(sampled, [0.025, 0.975])
    return {
        "targets": len(targets),
        "difference": float(differences.mean()),
        "low": float(low),
        "high": float(high),
    }


def addDiagnostics(runs: list[Json], directory: Path, manifest: Json) -> None:
    torch.set_num_threads(2)
    saved = torch.load(directory / "renders.pt", weights_only=True)
    edge = manifest["records"]["unseen_edge"]
    diagnostics = {
        "alias_only": [{**row, "inputs": row["inputs"][:1]} for row in edge],
        "anchor_only": [{**row, "inputs": row["inputs"][1:]} for row in edge],
        "wrong_alias": [
            {**row, "inputs": [["火", row["inputs"][0][1]], row["inputs"][1]]} for row in edge
        ],
    }
    for run in runs:
        model = Retriever(len(manifest["corpus"]["candidates"]), run["variant"])
        model.load_state_dict(
            torch.load(directory / f"{run['variant']}-{run['seed']}.pt", weights_only=True)
        )
        for name, rows in diagnostics.items():
            result = evaluate(
                model, saved["images"][0], saved["glyphs"], manifest["corpus"]["candidates"], rows
            )
            run["results"][name] = result
            run["summary"][name] = summarizeRanks([row["rank"] for row in result])
        run["diagnostic_note"] = (
            "Post-run alias-only, anchor-only and wrong-alias probes; checkpoints unchanged."
        )
        (directory / f"{run['variant']}-{run['seed']}.json").write_text(
            json.dumps(run, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
        )


def makeFigures(runs: list[Json], directory: Path, manifest: Json) -> None:
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
    figure, axes = plt.subplots(1, 2, figsize=(11, 4), layout="constrained")
    for variant, color in COLORS.items():
        selected = [run for run in runs if run["variant"] == variant]
        for ax, name in zip(axes, ("train", "validation"), strict=True):
            values = np.array(
                [[epoch[name]["hit5"] for epoch in run["history"]] for run in selected]
            )
            epochs = np.arange(values.shape[1])
            ax.plot(epochs, values.mean(0), label=variant, color=color)
            ax.fill_between(epochs, values.min(0), values.max(0), color=color, alpha=0.1)
            ax.set(xlabel="Epoch", ylabel="Hit@5", ylim=(0, 1.05))
            ax.yaxis.set_major_formatter(PercentFormatter(1))
    axes[0].set_title("Known query rankings improve")
    axes[1].set_title("Unseen validation targets remain weak (n=3)")
    axes[0].legend(fontsize=8)
    figure.suptitle("Three seeds; bands show seed range, not confidence intervals")
    figure.savefig(directory / "learning.png", dpi=160)
    plt.close(figure)

    names = [
        "single",
        "multiple",
        "misleading",
        "unseen_edge",
        "unseen_combination",
        "unseen_target",
    ]
    labels = [
        "One pair\nseen",
        "Two pairs\nseen",
        "+ wrong pair\nstress",
        "New proxy edge\nheld out",
        "New pair set\nheld out",
        "New target\nheld out (n=3)",
    ]
    figure, axes = plt.subplots(1, 2, figsize=(13, 4.8), layout="constrained")
    for ax, metric in zip(axes, ("hit5", "mrr"), strict=True):
        for offset, (variant, color) in enumerate(COLORS.items()):
            selected = [run for run in runs if run["variant"] == variant]
            values = np.array(
                [[run["summary"][name][metric] for name in names] for run in selected]
            )
            means = values.mean(0)
            ax.bar(
                np.arange(len(names)) + (offset - 1.5) * 0.19,
                means,
                width=0.18,
                color=color,
                label=variant,
                yerr=np.maximum(0, np.stack([means - values.min(0), values.max(0) - means])),
                error_kw={"linewidth": 0.7, "capsize": 2},
            )
        ax.set(
            xticks=np.arange(len(names)), xticklabels=labels, ylim=(0, 1.08), ylabel=metric.upper()
        )
        ax.tick_params(axis="x", labelsize=8)
    axes[0].yaxis.set_major_formatter(PercentFormatter(1))
    axes[0].legend(fontsize=8)
    figure.suptitle(
        "Top-five saturation hides ranking differences | bars: seed means; whiskers: seed range"
    )
    figure.savefig(directory / "comparison.png", dpi=160)
    plt.close(figure)

    font = FontProperties(fname="C:/Windows/Fonts/NotoSansSC-VF.ttf", size=15)
    saved = torch.load(directory / "renders.pt", weights_only=True)
    figure, axes = plt.subplots(4, 6, figsize=(11, 8), layout="constrained")
    for ax, row in zip(axes.flat, manifest["corpus"]["targets"], strict=True):
        glyphs = [row["proxies"][0][1], row["target"], row["proxies"][1][0]]
        strips = [
            np.concatenate(
                [
                    saved["images"][fontIndex, saved["glyphs"].index(glyph), 0].numpy()
                    for glyph in glyphs
                ],
                axis=1,
            )
            for fontIndex in (0, 2)
        ]
        ax.imshow(np.concatenate(strips), cmap="gray_r", vmin=0, vmax=1)
        ax.set_title(" ".join(glyphs), fontproperties=font)
        ax.set_xlabel(row["split"], fontsize=8)
        ax.set(xticks=[], yticks=[])
    figure.suptitle(
        "Hypothesis audit: proxy / target / anchor\n"
        "Each tile: training Sans above, held-out Serif below; not human labels"
    )
    figure.savefig(directory / "glyphs.png", dpi=160)
    plt.close(figure)


def analyze(directory: Path = ROOT / "results") -> Json:
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    runs = [
        json.loads(path.read_text(encoding="utf-8")) for path in sorted(directory.glob("*-*.json"))
    ]
    addDiagnostics(runs, directory, manifest)
    groups = {variant: [run for run in runs if run["variant"] == variant] for variant in COLORS}
    summary = []
    for variant, selected in groups.items():
        for name in selected[0]["summary"]:
            row = {"model": variant, "slice": name, "n": selected[0]["summary"][name]["n"]}
            for metric in ("hit1", "hit5", "hit10", "mrr", "median_rank"):
                values = [run["summary"][name][metric] for run in selected]
                row.update(
                    {
                        metric: float(np.mean(values)),
                        f"{metric}_min": min(values),
                        f"{metric}_max": max(values),
                    }
                )
            summary.append(row)
    with (directory / "summary.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(summary[0]))
        writer.writeheader()
        writer.writerows(summary)
    comparisons = [
        ("more_pairs", "visual", "multiple", "visual", "single"),
        ("wrong_pair", "visual", "misleading", "visual", "multiple"),
        ("hard_negatives_edge", "hard", "unseen_edge", "visual", "unseen_edge"),
        (
            "hard_negatives_combination",
            "hard",
            "unseen_combination",
            "visual",
            "unseen_combination",
        ),
        ("correct_direction", "visual", "multiple", "visual", "reversed"),
        ("visual_vs_ids_new_target", "visual", "unseen_target", "target_id", "unseen_target"),
        ("heldout_font", "visual", "unseen_edge_font", "visual", "unseen_edge"),
        ("proxy_shuffle", "visual", "unseen_edge_proxy_shuffle", "visual", "unseen_edge"),
        ("alias_above_anchor", "visual", "unseen_edge", "visual", "anchor_only"),
        ("alias_above_wrong_alias", "visual", "unseen_edge", "visual", "wrong_alias"),
    ]
    effects = [
        {
            "comparison": label,
            "metric": metric,
            **pairedEffect(groups[a], sa, groups[b], sb, metric),
        }
        for label, a, sa, b, sb in comparisons
        for metric in ("hit5", "mrr")
    ]
    (directory / "effects.json").write_text(json.dumps(effects, indent=2), encoding="utf-8")
    makeFigures(runs, directory, manifest)
    return {"summary": summary, "effects": effects}


if __name__ == "__main__":
    analyze()
