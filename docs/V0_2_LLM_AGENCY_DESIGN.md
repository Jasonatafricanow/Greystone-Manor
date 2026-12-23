# `v0.2` Architecture Design: Memory-Grounded LLM Agency (From Surface Dialogue to World Consequences)

> **Status**: Design Proposal (Target: `v0.2`)  
> **Scope**: `v5_webapp/server.py`, `engine/`, `prompts/`, `cartridge/borrowed_clock_world_v3.json`, `v5_webapp/index.html` (`X-Ray` Trace)  
> **Hard Constraints**: Pure local runtime (`127.0.0.1` / Ollama / OpenAI-compatible 7B–14B models), `paid_api: forbidden`, zero modifications to upstream `MR-Mem`, 0% softlock guarantee, `< 40ms` offline fallback parity.

---

## 1. Diagnosis: Why `v0.1` Local LLM Mode Only Changes Phrasing

Inspecting `v5_webapp/server.py` and `prompts/npc_*_prompt.md` reveals the exact architectural gap in `v0.1`:

1. **Ignored `private_intent`**: Every prompt file (`prompts/npc_marcus_prompt.md`, `npc_victor_prompt.md`, `npc_oliver_prompt.md`) already instructs the LLM to output `"private_intent": {"move_to_room", "private_talk_to", "private_message"}`, yet `LiveMRMemGameEngine.talk()` never reads `private_intent`. Only `_builtin_cognitive_reply()` enqueues hardcoded `async_bg_job` events (`victor_whisper_evelyn`, `clara_whisper_evelyn`).
2. **Clock-Driven Instead of Belief-Driven Tampering**: Evidence destruction (`cloakroom_trunk_state: A_INTACT -> A_PRIME_SCORCHED`) and witness intimidation (`evelyn_pressure_escalated`) fire strictly on deterministic slot thresholds in `_check_world_ticks()` (`slots <= 5`, `slots <= 2`) or during `advance_night()`, regardless of what the player actually said or whether an NPC noticed danger.
3. **Missing World Affordances in LLM Context**: `_call_local_llm()` passes `{scene_ambient, defense_tier, active_blocks_in_own_shard, player_utterance}` without exposing legal physical actions (adjacent rooms, reachable evidence targets, co-present actors).

As a result, enabling a local LLM in `v0.1` changes *how* characters phrase answers, while *what they do* (cooperating, tipping off allies, coercing witnesses, destroying evidence) remains scripted.

---

## 2. Core Design Thesis: Bounded Agency Over Deterministic Physics

Handing an unconstrained 7B–14B local model raw world-mutation tools breaks detective games in three predictable ways:
- **Softlocks**: Culprits burn evidence without leaving solvable traces, or witnesses clam up permanently.
- **Omniscience / Hallucination**: Models invent non-existent physical clues, teleport past armed Deputy Barton, or act on facts outside their own `MR-Mem` shard.
- **Foreground Latency**: Synchronous multi-agent deliberation blocks dialogue replies for tens of seconds on local hardware.

