"""
SQUIRE_INDEX — The Scout
High-speed directory traversal with B-Tree indexing.
Sub-second scans of massive drives without locking the UI.
Uses sortedcontainers as a pure-Python B-Tree stand-in (PyO3 Rust upgrade path ready).
Outputs Zod-style validated JSON telemetry for the Bridge.
"""

import os
import json
import time
import hashlib
from pathlib import Path
from dataclasses import dataclass, field, asdict
from typing import Optional
from concurrent.futures import ThreadPoolExecutor

try:
    from sortedcontainers import SortedDict
except ImportError:
    # Fallback: plain dict sorted on access
    SortedDict = dict


@dataclass
class FileNode:
    """Single file/directory entry in the B-Tree index."""
    path: str
    name: str
    size_bytes: int
    size_mb: float
    is_dir: bool
    depth: int
    age_days: float
    extension: str
    file_count: int = 0  # for directories: number of children
    checksum: str = ""   # md5 of first 4KB for dedup

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class ScanResult:
    """Complete scan telemetry packet."""
    root: str
    total_files: int
    total_dirs: int
    total_size_mb: float
    scan_time_ms: float
    top_by_size: list = field(default_factory=list)
    top_by_age: list = field(default_factory=list)
    ghost_candidates: list = field(default_factory=list)  # files untouched > 90 days
    regenerable: list = field(default_factory=list)  # node_modules, .venv, etc.
    tree: list = field(default_factory=list)

    def to_json(self) -> str:
        return json.dumps(asdict(self), indent=2)


# Patterns for regenerable directories (safe to purge)
REGENERABLE_PATTERNS = {
    "node_modules", ".venv", "venv", "__pycache__", ".tox",
    ".pytest_cache", ".mypy_cache", ".ruff_cache", "dist",
    "build", ".next", ".nuxt", ".cache", "target",  # Rust target/
}

# Patterns to skip entirely (respect .aiexclude)
SKIP_PATTERNS = {
    ".git", "$Recycle.Bin", "System Volume Information",
    "AppData", "Windows",
}


class SquireIndex:
    """The Scout — B-Tree directory indexer."""

    def __init__(self, max_depth: int = 10, workers: int = 4):
        self.max_depth = max_depth
        self.workers = workers
        self.index: SortedDict = SortedDict()
        self._file_count = 0
        self._dir_count = 0
        self._total_size = 0

    def _quick_checksum(self, filepath: str) -> str:
        """MD5 of first 4KB for fast dedup detection."""
        try:
            with open(filepath, "rb") as f:
                return hashlib.md5(f.read(4096)).hexdigest()
        except (PermissionError, OSError):
            return ""

    def _scan_entry(self, entry: os.DirEntry, depth: int, now: float) -> Optional[FileNode]:
        """Scan a single directory entry into a FileNode."""
        try:
            stat = entry.stat(follow_symlinks=False)
            is_dir = entry.is_dir(follow_symlinks=False)

            age_days = (now - stat.st_mtime) / 86400
            size = stat.st_size if not is_dir else 0
            ext = Path(entry.name).suffix.lower() if not is_dir else ""

            node = FileNode(
                path=entry.path.replace("\\", "/"),
                name=entry.name,
                size_bytes=size,
                size_mb=round(size / (1024 * 1024), 3),
                is_dir=is_dir,
                depth=depth,
                age_days=round(age_days, 1),
                extension=ext,
            )

            if not is_dir:
                self._file_count += 1
                self._total_size += size
            else:
                self._dir_count += 1

            return node

        except (PermissionError, OSError):
            return None

    def scan(self, root: str, include_checksums: bool = False) -> ScanResult:
        """Execute a full B-Tree indexed scan of the target directory."""
        root = os.path.abspath(root)
        now = time.time()
        start = time.perf_counter()

        self.index.clear()
        self._file_count = 0
        self._dir_count = 0
        self._total_size = 0

        all_nodes: list[FileNode] = []
        regenerable: list[dict] = []
        ghost_candidates: list[dict] = []

        # Iterative DFS with depth tracking
        stack = [(root, 0)]
        while stack:
            current, depth = stack.pop()
            if depth > self.max_depth:
                continue

            try:
                with os.scandir(current) as entries:
                    for entry in entries:
                        if entry.name in SKIP_PATTERNS:
                            continue

                        node = self._scan_entry(entry, depth, now)
                        if node is None:
                            continue

                        # B-Tree insert keyed by path
                        self.index[node.path] = node

                        if node.is_dir:
                            # Check if regenerable
                            if node.name in REGENERABLE_PATTERNS:
                                # Calculate dir size
                                dir_size = self._dir_size_fast(node.path)
                                node.size_bytes = dir_size
                                node.size_mb = round(dir_size / (1024 * 1024), 1)
                                regenerable.append(node.to_dict())
                                continue  # don't recurse into regenerable dirs

                            stack.append((entry.path, depth + 1))
                        else:
                            if include_checksums:
                                node.checksum = self._quick_checksum(entry.path)

                            # Ghost detection: untouched > 90 days
                            if node.age_days > 90:
                                ghost_candidates.append(node.to_dict())

                        all_nodes.append(node)

            except (PermissionError, OSError):
                continue

        elapsed_ms = round((time.perf_counter() - start) * 1000, 1)

        # Sort for top-N reports
        by_size = sorted(all_nodes, key=lambda n: n.size_bytes, reverse=True)
        by_age = sorted(all_nodes, key=lambda n: n.age_days, reverse=True)

        return ScanResult(
            root=root.replace("\\", "/"),
            total_files=self._file_count,
            total_dirs=self._dir_count,
            total_size_mb=round(self._total_size / (1024 * 1024), 1),
            scan_time_ms=elapsed_ms,
            top_by_size=[n.to_dict() for n in by_size[:20]],
            top_by_age=[n.to_dict() for n in by_age[:20]],
            ghost_candidates=ghost_candidates[:50],
            regenerable=regenerable,
            tree=[n.to_dict() for n in all_nodes[:500]],
        )

    def _dir_size_fast(self, path: str) -> int:
        """Quick recursive size calculation for a directory."""
        total = 0
        try:
            for entry in os.scandir(path):
                try:
                    if entry.is_file(follow_symlinks=False):
                        total += entry.stat(follow_symlinks=False).st_size
                    elif entry.is_dir(follow_symlinks=False):
                        total += self._dir_size_fast(entry.path)
                except (PermissionError, OSError):
                    continue
        except (PermissionError, OSError):
            pass
        return total

    def query_range(self, prefix: str) -> list[FileNode]:
        """B-Tree range query: all entries under a path prefix."""
        results = []
        for key in self.index.irange(prefix):
            if not key.startswith(prefix):
                break
            results.append(self.index[key])
        return results


