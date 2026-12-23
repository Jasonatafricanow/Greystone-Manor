[中文](./README.zh-CN.md) | **English**

# Greystone Manor (`v5`) — `MR-Mem` Cognitive Game Harness Reference Demo

A local detective game harness and playable reference demo (*Greystone Manor: Five Blizzard Nights*) powered by an in-process **`MR-Mem` (`TenantTrueSpanPool`, `v0.4.6+`)** memory runtime.

The repository is not built to demonstrate long-context prompt roleplay. It tests a specific engineering thesis: **when character epistemic state is hosted by a multi-tenant, bitemporal, governable local memory runtime, core investigative mechanics can map directly onto memory primitives rather than fragile ad-hoc dialogue state machines.**

- **Runtime constraints**: pure local SQLite (`per_user` 6 shards), `paid_api: forbidden`, zero modifications to upstream `MR-Mem` source.
- **Dual-mode responder**: built-in state-aware cognitive engine by default (`< 40ms`, works offline out of the box); optional local `127.0.0.1` OpenAI-compatible / Ollama endpoint.
- **Bilingual UI (`zh` / `en`)**: full Chinese and English game UI, forensic close-ups, dialogues, notary folio, redaction drafts, and X-Ray inspector switchable live without resetting progress (or via `?lang=en`).
- **Observability**: built-in `MR-Mem X-Ray` drawer rendering live 4-color governance graphs (`after` / `updates` / `contradicts` / `forgets`) and `as_of` point-in-time slices across all 6 tenant shards.

### Live Demo (`forgets` + `[REDACTED]` + `as_of` Time-Travel)

![Live Demo: Censor Black-Pen Redaction -> Wax Seal -> MR-Mem forgets & as_of Time-Travel](./docs/screenshots/en_demo_redaction_xray.gif)
*17s live capture: blacking out Marcus's private clause with the Censor Pen -> stamping the wax seal -> dashed gray `forgets` edges and `[REDACTED]` tombstones appearing live in `greystone_v3::marcus` -> scrubbing the `as_of` timeline (`N8–N10` vanish with zero future leakage while `N5` stays permanently `[REDACTED]`).*

| ADV Interrogation & Live `MR-Mem X-Ray` | 2.25x Optical Magnifier Forensics |
| :---: | :---: |
| ![ADV Interrogation & Live MR-Mem X-Ray Drawer](./docs/screenshots/en_adv_xray.jpg) | ![2.25x Optical Magnifier](./docs/screenshots/en_magnifier.jpg) |
| **3-Pen Folio: Red-Pen `Claim-Pair`** | **Co-located Black-Pen Redaction (`forgets`)** |
| ![3-Pen Notary Folio Red-Pen Press](./docs/screenshots/en_folio_redpen.jpg) | ![Co-located Black-Pen Redaction & Wax Seal](./docs/screenshots/en_folio_redact.jpg) |

---

## 1. Runtime Architecture & Ownership Boundaries

Dependency flows strictly one way from the Game Harness to `MR-Mem`: the game layer reads and writes character cognition through `TenantTrueSpanPool` without touching `mr_mem` / `mr_mem_aml` internals. Deterministic world state (rooms, clock, physical evidence state, public trust) lives in `world_state.json`, while subjective character cognition persists to per-tenant SQLite shards under `minds/`.

```mermaid
flowchart TB
  subgraph client["Frontend Layer (v5_webapp/index.html)"]
    UI1["Scene Exploration & 2.25x Optical Magnifier"]
    UI2["ADV Interrogation Layer"]
    UI3["3-Pen Notary Folio (Timeline / Red Pen / Black Pen / Snapshots)"]
    UI4["MR-Mem X-Ray Drawer (SVG Graph + as_of)"]
  end

  subgraph harness["Game Harness (v5_webapp/server.py + i18n_en.py)"]
    H1["HTTP /api/* Routes & Thread Lock (LiveMRMemGameEngine)"]
    H2["Deterministic World Layer: Clock / 8-Slot World Tick / A->A' Conservation / Judge"]
    H3["Async Intrigue Queue (_bg_worker): Cross-Actor Movement & Whisper Persistence"]
    H4["Dual-Mode Responder: Built-in State-Aware / Optional 127.0.0.1 Local LLM"]
  end

  subgraph mrmem["In-Process MR-Mem (TenantTrueSpanPool, Read-Only Reference)"]
    M1["6 Physically Isolated Tenant SQLite Shards\ngreystone_v3::{victor,clara,evelyn,oliver,grace,marcus}"]
    M2["Governance Primitives: after / updates / contradicts / forgets"]
    M3["Retrieval & Consolidation: search / session_search / as_of / sleep_prepare"]
  end

  UI1 & UI2 & UI3 --> H1
  H1 --> H2 & H3 & H4
  H2 & H3 & H4 --> M1
  M1 --> M2 & M3
  M3 --> UI4
```

