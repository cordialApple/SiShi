# Shared-glyph character similarity (human ratings)

Human visual-similarity judgements on Han characters that Japanese and simplified Chinese share, filtered from the Yencken kanji-confusion data so they apply to simplified Chinese.

Rebuild with `uv run --no-sync --with pyyaml python -I scripts/build_shared_glyph_corpus.py`.

## Tiers

| Tier | Rule | Pairs |
|---|---|---|
| `codepoint_shared` | both characters in 通用规范汉字表 (Unihan `kTGH`) | 478 |
| `glyph_identical` | also byte-identical rasters in Noto Sans JP and Noto Sans SC | 112 |

`glyph_identical` is strict: Source Han Sans styles stroke endings differently per region (女, 心, 水 differ), so most shared characters fail it without any structural difference.

## Files

- `pairs.csv`: one row per pair; mean 0–4 rating and rater count per group (expert = JFL + CFL, learner = JSL + CSL, novice = non-CJK), plus JFL and CFL separately.
- `ratings_raw.csv`: 14,530 individual judgements with rater group.
- `confusables.csv`: White Rabbit flashcard distractors and pool-experiment picks (`selected` = 1 when a rater chose it).
- `stats.json`: counts and group agreement.

## Cross-language agreement (reproduced on this subset)

| Comparison | Pairs | Spearman ρ |
|---|---|---|
| Japanese L1 vs Chinese L1 | 102 | 0.59 |
| Japanese L1 vs Chinese L1, `glyph_identical` | 20 | 0.76 |
| expert vs learner | 263 | 0.30 |
| expert vs novice | 56 | 0.07 |

Fluent readers agree with each other regardless of first language; novices do not track them. This matches Yencken & Baldwin (2006).

## Licence and citation

Derived from the kanji-confusion datasets, CC BY 3.0 (<https://lars.yencken.org/datasets/kanji-confusion>). Cite:

- Yencken, L. (2010). *Orthographic support for passing the reading hurdle in Japanese.* PhD thesis, University of Melbourne.
- Yencken, L. & Baldwin, T. (2006). Modelling the orthographic neighbourhood for Japanese kanji. ICCPOL.
- Yencken, L. & Baldwin, T. (2008). Measuring and predicting orthographic associations. COLING.

This derived set is also CC BY 3.0.
