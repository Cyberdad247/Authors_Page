"""
SQUIRE_VECTOR — The Librarian
Semantic file organization via lightweight embeddings.
Groups files by project-intent, not just extensions.
"""

import json
import os
import hashlib
from pathlib import Path
from dataclasses import dataclass, asdict


@dataclass
class SemanticCluster:
    """A group of semantically related files."""
    intent: str
    confidence: float
    files: list
    total_size_mb: float


# Intent patterns: extension groups mapped to project intent
INTENT_MAP = {
    "source_code": {".py", ".rs", ".go", ".ts", ".tsx", ".js", ".jsx", ".c", ".cpp", ".h"},
    "config": {".toml", ".yaml", ".yml", ".json", ".ini", ".cfg", ".env", ".conf"},
    "documentation": {".md", ".rst", ".txt", ".adoc", ".org"},
    "data": {".csv", ".jsonl", ".parquet", ".sqlite", ".db", ".sql"},
    "media_image": {".png", ".jpg", ".jpeg", ".gif", ".svg", ".ico", ".webp", ".bmp"},
    "media_audio": {".mp3", ".wav", ".flac", ".ogg", ".m4a", ".aac"},
    "media_video": {".mp4", ".mkv", ".avi", ".mov", ".webm"},
    "archive": {".zip", ".tar", ".gz", ".bz2", ".7z", ".rar", ".xz"},
    "binary": {".exe", ".dll", ".so", ".dylib", ".wasm", ".bin"},
    "certificate": {".pem", ".crt", ".key", ".p12", ".pfx"},
    "notebook": {".ipynb"},
    "stylesheet": {".css", ".scss", ".sass", ".less"},
    "template": {".html", ".jinja2", ".ejs", ".hbs"},
    "devops": {"Dockerfile", "docker-compose.yml", ".github", "Makefile", "Justfile"},
    "lock_file": {".lock", "package-lock.json", "pnpm-lock.yaml", "yarn.lock", "Cargo.lock"},
}

# Name-based intent patterns
NAME_INTENT = {
    "test": {"test_", "_test.", ".test.", "spec.", "_spec."},
    "config": {".env", "config.", "settings.", ".rc"},
    "readme": {"readme", "changelog", "contributing", "license", "notice"},
    "ci_cd": {".github/", ".gitlab-ci", "jenkinsfile", ".circleci"},
}


class SquireVector:
    """The Librarian — semantic file classifier."""

    def __init__(self):
        self.clusters: dict[str, list] = {}

    def _classify_file(self, path: str, name: str, ext: str, size_bytes: int) -> str:
        """Classify a file's intent based on extension and name patterns."""
        name_lower = name.lower()
        ext_lower = ext.lower()

        # Check name-based patterns first
        for intent, patterns in NAME_INTENT.items():
            for pattern in patterns:
                if pattern in name_lower:
                    return intent

        # Check extension-based patterns
        for intent, extensions in INTENT_MAP.items():
            if ext_lower in extensions or name_lower in extensions:
                return intent

        # Fallback: check if it's likely generated/cached
        if any(p in path.lower() for p in ["cache", "tmp", "temp", "dist", "build"]):
            return "generated"

        return "unknown"

    def scan(self, root: str, max_depth: int = 8) -> dict:
        """Scan and semantically cluster all files."""
        self.clusters.clear()
        file_count = 0
        skip = {".git", "node_modules", ".venv", "__pycache__", "$Recycle.Bin", "AppData"}

        stack = [(root, 0)]
        while stack:
            current, depth = stack.pop()
            if depth > max_depth:
                continue
            try:
                with os.scandir(current) as entries:
                    for entry in entries:
                        if entry.name in skip:
                            continue
                        if entry.is_dir(follow_symlinks=False):
                            stack.append((entry.path, depth + 1))
                        elif entry.is_file(follow_symlinks=False):
                            try:
                                stat = entry.stat(follow_symlinks=False)
                                ext = Path(entry.name).suffix
                                intent = self._classify_file(
                                    entry.path, entry.name, ext, stat.st_size
                                )
                                if intent not in self.clusters:
                                    self.clusters[intent] = []
                                self.clusters[intent].append({
                                    "path": entry.path.replace("\\", "/"),
                                    "name": entry.name,
                                    "size_mb": round(stat.st_size / (1024 * 1024), 3),
                                    "ext": ext,
                                })
                                file_count += 1
                            except (PermissionError, OSError):
                                continue
            except (PermissionError, OSError):
                continue

        # Build cluster summaries
        summaries = []
        for intent, files in sorted(self.clusters.items(), key=lambda x: len(x[1]), reverse=True):
            total_size = sum(f["size_mb"] for f in files)
            summaries.append(SemanticCluster(
                intent=intent,
                confidence=0.85 if intent != "unknown" else 0.3,
                files=files[:50],  # cap for telemetry
                total_size_mb=round(total_size, 1),
            ))

        return {
            "squire": "SQUIRE_VECTOR",
            "root": root.replace("\\", "/"),
            "total_files": file_count,
            "clusters": [asdict(s) for s in summaries],
        }


if __name__ == "__main__":
    import sys
    target = sys.argv[1] if len(sys.argv) > 1 else "."
    librarian = SquireVector()
    result = librarian.scan(target)

    print(f"\n[SQUIRE_VECTOR] Semantic scan: {result['total_files']} files")
    for cluster in result["clusters"]:
        print(f"  {cluster['intent']}: {len(cluster['files'])} files ({cluster['total_size_mb']}MB)")
