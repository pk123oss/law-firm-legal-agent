"""
White-Box Knowledge Distillation (32B Teacher -> 7B Student with LoRA) on 96GB GPU Server.
Loss = (1 - alpha) * SFT_CE_Loss + alpha * T^2 * KL(Teacher || Student) on assistant tokens.
"""
import argparse
import json
from pathlib import Path

import torch
import torch.nn.functional as F
from torch.utils.data import Dataset, DataLoader
from transformers import (
    AutoModelForCausalLM,
    AutoTokenizer,
    BitsAndBytesConfig,
    get_cosine_schedule_with_warmup,
)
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


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--teacher_model", default="/autodl-fs/data/LLM/models/Qwen2.5-32B-Instruct")
    parser.add_argument("--student_model", default="/autodl-fs/data/LLM/models/Qwen2.5-7B-Instruct")
    parser.add_argument("--train_file", default="/autodl-fs/data/LLM/datasets/legal_sft/legal_sft_train.jsonl")
    parser.add_argument("--output_dir", default="/autodl-fs/data/LLM/outputs/qwen2.5-7b-legal-distilled")
    parser.add_argument("--epochs", type=int, default=2)
    parser.add_argument("--batch_size", type=int, default=2)
    parser.add_argument("--grad_accum", type=int, default=8)
    parser.add_argument("--lr", type=float, default=1e-4)
    parser.add_argument("--alpha", type=float, default=0.5, help="Weight of KL distillation loss")
    parser.add_argument("--temperature", type=float, default=2.0)
    parser.add_argument("--max_len", type=int, default=1536)
    parser.add_argument("--r", type=int, default=64)
    parser.add_argument("--lora_alpha", type=int, default=128)
    parser.add_argument("--lora_dropout", type=float, default=0.1)
    parser.add_argument("--use_rslora", action="store_true")
    args = parser.parse_args()

    tokenizer = AutoTokenizer.from_pretrained(args.student_model, trust_remote_code=True)
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token_id = tokenizer.eos_token_id

    dataset = LegalSFTDataset(args.train_file, tokenizer, max_len=args.max_len)
    loader = DataLoader(
        dataset,
        batch_size=args.batch_size,
        shuffle=True,
        collate_fn=lambda b: collate_fn(b, tokenizer.pad_token_id),
    )

    print(f"Loading 32B Teacher (4-bit NF4): {args.teacher_model}")
    bnb_config = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_compute_dtype=torch.bfloat16,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_use_double_quant=True,
    )
    teacher = AutoModelForCausalLM.from_pretrained(
        args.teacher_model,
        quantization_config=bnb_config,
        attn_implementation="sdpa",
        use_kernels=False,
        device_map={"": 0},
        local_files_only=True,
        trust_remote_code=True,
    )
    teacher.eval()
    for p in teacher.parameters():
        p.requires_grad = False

    print(f"Loading 7B Student (BF16 + LoRA): {args.student_model}")
    student = AutoModelForCausalLM.from_pretrained(
        args.student_model,
        dtype=torch.bfloat16,
        attn_implementation="sdpa",
        use_kernels=False,
        device_map={"": 0},
        local_files_only=True,
        trust_remote_code=True,
    )
    student.config.use_cache = False
    student.gradient_checkpointing_enable()
    lora_cfg = LoraConfig(
        r=args.r,
        lora_alpha=args.lora_alpha,
        lora_dropout=args.lora_dropout,
        bias="none",
        task_type="CAUSAL_LM",
        use_rslora=args.use_rslora,
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
    )
    student = get_peft_model(student, lora_cfg)
    student.print_trainable_parameters()

    optimizer = torch.optim.AdamW(student.parameters(), lr=args.lr, weight_decay=0.01)
    total_steps = (len(loader) // args.grad_accum) * args.epochs
    scheduler = get_cosine_schedule_with_warmup(optimizer, num_warmup_steps=max(1, int(total_steps * 0.05)), num_training_steps=max(1, total_steps))

    T = args.temperature
    alpha = args.alpha
    global_step = 0

    for epoch in range(args.epochs):
        student.train()
        running_loss = 0.0
        for step, batch in enumerate(loader):
            input_ids = batch["input_ids"].cuda()
            attention_mask = batch["attention_mask"].cuda()
            labels = batch["labels"].cuda()

            with torch.no_grad():
                t_logits = teacher(input_ids=input_ids, attention_mask=attention_mask).logits

            s_out = student(input_ids=input_ids, attention_mask=attention_mask, labels=labels)
            ce_loss = s_out.loss
            s_logits = s_out.logits

            # Shift for next-token KL on valid assistant tokens
            shift_s = s_logits[:, :-1, :].contiguous()
            shift_t = t_logits[:, :-1, :].contiguous()
            shift_labels = labels[:, 1:].contiguous()
            mask = (shift_labels != -100)

            if mask.sum() > 0:
                s_valid = shift_s[mask]
                t_valid = shift_t[mask]
                kl_loss = F.kl_div(
                    F.log_softmax(s_valid / T, dim=-1),
                    F.softmax(t_valid / T, dim=-1),
                    reduction="batchmean",
                ) * (T * T)
            else:
                kl_loss = torch.tensor(0.0, device=input_ids.device)

            loss = ((1.0 - alpha) * ce_loss + alpha * kl_loss) / args.grad_accum
            loss.backward()
            running_loss += loss.item() * args.grad_accum

            if (step + 1) % args.grad_accum == 0 or (step + 1) == len(loader):
                torch.nn.utils.clip_grad_norm_(student.parameters(), 1.0)
                optimizer.step()
                scheduler.step()
                optimizer.zero_grad()
                global_step += 1
                if global_step % 5 == 0:
                    print(
                        f"Epoch {epoch+1}/{args.epochs} | Step {global_step}/{total_steps} | "
                        f"Loss={running_loss / (step+1):.4f} (CE={ce_loss.item():.4f}, KL={kl_loss.item():.4f})",
                        flush=True,
                    )

    out_path = Path(args.output_dir)
    adapter_dir = out_path / "lora_adapter"
    merged_dir = out_path / "merged_bf16"
    adapter_dir.mkdir(parents=True, exist_ok=True)
    merged_dir.mkdir(parents=True, exist_ok=True)

    student.save_pretrained(str(adapter_dir))
    tokenizer.save_pretrained(str(adapter_dir))
    print("Merging LoRA weights into BF16 model...")
    merged = student.merge_and_unload()
    merged.save_pretrained(str(merged_dir), safe_serialization=True)
    tokenizer.save_pretrained(str(merged_dir))
    print(f"DONE! Merged distilled model saved to {merged_dir}")


if __name__ == "__main__":
    main()
