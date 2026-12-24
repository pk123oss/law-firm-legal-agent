"""
7B Pure LoRA Baseline SFT Script (for Thesis Ablation Comparison with 32B->7B Distillation).
"""
import argparse
import json
import math
from pathlib import Path

import torch
from torch.utils.data import Dataset, DataLoader
from transformers import AutoModelForCausalLM, AutoTokenizer, get_cosine_schedule_with_warmup
from peft import LoraConfig, get_peft_model


class LegalSFTDataset(Dataset):
    def __init__(self, jsonl_path: str, tokenizer, max_len: int = 1536):
        self.samples = []
        self.tokenizer = tokenizer
        self.max_len = max_len
        with open(jsonl_path, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    self.samples.append(json.loads(line))

    def __len__(self):
        return len(self.samples)

    def __getitem__(self, idx):
        row = self.samples[idx]
        user_msg = row["instruction"] + (f"\n{row['input']}" if row.get("input") else "")
        messages_prompt = [
            {"role": "system", "content": row.get("system", "你是专业法律助手。")},
            {"role": "user", "content": user_msg},
        ]
        messages_full = messages_prompt + [{"role": "assistant", "content": row["output"]}]

        prompt_text = self.tokenizer.apply_chat_template(
            messages_prompt, tokenize=False, add_generation_prompt=True
        )
        full_text = self.tokenizer.apply_chat_template(
            messages_full, tokenize=False, add_generation_prompt=False
        )
        prompt_ids = self.tokenizer(prompt_text, add_special_tokens=False)["input_ids"]
        full_ids = self.tokenizer(full_text, add_special_tokens=False)["input_ids"]
        if len(full_ids) > self.max_len:
            full_ids = full_ids[: self.max_len]
        prompt_len = min(len(prompt_ids), len(full_ids))
        labels = [-100] * prompt_len + full_ids[prompt_len:]
        return {
            "input_ids": torch.tensor(full_ids, dtype=torch.long),
            "labels": torch.tensor(labels, dtype=torch.long),
        }


def collate_fn(batch, pad_id: int):
    max_len = max(len(x["input_ids"]) for x in batch)
    input_ids, attention_mask, labels = [], [], []
    for x in batch:
        pad_len = max_len - len(x["input_ids"])
        input_ids.append(torch.cat([x["input_ids"], torch.full((pad_len,), pad_id, dtype=torch.long)]))
        attention_mask.append(torch.cat([torch.ones(len(x["input_ids"]), dtype=torch.long), torch.zeros(pad_len, dtype=torch.long)]))
        labels.append(torch.cat([x["labels"], torch.full((pad_len,), -100, dtype=torch.long)]))
    return {
        "input_ids": torch.stack(input_ids),
        "attention_mask": torch.stack(attention_mask),
        "labels": torch.stack(labels),
    }


@torch.no_grad()
def evaluate(model, val_loader):
    model.eval()
    total_loss = 0.0
    for batch in val_loader:
        out = model(
            input_ids=batch["input_ids"].cuda(),
            attention_mask=batch["attention_mask"].cuda(),
            labels=batch["labels"].cuda(),
        )
        total_loss += out.loss.item()
    model.train()
    avg_loss = total_loss / max(1, len(val_loader))
    return avg_loss, math.exp(min(20.0, avg_loss))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model_path", default="/autodl-fs/data/LLM/models/Qwen2.5-7B-Instruct")
    parser.add_argument("--train_file", default="/autodl-fs/data/LLM/datasets/legal_sft/legal_sft_train.jsonl")
    parser.add_argument("--val_file", default="/autodl-fs/data/LLM/datasets/legal_sft/legal_sft_val.jsonl")
    parser.add_argument("--output_dir", default="/autodl-fs/data/LLM/outputs/qwen2.5-7b-legal-lora")
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--batch_size", type=int, default=4)
    parser.add_argument("--grad_accum", type=int, default=4)
    parser.add_argument("--lr", type=float, default=8e-5)
    parser.add_argument("--max_len", type=int, default=2048)
    parser.add_argument("--r", type=int, default=32)
    parser.add_argument("--lora_alpha", type=int, default=64)
    parser.add_argument("--lora_dropout", type=float, default=0.1)
    parser.add_argument("--weight_decay", type=float, default=0.05)
    parser.add_argument("--use_rslora", action="store_true")
    parser.add_argument("--use_dora", action="store_true")
    args = parser.parse_args()

    tokenizer = AutoTokenizer.from_pretrained(args.model_path, trust_remote_code=True)
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token_id = tokenizer.eos_token_id

    train_ds = LegalSFTDataset(args.train_file, tokenizer, max_len=args.max_len)
    val_ds = LegalSFTDataset(args.val_file, tokenizer, max_len=args.max_len)
    train_loader = DataLoader(train_ds, batch_size=args.batch_size, shuffle=True, collate_fn=lambda b: collate_fn(b, tokenizer.pad_token_id))
    val_loader = DataLoader(val_ds, batch_size=args.batch_size, shuffle=False, collate_fn=lambda b: collate_fn(b, tokenizer.pad_token_id))

    model = AutoModelForCausalLM.from_pretrained(
        args.model_path,
        dtype=torch.bfloat16,
        attn_implementation="sdpa",
        use_kernels=False,
        device_map={"": 0},
        local_files_only=True,
        trust_remote_code=True,
    )
    model.config.use_cache = False
    model.gradient_checkpointing_enable()
    lora_cfg = LoraConfig(
        r=args.r, lora_alpha=args.lora_alpha, lora_dropout=args.lora_dropout, bias="none", task_type="CAUSAL_LM",
        use_rslora=args.use_rslora, use_dora=args.use_dora,
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
    )
    model = get_peft_model(model, lora_cfg)
    model.print_trainable_parameters()

    base_val_loss, base_ppl = evaluate(model, val_loader)
    print(f"[Baseline Before Train] val_loss={base_val_loss:.4f}, ppl={base_ppl:.2f}", flush=True)

    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=args.weight_decay)
    total_steps = max(1, (len(train_loader) // args.grad_accum) * args.epochs)
    scheduler = get_cosine_schedule_with_warmup(optimizer, num_warmup_steps=max(1, int(total_steps * 0.05)), num_training_steps=total_steps)

    global_step = 0
    for epoch in range(args.epochs):
        model.train()
        running_loss = 0.0
        for step, batch in enumerate(train_loader):
            out = model(
                input_ids=batch["input_ids"].cuda(),
                attention_mask=batch["attention_mask"].cuda(),
                labels=batch["labels"].cuda(),
            )
            loss = out.loss / args.grad_accum
            loss.backward()
            running_loss += out.loss.item()

            if (step + 1) % args.grad_accum == 0 or (step + 1) == len(train_loader):
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                optimizer.step()
                scheduler.step()
                optimizer.zero_grad()
                global_step += 1
                if global_step % 10 == 0:
                    print(f"Epoch {epoch+1}/{args.epochs} | Step {global_step}/{total_steps} | train_loss={running_loss/(step+1):.4f}", flush=True)

        val_loss, val_ppl = evaluate(model, val_loader)
        print(f"[Epoch {epoch+1} Eval] val_loss={val_loss:.4f}, ppl={val_ppl:.2f}", flush=True)

    out_path = Path(args.output_dir)
    adapter_dir = out_path / "lora_adapter"
    merged_dir = out_path / "merged_bf16"
    adapter_dir.mkdir(parents=True, exist_ok=True)
    merged_dir.mkdir(parents=True, exist_ok=True)

    model.save_pretrained(str(adapter_dir))
    tokenizer.save_pretrained(str(adapter_dir))
    print("Merging LoRA weights into BF16...", flush=True)
    merged = model.merge_and_unload()
    merged.save_pretrained(str(merged_dir), safe_serialization=True)
    tokenizer.save_pretrained(str(merged_dir))
    print(f"DONE! Saved to {merged_dir}", flush=True)


if __name__ == "__main__":
    main()
