import random

import numpy as np
import pytest
from experiments.scaled_benchmark import (
    UNKNOWN,
    Json,
    Targets,
    buildBenchmark,
    chooseSiblings,
    consistentCandidates,
    indexSlots,
    pairedBootstrap,
    parseEligible,
    queriesBySlice,
    restrictRenderable,
    signature,
)


def syntheticRows() -> list[dict[str, str]]:
    rows = []
    code = 0x4E00
    for layout, base, size in (("⿰", 0x9000, 12), ("⿱", 0x9100, 8)):
        firsts = [chr(base + i) for i in range(size)]
        seconds = [chr(base + 0x40 + i) for i in range(size)]
        for i, first in enumerate(firsts):
            for j, second in enumerate(seconds):
                if (i * 7 + j * 3) % 5 < 3:
                    rows.append({"character": chr(code), "decomposition": layout + first + second})
                    code += 1
    return rows


def syntheticTargets() -> Targets:
    return parseEligible(syntheticRows())


def benchmark(seed: int = 3) -> Json:
    return buildBenchmark(syntheticTargets(), seed, familyFraction=0.12, maxFamilyShare=0.1)


def test_parse_eligible_keeps_only_two_part_known_layouts() -> None:
    rows = [
        {"character": "林", "decomposition": "⿰木木"},
        {"character": "早", "decomposition": "⿱日十"},
        {"character": "x", "decomposition": "⿰" + UNKNOWN + "口"},
        {"character": "y", "decomposition": "⿲口口口"},
        {"character": "z", "decomposition": "⿰口⿱口口"},
        {"character": "口", "decomposition": "⿰口木"},
        {"character": "w", "decomposition": "⿴口木"},
        {"character": "v"},
    ]
    targets = parseEligible(rows)
    assert targets == {
        "林": (("木", "left"), ("木", "right")),
        "早": (("日", "top"), ("十", "bottom")),
    }
    assert restrictRenderable(targets, {"林", "木", "早", "日"}) == {"林": targets["林"]}


def test_siblings_share_component_and_direction() -> None:
    targets = syntheticTargets()
    index = indexSlots(targets)
    rng = random.Random(1)
    checked = 0
    for target, slots in targets.items():
        for slot in slots:
            siblings = chooseSiblings(target, slot, index, set(targets), 2, rng)
            assert len(siblings) <= 2
            assert len(set(siblings)) == len(siblings)
            for sibling in siblings:
                assert sibling != target
                assert slot in targets[sibling]
                checked += 1
    assert checked > 0


def test_split_invariants() -> None:
    bench = benchmark()
    targets = {t: tuple(tuple(s) for s in v["slots"]) for t, v in bench["targets"].items()}
    splits = {name: set(members) for name, members in bench["splits"].items()}
    names = list(splits)
    for i, a in enumerate(names):
        for b in names[i + 1 :]:
            assert splits[a].isdisjoint(splits[b])
    assert set().union(*splits.values()) == set(bench["candidates"])
    families = {(glyph, direction) for glyph, direction, _ in bench["families"]}
    assert families
    assert 0 < len(splits["family"]) < len(bench["candidates"]) / 3
    for target in splits["train"] | splits["validation"] | splits["test_target"]:
        assert families.isdisjoint(targets[target])
    for target in splits["family"]:
        assert families.intersection(targets[target])
    grouped = queriesBySlice(bench)
    training = grouped["train"]
    assert {row["target"] for row in training} <= splits["train"]
    assert {row["sibling"] for row in training if row["kind"] == "proxy"} <= splits["train"]
    assert all(families.isdisjoint(map(tuple, row["inputs"])) for row in training)
    trainEdges = {
        (row["target"], row["sibling"], next(d for g, d in row["inputs"] if g == row["sibling"]))
        for row in training
        if row["kind"] == "proxy"
    }
    trainPairs = {(t, s) for t, s, _ in trainEdges}
    trainSignatures = {signature(row) for row in training}
    assert grouped["seen_target_new_edge"]
    for row in grouped["seen_target_new_edge"]:
        direction = next(d for g, d in row["inputs"] if g == row["sibling"])
        assert (row["target"], row["sibling"], direction) not in trainEdges
        assert (row["target"], row["sibling"]) not in trainPairs
        assert row["target"] in splits["train"]
    trainSlots = {slot for target in splits["train"] for slot in targets[target]}
    trainGlyphs = {glyph for row in training for glyph, _ in row["inputs"]}
    owners = {
        "validation": "validation",
        "new_target_canonical": "test_target",
        "new_target_proxy": "test_target",
        "new_target_proxy_font": "test_target",
        "new_family_canonical": "family",
        "new_family_proxy": "family",
    }
    for slice, owner in owners.items():
        assert grouped[slice]
        for row in grouped[slice]:
            assert row["target"] in splits[owner]
            assert row["target"] not in trainGlyphs
            assert signature(row) not in trainSignatures
            assert len(row["inputs"]) == 2
            assert row["target"] not in {glyph for glyph, _ in row["inputs"]}
            assert row["consistent_candidates"] >= 1
            if owner != "family":
                assert set(targets[row["target"]]) <= trainSlots
                assert families.isdisjoint(map(tuple, row["inputs"]))
                assert row["sibling"] not in splits["family"]
    for row in grouped["new_family_proxy"]:
        assert row["sibling"] != row["target"]
    font = grouped["new_target_proxy_font"]
    assert [r["inputs"] for r in font] == [r["inputs"] for r in grouped["new_target_proxy"]]
    ids = [row["id"] for row in bench["queries"]]
    assert len(ids) == len(set(ids))


