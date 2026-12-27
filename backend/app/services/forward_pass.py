"""Single, instrumented CPU prefill of a short raw prefix using the local v4 weights.

No chat template, retrieval, sampling or KV reuse. Only aggregate activations and
causal attention are returned. Tensor order follows llama.cpp src/models/qwen2.cpp.
"""
from functools import lru_cache
from time import perf_counter

import numpy as np
from threadpoolctl import threadpool_limits
from tokenizers import Tokenizer

from app.config import ROOT_DIR
from app.services.gguf_weights import Weights

MODEL = ROOT_DIR / "models/gguf/law-qwen2.5-7b-v4-q4_k_m.gguf"
TOKENIZER = ROOT_DIR / "result/7BLora/v4/lora_adapter/tokenizer.json"
MAX_TOKENS = 32
TEMPERATURES = (0.2, 0.5, 1.0, 1.5, 2.0)


@lru_cache(maxsize=1)
def load_tokenizer():
    if not TOKENIZER.is_file():
        raise FileNotFoundError(TOKENIZER)
    tokenizer = Tokenizer.from_file(str(TOKENIZER))
    # tokenizers 1.x separates the tokenizer definition and the encoder.
    return tokenizer.compile() if hasattr(tokenizer, "compile") else tokenizer


def token_label(tokenizer, idx):
    piece = tokenizer.decode([idx], skip_special_tokens=False)
    # A UTF-8 character may straddle several tokens.
    split = "\ufffd" in piece or not piece
    return {"id": idx, "text": f"#{idx}" if split else piece, "split": split}


def rms(x):
    return np.sqrt(np.mean(x ** 2, axis=-1))


def normalize(x, scale, eps):
    return x * scale / np.sqrt(np.mean(x ** 2, axis=-1, keepdims=True) + eps)


def softmax(x):
    weights = np.exp(x - np.max(x, axis=-1, keepdims=True))
    return weights / weights.sum(axis=-1, keepdims=True)


def rotate(x, cos, sin):
    # Qwen2's NeoX layout pairs the lower and upper half of each head.
    a, b = np.split(x, 2, axis=-1)
    return np.concatenate((a * cos - b * sin, b * cos + a * sin), axis=-1)


def attention(q, k, v, base):
    """Grouped causal self-attention. Inputs have axes (position, head, channel)."""
    n, heads, width = q.shape
    angle = np.outer(np.arange(n, dtype=np.float32), base ** (-np.arange(0, width, 2, dtype=np.float32) / width))
    cos, sin = np.cos(angle)[:, None, :], np.sin(angle)[:, None, :]
    groups = heads // k.shape[1]
    q = rotate(q, cos, sin).transpose(1, 0, 2)
    k = rotate(k, cos, sin).transpose(1, 2, 0).repeat(groups, axis=0)
    v = v.transpose(1, 0, 2).repeat(groups, axis=0)
    scores = (q @ k) / np.sqrt(width)
    future, keys = np.triu_indices(n, k=1)
    scores[:, future, keys] = -np.inf
    probabilities = softmax(scores)
    merged = (probabilities @ v).transpose(1, 0, 2).reshape(n, heads * width)
    return merged, probabilities


def decoder(w, index, x):
    prefix = f"blk.{index}."
    eps = w.meta["qwen2.attention.layer_norm_rms_epsilon"]
    y = normalize(x, w.vector(prefix + "attn_norm.weight"), eps)

    def heads(kind):
        name = prefix + "attn_" + kind
        matrix = w.project(name + ".weight", y) + w.vector(name + ".bias")
        return matrix.reshape(len(x), -1, 128)

    q, k, v = heads("q"), heads("k"), heads("v")
    context, probs = attention(q, k, v, w.meta["qwen2.rope.freq_base"])
    attn = w.project(prefix + "attn_output.weight", context)
    residual = x + attn
    z = normalize(residual, w.vector(prefix + "ffn_norm.weight"), eps)
    gate = w.project(prefix + "ffn_gate.weight", z)
    silu = gate / (1 + np.exp(np.clip(-gate, -80, 80)))
    up = w.project(prefix + "ffn_up.weight", z)
    gated = silu * up
    ffn = w.project(prefix + "ffn_down.weight", gated)
    # Keep one RMS per position (and per head for pre-RoPE Q/K/V). The full
    # intermediate matrices stay in this function, even for the largest FFN.
    stats = {
        "attnNorm": rms(y), "q": rms(q), "k": rms(k), "v": rms(v),
        "attn": rms(attn), "residual": rms(residual), "ffnNorm": rms(z),
        "gate": rms(gate), "up": rms(up), "gated": rms(gated), "ffn": rms(ffn),
    }
    return residual + ffn, probs, stats


def distribution(logits, tokenizer):
    """Normalize over every output, never just the visible top candidates."""
    if not np.isfinite(logits).all():
        raise ValueError("Non-finite logits")
    ids = np.argsort(-logits)[:8]
    candidates = [{**token_label(tokenizer, int(i)), "logit": round(float(logits[i]), 5)} for i in ids]
    scores = []
    for temperature in TEMPERATURES:
        p = softmax(logits.astype(np.float64) / temperature)
        positive = p[p > 0]
        scores.append({
            "temperature": temperature,
            "probabilities": p[ids].round(9).tolist(),
            "entropy": round(float(-np.sum(positive * np.log2(positive))), 4),
        })
    return {"candidates": candidates, "scores": scores, "vocab": int(logits.size)}


def values(matrix):
    return matrix.astype(np.float64).round(6).tolist()


def forward(text):
    start = perf_counter()
    tokenizer = load_tokenizer()
    ids = tokenizer.encode(text, add_special_tokens=False).ids
    if not 1 <= len(ids) <= MAX_TOKENS:
        yield {"type": "error", "message": f"当前输入切分为 {len(ids)} 个 Token，请使用 1 至 {MAX_TOKENS} 个 Token 的短文本。"}
        return
    tokens = [token_label(tokenizer, idx) for idx in ids]
    yield {"type": "tokens", "tokens": tokens}
    triangle = np.tril_indices(len(ids))
    with MODEL.open("rb") as file, threadpool_limits(limits=4, user_api="blas"):
        w = Weights(file)
        # rows() reuses a scratch buffer; copy each embedding before reading the next row.
        x = np.concatenate([w.rows("token_embd.weight", idx, 1).copy() for idx in ids])
        yield {"type": "embedding", "rms": values(rms(x))}
        for i in range(w.meta["qwen2.block_count"]):
            t0 = perf_counter()
            x, probs, stats = decoder(w, i, x)
            yield {
                "type": "layer", "index": i + 1, "ms": round((perf_counter() - t0) * 1000, 1),
                "rms": values(rms(x)), **{name: values(a) for name, a in stats.items()},
                "channels": values(rms(x.reshape(len(ids), -1, 128))),
                # Store each head's lower triangle, in query-major order.
                "causal": values(probs[:, triangle[0], triangle[1]]),
            }
        last = normalize(x[-1:], w.vector("output_norm.weight"), w.meta["qwen2.attention.layer_norm_rms_epsilon"])
        logits = w.project("output.weight", last)[0]
        output = distribution(logits, tokenizer)
    yield {"type": "done", "ms": round((perf_counter() - start) * 1000), **output}
