import importlib
from pathlib import Path

import pytest

pytest.importorskip("torch")
pytest.importorskip("safetensors")
study = importlib.import_module("experiments.embedding_study")
ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data/raw/makemeahanzi/bddc96d41bef78427ed0e034e9f7e31d71fd1b92"
MODEL = ROOT / "data/models/bert-base-chinese/8f23c25b06e129b6c986331a13d8d025a92cf0ea"


@pytest.mark.skipif(not (MODEL / "manifest.json").exists(), reason="Pinned model not downloaded")
def test_pinned_data_coverage_and_no_target_leakage() -> None:
    features, manifest, slots = study.prepare_data(SOURCE, MODEL)
    assert features.shape == (6978, 768)
    assert slots.shape == (3256, 4)
    assert len(manifest["labels"]) == 6939
    queries = manifest["queries"]
    groups = [{r["target"] for r in queries[name]} for name in ("train", "validation", "test")]
    assert all(a.isdisjoint(b) for i, a in enumerate(groups) for b in groups[i + 1 :])
    assert len(queries["test"]) == 5
    assert {d for r in queries["test"] for _, d in r["inputs"]} == set(study.DIRECTIONS)
    assert max(len(r["inputs"]) for r in queries["train"]) == 3
    assert not any(c == "美" for r in queries["train"] for c, _ in r["inputs"])
    assert queries["first_example"] == [
        {"target": "差", "inputs": [["美", "top"], ["工", "bottom"]]}
    ]
    assert all(0 <= int(i) < len(features) for i in slots.flatten())
