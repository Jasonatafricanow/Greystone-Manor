# `v0.2` Architecture Design: Full `Mind-Runtime` (`MR`) + `MR-Mem` + Local LLM Agency

> **Status**: Finalized Design Blueprint (Target: `v0.2`)  
> **Scope**: `v5_webapp/server.py`, `engine/`, `cartridge/borrowed_clock_world_v3.json`, `prompts/`, `v5_webapp/index.html`  
> **Upstream Dependencies (Read-Only)**: [`Jasonatafricanow/MR-Mem`](https://github.com/Jasonatafricanow/MR-Mem) (`v0.4.6+`) + [`Jasonatafricanow/Mind-Runtime`](https://github.com/Jasonatafricanow/Mind-Runtime) (`MR-Core` in-process library mode)  
> **Hard Constraints**: Zero upstream edits to `MR-Mem` or `Mind-Runtime`, strictly local (`paid_api: forbidden`), action-stepped virtual clock (zero wall-clock drift), structurally decoupled 0% softlock kernel, crash-safe epoch-fenced snapshot/rollback across `MR` + `MR-Mem`, `< 40ms` in-process offline turn parity.

---

## 1. Diagnosis: Why `v0.1` Local LLM Mode Only Changes Phrasing

Inspecting `v5_webapp/server.py` and `prompts/npc_*_prompt.md` reveals three concrete limits in `v0.1`:

1. **Ignored `private_intent`**: Prompts already emit `"private_intent": {"move_to_room", "private_talk_to", "private_message"}`, yet `LiveMRMemGameEngine.talk()` never consumes it—only `_builtin_cognitive_reply()` enqueues hardcoded `async_bg_job` whispers.
2. **Clock-Driven Instead of Mind-Driven Consequences**: Evidence destruction (`cloakroom_trunk_state: A_INTACT -> A_PRIME_SCORCHED`) and witness intimidation (`evelyn_pressure_escalated`) fire strictly on slot thresholds (`slots <= 5`, `slots <= 2`) in `_check_world_ticks()`, independent of what the player actually asked or what the suspect felt.
3. **No Continuous Affect / Homeostasis / Reconsiderable Intent Plane**: Character demeanor is represented by static mood strings and discrete `L0/L1/L2` tiers, leaving no genuine cognitive bridge between *what a character remembers*, *how pressured or trusting they feel*, and *what action they decide to take next*.

---

## 2. Core Thesis: Full `MR` (Cognition) + `MR-Mem` (Memory) + Harness (Physics)

Instead of inventing an ad-hoc emotion table or fragile prompt loop, `v0.2` wires the full **in-process `Mind-Runtime` (`MR`) cognitive stack** directly on top of our existing **6-shard `MR-Mem`** runtime, under a clean 3-layer ownership split:

```mermaid
flowchart TB
  P["Player Action (Step-Driven Virtual Clock)\ntalk / inspect / press-claim / redact-deal / move / advance-night"]

  subgraph mr["In-Process Mind-Runtime (MR-Core, 6 Isolated Actor Instances)"]
    A1["1. Appraisal (AppraisalPath)\nDETERMINISTIC / TYPED_MAPPING / LLM (ambiguity-gated)"]
    A2["2. DynamicsEngine (D7.3 / D7.4)\nBehavioralDisposition + AffectiveDimensionProfile\nFast (virtual Δt decay) + Slow (Accumulator / EventOnly)"]
    A3["3. Homeostasis Gate (SalienceThresholdPolicy)\nH1 FAST_ONLY vs H3 SLOW_ACCEPT vs H6 (No Evidence -> No SLOW_*)"]
    A4["4. IntentEngine & IntentScheduler (ADR-0004)\nCANDIDATE -> DEFERRED (witness) -> ON_CONTEXT_CHANGE -> CANDIDATE -> ALLOWED -> COMPLETED\n(EXPIRED via expires_after / SUPERSEDED / terminal BLOCKED)"]
    A5["5. Expression Guard\n1920s era filter + anti-repetition + restraint modulation"]
  end

  subgraph harness["Deterministic Game Harness (server.py + ActionArbiter)"]
    H1["ActionArbiter\nVerify cited_sb_ids active in own shard\nEnforce presence / Barton / A -> A' conservation / Solvability Guard"]
    H2["World State (world_state.json + mr_state.json)\nRooms, GameClock, state_epoch, Evidence A/A', Staged Manifest Snapshot/Rollback"]
  end

  subgraph mrmem["In-Process MR-Mem (TenantTrueSpanPool, 6 SQLite Shards)"]
    M1["Per-Actor Subjective Memory Shards\nafter / updates / contradicts / forgets / as_of / sleep_prepare"]
  end

  P --> A1 --> A2 --> A3 --> A4
  M1 <--> A1
  M1 <--> A4
  A4 -- "Candidate Intent\n(never self-authorizing)" --> H1
  H1 -- "ALLOWED: mutate world + write SB\nDEFERRED (witness_present): persist w/ expires_at + ambient cue\nBLOCKED (terminal): hard discard" --> H2 & M1 & A4
  A2 & A3 & M1 --> A5 --> UI["ADV Dialogue + Dual-Tab X-Ray\n(MR-Mem Graph + MR Affect & Intent Monitor)"]
```

### Why In-Process Library Mode (Not 6 Background HTTP Daemons)

We import `Mind-Runtime` read-only in-process (identical to our `MR-Mem` integration), mounting its core cognitive engines while deliberately **excluding** single-companion long-running host infrastructure (`shadow/daemon`, `delivery/` external push ledger, `xiyue/`, transitional `lce`, `host/http_server`):

| `Mind-Runtime` Module | Role in `Greystone-Manor v0.2` | Upstream Modification Required |
| :--- | :--- | :--- |
| `contracts.affect` + `dynamics.engine` + `dynamics.policies` | Per-suspect `BehavioralDisposition` + `AffectiveDimensionProfile` + step-driven `DynamicsEngine.step()` with full `Contribution` trace | None (`0` edits) |
| `homeostasis.policy` (`SalienceThresholdPolicy`) | Enforces `FAST_ONLY` vs `SLOW_ACCEPT` and `H6` (no concrete evidence → no slow posture mutation) | None (`0` edits) |
| `intents.engine` + `intents.lifecycle` + `intents.scheduler` + `contracts.intent` | Scores durable `Intent` desires (`tamper_evidence`, `whisper_npc`, `coordinate_alibi`, `offer_cooperation`, `tip_off_player`), enforces legal append-only transitions (`DEFERRED` reconsiderable vs terminal `BLOCKED`), and expires stale intents via `IntentScheduler.tick()` | None (`0` edits) |
| `contracts.appraisal` + `emotional_transition` | Three-path appraisal (`DETERMINISTIC` / `TYPED_MAPPING` / `LLM`), routing to local LLM only on genuine ambiguity | None (`0` edits) |
| `expression.guards` | Deterministic guard chain preventing modern-word leaks, duplicate openings, and contradictory daypart phrases | None (`0` edits) |
| `MR-Mem` (`TenantTrueSpanPool`) | Remains sole canonical memory authority (`ADR-0036` aligned): 6 isolated SQLite shards | None (`0` edits) |

---

## 3. Action-Stepped Virtual Clock (`GameClock` — Zero Wall-Clock Drift)

`Mind-Runtime`'s dynamics policies (`src/mind_runtime/dynamics/policies.py`) never read wall time; they consume pure injected `delta: timedelta`. `Greystone-Manor v0.2` pairs this with a strictly **action-stepped virtual clock**:

- **Idle / Reading / Inspecting Folio**: `delta = timedelta(0)` — emotions and intents **never** decay while the player thinks, reads the notebook, or inspects X-Ray.
- **Explicit Action Steps**: Only concrete player/world actions advance `GameClock` and step `DynamicsEngine`:
  - `talk`: `+2 min`
  - `inspect` (new method): `+5 min`
  - `press-claim` / `redact-deal`: `+3 min` / `+2 min`
  - `advance-night`: `+6 hours` (coupled with `MR-Mem` `sleep_prepare(DREAM)` — fast agitation cools toward baseline overnight while slow state persists).
- **Per-Dimension Dynamics Policies (D7.3 / D7.4)**:
  - **Fast Dimensions** (`alarm`, `agitation`, `suspicion_spike`): `ContinuousReturnToBaselinePolicy` (responds immediately to probing/bluffs; partially settles across action steps and overnight).
  - **Slow Dimensions** (`player_trust`, `defensive_resolve`, `guilt_pressure`, `alliance_loyalty`): **`AccumulatorPolicy` / `EventOnlyPolicy`** — **time never moves them; only verified `SLOW_ACCEPT` events with `evidence_refs` (`H6`) move them.**

---

## 4. Cast `PersonaProfile` & `BehavioralDisposition` Matrix

Using `mind_runtime.contracts.affect.BehavioralDisposition` (4 immutable traits in `[0.0, 1.0]`) and coupled affect dimensions, each of the 6 suspects exhibits distinct "living" behavior under identical interrogation pressure:

| Suspect | `expressive_restraint` | `confrontation_readiness` | `attachment_approach` | `expressive_warmth_bias` | Emergent Gameplay Signature |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **Marcus Vance** | `0.92` | `0.55` | `0.35` | `0.70` | **Ice-cold schemer**: Surface prose stays polite even when `alarm` spikes (`restraint=0.92`), while `alarm` couples silently into `Intent(tamper_cloakroom_trunk)` and `Intent(bribe_oliver)` |
| **Dr. Victor Thorne** | `0.78` | `0.85` | `0.15` | `0.20` | **Hostile predator**: High `confrontation_readiness` deflects weak bluffs; `alarm` spike on bitter-almond/clock probes couples into `Intent(intimidate_evelyn)` |
| **Evelyn Greystone** | `0.72` | `0.68` | `0.40` | `0.25` | **Guarded noble**: `H6` blocks sweet-talk from moving slow `player_trust`; once bitemporal `updates` + trunk proof clear `SLOW_ACCEPT`, flips cleanly to `Intent(offer_cooperation)` |
| **Clara Bell** | `0.35` | `0.25` | `0.78` | `0.75` | **High-empathy witness**: Low restraint makes anxiety visibly leak in body language; high `player_trust` wakes `Intent(tip_off_player)` whenever she witnesses suspicious activity |
| **Oliver Hart** | `0.22` | `0.18` | `0.50` | `0.55` | **Volatile weak link**: High `alarm` sensitivity causes rapid fast-state panic, making him susceptible to Marcus's `COORDINATE_ALIBI` coercion unless protected or cracked via Red Pen |
| **Grace Moreau** | `0.85` | `0.72` | `0.20` | `0.15` | **Stoic iron gatekeeper**: Immune to flattery (`FAST_ONLY` rejected); slow `player_trust` unlocks only via `H6`-verified mine/poison proofs (`C_MINER_LAMP_13`, `C_TEA_DRY_RIM_KCN`) |

### Parametric Invariance vs. Behavioral Envelope (`BehavioralDisposition` Tuning)

Because the 6 suspects' `BehavioralDisposition` vectors are data-driven in `cartridge/borrowed_clock_mr_personas_v3.json`, we explicitly separate **hard solvability** from **behavioral pacing**:

1. **Structural Solvability Decoupling (Parameter-Invariant Kernel)**:
   - Act 1 (`{C_VICTOR_2230, C_CLOCK_SMASH, C_TEA_DRY_RIM_KCN}`) and Act 2 (`{C_TEA_DRY_RIM_KCN, C_VIAL_ODORLESS_ACONITE, C_BRIDGE_2155_2305, C_MARCUS_DENIES_MOTIVE}` + any conserved artifact from `{C_MARCUS_NEGATIVE_A, C_MARCUS_ASH_A_PRIME, C_FIREPLACE_KCN_LABEL_A_PRIME}`) remain 100% reachable through physical close-ups, Red-Pen contradictions, and `unseal_fraud` **without requiring any NPC to voluntarily cooperate**.
   - `TAMPER_EVIDENCE` is strictly conservation-preserving (`A -> A'`), `OFFER_COOPERATION` / `TIP_OFF_PLAYER` act strictly as alternate shortcuts, and `COORDINATE_ALIBI` is forbidden by `ActionArbiter` from severing the last remaining reachability path of any pillar.
   - Consequently, hard solvability holds across the entire `[0, 1]^(6×4)` disposition hypercube rather than relying on fragile hand-tuned numbers.
2. **Behavioral Envelope & Pacing (Verified by Parameter-Sweep Stress Tests)**:
   - Disposition tuning *does* govern gameplay feel (silence collapse if thresholds are too high, early-turn action spam if too low, or flattened character differentiation).
   - `engine/test_v02_mr_agency.py` therefore pairs **hypercube corner-case solvability sweeps** (all-`0.0`, all-`1.0`, max-hostile, max-timid, and `±0.25` perturbations) with a **behavioral non-degeneracy envelope check** on the shipped persona JSON (`2–8` executed world actions per run, distinct Marcus vs. Oliver reactions under identical probes, `0` unbacked slow mutations).

---

## 5. Closed-World `Intent` → `ActionArbiter` → World Consequences

Every `Mind-Runtime` `Intent` is strictly a **candidate desire, never an action permission** (`contracts/intent.py`). Per `mind_runtime.intents.lifecycle._LEGAL_TRANSITIONS`, `IntentStatus.BLOCKED` is **terminal** (no outgoing transitions), whereas **`IntentStatus.DEFERRED`** is the legal reconsiderable state (`CANDIDATE -> DEFERRED -> CANDIDATE | EXPIRED | SUPERSEDED`). `ActionArbiter` honors this exact state machine when adjudicating intents against physical room state, Deputy Barton's order rules, and `MR-Mem` active evidence:

```json
{
  "verb": "TAMPER_EVIDENCE | WHISPER_NPC | COORDINATE_ALIBI | OFFER_COOPERATION | TIP_OFF_PLAYER | MOVE_ROOM | HOLD_STEADY",
  "target_actor": "evelyn | oliver | clara | grace | player_lyndon | null",
  "target_room": "study | parlor | wine_cellar | conservatory_archive | null",
  "target_evidence": "cloakroom_trunk | camera_negatives | vent_vial | null",
  "offer_claim_id": "C_CLARA_2140_BITTER | null",
  "message": "Concise in-character whisper or tip-off text (<= 80 chars)",
  "cited_sb_ids": ["N4", "N8"],
  "rationale": "One-sentence internal motive"
}
```

### Action Verbs, Consequences, and Invariants

| Intent / Verb | How `MR` + `MR-Mem` Generates It | Real World & `MR-Mem` Consequence | Deterministic Guardrail (Zero Softlock / Zero Cheat) |
| :--- | :--- | :--- | :--- |
| **`TAMPER_EVIDENCE`** | `alarm` crosses threshold + `SLOW_ACCEPT` + active threat block in `MR-Mem` (`cause_refs=[N8]`) | Executes **`A → A'` physical transformation** when culprit perceives danger (not fixed slot countdown) | **Presence Gate**: If player or Barton is in the target room → `IntentStatus.DEFERRED` (`reason_codes=("witness_present",)`, `reconsideration_policy=ON_CONTEXT_CHANGE`, finite `expires_at`), emitting a subtle ambient tell to player; once context changes before expiry, wakes `DEFERRED -> CANDIDATE -> ALLOWED` → `A → A'` conservation guarantees forensic residue + co-present witness `SB` |
| **`WHISPER_NPC`** | High `alarm` or `alliance_loyalty` produces targeted communication intent | Cross-tenant **`MR-Mem` write** into target's SQLite shard (`after`-chained) + steps target's `DynamicsEngine` & `Homeostasis` | Target's own `MR` instance evaluates the whisper independently (may submit, ignore, or defect depending on target's slow `player_trust` and whether private leverage was `forgets`-erased!) |
| **`COORDINATE_ALIBI`** | Culprit pressures vulnerable witness (`marcus -> oliver`, `victor -> evelyn`) | Writes `standing=True` cover block (`facets=["串供口径"]`) into both shards and elevates target's `defense_tier` | If the witness's private leverage block is already `forgets`-archived (`[REDACTED]`), coercion salience drops below `SLOW_ACCEPT` and witness refuses; Arbiter verifies an alternate Red-Pen crack path remains reachable |
| **`OFFER_COOPERATION`** | Slow `player_trust` crosses threshold via `H6`-verified proofs | Proactively unlocks `offer_claim_id` without requiring manual Red-Pen press, or offers voluntary Black-Pen deal early | `offer_claim_id` bounded strictly to `actor.authorized_claims` in cartridge |
| **`TIP_OFF_PLAYER`** | Ally witnesses tamper residue / failed tamper / suspicious movement (`active` witness `SB`) | Ally walks to player's room (or leaves note) and surfaces high-signal clue | Must cite active witness `SB` in `cited_sb_ids` |
| **`MOVE_ROOM`** | Repositioning to reach evidence/target or disengage under high `agitation` | Updates `actor_locations[actor]` + ambient footsteps | Detained actors (`act1_victor_broken`) cannot exit `study` |
| **`HOLD_STEADY`** | Low intent strength or cooldown active | No world mutation | Default safe fallback |