### Layer Responsibilities

| Layer | Owned State & Invariants | Explicit Non-Goals |
| :--- | :--- | :--- |
| **`MR-Mem` Core** | Subjective character memory storage, physical shard isolation, bitemporal timestamps (`occurred_at_hint` / `timestamp`), governance edges (`after` / `updates` / `contradicts` / `forgets`), co-located `[REDACTED]` masking, raw span provenance, `sleep_prepare` | Does not enforce physical world rules, pacing convergence, or win/loss adjudication |
| **Game Harness (`server.py`)** | Deterministic world state (actor positions, 8-slot World Tick, `A -> A'` evidence destruction conservation), `Claim-Pair` contradiction rules, `L0 -> L1 -> L2` defense gates, atomic snapshot copy (`world_state.json` + `minds/`), `as_of` read-projection filtering, `zh`/`en` localization | Does not bypass `MR-Mem` to keep a shadow copy of character beliefs in JSON |

---

## 2. Mapping `MR-Mem` Primitives to Game Mechanics

Each core gameplay action corresponds to a concrete `MR-Mem` call and persistence effect:

| `MR-Mem` Primitive | Core Call / Field | Gameplay Mechanic | Observable Effect in `X-Ray` |
| :--- | :--- | :--- | :--- |
| **Multi-tenant physical isolation** | `TenantTrueSpanPool(..., tenant_isolation="per_user")` | 6 strictly isolated suspect perspectives with no shared global context | Switching among the 6 tenant tabs shows only witnessed or explicitly written blocks; background whispers (e.g., Thorne pressuring Evelyn) land only in the target shard |
| **Bitemporal modeling** | Separate `occurred_at_hint` (event time) and `timestamp` (ingestion/learned time); `as_of` queries | Folio Page 1 dual-axis timeline (`By Event` / `By Discovery`); NPC misjudgment from confusing when an event happened vs. when another character learned of it | Each block displays both `occ` and `ts`; historical `as_of` slices exclude future blocks |
| **Causal sequence chain** | `action="new"` + `after=[prev_live_id]` in `inline_proposal` | Continuous behavioral history per character across an investigation | Cyan `after` edges link sequential blocks in order |
| **Belief revision (D1)** | `action="updates"` + `updates=[target_id]` + `standing` inheritance | Clearing a bitemporal misunderstanding updates an NPC's belief without erasing the prior record | Amber `updates` edge points to the superseded block, which remains visible with a `[Prior Belief · Superseded by Nx]` marker while the newer block wins retrieval |
| **Dual-active contradiction (D2)** | `action="contradicts"` + `contradicts=[target_id]` | Vermilion Red-Pen `Claim-Pair` confrontation and formal adjudication | Crimson `contradicts` edge connects testimony and evidence while keeping both blocks active (no silent overwrite of false testimony) |
| **Irreversible forgetting & co-located masking** | `action="forgets"` + `forgets=target_sbs` + `session_search` / `search(include_spans=True)` | Censor Black Pen: player selects and blacks out private clauses in a witness draft to preserve crucial testimony | Dashed gray `forgets` edge creates a `[REDACTED]` tombstone; forgotten blocks turn `archived`, drop to `0` literal hits in `session_search`, and remain masked even under historical `as_of` queries |
| **Offline sleep consolidation** | `pool.sleep_prepare({"user_id": uid, "mode": "DREAM"})` | Night 1 -> Day 2 dawn consolidation and witness realizations | Overnight transition runs `sleep_prepare` and appends morning epiphany blocks linked via `after` |
| **Physical snapshot rollback** | Close `TenantTrueSpanPool` to flush SQLite -> copy `minds/` + `world_state.json` -> restore & reopen | Folio Page 8 notary safety snapshot and one-click rollback | All 6 SQLite shards and world state revert atomically with zero residual future blocks |

### End-to-End Execution Trace

Below is the exact internal trace for a Black-Pen redaction (`POST /api/redact-deal`) followed by a historical `as_of` audit (`GET /api/xray?as_of=...`):

