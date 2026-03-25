---
name: vocal
description: "//vocal — Sir Boris Voice OS bootstrap. Deploys multi-persona LiveKit Voice OS via NotebookLM Cloud Brain."
author: Sir Boris (The Polyglot Architect)
version: 1.0
---

# //vocal — Voice OS Bootstrap Protocol

**Executor:** Sir Boris (The Polyglot Architect)
**Directive:** Autonomous deployment of multi-persona LiveKit Voice OS via NotebookLM

## Prerequisites
- NotebookLM MCP server authenticated (`nlm login`)
- CLIProxyAPI running on port 8080
- OmniRoute available on port 20128
- ElevenLabs or Cartesia Voice API keys configured

## Execution Sequence

### PHASE 1: The Oracle Phase (AST-Aware Plan Mode)
```
[PLAN] Mapping local directory structure...
[PLAN] Installing notebooklm-mcp-cli...
[PLAN] Establishing nlm auth cookies...
[PLAN] Mapping AST: OmniRoute (port 20128) -> LiveKit audio endpoints
```
1. Enter Plan Mode — map local directory
2. Verify `notebooklm-mcp-cli` is installed: `nlm --version`
3. Verify auth: `nlm login` if needed
4. Map OmniRoute binding to LiveKit endpoints
5. Generate `vocal_plan.md` with endpoint topology

### PHASE 2: The Veritas Phase (13-Agent Antagonistic Critique)
```
[REVIEW] Extracting persona Souls from NotebookLM...
[REVIEW] Mapping Proteus MPI vectors...
[REVIEW] Validating Voice ID assignments...
```
1. Query Living Camelot-OS notebook for persona definitions
2. Extract Proteus MPI vectors and SkillGraph4 hierarchies
3. Map each persona to distinct Voice ID (ElevenLabs/Cartesia)
4. Critique: latency check, persona distinctness, audio routing validation
5. Generate `vocal_critique.md`

### PHASE 3: The Lazarus Phase (E2E Self-Healing)
```
[EXECUTE] Finalizing Saltare gateway routing...
[VALIDATE] Running mock voice interruption test...
[HEAL] Auto-fixing audio routing bugs...
```
1. Configure Saltare Semantic Gateway for voice intent -> kinetic code translation
2. Spin up headless browser via Vercel Agent Browser CLI
3. Run mock voice interruption test (Join + interruptibility)
4. If test fails: diagnose, fix, re-validate (up to 3 cycles)
5. Hand live microphone to user

## Output
- `vocal_plan.md` — Endpoint topology and binding map
- `vocal_critique.md` — Persona/voice validation results
- Live Voice OS on OmniRoute port 20128