### Long-Lived `DEFERRED` Intent Cleanup, Expiry, and Non-Move Exit Policy

To guarantee that witness-deferred intents never hang indefinitely (e.g., if the player camps in `parlor` without moving rooms), `engine/mr_bridge.py` enforces four deterministic termination rules and a bounded active queue (`<= 1` active `DEFERRED` intent per `(actor, kind)`):

1. **Mandatory Virtual-Time TTL (`DEFERRED -> EXPIRED` via `IntentScheduler.tick()`)**:
   - Every `IntentRule` in `borrowed_clock_mr_personas_v3.json` MUST define a finite `expires_after: timedelta` (cartridge lint rejects `expires_after=None`). Typical windows on the action-stepped `GameClock`: `TAMPER_EVIDENCE` `25 min` (~5–8 actions), `WHISPER_NPC` / `COORDINATE_ALIBI` `15 min`, `TIP_OFF_PLAYER` / `OFFER_COOPERATION` `45 min`.
   - Even if the player never changes rooms, talking/inspecting/pressing advances `GameClock`; once `GameClock >= intent.expires_at`, `IntentScheduler.tick(scope, now)` transitions `DEFERRED -> EXPIRED("scheduler_expired")`. Camping in `parlor` to watch Marcus is thus valid surveillance counterplay rather than a hung state.
