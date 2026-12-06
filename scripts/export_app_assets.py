import hashlib
import json
import shutil
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SEED = 19
CHECKPOINT = ROOT / "artifacts" / "scaled-benchmark" / f"visual-{SEED}.pt"
BENCHMARK = ROOT / "experiments" / "results_scaled" / "benchmark.json"
RUN = ROOT / "experiments" / "results_scaled" / "runs" / f"visual-{SEED}.json"
DICTIONARY = (
    ROOT
    / "data"
    / "raw"
    / "makemeahanzi"
    / "bddc96d41bef78427ed0e034e9f7e31d71fd1b92"
    / "dictionary.txt"
)
FONT_NAME = "NotoSansSC-VF.ttf"
MODEL_DIR = ROOT / "app" / "model"


def hashFile(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def loadDictionary(path: Path) -> dict[str, dict[str, Any]]:
    entries: dict[str, dict[str, Any]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            row = json.loads(line)
            entries[row["character"]] = row
    return entries


def buildCandidate(char: str, entry: dict[str, Any]) -> dict[str, Any]:
    return {
        "char": char,
        "pinyin": entry.get("pinyin", []),
        "definition": entry.get("definition", ""),
        "decomposition": entry.get("decomposition", ""),
    }


def buildCandidates(candidates: list[str], dictionary: dict[str, dict[str, Any]]) -> list[dict]:
    return [buildCandidate(char, dictionary.get(char, {})) for char in candidates]


def writeJson(path: Path, value: Any, indent: int | None = 1) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=indent) + "\n", encoding="utf-8")


def main() -> None:
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    benchmark = json.loads(BENCHMARK.read_text(encoding="utf-8"))
    run = json.loads(RUN.read_text(encoding="utf-8"))
    candidates: list[str] = benchmark["candidates"]
    target = MODEL_DIR / "retriever.pt"
    shutil.copyfile(CHECKPOINT, target)
    writeJson(
        MODEL_DIR / "candidates.json",
        buildCandidates(candidates, loadDictionary(DICTIONARY)),
        indent=None,
    )
    font = next(f for f in benchmark["sources"]["fonts"] if f["name"] == FONT_NAME)
    meta = {
        "model": f"cnn-visual-seed{SEED}",
        "variant": run["variant"],
        "seed": run["seed"],
        "validation_mrr": run["validation_mrr"],
        "selected_epoch": run["selected_epoch"],
        "candidate_count": len(candidates),
        "checkpoint_sha256": hashFile(target),
        "font": font["name"],
        "font_sha256": font["sha256"],
        "summary": run["summary"],
    }
    writeJson(MODEL_DIR / "meta.json", meta)
    print(f"exported {len(candidates)} candidates, checkpoint {meta['checkpoint_sha256'][:12]}")


if __name__ == "__main__":
    main()
