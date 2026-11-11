import importlib
import math

import pytest

torch = pytest.importorskip("torch")

study = importlib.import_module("experiments.embedding_study")


def test_outer_layout_not_nested_layout() -> None:
    assert study.layout_label("\u2ff1\u2ff0\u6728\u76ee\u5fc3") == 1
    assert study.layout_label("\u2ff0\u4ebb\u6728") == 0
    assert study.layout_label("\u2ff8\u7f8a\u5de5") == 2
    assert study.layout_label("\uff1f") is None


def test_splits_are_disjoint_reproducible_and_cover_all_rows() -> None:
    labels = [i % 3 for i in range(90)]
    splits = study.stratified_split(labels, 7)
    assert splits == study.stratified_split(labels, 7)
    assert set(splits["train"]).isdisjoint(splits["test"])
    assert set(splits["validation"]).isdisjoint(splits["test"])
    assert sorted(i for rows in splits.values() for i in rows) == list(range(90))
    assert all(set(labels[i] for i in rows) == {0, 1, 2} for rows in splits.values())


def test_rank_metrics_and_invalid_empty_input() -> None:
    metrics = study.rank_metrics([1, 2, 10])
    assert metrics["recall_at_1"] == pytest.approx(1 / 3)
    assert metrics["recall_at_5"] == pytest.approx(2 / 3)
    assert metrics["mrr"] == pytest.approx(1.6 / 3)
    with pytest.raises(ValueError):
        study.rank_metrics([])


def test_direction_changes_ranking_and_padding_is_ignored() -> None:
    features = torch.eye(2)
    slots = torch.tensor([[0, 1, 0, 1], [1, 0, 1, 0]])
    pairs = torch.tensor([[[0, 0], [1, 1], [-1, 0]], [[0, 1], [1, 0], [-1, 0]]])
    scores = study.score_queries(features, pairs, slots)
    assert scores.argmax(1).tolist() == [0, 1]
    ablated = study.score_queries(features, pairs, slots, ignore_direction=True)
    assert torch.allclose(ablated[0], ablated[1])


def test_empty_query_rejected() -> None:
    with pytest.raises(ValueError):
        study.score_queries(
            torch.eye(2), torch.tensor([[[-1, 0]]]), torch.zeros((1, 4), dtype=torch.long)
        )


def test_ambiguous_training_clues_accept_multiple_positive_targets() -> None:
    rows = [
        {"target": "A", "inputs": [["x", "top"]]},
        {"target": "B", "inputs": [["x", "top"]]},
        {"target": "C", "inputs": [["y", "top"]]},
    ]
    mask = study.positive_mask(rows, ["A", "B", "C", "D"])
    assert mask.tolist() == [
        [True, True, False, False],
        [True, True, False, False],
        [False, False, True, False],
    ]
    loss = study.multi_positive_loss(torch.zeros(3, 4), mask)
    assert float(loss) == pytest.approx((2 * math.log(2) + math.log(4)) / 3)