2. **Continuous Cause & Target Invalidation (`DEFERRED -> SUPERSEDED`)**:
   - Checked on every action step (independent of room transitions): if the target artifact is already secured in the folio (`C_EVELYN_TRUNK_STOLEN` recorded), the actor is detained (`act1_victor_broken`), any `cause_refs` `SB` is `forgets`-archived (`[REDACTED]`), or a fresher candidate of the same `kind` is admitted, transition `DEFERRED -> SUPERSEDED(...)`.
3. **Reconsideration Cap (`max_reconsiderations = 3`) & Broader `CONTEXT_CHANGE` Events**:
   - `CONTEXT_CHANGE` fires not only on `move_player`, but also on NPC room movement, Barton detention relocation, and `advance_night`.
   - Track `defer_count` per intent in `mr_state.json`; after `3` still-obstructed wakes, transition `DEFERRED -> EXPIRED("reconsideration_cap_reached")` and optionally let the actor disengage (`MOVE_ROOM` / `HOLD_STEADY`).
4. **Night / Phase Boundary Sweep**:
   - `advance_night` jumps `GameClock` by `+6 hours` (`23:xx -> 09:00`) and invokes `IntentScheduler.tick()`, deterministically expiring all leftover Act-1 `DEFERRED` intents before Day 2 begins.

