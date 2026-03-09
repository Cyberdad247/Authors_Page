"""Camelot OS HUD -- Rich terminal dashboard.

Provides a full-screen heads-up display showing:
  - System status and bridge health
  - Active LLM providers and models
  - Knight roster and performance stats
  - Execution history
  - Interactive command prompt
"""

import os
import sys
import time
import json

# Fix Windows encoding before anything else
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

import logging
import io

CAMELOT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, CAMELOT_DIR)

# Suppress ALL kernel noise during import (fd-level redirect catches C-level prints)

def _silence_kernel(func):
    """Run func with stdout/stderr silenced at fd level."""
    devnull_fd = os.open(os.devnull, os.O_WRONLY)
    old_out_fd = os.dup(1)
    old_err_fd = os.dup(2)
    old_stdout, old_stderr = sys.stdout, sys.stderr
    os.dup2(devnull_fd, 1)
    os.dup2(devnull_fd, 2)
    sys.stdout = io.StringIO()
    sys.stderr = io.StringIO()
    logging.disable(logging.CRITICAL)
    try:
        return func()
    except Exception:
        return None
    finally:
        logging.disable(logging.NOTSET)
        sys.stdout = old_stdout
        sys.stderr = old_stderr
        os.dup2(old_out_fd, 1)
        os.dup2(old_err_fd, 2)
        os.close(devnull_fd)
        os.close(old_out_fd)
        os.close(old_err_fd)

# Pre-load bridge silently — suppress ALL output channels
import builtins
_real_print = builtins.print
_real_stdout, _real_stderr = sys.stdout, sys.stderr
builtins.print = lambda *a, **k: None
sys.stdout = io.StringIO()
sys.stderr = io.StringIO()
logging.disable(logging.CRITICAL)
bridge = None
try:
    import bridge as _bridge_mod
    bridge = _bridge_mod
    if bridge.is_available():
        bridge.get_bridge_status()
except Exception:
    bridge = None
builtins.print = _real_print
sys.stdout = _real_stdout
sys.stderr = _real_stderr
logging.disable(logging.NOTSET)
# Re-apply Windows encoding fix after restoring stdout/stderr
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.layout import Layout
from rich.text import Text
from rich.live import Live
from rich.columns import Columns
from rich.prompt import Prompt
from rich import box

console = Console()

# ── ASCII Banner ──────────────────────────────────────────────────────

BANNER = r"""[bold bright_yellow]
   ____                      _       _      ___  ____
  / ___|__ _ _ __ ___   ___ | | ___ | |_   / _ \/ ___|
 | |   / _` | '_ ` _ \ / _ \| |/ _ \| __| | | | \___ \
 | |__| (_| | | | | | |  __/| | (_) | |_  | |_| |___) |
  \____\__,_|_| |_| |_|\___||_|\___/ \__|  \___/|____/
[/]
[dim]  v300.0 Universal Singularity | Kinetic Edge Active[/]"""


# ── Component Panels ──────────────────────────────────────────────────

def _suppress_kernel_noise(func):
    """Run a function with ALL output suppressed (including audit hooks)."""
    old_out, old_err = sys.stdout, sys.stderr
    old_print = builtins.print
    builtins.print = lambda *a, **k: None
    sys.stdout = io.StringIO()
    sys.stderr = io.StringIO()
    try:
        return func()
    finally:
        builtins.print = old_print
        sys.stdout = old_out
        sys.stderr = old_err


def _build_bridge_panel():
    """Build the bridge status panel."""
    try:
        status = _suppress_kernel_noise(bridge.get_bridge_status) if bridge else None
        if not status:
            return Panel("[red]Bridge unavailable[/]", title="Bridge", border_style="red")
    except Exception:
        return Panel("[red]Bridge unavailable[/]", title="Bridge", border_style="red")

    table = Table(show_header=False, box=None, padding=(0, 1))
    table.add_column("Component", style="cyan", width=18)
    table.add_column("Status", width=12)

    categories = {
        "Security": ["iron_gate", "warden", "zenith"],
        "Reasoning": ["mgv", "planning_engine", "council_debate"],
        "Infra": ["excalibur", "think_tank", "cartridges_os"],
        "Storage": ["vault", "titan_omega"],
    }

    for category, comps in categories.items():
        for comp in comps:
            state = status["components"].get(comp, "?")
            style = "green" if state == "active" else "red"
            table.add_row(comp, f"[{style}]{state}[/]")

    active = sum(1 for s in status["components"].values() if s == "active")
    total = len(status["components"])
    title = f"Kernel Bridge [{active}/{total}]"
    color = "green" if active >= 9 else "yellow" if active >= 5 else "red"
    return Panel(table, title=title, border_style=color)


