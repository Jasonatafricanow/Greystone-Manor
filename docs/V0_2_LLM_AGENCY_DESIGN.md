# `v0.2` Architecture Design: Full `Mind-Runtime` (`MR`) + `MR-Mem` + Local LLM Agency

> **Status**: Finalized Design Blueprint (Target: `v0.2`)  
> **Scope**: `v5_webapp/server.py`, `engine/`, `cartridge/borrowed_clock_world_v3.json`, `prompts/`, `v5_webapp/index.html`  
> **Upstream Dependencies (Read-Only)**: [`Jasonatafricanow/MR-Mem`](https://github.com/Jasonatafricanow/MR-Mem) (`v0.4.6+`) + [`Jasonatafricanow/Mind-Runtime`](https://github.com/Jasonatafricanow/Mind-Runtime) (`MR-Core` in-process library mode)  
> **Hard Constraints**: Zero upstream edits to `MR-Mem` or `Mind-Runtime`, strictly local (`paid_api: forbidden`), action-stepped virtual clock (zero wall-clock drift), 0% softlock guarantee, atomic snapshot/rollback across both `MR` + `MR-Mem`, `< 40ms` offline fallback parity.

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
    A4["4. IntentEngine (ADR-0004)\nCANDIDATE -> BLOCKED / DEFERRED -> ON_CONTEXT_CHANGE -> ALLOWED -> COMPLETED"]
    A5["5. Expression Guard\n1920s era filter + anti-repetition + restraint modulation"]
  end

  subgraph harness["Deterministic Game Harness (server.py + ActionArbiter)"]
    H1["ActionArbiter\nVerify cited_sb_ids active in own shard\nEnforce presence / Barton / A -> A' conservation / Solvability Guard"]
    H2["World State (world_state.json)\nRooms, GameClock, Evidence A/A', Atomic Snapshot/Rollback"]
  end

  subgraph mrmem["In-Process MR-Mem (TenantTrueSpanPool, 6 SQLite Shards)"]
    M1["Per-Actor Subjective Memory Shards\nafter / updates / contradicts / forgets / as_of / sleep_prepare"]
  end

  P --> A1 --> A2 --> A3 --> A4
  M1 <--> A1
  M1 <--> A4
  A4 -- "Candidate Intent\n(never self-authorizing)" --> H1
  H1 -- "ALLOWED: mutate world + write SB\nBLOCKED_BY_WITNESS: persist DEFERRED + ambient cue" --> H2 & M1 & A4
  A2 & A3 & M1 --> A5 --> UI["ADV Dialogue + Dual-Tab X-Ray\n(MR-Mem Graph + MR Affect & Intent Monitor)"]
```

### Why In-Process Library Mode (Not 6 Background HTTP Daemons)

We import `Mind-Runtime` read-only in-process (identical to our `MR-Mem` integration), mounting its core cognitive engines while deliberately **excluding** single-companion long-running host infrastructure (`shadow/daemon`, `delivery/` external push ledger, `xiyue/`, transitional `lce`, `host/http_server`):

| `Mind-Runtime` Module | Role in `Greystone-Manor v0.2` | Upstream Modification Required |
| :--- | :--- | :--- |
| `contracts.affect` + `dynamics.engine` + `dynamics.policies` | Per-suspect `BehavioralDisposition` + `AffectiveDimensionProfile` + step-driven `DynamicsEngine.step()` with full `Contribution` trace | None (`0` edits) |
| `homeostasis.policy` (`SalienceThresholdPolicy`) | Enforces `FAST_ONLY` vs `SLOW_ACCEPT` and `H6` (no concrete evidence → no slow posture mutation) | None (`0` edits) |
| `intents.engine` + `contracts.intent` | Scores durable `Intent` desires (`tamper_evidence`, `whisper_npc`, `coordinate_alibi`, `offer_cooperation`, `tip_off_player`) with `ReconsiderationPolicy.ON_CONTEXT_CHANGE` | None (`0` edits) |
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

---

## 5. Closed-World `Intent` → `ActionArbiter` → World Consequences

Every `Mind-Runtime` `Intent` is strictly a **candidate desire, never an action permission** (`contracts/intent.py`). Our deterministic `ActionArbiter` adjudicates each `CANDIDATE` / `ON_CONTEXT_CHANGE` intent against physical room state, Deputy Barton's order rules, and `MR-Mem` active evidence:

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
| **`TAMPER_EVIDENCE`** | `alarm` crosses threshold + `SLOW_ACCEPT` + active threat block in `MR-Mem` (`cause_refs=[N8]`) | Executes **`A → A'` physical transformation** when culprit perceives danger (not fixed slot countdown) | **Presence Gate**: If player or Barton is in the target room → `IntentStatus.BLOCKED` (persisted with `ON_CONTEXT_CHANGE`, emits subtle ambient tell to player); once player leaves room, MR re-wakes the intent → `ALLOWED` → `A → A'` conservation guarantees forensic residue + co-present witness `SB` |
| **`WHISPER_NPC`** | High `alarm` or `alliance_loyalty` produces targeted communication intent | Cross-tenant **`MR-Mem` write** into target's SQLite shard (`after`-chained) + steps target's `DynamicsEngine` & `Homeostasis` | Target's own `MR` instance evaluates the whisper independently (may submit, ignore, or defect depending on target's slow `player_trust` and whether private leverage was `forgets`-erased!) |
| **`COORDINATE_ALIBI`** | Culprit pressures vulnerable witness (`marcus -> oliver`, `victor -> evelyn`) | Writes `standing=True` cover block (`facets=["串供口径"]`) into both shards and elevates target's `defense_tier` | If the witness's private leverage block is already `forgets`-archived (`[REDACTED]`), coercion salience drops below `SLOW_ACCEPT` and witness refuses; Arbiter verifies an alternate Red-Pen crack path remains reachable |
| **`OFFER_COOPERATION`** | Slow `player_trust` crosses threshold via `H6`-verified proofs | Proactively unlocks `offer_claim_id` without requiring manual Red-Pen press, or offers voluntary Black-Pen deal early | `offer_claim_id` bounded strictly to `actor.authorized_claims` in cartridge |
| **`TIP_OFF_PLAYER`** | Ally witnesses tamper residue / failed tamper / suspicious movement (`active` witness `SB`) | Ally walks to player's room (or leaves note) and surfaces high-signal clue | Must cite active witness `SB` in `cited_sb_ids` |
| **`MOVE_ROOM`** | Repositioning to reach evidence/target or disengage under high `agitation` | Updates `actor_locations[actor]` + ambient footsteps | Detained actors (`act1_victor_broken`) cannot exit `study` |
| **`HOLD_STEADY`** | Low intent strength or cooldown active | No world mutation | Default safe fallback |

### Emergent Butterfly-Effect Walkthrough (Full `MR` + `MR-Mem` Loop)

1. Player asks Marcus about the cloakroom trunk **before inspecting it**.
2. `AppraisalPath.LLM` (or `TYPED_MAPPING` offline) classifies high-salience threat (`salience=0.88`, `evidence_refs=["N8"]`).
3. `DynamicsEngine` spikes Marcus's `alarm` while `expressive_restraint=0.92` keeps his foreground reply suave and calm; `SalienceThresholdPolicy` grants `SLOW_ACCEPT`.
4. `IntentEngine` emits `Intent(kind="tamper_cloakroom_trunk", strength=0.84, cause_refs=("N8",), reconsideration_policy=ON_CONTEXT_CHANGE)`.
5. Player is currently in `parlor` → `ActionArbiter` returns **`BLOCKED` (witness present)** → Intent persists as `BLOCKED`, Marcus logs a failed-attempt `SB`, and the player sees a subtle cue (*"Marcus pauses near the coat rack, catches your glance, and smoothly turns back toward the hearth"*).
6. Two steps later, player descends to `wine_cellar` → `ON_CONTEXT_CHANGE` re-wakes Marcus's intent → `ALLOWED` → `cloakroom_trunk_state` flips `A_INTACT -> A_PRIME_SCORCHED`, hearth smoke curls up, and Clara (in `parlor`) receives an eyewitness `SB` in her `MR-Mem` shard.
7. Because player already built slow `player_trust` with Clara via verified study clues, Clara's `IntentEngine` wakes `Intent(tip_off_player)` and she proactively warns Lyndon!

---

## 6. Two-Call Local LLM Split (7B–14B Budget) & Offline Parity

- **Foreground Dialogue (`POST /api/talk`, `< 2.5s`)**: Modulated by MR's `BehavioralDisposition` + current `Affect` summary (never leaking raw numbers into prose per MR `runtime_adapter.py` Rule #2) + `MR-Mem` recalled blocks, checked by `ExpressionGuard`.
- **Background Ambiguity Appraisal & Intent Articulation (`_bg_worker`, async, max 2 calls/turn)**:
  - Routine events use `AppraisalPath.DETERMINISTIC` / `TYPED_MAPPING` (`0` LLM calls).
  - Ambiguous free-text interrogations or woken `CANDIDATE` intents use strict JSON Schema / Ollama `format` (`temperature=0.2`, `<= 140` tokens) to refine `SemanticAppraisal` or articulate `WHISPER_NPC` / `TIP_OFF_PLAYER` messages.
  - Malformed JSON or local endpoint timeout falls back seamlessly to deterministic `MR` rules (`< 40ms` offline parity).

---

## 7. Atomic Snapshot/Rollback & Dual-Tab `X-Ray` Observability

- **Unified Atomic Snapshot**: Each actor's lightweight in-process `MR` state (`current_affect`, `slow_state`, `active_intents`, `contribution_log`, `disposition_digest`) serializes cleanly into `mr_state.json` alongside `world_state.json` + 6 `MR-Mem` SQLite shards under `minds/`. Existing `snapshot()` / `rollback()` stays single-step atomic (`< 40ms`) with **zero** extra SQLite daemons to coordinate!
- **Dual-Tab `X-Ray` Drawer (`v5_webapp/index.html`)**:
  - **Tab 1 — `MR-Mem` Shards** (existing): 4-color governance graph (`after / updates / contradicts / forgets`), `[REDACTED]` tombstones, scrubbable `as_of` timeline.
  - **Tab 2 — `MR` Affect & Intent Monitor** (new, strictly read-only per MR Observation Window rule): Live per-actor fast/slow affect gauges with `Contribution` trace (`recovery / impulse / coupling`), `Homeostasis` decision badges (`FAST_ONLY` / `SLOW_ACCEPT` / `REJECT(H6)`), and `Intent` lifecycle timeline (`CANDIDATE -> BLOCKED(witness) -> ON_CONTEXT_CHANGE -> ALLOWED -> COMPLETED`) linked to `MR-Mem` `cause_refs`!

---

## 8. `v0.2` Implementation Milestones & Verification Suite

1. **Milestone 1 — `engine/mr_bridge.py` & `GameClock` Adapter**: Read-only auto-detection of `../Mind-Runtime` (mirroring `detect_mrmem_repo`), 6 suspect `PersonaProfile` + `IntentRule` specs in `cartridge/borrowed_clock_mr_personas_v3.json`, `GameClock` step wiring, and `mr_state.json` atomic snapshot serialization.
2. **Milestone 2 — `engine/action_arbiter.py` & `A → A'` Conservation**: Wire `IntentEngine` output into `ActionArbiter` (`cited_sb_ids` active-shard verification, presence/Barton blocking, `ON_CONTEXT_CHANGE` re-wake on room transitions, witness spillover, and solvability guard).
3. **Milestone 3 — Local LLM Appraisal & Articulation (`server.py`)**: Connect `AppraisalPath.LLM` (ambiguity-gated) + async structured JSON articulation for woken intents, with Ollama `format` schema and deterministic fallback.
4. **Milestone 4 — Dual-Tab `X-Ray` Monitor + Adversarial Invariant Suite (`engine/test_v02_mr_agency.py`)**:
   - **H6 Anti-Sweet-Talk Proof**: 10 consecutive flattering/unbacked turns trigger only `FAST_ONLY` and never mutate slow `player_trust` or crack defense tiers.
   - **Epistemic & `forgets` Proof**: Any `Intent` citing a cross-shard or `[REDACTED]` (`archived`) `SB` is rejected; sealing Oliver's leverage drops Marcus's coercion below `SLOW_ACCEPT`.
   - **Witness-Block → `ON_CONTEXT_CHANGE` Proof**: Marcus's `tamper_cloakroom_trunk` transitions `CANDIDATE -> BLOCKED` while player stays in `parlor`, then auto-executes `ALLOWED -> COMPLETED` upon `move_player("wine_cellar")` while preserving `A'` solvability.
   - **Zero-Softlock Stress**: 20 randomized adversarial runs remain 100% solvable in Act 1 & Act 2, and atomic rollback restores both `MR` state (`affect` + `intents`) and `MR-Mem` shards with zero leakage.