### Emergent Butterfly-Effect Walkthrough (Full `MR` + `MR-Mem` Loop)

1. Player asks Marcus about the cloakroom trunk **before inspecting it**.
2. `AppraisalPath.LLM` (or `TYPED_MAPPING` offline) classifies high-salience threat (`salience=0.88`, `evidence_refs=["N8"]`).
3. `DynamicsEngine` spikes Marcus's `alarm` while `expressive_restraint=0.92` keeps his foreground reply suave and calm; `SalienceThresholdPolicy` grants `SLOW_ACCEPT`.
4. `IntentEngine` emits `Intent(kind="tamper_cloakroom_trunk", strength=0.84, cause_refs=("N8",), expires_at=now+25m, reconsideration_policy=ON_CONTEXT_CHANGE)`.
5. Player is currently in `parlor` → `ActionArbiter` returns **`DEFERRED` (`witness_present`)** → Intent persists as `DEFERRED`, Marcus logs a failed-attempt `SB`, and the player sees a subtle cue (*"Marcus pauses near the coat rack, catches your glance, and smoothly turns back toward the hearth"*).
6. Two steps later, player descends to `wine_cellar` → `ON_CONTEXT_CHANGE` wakes `DEFERRED -> CANDIDATE -> ALLOWED` → `cloakroom_trunk_state` flips `A_INTACT -> A_PRIME_SCORCHED`, hearth smoke curls up, and Clara (in `parlor`) receives an eyewitness `SB` in her `MR-Mem` shard. (Alternatively, if the player deliberately stays in `parlor` inspecting/talking for 25 virtual minutes, `IntentScheduler.tick()` expires the intent to `EXPIRED` and the trunk stays intact.)
7. Because player already built slow `player_trust` with Clara via verified study clues, Clara's `IntentEngine` wakes `Intent(tip_off_player)` and she proactively warns Lyndon!

