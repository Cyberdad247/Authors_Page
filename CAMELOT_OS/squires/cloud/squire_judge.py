"""
SQUIRE_JUDGE — The Discriminator
Evaluates file value: KEEP, COMPRESS (to UKG), or PURGE.
Sends ambiguous cases to Bridge for cloud reasoning.
"""

import json
import os
from pathlib import Path
from dataclasses import dataclass, asdict


@dataclass
class Verdict:
    path: str
    name: str
    decision: str  # "keep", "compress", "purge"
    confidence: float
    reason: str
    size_mb: float


# Rules engine: extension -> default verdict
KEEP_ALWAYS = {".py", ".rs", ".go", ".ts", ".tsx", ".js", ".toml", ".yaml", ".yml", ".md"}
PURGE_ALWAYS = {".log", ".tmp", ".bak", ".swp", ".swo", ".DS_Store", ".pyc", ".pyo"}
COMPRESS_CANDIDATES = {".json", ".csv", ".sql", ".txt", ".jsonl", ".xml"}

# Size thresholds
LARGE_FILE_MB = 50
COMPRESS_THRESHOLD_MB = 5


class SquireJudge:
    """The Discriminator — triages files into keep/compress/purge."""

    def evaluate(self, files: list[dict]) -> dict:
        """Evaluate a list of file entries and return verdicts."""
        verdicts = []
        keep_count = compress_count = purge_count = 0

        for f in files:
            name = f.get("name", "")
            path = f.get("path", "")
            size_mb = f.get("size_mb", 0)
            ext = Path(name).suffix.lower()
            classification = f.get("classification", "")
            age_days = f.get("age_days", 0)

            # Decision logic
            if ext in PURGE_ALWAYS:
                decision, confidence, reason = "purge", 0.95, f"disposable extension ({ext})"
                purge_count += 1
            elif ext in KEEP_ALWAYS:
                decision, confidence, reason = "keep", 0.9, f"core source/config ({ext})"
                keep_count += 1
            elif classification == "ghost_file" and age_days > 180:
                decision, confidence, reason = "purge", 0.7, f"ghost file, {age_days:.0f}d untouched"
                purge_count += 1
            elif classification == "ghost_file":
                decision, confidence, reason = "compress", 0.6, "ghost file, may have historical value"
                compress_count += 1
            elif ext in COMPRESS_CANDIDATES and size_mb > COMPRESS_THRESHOLD_MB:
                decision, confidence, reason = "compress", 0.75, f"large data file ({size_mb}MB)"
                compress_count += 1
            elif size_mb > LARGE_FILE_MB:
                decision, confidence, reason = "compress", 0.65, f"oversized ({size_mb}MB), compress to UKG"
                compress_count += 1
            else:
                decision, confidence, reason = "keep", 0.5, "no rule triggered"
                keep_count += 1

            verdicts.append(asdict(Verdict(
                path=path,
                name=name,
                decision=decision,
                confidence=confidence,
                reason=reason,
                size_mb=size_mb,
            )))

        return {
            "squire": "SQUIRE_JUDGE",
            "total_evaluated": len(verdicts),
            "keep": keep_count,
            "compress": compress_count,
            "purge": purge_count,
            "verdicts": verdicts,
            "low_confidence": [v for v in verdicts if v["confidence"] < 0.6],
        }


if __name__ == "__main__":
    judge = SquireJudge()
    # Demo with sample data
    sample = [
        {"name": "main.py", "path": "/src/main.py", "size_mb": 0.01, "age_days": 1},
        {"name": "old_utils.py", "path": "/src/old_utils.py", "size_mb": 0.5, "classification": "ghost_file", "age_days": 200},
        {"name": "debug.log", "path": "/logs/debug.log", "size_mb": 150, "age_days": 30},
        {"name": "data.csv", "path": "/data/data.csv", "size_mb": 25, "age_days": 10},
    ]
    result = judge.evaluate(sample)
    print(f"\n[SQUIRE_JUDGE] Evaluated {result['total_evaluated']} files")
    print(f"  Keep: {result['keep']} | Compress: {result['compress']} | Purge: {result['purge']}")
    for v in result["verdicts"]:
        print(f"  {v['decision'].upper():>8} {v['name']} — {v['reason']} ({v['confidence']:.0%})")
