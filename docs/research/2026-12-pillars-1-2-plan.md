# Pillars 1 and 2: what the research says and what to build

Synthesis of three research reports (2026-12-13), each written to rank human evidence (peer-reviewed
studies, official standards, real human errors, human ratings) above model or LLM judgement:

- [Prior art and novelty](2026-12-prior-art-novelty.md)
- [Human ground truth for look-alikes](2026-12-similarity-ground-truth.md)
- [Monolingual data sources](2026-12-data-sources.md)

Pillar 1 = find a character or word at all. Pillar 2 = decomposition and look-alike (形近字) recognition.

## 1. Is SiShi novel?

**Closest precedent:** Yencken & Baldwin (ECAI 2008, COLING 2008). For Japanese, a user types a
known *whole* look-alike kanji (補左 → 補佐) and gets ranked results using hand-built similarity.

**Already exists (not novel):**
- typing a known character as a visual stand-in;
- CNN embeddings of rendered glyphs (Glyce, ChineseBERT);
- component plus position lookup with exact components (IDSgrep, CNS11643, Sogou U-mode);
- two-tower cosine retrieval.

**Defensible as new (no published instance found in English-language literature; CNKI not searched):**
- the clue stands for a *component*, not the whole target (恒 → 忄);
- 1-3 such proxies are *composed with positions* into one query;
- the similarity is *learned*, so approximate or wrong-but-similar parts are tolerated. Every
  component tool that was verified requires exact canonical parts.

Suggested wording: *"to our knowledge, the first learned retrieval of Han characters from
positioned, approximate proxy characters standing in for components, extending similarity lookup
(Yencken & Baldwin 2008) from whole-character substitution to compositional component clues."*

**Versus handwriting recognition.** The difference is the task, not just the input:
- Handwriting recognition *classifies a rendition of the target itself*: you must produce its strokes.
- SiShi *retrieves from evidence about other characters*; no ink of the target is needed.
- Character amnesia is "only producing a few strokes or none" (Xu et al. 2026), which is exactly the
  ability handwriting input requires.
- Caveat: partial-handwriting autocomplete exists, and nobody has tested the two head to head.

**Product caveat (important):** in 提笔忘字 people usually still know the *pronunciation*, and a
pinyin IME solves that in seconds. The strongest niches are:
- the reading is unknown (you saw it, can't read it; learners);
- long homophone lists;
- 形近字 learning and decomposition.

Do not claim "solves 提笔忘字" until it beats pinyin in a test.

**On the "elementary-school problem" framing:**
- What is fair: decomposing characters and telling 形近字 apart is taught in primary school, and
  SiShi learns that skill from rendered glyphs instead of rules.
- What is not proven: that it does this the way fluent readers do (see section 2).

## 2. What "looks alike" means to humans

- **No large open rating norm exists for simplified characters.** The popular SIGHAN "similar shape"
  set is algorithmic (Cangjie codes); it is not human ground truth.
- **Yeh & Li (2002).** People judge similarity by *structure* first (layout), then by a *shared
  component in the same slot*; the most confusable pairs have both. This names our audit failure:
  "right radical, any other side" is not what humans call similar. It also defines the correct hard
  negatives: same layout plus a same-slot shared component.
- **Zhou, Corter & Liang (CogSci).** Pixel-shape distance predicts *novices* (r = .63) and learners
  (.55), but not fluent readers (not significant). A pixel-trained CNN is a novice's eye; our users
  need a structure-aware one.

**Usable human ground truth:**

| Source | What it gives us | Status |
|---|---|---|
| Visual-C3 (ACL 2024) | real handwritten substitution errors, 389 students, expert-verified | licence unstated: ask the authors |
| SIGHAN 2013-15 essays, Liu et al. 2010 error lists | real wrong→right pairs; filter out sound-alikes, convert to simplified | research-use terms |
| Yencken kanji-confusion data | the only open graded human ratings (CC BY 3.0), 179 raters on a 0–4 scale; Chinese-L1 and Japanese-L1 experts agreed with each other | eval only, shape only; see the filter below |
| Liu M. et al. 2018 | ~2,585 pairs rated 1-5 | ask the authors |

**Gap:** nothing rates ranks 4-10 for simplified characters. The honest fix is a small norming study
of our own: fluent readers pick the most confusable candidate from a pool, following the Yencken
design. That replaces the LLM raters from the earlier audit.

**Using the kanji data** ([kanji-hanzi transfer report](2026-12-kanji-hanzi-transfer.md)):
- Keep a pair only if both characters are in `kTGH` and render pixel-identical in Noto Sans JP
  and SC. Only about 65% of jōyō kanji share a code point with 通用规范, so well under half of pairs
  will survive. The exact rate is unmeasured.
- Score against the expert raters (Japanese or Chinese L1), not the novices. Pixel metrics track
  novices; structure metrics track experts.
- The set is too small and too kanji-biased to train on. Never use Japanese word-level data:
  about 18% of same-form words differ in meaning.

## 3. Data stack (all redistributable in a public repo and static site)

| Need | Pick | Licence |
|---|---|---|
| Character set and levels | Unihan `kTGH` (通用规范汉字表: 8,105 = 3,500 / 3,000 / 1,605) | Unicode V3 |
| Decomposition tree | BabelStone IDS, G-tagged (covers all 8,105) | free use, no attribution required |
| Frequency prior | SUBTLEX-CH character and word ranks, derived values plus citation | research use; grey |
| Chinese definitions | zh Wiktionary via kaikki (follow simplified redirects, convert with OpenCC) | CC BY-SA: separate folder |
| Character → words | HSK 3.0 (2021) list plus SUBTLEX words | low risk |
| Synonyms (later) | Wiktionary 近義詞, Chinese Open Wordnet | BY-SA / permissive |

**Avoid:**
- 新华-derived repos (scraped text);
- 萌典 converted to simplified (BY-ND);
- Leiden Weibo (NC);
- Jun Da (no redistribution grant);
- 同义词词林 (no licence).

## 4. Build plan

**Pillar 1: find it at all**
1. Candidates = 通用规范 level 1 (3,500), then level 2. Only 40% of common characters are reachable
   today; the candidate tower embeds new glyphs without retraining.
2. Frequency-prior rerank (score + λ·log frequency), with λ tuned on validation. Targets the
   rare-character bias.
3. Character → common words on each result card (HSK 3.0 + SUBTLEX), monolingual.
4. Chinese definitions from Wiktionary, kept in a separate CC BY-SA data folder.

**Pillar 2: decomposition and look-alikes**
1. Human-consensus eval: recall@k of real human confusion partners among each character's visual
   neighbours (Visual-C3 / SIGHAN pairs once licences are clear), plus Spearman correlation against
   Yencken expert ratings on filtered shared glyphs.
2. Training: hard negatives that share layout plus a same-slot component (Yeh & Li); slot-aware
   fusion instead of mean pooling. Report results by layout (⿰ vs ⿱).
3. Product: a 形近字 view (click a result → its nearest visual neighbours) and a decomposition tree
   from BabelStone IDS.
4. Norming study: about 10-20 fluent readers do pooled selection on top-10 lists. This needs people
   the author recruits.

**Evaluation of "better than a dictionary":** a within-subject comparison against pinyin IME,
handwriting IME, radical index and exact component search, with three scenarios:
- dictation amnesia;
- pronunciation withheld;
- glyph briefly shown, then masked.

Measures: success within 30/60 s, time-to-target, attempts.