```text
1. Pre-ingested & dialogue blocks in shard greystone_v3::marcus
   N5  [occ=2026-01-10 ts=22:10] facets=["私罪把柄" / "Private Leverage"]
       Raw span co-locates the private clause (escrow film & seal) with the
       window clause ("22:00 to 22:10 ... hallway stood empty")
   N9  [occ=2026-01-10 ts=23:29] facets=["私罪把柄", "谈判私罪关联"]

2. Player blacks out the private clause on Folio Page 5 and presses Wax Seal -> POST /api/redact-deal
   Harness collects all active blocks in the shard carrying the private-leverage facet [N5, N9, ...]
   and invokes pool.add():
     inline_proposal.items = [{
       "action": "forgets",
       "forgets": ["N5", "N9"],
       "text": "marcus签下封口契约：[REDACTED]（局部涂黑私事并保留关键证词）",
       "facets": ["封口契约"]
     }]

3. Immediate dual-probe verification (server.py redact_deal)
   pool.session_search(query=banned_probe, match_mode="literal").total_hits == 0  # erased term gone
   pool.session_search(query="21:46",      match_mode="literal").total_hits >= 1  # kept testimony intact
   pool.search(..., include_spans=True).spans
     -> preserves the surrounding 22:00–22:10 shell around [REDACTED]

4. Historical time-slice audit -> GET /api/xray?as_of=2026-01-10T23:12:00Z&lang=en
   - Blocks with timestamp > 23:12:00Z are excluded (zero future leakage)
   - Blocks targeted by forgets remain archived + [REDACTED] under as_of (irreversible forgetting contract)
```

<details>
<summary><strong>Spoiler: Dual-Killer Structure Driving Track A (Black-Pen Backfire) vs. Track B (Overnight Bribery Alliance)</strong></summary>

