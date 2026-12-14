# Top-k resemblance audit

Question: when SiShi returns its top 10, do the suggestions actually look like the character described?
Model audited: deployed CNN retriever (`cnn-visual-seed19`, 4,000 candidates), same engine as the web app.

## Short answer

Partly. **The target and the first 2-3 results are usually genuine look-alikes; ranks 4-10 mostly are not.**
Past rank 3 the list typically honors one clue (often just the radical) or only overall stroke density.
Two bigger problems than ranking quality: the candidate pool misses 60% of common characters, and
top/bottom layouts are much weaker than left/right.

## Method

1. **Objective component check, all 6,462 held-out queries** (6 test slices). For every non-target
   top-10 neighbor: does it contain the target's real component at a clued position (from IDS
   decompositions)? Compared against 9 random candidates per query.
2. **Visual rating, 63 queries**: stratified sample from each slice (3 hits at #1, 3 at ranks 2-10,
   2 misses), plus 8 user challenge queries, the 6 README examples and the known 场 failure.
   Each query was rendered as a contact sheet (clues, target, scored top 10). Two independent raters
   (a glyph-shape examiner and an everyday-reader lens) scored every suggestion 0-3 for matching the
   clue description and 0-3 for looking like the target, plus a verdict and failure tags.
   Disagreements of a full verdict level or more than 0.8 mean score would go to a third
   adjudicator; none qualified. The sample over-represents hard cases by design, so read it for
   patterns, not rates.
3. **Pool coverage**: how many of the 3,755 most common characters (GB2312 level 1) the model can
   return at all, and the accuracy cost of adding the missing ones.

Raters agreed exactly on 82% of scores, within 1 point on 100%, and on 81% of verdicts. Both
raters are the same underlying model, so agreement overstates independence; I hand-checked
several sheets against their notes (below) and they held.

## Results

### Neighbors share a real component far more than chance, but rarely both

| Slice | n | hit@1 | hit@10 | neighbors sharing a clued component | random baseline |
| --- | --- | --- | --- | --- | --- |
| validation | 944 | 70.9% | 96.8% | 40.9% | 2.5% |
| seen target, new edge | 1,431 | 67.5% | 95.6% | 38.4% | 2.3% |
| new target, canonical | 398 | 74.9% | 96.7% | 39.9% | 2.3% |
| new target, proxy | 1,510 | 68.3% | 95.3% | 40.1% | 2.4% |
| new family, canonical | 498 | 42.6% | 80.3% | 19.9% | 1.4% |
| new family, proxy | 1,681 | 49.3% | 89.1% | 26.6% | 1.5% |

That is ~17x chance, so the model has learned components, not noise. But a neighbor that matches
*both* clues is almost nonexistent (0.0-0.1%): the tail is "right radical, any other side".
Exact-component matching undercounts true look-alikes (木/禾/礻, 日/目), which is what step 2 covers.

### Visual quality decays fast with rank

Mean clue-match score of non-target suggestions (0-3, both raters):

| Rank | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Score | 1.66 | 1.47 | 1.28 | 1.19 | 1.10 | 0.97 | 0.91 | 0.92 | 0.90 | 0.87 |

| Non-target ranks | Convincing (score ≥ 2) | No resemblance (score 0) |
| --- | --- | --- |
| 1-3 | 45% | 5% |
| 4-10 | 19% | 21% |