---

## 6. Two-Call Local LLM Split (7B–14B Budget), Hallucination Fallback & Offline Parity

- **Foreground Dialogue (`POST /api/talk`, `< 2.5s`)**: Modulated by MR's `BehavioralDisposition` + current `Affect` summary (never leaking raw numbers into prose per MR `runtime_adapter.py` Rule #2) + `MR-Mem` recalled blocks, checked by `ExpressionGuard`.
- **Background Ambiguity Appraisal & Intent Articulation (`_bg_worker`, async, max 2 calls/turn)**:
  - Routine events use `AppraisalPath.DETERMINISTIC` / `TYPED_MAPPING` (`0` LLM calls).
  - Ambiguous free-text interrogations or woken `CANDIDATE` intents use strict JSON Schema / Ollama `format` (`temperature=0.2`, `<= 140` tokens) to refine `SemanticAppraisal` or articulate `WHISPER_NPC` / `TIP_OFF_PLAYER` messages.
  - Malformed JSON or local endpoint timeout falls back seamlessly to deterministic `MR` rules (`< 40ms` offline turn parity).

### Explicit Hallucinated `evidence_refs` / `cited_sb_ids` Fallback Policy

Validation occurs at two distinct boundaries with zero LLM retry loops (`0` retries per turn):

1. **Boundary 1 — `SemanticAppraisalProducer` (`AppraisalPath.LLM`, upstream ADR-0019-R4)**:
   - `trusted_evidence_pool` is populated strictly from this actor's own active `MR-Mem` shard plus the current situation refs.
   - If the local LLM hallucinates any `supporting_evidence_refs` outside `trusted_evidence_pool` (or fails schema/timeout), `SemanticAppraisalProducer.accept()` returns `status="ERROR", salience=None`.
   - **Policy: Single-pass downgrade to deterministic `TYPED_MAPPING` re-appraisal** (`ConfiguredSemanticAppraisalModel` / rule table over the exact same `trusted_evidence_pool`), **NOT silent drop and NOT keeping the hallucinated salience**.
   - *Rationale*: Silently dropping would let a 7B hallucination lobotomize an NPC during a real confrontation; keeping LLM salience without grounded refs violates `H6`. Single-pass deterministic re-appraisal preserves offline/online parity while recording `original_path="llm"`, `effective_path="typed_mapping_fallback"`, and `rejected_refs` in X-Ray Tab 2.
