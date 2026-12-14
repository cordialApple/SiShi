# SiShi live demo (3-4 min)

Model: the CNN retriever already trained in the scaled benchmark (seed 19, best validation MRR 0.812), served unchanged. It searches 4,000 candidate characters. All six example queries below use targets the model never trained on, and each ranks #1 with the serving font (scores were re-checked against the checkpoint).

## Before class (5 min)

```bash
docker compose up --build            # or: docker build -t sishi . && docker run --rm -p 8000:8000 sishi
curl http://localhost:8000/api/health   # {"status":"ok","model":"cnn-visual-seed19","candidates":4000}
```

Open http://localhost:8000, run one example so the model is warm, and zoom the browser to 125%.

## Run of show

| Time | Do | Say |
|---|---|---|
| 0:00-0:30 | Show the empty page. | "You are reading a sign and see a Chinese character you can't type. You don't know its pinyin or its radical, so the IME can't help. But you can type characters that *look like parts of it*. SiShi takes those look-alike clues and finds the character." Users: learners, heritage speakers, anyone reading handwriting or signs. |
| 0:30-1:00 | Type 木 (left) and 寸 (right), then Search. 村 ranks #1. | "Each clue is a character I can type, plus where it sits in the target. The backend renders every clue and all 4,000 candidates as images. A small CNN embeds them, and the results are ranked by cosine similarity. It uses pixels only, no dictionary lookup." Point out latency_ms. |
| 1:00-1:45 | Click the **情** example (恒 left + 青 right). | "This is the core idea. The left part of 情 is 忄, which most keyboards won't give you on its own. So I type 恒, a character whose left side *looks* the same. The clue is only a look-alike, not the real part, and 情 still comes first." |
| 1:45-2:15 | Click **泉** (白 top + 泵 bottom), then **妈** (女 left + 码 right). | "It works for top/bottom layouts too: 泵 just has water at its bottom. None of these targets were in training. The model generalises from shapes, not from memorised answers." |
| 2:15-3:00 | Type the failure case: 土 (left) + 勿 (right). 场 is not in the top 10 (rank 58). | "Here is an honest failure. 场, 'field', is a common character. The dictionary says it is 土 + 勿, but the right side of 场 is actually drawn with one stroke fewer than 勿. Only the top hit 垧 shares the 土 side; most of the top 10 (伽, 佝, 劬...) match the hooked right-hand stroke shape instead. The label and the pixels disagree. Our training labels come from a decomposition dictionary, not from human judgement of what looks alike." |
| 3:00-3:40 | Optional: show `experiments/results_scaled/comparison.png`. | Model maturity: "On held-out targets the right answer is #1 about 68-75% of the time and in the top 5 about 91-94% of the time. New component families are harder: about 43-55% Hit@1. Frozen BERT embeddings score near zero on the same task, so the pixels are doing the work. Limits: the proxies are synthetic siblings, not tested with real users. There are only 4,000 candidates, and accuracy drops in an unseen font. Next steps are human-collected queries and a larger candidate set." |

Seed-19 numbers (Hit@1 / Hit@5): new target, canonical 74.9% / 93.7%; new target, proxy 68.3% / 91.4%; new family, canonical 42.6% / 73.3%; new family, proxy 49.3% / 82.5%. Shuffled-glyph control: 0.1%.

## Demo queries

| Example | Clues | Slice | Rank |
|---|---|---|---:|
| 村 | 木 left, 寸 right | new_family_canonical | 1 |
| 妈 | 女 left, 码 right (proxy for 马) | new_family_proxy | 1 |
| 情 | 恒 left (proxy for 忄), 青 right | new_family_proxy | 1 |
| 眼 | 目 left, 根 right (proxy for 艮) | new_family_proxy | 1 |
| 泉 | 白 top, 泵 bottom (proxy for 水) | new_target_proxy | 1 |
| 震 | 雨 top, 辰 bottom | new_target_canonical | 1 |
| 场 (failure) | 土 left, 勿 right | new_target_canonical | 58 |

Spare failure: 爸 = 斧 top + 巴 bottom, rank 34 (new_target_proxy). The extra strokes under 父 in 斧 throw the model off.

## Backup plans

- **Docker build fails or is slow:** run the app without Docker.
  ```bash
  .tools/uv/uv.exe pip install --python .venv-experiment/Scripts/python.exe -r requirements-app.txt
  PYTHONUTF8=1 .venv-experiment/Scripts/python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000
  ```
  The font falls back to `C:/Windows/Fonts/NotoSansSC-VF.ttf`. Set `SISHI_FONT_PATH` if it is elsewhere.
- **No wifi:** nothing needs the network at runtime. Build the image before class, and the model, candidates and font all ship inside it.
- **Can't type the glyphs:** use the example buttons, or paste the glyphs from this file.
- **Everything is down:** show a pre-recorded screen capture plus `comparison.png` and walk through the same script.
