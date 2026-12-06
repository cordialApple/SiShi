import json
import shutil
from pathlib import Path

import numpy as np
import torch
from app.inference import DIRECTIONS, MODEL_DIR, SearchEngine, UnrenderableGlyphError
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
APP_DIR = ROOT / "app"
EXTENSION_DIR = ROOT / "extension"
MODEL_OUT = EXTENSION_DIR / "model"
ICON_OUT = EXTENSION_DIR / "icons"
GLYPH_RANGES = (
    (0x2E80, 0x2EFF),
    (0x2F00, 0x2FDF),
    (0x31C0, 0x31EF),
    (0x3400, 0x4DBF),
    (0x4E00, 0x9FFF),
    (0xF900, 0xFAFF),
)
BATCH = 2048
ICON_SIZES = (16, 32, 48, 128)
SEAL = (184, 50, 42, 255)
PAPER = (255, 253, 248, 255)
WEIGHT_KEYS = {
    "direction": "direction.weight",
    "w1": "queryHead.0.weight",
    "b1": "queryHead.0.bias",
    "w2": "queryHead.2.weight",
    "b2": "queryHead.2.bias",
}


def renderableGlyphs(engine: SearchEngine) -> tuple[list[str], np.ndarray]:
    glyphs: list[str] = []
    images: list[np.ndarray] = []
    for start, end in GLYPH_RANGES:
        for codepoint in range(start, end + 1):
            glyph = chr(codepoint)
            try:
                images.append(engine.renderer.renderUncached(glyph))
            except UnrenderableGlyphError:
                continue
            glyphs.append(glyph)
    return glyphs, np.stack(images)[:, None]


def encodeFeatures(engine: SearchEngine, images: np.ndarray) -> np.ndarray:
    chunks = []
    with torch.inference_mode():
        for start in range(0, len(images), BATCH):
            batch = torch.from_numpy(images[start : start + BATCH])
            chunks.append(engine.model.encodeGlyphs(batch).numpy())
    return np.concatenate(chunks)


def exportWeights(engine: SearchEngine) -> dict[str, object]:
    state = engine.model.state_dict()
    return {
        "directions": list(DIRECTIONS),
        **{name: state[key].numpy().tolist() for name, key in WEIGHT_KEYS.items()},
    }


def writeModel(engine: SearchEngine) -> None:
    MODEL_OUT.mkdir(parents=True, exist_ok=True)
    glyphs, images = renderableGlyphs(engine)
    features = encodeFeatures(engine, images)
    (MODEL_OUT / "glyphs.txt").write_text("".join(glyphs), encoding="utf-8")
    features.astype("<f4").tofile(MODEL_OUT / "features.f32")
    engine.vectors.numpy().astype("<f4").tofile(MODEL_OUT / "candidates.f32")
    (MODEL_OUT / "weights.json").write_text(json.dumps(exportWeights(engine)), encoding="utf-8")
    meta = {
        "model": engine.modelName,
        "glyph_count": len(glyphs),
        "feature_dim": int(features.shape[1]),
        "embedding_dim": int(engine.vectors.shape[1]),
    }
    (MODEL_OUT / "meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    shutil.copy(MODEL_DIR / "candidates.json", MODEL_OUT / "candidates.json")
    shutil.copy(APP_DIR / "data" / "examples.json", MODEL_OUT / "examples.json")
    print(f"{len(glyphs)} clue glyphs, {len(engine.candidates)} candidates")


def writeFrontend() -> None:
    static = APP_DIR / "static"
    shutil.copy(static / "app.js", EXTENSION_DIR / "app.js")
    shutil.copy(static / "styles.css", EXTENSION_DIR / "styles.css")
    page = (static / "index.html").read_text(encoding="utf-8")
    page = page.replace(
        '<script src="app.js"></script>',
        '<script src="engine.js"></script>\n  <script src="app.js"></script>',
    )
    page = page.replace(
        "Backend unreachable. Start the server, then", "Model files failed to load,"
    )
    (EXTENSION_DIR / "panel.html").write_text(page, encoding="utf-8")


def writeIcons(fontPath: Path) -> None:
    ICON_OUT.mkdir(parents=True, exist_ok=True)
    size = 512
    icon = Image.new("RGBA", (size, size))
    draw = ImageDraw.Draw(icon)
    draw.rounded_rectangle((0, 0, size - 1, size - 1), radius=size // 5, fill=SEAL)
    font = ImageFont.truetype(str(fontPath), int(size * 0.72))
    draw.text((size // 2, size // 2), "似", font=font, fill=PAPER, anchor="mm")
    for edge in ICON_SIZES:
        icon.resize((edge, edge), Image.Resampling.LANCZOS).save(ICON_OUT / f"icon{edge}.png")


def main() -> None:
    engine = SearchEngine()
    writeModel(engine)
    writeFrontend()
    writeIcons(engine.fontPath)


if __name__ == "__main__":
    main()