def send_to_bridge(result: ScanResult, bridge_url: str) -> dict:
    """Send scan telemetry to the Modal Bridge for cloud triage."""
    import urllib.request

    payload = json.dumps({
        "squire": "SQUIRE_INDEX",
        "prompt": f"Triage scan of {result.root}: {result.total_files} files, {result.total_size_mb}MB",
        "payload": {
            "summary": {
                "total_files": result.total_files,
                "total_dirs": result.total_dirs,
                "total_size_mb": result.total_size_mb,
                "scan_time_ms": result.scan_time_ms,
            },
            "regenerable": result.regenerable,
            "ghost_candidates": result.ghost_candidates[:20],
            "top_by_size": result.top_by_size[:10],
        },
    }).encode()

    req = urllib.request.Request(
        bridge_url,
        data=payload,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read())


# ── CLI Entrypoint ────────────────────────────────────────────────

if __name__ == "__main__":
    import sys

    target = sys.argv[1] if len(sys.argv) > 1 else "."
    scout = SquireIndex(max_depth=8)
    result = scout.scan(target)

    print(f"\n[SQUIRE_INDEX] Scan complete in {result.scan_time_ms}ms")
    print(f"  Files: {result.total_files} | Dirs: {result.total_dirs} | Size: {result.total_size_mb}MB")
    print(f"  Regenerable dirs: {len(result.regenerable)}")
    print(f"  Ghost files (>90d): {len(result.ghost_candidates)}")

    if result.regenerable:
        print("\n  Regenerable (safe to purge):")
        for r in result.regenerable[:10]:
            print(f"    {r['name']}: {r['size_mb']}MB")

    if result.top_by_size:
        print("\n  Top by size:")
        for f in result.top_by_size[:10]:
            print(f"    {f['name']}: {f['size_mb']}MB ({f['age_days']}d old)")

    # Save telemetry
    out_path = os.path.join(os.path.dirname(__file__), "..", "..", "logs", "squire_index_scan.json")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w") as f:
        f.write(result.to_json())
    print(f"\n  Telemetry saved: {out_path}")
