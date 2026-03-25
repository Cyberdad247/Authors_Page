"""
SQUIRE COLONY — Bridge Script (Modal FastAPI Gate)
Lightweight endpoint that routes triage to CLIProxyAPI or cloud LLM.
GPU inference class available when Squire Brain is trained.
Usage: modal deploy squires/bridge/bridge_script.py
"""

import modal

app = modal.App("excalibur-brain")

# Lightweight image for endpoints (no GPU deps)
light_image = modal.Image.debian_slim(python_version="3.12").pip_install(
    "fastapi", "pydantic", "httpx"
)

# Heavy image for GPU inference (only loaded when SovereignInference is called)
gpu_image = modal.Image.debian_slim(python_version="3.12").pip_install(
    "unsloth", "torch", "transformers", "fastapi", "peft"
)

vol = modal.Volume.from_name("squire-brain-vol", create_if_missing=True)


@app.cls(
    gpu="T4",
    image=gpu_image,
    scaledown_window=300,
    volumes={"/brain": vol},
)
class SovereignInference:
    """Cloud-side GPU reasoning engine. Only spun up when needed."""

    @modal.enter()
    def load_model(self):
        from unsloth import FastLanguageModel
        import os

        adapter_path = "/brain/scout_squire_adapter"
        if os.path.exists(adapter_path):
            self.model, self.tokenizer = FastLanguageModel.from_pretrained(
                model_name=adapter_path,
                max_seq_length=2048,
                load_in_4bit=True,
            )
        else:
            self.model, self.tokenizer = FastLanguageModel.from_pretrained(
                model_name="unsloth/llama-3-8b-bnb-4bit",
                max_seq_length=2048,
                load_in_4bit=True,
            )
        FastLanguageModel.for_inference(self.model)

    @modal.method()
    def generate(self, prompt: str, max_tokens: int = 512) -> str:
        inputs = self.tokenizer(prompt, return_tensors="pt").to("cuda")
        outputs = self.model.generate(
            **inputs,
            max_new_tokens=max_tokens,
            temperature=0.1,
            do_sample=True,
        )
        return self.tokenizer.decode(outputs[0], skip_special_tokens=True)


# ── Lightweight Bridge Endpoints ──────────────────────────────────


@app.function(image=light_image)
@modal.fastapi_endpoint(method="POST")
async def bridge(item: dict) -> dict:
    """Main triage endpoint — lightweight, routes to local proxy or GPU."""
    import json
    import httpx

    squire_name = item.get("squire", "UNKNOWN")
    payload = item.get("payload", [])
    prompt = item.get("prompt", "")
    use_gpu = item.get("use_gpu", False)

    triage_prompt = (
        f"You are the Sovereign Squire Brain for Camelot OS. "
        f"Triage the following {squire_name} telemetry and return JSON with "
        f"'keep', 'compress', 'purge' arrays and a 'reason' field.\n\n"
        f"Telemetry:\n{json.dumps(payload, indent=2)}\n\n"
        f"Context: {prompt}\n\n"
        f"Respond with valid JSON only."
    )

    if use_gpu:
        # Route to GPU inference
        brain = SovereignInference()
        result_text = brain.generate.remote(triage_prompt)
    else:
        # Route to CLIProxyAPI (Gemini Flash — fast + free)
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                resp = await client.post(
                    "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent",
                    headers={"Content-Type": "application/json"},
                    params={"key": "__GOOGLE_API_KEY__"},  # placeholder — use Modal secrets
                    json={"contents": [{"parts": [{"text": triage_prompt}]}]},
                )
                if resp.status_code == 200:
                    data = resp.json()
                    result_text = data["candidates"][0]["content"]["parts"][0]["text"]
                else:
                    result_text = json.dumps({"error": f"API returned {resp.status_code}"})
        except Exception as e:
            result_text = json.dumps({"error": str(e)})

    # Parse structured response
    try:
        # Try to extract JSON from response
        if "```json" in result_text:
            result_text = result_text.split("```json")[1].split("```")[0]
        result = json.loads(result_text.strip())
    except (json.JSONDecodeError, IndexError):
        result = {"raw": result_text, "parsed": False}

    return {
        "squire": squire_name,
        "status": "triaged",
        "result": result,
        "requires_hitl": True,
    }


@app.function(image=light_image)
@modal.fastapi_endpoint(method="GET")
async def health() -> dict:
    """Health check for the Bridge."""
    return {"status": "alive", "service": "excalibur-brain", "version": "1.0.0"}
