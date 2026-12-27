"""Refresh the explorer's offline example with the local Qwen v4 GGUF."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.services.forward_pass import forward

TEXT = "双方约定，合同自签字之日"

if __name__ == "__main__":
    events = list(forward(TEXT))
    if events[-1]["type"] != "done" or len(events) != 31:
        raise ValueError("Incomplete example")
    for item in events:
        item.pop("ms", None)  # A recorded example has no current runtime.
    path = ROOT / "frontend/src/model/forward-example.json"
    path.write_text(json.dumps({"text": TEXT, "events": events}, ensure_ascii=False,
                               allow_nan=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"{len(events[0]['tokens'])} tokens, {len(events)-3} layers, {events[-1]['vocab']} logits")
