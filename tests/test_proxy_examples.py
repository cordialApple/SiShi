import json
from pathlib import Path


def test_user_approved_luna_examples_preserve_edits() -> None:
    path = Path(__file__).resolve().parents[1] / "experiments/user_proxy_challenges.json"
    corpus = json.loads(path.read_text(encoding="utf-8"))
    approved = {row["target"]: row for row in corpus["queries"] if "luna_sample" in row}
    assert set(approved) == {"坐", "桌", "央"}
    assert approved["坐"]["inputs"] == [["人", "top_left"], ["人", "top_right"], ["土", "bottom"]]
    assert approved["桌"]["inputs"] == [["日", "top"], ["木", "bottom"]]
    assert approved["央"]["inputs"] == [["口", "top"], ["大", "bottom"]]
    assert {row["luna_sample"] for row in approved.values()} == {1, 5, 8}
