"""
SQUIRE COLONY — Unified Orchestrator
Deploys and coordinates all 8 Nano-Knights.
Usage:
    python -m squires.colony scan <path>     # Full colony scan
    python -m squires.colony index <path>    # SQUIRE_INDEX only
    python -m squires.colony ghost           # SQUIRE_GHOST only
    python -m squires.colony vector <path>   # SQUIRE_VECTOR only
    python -m squires.colony triage <path>   # Full triage pipeline (SCAN -> JUDGE -> SENTINEL)
    python -m squires.colony status          # Colony status
"""

import json
import os
import sys
import time
from pathlib import Path

# Colony root
COLONY_ROOT = Path(__file__).parent
LOGS_DIR = COLONY_ROOT.parent / "logs"
LOGS_DIR.mkdir(exist_ok=True)


def run_index(target: str) -> dict:
    """Deploy SQUIRE_INDEX — The Scout."""
    from squires.local.squire_index import SquireIndex
    scout = SquireIndex(max_depth=8)
    result = scout.scan(target)
    save_telemetry("squire_index", result.to_json())
    return {
        "squire": "SQUIRE_INDEX",
        "files": result.total_files,
        "dirs": result.total_dirs,
        "size_mb": result.total_size_mb,
        "scan_ms": result.scan_time_ms,
        "regenerable": len(result.regenerable),
        "ghosts": len(result.ghost_candidates),
    }


def run_ghost() -> dict:
    """Deploy SQUIRE_GHOST — The Exorcist."""
    from squires.local.squire_ghost import SquireGhost
    ghost = SquireGhost()
    result = ghost.scan()
    rec = ghost.quarantine_recommendation(result)
    save_telemetry("squire_ghost", result.to_json())
    return {
        "squire": "SQUIRE_GHOST",
        "processes": result.total_processes,
        "memory_mb": result.total_memory_mb,
        "threats": len(result.all_threats),
        "orphans": len(result.orphans),
        "zombies": len(result.zombies),
        "hogs": len(result.hogs),
        "kill_candidates": len(rec["kill_candidates"]),
    }


def run_vector(target: str) -> dict:
    """Deploy SQUIRE_VECTOR — The Librarian."""
    from squires.cloud.squire_vector import SquireVector
    lib = SquireVector()
    result = lib.scan(target)
    save_telemetry("squire_vector", json.dumps(result, indent=2))
    return {
        "squire": "SQUIRE_VECTOR",
        "total_files": result["total_files"],
        "clusters": len(result["clusters"]),
    }


def run_scan(target: str) -> dict:
    """Deploy SQUIRE_SCAN — The Forager."""
    from squires.cloud.squire_scan import SquireScan
    forager = SquireScan()
    result = forager.scan(target)
    save_telemetry("squire_scan", json.dumps(result, indent=2))
    return {
        "squire": "SQUIRE_SCAN",
        "total": result["total_scanned"],
        "active": result["active_tissue"],
        "ghosts": result["ghost_files"],
        "ghost_ratio": result["ghost_ratio"],
    }


def run_triage(target: str) -> dict:
    """Full triage pipeline: SCAN -> JUDGE -> SENTINEL."""
    from squires.cloud.squire_scan import SquireScan
    from squires.cloud.squire_judge import SquireJudge
    from squires.cloud.squire_sentinel import SquireSentinel

    # Phase 1: Scan
    forager = SquireScan()
    scan_result = forager.scan(target)

    # Phase 2: Judge
    judge = SquireJudge()
    judge_result = judge.evaluate(scan_result["classifications"])

    # Phase 3: Sentinel safety check on purge candidates
    sentinel = SquireSentinel()
    purge_actions = [
        {"path": v["path"], "action": v["decision"], "approved": False}
        for v in judge_result["verdicts"]
        if v["decision"] == "purge"
    ]
    safety = sentinel.check(purge_actions)

    combined = {
        "pipeline": "SCAN -> JUDGE -> SENTINEL",
        "scan": {
            "total": scan_result["total_scanned"],
            "ghosts": scan_result["ghost_files"],
        },
        "judge": {
            "keep": judge_result["keep"],
            "compress": judge_result["compress"],
            "purge": judge_result["purge"],
        },
        "sentinel": {
            "passed": safety["passed"],
            "blocked": safety["blocked"],
            "all_clear": safety["all_clear"],
        },
        "requires_hitl": not safety["all_clear"],
    }
    save_telemetry("triage_pipeline", json.dumps(combined, indent=2))
    return combined


