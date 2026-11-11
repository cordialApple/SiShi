# Make Me a Hanzi: component EDA

Full-dataset audit, 2026-09-21. No retrieval model trained; no similarity scores invented.

## Main finding

Dataset connects **component identity, standalone glyph, contextual strokes, and layout**.
Useful training material for visual similarity. Not a human-rated fuzzy-proxy benchmark.

Component IDs are categorical labels, not distances. Unicode proximity does not imply visual
proximity. An embedding or pairwise similarity matrix can give IDs a useful neighborhood.
A two-dimensional plot can display that neighborhood, but plot distance only approximates
original embedding distance.

## Existing similarity resources

- [HomoglyphsCJK](https://github.com/dell-research-harvard/HomoglyphsCJK): released
  character-distance dictionaries for simplified/traditional Chinese, Japanese, and Korean.
  Closest verified resource here to reusable visual similarity scores.
- [Quantifying Character Similarity with Vision Transformers](https://arxiv.org/abs/2305.14672):
  contrastive training on augmented digital fonts; cosine distances between glyph representations.
  Whole-character similarity for OCR-related record linkage, not component-region proxy retrieval.
  Potential transfer to SiShi, not evidence it already solves SiShi. Component coverage and
  contextual-shape performance remain untested. No external model or pickle loaded in this EDA.
- [Wang and Keuleers, 2024](https://aclanthology.org/2024.cawl-1.8/): IDS edit-distance
  method for structural character neighbors. Useful comparison, but symbolic distance is not
  equivalent to visual resemblance. Paper demonstrates method; this audit did not verify a
  separately released ready-to-use distance matrix.

No verified ready-made dataset found here combining human-rated component resemblance,
non-canonical typed proxies, and directional target-region matching. This is a scoped search,
not evidence no such dataset exists. Semantic word embeddings are not substitutes for visual scores.

## Source and reproducibility

Source: [skishore/makemeahanzi](https://github.com/skishore/makemeahanzi/tree/bddc96d41bef78427ed0e034e9f7e31d71fd1b92).
Commit: `bddc96d41bef78427ed0e034e9f7e31d71fd1b92`.

Local raw files: `data/raw/makemeahanzi/bddc96d41bef78427ed0e034e9f7e31d71fd1b92/`.
Download manifest records SHA-256, byte sizes, commit, and retrieval time.
Script checks those source hashes before analysis. Raw data and generated artifacts are Git-ignored.

Run from repository root; script uses Python standard library only:

```powershell
.venv-experiment/Scripts/python.exe -m experiments.hanzi_eda --source data/raw/makemeahanzi/bddc96d41bef78427ed0e034e9f7e31d71fd1b92
```

Outputs: `artifacts/hanzi-eda/summary.json` and `artifacts/hanzi-eda/atlas.html`.
Source script: `experiments/hanzi_eda.py`.

## What was counted

One dictionary row and one graphics row per Unicode character. Join on `character`.
Parse each supplied IDS into a tree; count literal leaf tokens, excluding unknown marker `？`.
Do **not** recursively replace leaves using other character records. Thus 1,811 leaf IDs are
not 1,811 irreducible radicals. Example: 青 counts as one leaf inside 清, even though 青 has its
own decomposition. Repeated leaves count separately: 森 contains three 木 occurrences.

For each stroke, resolve its `matches` path into that tree. This identifies contextual
component geometry, rather than approximating a component with a rectangular crop.
Structural consistency does not establish linguistic or visual-label correctness.

## Coverage and integrity

- **9,574 dictionary rows; 9,574 graphics rows.** No duplicate keys or unmatched rows; same order.
- **112,617 strokes.** No stroke/median/match-list length mismatches.
- **9,574 IDS strings parsed.** No invalid match paths.
- **1,811 distinct known leaf IDs. All 1,811 have standalone graphics.**
- **19,475 known leaf occurrences. Every occurrence has at least one mapped stroke.**
- **110,856 strokes (98.44%) map to known leaves.** Remaining 1,761 have null mappings;
  1,525 of those occur in composite characters. Null does not automatically mean annotation error.
- **449 characters (4.69%) contain unknown decomposition tokens.** Of these, 66 have entirely
  unknown decomposition; 383 have partial decomposition. Known portions remain usable.
- Missing/empty ancillary fields: 58 definitions, 9 pinyin lists, 541 etymologies.

## Shape and layout

- Left-right roots: **6,090 (63.61%)**. Top-bottom roots: **2,212 (23.10%)**.
- Together: **86.71%**. Remaining cases include enclosing, overlapping, three-part, and unknown
  structures. A left/right-only experiment would miss important geometry.
- Supplied tree depth: median 1, maximum 4. Known leaf count: median 2, maximum 6.
- Strokes per character: median 11, 90th percentile 18, maximum 33.
- Canonical 差: `⿸羊工`; 美: `⿱羊大`. User's 美 proxy for upper region of 差 is **not** an exact
  component label in 差. Such matches need visual evidence or human judgments, not IDS equality.
- Canonical layout operators describe relations, not measured bounding boxes. Do not silently
  translate enclosing/overlapping structures into simple top/bottom halves.

Atlas highlights component-linked strokes without changing their geometry. Inspect 木 across
休, 來, 呆, 喿, 困, 宋. Same label can occupy different positions, proportions, and contexts.
Atlas also separates 水/氵, 人/亻, 心/忄, 手/扌: related forms are distinct dataset IDs.
Related identity does not guarantee equal visual similarity.

## Frequency and ambiguity

- Common leaves by occurrences: 口 521, 氵 471, 艹 435, 木 405, 扌 344, 亻 284.
- Top 20 IDs account for **24.90%** of known occurrences.
- **525 IDs (28.99%) appear in only one parent character.** Rare components have little contextual
  variety; uniformly sampling occurrences disproportionately favors common components.
- For direct leaf children of left-right/top-bottom roots: **2,961 distinct direction/component
  clues; 1,667 (56.30%) match multiple candidates**.
- Examples: left 氵 matches **465** candidates; top 艹 **418**; left 扌 **339**; left 木 **311**.

These ambiguity figures describe canonical single clues, not user-query frequencies or model
accuracy. More clues can narrow candidates, but no top-K performance measured here.

## Implications, not architecture commitments

1. We can inspect real standalone-to-context component pairs immediately. No LLM labels needed
   for this narrow identity correspondence.
2. Treat contextual instances as views of an identity, not proof every pair looks equally alike.
   Different identities can also resemble each other. Automatically making every other ID a
   hard negative could penalize the fuzzy behavior SiShi wants.
3. Keep canonical and non-canonical evaluation separate. Perfect IDS-derived retrieval can still
   fail on useful human proxies like 美 for part of 差.
4. Split by target character before generating query variants. For stronger generalization claims,
   also consider shared components/families and unseen rendering styles. This source alone does
   not establish cross-font robustness.
5. Next learning exercise: inspect atlas, choose a few plausible cross-ID resemblance pairs, then
   compare against a learned visual-neighbor resource. No need to choose final model yet.

## Licensing

Upstream [COPYING](https://github.com/skishore/makemeahanzi/blob/bddc96d41bef78427ed0e034e9f7e31d71fd1b92/COPYING)
distinguishes dictionary data (LGPL-3.0-or-later) from glyph data (Arphic Public License, derived
from Arphic PL KaitiM GB / PL UKai). Preserve notices; check redistribution obligations before
shipping glyphs or derivative datasets. This audit keeps raw data and atlas local.
