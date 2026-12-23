[中文](./README.zh-CN.md) | **English**

# Greystone Manor (`v0.2`) — `Mind-Runtime` (`MR`) + `MR-Mem` Cognitive Game Harness

**A playable local detective mystery where 6 suspects share zero global context — every alibi, lie, belief revision, permanent black-pen redaction, affect shift, and witness-deferred covert intent runs live in-process on real [`MR-Mem`](https://github.com/Jasonatafricanow/MR-Mem) + [`Mind-Runtime`](https://github.com/Jasonatafricanow/Mind-Runtime) primitives.**

### Live Demo (`forgets` + `[REDACTED]` + `as_of` Time-Travel)

![Live Demo: Censor Black-Pen Redaction -> Wax Seal -> MR-Mem forgets & as_of Time-Travel](./docs/screenshots/en_demo_redaction_xray.gif)
*17s live capture: blacking out Marcus's private clause with the Censor Pen → stamping the wax seal → dashed gray `forgets` edges and `[REDACTED]` tombstones appearing live in `greystone_v3::marcus` → scrubbing the `as_of` timeline (`N8–N10` vanish with zero future leakage while `N5` stays permanently `[REDACTED]`).*

### Live Dual-Tab `MR` Affect & Intent Monitor (`v0.2`)

![Dual-Tab X-Ray: Mind-Runtime Affect, Homeostasis H6, and Intent Lifecycle](./docs/screenshots/en_mr_xray.jpg)
*Live `MR Affect & Intents` drawer (`greystone_marcus`): probing Marcus in the parlor triggers `tamper_cloakroom_trunk`, deferred while Lyndon watches (`candidate → deferred(witness_present)`), then automatically woken by `ON_CONTEXT_CHANGE` when Lyndon moves to the cellar (`deferred → candidate → allowed → completed(tamper_a_prime_executed)`).*

| ADV Interrogation & Live `MR-Mem X-Ray` | 2.25x Optical Magnifier Forensics |
| :---: | :---: |
| ![ADV Interrogation & Live MR-Mem X-Ray Drawer](./docs/screenshots/en_adv_xray.jpg) | ![2.25x Optical Magnifier](./docs/screenshots/en_magnifier.jpg) |
| **3-Pen Folio: Red-Pen `Claim-Pair`** | **Co-located Black-Pen Redaction (`forgets`)** |
| ![3-Pen Notary Folio Red-Pen Press](./docs/screenshots/en_folio_redpen.jpg) | ![Co-located Black-Pen Redaction & Wax Seal](./docs/screenshots/en_folio_redact.jpg) |

---

## Why This Demo Exists (Prompt Roleplay vs. Memory + Mind Runtime)

Most "AI detective games" stuff the whole case into one system prompt and hope the model stays consistent. **Greystone Manor (`v0.2`)** mounts two read-only local runtimes directly in-process — **`MR-Mem` (`TenantTrueSpanPool`, `v0.4.6+`)** for epistemic memory and **`Mind-Runtime` (`MR-Core`)** for step-driven affect, homeostasis, and reconsiderable intents — under a deterministic **`ActionArbiter`**:

| Fragile Prompt-Only AI Roleplay | Greystone Manor `v0.2` (`MR` + `MR-Mem`) | Observable Proof |
| :--- | :--- | :--- |
| **NPCs leak clues they never witnessed** | **6 physically isolated SQLite tenant shards** (`per_user`) — zero shared global context across suspects. | Switch all 6 shards in `X-Ray → MR-Mem Shards` |
| **Sweet-talk easily cracks suspects** | **`SalienceThresholdPolicy` (`H6`)**: unbacked flattery yields only `FAST_ONLY`/`REJECT` and never mutates slow `player_trust`. | `CHECK 03` (60 unbacked flattery turns → `0` slow mutations) |
| **Event time & discovery time blur** | **Bitemporal memory** (`occurred_at_hint` vs `timestamp` + `as_of`) + **action-stepped virtual `GameClock`** (zero wall-clock drift). | Scrub `as_of` slider; idle sleep causes `0.0` decay |
| **Confronting a lie overwrites it** | **Dual-active `contradicts` + `updates` edges** preserve false testimony alongside physical proof (`Claim-Pair`). | Crimson `contradicts` & amber `updates` graph edges |
| **"Forgetting" is easily bypassed** | **Irreversible `forgets` + `[REDACTED]`**: drops erased terms to `0` literal hits even under `as_of`, and breaks blackmail coercion (`leverage_redacted_refused`). | Dual-probe check on `/api/redact-deal` + `CHECK 05` |
| **Actions are scripted by fixed timers** | **Reconsiderable `IntentEngine` + `ActionArbiter`**: presence defers covert tamper (`DEFERRED`), room exit wakes (`ON_CONTEXT_CHANGE`), camping expires via `IntentScheduler.tick()` (`EXPIRED`). | `X-Ray → MR Affect & Intents` live transition chain |
| **Requires paid cloud APIs** | **100% local (`paid_api: forbidden`)**, `< 40ms` offline turn parity, optional `127.0.0.1` Ollama/LM Studio with 0-retry `LLM → TYPED_MAPPING` hallucination fallback. | Standalone ZIP + `16` v3 + `9` v0.2 invariant checks |

---

## 30-Second Quickstart

### Option A — Standalone Release Bundle (Fastest, Zero Extra Clones)

Download `Greystone-Manor-v0.2.0-standalone.zip` from [GitHub Releases](https://github.com/Jasonatafricanow/Greystone-Manor/releases) (bundles read-only `vendor/MR-Mem` + `vendor/Mind-Runtime`), unzip, and start:

```bash
pip install -r requirements.txt

# Windows: double-click v5_webapp/start_v5_game.bat
# macOS / Linux:
bash v5_webapp/start_v5_game.sh
```

Open `http://127.0.0.1:8765/?lang=en` (English) or `http://127.0.0.1:8765` (Chinese) — switch languages live anytime without losing progress.

### Option B — Run From Source & Run Both Regression Suites

Requires Python `3.12+`, `numpy>=1.26,<3`, and read-only local checkouts of [MR-Mem](https://github.com/Jasonatafricanow/MR-Mem) and [Mind-Runtime](https://github.com/Jasonatafricanow/Mind-Runtime):

```bash
git clone https://github.com/Jasonatafricanow/MR-Mem.git
git clone https://github.com/Jasonatafricanow/Mind-Runtime.git
git clone https://github.com/Jasonatafricanow/Greystone-Manor.git
cd Greystone-Manor
pip install -r requirements.txt

python3 v5_webapp/server.py --host 127.0.0.1 --port 8765   # auto-detects ../MR-Mem & ../Mind-Runtime
python3 engine/self_test_v3_all_branches.py                # 16 real MR-Mem branch & rollback checks
python3 engine/test_v02_mr_agency.py                       # 9 real MR + MR-Mem adversarial invariant checks
```

---

## What You Can Inspect Live in Dual-Tab `X-Ray`

- **Tab 1 — `MR-Mem Shards`**: 4-color governance graph (`after`, `updates`, dual-active `contradicts`, dashed gray irreversible `forgets` tombstones) + scrubbable `as_of` bitemporal timeline.
- **Tab 2 — `MR Affect & Intents` (read-only)**: Per-suspect `BehavioralDisposition`, fast (`ContinuousReturnToBaseline`) vs slow (`Accumulator` / `EventOnly`) affect gauges, `Appraisal` route & fallback badges, `Homeostasis` verdicts (`FAST_ONLY` / `SLOW_ACCEPT` / `REJECT`), and full append-only `Intent` lifecycle chains grounded in `MR-Mem` `cited_sb_ids`.
- **Crash-Safe Atomic Rollback**: Folio Page 8 snapshots flush `world_state.json`, `mr_state.json`, and all 6 WAL SQLite shards into a staged directory with a SHA-256 `manifest.json`, fence stale `_bg_worker` jobs with a monotonic `state_epoch`, and reuse a cached read-only encoder (`~49ms` baseline / `~53ms` at 10× shard scale on Windows NTFS).

---

## Honest Scope (`v0.2`) & Documentation

- **Local LLM Mode (`127.0.0.1` only)**: Optional Ollama / LM Studio endpoints power free-form dialogue (guarded by `DeterministicExpressionGuardChain`), ambiguity-gated `AppraisalPath.LLM` (validated against `trusted_evidence_pool` via upstream `SemanticAppraisalProducer` with 0-retry downgrade to `TYPED_MAPPING` on hallucinated SB refs), and optional covert-intent message articulation.
- **Solvability & Embeddings**: Hard solvability across Act 1 & Act 2 is structurally decoupled into a Pure-Forensic Solvability Kernel + `A -> A'` conservation (verified `24/24` across `BehavioralDisposition` hypercube corners & perturbations). Default startup uses zero-download `local-ngram-512` (pass `--bge-dir` for ONNX BGE embeddings).

| Document | Contents |
| :--- | :--- |
| [docs/V0_2_LLM_AGENCY_DESIGN.md](docs/V0_2_LLM_AGENCY_DESIGN.md) | `v0.2` in-process `Mind-Runtime` + `MR-Mem` + `ActionArbiter` architecture, hallucination fallback, `DEFERRED` TTL cleanup, epoch-fenced snapshots, and parametric invariance spec |
| [docs/TECHNICAL_REFERENCE.md](docs/TECHNICAL_REFERENCE.md) | Full Mermaid architecture, 8-primitive mapping table, end-to-end `forgets`/`as_of` trace, 14-route HTTP API, trade-offs, CU verification ledger (1,500+ playtest steps), and directory layout |
| [docs/MR_MEM_GAME_SUBSTRATE_WHITEPAPER_v1_1.md](docs/MR_MEM_GAME_SUBSTRATE_WHITEPAPER_v1_1.md) | Architecture whitepaper v1.1 & empirical test ledger |
| [docs/SCRIPT_BIBLE_V3_BORROWED_CLOCK.md](docs/SCRIPT_BIBLE_V3_BORROWED_CLOCK.md) | Complete dual-track story bible (contains spoilers) |
| [CU_PLAYTEST_TASK_BRIEF.md](CU_PLAYTEST_TASK_BRIEF.md) | Spoiler-free Computer Use blind playtest protocol |

MIT License — see [LICENSE](LICENSE).
