# SiShi

SiShi finds a Chinese character you can't type. Describe it with characters that look like its
parts, say where each part sits, and a small neural network ranks 4,000 candidates by visual
similarity.

**[Try it in your browser](https://cordialapple.github.io/SiShi/)**

![SiShi demo: 木 left + 寸 right finds 村, then 恒 + 青 finds 情, then 雨 + 辰 finds 震](docs/demo/sishi_demo.gif)

A clue only has to look like the part. Here 恒 stands in for 忄, 码 for 马, and 泵 for 水:

| Find | Clues |
| --- | --- |
| 情 feeling | 恒 left + 青 right |
| 妈 mom | 女 left + 码 right |
| 泉 spring | 白 top + 泵 bottom |

## How it works

A convolutional network turns an image of each clue into a vector and combines it with the clue's
position. The clues are averaged into one query, and the candidates with the closest image vectors
rank first. Because it compares images, it can find characters it never trained on.

## Results

Each test ranks all 4,000 candidates, using look-alike clues for characters the model never
trained on.

| Test | Queries | Ranked first | In the top 10 |
| --- | ---: | ---: | ---: |
| New character | 1,510 | 68.3% | 95.3% |
| New character with a part held out of training | 1,681 | 49.3% | 89.1% |

- **Clues are generated, not human.** Each shares an exact part with the target. Looser human
  matches are untested at scale.
- **Coverage is partial.** Only 40% of the 3,755 most common characters are included, and only
  left/right or top/bottom splits. 你 can't be found yet.

Details: [benchmark](experiments/SCALED_FINDINGS.md), [top-10 audit](docs/audit/TOPK_AUDIT.md),
[all experiments](experiments/README.md).

## Run it

**Docker:** run this, then open <http://localhost:8000>.

```powershell
docker compose up --build
```

**Chrome extension (offline):** open `chrome://extensions`, turn on **Developer mode**, click
**Load unpacked**, and choose `extension/`.

Setup without Docker, the API, fonts, and tests are in the [development guide](docs/development.md).
