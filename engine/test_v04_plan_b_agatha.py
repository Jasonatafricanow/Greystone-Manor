#!/usr/bin/env python3
"""
Greystone Manor v4 Plan B (Agatha Christie 3-Layer Fall-Guy Mystery) End-to-End Regression Suite.
Runs 100% real in-process MR-Mem + Mind-Runtime + LiveMRMemGameEngine (zero mocks, zero paid API).

Covers:
  1. Cartridge contract lint (0 violations) & 3-Act Pure-Forensic Solvability Kernel across all A/A' combinations.
  2. Day-1 Anti-Speedrun enforcement (DISPENSARY_SEALED_DAY1, NIGHT_PRINTS_NOT_YET, 2-click Study Act 1 blocked -> witness required).
  3. Day-2 Crossroads Fall-Guy Trap (C_VICTOR_FALLGUY_CONFESSION, END_03A_FALSE_CLOSURE_FALLGUY + atomic rollback).
  4. Shattering Victor's Fall-Guy misbelief via real MR-Mem `updates` + Mind-Runtime longitudinal reappraisal (`as_of` leakproof).
  5. Track A Marcus Black-Pen notary shield enforcement (`REJECT_MARCUS_NOTARY_SHIELD` -> `unseal-fraud` -> Act 2 arrest).
  6. Act 2 non-terminal completion (`BREAKTHROUGH_ACT2_MARCUS_DETAINED`, `C_MARCUS_2208_STILL_ALIVE`), Day-2 Act-3 gate, and Half-Truth ending (`END_02_HALF_TRUTH_EXECUTIONER_WALKS`).
  7. Act 3 Day-3+ deep forensic re-examination (`deep_clasp_crystal_check`, `audit_hidden_catch`), witness convergence (Oliver 22:15 + Evelyn catch), epistemic relay, and Grace exposure (`BREAKTHROUGH_ACT3_GRACE_EXPOSED`).
  8. Poirot Final Verdict BOTH branches via atomic rollback: `law` -> `END_01A_ABSOLUTE_LAW_CLEAR` AND `mercy_blackpen` -> real irreversible MR-Mem `forgets ([REDACTED])` -> `END_01B_BLIZZARD_MERCY_SEAL` + bilingual EN check.
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

PACK_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PACK_ROOT / "engine"))
sys.path.insert(0, str(PACK_ROOT / "v5_webapp"))

from action_arbiter import verify_solvability_kernel
from mrmem_borrowed_clock_harness import DEFAULT_MRMEM_REPO
from server import DEFAULT_MR_REPO, LiveMRMemGameEngine


def _make_engine(tmp_root: Path, name: str) -> LiveMRMemGameEngine:
    run_dir = tmp_root / name
    eng = LiveMRMemGameEngine(
        run_dir=run_dir,
        mrmem_repo=DEFAULT_MRMEM_REPO,
        bge_dir=None,
        mr_repo=DEFAULT_MR_REPO,
    )
    eng.reset_game()
    return eng


def check_01_cartridge_lint_and_3act_solvability_kernel() -> None:
    from self_test_v3_all_branches import lint_cartridge

    lint_cartridge(DEFAULT_MRMEM_REPO)
    wt = json.loads((PACK_ROOT / "cartridge" / "borrowed_clock_world_v3.json").read_text(encoding="utf-8"))

    for trunk_st in ("A_INTACT", "A_PRIME_SCORCHED"):
        for neg_st in ("A_INTACT", "A_PRIME_BURNT_ASH"):
            ws_probe = {
                "cloakroom_trunk_state": trunk_st,
                "negatives_state": neg_st,
                "notebook_claims": ["C_VICTOR_2230"],
            }
            ok_k, missing_k = verify_solvability_kernel(wt, ws_probe)
            assert ok_k is True and not missing_k, f"Unsolvable kernel at ({trunk_st}, {neg_st}): {missing_k}"

    print("[PASS] V04-CHECK 01: Cartridge contract lint (0 violations) & 3-Act Pure-Forensic Solvability Kernel holds for all 4 A/A' world corners")


def check_02_day1_anti_speedrun_and_witness_act1(tmp_root: Path) -> None:
    eng = _make_engine(tmp_root, "v04_c02_day1_gate")
    try:
        # Dispensary vent and cellar night prints must be sealed on Day 1
        vial_d1 = eng.inspect("cu_vent_vial", "louver_duct", "cotton_tweezers_extract")
        assert not vial_d1["ok"] and vial_d1.get("code") == "DISPENSARY_SEALED_DAY1"

        eng.move_player("wine_cellar")
        prints_d1 = eng.inspect("cu_cellar_night_scene", "wet_footprints", "measure_snow_prints")
        assert not prints_d1["ok"] and prints_d1.get("code") == "NIGHT_PRINTS_NOT_YET"

        # Old 2-click Study speedrun MUST fail Act 1 on Day 1!
        eng.move_player("study")
        assert eng.inspect("cu_clock", "glass_face", "side_light_check")["ok"]
        assert eng.inspect("cu_teacup", "spilled_tea", "back_of_hand_waft")["ok"]
        speedrun = eng.adjudicate_stage(
            "act1",
            [["C_CLOCK_SMASH", "C_VICTOR_2230"], ["C_TEA_DRY_RIM_KCN", "C_VICTOR_2230"]],
            accused="victor",
        )
        assert speedrun["ok"] and speedrun["verdict"] == "REJECT_DERIVATION"
        assert "victor_direct_link" in speedrun["missing_pillars"]

        # Interview Oliver for a witness link (C_OLIVER_HAMMER) -> Act 1 succeeds!
        eng.move_player("wine_cellar")
        t_ol = eng.talk("oliver", "今晚书房的热晚茶是谁来厨房端走的？")
        assert t_ol["ok"] and "C_OLIVER_HAMMER" in eng.ws["notebook_claims"]

        act1 = eng.adjudicate_stage(
            "act1",
            [["C_CLOCK_SMASH", "C_VICTOR_2230"], ["C_OLIVER_HAMMER", "C_CLOCK_SMASH"]],
            accused="victor",
        )
        assert act1["ok"] and act1["verdict"] == "BREAKTHROUGH_ACT1_VICTOR_LOCKED"
        print("[PASS] V04-CHECK 02: Day-1 anti-speedrun enforced (DISPENSARY_SEALED_DAY1, 2-click Study rejected, witness-backed Act 1 succeeds)")
    finally:
        eng.pool.close()


def check_03_04_fallguy_trap_and_longitudinal_reappraisal(tmp_root: Path) -> None:
    eng = _make_engine(tmp_root, "v04_c03_04_fallguy")
    try:
        # Complete Act 1 cleanly on Day 1
        eng.inspect("cu_clock", "glass_face", "side_light_check")
        eng.inspect("cu_teacup", "spilled_tea", "back_of_hand_waft")
        eng.move_player("parlor")
        eng.inspect("cu_bridge", "score_sheet", "transcribe_without_touching")
        eng.inspect("cu_cloakroom_trunk", "silver_plate_kit", "inspect_lock_and_bottle")
        eng.move_player("wine_cellar")
        eng.talk("oliver", "今晚书房热茶是谁端走的？")
        a1 = eng.adjudicate_stage(
            "act1",
            [["C_CLOCK_SMASH", "C_VICTOR_2230"], ["C_OLIVER_HAMMER", "C_CLOCK_SMASH"]],
            accused="victor",
        )
        assert a1["verdict"] == "BREAKTHROUGH_ACT1_VICTOR_LOCKED"

        # Advance Day 1 -> Day 2: Victor signs Fall-Guy Confession (NOT auto-spoiling C_VICTOR_0315_ACONITE_ROAR!)
        d2 = eng.advance_night()
        assert d2["ok"] and d2["day"] == 2
        assert eng.ws["victor_fallguy_active"] is True
        assert eng.ws["victor_fallguy_broken"] is False
        assert "C_VICTOR_FALLGUY_CONFESSION" in eng.ws["notebook_claims"]
        assert "C_VICTOR_0315_ACONITE_ROAR" not in eng.ws["notebook_claims"]

        # Snapshot before testing Day-2 False Closure Trap
        eng.snapshot("pre_day2_trap")
        trap = eng.close_surface_case(lang="en")
        assert trap["ok"] and trap["ending_code"] == "END_03A_FALSE_CLOSURE_FALLGUY"
        assert eng.ws["case_concluded"] is True
        assert "TOXICOLOGY ANOMALY" in trap["state"]["ending_detail"]["summary"]
        print("[PASS] V04-CHECK 03: Day-2 Fall-Guy Trap triggers END_03A_FALSE_CLOSURE_FALLGUY with 7-day forensic telegram")

        # Roll back and shatter Victor's Fall-Guy misbelief!
        rb = eng.rollback("pre_day2_trap")
        assert rb["ok"] and eng.ws["case_concluded"] is False and eng.ws["ending_code"] is None

        # Verify Dispensary Vent is now unsealed on Day 2
        eng.move_player("study")
        vial = eng.inspect("cu_vent_vial", "louver_duct", "cotton_tweezers_extract")
        assert vial["ok"] and "C_VIAL_ODORLESS_ACONITE" in eng.ws["notebook_claims"]

        # Historical as_of BEFORE press_claim: Victor's occ-evelyn-kcn-suspicion is still negative
        hist_before = eng.get_xray(as_of="2026-01-10T23:15:00Z")["mr_monitor"]["actors"]["victor"]["longitudinal"]["trajectories"]
        v_tr_hist = next(t for t in hist_before if t["occurrence_id"] == "occ-evelyn-kcn-suspicion")
        assert v_tr_hist["effective_valence"] == "negative" and v_tr_hist["has_reappraisal"] is False

        # Press Victor with Evelyn's parlor bridge alibi vs his fall-guy confession -> breaks fall-guy!
        pr = eng.press_claim("victor", "C_BRIDGE_2155_2305", "C_VICTOR_FALLGUY_CONFESSION")
        assert pr["ok"] and pr["verdict"] == "TIER_BROKEN"
        assert eng.ws["victor_fallguy_broken"] is True
        assert "C_VICTOR_0315_ACONITE_ROAR" in eng.ws["notebook_claims"]

        # Verify real MR-Mem `updates` edge on Victor's shard + Mind-Runtime longitudinal reappraisal (with strict as_of!)
        xr_live = eng.get_xray()
        assert xr_live["shards"]["victor"]["updates_edges"], "Expected real MR-Mem updates edge shattering Victor's fall-guy misbelief"
        live_trajs = xr_live["mr_monitor"]["actors"]["victor"]["longitudinal"]["trajectories"]
        v_tr_live = next(t for t in live_trajs if t["occurrence_id"] == "occ-evelyn-kcn-suspicion")
        assert v_tr_live["has_reappraisal"] is True and v_tr_live["effective_valence"] == "positive"

        # Historical slice after reappraisal MUST still show negative (0 future leak!)
        xr_hist_after = eng.get_xray(as_of="2026-01-10T23:15:00Z")
        v_tr_past = next(
            t for t in xr_hist_after["mr_monitor"]["actors"]["victor"]["longitudinal"]["trajectories"]
            if t["occurrence_id"] == "occ-evelyn-kcn-suspicion"
        )
        assert v_tr_past["has_reappraisal"] is False and v_tr_past["effective_valence"] == "negative"
        print("[PASS] V04-CHECK 04: Breaking Victor's fall-guy plea writes real MR-Mem updates + Mind-Runtime longitudinal reappraisal (0 as_of leak)")
    finally:
        eng.pool.close()


def check_05_track_a_marcus_notary_shield_and_unseal(tmp_root: Path) -> None:
    eng = _make_engine(tmp_root, "v04_c05_trackA_shield")
    try:
        # Day 1: Inspect study + bridge, unlock & stamp Marcus Black-Pen deal (Track A!)
        eng.inspect("cu_clock", "glass_face", "side_light_check")
        eng.inspect("cu_teacup", "spilled_tea", "back_of_hand_waft")
        eng.move_player("parlor")
        eng.inspect("cu_bridge", "score_sheet", "transcribe_without_touching")
        t_m = eng.talk("marcus", "二楼书房座钟被砸裂、冷茶还有苦杏仁，你刚才在楼上听见了什么？")
        assert t_m["ok"] and "marcus" in eng.ws["redaction_offers_unlocked"]
        deal = eng.redact_deal("marcus", spend_slot=True)
        assert deal["ok"] and "C_MARCUS_2146_SHATTER" in eng.ws["notebook_claims"]

        # Detain Victor on Day 1 using Oliver's hammer testimony
        eng.move_player("wine_cellar")
        eng.talk("oliver", "今晚书房的热茶是谁端走的？")
        a1 = eng.adjudicate_stage(
            "act1",
            [["C_CLOCK_SMASH", "C_VICTOR_2230"], ["C_OLIVER_HAMMER", "C_CLOCK_SMASH"]],
            accused="victor",
        )
        assert a1["verdict"] == "BREAKTHROUGH_ACT1_VICTOR_LOCKED"

        # Advance to Day 2 (Track A!)
        d2 = eng.advance_night()
        assert d2["ok"] and d2["night1_track"] == "TRACK_A_BLACKPEN_BACKFIRE"
        eng.move_player("study")
        assert eng.inspect("cu_vent_vial", "louver_duct", "cotton_tweezers_extract")["ok"]
        eng.move_player("wine_cellar")
        assert eng.inspect("cu_cellar_night_scene", "wet_footprints", "measure_snow_prints")["ok"]
        eng.move_player("conservatory_archive")
        assert eng.inspect("cu_camera_negatives", "film_canister", "red_paper_side_check")["ok"]

        # Attempt Act 2 arrest of Marcus BEFORE unsealing fraud -> BLOCKED by REJECT_MARCUS_NOTARY_SHIELD!
        act2_pairs = [
            ["C_TEA_DRY_RIM_KCN", "C_VIAL_ODORLESS_ACONITE"],
            ["C_BRIDGE_2155_2305", "C_TEA_DRY_RIM_KCN"],
            ["C_MARCUS_DENIES_MOTIVE", "C_MARCUS_ASH_A_PRIME"],
        ]
        blocked = eng.adjudicate_stage("act2", act2_pairs, accused="marcus")
        assert blocked["ok"] and blocked["verdict"] == "REJECT_MARCUS_NOTARY_SHIELD"
        assert eng.ws["day2_reckoning_done"] is False

        # Petition Barton to revoke Marcus's notary shield -> succeeds!
        unseal = eng.unseal_fraud("marcus", ["C_MARCUS_ASH_A_PRIME", "C_CELLAR_FOOTPRINT_0315"])
        assert unseal["ok"] and unseal["verdict"] == "FRAUD_BULLET_HOLE_PIERCED"
        assert unseal["mrmem_forgets_irreversible_under_as_of"] is True

        # Now Act 2 succeeds!
        act2 = eng.adjudicate_stage("act2", act2_pairs, accused="marcus")
        assert act2["ok"] and act2["verdict"] == "BREAKTHROUGH_ACT2_MARCUS_DETAINED"
        print("[PASS] V04-CHECK 05: Track A Marcus Black-Pen notary shield actively blocks Act 2 until fraud revocation")
    finally:
        eng.pool.close()


def check_06_07_08_act2_to_act3_and_poirot_final_verdicts(tmp_root: Path) -> None:
    eng = _make_engine(tmp_root, "v04_c06_07_08_act3")
    try:
        # Day 1 (Track B — Zero Black Seals!)
        eng.inspect("cu_clock", "glass_face", "side_light_check")
        eng.inspect("cu_teacup", "spilled_tea", "back_of_hand_waft")
        eng.move_player("parlor")
        eng.inspect("cu_bridge", "score_sheet", "transcribe_without_touching")
        eng.inspect("cu_cloakroom_trunk", "silver_plate_kit", "inspect_lock_and_bottle")
        eng.move_player("wine_cellar")
        eng.inspect("cu_vent_and_shrine", "laundry_shrine", "cotton_gloved_reverse_check")
        eng.talk("oliver", "今晚书房热茶是谁端走的？")
        eng.talk("grace", "我来查五年前黑松矿难和沃德先生的旧账，也恭敬看过了十三号矿灯牌。")
        eng.talk("grace", "我已查过矿灯牌，说说你22:15在书房究竟见到了什么？")
        assert "C_GRACE_2215_AHEAD" in eng.ws["notebook_claims"]

        a1 = eng.adjudicate_stage(
            "act1",
            [["C_CLOCK_SMASH", "C_VICTOR_2230"], ["C_OLIVER_HAMMER", "C_CLOCK_SMASH"]],
            accused="victor",
        )
        assert a1["verdict"] == "BREAKTHROUGH_ACT1_VICTOR_LOCKED"

        # Day 2: Inspect vent vial + stove ash, detain Marcus in Act 2
        d2 = eng.advance_night()
        assert d2["ok"] and d2["day"] == 2
        eng.move_player("study")
        eng.inspect("cu_vent_vial", "louver_duct", "cotton_tweezers_extract")
        eng.move_player("conservatory_archive")
        eng.inspect("cu_camera_negatives", "film_canister", "red_paper_side_check")

        a2 = eng.adjudicate_stage(
            "act2",
            [
                ["C_TEA_DRY_RIM_KCN", "C_VIAL_ODORLESS_ACONITE"],
                ["C_BRIDGE_2155_2305", "C_TEA_DRY_RIM_KCN"],
                ["C_MARCUS_DENIES_MOTIVE", "C_MARCUS_ASH_A_PRIME"],
            ],
            accused="marcus",
        )
        assert a2["ok"] and a2["verdict"] == "BREAKTHROUGH_ACT2_MARCUS_DETAINED"
        assert eng.ws["day2_reckoning_done"] is True
        assert eng.ws["case_concluded"] is False
        assert "C_MARCUS_2208_STILL_ALIVE" in eng.ws["notebook_claims"]

        # Act 3 MUST be locked until Day 3!
        st_d2 = eng.get_state()
        assert st_d2["act3_unlocked"] is False
        assert "deep_clasp_crystal_check" not in st_d2["forensics"]["cu_vent_and_shrine"]["zones"]["laundry_shrine"]["methods"]
        a3_early = eng.adjudicate_stage("act3", [["C_MARCUS_2208_STILL_ALIVE", "C_GRACE_2215_AHEAD"]], accused="grace")
        assert not a3_early["ok"] and a3_early.get("code") == "ACT3_LOCKED_UNTIL_DAY3"

        # Test Early Stop at Act 2 -> END_02_HALF_TRUTH_EXECUTIONER_WALKS, then roll back!
        eng.snapshot("pre_act2_stop")
        half = eng.close_surface_case(lang="zh")
        assert half["ok"] and half["ending_code"] == "END_02_HALF_TRUTH_EXECUTIONER_WALKS"
        assert eng.ws["case_concluded"] is True
        print("[PASS] V04-CHECK 06: Act 2 detains Marcus non-terminally (C_MARCUS_2208_STILL_ALIVE), locks Act 3 until Day 3, and supports END_02 early closure")

        assert eng.rollback("pre_act2_stop")["ok"] and eng.ws["case_concluded"] is False

        # Advance Day 2 -> Day 3: Act 3 awakens!
        d3 = eng.advance_night()
        assert d3["ok"] and d3["day"] == 3 and eng.ws["act3_dawn_fired"] is True
        st_d3 = eng.get_state(lang="en")
        assert st_d3["act3_unlocked"] is True
        assert "deep_clasp_crystal_check" in st_d3["forensics"]["cu_vent_and_shrine"]["zones"]["laundry_shrine"]["methods"]
        assert "audit_hidden_catch" in st_d3["forensics"]["cu_cloakroom_trunk"]["zones"]["silver_plate_kit"]["methods"]

        # Execute both Day-3 deep forensic methods + talk to Oliver & Evelyn
        eng.move_player("wine_cellar")
        deep_lamp = eng.inspect("cu_vent_and_shrine", "laundry_shrine", "deep_clasp_crystal_check")
        assert deep_lamp["ok"] and "C_LAMP_CYANIDE_MICROTRACE" in eng.ws["notebook_claims"]

        t_ol3 = eng.talk("oliver", "马库斯说他 22:08 下楼，你送热水前后在楼梯口还见过谁？")
        assert t_ol3["ok"] and "C_OLIVER_2215_GRACE_STAIRS" in eng.ws["notebook_claims"]

        eng.move_player("parlor")
        deep_trunk = eng.inspect("cu_cloakroom_trunk", "silver_plate_kit", "audit_hidden_catch")
        assert deep_trunk["ok"] and "C_GRACE_TRUNK_ACCESS" in eng.ws["notebook_claims"]

        t_ev3 = eng.talk("evelyn", "马库斯起誓没碰过你的画箱氰化钾，还有谁熟悉你画箱的内层暗扣？")
        assert t_ev3["ok"] and ("格蕾丝" in t_ev3["public_reply"] or "Grace" in t_ev3["public_reply"])

        # Epistemic relay of lamp microtrace to Grace steps MR & writes cross-source SB
        eng.move_player("wine_cellar")
        g_guilt_before = eng.mr.actors["grace"].current_affect["agent.guilt_pressure"]
        rel = eng.relay_claim("grace", "C_LAMP_CYANIDE_MICROTRACE")
        assert rel["ok"] and eng.mr.actors["grace"].current_affect["agent.guilt_pressure"] >= g_guilt_before

        # Act 3 Adjudication against Grace -> BREAKTHROUGH_ACT3_GRACE_EXPOSED + final_verdict_pending!
        a3 = eng.adjudicate_stage(
            "act3",
            [
                ["C_OLIVER_2215_GRACE_STAIRS", "C_GRACE_2215_AHEAD"],
                ["C_GRACE_TRUNK_ACCESS", "C_TEA_DRY_RIM_KCN"],
                ["C_LAMP_CYANIDE_MICROTRACE", "C_MINER_LAMP_13"],
            ],
            accused="grace",
        )
        assert a3["ok"] and a3["verdict"] == "BREAKTHROUGH_ACT3_GRACE_EXPOSED"
        assert a3["final_verdict_pending"] is True
        assert eng.ws["act3_grace_exposed"] is True
        assert eng.ws["case_concluded"] is False
        assert "C_GRACE_2215_EXECUTION" in eng.ws["notebook_claims"]
        assert eng.get_xray()["shards"]["grace"]["conflict_pairs"], "Expected dual-active contradicts edge in Grace's shard"
        print("[PASS] V04-CHECK 07: Act 3 Day-3 deep re-exams, stairs/catch convergence, and Grace exposure with final_verdict_pending")

        # Snapshot before Poirot Final Verdict -> test BOTH endings!
        eng.snapshot("pre_final_verdict")

        # Branch A: Absolute Law (0 Black Seals -> END_01A_ABSOLUTE_LAW_CLEAR)
        v_law = eng.final_verdict("law", lang="en")
        assert v_law["ok"] and v_law["ending_code"] == "END_01A_ABSOLUTE_LAW_CLEAR"
        assert eng.ws["case_concluded"] is True and eng.ws["final_verdict_pending"] is False
        assert "Unstained Law" in v_law["state"]["ending_detail"]["title"]

        # Roll back & execute Branch B: Mercy Black-Pen Seal -> END_01B_BLIZZARD_MERCY_SEAL + real irreversible MR-Mem forgets!
        assert eng.rollback("pre_final_verdict")["ok"]
        assert eng.ws["final_verdict_pending"] is True and eng.ws["case_concluded"] is False

        v_mercy = eng.final_verdict("mercy_blackpen", lang="en")
        assert v_mercy["ok"] and v_mercy["ending_code"] == "END_01B_BLIZZARD_MERCY_SEAL"
        assert v_mercy["sealed_sb_ids"], "Expected real MR-Mem SB IDs forgotten under mercy_blackpen"
        assert v_mercy["banned_hits"] == 0, f"Forbidden literal leaked after mercy forgets: {v_mercy['banned_hits']}"
        assert eng.ws["case_concluded"] is True
        assert "Sealed in the Blizzard" in v_mercy["state"]["ending_detail"]["title"]

        # Verify historical as_of X-Ray STILL masks Grace's forgotten 22:15 execution block as [REDACTED]!
        xr_hist_en = eng.get_xray(as_of="2026-01-10T23:15:00Z", lang="en")
        grace_all = xr_hist_en["shards"]["grace"]["active_blocks"] + xr_hist_en["shards"]["grace"]["archived_blocks"]
        assert any("[REDACTED]" in b["text"] for b in grace_all), "Expected [REDACTED] under historical as_of after mercy seal"
        assert all("亲手喂下" not in b["text"] for b in grace_all), "Forgotten execution text leaked under historical as_of!"
        print("[PASS] V04-CHECK 08: Poirot Final Verdict BOTH paths verified (END_01A_ABSOLUTE_LAW_CLEAR & END_01B_BLIZZARD_MERCY_SEAL with irreversible MR-Mem forgets)")
    finally:
        eng.pool.close()


def main() -> None:
    check_01_cartridge_lint_and_3act_solvability_kernel()
    with tempfile.TemporaryDirectory(prefix="greystone_v04_planb_", ignore_cleanup_errors=True) as td:
        tmp_root = Path(td)
        check_02_day1_anti_speedrun_and_witness_act1(tmp_root)
        check_03_04_fallguy_trap_and_longitudinal_reappraisal(tmp_root)
        check_05_track_a_marcus_notary_shield_and_unseal(tmp_root)
        check_06_07_08_act2_to_act3_and_poirot_final_verdicts(tmp_root)
    print("\nALL 8/8 V0.4 PLAN B (AGATHA 3-LAYER FALL-GUY MYSTERY) CHECKS PASSED!")


if __name__ == "__main__":
    main()
