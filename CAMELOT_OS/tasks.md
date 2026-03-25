# CYBERTRON TASKS — Atomic Engineering Work Items
# Executor: SIR_FORGE | Conductor: LUKAS_Ω
# Iron Gate Rule: Each task ≤10 net lines unless HITL approved

## PRIORITY 1: CRITICAL SECURITY (Do Now)

### T7: Rotate .modal.toml Credentials
- **Knight:** SIR_SENTINEL
- **Action:** Regenerate Modal API token, update .modal.toml, verify auth
- **Files:** ~/.modal.toml
- **Gate:** HITL required (credential modification)
- **Command:** `modal token new`
- **Verify:** `modal profile list` shows active workspace

### T8: Quarantine Audit
- **Knight:** SIR_SENTINEL + SQUIRE_GHOST
- **Action:** Inventory CAMELOT_DefenseGrid_Quarantine/, classify contents, recommend disposition
- **Files:** ~/CAMELOT_DefenseGrid_Quarantine/
- **Gate:** HITL required (contains browser creds + SSH key)
- **Verify:** All items classified as KEEP/ROTATE/PURGE

## PRIORITY 2: KINETIC READINESS

### T3: Start Heartbeat Daemon
- **Knight:** LUKAS_Ω
- **Action:** Launch heartbeat.go in background, verify 5s polling cycle
- **Files:** ~/cmd/pulse/heartbeat.go
- **Gate:** Auto (read-only monitoring)
- **Command:** `go run ~/cmd/pulse/heartbeat.go &`
- **Verify:** Process running, RAM < 8GB confirmed

### T5: Validate Saltare Config
- **Knight:** LUKAS_Ω
- **Action:** Parse saltare.toml, verify 4-tier fallback chain, test MCP routing
- **Files:** ~/.camelot/config/saltare.toml
- **Gate:** Auto (read-only)
- **Verify:** Config parses without error, fallback chain intact

### T4: Deploy OmniRoute Gateway
- **Knight:** SIR_BORIS
- **Action:** `npx omniroute` on port 20128, configure API key routing
- **Files:** New config at ~/.camelot/config/omniroute.json
- **Gate:** HITL (new network service)
- **Command:** `npx omniroute --port 20128`
- **Verify:** GET http://localhost:20128/v1/models returns model list

### T6: Bridge CLIProxyAPI → OmniRoute
- **Knight:** SIR_BORIS
- **Action:** Configure CLIProxyAPI to route external calls through OmniRoute
- **Depends:** T4
- **Files:** ~/CLIProxyAPI/config.yaml
- **Gate:** HITL (proxy config change)
- **Verify:** API call via :8080 routes through :20128

## PRIORITY 3: CLEANUP & OPTIMIZATION

### T10: Deduplicate MCP Config
- **Knight:** SIR_SYNTAX
- **Action:** Audit .gemini/settings.json, .codex/settings.json, .claude.json for duplicate MCP server entries. Create canonical source, symlink or reference.
- **Files:** ~/.gemini/settings.json, ~/.codex/settings.json, ~/.claude.json
- **Gate:** HITL (multi-file config change)
- **Verify:** Single source of truth for MCP servers

### T11: Cargo Clean Bloated Targets
- **Knight:** LUKAS_Ω
- **Action:** Run `cargo clean` in 02_FORGE/kinetic/rustdesk-server/ and other bloated Rust projects
- **Files:** 02_FORGE/kinetic/*/target/
- **Gate:** HITL (>50MB deletion)
- **Estimate:** ~5GB recovery
- **Verify:** `du -sh 02_FORGE/kinetic/*/target/` shows reduction

### T12: Run Squire Triage Pipeline
- **Knight:** SIR_BORIS (Colony Commander)
- **Action:** Execute SCAN → JUDGE → SENTINEL pipeline on CAMELOT_OS
- **Command:** `python -m squires.colony triage CAMELOT_OS/`
- **Gate:** HITL at SENTINEL stage (before any purge)
- **Verify:** Triage report generated in logs/

### T13: Consolidate Docker Compose
- **Knight:** SIR_SYNTAX
- **Action:** Populate empty docker-compose.yml with service definitions matching current individual scripts
- **Files:** ~/docker-compose.yml
- **Gate:** HITL (infrastructure change)
- **Verify:** `docker compose config` validates without error

## PRIORITY 4: IP FORTRESS

### T9: Add Copyright Headers
- **Knight:** SIR_SENTINEL
- **Action:** Add standard copyright header to all .py, .ts, .rs, .go source files. Integrate check into CI/CD.
- **Files:** All source files + .github/workflows/verify_os.yml
- **Gate:** HITL (mass file modification)
- **Template:**
  ```
  # Copyright (c) 2026 Invisioned Marketing Inc. All rights reserved.
  # Camelot Apex OS — CONFIDENTIAL AND PROPRIETARY
  ```
- **Verify:** `grep -rL "Copyright" --include="*.py" 01_KERNEL/` returns empty

## EXECUTION RULES
1. Each task must be atomic — one clear deliverable
2. All file writes logged to PROVENANCE_LEDGER.md (Titanium Law #2)
3. Iron Gate: >10 net lines requires `[HITL ✅]` approval
4. No vibe coding — extract UKG metadata before writing
5. If a task fails verification: `//REVERT-BASE` immediately
6. Tasks execute in priority order unless dependency requires reorder
