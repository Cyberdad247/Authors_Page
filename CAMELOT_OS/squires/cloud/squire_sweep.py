"""
SQUIRE_SWEEP — The Janitor
Stages flagged files into the Vault and presents them via HITL approval.
Nothing is deleted without explicit human confirmation.
"""

import json
import os
import shutil
import time
from dataclasses import dataclass, field, asdict
from pathlib import Path


@dataclass
class SweepAction:
    """A single file action pending HITL approval."""
    source_path: str
    action: str  # "quarantine", "compress", "purge", "archive"
    reason: str
    size_mb: float
    approved: bool = False
    executed: bool = False


@dataclass
class SweepManifest:
    """Collection of pending sweep actions."""
    created_at: float
    total_actions: int
    total_size_mb: float
    actions: list = field(default_factory=list)
    status: str = "pending_approval"

    def to_json(self) -> str:
        return json.dumps(asdict(self), indent=2)


# Default vault location
VAULT_DIR = os.path.expanduser("~/.camelot/vault/quarantine")
BACKUP_SUFFIX = ".antigravity_backup"


class SquireSweep:
    """The Janitor — stages files for HITL approval before any destructive action."""

    def __init__(self, vault_dir: str = VAULT_DIR):
        self.vault_dir = vault_dir
        os.makedirs(vault_dir, exist_ok=True)

    def create_manifest(self, triage_results: list[dict]) -> SweepManifest:
        """Create a sweep manifest from triage results (from Bridge or local scan)."""
        actions = []
        total_size = 0.0

        for item in triage_results:
            action = SweepAction(
                source_path=item.get("path", ""),
                action=item.get("action", "quarantine"),
                reason=item.get("reason", "flagged by triage"),
                size_mb=item.get("size_mb", 0),
            )
            actions.append(action)
            total_size += action.size_mb

        return SweepManifest(
            created_at=time.time(),
            total_actions=len(actions),
            total_size_mb=round(total_size, 1),
            actions=[asdict(a) for a in actions],
        )

    def execute_approved(self, manifest: SweepManifest) -> dict:
        """Execute only approved actions from the manifest. HITL gate enforced."""
        results = {"moved": [], "failed": [], "skipped": []}

        for action_dict in manifest.actions:
            source = action_dict.get("source_path", "")
            approved = action_dict.get("approved", False)

            if not approved:
                results["skipped"].append(source)
                continue

            if not os.path.exists(source):
                results["failed"].append({"path": source, "error": "not found"})
                continue

            try:
                # Create antigravity backup first (SENTINEL rule)
                backup_path = source + BACKUP_SUFFIX
                if os.path.isdir(source):
                    # For directories, create a manifest instead of full copy
                    manifest_file = backup_path + ".manifest.json"
                    file_list = []
                    for root, dirs, files in os.walk(source):
                        for f in files:
                            fp = os.path.join(root, f)
                            try:
                                file_list.append({
                                    "path": fp.replace("\\", "/"),
                                    "size": os.path.getsize(fp),
                                })
                            except OSError:
                                pass
                    with open(manifest_file, "w") as mf:
                        json.dump({"original": source, "files": file_list}, mf, indent=2)
                else:
                    shutil.copy2(source, backup_path)

                # Move to vault quarantine
                dest = os.path.join(
                    self.vault_dir,
                    time.strftime("%Y%m%d"),
                    os.path.basename(source),
                )
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                shutil.move(source, dest)
                results["moved"].append({"from": source, "to": dest})

            except (PermissionError, OSError) as e:
                results["failed"].append({"path": source, "error": str(e)})

        return results

    def list_vault(self) -> list[dict]:
        """List all quarantined items in the vault."""
        items = []
        if not os.path.exists(self.vault_dir):
            return items

        for root, dirs, files in os.walk(self.vault_dir):
            for f in files:
                fp = os.path.join(root, f)
                try:
                    stat = os.stat(fp)
                    items.append({
                        "path": fp.replace("\\", "/"),
                        "name": f,
                        "size_mb": round(stat.st_size / (1024 * 1024), 3),
                        "quarantined_at": time.ctime(stat.st_mtime),
                    })
                except OSError:
                    continue
        return items


if __name__ == "__main__":
    sweep = SquireSweep()
    vault = sweep.list_vault()
    print(f"\n[SQUIRE_SWEEP] Vault contents: {len(vault)} items")
    for item in vault[:10]:
        print(f"  {item['name']}: {item['size_mb']}MB ({item['quarantined_at']})")
