"""
SQUIRE_SCAN — The Forager
Scans file metadata to identify Active Tissue vs Ghost Files.
Active Tissue = files with live imports/dependencies.
Ghost Files = orphaned logic with no references.
"""

import json
import os
import re
from pathlib import Path
from dataclasses import dataclass, asdict


@dataclass
class FileClassification:
    path: str
    name: str
    classification: str  # "active_tissue", "ghost_file", "unknown"
    reason: str
    references_found: int
    size_mb: float
    extension: str


# Import patterns by language
IMPORT_PATTERNS = {
    ".py": [
        re.compile(r"^(?:from|import)\s+([\w.]+)", re.MULTILINE),
    ],
    ".ts": [
        re.compile(r"(?:import|require)\s*\(?['\"]([^'\"]+)['\"]", re.MULTILINE),
    ],
    ".tsx": [
        re.compile(r"(?:import|require)\s*\(?['\"]([^'\"]+)['\"]", re.MULTILINE),
    ],
    ".js": [
        re.compile(r"(?:import|require)\s*\(?['\"]([^'\"]+)['\"]", re.MULTILINE),
    ],
    ".rs": [
        re.compile(r"(?:use|mod)\s+([\w:]+)", re.MULTILINE),
    ],
    ".go": [
        re.compile(r'"([^"]+)"', re.MULTILINE),  # import paths
    ],
}

SOURCE_EXTENSIONS = {".py", ".ts", ".tsx", ".js", ".jsx", ".rs", ".go", ".c", ".cpp", ".h"}


class SquireScan:
    """The Forager — identifies active vs orphaned code."""

    def __init__(self):
        self.all_files: dict[str, str] = {}  # basename -> full path
        self.reference_counts: dict[str, int] = {}

    def scan(self, root: str, max_depth: int = 8) -> dict:
        """Scan source files and cross-reference imports to find ghosts."""
        skip = {".git", "node_modules", ".venv", "__pycache__", "dist", "build"}
        source_files: list[dict] = []

        # Phase 1: Collect all source files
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
                            ext = Path(entry.name).suffix.lower()
                            if ext in SOURCE_EXTENSIONS:
                                stat = entry.stat(follow_symlinks=False)
                                source_files.append({
                                    "path": entry.path,
                                    "name": entry.name,
                                    "stem": Path(entry.name).stem,
                                    "ext": ext,
                                    "size_mb": round(stat.st_size / (1024 * 1024), 3),
                                })
                                self.all_files[Path(entry.name).stem] = entry.path
            except (PermissionError, OSError):
                continue

        # Phase 2: Count references (how many files import each file)
        for stem in self.all_files:
            self.reference_counts[stem] = 0

        for sf in source_files:
            ext = sf["ext"]
            patterns = IMPORT_PATTERNS.get(ext, [])
            if not patterns:
                continue
            try:
                with open(sf["path"], "r", encoding="utf-8", errors="ignore") as f:
                    content = f.read(50000)  # cap at 50KB per file
                for pattern in patterns:
                    for match in pattern.finditer(content):
                        imported = match.group(1)
                        # Check if imported module matches any known file stem
                        imported_parts = imported.replace("/", ".").replace("\\", ".").split(".")
                        for part in imported_parts:
                            if part in self.reference_counts:
                                self.reference_counts[part] += 1
            except (PermissionError, OSError):
                continue

        # Phase 3: Classify files
        classifications: list[dict] = []
        active_count = 0
        ghost_count = 0

        for sf in source_files:
            stem = sf["stem"]
            refs = self.reference_counts.get(stem, 0)

            # Special files are always active
            always_active = {"__init__", "main", "app", "index", "mod", "lib", "setup", "conftest"}
            if stem in always_active or stem.startswith("test_") or stem.endswith("_test"):
                classification = "active_tissue"
                reason = "entry point or test file"
                active_count += 1
            elif refs > 0:
                classification = "active_tissue"
                reason = f"referenced by {refs} file(s)"
                active_count += 1
            else:
                classification = "ghost_file"
                reason = "no imports reference this module"
                ghost_count += 1

            classifications.append(asdict(FileClassification(
                path=sf["path"].replace("\\", "/"),
                name=sf["name"],
                classification=classification,
                reason=reason,
                references_found=refs,
                size_mb=sf["size_mb"],
                extension=sf["ext"],
            )))

        return {
            "squire": "SQUIRE_SCAN",
            "root": root.replace("\\", "/"),
            "total_scanned": len(source_files),
            "active_tissue": active_count,
            "ghost_files": ghost_count,
            "ghost_ratio": round(ghost_count / max(len(source_files), 1), 2),
            "classifications": classifications,
            "ghosts_only": [c for c in classifications if c["classification"] == "ghost_file"],
        }


if __name__ == "__main__":
    import sys
    target = sys.argv[1] if len(sys.argv) > 1 else "."
    forager = SquireScan()
    result = forager.scan(target)

    print(f"\n[SQUIRE_SCAN] Dependency scan: {result['total_scanned']} source files")
    print(f"  Active Tissue: {result['active_tissue']}")
    print(f"  Ghost Files: {result['ghost_files']} ({result['ghost_ratio']*100:.0f}%)")

    if result["ghosts_only"]:
        print("\n  Ghosts (no references):")
        for g in result["ghosts_only"][:15]:
            print(f"    {g['name']} ({g['size_mb']}MB)")