def _build_llm_panel():
    """Build the LLM providers panel."""
    try:
        from llm_router import list_available
        providers = list_available()
    except Exception as e:
        return Panel(f"[red]LLM Router error: {e}[/]", title="LLM Providers", border_style="red")

    table = Table(show_header=False, box=None, padding=(0, 1))
    table.add_column("Provider", style="cyan", width=12)
    table.add_column("Status", width=10)
    table.add_column("Model", style="dim", width=22)

    for p in providers:
        status = p["status"]
        if "ready" in status:
            style = "green"
        elif status == "no_key":
            style = "yellow"
        else:
            style = "red"
        table.add_row(p["name"], f"[{style}]{status}[/]", p["default_model"])

    ready = sum(1 for p in providers if "ready" in p["status"])
    return Panel(table, title=f"LLM Providers [{ready}/{len(providers)}]",
                 border_style="bright_blue")


def _build_knights_panel():
    """Build the knights roster panel."""
    try:
        from camelot import _discover_knights, _knight_registry
        _discover_knights()
        knights = _knight_registry
    except Exception:
        knights = {}

    if not knights:
        return Panel("[dim]No knights loaded[/]", title="Knights", border_style="bright_magenta")

    table = Table(show_header=False, box=None, padding=(0, 1))
    table.add_column("Knight", style="bold", width=16)
    table.add_column("Role", style="dim", width=28)

    for key, knight in knights.items():
        table.add_row(knight.name, knight.specialty)

    return Panel(table, title=f"Knights [{len(knights)}]", border_style="bright_magenta")


def _build_stats_panel():
    """Build execution statistics panel."""
    try:
        from ouroboros import get_stats, get_history
        stats = get_stats()
        history = get_history(5)
    except Exception:
        return Panel("[dim]No stats[/]", title="Stats", border_style="dim")

    lines = []
    total_runs = sum(s.get("total_runs", 0) for s in stats)
    total_ok = sum(s.get("successes", 0) for s in stats)
    pct = (total_ok / total_runs * 100) if total_runs else 0
    lines.append(f"[bold]{total_runs}[/] executions | [green]{pct:.0f}%[/] success")

    if history:
        lines.append("")
        lines.append("[dim]Recent:[/]")
        for h in history[:3]:
            ts = h["timestamp"][11:19]
            st = "[green]OK[/]" if h["status"] == "success" else "[red]ERR[/]"
            lines.append(f"  {ts} {st} {h['directive'][:40]}")

    return Panel("\n".join(lines), title="Ouroboros Stats", border_style="bright_cyan")


def _build_env_panel():
    """Build environment info panel."""
    lines = []
    lines.append(f"[cyan]OS Root:[/] {os.path.expanduser('~/CAMELOT_OS')}")
    lines.append(f"[cyan]CLI:[/]     {CAMELOT_DIR}")
    lines.append(f"[cyan]Python:[/]  {sys.version.split()[0]}")

    # Check Ollama
    try:
        import httpx
        resp = httpx.get(f"http://127.0.0.1:11434/api/tags", timeout=2)
        models = resp.json().get("models", [])
        lines.append(f"[cyan]Ollama:[/]  [green]online[/] ({len(models)} models)")
    except Exception:
        lines.append("[cyan]Ollama:[/]  [red]offline[/]")

    # Check env keys
    keys_present = []
    for env_var in ["GOOGLE_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY",
                    "XAI_API_KEY", "MISTRAL_API_KEY", "OPENROUTER_API_KEY"]:
        if os.environ.get(env_var):
            keys_present.append(env_var.split("_")[0].lower())
    if keys_present:
        lines.append(f"[cyan]API Keys:[/] {', '.join(keys_present)}")
    else:
        lines.append("[cyan]API Keys:[/] [yellow]none set (use env vars)[/]")

    return Panel("\n".join(lines), title="Environment", border_style="dim")


