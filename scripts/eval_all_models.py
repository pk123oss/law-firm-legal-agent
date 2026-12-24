"""
Comprehensive 8-Model Evaluation Benchmark on 96GB Server:
Models:
1. Qwen2.5-7B-Instruct (Base)
2. 7B-LoRA-v1
3. 7B-LoRA-v2
4. 7B-LoRA-v3
5. 7B-LoRA-v4
6. Distill-32B->7B-v1
7. Distill-32B->7B-v2
8. Qwen2.5-32B-Instruct (4-bit NF4 Teacher Reference)

Metrics:
- Val Loss & Perplexity (PPL)
- JSON Schema Valid Rate (%) on contract_risk_json
- Legal Citation Match Rate (%) on rag_qa & contract_risk_json
- Character-level F1 / ROUGE-L-style LCS F1 on generation
- Inference Speed (tokens/s) & Peak VRAM (GB)
"""
import gc
import json
import math
import re
import time
from collections import defaultdict
from pathlib import Path

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig


MODELS = [
    ("Qwen2.5-7B-Base", "/autodl-fs/data/LLM/models/Qwen2.5-7B-Instruct", False),
    ("7B-LoRA-v1", "/autodl-fs/data/LLM/result/7BLora/v1/merged_bf16", False),
    ("7B-LoRA-v2", "/autodl-fs/data/LLM/result/7BLora/v2/merged_bf16", False),
    ("7B-LoRA-v3", "/autodl-fs/data/LLM/result/7BLora/v3/merged_bf16", False),
    ("7B-LoRA-v4", "/autodl-fs/data/LLM/result/7BLora/v4/merged_bf16", False),
    ("Distill-v1", "/autodl-fs/data/LLM/result/distill_32b_to_7b/v1/merged_bf16", False),
    ("Distill-v2", "/autodl-fs/data/LLM/result/distill_32b_to_7b/v2/merged_bf16", False),
    ("Qwen2.5-32B-4bit", "/autodl-fs/data/LLM/models/Qwen2.5-32B-Instruct", True),
]


