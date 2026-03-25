"""
SQUIRE_SENTINEL — The Safety
Enforces Antigravity rules: no file is ever deleted without a .antigravity_backup.
Final gate before any destructive action. HITL enforcement layer.
"""

import json
import os
import shutil
import time
from dataclasses import dataclass, asdict

BACKUP_SUFFIX = ".antigravity_backup"
BACKUP_DIR = os.path.expanduser("~/.camelot/vault/antigravity_backups")


@dataclass
class SafetyCheck:
    path: str
    action: str
    has_backup: bool
    backup_path: str
    approved: bool
    blocked_reason: str


class SquireSentinel:
    """The Safety — enforces zero-data-loss via antigravity backups."""

    def __init__(self, backup_dir: str = BACKUP_DIR):
        self.backup_dir = backup_dir
        os.makedirs(backup_dir, exist_ok=True)

    def check(self, actions: list[dict]) -> dict:
        """Validate all proposed actions have backups. Block those that don't."""
        checks = []
        blocked = 0
        passed = 0

        for action in actions:
            path = action.get("path", "")
            action_type = action.get("action", "unknown")
            approved = action.get("approved", False)

            # Only enforce on destructive actions
            if action_type not in ("purge", "delete", "move", "quarantine"):
                checks.append(asdict(SafetyCheck(
                    path=path, action=action_type,
                    has_backup=True, backup_path="N/A",
                    approved=approved, blocked_reason="",
                )))
                passed += 1
                continue

            # Check for existing backup
            backup_path = path + BACKUP_SUFFIX
            alt_backup = os.path.join(
                self.backup_dir,
                time.strftime("%Y%m%d"),
                os.path.basename(path),
            )

            has_backup = os.path.exists(backup_path) or os.path.exists(alt_backup)

            if not has_backup and not approved:
                checks.append(asdict(SafetyCheck(
                    path=path, action=action_type,
                    has_backup=False, backup_path=alt_backup,
                    approved=False,
                    blocked_reason="BLOCKED: No .antigravity_backup exists. Create backup first.",
                )))
                blocked += 1
            else:
                checks.append(asdict(SafetyCheck(
                    path=path, action=action_type,
                    has_backup=has_backup, backup_path=backup_path if has_backup else alt_backup,
                    approved=approved, blocked_reason="",
                )))
                passed += 1

        return {
            "squire": "SQUIRE_SENTINEL",
            "total_checked": len(checks),
            "passed": passed,
            "blocked": blocked,
            "checks": checks,
            "all_clear": blocked == 0,
        }

    def create_backup(self, path: str) -> str:
        """Create an antigravity backup for a file or directory."""
        if not os.path.exists(path):
            raise FileNotFoundError(f"Cannot backup: {path}")

        backup_dest = os.path.join(
            self.backup_dir,
            time.strftime("%Y%m%d"),
            os.path.basename(path),
        )
        os.makedirs(os.path.dirname(backup_dest), exist_ok=True)

        if os.path.isdir(path):
            shutil.copytree(path, backup_dest, dirs_exist_ok=True)
        else:
            shutil.copy2(path, backup_dest)

        # Also create the local .antigravity_backup marker
        with open(path + BACKUP_SUFFIX, "w") as f:
            json.dump({
                "original": path,
                "backup": backup_dest,
                "created": time.time(),
                "created_human": time.strftime("%Y-%m-%d %H:%M:%S"),
            }, f, indent=2)

        return backup_dest

    def restore(self, backup_path: str, original_path: str) -> bool:
        """Restore from antigravity backup."""
        if not os.path.exists(backup_path):
            return False
        if os.path.isdir(backup_path):
            shutil.copytree(backup_path, original_path, dirs_exist_ok=True)
        else:
            shutil.copy2(backup_path, original_path)
        return True


if __name__ == "__main__":
    sentinel = SquireSentinel()
    # Demo safety check
    sample_actions = [
        {"path": "/tmp/test.log", "action": "purge", "approved": False},
        {"path": "/src/main.py", "action": "keep", "approved": True},
    ]
    result = sentinel.check(sample_actions)
    print(f"\n[SQUIRE_SENTINEL] Safety check: {result['passed']} passed, {result['blocked']} blocked")
    print(f"  All clear: {result['all_clear']}")
    for c in result["checks"]:
        status = "PASS" if not c["blocked_reason"] else "BLOCK"
        print(f"  [{status}] {c['action']} {c['path']}: {c['blocked_reason'] or 'OK'}")
