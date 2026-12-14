# Can Japanese kanji similarity judgments serve as ground truth for SiShi?

Date: 2026-12-13. Evidence rank: human empirical > standards/expert > own reasoning.
Tags: [verified: URL] = read in source; [partly: URL] = secondary citation, snippet, or non-peer-reviewed count; [unverified] = not confirmed.

## 1. Shape overlap: jōyō kanji vs simplified Chinese

**Inventories.** Unihan `kJoyoKanji` marks the 2010 jōyō table, 2,136 ideographs; `kTGH` marks 通用规范汉字表 (2013), 8,105 ideographs in levels 3,500 / 3,000 / 1,605. [verified: https://www.unicode.org/reports/tr38/]

**Published counts.** No peer-reviewed count of "jōyō kanji identical in form to PRC simplified" was found. Closest sources:

- A non-peer-reviewed but method-explicit count (Unihan 18.0 + jōyō list + KANJIDIC2 variants, manually checked): of 2,136 jōyō, 1,280 share a code point with both simplified and traditional, 114 with simplified only, 498 with traditional only, 232 are Japan-specific forms of a Chinese character, 12 have no everyday Chinese counterpart. So **1,394 / 2,136 (65%) share a code point with 通用规范**; 742 (35%) do not. [partly: https://www.saymei.app/guides/chinese-vs-japanese]
- Japan simplified 367 jōyō characters (17.18% of the list); PRC's 1986 table has 2,235 simplified characters. The thesis gives no identical-form count. [verified: https://ddd.uab.cat/pub/tfg/2019/tfg_169583/TFG_2018-19_FTI_IbernFernandez.pdf]
- Wikipedia: "About 30% of the simplified Chinese characters match the Japanese shinjitai"; categories (same in both 万/画/昼; Japan-only 予/氷/巣; PRC-only 业/东/岛; different in both 両-两, 悪-恶, 単-单), no per-category counts, lists not exhaustive. [partly: https://en.wikipedia.org/wiki/Differences_between_Shinjitai_and_Simplified_characters]
- A 2025 paper reportedly finds only ~4% of simplified forms identical to Japanese counterparts; page blocked, base unclear. [unverified: https://www.researchgate.net/publication/394254059]

**(a) Han unification / locale glyphs.** Same code point, different regional glyph; a font must select by language. Wikipedia's example table has 28 characters including 直 骨 角 令 次 刃 入 化 海. No published count of JP-vs-SC differing code points was found. [verified: https://en.wikipedia.org/wiki/Han_unification] A proxy from the JP-vs-Korean comparison: of 2,129 jōyō (kokuji excluded), 520 (just under 25%) differ from Korean standard forms, and **154 of those are same-stroke-count forms that change only when the font switches** (the 刃-type class). JP-vs-SC will differ in membership, but the order of magnitude (several percent of jōyō) is plausible. [verified: https://www.jstage.jst.go.jp/article/jslk/10/0/10_9/_pdf/-char/ja] Size for Noto Sans SC vs JP specifically: [unverified]; computable by comparing `locl`-selected glyph IDs in the pan-CJK font.

**(b) Divergent reforms.** 対/对, 沢/泽, 広/广, 気/气, 発/发 are separate code points; they fall in the 232 "Japanese form" bucket above and simply drop out of a code-point filter. [partly: saymei, as above]

**(c) Kokuji.** Park excludes 7 jōyō kokuji (2,136 → 2,129) [verified: jstage link above]; the blog count has 12 with no everyday Chinese counterpart (e.g. 働 峠 込) [partly]. Exact list of jōyō kokuji: [unverified]. Negligible either way.

## 2. Do similarity judgments transfer across reader populations?

- **Direct evidence, Yencken & Baldwin (2006).** The kanji-rating experiment included Chinese first-language (CFL) raters alongside Japanese first-language (JFL), learners (JSL, CSL) and non-CJK. 236 participants, 179 after filtering, 20 first languages; mean inter-rater rank correlation on control pairs 0.60. Agreement was higher for JFL and CFL than for learners, and higher for learners than non-speakers; mean ratings fell with expertise. A bag-of-radicals model matched the median rater "within the CFL and JFL groups"; pixel difference was weak everywhere. I.e. Chinese and Japanese native readers behave alike on kanji shape, and both differ from novices. Per-group values are in a figure only (not extracted). [verified: https://eltimster.github.io/www/pubs/iccpol2006.pdf]
- **Yencken & Baldwin (2008).** Radical+shape (structure) metric dominated at all proficiency levels on graded ratings, "as suggested by Yeh and Li (2002)"; but for high-similarity retrieval (flashcard distractors) stroke/tree edit distance beat radical and L1. Native raters picking confusables agreed poorly (3 raters, mean κ 0.34; κ 0.37 vs flashcards). [verified: https://aclanthology.org/C08-1131.pdf]
- **Yeh & Li (2002)**, JEP:HPP 28(4), 933–947: skilled (traditional-script) readers sort by overall configuration when structure and component conflict; both contribute in visual search. [partly: https://scholars.lib.ntu.edu.tw/entities/publication/4d97ea91-b491-4fc2-a522-05fd3a0091ad]
- **Zhou & Corter (2024, CogSci).** 16 characters from Yeh & Li; natives, L2 learners, novices. Experts prefer configuration over component; learner/novice criteria poorly captured by tree models. [verified: https://escholarship.org/uc/item/8848556p]
- **Zhou, Corter & Liang (ShapeComp reanalysis of Yencken data).** 3,182 ratings, 61 pairs, 165 kanji; novices n=114, learners n=88, fluent n=34. Generic pixel-silhouette shape descriptors predict novices moderately and fail for fluent readers; layout features matter for learners (MDI 0.271 vs 0.030 novices). Authors caveat generalisation from kanji to simplified/traditional. [partly: https://escholarship.org/uc/item/0fp0t5df]
- **Cross-script lexical studies** (Chinese learners of Japanese) show orthographic-similarity facilitation plus some negative L1 transfer; these are word-recognition, not shape-rating, studies. [partly: https://www.frontiersin.org/journals/psychology/articles/10.3389/fpsyg.2024.1457155/pdf]

Reading: expertise level changes the judgment far more than which CJK language the expert reads. No study compares Chinese vs Japanese natives on *simplified* characters. [unverified gap]

## 3. Yencken data: practical details

All on https://lars.yencken.org/datasets/kanji-confusion, "released under the Creative Commons Attribution 3.0 Unported license"; cite Yencken (2010) PhD thesis, Univ. Melbourne. [verified: that page]

| File | Content |
|---|---|
| `kanjiexp_judgements.yaml.gz` (408 KB) | Raw per-rater pair ratings, 0–4 |
| `kanjiexp_controlgroup.yaml.gz` | Control-pair metadata |
| `kanjiexp_participants.yaml.gz` | First language, self-reported kanji level |
| `flashcards.csv` | Distractors from 284 White Rabbit JLPT-3 flashcards (1.86 neighbours/pivot per the 2008 paper) |
| `poolexp_judgements.yaml.gz` | 100 JLPT-3 pivots, 3 native-like raters pick confusables from a pool |
| `jyouyou__strokeEditDistance.csv`, `jyouyou__yehAndLiRadical.csv` | Model outputs (top-10 neighbours, 1,945 kanji); not human data |
| `kanjitester_responses_2010_04_22.yaml.bz2` + users | Learner test logs from Kanji Tester |

Design: each rater saw common control pairs plus 100 random pairs within and 100 outside their kanji level [verified: iccpol2006 PDF]. Total distinct pairs in the raw file is not published on the page; one reanalysis used a 61-pair subset. Counts for Kanji Tester logs are not stated on the page.

Other sets: the Niai WaniKani script bundles five similar-kanji databases (two from Yencken's thesis), script GPLv3, data licences unclear [partly: https://community.wanikani.com/t/23325]; R `kanjistat` redistributes Yencken distances under CC BY 3.0 [partly: https://search.r-project.org/CRAN/packages/kanjistat/index.html]; KanjiVG strokes CC BY-SA 3.0 (model input, not human judgments) [partly: https://github.com/KanjiVG/kanjivg]. No open JLPT confusable list with a clear licence was found.

**Survival under "both chars in 通用规范 with same glyph form".** Not measured. Rough bound only: if ~65% of jōyō share a 通用规范 code point, independent random pairs survive at about 0.65² ≈ 43%, before removing locale-glyph cases; the stimuli come from the 1,945-kanji list and control/flashcard pairs share components, so the real figure may differ. [own reasoning] Compute it: (1) load pairs from the three human files; (2) keep pairs where both code points have `kTGH`; (3) render both in Noto Sans JP and Noto Sans SC, drop any character whose bitmaps differ beyond a small threshold (or whose `locl` glyph IDs differ); (4) report surviving pairs and raters per pair, by rater group.

## 4. Word level does not transfer

- False friends confirmed: 手紙 letter / toilet paper; 勉強 study / to force; 汽車 steam locomotive / automobile; 大丈夫 all right / man of character. [verified: https://en.wikipedia.org/wiki/List_of_Chinese%E2%80%93Japanese_false_friends]
- Matsushita et al. (2020), top 20,000 Japanese words: 50% are kango; 70% of kango (35% of all words) are same-form with Chinese; of 7,074 same-form words, 82% same meaning, 18% near-synonyms or false friends. [verified: https://www.jstage.jst.go.jp/article/nihongokyoiku/177/0/177_62/_article/-char/ja]
- 文化庁 (1978): about three quarters of ~2,000 textbook kango same-form; about two thirds same-meaning (S/O/D/N scheme). [partly: https://da.lib.kobe-u.ac.jp/da/kernel/0100487720/0100487720.pdf]

So roughly half of Japanese vocabulary has no same-form Chinese counterpart, and about one in five same-form compounds differs in meaning; word frequency, associations and compounds must come from Chinese sources only.

## Verdict

1. Use Yencken's human files (ratings, flashcards, pool) as **evaluation** ground truth for shape only, CC BY 3.0 with attribution; expert CJK readers (Japanese or Chinese L1) judged kanji shape alike in the same experiment.
2. Filter first: both characters in 通用规范 (`kTGH`) and pixel-identical between Noto Sans JP and SC; expect well under half of pairs to survive (rough bound ~43%, unmeasured).
3. Score against expert-group ratings (JFL + CFL), not novices; pixel-like metrics track novices, structure/component metrics track experts.
4. Too small and too kanji-biased to train on; never use Japanese word-level data. Collect a small simplified-Chinese norming set to confirm.