def test_benchmark_is_deterministic_for_split_seed() -> None:
    assert benchmark(3) == benchmark(3)
    assert benchmark(3)["splits"] != benchmark(4)["splits"]


def test_paired_bootstrap() -> None:
    constant = pairedBootstrap(np.full(20, 0.25), resamples=2000, seed=1)
    assert constant["difference"] == pytest.approx(0.25)
    assert constant["low"] == pytest.approx(0.25)
    assert constant["high"] == pytest.approx(0.25)
    values = np.random.default_rng(0).normal(0.1, 0.2, 400)
    result = pairedBootstrap(values, resamples=4000, seed=2)
    assert result["targets"] == 400
    assert result["low"] < values.mean() < result["high"]
    assert result["high"] - result["low"] == pytest.approx(3.92 * values.std() / 20, rel=0.15)
    assert pairedBootstrap(values, resamples=4000, seed=2) == result


def test_training_masks_use_only_train_candidates() -> None:
    pytest.importorskip("torch", reason="install experiment dependency group")
    from experiments.scaled_benchmark import buildMasks, encodePairs

    rows = [
        {"target": "a", "inputs": [["x", "left"], ["y", "right"]]},
        {"target": "b", "inputs": [["y", "right"], ["x", "left"]]},
        {"target": "c", "inputs": [["x", "top"]]},
    ]
    positives, allowed = buildMasks(rows, ["a", "b", "c"])
    assert positives.tolist() == [
        [True, True, False],
        [True, True, False],
        [False, False, True],
    ]
    assert (allowed == ~positives).all()
    pairs = encodePairs(rows, {"x": 0, "y": 1})
    assert pairs[2].tolist() == [[0, 0], [-1, 0]]
    bench = benchmark()
    grouped = queriesBySlice(bench)
    _, trainAllowed = buildMasks(grouped["train"], bench["splits"]["train"])
    assert trainAllowed.shape[1] == len(bench["splits"]["train"])


def test_consistent_candidates_expand_sibling_clues_only() -> None:
    targets: Targets = {
        "T": (("A", "left"), ("B", "right")),
        "U": (("A", "left"), ("C", "right")),
        "S": (("A", "left"), ("D", "right")),
        "V": (("E", "left"), ("B", "right")),
        "W": (("S", "left"), ("B", "right")),
    }
    index = indexSlots(targets)
    proxy = {"inputs": [["S", "left"], ["B", "right"]], "sibling": "S"}
    assert consistentCandidates(proxy, targets, index) == {"T", "W"}
    canonical = {"inputs": [["S", "left"], ["B", "right"]], "sibling": None}
    assert consistentCandidates(canonical, targets, index) == {"W"}
    single = {"inputs": [["A", "left"]], "sibling": None}
    assert consistentCandidates(single, targets, index) == {"T", "U", "S"}
    assert consistentCandidates({"inputs": [["A", "top"]]}, targets, index) == set()
    bench = benchmark()
    synthetic = syntheticTargets()
    syntheticIndex = indexSlots(synthetic)
    for row in bench["queries"]:
        assert row["target"] in consistentCandidates(row, synthetic, syntheticIndex)


def test_mixed_negatives_match_pilot_selection() -> None:
    torch = pytest.importorskip("torch", reason="install experiment dependency group")
    from experiments.proxy_lab import selectNegatives
    from experiments.scaled_benchmark import selectMixedNegatives

    scores = torch.randn(6, 40, generator=torch.Generator().manual_seed(0))
    allowed = torch.rand(6, 40, generator=torch.Generator().manual_seed(1)) > 0.3
    for hard, hardCount in ((False, 0), (True, 4)):
        pilot = selectNegatives(scores, allowed, 8, hard, torch.Generator().manual_seed(2))
        mixed = selectMixedNegatives(
            scores, allowed, 8, hardCount, torch.Generator().manual_seed(2)
        )
        assert torch.equal(pilot, mixed)
    quarter = selectMixedNegatives(scores, allowed, 8, 2, torch.Generator().manual_seed(3))
    assert all(
        allowed[i, quarter[i]].all() and len(set(quarter[i].tolist())) == 8 for i in range(6)
    )
