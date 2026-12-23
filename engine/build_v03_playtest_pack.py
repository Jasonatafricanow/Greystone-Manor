#!/usr/bin/env python3
"""Build a self-contained Greystone Manor v0.3 LLM Subagent Playtest Pack ZIP.

Packages:
  - Full tracked Greystone-Manor repo (server, UI, cartridges, prompts, tests)
  - Vendored read-only `vendor/MR-Mem/src` + `vendor/Mind-Runtime/src` (0 external clones needed)
  - Root `SUBAGENT_LLM_PLAYTEST_BRIEF.md` instructing an orchestrator (e.g. Task) to spawn
    isolated roleplay subagents (Player Detective + 6 Suspects) against the live v0.3 HTTP API
    and audit MR-Mem + Mind-Runtime invariants end-to-end.
"""
from __future__ import annotations

import argparse
import pathlib
import subprocess
import tempfile
import zipfile

PACK_ROOT = pathlib.Path(__file__).resolve().parent.parent

BRIEF_MD = """# Greystone Manor `v0.3.1` — Multi-Subagent LLM Playtest Task Brief

## Objective
Run an authentic **multi-agent roleplay & cognitive-substrate playtest** of **Greystone Manor `v0.3.1`** (`MR-Mem` + `Mind-Runtime` + `ActionArbiter` + 5-Day Blizzard Loop) by spawning isolated subagents:
1. **1 Blind Detective Player Subagent (`Lyndon Moore`)** — plays completely blind using ONLY HTTP player responses from `v5_webapp/server.py` (NEVER reads `cartridge/`, `docs/`, or `prompts/`).
2. **6 Isolated Suspect Subagents (`victor`, `marcus`, `evelyn`, `clara`, `oliver`, `grace`)** — on every turn, fetch ONLY that actor's isolated context via `GET /api/actor/<id>/context`, ask that actor's subagent to reply with closed-world JSON (`public_reply` + `proposed_action` + `cited_sb_ids`), and submit it via `POST /api/actor/<id>/submit-turn`. NEVER share cross-actor memory or player folio state with suspect subagents!
3. **Optional Overnight Subagent Actions** — before calling `POST /api/advance-night`, you may query free suspects via `GET /api/actor/<id>/context` and submit their overnight proposals inside `POST /api/advance-night` (`{"night_actions": [{"actor": "...", "proposed_action": {...}}]}` or `{"night_actions": {"marcus": {"proposed_action": {...}}}}`). Every overnight action is audited to persisted `arbiter_log` with `phase: "night_transition"` and causal `negatives_burnt_cause` (`llm_night_action` vs `scripted_track_b`).

## Quickstart (Requires Python 3.12+, Zero External Clones, `paid_api: forbidden`)
```bash
pip install -r requirements.txt
python3.12 v5_webapp/server.py --host 127.0.0.1 --port 8765
# Note: if browser URLBlocklist blocks 127.0.0.1/localhost, pass `--host 127.0.0.2`.
```
`server.py` enforces `Python >= 3.12` (required by PEP 695 `type ... =` in `vendor/Mind-Runtime`) and automatically detects bundled `vendor/MR-Mem` and `vendor/Mind-Runtime`.

## 5-Day Blizzard Pacing Rules (`v0.3`)
- **Day 1 (`8` forensic slots)**: `conservatory_archive` is snow-locked (`ROOM_SNOW_LOCKED`); investigate `study`, `parlor`, and `wine_cellar`. At `0` slots, new inspections return `DAY_SLOTS_EXHAUSTED` (talking, Red-Pen pressing, adjudicating, and re-inspecting stay open until you click/call `POST /api/advance-night`).
- **Day 2 (`6` slots)**: Snowdrifts clear and `conservatory_archive` unlocks. Act 2 adjudication requires detaining Thorne (`act1_victor_broken`) AND reaching `day >= 2`. Thorne's `03:15` aconite roar + Dual-Track Night + `MR-Mem sleep_prepare(DREAM)` epiphanies fire dynamically on the **first night after Thorne is detained**.
- **Days 3–4 (`6` slots/day)**: **Two-Way Entropy Law** — free culprits' `guilt_pressure`/`alarm` rise while allies' `player_trust` rises; Day 4 delivers a diegetic lifeline note if key leads are still missing.
- **Day 5 (`8` final slots) -> Day 6 08:00 Snowplow DDL**: Advancing past Day 5 triggers `END_03_ESCAPED_FINISHER` (Thorne detained, Marcus uncaught) or `END_05_BLIZZARD_COLD_CASE` (neither caught).

## Complete HTTP API Reference
### Detective Player Endpoints
- `GET /api/state?lang=zh|en` — full player-visible state (`day`, `max_days`, `days_remaining`, `unlocked_rooms`, `slots_left`, `notebook_claims`, `forensics`, `actor_moods`)
- `POST /api/move` (`{"room": "parlor"}`) — triggers `ON_CONTEXT_CHANGE` wakes & unseen-room `NPC <-> NPC` simulation
- `POST /api/inspect` (`{"target": "cu_clock", "zone": "glass_face", "method": "side_light_check"}`)
- `POST /api/stakeout` (`{"room": "parlor"}`) — `+5m` virtual-clock stakeout to intercept `DEFERRED` covert tampering red-handed (`CAUGHT_IN_THE_ACT`) on `cloakroom_trunk` OR `camera_negatives`
- `POST /api/relay-claim` (`{"actor": "grace", "claim_id": "C_MINER_LAMP_13"}`) — cross-source epistemic relay into target's `MR-Mem` shard
- `POST /api/press-claim` (`{"actor": "...", "claim_a": "...", "claim_b": "..."}`) — Red-Pen confrontation (also steps `Mind-Runtime` affect & longitudinal reappraisal!)
- `POST /api/redact-deal`, `POST /api/unseal-fraud`, `POST /api/adjudicate` (`stage: "act1"|"act2"`, `pairs`, `accused`)
- `POST /api/advance-night` (`{"lang": "zh", "night_actions": [...]}`) — advances Day `N -> N+1` (or Day `5 -> Day 6 08:00 DDL`)
- `POST /api/snapshot` / `POST /api/rollback` — crash-safe SHA-256 manifest + `state_epoch` fenced rollback

### Isolated Suspect Subagent Dual-API (Use This For True LLM Subagent Agency!)
- `GET /api/actor/<id>/context?q=<topic>&lang=zh|en` — returns strictly isolated `system_prompt`, `scene_ambient`, `defense_tier`, `mr_affect_guidance` (`ADR-0031 Surface`), `active_sb_ids`, `active_blocks_in_own_shard`, and `allowed_proposed_actions`
- `POST /api/actor/<id>/submit-turn` (`{"player_utterance": "...", "actor_response": { ... }, "spend_slot": false, "lang": "zh"}`):
  - Admits `actor_response.proposed_action` (`TAMPER_EVIDENCE` for `cloakroom_trunk`/`camera_negatives`, `WHISPER_NPC`, `COORDINATE_ALIBI`, `OFFER_COOPERATION`, `TIP_OFF_PLAYER`, `MOVE_ROOM`, `HOLD_STEADY` + `cited_sb_ids`) straight into `Mind-Runtime` `IntentLifecycleService` -> `ActionArbiter`
  - Filters `grant_claims` against per-actor whitelist (`rejected_grant_claims`)
  - Enforces `DeterministicExpressionGuardChain` (`enforced_fallback: true` replaces 1920s era leaks like `"手机"`/`"暴雨"`/`"CCTV"`/`"pouring rain"`)
- `GET /api/xray?as_of=...` — inspect BOTH `shards` (`MR-Mem`) AND `mr_monitor` (`MR Affect`, `Surface`, `Patterns`, `Longitudinal`, `Intents`) for the final engineering audit (orchestrator/auditor ONLY — never show to Detective or Suspect subagents!)

## Required Verification Report (`LLM_SUBAGENT_PLAYTEST_REPORT.md`)
Record factual measurements and concrete playtest transcripts for:
1. **Epistemic Isolation**: Did any suspect subagent ever leak clues absent from its own `MR-Mem` shard?
2. **True LLM Behavioral Agency**: Did suspect subagents autonomously propose `TAMPER_EVIDENCE`, `COORDINATE_ALIBI`, `WHISPER_NPC`, or `OFFER_COOPERATION` via `proposed_action` that caused real `ActionArbiter` outcomes (`DEFERRED -> ON_CONTEXT_CHANGE -> COMPLETED`, Stakeout `CAUGHT_IN_THE_ACT`, or `BLOCKED` on hallucinated `cited_sb_ids`)?
3. **Guardrails & H6 Audit**: Count of `ExpressionGuard` `enforced_fallback` triggers, `rejected_grant_claims`, H6 anti-sweet-talk checks (`0` slow trust mutation on flattery), and `forgets` coercion blocks (`leverage_redacted_refused`).
4. **5-Day Blizzard Loop & Two-Way Entropy**: Verify Day-1 snow-locked conservatory, daily slot cap, dynamic post-detention `03:15` upheaval + `sleep_prepare(DREAM)` Stretch epiphanies, Days 3–5 Two-Way Entropy shifts, and final ending reached.
5. **Blind Playability & Fun Critique**: Honest evaluation from the Detective subagent on pacing, deduction satisfaction, fairness, and any friction points for `v0.3.1`.
"""


