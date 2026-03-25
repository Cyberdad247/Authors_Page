"""
SQUIRE COLONY — Train Script (Modal A100)
Forges the Scout Squire Brain via Unsloth 4-bit QLoRA.
Usage: modal run squires/bridge/train_script.py
Cost: < $2.00 Modal credits on A100.
"""

import modal

# Optimized image for Unsloth/Llama-3
scrub_image = (
    modal.Image.debian_slim()
    .pip_install(
        "unsloth",
        "torch",
        "transformers",
        "trl",
        "peft",
        "bitsandbytes",
        "xformers",
        "datasets",
    )
)

app = modal.App("excalibur-scrub-trainer", image=scrub_image)
vol = modal.Volume.from_name("squire-brain-vol", create_if_missing=True)


@app.function(
    gpu="A100",
    timeout=7200,
    secrets=[modal.Secret.from_name("my-huggingface-secret")],
    volumes={"/brain": vol},
)
def train_scout_squire():
    """Fine-tune Llama-3-8B with Directory Logic via QLoRA."""
    from unsloth import FastLanguageModel
    import torch
    from trl import SFTTrainer
    from transformers import TrainingArguments
    from datasets import load_dataset

    # 1. Load base model in 4-bit
    model, tokenizer = FastLanguageModel.from_pretrained(
        model_name="unsloth/llama-3-8b-bnb-4bit",
        max_seq_length=2048,
        dtype=None,  # auto-detect
        load_in_4bit=True,
    )

    # 2. Apply LoRA adapters
    model = FastLanguageModel.get_peft_model(
        model,
        r=16,
        target_modules=[
            "q_proj", "k_proj", "v_proj", "o_proj",
            "gate_proj", "up_proj", "down_proj",
        ],
        lora_alpha=16,
        lora_dropout=0,
        bias="none",
        use_gradient_checkpointing="unsloth",
    )

    # 3. Directory Logic training dataset
    # Format: input=directory JSON listing -> output=triage instructions
    train_data = load_dataset("json", data_files="/brain/directory_logic.jsonl", split="train")

    # If no training data exists yet, create a synthetic bootstrap set
    if train_data is None or len(train_data) == 0:
        import json
        synthetic = [
            {
                "instruction": "Triage this directory listing.",
                "input": json.dumps([
                    {"name": "node_modules", "size_mb": 450, "type": "dir", "age_days": 30},
                    {"name": "main.py", "size_mb": 0.01, "type": "file", "age_days": 1},
                    {"name": ".venv", "size_mb": 200, "type": "dir", "age_days": 60},
                    {"name": "README.md", "size_mb": 0.005, "type": "file", "age_days": 5},
                ]),
                "output": json.dumps({
                    "keep": ["main.py", "README.md"],
                    "compress": [],
                    "purge": ["node_modules", ".venv"],
                    "reason": "node_modules and .venv are regenerable dependency caches",
                }),
            }
        ] * 50  # bootstrap with 50 synthetic examples
        with open("/brain/directory_logic.jsonl", "w") as f:
            for item in synthetic:
                f.write(json.dumps(item) + "\n")
        from datasets import Dataset
        train_data = Dataset.from_list(synthetic)

    # 4. Format for SFT
    def format_prompt(example):
        return {
            "text": (
                f"### Instruction:\n{example['instruction']}\n\n"
                f"### Input:\n{example['input']}\n\n"
                f"### Response:\n{example['output']}"
            )
        }

    train_data = train_data.map(format_prompt)

    # 5. Training arguments
    training_args = TrainingArguments(
        per_device_train_batch_size=2,
        gradient_accumulation_steps=4,
        warmup_steps=5,
        max_steps=60,
        learning_rate=2e-4,
        fp16=not torch.cuda.is_bf16_supported(),
        bf16=torch.cuda.is_bf16_supported(),
        logging_steps=1,
        optim="adamw_8bit",
        output_dir="/brain/outputs",
        seed=42,
    )

    # 6. Train
    trainer = SFTTrainer(
        model=model,
        tokenizer=tokenizer,
        train_dataset=train_data,
        dataset_text_field="text",
        max_seq_length=2048,
        args=training_args,
    )

    trainer.train()

    # 7. Save adapter to persistent volume
    model.save_pretrained("/brain/scout_squire_adapter")
    tokenizer.save_pretrained("/brain/scout_squire_adapter")
    vol.commit()

    print("[FORGE] Scout Squire Brain saved to /brain/scout_squire_adapter")
    return {"status": "forged", "adapter_path": "/brain/scout_squire_adapter"}


@app.local_entrypoint()
def main():
    result = train_scout_squire.remote()
    print(f"[SQUIRE_COLONY] Training complete: {result}")
