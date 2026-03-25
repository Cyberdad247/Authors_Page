"""
SQUIRE_MASON — The Optimizer
Refactors code to reduce token usage.
Converts verbose JSON to Symbolect/TOON format.
Compresses knowledge into Universal Knowledge Glyphs (UKG).
"""

import json
import os
import re
from pathlib import Path
from dataclasses import dataclass, asdict


@dataclass
class OptimizationResult:
    path: str
    name: str
    original_tokens: int
    optimized_tokens: int
    savings_percent: float
    technique: str
    preview: str  # first 200 chars of optimized output


# Rough token estimation: ~4 chars per token
def estimate_tokens(text: str) -> int:
    return len(text) // 4


# Symbolect compression mappings
SYMBOLECT_MAP = {
    "true": "T",
    "false": "F",
    "null": "∅",
    "None": "∅",
    "status": "§",
    "error": "⚠",
    "success": "✓",
    "failed": "✗",
    "warning": "⚡",
    "created": "⊕",
    "deleted": "⊖",
    "updated": "⊙",
    "description": "desc",
    "configuration": "cfg",
    "environment": "env",
    "dependencies": "deps",
    "requirements": "reqs",
    "implementation": "impl",
    "documentation": "docs",
}


class SquireMason:
    """The Optimizer — reduces token bloat via Symbolect compression."""

    def compress_json(self, data: dict | list, depth: int = 0) -> str:
        """Compress JSON into Symbolect-style dense notation."""
        if isinstance(data, dict):
            pairs = []
            for k, v in data.items():
                # Shorten known keys
                short_k = SYMBOLECT_MAP.get(k, k)
                short_v = self.compress_json(v, depth + 1)
                pairs.append(f"{short_k}:{short_v}")
            return "{" + ",".join(pairs) + "}"
        elif isinstance(data, list):
            if len(data) == 0:
                return "[]"
            items = [self.compress_json(i, depth + 1) for i in data]
            # If list items are similar, use count notation
            if len(set(items)) == 1 and len(items) > 2:
                return f"[{items[0]}]x{len(items)}"
            return "[" + ",".join(items) + "]"
        elif isinstance(data, bool):
            return "T" if data else "F"
        elif data is None:
            return "∅"
        elif isinstance(data, str):
            # Apply symbolect to string values
            return SYMBOLECT_MAP.get(data, data)
        else:
            return str(data)

    def compress_to_ukg(self, content: str, source_path: str) -> dict:
        """Compress verbose content into a Universal Knowledge Glyph."""
        original_tokens = estimate_tokens(content)

        # Try JSON compression first
        try:
            data = json.loads(content)
            compressed = self.compress_json(data)
            technique = "symbolect_json"
        except (json.JSONDecodeError, TypeError):
            # For non-JSON: strip comments, collapse whitespace, abbreviate
            compressed = self._compress_text(content)
            technique = "text_compression"

        optimized_tokens = estimate_tokens(compressed)
        savings = round((1 - optimized_tokens / max(original_tokens, 1)) * 100, 1)

        return {
            "squire": "SQUIRE_MASON",
            "source": source_path,
            "technique": technique,
            "original_tokens": original_tokens,
            "optimized_tokens": optimized_tokens,
            "savings_percent": savings,
            "ukg": compressed[:5000],  # cap UKG size
        }

    def _compress_text(self, text: str) -> str:
        """Compress plaintext: remove comments, collapse whitespace."""
        # Remove single-line comments
        text = re.sub(r"#.*$", "", text, flags=re.MULTILINE)
        text = re.sub(r"//.*$", "", text, flags=re.MULTILINE)
        # Remove multi-line comments
        text = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)
        # Remove docstrings
        text = re.sub(r'""".*?"""', "", text, flags=re.DOTALL)
        text = re.sub(r"'''.*?'''", "", text, flags=re.DOTALL)
        # Collapse blank lines
        text = re.sub(r"\n\s*\n", "\n", text)
        # Collapse whitespace
        text = re.sub(r"[ \t]+", " ", text)
        return text.strip()

    def scan_directory(self, root: str, extensions: set = None) -> dict:
        """Scan a directory and estimate potential token savings."""
        if extensions is None:
            extensions = {".json", ".yaml", ".yml", ".md", ".txt", ".csv"}

        skip = {".git", "node_modules", ".venv", "__pycache__"}
        results = []
        total_original = 0
        total_optimized = 0

        stack = [(root, 0)]
        while stack:
            current, depth = stack.pop()
            if depth > 6:
                continue
            try:
                with os.scandir(current) as entries:
                    for entry in entries:
                        if entry.name in skip:
                            continue
                        if entry.is_dir(follow_symlinks=False):
                            stack.append((entry.path, depth + 1))
                        elif entry.is_file(follow_symlinks=False):
                            ext = Path(entry.name).suffix.lower()
                            if ext not in extensions:
                                continue
                            try:
                                stat = entry.stat(follow_symlinks=False)
                                if stat.st_size > 1024 * 1024:  # skip files > 1MB
                                    continue
                                with open(entry.path, "r", encoding="utf-8", errors="ignore") as f:
                                    content = f.read()
                                ukg = self.compress_to_ukg(content, entry.path)
                                total_original += ukg["original_tokens"]
                                total_optimized += ukg["optimized_tokens"]
                                if ukg["savings_percent"] > 20:
                                    results.append({
                                        "path": entry.path.replace("\\", "/"),
                                        "name": entry.name,
                                        "savings_percent": ukg["savings_percent"],
                                        "original_tokens": ukg["original_tokens"],
                                        "optimized_tokens": ukg["optimized_tokens"],
                                    })
                            except (PermissionError, OSError):
                                continue
            except (PermissionError, OSError):
                continue

        results.sort(key=lambda x: x["savings_percent"], reverse=True)

        return {
            "squire": "SQUIRE_MASON",
            "root": root.replace("\\", "/"),
            "files_analyzed": len(results),
            "total_original_tokens": total_original,
            "total_optimized_tokens": total_optimized,
            "total_savings_percent": round(
                (1 - total_optimized / max(total_original, 1)) * 100, 1
            ),
            "top_savings": results[:20],
        }


if __name__ == "__main__":
    import sys
    target = sys.argv[1] if len(sys.argv) > 1 else "."
    mason = SquireMason()
    result = mason.scan_directory(target)

    print(f"\n[SQUIRE_MASON] Token optimization scan")
    print(f"  Files analyzed: {result['files_analyzed']}")
    print(f"  Total tokens: {result['total_original_tokens']} -> {result['total_optimized_tokens']}")
    print(f"  Savings: {result['total_savings_percent']}%")

    if result["top_savings"]:
        print("\n  Top optimization targets:")
        for f in result["top_savings"][:10]:
            print(f"    {f['name']}: {f['savings_percent']}% ({f['original_tokens']} -> {f['optimized_tokens']} tokens)")
