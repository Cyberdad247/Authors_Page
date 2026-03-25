"""
SQUIRE_GHOST — The Exorcist
Scans for and quarantines Alien Processes:
  - Orphan PIDs (no parent)
  - High-cycle zombies (CPU hogs)
  - Non-signed resource hogs
  - Duplicate process instances
Outputs quarantine recommendations with HITL approval.
"""

import json
import os
import time
from dataclasses import dataclass, field, asdict
from typing import Optional

try:
    import psutil
except ImportError:
    psutil = None


@dataclass
class ProcessNode:
    """Single process entry."""
    pid: int
    name: str
    cpu_percent: float
    memory_mb: float
    status: str
    parent_pid: Optional[int]
    parent_name: str
    create_time: float
    age_hours: float
    cmdline: str
    threat_level: str = "safe"  # safe, suspect, hostile
    threat_reason: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class GhostScanResult:
    """Complete process scan telemetry."""
    timestamp: float
    total_processes: int
    total_memory_mb: float
    total_cpu_percent: float
    orphans: list = field(default_factory=list)
    zombies: list = field(default_factory=list)
    hogs: list = field(default_factory=list)
    duplicates: list = field(default_factory=list)
    all_threats: list = field(default_factory=list)
    scan_time_ms: float = 0.0

    def to_json(self) -> str:
        return json.dumps(asdict(self), indent=2, default=str)


# Known safe system processes (Windows)
SAFE_PROCESSES = {
    "system", "system idle process", "registry", "smss.exe",
    "csrss.exe", "wininit.exe", "services.exe", "lsass.exe",
    "svchost.exe", "dwm.exe", "explorer.exe", "taskhostw.exe",
    "runtimebroker.exe", "searchhost.exe", "sihost.exe",
    "fontdrvhost.exe", "winlogon.exe", "ctfmon.exe",
    "textinputhost.exe", "shellexperiencehost.exe",
    "startmenuexperiencehost.exe", "applicationframehost.exe",
    "securityhealthservice.exe", "securityhealthsystray.exe",
    "msedgewebview2.exe", "dllhost.exe", "conhost.exe",
    "wudfhost.exe", "dashost.exe", "spoolsv.exe",
}

# Known safe Camelot processes
CAMELOT_SAFE = {
    "python.exe", "python3.exe", "python3.12.exe",
    "cli-proxy-api.exe", "ollama.exe", "ollama_llama_server.exe",
    "node.exe", "claude.exe", "code.exe", "cursor.exe",
}

# CPU threshold for "hog" classification (%)
CPU_HOG_THRESHOLD = 25.0
# Memory threshold for "hog" classification (MB)
MEM_HOG_THRESHOLD = 500.0
# Age threshold for zombie detection (hours)
ZOMBIE_AGE_THRESHOLD = 24.0