Verdicts over 126 ratings: 30 good, 66 mixed, 30 poor. Scores are compressed (#1 averages ~0.92,
#10 ~0.82), so the score cannot separate a real look-alike from filler.

### Layout matters a lot

| Layout | Queries | Rated poor | Rated good | Target at #1 |
| --- | --- | --- | --- | --- |
| left/right | 46 | 13% | 30% | 48% |
| top/bottom | 16 | 50% | 6% | 19% |

The pool has 3,075 left/right but only 925 top/bottom characters, so the model sees far less
top/bottom training signal, and dense stacks lose detail at 32x32.

### Failure patterns (rater tags across 126 ratings)

| Pattern | Tags | Example |
| --- | --- | --- |
| Good top few, then generic filler | 84 | 村: 村 材, then any 木-left (杉 机 林 桃) and unrelated 犰 讹 计; 寸 ignored |
| Dense texture stands in for the clue | 48 | 蓦 from 莫 + 骛: 窨 審 魯 outrank the target (#8) |
| One clue drowns the other | 47 | 情: after 情 慵, 亻-left with a dense right (傍 傭 僑); 青 dropped |
| Target missed, neighbors plausible | 21 | 场 from 土 + 勿: #58, hook shapes 佝 劬 狗 win; 扬 杨 坊 absent |
| Rare-character bias | 13 | 鼢 query: rare 戮 戥 戬 fill the tail |
| Proxy glyph itself returned | 12 | 酚 (the clue) ranks #1 above target 鼢 |
| Stated position ignored | 11 | 唉 query: left clue ignored, all ten are top/bottom stacks |

![strong case: 钅 + 令 gives 铃 with 鈴 拎 羚 neighbors](img/new_target_canonical-00335.png)

![weak tail: 木 + 寸 keeps 木 but drops 寸 after rank 2](img/readme-cun.png)

![texture over parts: 莫 + 骛 ranks 窨 審 above 蓦](img/seen_target_new_edge-00967.png)

![miss: 土 + 勿 puts 场 at rank 58](img/readme-fail-chang.png)

**Strongest:** left/right with a distinctive radical and compact right side (铃, 陧, 治, 眙, 换, 鯇),
and simplified/traditional pairs (穑/穡, 锻/鍛) which reliably appear together.

**README examples:** all six still rank the target #1, but their tails are mostly "mixed"
(e.g. 妈's neighbors match the 口 inside 码 rather than 马). Fine for the demo; don't claim the
whole list is good.

### Coverage: many common characters can never be returned

The 4,000 candidates were a random cap of 7,646 eligible two-part characters (chosen for
benchmark speed), not frequency-weighted. Only **1,502 of the 3,755 common characters (40%)** are
in the pool. Missing examples: 他 你 们 信 像 公 全 跟 眠 汤 肠 坊 粉 果 唇. In 6 of the 8 user
challenge queries the target (差 态 股 央 唉) is absent, so those "failures" were never possible.

The candidate tower embeds any glyph, so the pool can grow **without retraining**:

| Pool | Size | Common coverage | val hit@1 / hit@10 | new-target proxy | new-family proxy |
| --- | --- | --- | --- | --- | --- |
| current | 4,000 | 1,502 (40%) | 70.9 / 96.8 | 68.3 / 95.3 | 49.3 / 89.1 |
| + common two-part | 5,390 | 2,892 (77%) | 68.0 / 95.7 | 64.1 / 94.1 | 43.8 / 86.9 |
| all two-part | 7,646 | 2,892 (77%) | 61.4 / 94.1 | 60.8 / 92.3 | 38.9 / 84.5 |

Adding the common characters costs ~3-5 points hit@1 and ~1-2 points hit@10 but nearly doubles
what users can actually find. The remaining 23% are not two-part (single components, enclosures,
three-part) and need model support for more layouts.

## Recommendations (priority order)

1. **Expand the pool to common two-part characters now** (no retraining; +1,390 characters).
   Needs pinyin/definitions for the new rows from makemeahanzi.
2. **Hard negatives that share exactly one clue.** Train against same-left/different-right
   characters and vice versa (粕/柏 vs 抽, 杉/机 vs 村). Directly targets the 0% both-clue match
   and the filler tail.
3. **Slot-aware query fusion instead of mean pooling.** Concatenate per-direction embeddings or
   match each clue to the matching region of the candidate's feature map, so one strong clue
   cannot swamp the other.
4. **Render clues into their slot.** Squeeze a left clue into the left half (and so on) before
   encoding, so the encoder compares like with like; helps position-ignored and miss cases (场).
5. **Fix top/bottom weakness.** Oversample top/bottom pairs and try 48-64 px renders; dense stacks
   (審 霄 鬻) lose their parts at 32 px.
6. **Product guards.** Drop the clue glyphs themselves from results, add a frequency prior to
   counter rare-character bias, and cut the list at a score margin instead of always showing 10.
7. **Coverage of other layouts** (⿸ ⿺ ⿴, three-part) and multiple decompositions per character
   (桌 is 卓 + 木 in the data, so 日 + 木 cannot reach it).

## Reproduce

```powershell
.venv\Scripts\python -m scripts.audit_topk
.venv\Scripts\python -m scripts.audit_pool_coverage
```

Contact sheets, `manifest.json`, `structural_metrics.json`, `pool_coverage.json`, rater output
(`ratings.json`) and the rater synthesis land in `artifacts/topk-audit/` (gitignored).
