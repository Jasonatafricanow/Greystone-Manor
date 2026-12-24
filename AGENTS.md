# Greystone-Manor Contributor & Agent Instructions

Authority order: current source code (`engine/`, `v5_webapp/`, `cartridge/`) -> executable regression suites (`engine/self_test_v3_all_branches.py`, `engine/test_v02_mr_agency.py`, `engine/test_v03_deep_cognition.py`) -> [docs/V0_3_COGNITIVE_AGENCY_DESIGN.md](docs/V0_3_COGNITIVE_AGENCY_DESIGN.md) & [docs/V0_2_LLM_AGENCY_DESIGN.md](docs/V0_2_LLM_AGENCY_DESIGN.md) -> [docs/TECHNICAL_REFERENCE.md](docs/TECHNICAL_REFERENCE.md) -> `README.md`.

## Hard Architectural & Upstream Boundaries

- **Read-only upstream runtimes (`0` edits)**: Mount `MR-Mem` (`TenantTrueSpanPool`) and `Mind-Runtime` (`MR-Core`) strictly read-only in-process (via `MRMEM_REPO`/`MIND_RUNTIME_REPO`, `vendor/`, or `../`). Never patch upstream repos or mirror character beliefs in shadow JSON outside `MR-Mem`.
- **6-shard physical isolation (`per_user`)**: Keep `victor`, `clara`, `oliver`, `evelyn`, `grace`, and `marcus` strictly isolated across `MR-Mem` shards, `MR` engines, and the `v0.3` `/api/actor/<id>/context` & `/submit-turn` dual-API; verify every `cited_sb_ids` against the actor's own active shard (`BLOCKED` on invalid/archived refs).
- **100% local & zero wall-clock drift**: `paid_api: forbidden`; optional OpenAI-compatible LLM endpoints stay locked to `127.0.0.1`/`localhost` with 0-retry downgrade to `TYPED_MAPPING` on hallucinated SB refs and `DeterministicExpressionGuardChain` filtering. All affect/intent decay uses action-stepped virtual `GameClock` (`0.0` drift while idle).
- **Solvability & crash-safe rollback invariants**: Preserve the Pure-Forensic Solvability Kernel, `A -> A'` evidence conservation, irreversible `forgets` / `[REDACTED]` under `as_of`, and staged SHA-256 `manifest.json` + monotonic `state_epoch` rollback fencing in `engine/snapshot_store.py`.
- **Spoiler boundary**: Keep `CU_PLAYTEST_TASK_BRIEF.md`, UI pre-inspection labels, and pre-ingest cartridges free of hindsight leaks or meta-jargon (`MR-Mem`, `Track A/B`, `L0/L1/L2`); confine case spoilers to `docs/SCRIPT_BIBLE_V3_BORROWED_CLOCK.md`.

## Verification Gates (Real In-Process Kernels Only)

Run all three suites against real `MR-Mem` + `Mind-Runtime` on Python 3.12+ (never replace upstream kernels with shadow mocks; mirrors `.github/workflows/ci.yml` — 38 checks total):
- `python3.12 engine/self_test_v3_all_branches.py` (16 real `MR-Mem` branch, `forgets`/`as_of`, and rollback checks)
- `python3.12 engine/test_v02_mr_agency.py` (9 real `MR` + `MR-Mem` adversarial invariant & solvability checks)
- `python3.12 engine/test_v03_deep_cognition.py` (13 `v0.3.1` ADR-0031 surface, longitudinal, stakeout/relay, night_actions audit, 5-day loop & subagent checks)

## Information Density & Anti-Entropy Ratchets

- **Untrusted boundaries**: HTTP routes (`v5_webapp/server.py`), optional local LLM responses (`engine/mr_bridge.py`), external subagent payloads (`/api/actor/<id>/submit-turn`), and snapshot/cartridge JSON loaders (`engine/snapshot_store.py`, `cartridge/*.json`). Validate once at the boundary; keep `ActionArbiter` deterministic and zero-swallow.
- **Modular split & net-LOC discipline**: Keep generic harness infrastructure in `engine/` (`mr_bridge.py`, `action_arbiter.py`, `snapshot_store.py`, `mrmem_sleep_bridge.py`) and Greystone-specific story routing thin in `v5_webapp/server.py`; prefer shrinking or neutral diffs on fixes/refactors.