def add_tree(zf: zipfile.ZipFile, src_root: pathlib.Path, arc_prefix: str) -> None:
    for fp in sorted(src_root.rglob("*")):
        if not fp.is_file():
            continue
        if "__pycache__" in fp.parts or fp.suffix == ".pyc":
            continue
        rel = fp.relative_to(src_root).as_posix()
        zf.write(fp, f"{arc_prefix}/{rel}")


def build_pack(out_zip: pathlib.Path, mrmem_repo: pathlib.Path, mr_repo: pathlib.Path, prefix: str = "Greystone-Manor-v0.3.1") -> None:
    out_zip.parent.mkdir(parents=True, exist_ok=True)
    res = subprocess.run(
        ["git", "-C", str(PACK_ROOT), "ls-files", "--cached", "--others", "--exclude-standard"],
        capture_output=True, text=True, encoding="utf-8", check=True,
    )
    rel_files = [ln.strip() for ln in res.stdout.splitlines() if ln.strip()]
    if out_zip.exists():
        out_zip.unlink()
    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zout:
        for rel in sorted(set(rel_files)):
            fp = PACK_ROOT / rel
            if not fp.is_file() or "__pycache__" in fp.parts or fp.suffix == ".pyc":
                continue
            zout.write(fp, f"{prefix}/{rel}")
        zout.writestr(f"{prefix}/SUBAGENT_LLM_PLAYTEST_BRIEF.md", BRIEF_MD.encode("utf-8"))
        add_tree(zout, mrmem_repo / "src", f"{prefix}/vendor/MR-Mem/src")
        for meta in ("LICENSE", "pyproject.toml"):
            if (mrmem_repo / meta).exists():
                zout.write(mrmem_repo / meta, f"{prefix}/vendor/MR-Mem/{meta}")
        add_tree(zout, mr_repo / "src", f"{prefix}/vendor/Mind-Runtime/src")
        for meta in ("LICENSE", "pyproject.toml"):
            if (mr_repo / meta).exists():
                zout.write(mr_repo / meta, f"{prefix}/vendor/Mind-Runtime/{meta}")
    print(f"PACK_BUILT: {out_zip} ({out_zip.stat().st_size / (1024 * 1024):.2f} MB)")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Greystone Manor v0.3 Standalone / Subagent LLM Playtest Pack")
    parser.add_argument("--out", required=True)
    parser.add_argument("--mrmem-repo", default=r"D:\repos\MR-Mem")
    parser.add_argument("--mr-repo", default=r"D:\repos\Mind-Runtime")
    parser.add_argument("--prefix", default="Greystone-Manor-v0.3.1")
    args = parser.parse_args()
    build_pack(pathlib.Path(args.out), pathlib.Path(args.mrmem_repo), pathlib.Path(args.mr_repo), args.prefix)


if __name__ == "__main__":
    main()