# ── HUD Rendering ────────────────────────────────────────────────────

def render_hud():
    """Render the full HUD dashboard."""
    console.clear()
    console.print(BANNER)
    console.print()

    # Build all panels with noise suppressed
    bridge_p = _suppress_kernel_noise(_build_bridge_panel)
    llm_p = _suppress_kernel_noise(_build_llm_panel)
    knights_p = _suppress_kernel_noise(_build_knights_panel)
    stats_p = _suppress_kernel_noise(_build_stats_panel)
    env_p = _suppress_kernel_noise(_build_env_panel)

    # Top row: Bridge + LLM
    top = Columns([bridge_p, llm_p], equal=True, expand=True)
    console.print(top)

    # Middle row: Knights + Stats
    mid = Columns([knights_p, stats_p], equal=True, expand=True)
    console.print(mid)

    # Bottom: Environment
    console.print(env_p)
    console.print()


def render_compact_status():
    """Render a single-line compact status bar."""
    def _collect():
        parts = []
        # Bridge
        try:
            status = bridge.get_bridge_status() if bridge else None
            if status:
                active = sum(1 for s in status["components"].values() if s == "active")
                total = len(status["components"])
                parts.append(("green" if active >= 9 else "yellow", f"Bridge {active}/{total}"))
            else:
                parts.append(("red", "Bridge offline"))
        except Exception:
            parts.append(("red", "Bridge offline"))

        # LLM
        try:
            from llm_router import list_available
            providers = list_available()
            ready = sum(1 for p in providers if "ready" in p["status"])
            parts.append(("bright_blue", f"LLM {ready}/{len(providers)}"))
        except Exception:
            parts.append(("red", "LLM error"))

        # Ollama
        try:
            import httpx
            resp = httpx.get("http://127.0.0.1:11434/api/tags", timeout=2)
            n = len(resp.json().get("models", []))
            parts.append(("green", f"Ollama {n}m"))
        except Exception:
            parts.append(("red", "Ollama off"))

        return parts

    parts = _suppress_kernel_noise(_collect)
    if parts:
        formatted = f"  [dim]|[/] ".join(f"[{c}]{t}[/]" for c, t in parts)
        console.print(formatted)


# ── Interactive Mode ──────────────────────────────────────────────────

HELP_TEXT = """[bold]Commands:[/]
  [cyan]exec[/] <directive>     Execute through knight pipeline
  [cyan]ask[/] <question>       Ask LLM directly (uses fallback chain)
  [cyan]ask@<provider>[/] <q>   Ask specific provider (gemini, openai, ollama, grok, mistral)
  [cyan]knights[/]              List available knights
  [cyan]bridge[/]               Show bridge status
  [cyan]llm[/]                  Show LLM providers
  [cyan]warden[/] <cmd>         Warden security (status/lockdown/unlock/audit)
  [cyan]memory[/] <cmd>         Titan Omega memory (status/query/session/store)
  [cyan]plan[/] <cmd>           Planning engine (list/create/next/complete)
  [cyan]kernel[/] <intent>      Route through Excalibur kernel
  [cyan]history[/]              Execution history
  [cyan]stats[/]                Performance stats
  [cyan]hud[/]                  Refresh HUD display
  [cyan]help[/]                 Show this help
  [cyan]exit[/]                 Exit Camelot OS
"""