- **Two-stage murder relay**: At `21:40`, Dr. Victor Thorne poisons Arthur's hot tea with odorless aconite and smashes the grandfather clock forward to `22:30` at `21:46`. Between `22:00` and `22:10`, while the parlor bridge game is underway, family counsel Marcus Vance slips into the study, finishes off the still-breathing Arthur with silver-plate potassium cyanide stolen from Evelyn's paint trunk, and flicks dry powder onto the overturned cup's dry inner rim. The `21:55–23:05` bridge score sheet used to check Thorne in Act 1 flips polarity in Act 2 to clear all three bridge players and shatter Marcus's `L1` frame-up.
- **Track A (signing Marcus's Black-Pen deal on Night 1)**: At `03:15`, Thorne shouts from detention that he only used odorless aconite while Marcus destroys the film canister in the conservatory stove. Because `MR-Mem` `forgets` is irreversible, the player cannot recover the erased clause via `as_of`; instead they pair the remaining `[REDACTED]` shell (`22:00–22:10` gap) with at least two independent proofs via `POST /api/unseal-fraud` to obtain Deputy Barton's judicial revocation order.
- **Track B (refusing Marcus's deal on Night 1 — either zero black seals or lawfully shielding Oliver only)**: At `03:15`, Marcus writes a real NPC-to-NPC bribery block into `greystone_v3::oliver`, causing Oliver to feign amnesia at dawn; the player cracks the overnight pact with Day 2 physical evidence via Red-Pen `contradicts`.
- **`A -> A'` evidence destruction conservation**: World Ticks during the 8-slot budget and the overnight transition can destroy intact evidence `A` (trunk bottle label scraped/burned; `M.V.-19` canister incinerated in the stove). The UI switches to dedicated scorched/ash macro paintings while ensuring degraded traces `A'` satisfy every adjudication pillar identically so no soft-lock can occur.

</details>

---

## 3. HTTP API Surface (`v5_webapp/server.py`)

Built on Python's standard-library `ThreadingHTTPServer` with zero external web framework dependencies. All `GET` endpoints accept `?lang=zh|en`, and `POST` endpoints accept `"lang": "zh"|"en"` in the JSON body:

| Route | Method | Behavior & Underlying Interaction |
| :--- | :---: | :--- |
| `/`, `/assets/<name>` | `GET` | Frontend SPA and 22 local oil-painting assets; `/favicon.ico` returns `204` |
| `/api/state` | `GET` | Full localized world state, shuffled non-spoiler forensic methods, bitemporal claims (`acquired_label` / `occurred_rank`), and snapshot metadata |
| `/api/toasts` | `GET` | Polls and drains localized notifications from the async background intrigue queue |
| `/api/xray?as_of=<ISO>&lang=<lang>` | `GET` | Exports all 6 tenant shards' active/archived blocks, 4 governance edge sets, and `as_of` read projection |
| `/api/move`, `/api/inspect` | `POST` | Moves rooms or runs a forensic method (spends slots, updates trust, triggers `World Tick` and `A -> A'` transitions) |
| `/api/talk` | `POST` | Runs `_recall_internal` -> dual-mode responder -> `_commit_internal` (with same-text idempotent dedup) -> optional async background job |
| `/api/press-claim` | `POST` | Validates unordered `(claim_a, claim_b)` pair and writes a `contradicts` edge (Evelyn `L0` also triggers a bitemporal `updates` revision) |
| `/api/redact-deal` | `POST` | Writes a `forgets` tombstone and runs literal dual-probe verification (`banned_hits == 0` / `kept_hits >= 1`) |
| `/api/unseal-fraud` | `POST` | Validates `>= 2` independent Day 2 proofs on Track A and issues the revocation warrant |
| `/api/adjudicate` | `POST` | Validates accused suspect and multi-pillar contradiction closure (`act1` / `act2`), writes final `contradicts` edges, and evaluates endings |
| `/api/advance-night` | `POST` | Executes `sleep_prepare(DREAM)`, sets `negatives_state = A_PRIME_BURNT_ASH`, and triggers Track A/B `03:15` events |
| `/api/snapshot`, `/api/rollback` | `POST` | Atomically closes and copies/restores `minds/` and `world_state.json` |
| `/api/config/llm` | `POST` | Configures an optional local OpenAI-compatible endpoint (hard-restricted to `127.0.0.1` / `localhost`) |

---

## 4. Engineering Trade-Offs & Known Limits

1. **Default encoder vs. offline bundle size**: To keep the standalone package zero-download, startup falls back to `local-ngram-512` (character 2/3-gram hash vectors) when `--bge-dir` / `MRMEM_BGE_DIR` is omitted. Pass `--bge-dir` to mount local ONNX `BAAI/bge-small-zh-v1.5`.
2. **Canonical SQLite shard language**: Pre-ingested SQLite shards remain stored in canonical form so literal `session_search` redaction probes and snapshots stay invariant across live `zh <-> en` language switches; `get_xray(lang="en")` translates pre-ingested blocks, runtime blocks, and facets on read.
3. **`as_of` reverse-pointer trimming (`E1` upstream debt)**: Pruning future reverse pointers (`updated_by / contradicted_by / continued_by`) against `visible_ids` and keeping `forgets` blocks masked under historical `as_of` currently live in the Harness (`serialize_stored_sb` and `get_xray`); moving these into `MR-Mem`'s core read path is tracked in [docs/MR_MEM_GAME_SUBSTRATE_WHITEPAPER_v1_1.md](./docs/MR_MEM_GAME_SUBSTRATE_WHITEPAPER_v1_1.md).
4. **Built-in responder vs. local LLM (`v0.1` scope)**: The default built-in responder uses state-aware routing over live shard state to guarantee `< 40ms` latency and zero spoilers. In `v0.1`, enabling a local Ollama / LM Studio model unlocks free-form 1920s dialogue phrasing guided by `prompts/npc_*.md` (plus an English directive when `lang=en`), while evidence tampering and cross-NPC whispers still follow deterministic rules. Elevating local LLMs to drive memory-grounded NPC actions and world consequences (cooperation, cross-tenant whispers, witness-blocked evidence destruction) under deterministic `A -> A'` conservation is designed for `v0.2` in [docs/V0_2_LLM_AGENCY_DESIGN.md](./docs/V0_2_LLM_AGENCY_DESIGN.md).
5. **Idempotent dedup scope**: `_commit_internal` deduplicates only identical same-shard `action="new"` writes with no `sin_text` or `target_ids`, preventing repeated clicks on the same quick topic from polluting X-Ray graphs.

---

## 5. Quickstart & Regression Tests

### Option A: Standalone Release Bundle (No `MR-Mem` Clone Required)

Download `Greystone-Manor-v0.1.0-standalone.zip` from [GitHub Releases](https://github.com/Jasonatafricanow/Greystone-Manor/releases), unzip it, install `numpy`, and start the local server:

```bash
pip install -r requirements.txt

# Windows: double-click v5_webapp/start_v5_game.bat
# macOS / Linux:
bash v5_webapp/start_v5_game.sh
```

Open `http://127.0.0.1:8765/?lang=en` (English) or `http://127.0.0.1:8765` (Chinese).

### Option B: Run From Source

Requires Python `3.12+`, `numpy>=1.26,<3`, and a read-only local checkout of [MR-Mem](https://github.com/Jasonatafricanow/MR-Mem) (no Qdrant, no external network):

```bash
git clone https://github.com/Jasonatafricanow/MR-Mem.git
git clone https://github.com/Jasonatafricanow/Greystone-Manor.git
cd Greystone-Manor
pip install -r requirements.txt

# Auto-detection order: --mrmem-repo -> $MRMEM_REPO -> ./vendor/MR-Mem -> ../MR-Mem
python3 v5_webapp/server.py --host 127.0.0.1 --port 8765
```

### Automated All-Branch Regression (CLI Engine)

```bash
python3 engine/self_test_v3_all_branches.py
```

Runs 16 real `MR-Mem` checks: cartridge static lint (0 violations), Track A Black-Pen backfire + irreversible `as_of` check + `unseal-fraud`, Track B overnight bribery alliance, all 3 `A -> A'` degraded-evidence win paths, and atomic snapshot/rollback zero-future-leakage verification.

### Verification Ledger

| Round | Harness / Mode | Scale | Key Fixes Closed |
| :--- | :--- | :--- | :--- |
| **Harness v1 / v2** | 5 / 7 isolated subagents × `MR-Mem` | 27 + 50 turns | Fixed `E1` (`as_of` reverse pointers), `E2` (Act 2 target shortcut), `E3` (window truncation squeezing `standing`); rebuilt around `Claim-Pair` + dual-killer dual-track |
| **V5 CU R1 -> R3** | Real Chromium `1440×900` blind play | 272 / 580 / 301 steps | Fixed magnifier letterbox Y-offset, pre-inspection dialogue spoiler, fixed method ordering, bitemporal sorting & discovery timestamps, Day 2 stove access, notebook scroll retention, `forgets` masking across `as_of`, and same-text dedup; R3 finished with `0` console errors / `0` 404s |
| **V5 CU R4 -> V5.5** | Adversarial edge-case pass (out-of-order, 0 slots, trust collapse, `1280×800`, XSS, hotkeys) | 390+ steps | Added dual-state intact/scorched trunk paintings (22 assets total), prologue/ending keyboard locks, 0-slot badges & rules tooltip, out-of-order spoiler gates, room-exit dialogue lock, `1280×800` clock retention |

---

## 6. Directory Layout

```text
Greystone-Manor/
├── README.md                                    # English technical documentation (this file)
├── README.zh-CN.md                              # Chinese technical documentation
├── LICENSE                                      # MIT License
├── requirements.txt                             # Minimal runtime dependency (numpy)
├── CU_PLAYTEST_TASK_BRIEF.md                    # Spoiler-free Computer Use blind playtest brief
├── v5_webapp/
│   ├── server.py                                # In-process MR-Mem web engine & HTTP API
│   ├── i18n_en.py                               # Complete English localization & X-Ray read translations
│   ├── index.html                               # Bilingual frontend (magnifier / ADV / folio / X-Ray)
│   ├── assets/                                  # 22 local oil paintings (4 scenes + 6 portraits + 12 close-ups)
│   ├── start_v5_game.bat / start_v5_game.sh     # Launch scripts
├── cartridge/
│   ├── borrowed_clock_world_v3.json             # Rules, defense layers, Claim-Pair pillars, World Ticks, forensics
│   └── borrowed_clock_preingest_6actors_v3.json # 6-tenant pre-ingestion windows
├── prompts/                                     # 8 isolated NPC/GM prompts (for local LLM / multi-agent runs)
├── engine/
│   ├── mrmem_borrowed_clock_harness.py          # CLI cognitive engine
│   └── self_test_v3_all_branches.py             # 16-check real MR-Mem automated regression suite
├── test_scenarios/
│   └── PLAYTEST_SCENARIOS_AND_SCORECARD_v3.md   # Multi-agent playtest scorecard
└── docs/
    ├── MR_MEM_GAME_SUBSTRATE_WHITEPAPER_v1_1.md # Architecture whitepaper v1.1 & test ledger
    ├── SCRIPT_BIBLE_V3_BORROWED_CLOCK.md        # Full story timeline & dual-track design doc (spoilers)
    ├── V0_2_LLM_AGENCY_DESIGN.md                # Planned v0.2 memory-grounded NPC agency architecture
    └── screenshots/                             # Live bilingual demo GIFs & screenshots (en_* / zh_*)
```