def run_full_colony(target: str) -> dict:
    """Deploy all squires in sequence."""
    print("\n[COLONY] Deploying Squire Colony...")
    results = {}

    print("  [1/4] SQUIRE_INDEX (The Scout)...")
    results["index"] = run_index(target)
    print(f"         {results['index']['files']} files, {results['index']['size_mb']}MB in {results['index']['scan_ms']}ms")

    print("  [2/4] SQUIRE_GHOST (The Exorcist)...")
    results["ghost"] = run_ghost()
    print(f"         {results['ghost']['threats']} threats from {results['ghost']['processes']} processes")

    print("  [3/4] SQUIRE_VECTOR (The Librarian)...")
    results["vector"] = run_vector(target)
    print(f"         {results['vector']['total_files']} files in {results['vector']['clusters']} clusters")

    print("  [4/4] Triage Pipeline (SCAN -> JUDGE -> SENTINEL)...")
    results["triage"] = run_triage(target)
    print(f"         Keep: {results['triage']['judge']['keep']} | Compress: {results['triage']['judge']['compress']} | Purge: {results['triage']['judge']['purge']}")

    print("\n[COLONY] All squires deployed. HITL approval required for destructive actions.")
    save_telemetry("colony_full", json.dumps(results, indent=2))
    return results


def colony_status() -> dict:
    """Report colony readiness."""
    status = {
        "SQUIRE_INDEX": "ready",
        "SQUIRE_GHOST": "unknown",
        "SQUIRE_VECTOR": "ready",
        "SQUIRE_SWEEP": "ready",
        "SQUIRE_SCAN": "ready",
        "SQUIRE_JUDGE": "ready",
        "SQUIRE_SENTINEL": "ready",
        "SQUIRE_MASON": "ready",
        "modal_bridge": "not_deployed",
    }

    # Check psutil for GHOST
    try:
        import psutil
        status["SQUIRE_GHOST"] = "ready"
    except ImportError:
        status["SQUIRE_GHOST"] = "needs psutil"

    # Check Modal for bridge
    try:
        import modal
        status["modal_bridge"] = "modal_installed"
    except ImportError:
        status["modal_bridge"] = "needs modal"

    return status


def save_telemetry(name: str, data: str):
    """Save telemetry to logs directory."""
    path = LOGS_DIR / f"{name}_latest.json"
    with open(path, "w") as f:
        f.write(data)


# ── CLI ───────────────────────────────────────────────────────────

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    target = sys.argv[2] if len(sys.argv) > 2 else "."

    if cmd == "scan":
        run_full_colony(target)
    elif cmd == "index":
        r = run_index(target)
        print(json.dumps(r, indent=2))
    elif cmd == "ghost":
        r = run_ghost()
        print(json.dumps(r, indent=2))
    elif cmd == "vector":
        r = run_vector(target)
        print(json.dumps(r, indent=2))
    elif cmd == "triage":
        r = run_triage(target)
        print(json.dumps(r, indent=2))
    elif cmd == "status":
        s = colony_status()
        print("\n[COLONY STATUS]")
        for k, v in s.items():
            icon = "✓" if v == "ready" else "○" if "installed" in v else "✗"
            print(f"  [{icon}] {k}: {v}")
    else:
        print(f"Unknown command: {cmd}")
        print("Usage: python -m squires.colony [scan|index|ghost|vector|triage|status] [path]")