def _handle_ask(line: str):
    """Handle ask commands with provider routing."""
    from llm_router import chat

    # Parse provider prefix: ask@gemini, ask@ollama, etc.
    provider = None
    if line.startswith("ask@"):
        parts = line.split(" ", 1)
        provider = parts[0][4:]  # after "ask@"
        prompt = parts[1] if len(parts) > 1 else ""
    else:
        prompt = line[4:].strip() if line.startswith("ask ") else line

    if not prompt:
        console.print("[yellow]Usage: ask <question> or ask@provider <question>[/]")
        return

    system = ("You are a Camelot OS assistant. Be concise, direct, and helpful. "
              "Respond in markdown format when appropriate.")

    provider_label = f"@{provider}" if provider else "auto"
    console.print(f"  [dim]Routing to {provider_label}...[/]")

    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": prompt},
    ]

    start = time.time()
    result = chat(messages, provider=provider)
    elapsed = int((time.time() - start) * 1000)

    if result.get("error"):
        console.print(f"[red]  Error: {result['error']}[/]")
        if result.get("fallback_errors"):
            for err in result["fallback_errors"]:
                console.print(f"[dim]    {err}[/]")
        return

    # Display response
    console.print(f"\n[bold bright_blue]{result['provider']}[/]/{result['model']} "
                  f"[dim]({elapsed}ms, {result['usage'].get('completion_tokens', '?')} tokens)[/]\n")
    console.print(Panel(result["content"], border_style="bright_blue", padding=(1, 2)))

    if result.get("fallback_errors"):
        console.print(f"[dim]  Fallback chain: {', '.join(e.split(':')[0] for e in result['fallback_errors'])} -> {result['provider']}[/]")

    # Log to ouroboros
    try:
        from ouroboros import log_execution
        log_execution(prompt, "ASK", "LLM", 1, f"LLM/{result['provider']}",
                      "success", result["content"][:500], elapsed)
    except Exception:
        pass


def _handle_cli_command(line: str):
    """Route a command through the existing camelot CLI."""
    import subprocess
    camelot_py = os.path.join(CAMELOT_DIR, "camelot.py")
    try:
        result = subprocess.run(
            [sys.executable, camelot_py] + line.split(),
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=60,
        )
        if result.stdout:
            console.print(result.stdout.rstrip())
        if result.stderr:
            # Filter out kernel noise
            for stderr_line in result.stderr.splitlines():
                if any(skip in stderr_line for skip in [
                    "[ENFORCER]", "[Cap-Graph]", "[Judge]", "[AUDIT ERROR]",
                    "[MCP_ADAPTER]", "Graph]", "Flux]"
                ]):
                    continue
                console.print(f"[dim]{stderr_line}[/]")
    except subprocess.TimeoutExpired:
        console.print("[red]Command timed out (60s)[/]")
    except Exception as e:
        console.print(f"[red]Error: {e}[/]")


def interactive():
    """Run the interactive Camelot OS shell."""
    render_hud()

    while True:
        try:
            console.print()
            line = Prompt.ask("[bold bright_yellow]camelot[/]").strip()
        except (KeyboardInterrupt, EOFError):
            console.print("\n[dim]Exiting Camelot OS.[/]")
            break

        if not line:
            continue

        cmd = line.split()[0].lower()

        if cmd in ("exit", "quit", "q"):
            console.print("[dim]Exiting Camelot OS.[/]")
            break
        elif cmd == "help":
            console.print(HELP_TEXT)
        elif cmd == "hud":
            render_hud()
        elif cmd == "clear":
            console.clear()
        elif cmd in ("ask", ) or cmd.startswith("ask@"):
            _handle_ask(line)
        elif cmd == "llm":
            console.print(_build_llm_panel())
        elif cmd == "exec":
            _handle_cli_command(line)
        elif cmd in ("knights", "history", "stats", "bridge", "cartridges",
                     "export", "warden", "memory", "plan", "kernel", "vault"):
            _handle_cli_command(line)
        else:
            # Treat as an exec directive by default
            _handle_cli_command(f"exec \"{line}\"")


# ── Entry Point ──────────────────────────────────────────────────────

def main():
    """Main entry point for camelot-os command."""
    import argparse
    parser = argparse.ArgumentParser(prog="camelot-os", description="Camelot OS HUD Terminal")
    parser.add_argument("--no-hud", action="store_true", help="Skip HUD, go straight to prompt")
    parser.add_argument("--status", action="store_true", help="Show compact status and exit")
    parser.add_argument("--ask", nargs="*", help="Quick ask and exit")
    parser.add_argument("--provider", "-p", help="LLM provider for --ask")
    args = parser.parse_args()

    if args.status:
        render_compact_status()
        return

    if args.ask:
        prompt = " ".join(args.ask)
        from llm_router import quick_ask
        result = quick_ask(prompt, provider=args.provider)
        console.print(result)
        return

    interactive()


if __name__ == "__main__":
    main()