def lcs_f1(pred: str, ref: str) -> float:
    """Fast character-level LCS F1 (ROUGE-L proxy) on truncated strings."""
    p = pred[:600]
    r = ref[:600]
    if not p or not r:
        return 0.0
    m, n = len(p), len(r)
    dp = [0] * (n + 1)
    for i in range(1, m + 1):
        prev = 0
        for j in range(1, n + 1):
            temp = dp[j]
            if p[i - 1] == r[j - 1]:
                dp[j] = prev + 1
            else:
                dp[j] = max(dp[j], dp[j - 1])
            prev = temp
    lcs = dp[n]
    prec = lcs / m
    rec = lcs / n
    return (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0


def extract_json_valid(text: str) -> tuple[bool, dict]:
    s = text.strip()
    m = re.search(r"```(?:json)?\s*([\s\S]*?)```", s)
    if m:
        s = m.group(1).strip()
    try:
        obj = json.loads(s)
        clauses = obj.get("clauses", [])
        if isinstance(clauses, list) and len(clauses) > 0:
            ok = all(
                isinstance(c, dict)
                and all(k in c for k in ("clause_summary", "risk_level", "legal_basis"))
                for c in clauses
            )
            return ok, obj
    except Exception:
        pass
    return False, {}


def extract_citations(text: str) -> set[str]:
    return set(re.findall(r"《[^》]{2,30}》(?:第[一二三四五六七八九十百千0-9]+条)?", text))


def load_stratified_val(val_path: str, per_task: int = 6):
    rows = [json.loads(l) for l in open(val_path, "r", encoding="utf-8") if l.strip()]
    by_task = defaultdict(list)
    for r in rows:
        by_task[r.get("task_type", "other")].append(r)
    selected = []
    for t, items in sorted(by_task.items()):
        selected.extend(items[:per_task])
    return rows, selected


def eval_one_model(name: str, path: str, is_4bit: bool, all_val: list, gen_subset: list):
    print(f"\n==================== Evaluating: {name} ====================", flush=True)
    if not Path(path).exists():
        print(f"[SKIP] Path not found: {path}", flush=True)
        return None

    torch.cuda.empty_cache()
    torch.cuda.reset_peak_memory_stats()

    tokenizer = AutoTokenizer.from_pretrained(path, trust_remote_code=True, local_files_only=True)
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token_id = tokenizer.eos_token_id

    if is_4bit:
        bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_compute_dtype=torch.bfloat16, bnb_4bit_quant_type="nf4")
        model = AutoModelForCausalLM.from_pretrained(
            path, quantization_config=bnb, attn_implementation="sdpa", use_kernels=False,
            device_map={"": 0}, local_files_only=True, trust_remote_code=True
        )
    else:
        model = AutoModelForCausalLM.from_pretrained(
            path, dtype=torch.bfloat16, attn_implementation="sdpa", use_kernels=False,
            device_map={"": 0}, local_files_only=True, trust_remote_code=True
        )
    model.eval()

    # 1. Val Loss & PPL on all_val (first 50 samples for speed)
    losses = []
    with torch.no_grad():
        for row in all_val[:50]:
            user_msg = row["instruction"] + (f"\n{row['input']}" if row.get("input") else "")
            mp = [{"role": "system", "content": row.get("system", "")}, {"role": "user", "content": user_msg}]
            mf = mp + [{"role": "assistant", "content": row["output"]}]
            p_ids = tokenizer(tokenizer.apply_chat_template(mp, tokenize=False, add_generation_prompt=True), add_special_tokens=False)["input_ids"]
            f_ids = tokenizer(tokenizer.apply_chat_template(mf, tokenize=False, add_generation_prompt=False), add_special_tokens=False)["input_ids"][:1536]
            p_len = min(len(p_ids), len(f_ids))
            labels = [-100] * p_len + f_ids[p_len:]
            inp = torch.tensor([f_ids], dtype=torch.long).cuda()
            lbl = torch.tensor([labels], dtype=torch.long).cuda()
            out = model(input_ids=inp, labels=lbl)
            losses.append(out.loss.item())
    avg_loss = sum(losses) / len(losses)
    ppl = math.exp(min(20.0, avg_loss))

    # 2. Generation Evaluation on gen_subset
    json_total, json_ok = 0, 0
    cite_scores, f1_scores = [], []
    total_tokens, total_time = 0, 0.0

    with torch.no_grad():
        for row in gen_subset:
            user_msg = row["instruction"] + (f"\n{row['input']}" if row.get("input") else "")
            mp = [{"role": "system", "content": row.get("system", "")}, {"role": "user", "content": user_msg}]
            prompt_str = tokenizer.apply_chat_template(mp, tokenize=False, add_generation_prompt=True)
            inputs = tokenizer(prompt_str, return_tensors="pt").to("cuda")

            t0 = time.time()
            gen_ids = model.generate(
                **inputs, max_new_tokens=512, do_sample=False, temperature=1.0, pad_token_id=tokenizer.pad_token_id
            )
            dt = time.time() - t0
            new_ids = gen_ids[0][inputs["input_ids"].shape[1]:]
            total_tokens += len(new_ids)
            total_time += dt
            pred = tokenizer.decode(new_ids, skip_special_tokens=True).strip()

            f1_scores.append(lcs_f1(pred, row["output"]))

            if row.get("task_type") == "contract_risk_json":
                json_total += 1
                ok, _ = extract_json_valid(pred)
                if ok:
                    json_ok += 1

            gold_cites = extract_citations(row["output"])
            if gold_cites:
                pred_cites = extract_citations(pred)
                cite_scores.append(len(gold_cites & pred_cites) / len(gold_cites))

    peak_vram_gb = torch.cuda.max_memory_allocated() / (1024 ** 3)
    tps = total_tokens / max(0.01, total_time)

    res = {
        "model": name,
        "val_loss": round(avg_loss, 4),
        "ppl": round(ppl, 2),
        "json_valid_rate": round(100.0 * json_ok / max(1, json_total), 1),
        "citation_recall": round(100.0 * sum(cite_scores) / max(1, len(cite_scores)), 1),
        "rouge_l_f1": round(100.0 * sum(f1_scores) / max(1, len(f1_scores)), 1),
        "tokens_per_sec": round(tps, 1),
        "peak_vram_gb": round(peak_vram_gb, 2),
    }
    print("RESULT:", json.dumps(res, ensure_ascii=False), flush=True)

    del model
    gc.collect()
    torch.cuda.empty_cache()
    return res


def main():
    val_path = "/autodl-fs/data/LLM/datasets/legal_sft/legal_sft_val.jsonl"
    all_val, gen_subset = load_stratified_val(val_path, per_task=6)
    print(f"Loaded {len(all_val)} val samples; stratified gen subset = {len(gen_subset)}", flush=True)

    results = []
    for name, path, is_4bit in MODELS:
        r = eval_one_model(name, path, is_4bit, all_val, gen_subset)
        if r:
            results.append(r)

    out_path = Path("/autodl-fs/data/LLM/result/eval_8models_report.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\nALL_EVAL_DONE! Saved to", out_path, flush=True)


if __name__ == "__main__":
    main()
