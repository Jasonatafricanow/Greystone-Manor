# `v0.3` Architecture Design: Deep `MR` + `MR-Mem` Primitives, Multi-Actor Simulation & Modular Harness

> **Status**: Implementation Spec (Target: `v0.3.0`)  
> **Upstream Dependencies (Read-Only, `0` edits)**: `Jasonatafricanow/MR-Mem` (`v0.4.6+`) + `Jasonatafricanow/Mind-Runtime` (`v0.3.4+`)  
> **Hard Constraints**: `paid_api: forbidden`, zero upstream edits, zero wall-clock drift, 100% backward compatibility with `v0.1` (16/16) and `v0.2` (9/9) regression suites, structurally decoupled Pure-Forensic Solvability Kernel.

---

## 1. Four Untapped Upstream Primitives Mounted in `v0.3`

| Upstream Module | Mounted Role in `Greystone Manor v0.3` | Observable Verification |
| :--- | :--- | :--- |
| `mind_runtime.surface.adapter` (`SurfaceProductionAdapter`) + `expression.expression_map` (`map_surface_to_qualitative_guidance`) | Replaces hand-rolled `if/elif` prompt guidance with frozen ADR-0031 `surface-v1-candidate` v2 AST projection (`recipe_digest = 4f37f46f...`) over 7 coupled `agent.affect.*` roots + `BehavioralDisposition` → `directness / restraint / warmth` bands | `surface.status == "AVAILABLE"`, verified `recipe_digest` & `controls.values` rendered live in X-Ray Tab 2 |
| `mind_runtime.emotional_transition.history` (`BoundedHistoricalContextAdapter`) + `PatternMatchSummary` | Queries each actor's own isolated `MR-Mem` shard (read-only) to populate `SemanticAppraisalContext.history` with bounded `HistoricalContextItem`s and cross-turn `PatternMatchSummary` (detecting repeated bluffs, repeated threat probes, prior contradictions, or sealed deals) | Repeated probes / flattery increment `match_count >= 2`, shifting appraisal salience & showing pattern badges in X-Ray Tab 2 |
| `mind_runtime.emotional_transition.longitudinal` (`derive_longitudinal_affect_view`) | Tracks per-occurrence `LongitudinalAffectRecord`s (`source_occurrence_id`, `source_occurred_at`, `assessed_at`, `valence`, repair signals) and computes **`as_of`-sliced `AffectRevisionTrajectory`** (e.g., Evelyn's attitude toward `occ-clara-2140-tea` shifting `negative → positive` after bitemporal clarification) | Scrubbing X-Ray `as_of` slider time-travels BOTH Tab 1 (`MR-Mem`) and Tab 2 (`Longitudinal Affect`) with zero future leakage |
| `mr_mem_aml.truespan.sleep_protocol` + `stretch` (`build_stretches_from_store`) + `inspiration_trigger` (`check_inspiration_hard_gates`, `EPISTEMIC_DOWNGRADE_PREFIX`) | Replaces static hardcoded `advance_night` epiphanies with real `sleep_prepare(DREAM)` + live Stretch/Inspiration synthesis grounded in each witness's actual Day-1 `MR-Mem` blocks (`support_sb_ids`, H1–H4 gate audit) | Day-2 epiphanies dynamically reflect live Day-1 events (e.g., Clara witnessing Marcus's trunk tamper) with verifiable `support_sb_ids` |

---

## 2. Three New Playable Cognitive-Deduction Mechanics

1. **Stakeout / Catch Red-Handed (`POST /api/stakeout`)**:
   - Player steps out of the current room (or watches an adjacent room) for `+5 virtual minutes` (`GameClock` advances, triggering `ON_CONTEXT_CHANGE("stakeout_lure")`).
   - If any suspect holds an active `DEFERRED(witness_present)` `TAMPER_EVIDENCE` intent in the watched room, the intent wakes (`DEFERRED → CANDIDATE → ALLOWED`), and `ActionArbiter` intercepts it as **`CAUGHT_IN_THE_ACT`**:
     - Preserves physical evidence (prevents silent destruction), records a `standing=True` eyewitness `contradicts` SB in the culprit's shard, unlocks the corresponding claim, spikes culprit `alarm` & `guilt_pressure`, and awards `+4%` Trust.
   - If no covert intent wakes, virtual time still advances `+5m` (fast affect decays, `IntentScheduler.tick()` advances TTLs) — genuine tactical risk/reward.
2. **Epistemic Relay (`POST /api/relay-claim`)**:
   - Player deliberately shares a verified folio claim with a suspect, writing an explicit cross-source epistemic SB (`facets=["转述证词", "认知三角"]`, `relayed_claim_id`) into that suspect's `MR-Mem` shard and stepping their `MR` engine (`HistoricalContext` + `Surface` + `Longitudinal` + `IntentEngine`).
   - Enables active psychological triangulation (e.g., telling Marcus that Oliver talked about the Old Oak Tavern, or telling Evelyn that Clara verified the bitter tea without almond odor).
3. **Action-Stepped Unseen-Room `NPC ↔ NPC` WorldSimulationTick**:
   - Strictly action-stepped (zero background wall-clock drift; runs bounded `<= 1` unseen-room exchange per qualifying player action when `>= 2` suspects occupy a room without the player).
   - Evaluates eligible room pairs (`marcus ↔ oliver`, `clara ↔ evelyn`, `clara ↔ grace`, `victor ↔ evelyn`) through `ActionArbiter` (`RUMOR_RELAY` / `COUNTER_ALLIANCE` / `COORDINATE_ALIBI`), writing real cross-tenant `MR-Mem` SBs, stepping both actors' `MR` states, and emitting subtle 1920s sensory fog cues without leaking private content.

---

## 3. Clean Modular Split (`engine/` vs. `v5_webapp/`)

To separate reusable cognitive harness infrastructure from Greystone-specific story content:

- `engine/snapshot_store.py`: Crash-safe staged-directory + SHA-256 `manifest.json` snapshot/rollback + `.pre_rollback_*` recovery + `state_epoch` fencing.
- `engine/mrmem_sleep_bridge.py`: Real `MR-Mem` `sleep_prepare(DREAM)` + `build_stretches_from_store` + `Inspiration` H1–H4 gate synthesis + `export_timeline` wrapper.
- `engine/mr_bridge.py`: 6-actor `Mind-Runtime` orchestration (`DynamicsEngine`, `SalienceThresholdPolicy`, `SemanticAppraisalProducer`, `BoundedHistoricalContextAdapter`, `SurfaceProductionAdapter`, `derive_longitudinal_affect_view`, `DeterministicIntentEngine`, `IntentLifecycleService`, `IntentScheduler`, `DeterministicExpressionGuardChain`).
- `engine/action_arbiter.py`: Closed-world verb adjudication (`TAMPER_EVIDENCE`, `COORDINATE_ALIBI`, `WHISPER_NPC`, `OFFER_COOPERATION`, `TIP_OFF_PLAYER`, `MOVE_ROOM`, `RUMOR_RELAY`, `COUNTER_ALLIANCE`), `CAUGHT_IN_THE_ACT` stakeout interception, `WorldSimulationTick`, and `verify_solvability_kernel()`.
- `v5_webapp/server.py`: Thin HTTP API + Greystone story adapter delegating all generic engine operations to `engine/`.
- `engine/build_v03_playtest_pack.py`: Packages a clean standalone `Greystone_Manor_v03_LLM_Subagent_PlaytestPack.zip` with `SUBAGENT_LLM_PLAYTEST_BRIEF.md` so multi-agent LLM playtests can run out-of-the-box.
