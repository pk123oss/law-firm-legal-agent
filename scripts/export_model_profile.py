"""Build the UI's small, offline law-qwen:v4 snapshot from the project's GGUF v3."""
import json
import math
import struct
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.services.gguf_reader import read_directory

WEIGHTS = ROOT / "models/gguf/law-qwen2.5-7b-v4-q4_k_m.gguf"
OUTPUT = ROOT / "frontend/src/model/v4.json"


def profile(path):
    with path.open("rb") as file:
        meta, tensors, start = read_directory(file)
        layers = meta["qwen2.block_count"]
        hidden = meta["qwen2.embedding_length"]
        vocab = meta["tokenizer.ggml.tokens"]
        if (meta["general.file_type"] != 15 or hidden % 128
                or tensors["output.weight"][0] != [hidden, vocab]):
            raise ValueError("Unexpected v4 quantization or tensor shape")

        def norm_bins(layer, module):
            shape, dtype, offset = tensors[f"blk.{layer}.{module}_norm.weight"]
            if shape != [hidden] or dtype != "F32":
                raise ValueError("Expected a full-precision RMSNorm scale vector")
            file.seek(start + offset)
            weights = struct.unpack(f"<{hidden}f", file.read(4 * hidden))
            return [round(sum(map(abs, weights[i:i + 128])) / 128, 6)
                    for i in range(0, hidden, 128)]

        return {
            "model": "law-qwen:v4", "file": path.name, "bytes": path.stat().st_size,
            "quantization": "Q4_K_M", "layers": layers, "hidden": hidden, "vocab": vocab,
            "heads": meta["qwen2.attention.head_count"], "kvHeads": meta["qwen2.attention.head_count_kv"],
            "ffn": meta["qwen2.feed_forward_length"], "context": meta["qwen2.context_length"],
            "parameters": sum(math.prod(t[0]) for t in tensors.values()),
            "types": Counter(t[1] for t in tensors.values()),
            "norms": {m: [norm_bins(i, m) for i in range(layers)] for m in ("attn", "ffn")},
        }


if __name__ == "__main__":
    snapshot = profile(WEIGHTS)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(snapshot, separators=(",", ":")) + "\n", encoding="utf-8")
    print({k: v for k, v in snapshot.items() if k != "norms"})
