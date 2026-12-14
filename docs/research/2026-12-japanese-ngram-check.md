# Japanese equivalent of Google Books Ngram: check (2026-12-13)

Tags: [verified: URL] = read on that page this session. [partly: URL] = page supports part, rest inferred. [unverified] = memory or search snippet only.

## Verdict

**(a) Yes, one exists, and the earlier "nothing exists" reading was too broad.** Google Books Ngram still has no Japanese corpus, but the National Diet Library's **NDL Ngram Viewer + NDL Ngram Data** is a book-based, per-year, publicly viewable, freely downloadable n-gram resource. It has existed since May 2022 (expanded Jan 2023).

**(b) Real gap is not "no dataset". It is:**
- no **character** n-grams (units are morphemes),
- **variant kanji folded** before counting (學 -> 学), so old/new form distinction is lost,
- **OCR confusion of look-alike characters** is baked into the counts,
- **books stop at 1968**; nothing open and diachronic for books after that,
- no update seen since Jan 2023.

**(c) Narrowest buildable:** per-decade *character* 1-3-gram counts, unfolded, from NDL public-domain OCR text (~280k books) plus Aozora Bunko. Constraints below.

## Google Books Ngram: Japanese absent

- Corpus list: English (plus US, GB, Fiction, One Million), Chinese (simplified), French, German, Hebrew, Spanish, Russian, Italian. Japanese not listed. Named versions 2009, 2012, 2019; release notes mention a new dataset in July 2024. [verified: https://books.google.com/ngrams/info]
- Data "may be freely used for any purpose", attribution requested. [verified: https://books.google.com/ngrams/info]
- NDL's own 2022 paper slides: no Ngram Viewer searchable by Japanese phrase existed as of 2021. [verified: https://lab.ndl.go.jp/pdf/about/jinmoncon2022.pdf]

## Inventory

### 1. NDL Ngram Viewer / NDL Ngram Data (the closest match)
- **Owner:** National Diet Library, NDL Lab. [verified: https://lab.ndl.go.jp/service/ngramviewer/en/]
- **Source:** OCR text of digitized books and magazines from the FY2021 OCR project. [verified: https://github.com/ndl-lab/ndlngramdata]
- **Span:** books 1870s-1968; magazines 1870s-1990s. Public-domain subset thins out from the 1950s. [verified: https://lab.ndl.go.jp/pdf/about/jinmoncon2022.pdf] [verified: https://current.ndl.go.jp/e2533]
- **Size:** three sets. `tosho-pdm` ~280k public-domain books (20.7 GB gz); `tosho-all` ~970k books (43.1 GB); `zasshi-all` ~1.32M magazine items (38.6 GB). Viewer covers ~2.3M items, ~1.7 billion n-grams. [verified: https://github.com/ndl-lab/ndlngramdata] [verified: https://current.ndl.go.jp/car/170693]
- **Unit:** morpheme 1-5-grams. Tokenized with Elasticsearch Kuromoji (MeCab + IPA dictionary compatible), after a variant-character folding map. Not character n-grams. [verified: https://lab.ndl.go.jp/pdf/about/jinmoncon2022.pdf]
- **Diachronic:** yes. Each row = n-gram, total, JSON of year -> count. [verified: https://github.com/ndl-lab/ndlngramdata]
- **Threshold:** total frequency >= 4; for the two "all" sets, counts under ~10 may be incomplete (LFU cache eviction during aggregation). [verified: https://github.com/ndl-lab/ndlngramdata]
- **Access:** web viewer with regex search, TSV export of results; full download on GitHub. [verified: https://lab.ndl.go.jp/service/ngramviewer/en/]
- **Licence:** data Public Domain Mark 1.0 (including the sets derived from in-copyright items); code CC BY 4.0. Free. [verified: https://github.com/ndl-lab/ndlngramdata] [verified: https://current.ndl.go.jp/car/170693]
- **Last update:** figures "as of January 2023"; no later data release found. [partly: https://lab.ndl.go.jp/service/ngramviewer/en/]
- **Known weakness:** similar characters confused by OCR (己 / 巳 cited); spelling variants split terms. Mean OCR F-measure 0.96. [verified: https://current.ndl.go.jp/e2533] [verified: https://lab.ndl.go.jp/pdf/about/jinmoncon2022.pdf]

### 2. Google Web Japanese N-gram v1 (Kudo & Kazawa 2007)
- Web crawl, ~20 billion sentences, word 1-7-grams, threshold 20, 6 DVD-R / ~26 GB gz. Single snapshot (released July 2007), **not diachronic**. [verified: https://www.gsk.or.jp/catalog/gsk2007-c/]
- Licence: education/research only, no commercial use. Price: 22,000 yen (individual member), 44,000 (individual non-member or organization member), 88,000 (organization non-member), plus 3,300 shipping. [verified: https://www.gsk.or.jp/catalog/gsk2007-c/]
- Also at LDC as LDC2009T08; catalog page was down for maintenance, so LDC price not checked. [unverified]

### 3. NINJAL resources
- **Showa-Heisei written corpus (SHC) n-grams:** closest academic analogue. Word 1-5-grams with frequencies, surface form and lemma ID; registers magazine, bestseller books, newspaper; CC BY-SA 4.0 on GitHub. [verified: https://github.com/a1da4/shc-data] Span 1933-2013 sampled every 8 years, ~33.4M words total; statistics only because texts are in copyright. [partly: https://www.anlp.jp/proceedings/annual_meeting/2024/pdf_dir/P1-7.pdf] Small, sparse time axis.
- **BCCWJ frequency lists:** short-unit and long-unit word lists, kanji frequency by NDC genre; free for research or education only; no per-year counts mentioned. [verified: https://clrd.ninjal.ac.jp/bccwj/en/freq-list.html] Corpus ~100M words, 1976-2005. [unverified]
- **CHJ (Corpus of Historical Japanese):** 20.91M short-unit words (v2024.03), of which 16.7M are Meiji/Taisho/Showa; Nara through modern. Word-count and lexical tables downloadable as CSV. [verified: https://clrd.ninjal.ac.jp/chj/chj-wc-en.html] Access via Chunagon under a user agreement; a 2026.3 version is cited. [verified: https://clrd.ninjal.ac.jp/chj/overview-en.html] Curated, deep in time, tiny, not an n-gram set.
- **NWJC:** web crawl from Oct-Dec 2014, ~25.8 billion words; vocabulary and n-gram data were shared; public search (Bonten) ended; full data now through joint research with NINJAL. Not diachronic. [partly: search summaries of https://www.anlp.jp/proceedings/annual_meeting/2025/pdf_dir/Q6-20.pdf and https://current.ndl.go.jp/car/33612]
- **NINJAL-LWP / Chunagon:** query tools over the above, not downloadable n-gram sets. [unverified]

### 4. Community and other
- **Aozora Bunko derivatives:** kanji frequency over 17,115 texts (scriptin/kanji-frequency), word-frequency sets on Hugging Face. No per-year axis. [partly: https://scriptin.github.io/kanji-frequency/aozora]
- **Japanese Wikipedia n-grams:** no published n-gram set found; dumps are open, build your own. [unverified]
- **wordfreq:** Japanese built from Wikipedia, subtitles, web, Twitter, Reddit. No Google Books for Japanese. Snapshot to ~2021, author says it is unlikely to be updated. Data CC BY-SA 4.0. Unigrams only. [verified: https://github.com/rspeer/wordfreq]
- **HathiTrust Extracted Features:** ~560k volumes catalogued as Japanese, but a DH2022 study found Japanese language tagging and text quality poor. No Japanese n-gram viewer found. [partly: https://dh-abstracts.library.virginia.edu/works/11759]
- **Leipzig Corpora Collection:** Japanese sets not confirmed this session; collection is copyright-protected under its own terms. [unverified]
- **Internet Archive Japanese n-grams:** nothing found. [unverified]
- **Asahi / Yomiuri / Mainichi diachronic n-grams:** no public dataset found; newspaper archives are commercial. Only the SHC newspaper register is open. [partly: https://www.anlp.jp/proceedings/annual_meeting/2024/pdf_dir/P1-7.pdf]

## Gap analysis

| Need | NDL Ngram Data | Gap |
|---|---|---|
| Book-based, per-year, open | yes | none |
| Character n-grams | no (morphemes) | cannot be recovered from morpheme counts |
| Old vs new character forms | folded away | lost |
| Clean look-alike statistics | OCR confuses similar glyphs | counts for 形近字 pairs are contaminated |
| Books after 1968 | no | only BCCWJ lists (not per-year, research-only) and SHC (sparse) |
| Low-frequency reliability | threshold 4, <10 shaky | rare characters and phrases unreliable |

## Narrowest buildable version

**Scope:** character 1-3-grams, counted per decade, no variant folding, from two sources.

1. **NDL public-domain OCR text, ~280k books.** Text is downloadable by anyone per item through the Next Digital Library download button. [verified: https://lab.ndl.go.jp/pdf/event/joss2025/JOSS2025_00_aoike.pdf] A sanctioned bulk route was not confirmed; plan on per-item fetching and check NDL terms first. [unverified] Derived counts can follow NDL's own precedent (PDM). Caveat: OCR look-alike errors must be modelled or filtered, otherwise the dataset measures OCR, not usage.
2. **Aozora Bunko.** Full data mirrored on GitHub, updated daily; public-domain works may be copied and redistributed, paid or free. [partly: search summary of Aozora FAQ and handling rules] Exclude works still in copyright that carry their own licence. Caveats: small; many texts are modernized-orthography editions; publication year must come from metadata of the original, not the input edition.

**Licence outcome:** counts-only release can be CC0 or PDM-style if limited to public-domain inputs. Mixing in BCCWJ lists (research/education only), the Google Web N-gram (non-commercial, paid) or SHC (CC BY-SA, share-alike) would restrict it.

**Not buildable openly:** post-1968 book coverage.