2. **Boundary 2 — `ActionArbiter` (`cited_sb_ids` verification on `CANDIDATE` intents)**:
   - **Sub-case A (Valid `MR` `cause_refs`, hallucinated LLM articulation refs)**: When the underlying `Intent` already cites active own-shard `SB`s in `intent.cause_refs` and only the optional LLM message wrapper added invalid `cited_sb_ids`, reject the LLM payload and **downgrade articulation to the deterministic template** grounded strictly in `intent.cause_refs` (`articulation_fallback="cited_sb_invalid"`).
   - **Sub-case B (No valid active own-shard `SB` in `cause_refs` — e.g., cross-tenant, non-existent, or `forgets`-archived `[REDACTED]`)**: **Hard terminal reject (`CANDIDATE -> BLOCKED("invalid_or_archived_evidence")`) — discard with zero re-appraisal.** Epistemic isolation and `forgets` erasure are intentional causal blockers and must never be bypassed by fallback heuristics.

---

## 7. Crash-Safe Snapshot/Rollback, Concurrency Fencing & Dual-Tab `X-Ray` Observability

- **Unified Crash-Safe Snapshot & Rollback (Addressing Scale, WAL, and `_bg_worker` Concurrency)**:
  - Each actor's lightweight in-process `MR` state (`current_affect`, `slow_state`, `active_intents`, `defer_counts`, `contribution_log`, `disposition_digest`) serializes into `mr_state.json` alongside `world_state.json` + 6 `MR-Mem` WAL SQLite shards under `minds/`.
  - **Epoch Fencing against `_bg_worker`**: Maintain a monotonic `state_epoch` integer on `LiveMRMemGameEngine`. Every `_bg_worker` job captures `job_epoch = self.state_epoch` at enqueue time; `rollback()` and `reset_game()` increment `state_epoch` and drain queued jobs. Before committing any async LLM result under `self.lock`, `_bg_worker` checks `job_epoch == self.state_epoch` and discards stale pre-rollback results (guaranteeing zero post-rollback future bleed).
  - **Staged Temp-Dir + SHA-256 `manifest.json` Commit**: Under `self.lock`, flush `world_state.json` + `mr_state.json`, call `self.pool.close()` (closing all 6 WAL connections cleanly so SQLite checkpoints WAL into `.sqlite`), copy into `<sdir>.staging_<uuid>`, write `manifest.json` (SHA-256 of `world_state.json`, `mr_state.json`, and every `truespan_v41.sqlite` + `audit.sqlite`), then atomically swap into `<sdir>`. On `rollback()`, verify `manifest.json` first and stage a `.pre_rollback_backup` before swapping, restoring backup if any OS file error occurs.
  - **Cached Read-Only Encoder**: Keep the loaded BGE/n-gram encoder instance cached on `LiveMRMemGameEngine` across `_open_pool()` calls so snapshot/rollback never reloads ONNX weights.
  - **Honest Tiered Latency SLOs (Replacing Blanket `< 40ms` Assumption)**:
    - `< 40ms` applies specifically to **in-process `MR` step + offline deterministic turn** (not multi-file NTFS copy).
    - Snapshot/rollback SLOs are explicitly benchmarked in CI across two tiers: **baseline cartridge (~60 SBs)** (`p95 < 150ms` on Windows NTFS with cached encoder) and **10× scaled shards (~600–1,000+ SBs, multi-MB vector slabs)** verifying WAL cleanliness, SHA-256 manifest consistency, and bounded scaling (with `sqlite3.Connection.backup()` as documented upgrade path if copytree ever approaches limits).
