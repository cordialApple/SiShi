import json
import os
from collections.abc import Sequence
from functools import lru_cache
from pathlib import Path
from typing import Any, cast

import numpy as np
import torch
from PIL import Image, ImageDraw, ImageFont
from torch import Tensor, nn
from torch.nn import functional as F

MODEL_DIR = Path(__file__).resolve().parent / "model"
DIRECTIONS = ("top", "bottom", "left", "right")
FONT_CANDIDATES = (
    Path("C:/Windows/Fonts/NotoSansSC-VF.ttf"),
    Path("/usr/share/fonts/sishi/NotoSansSC-VF.ttf"),
)
FONT_SIZE = 80
CANVAS = 112
INK_BOX = 28
GLYPH_SIZE = 32


class UnrenderableGlyphError(ValueError):
    def __init__(self, glyph: str) -> None:
        super().__init__(f"Cannot render '{glyph}' in the model font")
        self.glyph = glyph


class Retriever(nn.Module):
    def __init__(self) -> None:
        super().__init__()
        self.encoder = nn.Sequential(
            nn.Conv2d(1, 8, 5, padding=2),
            nn.ReLU(),
            nn.AvgPool2d(2),
            nn.Conv2d(8, 16, 3, padding=1),
            nn.ReLU(),
            nn.AvgPool2d(2),
            nn.Flatten(),
            nn.Linear(16 * 8 * 8, 64),
            nn.ReLU(),
        )
        self.direction = nn.Embedding(len(DIRECTIONS), 8)
        self.queryHead = nn.Sequential(nn.Linear(72, 64), nn.ReLU(), nn.Linear(64, 32))
        self.candidateHead = nn.Linear(64, 32)

    def encodeGlyphs(self, images: Tensor) -> Tensor:
        return cast(Tensor, self.encoder(images))

    def encodeQuery(self, features: Tensor, directions: Tensor) -> Tensor:
        encoded = self.queryHead(torch.cat((features, self.direction(directions)), dim=-1))
        return F.normalize(encoded.mean(0), dim=-1)

    def encodeCandidates(self, features: Tensor) -> Tensor:
        return F.normalize(self.candidateHead(features), dim=-1)


def resolveFontPath() -> Path:
    override = os.environ.get("SISHI_FONT_PATH")
    if override:
        path = Path(override)
        if not path.is_file():
            raise FileNotFoundError(f"SISHI_FONT_PATH points to a missing file: {path}")
        return path
    for path in FONT_CANDIDATES:
        if path.is_file():
            return path
    searched = ", ".join(str(path) for path in FONT_CANDIDATES)
    raise FileNotFoundError(
        f"NotoSansSC-VF.ttf not found (searched {searched}); set SISHI_FONT_PATH"
    )


class GlyphRenderer:
    def __init__(self, fontPath: Path) -> None:
        self.font = ImageFont.truetype(str(fontPath), FONT_SIZE)
        self.missingMask = bytes(self.font.getmask(chr(0x10FFFF)))
        self.render = lru_cache(maxsize=4096)(self.renderUncached)

    def renderUncached(self, glyph: str) -> np.ndarray:
        if bytes(self.font.getmask(glyph)) == self.missingMask:
            raise UnrenderableGlyphError(glyph)
        canvas = Image.new("L", (CANVAS, CANVAS))
        ImageDraw.Draw(canvas).text(
            (CANVAS // 2, CANVAS // 2), glyph, font=self.font, fill=255, anchor="mm"
        )
        bounds = canvas.getbbox()
        if bounds is None:
            raise UnrenderableGlyphError(glyph)
        ink = canvas.crop(bounds)
        ink.thumbnail((INK_BOX, INK_BOX), Image.Resampling.LANCZOS)
        normalized = Image.new("L", (GLYPH_SIZE, GLYPH_SIZE))
        normalized.paste(ink, ((GLYPH_SIZE - ink.width) // 2, (GLYPH_SIZE - ink.height) // 2))
        return np.asarray(normalized, dtype=np.float32) / 255

    def renderBatch(self, glyphs: Sequence[str]) -> Tensor:
        return torch.from_numpy(np.stack([self.render(glyph) for glyph in glyphs])[:, None])


class SearchEngine:
    def __init__(
        self, modelDir: Path = MODEL_DIR, fontPath: Path | None = None, threads: int = 2
    ) -> None:
        torch.set_num_threads(threads)
        self.meta: dict[str, Any] = json.loads((modelDir / "meta.json").read_text("utf-8"))
        self.candidates: list[dict[str, Any]] = json.loads(
            (modelDir / "candidates.json").read_text("utf-8")
        )
        self.fontPath = fontPath or resolveFontPath()
        self.renderer = GlyphRenderer(self.fontPath)
        self.model = Retriever()
        self.model.load_state_dict(
            torch.load(modelDir / "retriever.pt", map_location="cpu", weights_only=True)
        )
        self.model.eval()
        with torch.inference_mode():
            images = self.renderer.renderBatch([row["char"] for row in self.candidates])
            self.vectors = self.model.encodeCandidates(self.model.encodeGlyphs(images))

    @property
    def modelName(self) -> str:
        return str(self.meta["model"])

    def search(self, clues: Sequence[tuple[str, str]], k: int = 10) -> list[dict[str, Any]]:
        if not clues:
            raise ValueError("at least one clue is required")
        images = self.renderer.renderBatch([glyph for glyph, _ in clues])
        directions = torch.tensor([DIRECTIONS.index(position) for _, position in clues])
        with torch.inference_mode():
            query = self.model.encodeQuery(self.model.encodeGlyphs(images), directions)
            scores = self.vectors @ query
        order = torch.argsort(scores, descending=True, stable=True)[:k].tolist()
        return [
            {
                "rank": rank,
                "char": self.candidates[i]["char"],
                "score": round(float(scores[i]), 4),
                "pinyin": self.candidates[i]["pinyin"],
                "definition": self.candidates[i]["definition"],
                "decomposition": self.candidates[i]["decomposition"],
            }
            for rank, i in enumerate(order, start=1)
        ]
