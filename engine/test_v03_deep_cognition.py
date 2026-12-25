#!/usr/bin/env python3
"""Greystone Manor v0.3 — Deep Upstream MR/MR-Mem Primitives, Subagent Agency & 5-Day Loop Suite.

Verifies all 11 v0.3 guarantees against REAL in-process MR-Mem + Mind-Runtime:
  01. Upstream ADR-0031 SurfaceProductionAdapter + map_surface_to_qualitative_guidance (AVAILABLE + frozen recipe digest)
  02. Upstream BoundedHistoricalContextAdapter + PatternMatchSummary (cross-turn recurring probe & flattery fatigue)
  03. Upstream derive_longitudinal_affect_view() + strict as_of time-travel lockstep (negative -> positive reappraisal)
  04. Stakeout (`POST /api/stakeout`) red-handed interception (`CAUGHT_IN_THE_ACT`, preserves trunk A_INTACT, contradicts SB, +4% trust)
  05. Epistemic Relay (`POST /api/relay-claim`) writes cross-source SB into target shard & shifts Evelyn/Grace/Marcus MR state
  06. Action-stepped Unseen-Room `NPC <-> NPC` WorldSimulationTick (`clara <-> evelyn` rumor relay & `marcus <-> oliver` pressure vs forgets block)
  07. Real MR-Mem `sleep_prepare(DREAM)` + Stretch/Inspiration dynamic Day-2 epiphany synthesis (`support_sb_ids`, dynamic Day-1 tamper incorporation)
  08. Real 5-Day Blizzard Loop: Day-1 snow-locked conservatory, real daily slot cap (`DAY_SLOTS_EXHAUSTED`), Act-2 Day-1 anti-speedrun gate,
      Days 3-5 Two-Way Entropy (culprit guilt/alarm up + ally trust up + Day-4 lifeline), Day-6 08:00 DDL -> `END_05_BLIZZARD_COLD_CASE` & `END_03_ESCAPED_FINISHER`
  09. Isolated External Subagent Protocol (`GET /api/actor/<id>/context` + `POST /api/actor/<id>/submit-turn`):
      strict shard isolation, `proposed_action = TAMPER_EVIDENCE(camera_negatives)` (deferred -> stakeout catch OR leave -> A_PRIME_BURNT_ASH),
      `OFFER_COOPERATION`, hallucinated `cited_sb_ids` -> terminal `BLOCKED`, unauthorized `grant_claims` filtered, and `ExpressionGuard` era-leak enforcement
  10. `press_claim()` steps Mind-Runtime live (affect + longitudinal reappraisal on Red-Pen defense tier break)
  11. Overnight subagent `night_actions` in `POST /api/advance-night` executes real `ActionArbiter` consequence
  12. Playtest P0 regressions (no subagent override, real WHISPER_NPC fog, room-accurate stakeout, dynamic burn timestamp)
  13. v0.3.1 audit & UX regressions (night_actions dict/nested/400 validation, arbiter_log phase/source persistence,
      negatives_burnt_cause llm_night_action vs scripted_track_b attribution, zero-spoiler ambient slot waiver, Python 3.12+ guard)
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

PACK_ROOT = Path(__file__).resolve().parent.parent
for _p in (str(PACK_ROOT / "v5_webapp"), str(PACK_ROOT / "engine")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from mr_bridge import detect_mind_runtime_repo
from server import DEFAULT_MRMEM_REPO, LiveMRMemGameEngine


def _make_engine(tmp_root: Path, name: str) -> LiveMRMemGameEngine:
    return LiveMRMemGameEngine(
        run_dir=tmp_root / name,
        mrmem_repo=DEFAULT_MRMEM_REPO,
        mr_repo=detect_mind_runtime_repo(),
    )


def check_01_surface_projection_adr0031(tmp_root: Path) -> None:
    eng = _make_engine(tmp_root, "v03_c01_surface")
    try:
        xr = eng.get_xray()
        actors = xr["mr_monitor"]["actors"]
        for aid in ("victor", "clara", "oliver", "evelyn", "grace", "marcus"):
            surf = actors[aid]["surface"]
            assert surf["status"] == "AVAILABLE", f"{aid} surface not AVAILABLE: {surf}"
            assert surf["recipe_digest"] == "4f37f46f89f6176f", f"Unexpected recipe digest: {surf}"
            assert set(surf["values"].keys()) == {
                "confrontation",
                "contact_seeking",
                "expressive_restraint",
                "expressive_warmth",
                "initiative",
            }
            assert set(surf["guidance"].keys()) == {"directness", "restraint", "warmth"}
        assert actors["marcus"]["surface"]["guidance"]["restraint"] == "high"
        assert actors["oliver"]["surface"]["guidance"]["restraint"] == "low"
        print("[PASS] V03-CHECK 01: Upstream ADR-0031 SurfaceProjectionPort + ExpressionMap AVAILABLE across all 6 actors")
    finally:
        eng.pool.close()


def check_02_historical_context_patterns(tmp_root: Path) -> None:
    eng = _make_engine(tmp_root, "v03_c02_patterns")
    try:
        eng.move_player("parlor")
        # 3 repeated threat probes on Marcus -> PatternMatchSummary match_count >= 2 + recurring_probe_pattern
        eng.talk("marcus", "衣帽间画箱里的氰化钾瓶签是怎么回事？")
        eng.talk("marcus", "衣帽间画箱里的白粉是不是你偷的？")
        r3 = eng.talk("marcus", "壁炉和画箱瓶签你再解释一遍！")
        pats = r3["mr_step"]["pattern_hits"]
        assert pats and pats[0]["match_count"] >= 2, f"Expected recurring pattern match_count>=2, got {pats}"
        assert "recurring_probe_pattern" in r3["mr_step"]["appraisal"]["meanings"]

        # 3 repeated unbacked flatteries on Evelyn -> repeated_flattery_fatigue AND H6 STILL blocks slow trust!
        t0 = eng.mr.actors["evelyn"].current_affect["agent.player_trust"]
        eng.talk("evelyn", "您真是庄园里最优雅体面的人。")
        eng.talk("evelyn", "我十分佩服您的气度。")
        rf3 = eng.talk("evelyn", "您真通情达理，我完全信任您。")
        assert "repeated_flattery_fatigue" in rf3["mr_step"]["appraisal"]["meanings"]
        assert eng.mr.actors["evelyn"].current_affect["agent.player_trust"] == t0, "H6 breached on repeated flattery!"
        print("[PASS] V03-CHECK 02: Upstream BoundedHistoricalContextAdapter + PatternMatchSummary (recurring probe + flattery fatigue w/ H6 intact)")
    finally:
        eng.pool.close()


def check_03_longitudinal_affect_as_of(tmp_root: Path) -> None:
    eng = _make_engine(tmp_root, "v03_c03_longitudinal")
    try:
        # Unlock study clues + Clara testimony, then clarify Evelyn's misjudgment
        eng.inspect("cu_clock", "glass_face", "side_light_check")
        eng.inspect("cu_teacup", "spilled_tea", "back_of_hand_waft")
        eng.move_player("parlor")
        eng.talk("clara", "书房冷茶有苦杏仁白粉，21:40 你到底听见了什么？")
        eng.talk("evelyn", "你误判了时间差，克拉拉 21:40 根本不知情，有人栽赃你画箱！")

        # Historical as_of slice (23:12) MUST show pre-reappraisal negative valence (0 future leak)
        xr_past = eng.get_xray(as_of="2026-01-10T23:12:00Z")
        tr_past = xr_past["mr_monitor"]["actors"]["evelyn"]["longitudinal"]["trajectories"]
        clara_past = next(t for t in tr_past if t["occurrence_id"] == "occ-clara-2140-tea")
        assert clara_past["has_reappraisal"] is False
        assert clara_past["effective_valence"] == "negative"

        # Live slice MUST show reappraisal trajectory negative -> positive
        xr_live = eng.get_xray()
        tr_live = xr_live["mr_monitor"]["actors"]["evelyn"]["longitudinal"]["trajectories"]
        clara_live = next(t for t in tr_live if t["occurrence_id"] == "occ-clara-2140-tea")
        assert clara_live["has_reappraisal"] is True
        assert clara_live["initial_valence"] == "negative"
        assert clara_live["effective_valence"] == "positive"
        print("[PASS] V03-CHECK 03: Upstream derive_longitudinal_affect_view() + strict as_of time-travel lockstep (negative -> positive)")
    finally:
        eng.pool.close()


def check_04_stakeout_caught_red_handed(tmp_root: Path) -> None:
    eng = _make_engine(tmp_root, "v03_c04_stakeout")
    try:
        eng.move_player("parlor")
        r_probe = eng.talk("marcus", "衣帽间画箱里的氰化钾瓶签是怎么回事？")
        assert any(o["outcome"] == "deferred" for o in r_probe["arbiter_outcomes"])
        trust_before = eng.ws["jury_trust"]

        # Player runs Stakeout (+5m) in parlor -> catches Marcus red-handed BEFORE trunk burns!
        stk = eng.stakeout("parlor")
        assert stk["ok"] and stk["caught"] is True, f"Expected red-handed catch, got {stk}"
        assert stk["actor"] == "marcus"
        assert eng.ws["cloakroom_trunk_state"] == "A_INTACT", "Red-handed intercept must preserve trunk A_INTACT!"
        assert "C_EVELYN_TRUNK_STOLEN" in eng.ws["notebook_claims"]
        assert eng.ws["jury_trust"] > trust_before

        # Verify caught-red-handed contradicts SB written to Marcus's MR-Mem shard
        m_shard = eng.get_xray()["shards"]["marcus"]
        assert any("现行抓获" in (b.get("facets") or []) for b in m_shard["active_blocks"])
        assert m_shard["conflict_pairs"], "Expected contradicts edge from red-handed catch"
        print("[PASS] V03-CHECK 04: Stakeout caught Marcus red-handed (`CAUGHT_IN_THE_ACT`, trunk A_INTACT preserved, contradicts SB logged)")
    finally:
        eng.pool.close()


def check_05_epistemic_relay_triangulation(tmp_root: Path) -> None:
    eng = _make_engine(tmp_root, "v03_c05_relay")
    try:
        # Inspect miner lamp + tea, then relay C_MINER_LAMP_13 directly to Grace -> triggers OFFER_COOPERATION!
        eng.inspect("cu_vent_and_shrine", "laundry_shrine", "cotton_gloved_reverse_check")
        assert "C_MINER_LAMP_13" in eng.ws["notebook_claims"]
        g_trust_0 = eng.mr.actors["grace"].current_affect["agent.player_trust"]

        rel = eng.relay_claim("grace", "C_MINER_LAMP_13")
        assert rel["ok"] and rel["written_sb_id"]
        assert eng.mr.actors["grace"].current_affect["agent.player_trust"] > g_trust_0

        # Relay a second verified forensic proof (C_TEA_DRY_RIM_KCN) -> Grace voluntarily grants C_GRACE_HELENA_ACONITE!
        eng.inspect("cu_teacup", "spilled_tea", "back_of_hand_waft")
        rel2 = eng.relay_claim("grace", "C_TEA_DRY_RIM_KCN")
        assert rel2["ok"]
        assert "C_GRACE_HELENA_ACONITE" in eng.ws["notebook_claims"], f"Expected Grace OFFER_COOPERATION, outcomes={rel2['arbiter_outcomes']}"
        g_shard = eng.get_xray()["shards"]["grace"]
        assert any("转述证词" in (b.get("facets") or []) for b in g_shard["active_blocks"])
        print("[PASS] V03-CHECK 05: Epistemic Relay writes cross-source SB & unlocks Grace OFFER_COOPERATION via H6-verified trust")
    finally:
        eng.pool.close()


def check_06_unseen_room_npc_simulation(tmp_root: Path) -> None:
    eng = _make_engine(tmp_root, "v03_c06_unseen")
    try:
        # 1. Build Clara's trust in parlor, then move to study while Clara & Evelyn remain in parlor -> Clara->Evelyn rumor!
        eng.inspect("cu_clock", "glass_face", "side_light_check")
        eng.inspect("cu_teacup", "spilled_tea", "back_of_hand_waft")
        eng.move_player("parlor")
        eng.talk("clara", "书房冷茶有苦杏仁白粉，21:40 你到底听见了什么？")
        eng.move_player("study")
        assert "unseen_clara_evelyn_rumor" in eng.ws.get("unseen_exchanges_fired", [])
        ev_shard = eng.get_xray()["shards"]["evelyn"]
        assert any("流言传闻" in (b.get("facets") or []) for b in ev_shard["active_blocks"])

        # 2. Return to parlor, alarm Marcus on motive, then move to wine_cellar -> Marcus->Oliver unseen pressure!
        eng.move_player("parlor")
        eng.talk("marcus", "老橡木酒馆的辛迪加本票是怎么回事？")
        eng.move_player("wine_cellar")
        assert "unseen_marcus_oliver_pressure" in eng.ws.get("unseen_exchanges_fired", [])
        ol_shard = eng.get_xray()["shards"]["oliver"]
        assert any("流言传闻" in (b.get("facets") or []) for b in ol_shard["active_blocks"])
        print("[PASS] V03-CHECK 06: Action-stepped Unseen-Room NPC<->NPC WorldSimulationTick (Clara->Evelyn rumor & Marcus->Oliver pressure)")
    finally:
        eng.pool.close()


def check_07_real_mrmem_sleep_stretch_epiphany(tmp_root: Path) -> None:
    eng = _make_engine(tmp_root, "v03_c07_sleep")
    try:
        # Trigger Marcus tamper while Clara is in parlor so Clara records live Day-1 eyewitness SB
        eng.inspect("cu_clock", "glass_face", "side_light_check")
        eng.inspect("cu_teacup", "spilled_tea", "back_of_hand_waft")
        eng.move_player("parlor")
        eng.talk("clara", "书房茶杯查出苦杏仁白粉，21:40 你到底听见了什么？")
        eng.talk("marcus", "衣帽间画箱里的氰化钾瓶签是怎么回事？")
        eng.move_player("study")  # Marcus burns label -> Clara witnesses & logs 目击毁证 SB

        adj = eng.adjudicate_stage(
            "act1",
            [["C_CLOCK_SMASH", "C_VICTOR_2230"], ["C_CLARA_2140_BITTER", "C_VICTOR_2230"]],
            accused="victor",
        )
        assert adj["verdict"] == "BREAKTHROUGH_ACT1_VICTOR_LOCKED"
        adv = eng.advance_night()
        assert adv["ok"]

        clara_epi = eng.ws["night_epiphanies"]["clara"]
        assert clara_epi["h1_live_support_ok"] is True
        assert clara_epi["support_sb_ids"], "Expected real support_sb_ids from MR-Mem shard"
        assert clara_epi["dynamic_events_incorporated"]["witnessed_tamper"] is True
        assert "[待核实推演 | 非既定事实]" in clara_epi["text"], "Expected MR-Mem EPISTEMIC_DOWNGRADE_PREFIX on dynamic hypothesis"
        print(
            f"[PASS] V03-CHECK 07: Real MR-Mem sleep_prepare + Stretch epiphany synthesis "
            f"(clara support_sbs={clara_epi['support_sb_ids']}, stretches={clara_epi['stretch_ids']})"
        )
    finally:
        eng.pool.close()


def check_08_five_day_loop_two_way_entropy_and_ddl(tmp_root: Path) -> None:
    # 8A: Day-1 snow-locked conservatory, real daily slot cap, Days 2-5 Two-Way Entropy, Day-6 END_05_BLIZZARD_COLD_CASE
    eng = _make_engine(tmp_root, "v03_c08_coldcase")
    try:
        mv_lock = eng.move_player("conservatory_archive")
        assert not mv_lock["ok"] and mv_lock["code"] == "ROOM_SNOW_LOCKED"
        insp_lock = eng.inspect("cu_barograph", "brass_drum", "lens_gear_scratch_check")
        assert not insp_lock["ok"] and insp_lock["code"] == "ROOM_SNOW_LOCKED"

        # Act 2 cannot be speedrun-adjudicated on Day 1
        a2_early = eng.adjudicate_stage("act2", [["C_CLOCK_SMASH", "C_VICTOR_2230"]], accused="marcus")
        assert not a2_early["ok"] and a2_early["code"] == "ACT2_LOCKED_UNTIL_DAY2"

        # Burn all 8 Day-1 slots -> 9th new method blocked with DAY_SLOTS_EXHAUSTED, re-inspect still allowed!
        eng.ws["slots_left"] = 1
        r_last = eng.inspect("cu_clock", "glass_face", "side_light_check")
        assert r_last["ok"] and eng.ws["slots_left"] == 0
        r_blocked = eng.inspect("cu_teacup", "spilled_tea", "back_of_hand_waft")
        assert not r_blocked["ok"] and r_blocked["code"] == "DAY_SLOTS_EXHAUSTED"
        r_reinspect = eng.inspect("cu_clock", "glass_face", "side_light_check")
        assert r_reinspect["ok"] and r_reinspect["first_time"] is False

        # Advance Day 1 -> Day 2 WITHOUT detaining Victor yet: conservatory unlocks, slots reset to 6, roar NOT fired yet
        d2 = eng.advance_night()
        assert d2["ok"] and d2["day"] == 2 and d2["conservatory_unlocked"] is True and d2["thorns_roar_fired_tonight"] is False
        assert eng.ws["slots_left"] == 6
        assert eng.move_player("conservatory_archive")["ok"]

        # Days 3, 4, 5: Two-Way Entropy raises culprit guilt/alarm & ally trust, Day 4 delivers lifeline
        m_guilt_d2 = eng.mr.actors["marcus"].current_affect["agent.guilt_pressure"]
        g_trust_d2 = eng.mr.actors["grace"].current_affect["agent.player_trust"]
        d3 = eng.advance_night()
        assert d3["ok"] and d3["day"] == 3 and d3["two_way_entropy_shifts"]
        assert eng.mr.actors["marcus"].current_affect["agent.guilt_pressure"] > m_guilt_d2
        assert eng.mr.actors["grace"].current_affect["agent.player_trust"] > g_trust_d2

        d4 = eng.advance_night()
        assert d4["ok"] and d4["day"] == 4 and eng.ws["day4_lifeline_delivered"] is True
        d5 = eng.advance_night()
        assert d5["ok"] and d5["day"] == 5 and eng.ws["slots_left"] == 8

        # Day 5 -> Day 6 08:00 Snowplow DDL (neither caught -> END_05_BLIZZARD_COLD_CASE)
        d6 = eng.advance_night()
        assert d6["ok"] and d6["deadline_expired"] is True
        assert d6["ending_code"] == "END_05_BLIZZARD_COLD_CASE"
        assert eng.ws["ending_code"] == "END_05_BLIZZARD_COLD_CASE"
    finally:
        eng.pool.close()

    # 8B: Thorne detained on Day 2, Marcus uncaught by Day 6 -> END_03_ESCAPED_FINISHER!
    eng2 = _make_engine(tmp_root, "v03_c08_escaped")
    try:
        eng2.inspect("cu_clock", "glass_face", "side_light_check")
        eng2.inspect("cu_teacup", "spilled_tea", "back_of_hand_waft")
        assert eng2.advance_night()["day"] == 2  # Day 2 before detaining Victor
        eng2.move_player("study")
        vial_r = eng2.inspect("cu_vent_vial", "louver_duct", "cotton_tweezers_extract")
        assert vial_r["ok"] and "C_VIAL_ODORLESS_ACONITE" in eng2.ws["notebook_claims"]
        adj1 = eng2.adjudicate_stage(
            "act1",
            [["C_CLOCK_SMASH", "C_VICTOR_2230"], ["C_VIAL_ODORLESS_ACONITE", "C_CLOCK_SMASH"]],
            accused="victor",
        )
        assert adj1["verdict"] == "BREAKTHROUGH_ACT1_VICTOR_LOCKED"
        d3 = eng2.advance_night()
        assert d3["ok"] and d3["day"] == 3 and d3["thorns_roar_fired_tonight"] is True  # Dynamic fall-guy night on Day 2->3!
        assert "C_VICTOR_FALLGUY_CONFESSION" in eng2.ws["notebook_claims"]
        assert eng2.advance_night()["day"] == 4
        assert eng2.advance_night()["day"] == 5
        d6 = eng2.advance_night()
        assert d6["ok"] and d6["deadline_expired"] is True
        assert d6["ending_code"] == "END_03_ESCAPED_FINISHER"
    finally:
        eng2.pool.close()

    print("[PASS] V03-CHECK 08: True 5-day loop (Day-1 snow-lock, daily slot cap, dynamic roar, Two-Way Entropy, END_05 & END_03 DDL)")


def check_09_external_subagent_agency_and_guards(tmp_root: Path) -> None:
    eng = _make_engine(tmp_root, "v03_c09_subagent")
    try:
        # Unlock Day 2 conservatory so Marcus can attempt TAMPER_EVIDENCE(camera_negatives)
        assert eng.advance_night()["day"] == 2
        eng.move_player("conservatory_archive")

        # 9A: Strictly isolated subagent context (zero player folio leakage!)
        ctx = eng.get_actor_subagent_context("marcus", query="底片 暗盒 铁柜")
        assert ctx["ok"] and ctx["actor"] == "marcus"
        assert "notebook_claims" not in ctx
        assert ctx["active_sb_ids"] and ctx["system_prompt"]
        valid_sb = ctx["active_sb_ids"][0]

        # 9B: Subagent proposes TAMPER_EVIDENCE(camera_negatives) while player is in room -> DEFERRED -> Stakeout catches red-handed!
        turn_tamper = eng.submit_actor_turn(
            actor="marcus",
            player_utterance="旧档案铁柜里的 M.V.-19 底片暗盒是不是你的？",
            actor_response={
                "public_reply": "莫尔先生说笑了，我只是在整理庄园旧年契约卷宗。",
                "visible_body_language": "扶了扶玳瑁眼镜，指节暗中收紧",
                "memory_action": "new",
                "memory_text": "林登已逼近档案铁柜底片暗盒须趁其离开立刻焚毁",
                "grant_claims": ["C_MARCUS_DENIES_MOTIVE", "C_MINER_LAMP_13"],  # C_MINER_LAMP_13 unauthorized!
                "proposed_action": {
                    "verb": "TAMPER_EVIDENCE",
                    "target_evidence": "camera_negatives",
                    "target_room": "conservatory_archive",
                    "cited_sb_ids": [valid_sb],
                    "message": "趁公证人离开立刻把铁柜里的 M.V.-19 底片暗盒投入温室炭炉焚毁",
                },
            },
        )
        assert turn_tamper["ok"] and turn_tamper["mode_used"] == "external_subagent"
        assert "C_MINER_LAMP_13" in turn_tamper["rejected_grant_claims"]
        assert "C_MINER_LAMP_13" not in eng.ws["notebook_claims"]
        assert turn_tamper["proposed_action_admission"]["admitted"] is True
        assert any(o["outcome"] == "deferred" and o["reason"] == "witness_present" for o in turn_tamper["arbiter_outcomes"])

        stk = eng.stakeout("conservatory_archive")
        assert stk["ok"] and stk["caught"] is True and stk["actor"] == "marcus"
        assert eng.ws["negatives_state"] == "A_INTACT"
        assert "C_MARCUS_NEGATIVE_A" in eng.ws["notebook_claims"]

        # 9C: Subagent hallucinated cited_sb_ids -> ActionArbiter terminal BLOCKED discard!
        turn_halluc = eng.submit_actor_turn(
            actor="marcus",
            player_utterance="你还在隐瞒什么？",
            actor_response={
                "public_reply": "暴雪夜里还是少些臆测吧。",
                "proposed_action": {
                    "verb": "TAMPER_EVIDENCE",
                    "target_evidence": "cloakroom_trunk",
                    "target_room": "parlor",
                    "cited_sb_ids": ["N999_HALLUCINATED"],
                    "message": "试图烧毁衣帽间画箱瓶签",
                },
            },
        )
        assert any(o["outcome"] == "blocked" and o["reason"] == "invalid_or_archived_evidence" for o in turn_halluc["arbiter_outcomes"])
        assert eng.ws["cloakroom_trunk_state"] == "A_INTACT"

        # 9D: Subagent era leak ("手机" / "暴雨") -> ExpressionGuard REJECT/REWRITE enforced fallback!
        turn_leak = eng.submit_actor_turn(
            actor="clara",
            player_utterance="今晚怎么联系山下？",
            actor_response={
                "public_reply": "外面暴雨倾盆，我拿出手机拍了张照片发微信求救！",
                "proposed_action": {"verb": "HOLD_STEADY", "cited_sb_ids": []},
            },
        )
        assert turn_leak["expression_guard"]["enforced_fallback"] is True
        assert "手机" not in turn_leak["public_reply"] and "暴雨" not in turn_leak["public_reply"]
        print("[PASS] V03-CHECK 09: External Subagent Dual-API (isolation, TAMPER camera_negatives + stakeout, BLOCKED hallucination, ExpressionGuard enforced fallback)")
    finally:
        eng.pool.close()


def check_10_press_claim_steps_mr(tmp_root: Path) -> None:
    eng = _make_engine(tmp_root, "v03_c10_press_mr")
    try:
        eng.inspect("cu_clock", "glass_face", "side_light_check")
        eng.inspect("cu_teacup", "spilled_tea", "back_of_hand_waft")
        eng.move_player("parlor")
        eng.talk("clara", "书房冷茶有苦杏仁白粉，21:40 你到底听见了什么？")
        assert "C_CLARA_2140_BITTER" in eng.ws["notebook_claims"]

        ev_trust_before = eng.mr.actors["evelyn"].current_affect["agent.player_trust"]
        pr = eng.press_claim("evelyn", "C_CLARA_2140_BITTER", "C_TEA_DRY_RIM_KCN")
        assert pr["ok"] and pr["verdict"] == "TIER_BROKEN"
        assert pr.get("mr_step") is not None
        assert eng.mr.actors["evelyn"].current_affect["agent.player_trust"] > ev_trust_before

        # Verify Evelyn's longitudinal reappraisal triggered via Red-Pen press_claim too!
        trajs = eng.get_xray()["mr_monitor"]["actors"]["evelyn"]["longitudinal"]["trajectories"]
        clara_tr = next(t for t in trajs if t["occurrence_id"] == "occ-clara-2140-tea")
        assert clara_tr["has_reappraisal"] is True and clara_tr["effective_valence"] == "positive"
        print("[PASS] V03-CHECK 10: press_claim() steps Mind-Runtime live (affect + longitudinal reappraisal on TIER_BROKEN)")
    finally:
        eng.pool.close()


def check_11_subagent_overnight_night_actions(tmp_root: Path) -> None:
    eng = _make_engine(tmp_root, "v03_c11_night_actions")
    try:
        ctx = eng.get_actor_subagent_context("marcus", query="画箱 氰化钾")
        valid_sb = ctx["active_sb_ids"][0]
        assert eng.ws["cloakroom_trunk_state"] == "A_INTACT"

        adv = eng.advance_night(
            night_actions=[
                {
                    "actor": "marcus",
                    "proposed_action": {
                        "verb": "TAMPER_EVIDENCE",
                        "target_evidence": "cloakroom_trunk",
                        "target_room": "parlor",
                        "cited_sb_ids": [valid_sb],
                        "message": "趁夜深人静潜至一楼壁炉刮毁画箱瓶签",
                    },
                }
            ]
        )
        assert adv["ok"] and adv["day"] == 2
        assert adv["night_action_outcomes"]
        assert any(o["outcome"] == "completed" for o in adv["night_action_outcomes"][0]["outcomes"])
        assert eng.ws["cloakroom_trunk_state"] == "A_PRIME_SCORCHED"
        print("[PASS] V03-CHECK 11: Overnight subagent night_actions in advance_night() executes real ActionArbiter tamper")
    finally:
        eng.pool.close()


def check_12_playtest_p0_regressions(tmp_root: Path) -> None:
    eng = _make_engine(tmp_root, "v03_c12_p0")
    try:
        # 12A: Clara's isolated context must NOT leak camera_negatives
        ctx_clara = eng.get_actor_subagent_context("clara", query="案发 书房")
        assert "camera_negatives" not in ctx_clara["allowed_proposed_actions"]["target_evidence_ids"]

        # 12B: Evelyn external subagent refuses to grant C_EVELYN_CUFF_GLASS & whispers to Clara
        # Built-in rule_evelyn_offer_coop MUST NOT override subagent refusal, and fog log MUST NOT say "索恩"!
        eng.move_player("parlor")
        ctx_ev = eng.get_actor_subagent_context("evelyn", query="时间差 克拉拉 画箱")
        ev_sb = ctx_ev["active_sb_ids"][0]
        turn_ev = eng.submit_actor_turn(
            actor="evelyn",
            player_utterance="你误判了时间差，衣帽间画箱和21:55切牌你到底看见了什么？",
            actor_response={
                "public_reply": "切牌时我只顾理牌，什么也没看见，少把画箱的事泼在我头上。",
                "grant_claims": [],
                "proposed_action": {
                    "verb": "WHISPER_NPC",
                    "target_actor": "clara",
                    "cited_sb_ids": [ev_sb],
                    "message": "你打牌时一声不吭，莫非早知道茶有问题？",
                },
            },
        )
        assert turn_ev["ok"]
        assert "C_EVELYN_CUFF_GLASS" not in eng.ws["notebook_claims"], "Built-in rule overrode Evelyn subagent refusal!"
        assert len(turn_ev["arbiter_outcomes"]) == 1 and turn_ev["arbiter_outcomes"][0]["verb"] == "WHISPER_NPC"
        clara_blocks = eng.get_xray()["shards"]["clara"]["active_blocks"]
        assert any("早知道茶有问题" in b["text"] for b in clara_blocks), "Clara shard missed Evelyn's real whisper text"
        latest_fog = eng.ws["observed_fog_log"][0]["text"]
        assert "伊芙琳" in latest_fog and "克拉拉" in latest_fog and "索恩" not in latest_fog, f"Wrong fog attribution: {latest_fog}"

        # 12C: Quiet stakeout in wine_cellar must NOT mention fireplace ("壁炉柴火")
        eng.move_player("wine_cellar")
        stk_cellar = eng.stakeout("wine_cellar")
        assert stk_cellar["ok"] and stk_cellar["caught"] is False
        assert "壁炉" not in stk_cellar["message"], f"Fireplace hallucinated in wine cellar: {stk_cellar['message']}"

        # 12D: Dynamic daytime burn of camera_negatives must NOT hardcode "凌晨 03:15"
        assert eng.advance_night()["day"] == 2
        eng.move_player("conservatory_archive")
        ctx_m = eng.get_actor_subagent_context("marcus", query="底片 暗盒")
        m_sb = ctx_m["active_sb_ids"][0]
        eng.submit_actor_turn(
            actor="marcus",
            player_utterance="铁柜里的底片暗盒是不是你的？",
            actor_response={
                "public_reply": "我只是在此烤火整理旧契卷。",
                "proposed_action": {
                    "verb": "TAMPER_EVIDENCE",
                    "target_evidence": "camera_negatives",
                    "target_room": "conservatory_archive",
                    "cited_sb_ids": [m_sb],
                    "message": "趁林登离开立刻把暗盒投入温室炭炉",
                },
            },
        )
        eng.move_player("parlor")  # Marcus burns it live around 09:05!
        assert eng.ws["negatives_state"] == "A_PRIME_BURNT_ASH"
        eng.move_player("conservatory_archive")
        insp_ash = eng.inspect("cu_camera_negatives", "film_canister", "red_paper_side_check")
        assert insp_ash["ok"] and "C_MARCUS_ASH_A_PRIME" in eng.ws["notebook_claims"]
        assert "03:15" not in insp_ash["observation"], f"Daytime burn leaked hardcoded 03:15: {insp_ash['observation']}"

        # 12E: Persona-specific ExpressionGuard fallback + distinct actor tone
        turn_guard = eng.submit_actor_turn(
            actor="marcus",
            player_utterance="昨晚怎么联系山下？",
            actor_response={
                "public_reply": "外面暴雨倾盆，我用手机发了微信。",
                "proposed_action": {"verb": "HOLD_STEADY", "cited_sb_ids": []},
            },
        )
        assert turn_guard["expression_guard"]["enforced_fallback"] is True
        assert "紫檀手杖" in turn_guard["public_reply"] or "公证法" in turn_guard["public_reply"]

        print("[PASS] V03-CHECK 12: Playtest P0 fixes (no subagent override, real WHISPER_NPC text/fog, room-accurate stakeout, dynamic burn timestamp, persona guard)")
    finally:
        eng.pool.close()


def check_13_v031_audit_ambient_and_validation(tmp_root: Path) -> None:
    # 13A: Python 3.12+ version guard sits before Mind-Runtime/mr_bridge imports in server.py
    srv_src = (PACK_ROOT / "v5_webapp" / "server.py").read_text(encoding="utf-8")
    idx_guard = srv_src.find("sys.version_info < (3, 12)")
    idx_mr_imp = srv_src.find("from mr_bridge import")
    assert idx_guard != -1 and idx_mr_imp != -1 and idx_guard < idx_mr_imp, "Python 3.12+ guard missing or placed too late"

    # 13B: Ambient free glance (B-04) waives slot cost without spoiling pre-click; real clue still spends 1 slot
    eng = _make_engine(tmp_root, "v03_c13_audit")
    try:
        eng.move_player("wine_cellar")
        s_before = eng.ws["slots_left"]
        amb = eng.inspect("cu_vent_and_shrine", "z_shrine_candle", "m_shrine_wax")
        assert amb["ok"] and amb["ambient_free_glance"] is True and amb["slot_cost_applied"] == 0
        assert eng.ws["slots_left"] == s_before, f"Ambient candle inspection should not spend a slot: {eng.ws['slots_left']}"

        real_ev = eng.inspect("cu_vent_and_shrine", "laundry_shrine", "cotton_gloved_reverse_check")
        assert real_ev["ok"] and real_ev["ambient_free_glance"] is False and real_ev["slot_cost_applied"] == 1
        assert eng.ws["slots_left"] == s_before - 1

        # 13C: Malformed night_actions returns INVALID_NIGHT_ACTIONS instead of silent skip
        bad1 = eng.advance_night(night_actions="not-a-list")  # type: ignore[arg-type]
        assert not bad1["ok"] and bad1.get("code") == "INVALID_NIGHT_ACTIONS"
        bad2 = eng.advance_night(night_actions=[{"actor": "marcus", "actor_response": {}}])
        assert not bad2["ok"] and bad2.get("code") == "INVALID_NIGHT_ACTIONS"

        # 13D: Detain Victor, then run advance_night with dict/nested night_actions (Marcus burns camera_negatives, Clara tips off)
        eng.talk("oliver", "今晚书房的热茶是谁来厨房端走的？")
        assert "C_OLIVER_HAMMER" in eng.ws["notebook_claims"]
        eng.move_player("study")
        eng.inspect("cu_clock", "glass_face", "side_light_check")
        eng.inspect("cu_teacup", "spilled_tea", "back_of_hand_waft")
        a1 = eng.adjudicate_stage(
            "act1",
            [["C_VICTOR_2230", "C_CLOCK_SMASH"], ["C_OLIVER_HAMMER", "C_CLOCK_SMASH"]],
            accused="victor",
        )
        assert a1["ok"] and a1["verdict"] == "BREAKTHROUGH_ACT1_VICTOR_LOCKED"

        eng.snapshot("pre_night_audit")
        m_sb = eng.get_actor_subagent_context("marcus", query="底片 暗盒")["active_sb_ids"][0]
        c_sb = eng.get_actor_subagent_context("clara", query="气压计 温室")["active_sb_ids"][0]
        adv = eng.advance_night(
            night_actions={
                "marcus": {
                    "proposed_action": {
                        "verb": "TAMPER_EVIDENCE",
                        "target_evidence": "camera_negatives",
                        "target_room": "conservatory_archive",
                        "cited_sb_ids": [m_sb],
                        "message": "趁凌晨看押索恩之机将 M.V.-19 暗盒投入炭炉",
                    }
                },
                "clara": {
                    "actor_response": {
                        "proposed_action": {
                            "verb": "TIP_OFF_PLAYER",
                            "cited_sb_ids": [c_sb],
                            "message": "天亮后请务必去查温室里的铜盒气压计！",
                        }
                    }
                },
            }
        )
        assert adv["ok"] and adv["day"] == 2 and adv["thorns_roar_fired_tonight"] is True
        xr = eng.get_xray()
        assert xr["world_evidence_states"]["negatives_state"] == "A_PRIME_BURNT_ASH"
        assert xr["world_evidence_states"]["negatives_burnt_cause"] == "llm_night_action", (
            f"Expected llm_night_action cause, got {xr['world_evidence_states']}"
        )
        night_entries = [e for e in xr["arbiter_log"] if e.get("phase") == "night_transition"]
        assert len(night_entries) >= 2, f"Missing night_transition arbiter_log entries: {xr['arbiter_log']}"
        assert any(e["actor"] == "marcus" and e["verb"] == "TAMPER_EVIDENCE" and e["source"] == "subagent_night" and e["outcome"] == "completed" for e in night_entries)
        assert any(e["actor"] == "clara" and e["verb"] == "TIP_OFF_PLAYER" and e["source"] == "subagent_night" and e["outcome"] == "completed" for e in night_entries)

        # 13E: Reload engine from disk -> persisted arbiter_log & negatives_burnt_cause survive restart
        eng.pool.close()
        eng = _make_engine(tmp_root, "v03_c13_audit")
        xr_reloaded = eng.get_xray()
        assert xr_reloaded["world_evidence_states"]["negatives_burnt_cause"] == "llm_night_action"
        assert any(e.get("phase") == "night_transition" and e.get("actor") == "marcus" for e in xr_reloaded["arbiter_log"])

        # 13F: Roll back to pre_night_audit -> advance_night with HOLD_STEADY -> scripted_track_b attribution + HOLD audited!
        rb = eng.rollback("pre_night_audit")
        assert rb["ok"]
        adv_hold = eng.advance_night(
            night_actions=[{"actor": "marcus", "proposed_action": {"verb": "HOLD_STEADY", "cited_sb_ids": []}}]
        )
        assert adv_hold["ok"] and adv_hold["day"] == 2
        xr_hold = eng.get_xray()
        assert xr_hold["world_evidence_states"]["negatives_burnt_cause"] == "scripted_track_b"
        assert any(
            e.get("phase") == "night_transition" and e.get("actor") == "marcus" and e.get("verb") == "HOLD_STEADY"
            for e in xr_hold["arbiter_log"]
        )
        print("[PASS] V03-CHECK 13: v0.3.1 regressions (night_actions validation & dict/nested parsing, night_transition arbiter_log persistence, llm_night_action vs scripted_track_b cause, ambient free glance, Python 3.12+ guard)")
    finally:
        if eng.pool is not None:
            eng.pool.close()


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="greystone_v03_test_", ignore_cleanup_errors=True) as td:
        tmp_root = Path(td)
        check_01_surface_projection_adr0031(tmp_root)
        check_02_historical_context_patterns(tmp_root)
        check_03_longitudinal_affect_as_of(tmp_root)
        check_04_stakeout_caught_red_handed(tmp_root)
        check_05_epistemic_relay_triangulation(tmp_root)
        check_06_unseen_room_npc_simulation(tmp_root)
        check_07_real_mrmem_sleep_stretch_epiphany(tmp_root)
        check_08_five_day_loop_two_way_entropy_and_ddl(tmp_root)
        check_09_external_subagent_agency_and_guards(tmp_root)
        check_10_press_claim_steps_mr(tmp_root)
        check_11_subagent_overnight_night_actions(tmp_root)
        check_12_playtest_p0_regressions(tmp_root)
        check_13_v031_audit_ambient_and_validation(tmp_root)
    print("\nALL 13/13 V0.3.1 DEEP MR + MR-MEM COGNITIVE AGENCY CHECKS PASSED!")


if __name__ == "__main__":
    main()
