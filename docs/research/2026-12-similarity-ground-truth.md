<!-- Research report by a Claude Fable 5.2 agent, 2026-12-13. Sources fetched live; [V]/[P]/[S]/[U] tags mark verification level. -->

# Human-consensus ground truth for Chinese look-alike characters

**Bottom line:** no large, open, human-rated pairwise visual-similarity norm exists for simplified characters. The best human evidence is real error pairs plus small rating studies. The widely used SIGHAN "similar shape" confusion set is machine-generated, not human.

Verification tags: **[V]** primary source read; **[P]** abstract or search snippet only; **[U]** unverified.

## 1. Psycholinguistic similarity studies

- **Yeh & Li (2002), JEP:HPP 28(4):933–947** [V]. Peer-reviewed, traditional script. https://scholars.lib.ntu.edu.tw/bitstreams/61f2b7ad-4427-4aca-bd78-1d2296758708/download
  - Card-sorting of 30 characters, plus a questionnaire version with 162 undergraduates; MDS and hierarchical clustering; stimuli in the appendices.
  - Finding: when structure and shared component conflict, similarity judgments follow structure (overall configuration). In visual search, the most confusable pairs share structure and one component.
  - The earlier Yeh, Li & Chen (1997) study found two axes (horizontal vs vertical, bounded vs open).
  - Use: a design rule, not an eval set. True hard negatives are same layout plus a shared component in the same slot. "Right radical, any other side" is what humans rate as less similar, which matches your audit.

- **Yencken & Baldwin (2006 ICCPOL; 2008 COLING C08-1131); Yencken (2010) PhD thesis** [V data page]. Japanese kanji, CC BY 3.0. https://lars.yencken.org/datasets/kanji-confusion
  - Files: per-participant 0–4 pair ratings; a pooled experiment where native-like readers pick the most confusable kanji from a candidate pool; 284 commercial flashcard distractor sets; learner test logs.
  - This is the only open graded human rating data found.
  - Use: validate your similarity metric (Spearman) on kanji whose glyphs match simplified forms. The pooled-selection design is a template for your own norming.

- **Zhou, Corter & Liang, CogSci proceedings (c. 2025)** [V]. CC BY 4.0. https://escholarship.org/uc/item/0fp0t5df
  - Reanalyses the Yencken data: 3,182 ratings, 61 pairs, 165 kanji, 236 raters across three expertise levels.
  - Shape-descriptor distance predicts novices (random forest r = .63) and learners (r = .55), but not fluent readers (p = .29).
  - Implication: a pixel-trained CNN matches novice perception. Your target users (intermediate and native) judge by structure and components.

- **Tsai, Jang, Liao & Chen (2019), Sci Rep 9:3338** [V]. Traditional, Ming typeface. https://pmc.ncbi.nlm.nih.gov/articles/PMC6399319/
  - Human confusion matrices (Tables 2–7) from threshold-legibility tests on 43 characters, narrowed to 16; 3 and 8 observers.
  - Final sets: 大太天夭 / 仕仟任 / 旦目貝 / 吉古占 / 汙江汪.
  - Use: tiny sanity check only.

- **Liu M., Rus, Li, Sheng & Liu L. (2018), Web Intelligence 16:195–202; companion JISE 33:1195–1211 (2017)** [P; both sites returned 403]. https://journals.sagepub.com/doi/10.3233/WEB-180387
  - About 2,585 pairs rated 1–5 by two linguistics postgraduates (inter-rater r = .718), plus the 100 most-confused pairs from primary and middle-school exam papers.
  - Script (probably simplified) and data availability are [U]. Worth emailing the authors: this is the closest thing to a simplified rating set.

## 2. Confusion sets from real errors

- **Liu, Lai, Chuang & Lee (2010), COLING posters 739–747 (simplified)** [V full text]. https://aclanthology.org/C10-2085.pdf **Liu et al. (2011), ACM TALIP 10(2) (traditional)** [P abstract].
  - The visually-similar lists are algorithmic: extended Cangjie codes, 12 layout IDs, and LCS/Dice scores (SC1–SC3).
  - The human part is 621 real errors from mainland senior-high exam and school lists. Two native speakers labelled them: 83.1% phonological, 48.3% visual, 35.1% both.
  - The algorithm's top-30 list contains 87.7% of the visual errors.
  - The original error-list URLs date from 2010 and are probably dead.

- **SIGHAN 2013 CSC (Wu, Liu & Lee, W13-4406)** [V]. https://aclanthology.org/W13-4406/
  - Its "Similar Character Set" is taken from Liu et al. (2011), so it is machine-generated; label it that way.
  - The essays are human: written by 13–14-year-old students, traditional script.
  - **SIGHAN 2015 (Tseng et al., W15-3106)**: learner essays from the TOCFL exam with native-speaker corrections [P].
  - Data: https://web.ntnu.edu.tw/~samtseng/NLPTEA_Shared_Tasks_Dataset/sighan8csc.html. The connection reset for me; a research-use agreement is reported [P].
  - Use: mine wrong→correct pairs, drop homophones, convert traditional to simplified. Yield will be small because most errors are phonological.

