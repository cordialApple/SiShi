import argparse
import json
from pathlib import Path

import torch
from torch import nn

from experiments.embedding_study import (
    DIRECTIONS,
    ROOT,
    digest,
    encode_queries,
    prepare_data,
    ranking_details,
    score_queries,
    write_json,
)


def main():
    import mlflow

    from experiments.study_tracking import configure_tracking, verify_tracing

    parser = argparse.ArgumentParser()
    parser.add_argument("run_directory", type=Path)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--model-dir", type=Path, required=True)
    parser.add_argument(
        "--tracking-uri", default=f"sqlite:///{(ROOT / 'artifacts/mlflow/study.db').as_posix()}"
    )
    args = parser.parse_args()
    torch.set_num_threads(4)
    torch.use_deterministic_algorithms(True)
    features, manifest, slots = prepare_data(args.source, args.model_dir)
    saved_manifest = json.loads((args.run_directory / "manifest.json").read_text(encoding="utf-8"))
    for key in ("chars", "candidates", "candidate_slots", "queries"):
        if manifest[key] != saved_manifest[key]:
            raise ValueError(f"Training/replay manifest mismatch: {key}")
    challenge_path = ROOT / "experiments/user_proxy_challenges.json"
    challenge = json.loads(challenge_path.read_text(encoding="utf-8"))
    ids = {char: i for i, char in enumerate(manifest["chars"])}
    rows, unsupported = [], []
    for query in challenge["queries"]:
        missing = [char for char, _ in query["inputs"] if char not in ids]
        directions = [direction for _, direction in query["inputs"] if direction not in DIRECTIONS]
        if missing or directions or query["target"] not in manifest["candidates"]:
            unsupported.append(
                {
                    **query,
                    "missing_proxy_tokens": missing,
                    "unsupported_directions": directions,
                    "target_not_indexed": query["target"] not in manifest["candidates"],
                }
            )
        else:
            rows.append(query)
    if not rows:
        raise ValueError("No challenge queries covered by frozen representation")
    pairs = encode_queries(rows, ids)
    previous = json.loads((args.run_directory / "results.json").read_text(encoding="utf-8"))
    configure_tracking(
        args.tracking_uri, "sishi-embedding-evidence-v1", ROOT / "artifacts/mlflow/runs"
    )
    with mlflow.start_run(run_name="user-confirmed-challenges-post-training") as run:
        mlflow.set_tag("trace_preflight", verify_tracing())
        mlflow.log_metrics(
            {"supported_queries": len(rows), "unsupported_queries": len(unsupported)}
        )
        output = ROOT / "artifacts/embedding-challenges" / run.info.run_id
        output.mkdir(parents=True)
        mlflow.log_params(
            {
                "source_suite": args.run_directory.name,
                "protocol": "post-training-only",
                "challenge_sha256": digest(challenge_path),
            }
        )
        mlflow.log_artifact(str(challenge_path))
        mlflow.log_artifact(__file__, artifact_path="source")
        results = []
        for seed in sorted({row["seed"] for row in previous}):
            generator = torch.Generator().manual_seed(seed)
            representations = {
                "bert_input": features,
                "shuffled_bert_ids": features[torch.randperm(len(features), generator=generator)],
                "random_ids": torch.randn(features.shape, generator=generator),
            }
            for row in previous:
                if row["task"] != "retrieval" or row["seed"] != seed:
                    continue
                values = representations[row["representation"]]
                checkpoint_hash = None
                if row["variant"] == "learned_projection":
                    checkpoint_path = args.run_directory / row["run_id"] / "checkpoint.pt"
                    checkpoint_hash = digest(checkpoint_path)
                    checkpoint = torch.load(checkpoint_path, weights_only=True)
                    model = nn.Linear(checkpoint["input_dim"], checkpoint["output_dim"], bias=False)
                    model.load_state_dict(checkpoint["state_dict"])
                    with torch.no_grad():
                        values = model(values)
                with (
                    mlflow.start_span(name=f"{row['representation']}-{row['variant']}-{seed}"),
                    torch.no_grad(),
                ):
                    _, details = ranking_details(
                        score_queries(values, pairs, slots), rows, manifest["candidates"]
                    )
                results.append(
                    {
                        "source_run": row["run_id"],
                        "checkpoint_sha256": checkpoint_hash,
                        "seed": seed,
                        "representation": row["representation"],
                        "variant": row["variant"],
                        "queries": details,
                    }
                )
                prefix = f"{row['representation']}_{row['variant']}_seed{seed}"
                mlflow.log_metrics(
                    {f"{prefix}_{item['id']}_rank": item["rank"] for item in details}
                )
                print(
                    json.dumps(
                        {
                            "representation": row["representation"],
                            "variant": row["variant"],
                            "seed": seed,
                            "ranks": [item["rank"] for item in details],
                        }
                    ),
                    flush=True,
                )
        write_json(
            output / "results.json",
            {
                "source_suite": args.run_directory.name,
                "challenge": challenge,
                "unsupported": unsupported,
                "results": results,
            },
        )
        mlflow.log_artifacts(str(output))
        mlflow.flush_trace_async_logging()
        print(json.dumps({"run_id": run.info.run_id, "output": str(output)}), flush=True)


if __name__ == "__main__":
    main()
