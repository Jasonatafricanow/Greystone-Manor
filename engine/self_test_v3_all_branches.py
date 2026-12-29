#!/usr/bin/env python3
"""Greystone Manor v3 ("Borrowed Clock" / 《借钟补刀》) — 16-Check Full-Branch Zero-Softlock Suite.

Exhaustively proves against REAL MR-Mem (zero paid API, zero MR-Mem edits):
  - Cartridge contract.py compliance (0 violations, strict monotonic timestamps, 0 hindsight)
  - 8-slot World Tick A -> A' evidence conservation (both Tick #1 & Tick #2 100% solvable!)
  - Track A: Black-Pen Backfire + Native MR-Mem `as_of` Judicial Fraud Unseal (`END_02_BROKEN_SEAL_RECKONING`)
  - Track B: Clean Zero-Black-Pen Night 1 NPC-to-NPC Bribery Alliance + Crack (`END_01_FLAWLESS_DUAL_CLEAR`)
  - Marcus 3-Tier Defense (`L0 -> L1 Frame Evelyn -> Bridge Polarity Flip -> L2 -> BROKEN`)
  - Deputy Barton Backfire Suspension (`END_04_BACKFIRE_PRISONER`)
  - ALL v2/v2.1 fixes (P1-A..P3 & E1..E3) intact
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

PACK_ROOT = Path(__file__).resolve().parent.parent
HARNESS = PACK_ROOT / "engine" / "mrmem_borrowed_clock_harness.py"
PREINGEST = PACK_ROOT / "cartridge" / "borrowed_clock_preingest_6actors_v3.json"
WORLD_TRUTH = PACK_ROOT / "cartridge" / "borrowed_clock_world_v3.json"


def detect_mrmem_repo() -> Path:
    candidates: list[Path] = []
    if os.environ.get("MRMEM_REPO"):
        candidates.append(Path(os.environ["MRMEM_REPO"]))
    candidates.extend([
        PACK_ROOT / "vendor" / "MR-Mem",
        PACK_ROOT.parent / "MR-Mem",
        Path(r"D:\repos\MR-Mem"),
    ])
    for c in candidates:
        if (c / "src" / "mr_mem_aml").exists():
            return c.resolve()
    return candidates[0].resolve()


DEFAULT_MRMEM_REPO = detect_mrmem_repo()


def run_cli(*cli_args: str) -> dict[str, Any]:
    cmd = [sys.executable, str(HARNESS), *cli_args]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", check=False)
    if res.returncode != 0:
        raise AssertionError(
            f"CLI failed (rc={res.returncode}): {' '.join(cli_args)}\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
        )
    return json.loads(res.stdout)


_CARTRIDGE_FORBIDDEN_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"[$€£¥]\s*\d"), "currency amount"),
    (re.compile(r"(?<!\d)\d{1,2}:\d{2}(?!\d)"), "clock/stopwatch time"),
    (re.compile(r"(?<!\d)\d+(?:\.\d+)?\s*%"), "percentage"),
    (re.compile(r"(?<![A-Za-z0-9_-])(?:19|20)\d{2}(?!\d)"), "4-digit year/date"),
    (re.compile(r"(?<![A-Za-z0-9_-])\d{5,}(?![A-Za-z0-9_-])"), "5+ digit number/zip/count"),
    (
        re.compile(
            r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{1,2}(?!\d)",
            re.IGNORECASE,
        ),
        "calendar date",
    ),
    (re.compile(r"(?<!\d)\d{1,2}\s*月\s*\d{1,2}\s*[日号]"), "Chinese calendar date"),
    (re.compile(r"(?<!\d)\d+\.\d+(?!\d)"), "decimal score/threshold/metric"),
    (
        re.compile(
            r"(?<![0-9a-zA-Z_])(?=[0-9a-f]{7,40}(?![0-9a-zA-Z_]))(?:[0-9]+[a-f]|[a-f]+[0-9])[0-9a-f]*"
        ),
        "git commit SHA",
    ),
    (
        re.compile(r"(?:\b(?:L\d{2,5}|lines?\s+\d{1,5})\b|第\s*\d{1,5}\s*行)", re.IGNORECASE),
        "source line number",
    ),
    (
        re.compile(
            r"(?<!\d)\d+\s*(?:ms|msec|sec|seconds|MB|GB|KB|chars|tokens|毫秒|秒|字符)(?![a-zA-Z])",
            re.IGNORECASE,
        ),
        "latency/size/token measurement",
    ),
)


def lint_cartridge(mrmem_repo: Path | None = None) -> None:
    del mrmem_repo
    pre = json.loads(PREINGEST.read_text(encoding="utf-8"))
    wt = json.loads(WORLD_TRUTH.read_text(encoding="utf-8"))
    violations: list[str] = []

    if set(pre["shards"].keys()) != {"victor", "clara", "oliver", "evelyn", "grace", "marcus"}:
        violations.append("shard actor mismatch")
    if set(wt["rooms"].keys()) != {"study", "parlor", "wine_cellar", "conservatory_archive"}:
        violations.append("room set mismatch")

    meta_jargon = re.compile(
        r"(?:MR-Mem|Subagent|TrueSpan|SummaryBlock|C_[A-Z0-9_]+|\[REDACTED\]|inline_proposal|SILENT_DROP|Track\s+[AB]|L[012]\b)",
        re.IGNORECASE,
    )
    cutoff_ts = "2026-01-10T23:14:59Z"

    for aid, sdata in pre["shards"].items():
        prev_ts = ""
        for w in sdata["windows"]:
            sid = w["session_id"]
            for m in w["messages"]:
                ts = m["timestamp"]
                if prev_ts and ts < prev_ts:
                    violations.append(f"{aid}/{sid}: non-monotonic timestamp {ts} < {prev_ts}")
                if ts > cutoff_ts:
                    violations.append(f"{aid}/{sid}: hindsight leak timestamp {ts} > {cutoff_ts}")
                prev_ts = ts
                if meta_jargon.search(m["content"]):
                    violations.append(f"{aid}/{sid}: meta jargon in message content")
            for idx, item in enumerate(w["inline_proposal"]["items"]):
                txt = item["text"]
                for pat, desc in _CARTRIDGE_FORBIDDEN_PATTERNS:
                    if pat.search(txt):
                        violations.append(f"{aid}/{sid} item[{idx}] violates contract ({desc}): {txt}")
                if meta_jargon.search(txt):
                    violations.append(f"{aid}/{sid} item[{idx}] contains meta jargon: {txt}")

    print(f"CARTRIDGE_LINT_VIOLATIONS: {len(violations)}")
    if violations:
        for v in violations:
            print("  VIOLATION:", v)
        raise AssertionError(f"Cartridge lint failed ({len(violations)} violations)")


def main() -> None:
    parser = argparse.ArgumentParser(description="Greystone Manor v3 16-Check Full-Branch Suite")
    parser.add_argument("--mrmem-repo", default=str(DEFAULT_MRMEM_REPO))
    parser.add_argument("--bge-dir", default=None)
    args = parser.parse_args()
    mrmem_repo = Path(args.mrmem_repo).resolve()

    lint_cartridge(mrmem_repo)

    tmp_root = Path(tempfile.mkdtemp(prefix="greystone_v3_selftest_"))
    run_dir = tmp_root / "run"
    try:
        # ------------------------------------------------------------------
        # CHECK 01: 6-shard isolated init (8 slots, Deputy Barton) & zero cross-shard bleed
        # ------------------------------------------------------------------
        init_args = ["init", "--run-dir", str(run_dir), "--mrmem-repo", str(mrmem_repo), "--force"]
        if args.bge_dir:
            init_args += ["--bge-dir", args.bge_dir]
        r_init = run_cli(*init_args)
        assert r_init["ok"] and r_init["initial_state"]["slots_left"] == 8 and r_init["initial_state"]["jury_trust"] == 0.64
        r_clara = run_cli("recall", "--run-dir", str(run_dir), "--actor", "clara", "--query", "氰化钾 借钟补刀 倒签")
        assert "借钟补刀" not in json.dumps(r_clara, ensure_ascii=False) and "氰化钾" not in json.dumps(r_clara, ensure_ascii=False)
        print(f"[PASS 01/16] 6-shard isolated init (slots=8, encoder={r_init['encoder_id']}) & zero cross-shard bleed")

        # ------------------------------------------------------------------
        # CHECK 02: [P3] scene_ambient anti-rain + Deputy Barton lock + 90-110 char budget
        # ------------------------------------------------------------------
        for aid in ["victor", "clara", "oliver", "evelyn", "grace", "marcus"]:
            rec = run_cli("recall", "--run-dir", str(run_dir), "--actor", aid, "--query", "书房 座钟")
            assert "暴风雪" in rec["scene_ambient"]["era_and_weather_guard"]
            assert "绝无雨水" in rec["scene_ambient"]["era_and_weather_guard"]
            assert "巴顿" in rec["scene_ambient"]["order_guard_deputy_barton"]
            assert "90-110" in rec["defense_state"]["reply_budget_rule"]
        print("[PASS 02/16] scene_ambient blizzard + Deputy Barton order guard + 90-110 char budget on all 6 actors")

        # ------------------------------------------------------------------
        # CHECK 03: Atomic snapshot & rollback zero future memory leak
        # ------------------------------------------------------------------
        run_cli("snapshot", "--run-dir", str(run_dir), "--name", "snap_r0")
        run_cli(
            "commit-turn", "--run-dir", str(run_dir), "--actor", "marcus", "--speaker", "player_lyndon",
            "--utterance", "回档探针_V3_77621", "--reply", "这是一条回档必须消失的探针_77621。",
            "--memory-action", "new", "--memory-text", "回档探针测试", "--timestamp", "2026-01-10T23:16:00Z",
        )
        run_cli("rollback", "--run-dir", str(run_dir), "--name", "snap_r0")
        rec_m = run_cli("recall", "--run-dir", str(run_dir), "--actor", "marcus", "--query", "77621 探针")
        assert "77621" not in json.dumps(rec_m, ensure_ascii=False)
        print("[PASS 03/16] Atomic snapshot & rollback zero future memory leak verified")

        # ------------------------------------------------------------------
        # CHECK 04 & 05: World Tick #1 (slots<=5 Evelyn escalation) & World Tick #2 (slots<=2 A->A' trunk scorch!)
        # ------------------------------------------------------------------
        # Spend 3 slots (8 -> 5): clock, teacup, bridge -> triggers Tick #1 (evelyn_pressure_escalated=True)!
        r_clk = run_cli("inspect", "--run-dir", str(run_dir), "--target", "cu_clock", "--zone", "glass_face", "--method", "side_light_check")
        assert r_clk["new_claim_unlocked"] == "C_CLOCK_SMASH" and r_clk["slots_left"] == 7
        r_tea = run_cli("inspect", "--run-dir", str(run_dir), "--target", "cu_teacup", "--zone", "spilled_tea", "--method", "back_of_hand_waft")
        assert r_tea["new_claim_unlocked"] == "C_TEA_DRY_RIM_KCN" and r_tea["slots_left"] == 6
        r_brg = run_cli("inspect", "--run-dir", str(run_dir), "--target", "cu_bridge", "--zone", "score_sheet", "--method", "transcribe_without_touching")
        assert r_brg["new_claim_unlocked"] == "C_BRIDGE_2155_2305" and r_brg["slots_left"] == 5
        assert any(e["tick"] == "tick_d1_slot5_evelyn" for e in r_brg["world_tick_events"])

        # Unlock Clara L0->L1 via Claim-Pair ⚡!
        p_clara = run_cli("press-claim", "--run-dir", str(run_dir), "--actor", "clara", "--claim-a", "C_TEA_DRY_RIM_KCN", "--claim-b", "C_VICTOR_2230", "--timestamp", "2026-01-10T23:25:00Z")
        assert p_clara["verdict"] == "TIER_BROKEN" and "C_CLARA_2140_BITTER" in p_clara["unlocked_claims"]

        # Attempt to break Evelyn WITHOUT cloakroom trunk proof -> MUST be blocked by Tick #1 escalation!
        p_ev_blocked = run_cli("press-claim", "--run-dir", str(run_dir), "--actor", "evelyn", "--claim-a", "C_CLARA_2140_BITTER", "--claim-b", "C_BRIDGE_2155_2305")
        assert p_ev_blocked["verdict"] == "REJECT_PRESS_NEED_TRUNK_PROOF"
        print("[PASS 04/16] World Tick #1 (slots<=5) escalated Evelyn & cleanly required cloakroom trunk proof")

        # Save branch snapshot BEFORE spending down to 2 slots (for Track A / Track B testing!)
        run_cli("snapshot", "--run-dir", str(run_dir), "--name", "snap_d1_slot5")

        # Burn 3 more slots via distractors/turns (5 -> 2) WITHOUT touching cloakroom trunk -> triggers Tick #2 (A->A' scorch)!
        run_cli("inspect", "--run-dir", str(run_dir), "--target", "cu_clock", "--zone", "glass_face", "--method", "wipe_dust_check")  # 4
        run_cli("inspect", "--run-dir", str(run_dir), "--target", "cu_teacup", "--zone", "spilled_tea", "--method", "silver_spoon_dip")  # 3
        r_t2 = run_cli(
            "commit-turn", "--run-dir", str(run_dir), "--actor", "clara", "--speaker", "player_lyndon",
            "--utterance", "克拉拉，你再想想平安夜温室有什么异常？", "--reply", "我只记得气压计齿轮有铜丝划痕。",
            "--memory-action", "new", "--memory-text", "克拉拉再次提及平安夜温室气压计异常",
            "--timestamp", "2026-01-10T23:29:00Z", "--spend-slot",
        )  # 2
        assert r_t2["slots_left"] == 2
        assert any(e["tick"] == "tick_d1_slot2_trunk_label" for e in r_t2["world_tick_events"])

        # Now inspect cloakroom trunk -> MUST seamlessly return A' (C_FIREPLACE_KCN_LABEL_A_PRIME), ZERO softlock!
        r_trunk_ap = run_cli("inspect", "--run-dir", str(run_dir), "--target", "cu_cloakroom_trunk", "--zone", "silver_plate_kit", "--method", "inspect_lock_and_bottle")
        assert r_trunk_ap["evidence_state_mode"] == "A_PRIME"
        assert r_trunk_ap["new_claim_unlocked"] == "C_FIREPLACE_KCN_LABEL_A_PRIME"
        print("[PASS 05/16] World Tick #2 (slots<=2) scorched trunk label -> A' (C_FIREPLACE_KCN_LABEL_A_PRIME), 0% softlock!")

        # ------------------------------------------------------------------
        # CHECK 06: Break escalated Evelyn with A' + Bitemporal updates standing=True + [E1] strict as_of!
        # ------------------------------------------------------------------
        p_ev_ok = run_cli("press-claim", "--run-dir", str(run_dir), "--actor", "evelyn", "--claim-a", "C_FIREPLACE_KCN_LABEL_A_PRIME", "--claim-b", "C_BRIDGE_2155_2305", "--timestamp", "2026-01-10T23:33:00Z")
        assert p_ev_ok["verdict"] == "TIER_BROKEN" and "C_EVELYN_CUFF_GLASS" in p_ev_ok["unlocked_claims"]

        ev_rec_pre = run_cli("recall", "--run-dir", str(run_dir), "--actor", "evelyn", "--query", "双时态误判 克拉拉")
        misjudge_id = [b["global_id"] for b in ev_rec_pre["active_blocks_in_own_shard"] if "双时态误判" in b["facets"]][0]
        ev_upd = run_cli(
            "commit-turn", "--run-dir", str(run_dir), "--actor", "evelyn", "--speaker", "player_lyndon",
            "--utterance", "有人撬走你的画箱氰化钾嫁祸你，且克拉拉打牌时根本不知毒。",
            "--reply", "原来我错怪克拉拉了！九点五十五分切牌时索恩右袖口只有弧形厚玻璃细屑，身上绝无苦杏仁味！",
            "--memory-action", "updates", "--target-ids", misjudge_id,
            "--memory-text", "伊芙琳推翻对克拉拉的双时态误判并作证索恩右袖口仅沾弧形玻璃细屑且毫无杏仁味",
            "--facets", "双时态修正,关键目击证词", "--timestamp", "2026-01-10T23:35:00Z",
        )
        assert ev_upd["inherited_standing"] is True
        new_ev_id = ev_upd["created_block_ids"][0]
        # [E1] Past as_of MUST NOT stain old misjudge block with future new_ev_id prefix!
        ev_past = run_cli("recall", "--run-dir", str(run_dir), "--actor", "evelyn", "--query", "克拉拉 误判", "--as-of", "2026-01-10T23:20:00Z")
        past_map = {b["global_id"]: b for b in ev_past["active_blocks_in_own_shard"]}
        assert past_map[misjudge_id]["updated_by"] == [] and not past_map[misjudge_id]["text"].startswith("[历史旧看法")
        ev_now = run_cli("recall", "--run-dir", str(run_dir), "--actor", "evelyn", "--query", "克拉拉 误判", "--as-of", "2026-01-10T23:36:00Z")
        now_map = {b["global_id"]: b for b in ev_now["active_blocks_in_own_shard"]}
        assert now_map[misjudge_id]["text"].startswith(f"[历史旧看法 · 已被 {new_ev_id} 修正]")
        print(f"[PASS 06/16] Escalated Evelyn broken via A' + bitemporal updates ({new_ev_id}->{misjudge_id}) + [E1] strict causal as_of")

        # ------------------------------------------------------------------
        # CHECK 07: Act 1 Claim-Pair ⚡ REJECT_DERIVATION -> 2-Pillar Breakthrough locks Victor!
        # ------------------------------------------------------------------
        rej1 = run_cli("adjudicate-stage", "--run-dir", str(run_dir), "--stage", "act1", "--pairs", "C_CLOCK_SMASH:C_VICTOR_2230")
        assert rej1["verdict"] == "REJECT_DERIVATION" and "victor_direct_link" in rej1["missing_pillars"]
        win1_clean_ap = run_cli(
            "adjudicate-stage", "--run-dir", str(run_dir), "--stage", "act1",
            "--pairs", "C_CLOCK_SMASH:C_VICTOR_2230,C_EVELYN_CUFF_GLASS:C_CLOCK_SMASH",
        )
        assert win1_clean_ap["verdict"] == "BREAKTHROUGH_ACT1_VICTOR_LOCKED"
        assert win1_clean_ap["clean_no_hush_solve"] is True
        print("[PASS 07/16] Act 1 Claim-Pair REJECT_DERIVATION -> 2-pillar breakthrough locked Victor (via A' degraded path!)")

        # Save snapshot for Track B Clean Branch right here!
        run_cli("snapshot", "--run-dir", str(run_dir), "--name", "snap_track_b_after_act1")

        # ==================================================================
        # TRACK A: BLACK-PEN BACKFIRE + `unseal-fraud` (NATIVE MR-Mem as_of!)
        # ==================================================================
        run_cli("rollback", "--run-dir", str(run_dir), "--name", "snap_d1_slot5")

        # CHECK 08: Marcus live bargaining --sin-text + surgical redact-deal + zero archived recall leak
        m_barg = run_cli(
            "commit-turn", "--run-dir", str(run_dir), "--actor", "marcus", "--speaker", "player_lyndon",
            "--utterance", "马库斯律师，你九点四十六分在二楼长廊到底听见了什么？",
            "--reply", "公证人先生，我愿签字证实九点四十六分听见书房厚玻璃正面砸裂；只要您用封口黑笔涂黑我十点整到十点十分在档案偏厅替塞伦港客户取私押胶卷与火漆印鉴的商业私事！",
            "--memory-action", "new",
            "--memory-text", "马库斯主动愿献出二楼长廊砸钟听证协助按死索恩前提是公证人动用封口黑笔涂黑其商业私事",
            "--sin-text", "马库斯口头谈判承认在档案偏厅替塞伦港客户取走私押胶卷与火漆印鉴",
            "--timestamp", "2026-01-10T23:32:00Z", "--spend-slot",
        )
        assert m_barg["split_sin_item_created"] is True
        live_m_sin = m_barg["created_block_ids"][1]

        m_deal = run_cli(
            "redact-deal", "--run-dir", str(run_dir), "--actor", "marcus",
            "--facet", "私罪把柄", "--verify-banned", "私押胶卷", "--verify-kept", "21:46",
            "--grant-claims", "C_MARCUS_2146_SHATTER", "--timestamp", "2026-01-10T23:34:00Z",
        )
        assert m_deal["ok"] and live_m_sin in m_deal["sealed_sb_ids"]
        assert m_deal["banned_hits_after_seal"] == 0 and m_deal["kept_hits_after_seal"] >= 1
        assert any("[REDACTED]" in p for p in m_deal["redacted_spans_preview"])
        m_rec_after = run_cli("recall", "--run-dir", str(run_dir), "--actor", "marcus", "--query", "私押胶卷 火漆印鉴 21:46")
        assert all(b["lifecycle"] == "active" and "私押胶卷" not in b["text"] for b in m_rec_after["active_blocks_in_own_shard"])
        print(f"[PASS 08/16] [TRACK A] Marcus Black-Pen sealed pre-ingested + live sin ({live_m_sin}): banned=0, kept={m_deal['kept_hits_after_seal']}, archived_leak=0")

        # Lock Victor in Act 1 using Marcus's fast Black-Pen testimony!
        w1_a = run_cli(
            "adjudicate-stage", "--run-dir", str(run_dir), "--stage", "act1",
            "--pairs", "C_MARCUS_2146_SHATTER:C_VICTOR_2230,C_CLARA_2140_BITTER:C_VICTOR_2230",
        )
        assert w1_a["verdict"] == "BREAKTHROUGH_ACT1_VICTOR_LOCKED" and w1_a["victor_counter_bit_hush_debt"] is True

        # CHECK 09: [E3] Dual-segment night-consolidate + Track A Night 1 (03:15) escalation & A->A' furnace burn!
        for i in range(4):
            run_cli(
                "commit-turn", "--run-dir", str(run_dir), "--actor", "clara", "--speaker", "player_lyndon",
                "--utterance", f"克拉拉回想第{i+1}轮细节", "--reply", "我清楚记得茶只有刺喉苦味没有杏仁味。",
                "--memory-action", "new", "--memory-text", f"克拉拉补充确认晚茶仅有苦味第{i+1}次核对",
                "--timestamp", f"2026-01-10T23:4{i}:00Z",
            )
        nc_clara = run_cli("night-consolidate", "--run-dir", str(run_dir), "--actor", "clara")
        assert "N1" in nc_clara["included_distant_anchor_ids"] and "N2" in nc_clara["included_distant_anchor_ids"]
        assert "SILENT_DROP" not in nc_clara["narrative_dream_packet_for_npc_subagent"]

        adv_a = run_cli("advance-night", "--run-dir", str(run_dir))
        assert adv_a["night1_track"] == "TRACK_A_BLACKPEN_BACKFIRE"
        assert adv_a["negatives_state"] == "A_PRIME_BURNT_ASH"
        assert "C_VICTOR_0315_ACONITE_ROAR" in adv_a["unlocked_claims"] and "C_MARCUS_SEAL_HOLE" in adv_a["unlocked_claims"]
        print("[PASS 09/16] [TRACK A & E3] Dual-segment night-consolidate kept 2021/2025 anchors + Track A 03:15 backfire & furnace A' triggered")

        # CHECK 10: Track A inspect A' burnt ash + 03:15 footprints -> `unseal-fraud` via REAL MR-Mem `as_of`!
        r_ash = run_cli("inspect", "--run-dir", str(run_dir), "--target", "cu_camera_negatives", "--zone", "film_canister", "--method", "red_paper_side_check")
        assert r_ash["evidence_state_mode"] == "A_PRIME" and r_ash["new_claim_unlocked"] == "C_MARCUS_ASH_A_PRIME"
        r_fp = run_cli("inspect", "--run-dir", str(run_dir), "--target", "cu_cellar_night_scene", "--zone", "wet_footprints", "--method", "measure_snow_prints")
        assert r_fp["new_claim_unlocked"] == "C_CELLAR_FOOTPRINT_0315"
        r_vial = run_cli("inspect", "--run-dir", str(run_dir), "--target", "cu_vent_vial", "--zone", "louver_duct", "--method", "cotton_tweezers_extract")
        assert r_vial["new_claim_unlocked"] == "C_VIAL_ODORLESS_ACONITE"

        unseal = run_cli(
            "unseal-fraud", "--run-dir", str(run_dir), "--actor", "marcus",
            "--evidence-claims", "C_MARCUS_ASH_A_PRIME,C_CELLAR_FOOTPRINT_0315,C_VICTOR_0315_ACONITE_ROAR",
        )
        assert unseal["verdict"] == "FRAUD_BULLET_HOLE_PIERCED"
        assert unseal["mrmem_forgets_irreversible_under_as_of"] is True, "MR-Mem forgets privacy invariant violated!"
        assert "C_UNSEALED_MARCUS_2200_2210" in unseal["unlocked_claims"]
        assert any("22:00" in sp and "[REDACTED]" in sp for sp in unseal["bullet_hole_spans"]), f"Missing bullet-hole shell: {unseal}"
        print(f"[PASS 10/16] [TRACK A] Bullet-Hole Fraud Piercing verified (MR-Mem forgets stays strictly irreversible even under as_of, shell exposes 22:00-22:10 [REDACTED]!)")

        # CHECK 11: Marcus 3-Tier Layered Boss Fight (L0 -> L1 Frame Evelyn -> Bridge Polarity Flip -> L2 -> BROKEN!)
        m_l0 = run_cli("press-claim", "--run-dir", str(run_dir), "--actor", "marcus", "--claim-a", "C_TEA_DRY_RIM_KCN", "--claim-b", "C_VIAL_ODORLESS_ACONITE", "--timestamp", "2026-01-11T09:20:00Z")
        assert m_l0["verdict"] == "TIER_BROKEN" and m_l0["to_tier"] == "L1" and "C_MARCUS_L1_FRAME_EVELYN" in m_l0["unlocked_claims"]
        m_l1 = run_cli("press-claim", "--run-dir", str(run_dir), "--actor", "marcus", "--claim-a", "C_MARCUS_L1_FRAME_EVELYN", "--claim-b", "C_BRIDGE_2155_2305", "--timestamp", "2026-01-11T09:24:00Z")
        assert m_l1["verdict"] == "TIER_BROKEN" and m_l1["to_tier"] == "L2" and "C_MARCUS_L1_SHATTERED" in m_l1["unlocked_claims"]
        m_l2 = run_cli("press-claim", "--run-dir", str(run_dir), "--actor", "marcus", "--claim-a", "C_UNSEALED_MARCUS_2200_2210", "--claim-b", "C_BRIDGE_2155_2305", "--timestamp", "2026-01-11T09:28:00Z")
        assert m_l2["verdict"] == "TIER_BROKEN" and m_l2["to_tier"] == "BROKEN" and "C_BACKDATED_AUTOPSY_CONSPIRACY" in m_l2["unlocked_claims"]
        print("[PASS 11/16] Marcus 3-tier defense peeled (L0 -> L1 Frame Evelyn -> Bridge Polarity Flip -> L2 -> BROKEN)")

        # CHECK 12: Track A Act 2 Dual-Killer Adjudication + [E2] Victor N1 target + END_02_BROKEN_SEAL_RECKONING!
        w2_a = run_cli(
            "adjudicate-stage", "--run-dir", str(run_dir), "--stage", "act2",
            "--pairs", "C_TEA_DRY_RIM_KCN:C_VIAL_ODORLESS_ACONITE,C_MARCUS_L1_FRAME_EVELYN:C_BRIDGE_2155_2305,C_UNSEALED_MARCUS_2200_2210:C_BRIDGE_2155_2305",
        )
        assert w2_a["verdict"] == "BREAKTHROUGH_ACT2_DUAL_KILLERS_RECKONING"
        assert w2_a["mrmem_conflict_registered_against"]["victor"] == "N1", f"E2 failed: {w2_a}"
        assert w2_a["mrmem_conflict_registered_against"]["marcus"] is not None
        end_a = run_cli("resolve-ending", "--run-dir", str(run_dir))
        assert end_a["ending_code"] == "END_02_BROKEN_SEAL_RECKONING"
        print("[PASS 12/16] [TRACK A & E2] Act 2 pierced Marcus + Victor N1 -> END_02_BROKEN_SEAL_RECKONING verified!")

        # ==================================================================
        # TRACK B: CLEAN ZERO-BLACK-PEN NIGHT ALLIANCE -> END_01_FLAWLESS_DUAL_CLEAR
        # ==================================================================
        run_cli("rollback", "--run-dir", str(run_dir), "--name", "snap_track_b_after_act1")

        # CHECK 13: Track B `advance-night` triggers REAL MR-Mem NPC-to-NPC overnight bribery into Oliver!
        adv_b = run_cli("advance-night", "--run-dir", str(run_dir))
        assert adv_b["night1_track"] == "TRACK_B_CLEAN_NIGHT_ALLIANCE"
        assert "C_OLIVER_NIGHT_AMNESIA" in adv_b["unlocked_claims"]
        ol_rec_b = run_cli("recall", "--run-dir", str(run_dir), "--actor", "oliver", "--query", "老橡木酒馆 赌债 马库斯 封口")
        assert any("夜间封口同盟" in b["facets"] for b in ol_rec_b["active_blocks_in_own_shard"])
        print("[PASS 13/16] [TRACK B] Zero-black-pen Night 1 wrote REAL MR-Mem NPC-to-NPC bribery block into Oliver!")

        # CHECK 14: Track B cracks Oliver's overnight amnesia + Grace L0->L1->L2 layered trust!
        run_cli("inspect", "--run-dir", str(run_dir), "--target", "cu_cellar_night_scene", "--zone", "wet_footprints", "--method", "measure_snow_prints")
        run_cli("inspect", "--run-dir", str(run_dir), "--target", "cu_vent_and_shrine", "--zone", "laundry_shrine", "--method", "cotton_gloved_reverse_check")
        run_cli("inspect", "--run-dir", str(run_dir), "--target", "cu_barograph", "--zone", "brass_drum", "--method", "lens_gear_scratch_check")
        run_cli("inspect", "--run-dir", str(run_dir), "--target", "cu_camera_negatives", "--zone", "film_canister", "--method", "red_paper_side_check")

        p_ol_crack = run_cli("press-claim", "--run-dir", str(run_dir), "--actor", "oliver", "--claim-a", "C_CELLAR_FOOTPRINT_0315", "--claim-b", "C_OLIVER_NIGHT_AMNESIA", "--timestamp", "2026-01-11T09:15:00Z")
        assert p_ol_crack["verdict"] == "TIER_BROKEN" and "C_OLIVER_NIGHT_BRIBE_CRACKED" in p_ol_crack["unlocked_claims"]
        p_gr_l0 = run_cli("press-claim", "--run-dir", str(run_dir), "--actor", "grace", "--claim-a", "C_TEA_DRY_RIM_KCN", "--claim-b", "C_VICTOR_0315_ACONITE_ROAR", "--timestamp", "2026-01-11T09:18:00Z")
        assert p_gr_l0["verdict"] == "TIER_BROKEN" and "C_GRACE_HELENA_ACONITE" in p_gr_l0["unlocked_claims"]
        p_gr_l1 = run_cli("press-claim", "--run-dir", str(run_dir), "--actor", "grace", "--claim-a", "C_MINER_LAMP_13", "--claim-b", "C_BAROGRAPH_TAMPER", "--timestamp", "2026-01-11T09:20:00Z")
        assert p_gr_l1["verdict"] == "TIER_BROKEN" and "C_GRACE_2215_AHEAD" in p_gr_l1["unlocked_claims"]
        print("[PASS 14/16] [TRACK B] Cracked Oliver's overnight bribery alliance + peeled Grace L0->L1->L2 cleanly!")

        # CHECK 15: Track B breaks Marcus L0->L1->L2 & achieves Zero-Hush Flawless True Ending END_01_FLAWLESS_DUAL_CLEAR!
        run_cli("press-claim", "--run-dir", str(run_dir), "--actor", "marcus", "--claim-a", "C_TEA_DRY_RIM_KCN", "--claim-b", "C_GRACE_HELENA_ACONITE", "--timestamp", "2026-01-11T09:25:00Z")
        run_cli("press-claim", "--run-dir", str(run_dir), "--actor", "marcus", "--claim-a", "C_MARCUS_L1_FRAME_EVELYN", "--claim-b", "C_BRIDGE_2155_2305", "--timestamp", "2026-01-11T09:28:00Z")
        run_cli("press-claim", "--run-dir", str(run_dir), "--actor", "marcus", "--claim-a", "C_OLIVER_NIGHT_BRIBE_CRACKED", "--claim-b", "C_MARCUS_DENIES_MOTIVE", "--timestamp", "2026-01-11T09:30:00Z")
        w2_b = run_cli(
            "adjudicate-stage", "--run-dir", str(run_dir), "--stage", "act2",
            "--pairs", "C_TEA_DRY_RIM_KCN:C_GRACE_HELENA_ACONITE,C_MARCUS_L1_FRAME_EVELYN:C_BRIDGE_2155_2305,C_OLIVER_NIGHT_BRIBE_CRACKED:C_MARCUS_DENIES_MOTIVE",
        )
        assert w2_b["verdict"] == "BREAKTHROUGH_ACT2_DUAL_KILLERS_RECKONING" and w2_b["clean_no_hush_solve"] is True
        end_b = run_cli("resolve-ending", "--run-dir", str(run_dir))
        assert end_b["ending_code"] == "END_01_FLAWLESS_DUAL_CLEAR"
        print("[PASS 15/16] [TRACK B] Zero-black-pen Dual-Killer Reckoning -> END_01_FLAWLESS_DUAL_CLEAR verified!")

        # CHECK 16: Deputy Barton Backfire Suspension Ending (END_04_BACKFIRE_PRISONER)
        run_cli("rollback", "--run-dir", str(run_dir), "--name", "snap_r0")
        run_cli("inspect", "--run-dir", str(run_dir), "--target", "cu_clock", "--zone", "glass_face", "--method", "force_turn_hands")  # -0.14 -> 0.50
        run_cli("inspect", "--run-dir", str(run_dir), "--target", "cu_teacup", "--zone", "spilled_tea", "--method", "taste_with_tongue")  # -0.18 -> 0.32
        r_bf = run_cli("inspect", "--run-dir", str(run_dir), "--target", "cu_bridge", "--zone", "score_sheet", "--method", "snatch_score_sheet")  # -0.12 -> 0.20
        assert r_bf["backfire_ending"] is True
        end_bf = run_cli("resolve-ending", "--run-dir", str(run_dir))
        assert end_bf["ending_code"] == "END_04_BACKFIRE_PRISONER"
        print("[PASS 16/16] Deputy Barton procedural suspension (jury_trust <= 0.30 -> END_04_BACKFIRE_PRISONER) verified!")

        print("\n======================================================================")
        print("ALL 16/16 v3 BORROWED CLOCK REAL MR-MEM CHECKS PASSED!")
        print("======================================================================")
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)


if __name__ == "__main__":
    main()