- **Dual-Tab `X-Ray` Drawer (`v5_webapp/index.html`)**:
  - **Tab 1 — `MR-Mem` Shards** (existing): 4-color governance graph (`after / updates / contradicts / forgets`), `[REDACTED]` tombstones, scrubbable `as_of` timeline.
  - **Tab 2 — `MR` Affect & Intent Monitor** (new, strictly read-only per MR Observation Window rule): Live per-actor fast/slow affect gauges with `Contribution` trace (`recovery / impulse / coupling`), `Appraisal` route/fallback badge (`TYPED_MAPPING` / `LLM` / `LLM -> FALLBACK(TYPED_MAPPING)`), `Homeostasis` decision badges (`FAST_ONLY` / `SLOW_ACCEPT` / `REJECT(H6)`), and `Intent` lifecycle timeline (`CANDIDATE -> DEFERRED(witness, ttl) -> ON_CONTEXT_CHANGE -> CANDIDATE -> ALLOWED -> COMPLETED | EXPIRED | SUPERSEDED | BLOCKED`) linked to `MR-Mem` `cause_refs`.

---

## 8. `v0.2` Implementation Milestones & Verification Suite

1. **Milestone 1 — `engine/mr_bridge.py` & `GameClock` Adapter**: Read-only auto-detection of `../Mind-Runtime` (mirroring `detect_mrmem_repo`), 6 suspect `PersonaProfile` + `IntentRule` specs (with mandatory finite `expires_after`) in `cartridge/borrowed_clock_mr_personas_v3.json`, `GameClock` + `IntentScheduler.tick()` step wiring, cached encoder, `state_epoch` fencing, and staged-manifest `mr_state.json` snapshot/rollback.
2. **Milestone 2 — `engine/action_arbiter.py` & `A → A'` Conservation**: Wire `IntentEngine` + `IntentLifecycleService` (`DEFERRED` vs terminal `BLOCKED`) into `ActionArbiter` (`cited_sb_ids` active-shard verification, presence/Barton deferral, `ON_CONTEXT_CHANGE` re-wake, `SUPERSEDED`/`EXPIRED` cleanup, witness spillover, and solvability kernel guard).
3. **Milestone 3 — Local LLM Appraisal & Articulation (`server.py`)**: Connect `AppraisalPath.LLM` (ambiguity-gated) + async structured JSON articulation for woken intents, with Ollama `format` schema, 0-retry `LLM -> TYPED_MAPPING` downgrade on hallucinated refs, and `state_epoch` staleness check.
4. **Milestone 4 — Dual-Tab `X-Ray` Monitor + Adversarial Invariant Suite (`engine/test_v02_mr_agency.py`)**:
   - **H6 Anti-Sweet-Talk Proof**: 10 consecutive flattering/unbacked turns trigger only `FAST_ONLY` and never mutate slow `player_trust` or crack defense tiers.
   - **Hallucination & `forgets` Two-Boundary Proof**:
     - Mock `AppraisalPath.LLM` emitting non-existent `"N999"` triggers `SemanticAppraisalProducer` `ERROR` -> single-pass deterministic `TYPED_MAPPING` fallback (0 LLM retries, telemetry logged, grounded reaction preserved).
     - Intent with `cause_refs` pointing to a cross-shard or `forgets`-archived `[REDACTED]` `SB` transitions terminally to `BLOCKED` (discarded); sealing Oliver's leverage drops Marcus's coercion below `SLOW_ACCEPT`.
   - **Witness-Defer → `ON_CONTEXT_CHANGE` & Camping-Expiry Proof**:
     - Path A: Marcus's `tamper_cloakroom_trunk` transitions `CANDIDATE -> DEFERRED("witness_present")` while player stays in `parlor`, then auto-wakes `DEFERRED -> CANDIDATE -> ALLOWED -> COMPLETED` upon `move_player("wine_cellar")` while preserving `A'` solvability.
     - Path B: Player camps in `parlor` without moving rooms until virtual `expires_at` passes (or exceeds `max_reconsiderations=3`) -> `IntentScheduler.tick()` cleanly transitions `DEFERRED -> EXPIRED`, and Act-1 -> Act-2 `advance_night` sweeps all residual `DEFERRED` intents to `0`.
   - **Snapshot/Rollback Scale, WAL & Concurrency Stress**:
     - Scale test (10× pre-ingested blocks, ~600–1,000+ SBs across 6 shards): verifies SHA-256 `manifest.json` integrity, zero orphan WAL inconsistency, cached encoder stability, and measured p95 latency reporting.
     - Concurrency & epoch-fencing test: spawns concurrent `/api/talk` + `/api/xray` + delayed `_bg_worker` jobs interleaved with `snapshot()` / `rollback()`; verifies `0` SQLite lock errors, `0` split-brain `world_state`/`mr_state`/`minds` mismatches, and `0` stale pre-rollback `_bg_worker` writes leaking after rollback.
   - **Hypercube Solvability Invariance + Behavioral Envelope Suite**:
     - Corner-case sweep over `BehavioralDisposition` (`all-0.0`, `all-1.0`, max-hostile, max-timid, plus 20 randomized `±0.25` perturbations): asserts **100% Act 1 & Act 2 solvability** via the Pure-Forensic Solvability Kernel.
     - Shipped-profile envelope check: asserts non-degenerate agency (`2–8` executed world actions/run, Marcus surface restraint vs. Oliver volatility distinction) without collapsing into silence or Turn-1 spam.
