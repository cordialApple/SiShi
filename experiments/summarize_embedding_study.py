import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean, stdev


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("run_directory", type=Path)
    args = parser.parse_args()
    rows = json.loads((args.run_directory / "results.json").read_text(encoding="utf-8"))
    groups = defaultdict(list)
    for row in rows:
        for metric, value in row["metrics"].items():
            groups[(row["task"], row["representation"], row["variant"], metric)].append(value)
    summary = [
        {
            "task": task,
            "representation": representation,
            "variant": variant,
            "metric": metric,
            "seeds": len(values),
            "mean": mean(values),
            "std": stdev(values) if len(values) > 1 else 0.0,
        }
        for (task, representation, variant, metric), values in groups.items()
    ]
    with (args.run_directory / "aggregate.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(summary[0]))
        writer.writeheader()
        writer.writerows(summary)
    selected = {
        "macro_f1",
        "balanced_accuracy",
        "test_alias_mrr",
        "test_alias_recall_at_10",
        "test_mrr",
        "first_example_mrr",
        "test_no_direction_mrr",
        "test_reversed_mrr",
    }
    for row in summary:
        if row["metric"] in selected:
            print(
                f"{row['task']:10} {row['representation']:18} {row['variant']:24} "
                f"{row['metric']:25} {row['mean']:.4f} +/- {row['std']:.4f}"
            )


if __name__ == "__main__":
    main()