`v0.2` resolves this by cleanly separating **Epistemic Intent** (LLM-driven, strictly grounded in each actor's `MR-Mem` shard) from **Physical Resolution & Solvability Invariants** (Deterministic Harness Arbiter):

```mermaid
flowchart LR
  P["Player Action\n(talk / inspect / press-claim / redact-deal)"] --> FG["Foreground Loop (< 2.5s)\n1. MR-Mem recall (actor shard)\n2. Dialogue LLM -> reply + epistemic_update\n3. Commit SB to MR-Mem"]
  FG --> TG{"Triage Gate\nthreat >= 0.45 OR\nfresh cross-shard block?"}
  TG -- "No" --> IDLE["Actor Sleeps (0 LLM calls)"]
  TG -- "Yes (async _bg_worker)" --> PL["Decoupled Small-Model Planner\nInput: own MR-Mem shard + local room affordances\nOutput: typed ActionProposal + cited_sb_ids"]
  PL --> ARB["Deterministic ActionArbiter\n1. Verify cited_sb_ids active in own shard\n2. Check physical presence / Barton / Witness block\n3. Enforce A -> A' conservation & Solvability Guard"]
  ARB -- "ALLOWED" --> EXEC["Mutate world_state + Write MR-Mem SB\n+ Emit Witness Spillover / Fog Audio Cue"]
  ARB -- "BLOCKED_BY_WITNESS" --> FAIL["Commit failed-attempt SB to actor shard\n+ Emit subtle ambient cue to player"]
  EXEC & FAIL --> XR["X-Ray Agency Trace\n(intent -> cited_sb_ids -> verdict -> new SB)"]
```

---

## 3. Closed-World Typed Action Space (`ActionProposal`)

Every autonomous NPC decision must select from a small, closed-world enum of actions validated by JSON Schema / Ollama structured `format`:

```json
{
  "verb": "TAMPER_EVIDENCE | WHISPER_NPC | COORDINATE_ALIBI | OFFER_COOPERATION | TIP_OFF_PLAYER | MOVE_ROOM | HOLD_STEADY",
  "target_actor": "evelyn | oliver | clara | grace | player_lyndon | null",
  "target_room": "study | parlor | wine_cellar | conservatory_archive | null",
  "target_evidence": "cloakroom_trunk | camera_negatives | vent_vial | null",
  "offer_claim_id": "C_CLARA_2140_BITTER | null",
  "message": "Concise in-character whisper or tip-off text (<= 80 chars)",
  "cited_sb_ids": ["N4", "N8"],
  "perceived_threat": 0.78,
  "trust_in_player": 0.25,
  "rationale": "One-sentence internal motive"
}
```

### Action Verbs, Consequences, and Conservation Guarantees

| Action Verb | Triggering Motivation (From Own `MR-Mem` Shard) | Real Gameplay & `MR-Mem` Consequence | Deterministic Guardrail (Zero Softlock / Zero Cheat) |
| :--- | :--- | :--- | :--- |
| **`TAMPER_EVIDENCE`** | Culprit realizes player is closing in on an incriminating object (e.g., player mentions cyanide/trunk or darkroom canister) | Executes **`A → A'` physical transformation** early (e.g., scrapes & burns cyanide bottle label in hearth, burns `M.V.-19` canister in stove) instead of waiting for a fixed slot countdown | **Presence Gate**: Fails with `BLOCKED_BY_WITNESS` if player or Barton is in that room (and logs a subtle ambient tell to player + writes failure into culprit's shard). **Conservation Law**: Success deterministically replaces `A` with forensic residue `A'` + writes an eyewitness/olfactory `SB` into co-present NPC shards |
| **`WHISPER_NPC`** | Suspect wants to warn, intimidate, or share suspicion with another character | Cross-tenant **`MR-Mem` write** into `target_actor`'s SQLite shard (`after`-chained) and wakes `target_actor`'s async Planner | Target's LLM *independently decides* whether to comply, resist, or defect based on its own shard (e.g., Evelyn resists Thorne if she already holds Clara's poison warning + stolen-trunk proof) |
| **`COORDINATE_ALIBI`** | Culprit pressures a vulnerable witness (e.g., Marcus → Oliver on gambling debt, Thorne → Evelyn on gallery bill) | Writes a `standing=True` cover block (`facets=["串供口径"]`) into both shards and elevates target's `defense_tier` (`L0 -> L1`), creating an emergent runtime lie crackable via Red-Pen `contradicts` | Target can refuse if `trust_in_player` exceeds leverage threat; Arbiter verifies an alternate Red-Pen crack pair remains reachable |
| **`OFFER_COOPERATION`** | Innocent witness trusts player (`trust_in_player >= 0.70`) or feels threatened by culprit after a cross-shard whisper | Proactively unlocks an authorized testimony claim **without requiring a Red-Pen press**, or opens a voluntary Black-Pen redaction deal earlier | `offer_claim_id` strictly restricted to `actor.authorized_claims` from cartridge (prevents hallucinated claims) |
| **`TIP_OFF_PLAYER`** | Ally observes suspicious behavior (e.g., Clara smells burnt gilt paper right after Marcus visits the cloakroom) | NPC moves to player's room (or leaves a slipped note) and injects a high-signal ambient alert + fresh testimony into their own shard | Requires an active witness `SB` in the ally's `MR-Mem` shard cited in `cited_sb_ids` |
| **`MOVE_ROOM`** | Repositioning to access an evidence room, reach a whisper target, or evade player scrutiny | Updates `actor_locations[actor]` and emits realistic footstep/door fog cues | Detained actors (`act1_victor_broken`) cannot leave `study`; nobody can leave the snowbound manor |
| **`HOLD_STEADY`** | Low perceived threat or high risk of exposure | No mutation; conserves action budget | Default fallback on timeout or malformed model JSON |

---

## 4. How `MR-Mem` Makes Agency Verifiable (Not Black-Box Prompting)

This architecture directly showcases why `MR-Mem` is structurally superior to flat prompt history or single-graph RAG for agentic games:

1. **Strict `cited_sb_ids` Epistemic Proof**:
   - The `ActionArbiter` verifies every ID in `cited_sb_ids` against `pool.lease(uid)` before allowing execution:
     - Every cited ID **must exist in that actor's own tenant shard** (blocks cross-character omniscience).
     - Every cited ID **must have `lifecycle == "active"`** (an actor cannot legally cite a `[REDACTED]` forgotten block or a superseded belief as justification!).
2. **Real Consequence of Black-Pen Redaction (`forgets`) on Agency**:
   - Once a private leverage block (e.g., Oliver's cellar wine theft or Evelyn's gallery bill) is permanently `forgets`-archived in that witness's shard, a culprit trying to coerce them via `WHISPER_NPC` loses leverage—the witness's Planner sees no active blackmail block and is far more likely to **refuse coercion and choose `OFFER_COOPERATION`**.
3. **Bitemporal Misunderstanding Drives Autonomous Decisions**:
   - Before Evelyn resolves her bitemporal misunderstanding about Clara (`21:40` event vs `23:18` learned time), her Planner treats Clara as hostile (`trust` low) and refuses to share `C_EVELYN_CUFF_GLASS`. Once `updates` supersedes that block in Evelyn's shard, her next Planner tick flips her posture autonomously—no hardcoded boolean flag required.
4. **Failure Feedback Loops**:
   - If Marcus attempts `TAMPER_EVIDENCE("cloakroom_trunk")` while the player happens to stand in the parlor, the Arbiter rejects it (`BLOCKED_BY_WITNESS`), writes `"Attempted to remove the cyanide bottle label in the parlor but aborted because Lyndon was watching"` into Marcus's shard, and pushes a subtle fog observation to the player. On a subsequent turn when the player leaves for the cellar, Marcus's Planner sees the unfinished goal in its shard and tries again—or pivots to intimidating Oliver instead.

---

## 5. Two-Model-Friendly Local Execution Strategy (7B–14B Budget)

Small local models (`qwen2.5:7b`, `qwen3:8b`, `gemma3:12b`) struggle when asked to write 1920s literary dialogue *and* make strict multi-constraint tactical plans in one pass. `v0.2` splits the calls cleanly:

| Call | Timing | Token Budget | Decoding | Failure Fallback |
| :--- | :--- | :--- | :--- | :--- |
| **Dialogue Actor (`_call_local_llm`)** | Foreground (`POST /api/talk`) | ~180 output tokens | Free prose + tiny 4-field JSON (`public_reply`, `visible_body_language`, `memory_text`, `sin_text`) | `_builtin_cognitive_reply()` (`< 40ms`) |
| **Agency Planner (`_plan_npc_action`)** | Background (`_bg_worker`, async) | ~140 output tokens | Strict JSON Schema (`format` in Ollama / `response_format` in OpenAI-compat), `temperature=0.2` | `_builtin_agency_policy()` (deterministic utility scorer) |

### Anti-Runaway & Budget Controls
- **Triage Gate**: Only wake an NPC Planner if (a) player just spoke to them, (b) they received a new cross-tenant whisper, (c) a visible/audible event occurred in their room, or (d) an overnight pulse fired. Max **2 Planner calls per player turn**.
- **Per-Actor Cooldowns**: Max 1 `TAMPER_EVIDENCE` attempt per actor per Act; max 1 `WHISPER_NPC` every 2 turns; hard cap on chain depth (`max_reaction_hops = 2`) so NPC-to-NPC whispers never loop infinitely.
- **Deterministic Fallback Parity**: `_builtin_agency_policy()` implements the exact same `ActionProposal -> ActionArbiter` interface, ensuring offline play without Ollama still executes the full reactive world and passes every regression invariant.

---

## 6. Concrete Implementation Plan (`v0.2` Milestones)

### Milestone 1 — `engine/action_arbiter.py` & Cartridge Affordance Schema
- Extend `cartridge/borrowed_clock_world_v3.json` with an explicit `agency_affordances` section:
  - `destructible_evidence`: maps each item (`cloakroom_trunk`, `camera_negatives`, `vent_vial`) to `{room, intact_state, burnt_state, residue_claim, fog_cue_zh, fog_cue_en, witness_sb_text, allowed_actors}`.
  - `actor_goals` & `authorized_claims`: bounded per-actor objectives and legal unlockable claims.
  - `solvability_invariants`: minimum reachable pillar claims checked before executing destructive or coercive state changes.
- Implement `ActionArbiter.evaluate_and_commit(actor, proposal, engine)`:
  - Validates `cited_sb_ids` against live `MR-Mem` shard.
  - Enforces physical room / witness / Barton guards.
  - Commits world mutations + `MR-Mem` `after`-chained blocks + witness spillover.
  - Logs structured `agency_trace` entries into `world_state.json`.

### Milestone 2 — Async Decoupled Planner & Dual-Mode Wiring (`v5_webapp/server.py`)
- Replace hardcoded `slots <= 5 / slots <= 2` triggers in `_check_world_ticks()` with **Hybrid Pressure + Agency**:
  - When local LLM is enabled, `_bg_worker` runs `_plan_npc_action()` for triaged actors; hardcoded slot ticks become a late safety net only if the culprit hasn't acted yet.
  - Wire `prompts/planner_system.md` (compact, schema-locked prompt tailored for 7B–14B local models) with strict Ollama `format` JSON Schema support.
  - Persist `npc_metrics[actor] = {perceived_threat, trust_in_player, last_action_turn}` alongside `world_state.json` (included automatically in atomic `snapshot` / `rollback`).

### Milestone 3 — `MR-Mem X-Ray` Agency Trace UI (`v5_webapp/index.html`)
- Add a compact **Agency Trace** tab/strip inside the `X-Ray` drawer displaying each autonomous decision live:
  `marcus -> TAMPER_EVIDENCE(cloakroom_trunk) | cited=[N4, N8] | verdict=ALLOWED | A -> A'` (or `BLOCKED_BY_WITNESS`), clicking a cited ID highlights that block in the SVG graph.
- Show clearly in the top bar / dev panel when `Local LLM Agency` is active vs `Offline Built-in Policy`.

### Milestone 4 — Verification & Adversarial Divergence Test Suite
Add `engine/test_v02_agency_invariants.py` covering:
1. **Epistemic Integrity**: Reject any proposal citing an absent, cross-tenant, or `[REDACTED]` (`archived`) `SB` ID.
2. **Zero-Softlock Stress (20 Randomized Runs)**: Even under a mock "hyper-aggressive culprit LLM" that tries to tamper with every evidence item on Turn 1 and intimidate every witness, both Act 1 and Act 2 remain 100% solvable via `A'` residue + Red-Pen cracks.
3. **Behavioral Divergence Proof (Live Local Model Eval)**: Run two contrasting playstyles against the same local 7B/9B model (e.g., *Aggressive Early Probe of Marcus* vs *Stealthy Forensics + High-Trust Clara*) and assert statistically distinct timelines (early trunk tamper vs proactive Clara tip-off) while maintaining 0% timeline drift and 0% cross-shard leaks.
