from pathlib import Path

import pytest

pytest.importorskip("torch", reason="install experiment dependency group")


def test_splits_exclude_targets_and_proxy_edges() -> None:
    from experiments.proxy_lab import buildRecords, loadCorpus

    corpus = loadCorpus()
    records = buildRecords(corpus)
    train = records["train"]
    edges = {(q["target"], *p) for q in train for p in q["inputs"]}
    signatures = {tuple(sorted(q["inputs"])) for q in train}
    targets = {q["target"] for q in train}
    assert len(corpus["candidates"]) == 96
    assert len(targets) == 18
    for query in records["unseen_edge"]:
        assert (query["target"], *query["inputs"][0]) not in edges
        assert query["target"] in targets
    for query in records["unseen_combination"]:
        assert all((query["target"], *p) in edges for p in query["inputs"])
        assert tuple(sorted(query["inputs"])) not in signatures
    assert targets.isdisjoint(q["target"] for q in records["unseen_target"])
    trainGlyphs = {p[0] for q in train for p in q["inputs"]}
    assert all(p[0] in trainGlyphs for q in records["unseen_target"] for p in q["inputs"])


def test_rank_ties_use_candidate_order() -> None:
    import torch
    from experiments.proxy_lab import rankTargets

    assert rankTargets(torch.tensor([[1.0, 1.0, 0.0]]), [1]).tolist() == [2]
    assert rankTargets(torch.tensor([[0.0, 1.0, 2.0]]), [2]).tolist() == [1]


def test_query_pooling_and_direction_binding() -> None:
    import torch
    from experiments.proxy_lab import Retriever

    torch.manual_seed(1)
    model = Retriever(8)
    features = torch.randn(5, 64)
    pairs = torch.tensor([[[0, 0], [1, 1], [-1, 0]]])
    result = model.encodeQuery(features, pairs)
    assert torch.allclose(result, model.encodeQuery(features, pairs[:, [1, 0, 2]]))
    reversedPairs = pairs.clone()
    reversedPairs[:, :2, 1] = reversedPairs[:, :2, 1].flip(1)
    assert not torch.allclose(result, model.encodeQuery(features, reversedPairs))
    blind = Retriever(8, "no_direction")
    assert torch.allclose(
        blind.encodeQuery(features, pairs), blind.encodeQuery(features, reversedPairs)
    )
    blank = pairs.clone()
    blank[:, :, 0] = -1
    with pytest.raises(ValueError, match="at least one pair"):
        model.encodeQuery(features, blank)


def test_hard_negatives_exclude_other_positives_and_holdouts() -> None:
    import torch
    from experiments.proxy_lab import selectNegatives

    scores = torch.arange(12, dtype=torch.float32).reshape(2, 6)
    allowed = torch.tensor([[False, False, True, True, True, False]] * 2)
    picked = selectNegatives(scores, allowed, 2, True, torch.Generator().manual_seed(1))
    assert allowed.gather(1, picked).all()
    assert (picked[:, 0] == 4).all()
    assert all(len(set(row)) == 2 for row in picked.tolist())
    with pytest.raises(ValueError, match="not enough distinct negatives"):
        selectNegatives(scores, allowed, 4, False, torch.Generator())


def test_render_and_training_gradient() -> None:
    import torch
    from experiments.proxy_lab import Retriever, renderGlyphs

    font = Path("C:/Windows/Fonts/NotoSansSC-VF.ttf")
    if not font.exists():
        pytest.skip("pilot font unavailable")
    images = renderGlyphs(["美", "工", "差"], font)
    assert images.shape == (3, 1, 32, 32)
    assert 0 <= images.min() < images.max() <= 1
    model = Retriever(3)
    features = model.encodeGlyph(images)
    query = model.encodeQuery(features, torch.tensor([[[0, 0], [1, 1]]]))
    candidates = model.encodeCandidate(features, torch.arange(3))
    loss = -(query @ candidates.T)[0, 2]
    loss.backward()
    assert model.direction.weight.grad is not None
    assert model.encoder[0].weight.grad is not None


def test_training_masks_keep_all_known_positives() -> None:
    from experiments.proxy_lab import buildTrainingMasks

    rows = [{"inputs": [("羊", "top")], "target": glyph} for glyph in ("差", "羞")]
    positives, allowed = buildTrainingMasks(rows, ["差", "羞", "羔", "木"], {"羔"})
    assert positives.tolist() == [[True, True, False, False]] * 2
    assert allowed.tolist() == [[False, False, False, True]] * 2


def test_complete_small_run_writes_replayable_results(tmp_path: Path) -> None:
    import json

    from experiments.analyze import analyze
    from experiments.proxy_lab import FONT_NAMES, runExperiment

    fontDirectory = Path("C:/Windows/Fonts")
    if not all((fontDirectory / name).exists() for name in FONT_NAMES):
        pytest.skip("pilot fonts unavailable")
    runExperiment(tmp_path, fontDirectory, 2, [7])
    report = analyze(tmp_path)
    assert len(report["effects"]) == 20
    assert (tmp_path / "comparison.png").stat().st_size > 1000
    run = json.loads((tmp_path / "visual-7.json").read_text(encoding="utf-8"))
    assert len(run["history"]) == 3
    assert run["history"][2]["loss"] < run["history"][1]["loss"]
    assert len(run["results"]["unseen_target"]) == 3
    assert all(len(set(row["ranking"])) == 96 for row in run["results"]["multiple"])


def test_paired_intervals_preserve_target_cluster() -> None:
    from experiments.analyze import pairedEffect

    left = [
        {"seed": seed, "results": {"a": [{"target": "木", "rank": 1}, {"target": "工", "rank": 9}]}}
        for seed in (1, 2, 3)
    ]
    right = [
        {"seed": seed, "results": {"b": [{"target": "木", "rank": 9}, {"target": "工", "rank": 1}]}}
        for seed in (1, 2, 3)
    ]
    result = pairedEffect(left, "a", right, "b", "hit5")
    assert result["targets"] == 2
    assert result["difference"] == 0
    assert result["low"] == -1
    assert result["high"] == 1