- **Visual-C3 (ACL 2024; arXiv 2311.11268)** [V]. https://github.com/THUKElab/Visual-C3
  - 10,072 handwritten sentence images from 389 middle-school students; 12,019 wrong characters (5,670 real-character substitutions, 6,349 non-characters).
  - 30 annotators plus 10 expert teachers; Fleiss κ 85.2%.
  - No licence stated; script not stated (mainland school, so presumably simplified).
  - Use: the substitution pairs are real human confusions, good as eval positives and hard negatives. You must align source and target sentences to extract them.

- **Weak, label accordingly:**
  - pycorrector `same_stroke.txt` [V]: a few hundred simplified groups, no provenance stated.
  - contr4l/SimilarCharacter, zh-glyph-similarity, nlp-hanzi-similar [V]: algorithmic. zh-glyph-similarity's own README says a human benchmark is still "planned".
  - Wang271K and FASPell: OCR-derived (from memory, not re-fetched).
  - CSCD-NS: typed native errors, over 97% phonetic, so useless for shape.

## 3. Educational and official lists

- **Taiwan MOE 《常用國字辨似》 (國語推行委員會, 1996)** [P]. Official, expert-written, traditional, about 1,300 entries. It also covers sound and meaning confusables. It is web pages, not machine-readable; the known URL (language.moe.gov.tw/…/biansz/main.htm) returned 404, so its current location is [U].
- **Mainland:** I found no official machine-readable 形近字 table. 统编版 textbooks teach 形近字 through 识字加油站 / 语文园地 exercises, not a national list. The "形近字表" pages online are teacher or SEO compilations; treat them as weak. Dictionary 辨析 notes are [U].
- **Textbook character database (BRM 2023, 2,999 characters from mainland textbooks)** [P]. https://link.springer.com/article/10.3758/s13428-023-02214-1 Use for curriculum scope and grade filtering, not similarity.

## 4. Human-labelled OCR and handwriting resources

- Visual-C3 is the only open human-annotated one found.
- Liu (2010) cites hand-crafted confusion sets for online recognition (Fan et al. 1995); these are not public. Standard handwriting-recognition "similar pair" sets come from classifier confusions, not people.
- **Wang, Huang, Zhou & Cai (2020), BRM 52:82–96** [P]. 203 writers, 200 of 1,600 characters each, with latency and accuracy. Use as a 提笔忘字 difficulty prior (which characters people forget), not as similarity data. Data link is [U].

## 5. Metrics and how they were validated

| Metric | Validated against | Result |
|---|---|---|
| Extended Cangjie + layout, SC3 (Liu 2010) | Inclusion of real errors in top-30 | 87.7% [V] |
| Bag-of-radicals cosine, L1 pixel, tree edit, stroke edit (Yencken & Baldwin 2008) | Rank correlation with human ratings by rater group; flashcard distractor retrieval | Figure axis 0–0.7; exact values not extracted [P] |
| Shape-descriptor distance (Zhou et al.) | Pearson r with group means | Novice .63, learner .55, fluent not significant [V] |
| Stroke Levenshtein + radical + structure features (Liu M. 2018) | Two-rater 1–5 scores | [P] |
| Chamfer distance (zh-glyph-similarity) | 92 Unicode confusables + 140 maintainer-picked pairs | No human ratings [V] |

The two standard protocols are recall@k of human-error pairs and Spearman correlation with graded ratings.

## Shortlist to adopt

1. **Visual-C3 substitution pairs**: eval positives and hard negatives; simplified, real handwriting. Clear the licence with the authors first.
2. **SIGHAN 2013–15 error pairs plus the Liu (2010) error lists**: filter to visual-only and convert to simplified. Use for recall@k eval. Do not use the SIGHAN shape confusion set as ground truth.
3. **Yencken kanji-confusion data (CC BY 3.0)**: the only open graded ratings. Use for metric validation, and copy its pooled-selection task.
4. **Yeh & Li structure rule**: sample hard negatives as same layout plus same-slot shared component, and stratify eval by ⿰ vs ⿱.
5. **Liu M. 2,585 rated pairs and MOE 《常用國字辨似》**: adopt if obtainable.

## Gaps and unknowns

- **Ranks 4–10:** no human graded relevance exists for simplified characters at that depth. You will likely need your own small norming study on SiShi's top-10 lists (pooled selection, fluent raters).
- **Phonology confound:** error pairs mix sound and shape (35% were both).
- **Modality mismatch:** handwriting errors and Ming-typeface legibility are not the same as Noto Sans at 32×32.
- **Top/bottom layouts:** coverage in every source is unknown.
- **Not obtained:** the Liu M. data, the SIGHAN licence text, the MOE book's current URL, and the Visual-C3 licence.