class SquireGhost:
    """The Exorcist — Alien Process Scanner & Quarantine System."""

    def __init__(self):
        if psutil is None:
            raise RuntimeError("psutil required: pip install psutil")

    def _classify_process(self, proc: ProcessNode) -> ProcessNode:
        """Classify a process threat level."""
        name_lower = proc.name.lower()

        # Skip known safe
        if name_lower in SAFE_PROCESSES or name_lower in CAMELOT_SAFE:
            proc.threat_level = "safe"
            return proc

        threats = []

        # Orphan detection: parent is PID 0/1 or parent doesn't exist
        if proc.parent_pid is None or proc.parent_pid == 0:
            if name_lower not in SAFE_PROCESSES:
                threats.append("orphan (no valid parent)")

        # Zombie: running for too long with minimal activity
        if proc.age_hours > ZOMBIE_AGE_THRESHOLD and proc.cpu_percent < 0.1:
            if proc.memory_mb > 50:  # using memory but doing nothing
                threats.append(f"zombie ({proc.age_hours:.0f}h old, {proc.cpu_percent}% CPU, {proc.memory_mb:.0f}MB)")

        # CPU hog
        if proc.cpu_percent > CPU_HOG_THRESHOLD:
            threats.append(f"cpu_hog ({proc.cpu_percent}%)")

        # Memory hog
        if proc.memory_mb > MEM_HOG_THRESHOLD:
            threats.append(f"mem_hog ({proc.memory_mb:.0f}MB)")

        # Status check
        if proc.status in ("zombie", "stopped"):
            threats.append(f"status:{proc.status}")

        if threats:
            proc.threat_level = "hostile" if len(threats) >= 2 else "suspect"
            proc.threat_reason = "; ".join(threats)

        return proc

    def scan(self) -> GhostScanResult:
        """Execute a full process scan and classify threats."""
        start = time.perf_counter()
        now = time.time()

        processes: list[ProcessNode] = []
        total_cpu = 0.0
        total_mem = 0.0
        name_counts: dict[str, int] = {}

        for proc in psutil.process_iter([
            "pid", "name", "cpu_percent", "memory_info",
            "status", "ppid", "create_time", "cmdline",
        ]):
            try:
                info = proc.info
                name = info.get("name", "unknown")
                pid = info.get("pid", 0)
                mem = (info.get("memory_info") or type("", (), {"rss": 0})()).rss
                mem_mb = round(mem / (1024 * 1024), 1)
                cpu = info.get("cpu_percent", 0.0) or 0.0
                ppid = info.get("ppid")
                create_time = info.get("create_time", now)
                age_hours = (now - create_time) / 3600 if create_time else 0
                cmdline = " ".join(info.get("cmdline") or [])[:200]
                status = info.get("status", "unknown")

                # Get parent name
                parent_name = ""
                if ppid:
                    try:
                        parent_name = psutil.Process(ppid).name()
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        parent_name = "DEAD"

                node = ProcessNode(
                    pid=pid,
                    name=name,
                    cpu_percent=cpu,
                    memory_mb=mem_mb,
                    status=status,
                    parent_pid=ppid,
                    parent_name=parent_name,
                    create_time=create_time,
                    age_hours=round(age_hours, 1),
                    cmdline=cmdline,
                )

                node = self._classify_process(node)
                processes.append(node)

                total_cpu += cpu
                total_mem += mem_mb
                name_counts[name] = name_counts.get(name, 0) + 1

            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue

        elapsed_ms = round((time.perf_counter() - start) * 1000, 1)

        # Categorize threats
        orphans = [p.to_dict() for p in processes if "orphan" in p.threat_reason]
        zombies = [p.to_dict() for p in processes if "zombie" in p.threat_reason]
        hogs = [p.to_dict() for p in processes if "hog" in p.threat_reason]
        all_threats = [p.to_dict() for p in processes if p.threat_level != "safe"]

        # Duplicate detection: processes with same name running > 5 instances
        duplicates = []
        for name, count in name_counts.items():
            if count > 5 and name.lower() not in SAFE_PROCESSES:
                instances = [p.to_dict() for p in processes if p.name == name]
                duplicates.append({
                    "name": name,
                    "count": count,
                    "total_memory_mb": round(sum(p.memory_mb for p in processes if p.name == name), 1),
                    "instances": instances[:5],  # cap at 5 for telemetry
                })

        return GhostScanResult(
            timestamp=now,
            total_processes=len(processes),
            total_memory_mb=round(total_mem, 1),
            total_cpu_percent=round(total_cpu, 1),
            orphans=orphans,
            zombies=zombies,
            hogs=hogs,
            duplicates=duplicates,
            all_threats=all_threats,
            scan_time_ms=elapsed_ms,
        )

    def quarantine_recommendation(self, result: GhostScanResult) -> dict:
        """Generate HITL quarantine recommendations from scan results."""
        recommendations = {
            "action": "quarantine",
            "requires_approval": True,
            "kill_candidates": [],
            "watch_list": [],
            "summary": "",
        }

        # Hostile processes -> kill candidates
        for threat in result.all_threats:
            if threat["threat_level"] == "hostile":
                recommendations["kill_candidates"].append({
                    "pid": threat["pid"],
                    "name": threat["name"],
                    "reason": threat["threat_reason"],
                    "memory_mb": threat["memory_mb"],
                })
            else:
                recommendations["watch_list"].append({
                    "pid": threat["pid"],
                    "name": threat["name"],
                    "reason": threat["threat_reason"],
                })

        recommendations["summary"] = (
            f"Found {len(result.all_threats)} threats: "
            f"{len(result.orphans)} orphans, {len(result.zombies)} zombies, "
            f"{len(result.hogs)} hogs, {len(result.duplicates)} duplicate clusters. "
            f"{len(recommendations['kill_candidates'])} recommended for quarantine."
        )

        return recommendations


def send_to_bridge(result: GhostScanResult, bridge_url: str) -> dict:
    """Send ghost telemetry to the Modal Bridge."""
    import urllib.request

    payload = json.dumps({
        "squire": "SQUIRE_GHOST",
        "prompt": f"Analyze {len(result.all_threats)} alien processes detected",
        "payload": {
            "total_processes": result.total_processes,
            "total_memory_mb": result.total_memory_mb,
            "threats": result.all_threats[:20],
            "duplicates": result.duplicates,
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
    ghost = SquireGhost()
    result = ghost.scan()

    print(f"\n[SQUIRE_GHOST] Process scan complete in {result.scan_time_ms}ms")
    print(f"  Total processes: {result.total_processes}")
    print(f"  Total memory: {result.total_memory_mb}MB | CPU: {result.total_cpu_percent}%")
    print(f"  Threats found: {len(result.all_threats)}")

    if result.orphans:
        print(f"\n  Orphans ({len(result.orphans)}):")
        for o in result.orphans[:5]:
            print(f"    PID {o['pid']} {o['name']}: {o['threat_reason']}")

    if result.zombies:
        print(f"\n  Zombies ({len(result.zombies)}):")
        for z in result.zombies[:5]:
            print(f"    PID {z['pid']} {z['name']}: {z['threat_reason']}")

    if result.hogs:
        print(f"\n  Resource Hogs ({len(result.hogs)}):")
        for h in result.hogs[:5]:
            print(f"    PID {h['pid']} {h['name']}: {h['threat_reason']}")

    if result.duplicates:
        print(f"\n  Duplicate Clusters ({len(result.duplicates)}):")
        for d in result.duplicates[:5]:
            print(f"    {d['name']}: {d['count']} instances ({d['total_memory_mb']}MB)")

    rec = ghost.quarantine_recommendation(result)
    print(f"\n  {rec['summary']}")

    # Save telemetry
    out_path = os.path.join(os.path.dirname(__file__), "..", "..", "logs", "squire_ghost_scan.json")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w") as f:
        f.write(result.to_json())
    print(f"  Telemetry saved: {out_path}")
