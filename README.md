[中文](./README.zh-CN.md) | **English**

# Greystone Manor (`v5`) — `MR-Mem` Cognitive Game Harness Reference Demo

**A playable local detective mystery where 6 suspects share zero global context — every alibi, lie, belief revision, contradiction, and permanent black-pen redaction runs live on real [`MR-Mem`](https://github.com/Jasonatafricanow/MR-Mem) memory primitives.**

### Live Demo (`forgets` + `[REDACTED]` + `as_of` Time-Travel)

![Live Demo: Censor Black-Pen Redaction -> Wax Seal -> MR-Mem forgets & as_of Time-Travel](./docs/screenshots/en_demo_redaction_xray.gif)
*17s live capture: blacking out Marcus's private clause with the Censor Pen → stamping the wax seal → dashed gray `forgets` edges and `[REDACTED]` tombstones appearing live in `greystone_v3::marcus` → scrubbing the `as_of` timeline (`N8–N10` vanish with zero future leakage while `N5` stays permanently `[REDACTED]`).*

| ADV Interrogation & Live `MR-Mem X-Ray` | 2.25x Optical Magnifier Forensics |
| :---: | :---: |
| ![ADV Interrogation & Live MR-Mem X-Ray Drawer](./docs/screenshots/en_adv_xray.jpg) | ![2.25x Optical Magnifier](./docs/screenshots/en_magnifier.jpg) |
| **3-Pen Folio: Red-Pen `Claim-Pair`** | **Co-located Black-Pen Redaction (`forgets`)** |
| ![3-Pen Notary Folio Red-Pen Press](./docs/screenshots/en_folio_redpen.jpg) | ![Co-located Black-Pen Redaction & Wax Seal](./docs/screenshots/en_folio_redact.jpg) |

---

## Why This Demo Exists (Prompt Roleplay vs. Epistemic Memory Engine)

Most "AI detective games" stuff the whole case into one giant system prompt and pray the LLM doesn't leak spoilers or contradict itself. **Greystone Manor** proves an architectural thesis: **when character cognition lives in a multi-tenant, bitemporal, governable SQLite memory runtime (`MR-Mem` `TenantTrueSpanPool`, `v0.4.6+`), investigative game mechanics map directly onto real memory primitives.**

| Fragile Prompt-Only AI Roleplay | Greystone Manor + `MR-Mem` (`v0.4.6+`) | Observable Proof |
| :--- | :--- | :--- |
| **NPCs leak clues they never witnessed** | **6 physically isolated SQLite tenant shards** (`per_user`) — zero shared context across suspects. | Switch all 6 tabs in live `MR-Mem X-Ray` drawer |
| **Event time & discovery time blur together** | **Bitemporal modeling** (`occurred_at_hint` vs `timestamp` + `as_of` slices) drives dual-axis Folio timelines and NPC misunderstandings. | Scrub `as_of` slider live in `X-Ray` |
| **Confronting a lie overwrites or forgets it** | **Dual-active `contradicts` + `updates` edges** keep false testimony and physical proof side-by-side (`Claim-Pair`) without silent erasure. | Crimson `contradicts` & amber `updates` graph edges |
| **"Forgetting" a secret can be undone by prompt tricks** | **Irreversible `forgets` + co-located `[REDACTED]` masking** drops erased phrases to `0` hits in literal `session_search` even under historical `as_of`. | Dual-probe verification on `POST /api/redact-deal` |
| **Requires paid cloud APIs & slow turns** | **100% local, `< 40ms` built-in state-aware engine** (optional `127.0.0.1` Ollama/LM Studio) + live `zh`/`en` UI switch + zero upstream `MR-Mem` edits. | Standalone ZIP release + 16-check CLI regression |

---

## 30-Second Quickstart

### Option A — Standalone Release Bundle (Fastest, No `MR-Mem` Clone Needed)

Download `Greystone-Manor-v0.1.0-standalone.zip` from [GitHub Releases](https://github.com/Jasonatafricanow/Greystone-Manor/releases), unzip, and start:

```bash
pip install -r requirements.txt

# Windows: double-click v5_webapp/start_v5_game.bat
# macOS / Linux:
bash v5_webapp/start_v5_game.sh
```

Open `http://127.0.0.1:8765/?lang=en` (English) or `http://127.0.0.1:8765` (Chinese) — switch languages live anytime without losing progress.

### Option B — Run From Source & Verify All Branches

Requires Python `3.12+`, `numpy>=1.26,<3`, and a read-only local checkout of [MR-Mem](https://github.com/Jasonatafricanow/MR-Mem):

```bash
git clone https://github.com/Jasonatafricanow/MR-Mem.git
git clone https://github.com/Jasonatafricanow/Greystone-Manor.git
cd Greystone-Manor
pip install -r requirements.txt

python3 v5_webapp/server.py --host 127.0.0.1 --port 8765   # auto-detects ../MR-Mem
python3 engine/self_test_v3_all_branches.py                # 16 real MR-Mem branch & rollback checks
```

---

## What You Can Inspect Live in `MR-Mem X-Ray`

- **4-Color Governance Graph**: Cyan `after` causal chains, amber `updates` belief revisions, crimson dual-active `contradicts` confrontations, and dashed gray irreversible `forgets` tombstones.
- **Dual-Track Consequences**: Signing Marcus's Black-Pen deal (Track A) triggers irreversible redaction backfire; refusing it (Track B) triggers an overnight NPC-to-NPC bribery write into Oliver's shard (`sleep_prepare(DREAM)`).
- **`A -> A'` Conservation & Atomic Rollback**: Even when suspects burn physical evidence overnight, degraded traces `A'` preserve every adjudication path (zero soft-locks); Folio Page 8 snapshots close and restore all 6 SQLite shards + `world_state.json` atomically.

---

## Honest Scope (`v0.1`) & Documentation

In `v0.1`, enabling a local `127.0.0.1` Ollama / LM Studio endpoint unlocks free-form 1920s dialogue phrasing while tampering and cross-NPC whispers stay deterministic (full memory-grounded LLM agency is designed for `v0.2`). Default startup uses zero-download `local-ngram-512` (pass `--bge-dir` for ONNX BGE embeddings).

| Document | Contents |
| :--- | :--- |
| [docs/TECHNICAL_REFERENCE.md](docs/TECHNICAL_REFERENCE.md) | Full Mermaid architecture, 8-primitive mapping table, end-to-end `forgets`/`as_of` trace, 14-route HTTP API, trade-offs, CU verification ledger (1,500+ playtest steps), and directory layout |
| [docs/MR_MEM_GAME_SUBSTRATE_WHITEPAPER_v1_1.md](docs/MR_MEM_GAME_SUBSTRATE_WHITEPAPER_v1_1.md) | Architecture whitepaper v1.1 & empirical test ledger |
| [docs/V0_2_LLM_AGENCY_DESIGN.md](docs/V0_2_LLM_AGENCY_DESIGN.md) | Planned `v0.2` memory-grounded NPC agency & `ActionArbiter` design |
| [docs/SCRIPT_BIBLE_V3_BORROWED_CLOCK.md](docs/SCRIPT_BIBLE_V3_BORROWED_CLOCK.md) | Complete dual-track story bible (contains spoilers) |
| [CU_PLAYTEST_TASK_BRIEF.md](CU_PLAYTEST_TASK_BRIEF.md) | Spoiler-free Computer Use blind playtest protocol |

MIT License — see [LICENSE](LICENSE).
