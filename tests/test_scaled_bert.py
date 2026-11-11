import pytest
from experiments.scaled_benchmark import Json, buildBenchmark, parseEligible, queriesBySlice
from experiments.scaled_bert import isCovered, restrictCoverage, sliceCounts
from tests.test_scaled_benchmark import syntheticRows


def toyBenchmark() -> Json:
    return {
        "candidates": ["A", "B", "C"],
        "targets": {
            "A": {"slots": [["x", "left"], ["y", "right"]], "split": "train"},
            "B": {"slots": [["x", "top"], ["z", "bottom"]], "split": "validation"},
            "C": {"slots": [["w", "left"], ["y", "right"]], "split": "test_target"},
        },
        "splits": {"train": ["A"], "validation": ["B"], "test_target": ["C"], "family": []},
        "queries": [
            {
                "id": "t0",
                "slice": "train",
                "target": "A",
                "inputs": [["x", "left"], ["y", "right"]],
            },
            {
                "id": "v0",
                "slice": "validation",
                "target": "B",
                "inputs": [["x", "top"], ["z", "bottom"]],
            },
            {
                "id": "c0",
                "slice": "new_target_canonical",
                "target": "C",
                "inputs": [["w", "left"], ["y", "right"]],
            },
            {
                "id": "c1",
                "slice": "new_target_canonical",
                "target": "C",
                "inputs": [["A", "left"], ["y", "right"]],
            },
        ],
    }


def test_coverage_filter_drops_queries_with_uncovered_target_or_clue() -> None:
    covered = restrictCoverage(toyBenchmark(), {"A", "C", "x", "y", "z"})
    assert covered["candidates"] == ["A", "C"]
    assert covered["splits"]["validation"] == []
    assert set(covered["targets"]) == {"A", "C"}
    assert [row["id"] for row in covered["queries"]] == ["t0", "c1"]
    assert covered["query_counts"] == {"new_target_canonical": 1, "train": 1}
    assert sliceCounts(covered)["new_target_canonical"] == {"queries": 1, "targets": 1}


def test_restricted_training_masks_exclude_heldout_targets() -> None:
    pytest.importorskip("torch", reason="install experiment dependency group")
    from experiments.scaled_benchmark import buildMasks

    bench = buildBenchmark(parseEligible(syntheticRows()), 3, maxFamilyShare=0.1)
    glyphs = sorted(
        {g for row in bench["queries"] for g, _ in row["inputs"]} | set(bench["candidates"])
    )
    vocabulary = set(glyphs[::3]) | set(bench["candidates"][1::2])
    covered = restrictCoverage(bench, vocabulary)
    heldout = {t for name in ("validation", "test_target", "family") for t in bench["splits"][name]}
    train = covered["splits"]["train"]
    rows = queriesBySlice(covered)["train"]
    assert rows and set(train).isdisjoint(heldout)
    assert {row["target"] for row in rows} <= set(train)
    positives, allowed = buildMasks(rows, train)
    assert positives.shape == allowed.shape == (len(rows), len(train))
    assert positives.any(1).all()
    assert all(isCovered(row, vocabulary) for row in covered["queries"])


def test_shuffled_and_random_providers_are_deterministic_and_differ() -> None:
    torch = pytest.importorskip("torch", reason="install experiment dependency group")
    from experiments.scaled_bert import buildProvider

    table = torch.randn((50, 16), generator=torch.Generator().manual_seed(0)) * 3 + 1
    for kind in ("shuffled", "random"):
        first, second = buildProvider(table, kind, 11), buildProvider(table, kind, 11)
        assert torch.equal(first, second)
        assert not torch.equal(first, table)
        assert not torch.equal(first, buildProvider(table, kind, 12))
        assert first.shape == table.shape
    shuffled = buildProvider(table, "shuffled", 11)
    assert sorted(map(tuple, shuffled.tolist())) == sorted(map(tuple, table.tolist()))
    noise = buildProvider(table, "random", 11)
    assert torch.allclose(noise.std(0), table.std(0), rtol=0.5)
    with pytest.raises(ValueError):
        buildProvider(table, "other", 1)


def test_pixel_compose_places_each_clue_in_its_half() -> None:
    torch = pytest.importorskip("torch", reason="install experiment dependency group")
    from experiments.scaled_benchmark import encodePairs
    from experiments.scaled_bert import composeQueries, pixelScorer, placeHalves

    images = torch.ones((2, 1, 32, 32))
    images[1] *= 0.5
    index = {"a": 0, "b": 1}
    rows = [
        {"inputs": [["a", "left"], ["b", "right"]]},
        {"inputs": [["a", "bottom"], ["b", "top"]]},
        {"inputs": [["b", "right"]]},
    ]
    placed = placeHalves(images)
    composite = composeQueries(placed, encodePairs(rows, index)).reshape(3, 32, 32)
    assert torch.all(composite[0, :, :16] == 1) and torch.all(composite[0, :, 16:] == 0.5)
    assert torch.all(composite[1, 16:] == 1) and torch.all(composite[1, :16] == 0.5)
    assert torch.all(composite[2, :, :16] == 0) and torch.all(composite[2, :, 16:] == 0.5)
    again = composeQueries(placeHalves(images), encodePairs(rows, index)).reshape(3, 32, 32)
    assert torch.equal(composite, again)
    glyph = torch.zeros((3, 1, 32, 32))
    glyph[0, 0, :, :16] = 1
    glyph[1, 0, :, 16:] = 1
    glyph[2, 0, :, :] = 1
    score = pixelScorer(glyph, {"L": 0, "R": 1, "F": 2}, ["L", "R", "F"])
    scores = score([{"inputs": [["F", "left"]]}, {"inputs": [["F", "right"]]}])
    assert scores.argmax(1).tolist() == [0, 1]


def test_slot_raw_ranks_exact_canonical_match_first() -> None:
    torch = pytest.importorskip("torch", reason="install experiment dependency group")
    from experiments.scaled_bert import rankRows, slotScorer

    glyphs = ["x", "y", "z", "w"]
    table = torch.eye(4) + 0.1
    targets = {
        "A": {"slots": [["x", "left"], ["y", "right"]]},
        "B": {"slots": [["x", "left"], ["z", "right"]]},
        "C": {"slots": [["w", "top"], ["y", "bottom"]]},
        "D": {"slots": [["q", "left"], ["y", "right"]]},
    }
    candidates = ["B", "C", "D", "A"]
    score = slotScorer(table, {g: i for i, g in enumerate(glyphs)}, targets, candidates)
    rows = [
        {"id": "0", "target": "A", "inputs": [["x", "left"], ["y", "right"]]},
        {"id": "1", "target": "C", "inputs": [["w", "top"], ["y", "bottom"]]},
    ]
    ranked = rankRows(score, rows, candidates)
    assert [row["rank"] for row in ranked] == [1, 1]
    assert ranked[0]["top10"][0] == "A"
    assert score(rows)[0, 2] < score(rows)[0, 3]


def test_bert_encoder_keeps_candidate_tower_on_own_embedding() -> None:
    torch = pytest.importorskip("torch", reason="install experiment dependency group")
    from experiments.proxy_lab import Retriever
    from experiments.scaled_bert import BERT_WIDTH, candidateTowerIsolated, withBertEncoder

    torch.manual_seed(0)
    model = withBertEncoder(Retriever(5, "visual"))
    table = torch.randn((6, BERT_WIDTH))
    assert model.encodeGlyph(table).shape == (6, 64)
    assert candidateTowerIsolated(model, table, 2)
