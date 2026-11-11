"""Audit Make Me a Hanzi without training a retrieval model."""

import argparse
import hashlib
import html
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

ARITY = {chr(code): (3 if code in (0x2FF2, 0x2FF3) else 2) for code in range(0x2FF0, 0x2FFC)}
UNKNOWN = "\uff1f"


def parse_ids(sequence):
    nodes = {}
    cursor = 0

    def visit(path):
        nonlocal cursor
        if cursor >= len(sequence):
            raise ValueError("Incomplete IDS")
        token = sequence[cursor]
        cursor += 1
        nodes[path] = token
        for child in range(ARITY.get(token, 0)):
            visit((*path, child))

    visit(())
    if cursor != len(sequence):
        raise ValueError("Trailing IDS tokens")
    return nodes


def describe(values):
    ordered = sorted(values)
    return {
        "min": ordered[0],
        "median": median(ordered),
        "p90_nearest_rank": ordered[(9 * len(ordered) + 9) // 10 - 1],
        "max": ordered[-1],
    }


def load_rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def analyze(source):
    dictionary = load_rows(source / "dictionary.txt")
    graphics = load_rows(source / "graphics.txt")
    glyphs = {row["character"]: row for row in graphics}
    records = {row["character"]: row for row in dictionary}
    counts = Counter()
    roots = Counter()
    frequencies = Counter()
    parents = defaultdict(set)
    clues = defaultdict(set)
    instances = defaultdict(list)
    anomalies = defaultdict(list)
    depths, leaf_counts, strokes = [], [], []
    missing = Counter()
    for row in dictionary:
        char = row["character"]
        for field in ("definition", "pinyin", "decomposition", "radical", "matches", "etymology"):
            if not row.get(field):
                missing[field] += 1
        sequence = row["decomposition"]
        counts["unknown_entire_decomposition"] += sequence == UNKNOWN
        counts["contains_unknown"] += UNKNOWN in sequence
        try:
            nodes = parse_ids(sequence)
        except ValueError:
            anomalies["parse_failures"].append(char)
            continue
        root = nodes[()]
        is_composite = root in ARITY
        roots[root if is_composite else "atomic_or_unknown"] += 1
        leaves = {p: t for p, t in nodes.items() if t not in ARITY and t != UNKNOWN}
        counts["composite_characters"] += is_composite
        depths.append(max(map(len, nodes)))
        leaf_counts.append(len(leaves))
        frequencies.update(leaves.values())
        for token in set(leaves.values()):
            parents[token].add(char)
        if root in ("\u2ff0", "\u2ff1"):
            directions = ("left", "right") if root == "\u2ff0" else ("top", "bottom")
            for index, direction in enumerate(directions):
                if (index,) in leaves:
                    clues[f"{direction}:{leaves[(index,)]}"].add(char)
        if char not in glyphs:
            continue
        glyph = glyphs[char]
        matches = row.get("matches", [])
        strokes.append(len(glyph["strokes"]))
        if not len(matches) == len(glyph["strokes"]) == len(glyph["medians"]):
            anomalies["stroke_length_mismatches"].append(char)
        mapped = defaultdict(list)
        for index, match in enumerate(matches):
            counts["stroke_slots"] += 1
            if match is None:
                counts["null_matches"] += 1
                counts["null_matches_composite"] += is_composite
                continue
            path = tuple(match)
            if path not in nodes:
                anomalies["invalid_match_paths"].append([char, index, match])
            elif path not in leaves:
                counts["matches_to_unknown_or_internal"] += 1
            else:
                counts["known_leaf_mapped_strokes"] += 1
                mapped[path].append(index)
        for path, token in leaves.items():
            counts["known_leaf_occurrences"] += 1
            if path in mapped:
                instances[token].append((char, mapped[path]))
            else:
                counts["leaf_occurrences_without_strokes"] += 1
    summary = {
        "source_manifest": json.loads((source / "manifest.json").read_text(encoding="utf-8-sig")),
        "dictionary_rows": len(dictionary),
        "graphics_rows": len(graphics),
        "duplicate_dictionary_keys": len(dictionary) - len(records),
        "duplicate_graphics_keys": len(graphics) - len(glyphs),
        "dictionary_only": sorted(records.keys() - glyphs.keys()),
        "graphics_only": sorted(glyphs.keys() - records.keys()),
        "same_row_order": [r["character"] for r in dictionary]
        == [r["character"] for r in graphics],
        "missing_or_empty_fields": missing,
        "counts": counts,
        "root_layouts": roots,
        "tree_depth": describe(depths),
        "known_leaves_per_character": describe(leaf_counts),
        "strokes_per_character": describe(strokes),
        "unique_leaf_ids": len(frequencies),
        "leaf_ids_with_standalone_graphics": len(frequencies.keys() & glyphs.keys()),
        "leaf_ids_without_standalone_graphics": sorted(frequencies.keys() - glyphs.keys()),
        "leaf_ids_in_one_parent_only": sum(len(v) == 1 for v in parents.values()),
        "top20_share_leaf_occurrences": sum(n for _, n in frequencies.most_common(20))
        / sum(frequencies.values()),
        "components": [
            {
                "id": t,
                "occurrences": n,
                "parents": len(parents[t]),
                "mapped_instances": len(instances[t]),
            }
            for t, n in frequencies.most_common()
        ],
        "single_clue_scope": "Direct leaf children of root left-right / top-bottom only",
        "single_clue_groups": len(clues),
        "ambiguous_single_clue_groups": sum(len(v) > 1 for v in clues.values()),
        "largest_clue_groups": [
            {"clue": c, "candidates": len(v), "examples": sorted(v)[:12]}
            for c, v in sorted(clues.items(), key=lambda x: -len(x[1]))[:20]
        ],
        "anomalies": anomalies,
        "example_decompositions": {c: records[c]["decomposition"] for c in "差美工清情晴休体林森"},
    }
    return summary, glyphs, records, instances


def svg(glyph, selected=None):
    paths = []
    for i, path in enumerate(glyph["strokes"]):
        if selected is None:
            color = "#252b30"
        elif i in selected:
            color = "#147d78"
        else:
            color = "#d5d1c7"
        paths.append(f'<path fill="{color}" d="{html.escape(path, quote=True)}"/>')
    return (
        '<svg viewBox="0 0 1024 1024"><g transform="scale(1,-1) translate(0,-900)">'
        + "".join(paths)
        + "</g></svg>"
    )


def write_atlas(output, summary, glyphs, records, instances):
    cards = []
    for token in "木水氵人亻心忄手扌工青":
        samples = instances[token][:6]
        figures = []
        if token in glyphs:
            figures.append(
                f"<figure>{svg(glyphs[token])}<figcaption>{token} standalone</figcaption></figure>"
            )
        for char, indices in samples:
            figures.append(
                f"<figure>{svg(glyphs[char], indices)}<figcaption>{char} / "
                f"{html.escape(records[char]['decomposition'])}</figcaption></figure>"
            )
        cards.append(
            f'<section><h2>{token}: same label, contextual shapes</h2><div class="strip">'
            f"{''.join(figures)}</div></section>"
        )
    examples = "".join(
        f"<figure>{svg(glyphs[c])}<figcaption>{c}: "
        f"{records[c]['decomposition']}</figcaption></figure>"
        for c in "美差工"
    )
    roots = "".join(
        f"<li>{html.escape(k)}: {v:,}</li>" for k, v in summary["root_layouts"].most_common()
    )
    page = (
        '<!doctype html><html lang="en"><meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        "<title>SiShi / component atlas</title>\n"
        "<style>body{margin:40px auto;padding:0 24px;max-width:1100px;"
        "background:#f6f2e9;color:#252b30;font:18px Georgia,serif}"
        "h1{font-size:42px}section{border-top:1px solid #c9c1b2;margin-top:28px}"
        ".strip{display:flex;flex-wrap:wrap}figure{width:125px;margin:10px}"
        "svg{width:125px;height:125px}figcaption{font-size:14px}"
        "a{color:#147d78}p{max-width:850px;line-height:1.5}</style>\n"
        f"<h1>Labels are not shapes.</h1><p>{summary['dictionary_rows']:,} characters. "
        f"{summary['unique_leaf_ids']:,} known leaf IDs.\n"
        "Teal: strokes linked to selected component. Gray: surrounding character. "
        "Original geometry preserved, no crop normalization.</p>\n"
        f'<h2>Proxy need not equal component</h2><div class="strip">{examples}</div>\n'
        "<p>Compare 美 with upper region of 差. Dataset gives canonical decomposition, "
        "not a human judgment that this proxy works.</p>\n"
        f"{''.join(cards)}<section><h2>Root layouts</h2><ul>{roots}</ul></section>\n"
        "<p>Examples: first six mapped occurrences in source order, "
        "not random samples or similarity ranking.\n"
        f"Known leaves mean literal non-operator tokens excluding {UNKNOWN}. "
        "No recursive expansion through other dictionary records.</p>\n"
        '<p>Source: <a href="https://github.com/skishore/makemeahanzi/tree/'
        f'{summary["source_manifest"]["commit"]}">Make Me a Hanzi</a>.\n'
        "Dictionary: LGPL-3.0-or-later. Glyphs: Arphic Public License; "
        "derived from Arphic PL KaitiM GB / PL UKai.\n"
        "Original source and license notices retained under data/raw/makemeahanzi. "
        "Local research artifact, not bundled application assets.</p></html>"
    )
    (output / "atlas.html").write_text(page, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("artifacts/hanzi-eda"))
    args = parser.parse_args()
    manifest = json.loads((args.source / "manifest.json").read_text(encoding="utf-8-sig"))
    for item in manifest["files"]:
        actual = hashlib.sha256((args.source / item["name"]).read_bytes()).hexdigest()
        if actual != item["sha256"].lower():
            raise ValueError(f"Source checksum mismatch: {item['name']}")
    summary, glyphs, records, instances = analyze(args.source)
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    write_atlas(args.output, summary, glyphs, records, instances)
    print(
        json.dumps(
            {k: v for k, v in summary.items() if k not in ("components", "source_manifest")},
            ensure_ascii=True,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
