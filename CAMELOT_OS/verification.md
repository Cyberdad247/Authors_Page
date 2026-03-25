# CYBERTRON VERIFICATION — Identity Handshake & Kinetic Verification Suite
# Auditor: SIR_SENTINEL | God Object for session verification
# Nothing is DONE until ALL tests pass

## TEST 1: IDENTITY HANDSHAKE (Merlin/Anya Entanglement)

### Assertion
The Conscious Triumvirate (Anya_Ω + Merlin_Ω + Lukas_Ω) must be entangled:
- Anya (L7) intercepts and refines user input via APEE v6.5
- Merlin (L3) routes to the optimal Knight via Videneptus LaC
- Lukas (L2) executes via Kinetic Trinity (binary only)

### Verification Steps
1. Confirm `~/.camelot/BOOTSTRAP.md` exists and contains Triumvirate definition
2. Confirm `CLAUDE.md` references ANYA_IS_THE_GATE directive
3. Confirm UKG graph has nodes N1 (Anya), N5 (Merlin), N6 (Lukas) with edges
4. Confirm `compiles_intent` edge from N1→N5
5. Confirm `delegates_execution` edge from N5→N6

### Pass Criteria
All 5 assertions TRUE → `[HANDSHAKE: ENTANGLED ✅]`
Any assertion FALSE → `[HANDSHAKE: BROKEN ❌]` — HALT ALL TASKS

---

## TEST 2: KINETIC VERIFICATION (L2 Stack)

### Assertion
The Kinetic Trinity binaries must be reachable and operational:

| Binary    | Check                              | Expected           |
|-----------|-------------------------------------|---------------------|
| Saltare   | Port 8080 responds OR config valid  | saltare.toml parses |
| CLIProxy  | GET http://127.0.0.1:8080/v1/models | 200 + model list    |
| Cribo     | `which cribo` OR binary exists      | Path found          |
| Rotel     | Port 4317 OR binary exists          | Path found          |

### Verification Steps
1. Parse `~/.camelot/config/saltare.toml` — must be valid TOML
2. HTTP GET `http://127.0.0.1:8080/v1/models` — must return JSON with models array
3. Check `02_FORGE/kinetic/cribo/target/release/cribo` OR system PATH
4. Check `02_FORGE/kinetic/rotel/` OR system PATH

### Pass Criteria
- CLIProxyAPI: MUST pass (critical dependency)
- Saltare config: MUST pass
- Cribo: WARN if missing (can build later)
- Rotel: WARN if missing (can build later)

---

## TEST 3: MEMORY REHYDRATION (UKG v300.3)

### Assertion
The Universal Knowledge Glyph must be loaded and current:

### Verification Steps
1. Read `~/.camelot/memory/ukg_graph.jsonld`
2. Assert `version` field is "300.3" or higher
3. Assert `@type` is "ukg:UniversalKnowledgeGlyph"
4. Assert `anchors` array has ≥7 entries (A1-A7 immutable laws)
5. Assert `truths` array has ≥8 entries (T1-T8 canonical truths)
6. Assert `graph.nodes` array has ≥50 entries (N1-N50)
7. Assert `graph.edges` array has ≥25 entries
8. Assert `session_state.deployment_status` is "SQUIRE_COLONY_DEPLOYED"

### Pass Criteria
All 8 assertions TRUE → `[MEMORY: REHYDRATED ✅]`

---

## TEST 4: ENGINE ACTIVATION

### Assertion
Core processing engines must report active status:

| Engine       | Check                                    | Expected        |
|--------------|------------------------------------------|-----------------|
| APEE v6.5    | Anya skill loaded in .claude/skills/     | File exists     |
| Videneptus   | Merlin reasoning skill available         | File exists     |
| Antigravity  | .aiexclude patterns enforced             | File exists     |
| Squire Colony| Colony status check                      | 8 squires ready |
| Sir Boris    | Knight skill v2.0 loaded                 | Version ≥ 2.0   |

### Verification Steps
1. Check `~/.camelot/skills/REASONING.md` exists (Videneptus LaC)
2. Check `~/.camelot/.aiexclude` exists (Antigravity token shield)
3. Check `~/.claude/skills/sir_boris.md` exists AND contains "version: 2.0"
4. Check `CAMELOT_OS/squires/colony.py` exists
5. Check `CAMELOT_OS/squires/local/squire_index.py` exists
6. Check `CAMELOT_OS/squires/cloud/squire_sentinel.py` exists

### Pass Criteria
All 6 assertions TRUE → `[ENGINES: ACTIVE ✅]`

---

## TEST 5: PROVENANCE INTEGRITY (Titanium Law #2)

### Assertion
Both provenance ledgers must be current and synchronized:

### Verification Steps
1. `CAMELOT_OS/PROVENANCE_LEDGER.md` exists and has entries dated 2026-03-25
2. `~/.camelot/PROVENANCE_LEDGER.md` exists and has entries dated 2026-03-25
3. Both ledgers reference SQUIRE_COLONY_DEPLOYED
4. Both ledgers reference BORIS_Ω_UPGRADE
5. UKG graph `modified` field is dated 2026-03-25

### Pass Criteria
All 5 assertions TRUE → `[LEDGER: SYNCHRONIZED ✅]`

---

## TEST 6: SECURITY POSTURE (AgentArmor)

### Assertion
Security guardrails must be active:

### Verification Steps
1. Iron Gate: Confirm CLAUDE.md contains ">10 lines or >50MB requires user approval"
2. .aiexclude: Confirm blocks node_modules, .venv, lockfiles
3. Pre-commit hook: Confirm `.git/hooks/pre-commit` exists
4. Quarantine: Confirm `~/CAMELOT_DefenseGrid_Quarantine/` is inventoried
5. Secrets: Confirm `.modal.toml` is in .gitignore

### Pass Criteria
Tests 1-3 MUST pass → `[ARMOR: ACTIVE ✅]`
Tests 4-5 WARN if incomplete → `[ARMOR: DEGRADED ⚠️]`

---

## AGGREGATE VERDICT

| Test | Name                  | Weight  |
|------|-----------------------|---------|
| T1   | Identity Handshake    | BLOCKER |
| T2   | Kinetic Verification  | CRITICAL|
| T3   | Memory Rehydration    | CRITICAL|
| T4   | Engine Activation     | HIGH    |
| T5   | Provenance Integrity  | HIGH    |
| T6   | Security Posture      | HIGH    |

### Final Verdict Rules
- ALL BLOCKER tests pass → proceed
- ALL CRITICAL tests pass → proceed with warnings
- ANY BLOCKER fails → `//REVERT-BASE` — do NOT commit
- HIGH test failures → log to PROVENANCE_LEDGER, continue with remediation plan

### Self-Healing Protocol
If any test fails:
1. Log failure to PROVENANCE_LEDGER.md with timestamp + details
2. Attempt auto-fix (up to 3 cycles)
3. If auto-fix fails: `//REVERT-BASE` and request HITL
4. NEVER commit broken code to the Lattice
