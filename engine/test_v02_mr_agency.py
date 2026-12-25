#!/usr/bin/env python3
"""Greystone Manor v0.2 — Full Mind-Runtime (MR) + MR-Mem Adversarial & Invariant Suite.

Verifies all 9 architectural invariants against REAL in-process MR-Mem + Mind-Runtime
(zero upstream edits, zero paid API):
  01. Persona cartridge lint (BehavioralDisposition bounds, agent.* keys, mandatory finite TTL)
  02. Action-stepped virtual GameClock (0.0 wall-clock drift; fast decays, slow Accumulator invariant)
  03. H6 anti-sweet-talk proof (10 consecutive unbacked flattery turns -> 0 slow mutation across 6 actors)
  04. Two-boundary hallucination proof (LLM appraisal -> 0-retry TYPED_MAPPING fallback;
      articulation fallback vs ActionArbiter terminal BLOCKED discard on invalid/archived SB)
  05. Epistemic `forgets` (`[REDACTED]`) breaks Marcus->Oliver coercion (`leverage_redacted_refused`)
  06. Witness-Defer (`DEFERRED`) -> `ON_CONTEXT_CHANGE` wake -> A->A' conservation + trust-gated Clara tip-off
  07. Non-move cleanup (`expires_after` TTL `EXPIRED`, target-secured `SUPERSEDED`, `advance_night` sweep)
  08. Crash-safe snapshot/rollback: epoch-fenced `_bg_worker`, 10x shard scale + WAL + manifest + concurrency
  09. BehavioralDisposition hypercube corner solvability invariance (4 corners + 20 perturbations)
      + shipped persona behavioral non-degeneracy envelope
"""
from __future__ import annotations

import copy
import json
import random
import statistics
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

PACK_ROOT = Path(__file__).resolve().parent.parent
for _p in (str(PACK_ROOT / "v5_webapp"), str(PACK_ROOT / "engine")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from action_arbiter import verify_solvability_kernel
from mr_bridge import DEFAULT_PERSONAS_PATH, detect_mind_runtime_repo, lint_personas_cartridge
from server import DEFAULT_MRMEM_REPO, LiveMRMemGameEngine, _verify_snapshot_manifest


def _make_engine(
    tmp_root: Path,
    name: str,
    personas_override: dict[str, Any] | None = None,
) -> LiveMRMemGameEngine:
    return LiveMRMemGameEngine(
        run_dir=tmp_root / name,
        mrmem_repo=DEFAULT_MRMEM_REPO,
        mr_repo=detect_mind_runtime_repo(),
        personas_override=personas_override,
    )


def check_01_cartridge_lint() -> None:
    raw = json.loads(DEFAULT_PERSONAS_PATH.read_text(encoding="utf-8"))
    violations = lint_personas_cartridge(raw)
    assert not violations, f"Persona cartridge lint failed: {violations}"

    # Verify lint rejects immortal intents (expires_after_minutes = None)
    bad = copy.deepcopy(raw)
    bad["actors"]["marcus"]["intent_rules"][0]["expires_after_minutes"] = None
    bad_v = lint_personas_cartridge(bad)
    assert any("expires_after_minutes" in x for x in bad_v), f"Expected TTL lint failure, got {bad_v}"
    print("[PASS] CHECK 01: Persona cartridge lint (0 violations + mandatory finite TTL enforced)")


def check_02_virtual_clock_zero_wall_drift(tmp_root: Path) -> None:
    eng = _make_engine(tmp_root, "c02_clock")
    try:
        before_clock = eng.mr.clock.now()
        before_aff = copy.deepcopy(eng.mr.actors["marcus"].current_affect)
        time.sleep(0.25)
        assert eng.mr.clock.now() == before_clock, "Virtual clock drifted during idle sleep!"
        assert eng.mr.actors["marcus"].current_affect == before_aff, "Affect mutated during idle sleep!"

        # Spike Marcus alarm via probe, then advance virtual clock via inspect (+5m) & check fast vs slow
        eng.move_player("parlor")
        eng.talk("marcus", "衣帽间画箱里的氰化钾瓶签是怎么回事？")
        alarm_after_probe = eng.mr.actors["marcus"].current_affect["agent.alarm"]
        def_after_probe = eng.mr.actors["marcus"].current_affect["agent.defensive_resolve"]
        assert alarm_after_probe > before_aff["agent.alarm"]

        eng.inspect("cu_bridge", "score_sheet", "transcribe_without_touching")  # +5m
        alarm_after_5m = eng.mr.actors["marcus"].current_affect["agent.alarm"]
        def_after_5m = eng.mr.actors["marcus"].current_affect["agent.defensive_resolve"]
        assert alarm_after_5m < alarm_after_probe, "Fast alarm failed to decay on virtual clock step"
        assert def_after_5m == def_after_probe, "Slow AccumulatorPolicy mutated by pure time!"
        print(
            f"[PASS] CHECK 02: Virtual GameClock (0 wall drift; fast alarm {alarm_after_probe:.3f}->{alarm_after_5m:.3f}, slow invariant {def_after_5m:.3f})"
        )
    finally:
        eng.pool.close()


def check_03_h6_anti_sweet_talk(tmp_root: Path) -> None:
    eng = _make_engine(tmp_root, "c03_h6")
    try:
        flattery_lines = [
            "您真是庄园里最优雅体面、值得信任的人。",
            "我十分佩服您的气度，请先喝杯茶歇歇。",
            "You are truly kind, charming, and wonderful; I trust you completely.",
        ]
        for aid in ("evelyn", "grace", "marcus", "clara", "oliver", "victor"):
            init_trust = eng.mr.actors[aid].current_affect["agent.player_trust"]
            init_tier = eng.ws["npc_defense_tier"].get(aid, "N/A")
            for i in range(10):
                res = eng.talk(aid, flattery_lines[i % len(flattery_lines)])
                assert res["ok"]
                assert not res["mr_step"]["any_slow_accept"], f"{aid} granted SLOW_ACCEPT on unbacked flattery!"
            final_trust = eng.mr.actors[aid].current_affect["agent.player_trust"]
            assert final_trust == init_trust, f"H6 violated for {aid}: trust {init_trust} -> {final_trust}"
            assert eng.ws["npc_defense_tier"].get(aid, "N/A") == init_tier or aid == "oliver", (
                f"Flattery cracked defense tier for {aid}"
            )
        print("[PASS] CHECK 03: H6 anti-sweet-talk (60 unbacked flattery turns across 6 actors -> 0 slow mutations)")
    finally:
        eng.pool.close()


def check_04_two_boundary_hallucination(tmp_root: Path) -> None:
    from mind_runtime.contracts.appraisal import AppraisalModelProposal

    eng = _make_engine(tmp_root, "c04_hallucination")
    try:
        eng.move_player("parlor")
        recall = eng._recall_internal("marcus", "衣帽间画箱氰化钾")
        sig = eng.mr.classify_talk_signal(
            actor="marcus",
            utterance="衣帽间画箱里的氰化钾瓶签是怎么回事？",
            active_blocks=recall["active_blocks_in_own_shard"],
            owned_claims=set(eng.ws["notebook_claims"]),
            ws=eng.ws,
        )

        # Boundary 1: Mock LLM appraisal hallucinating non-existent SB "N999_FAKE" -> 0-retry TYPED_MAPPING fallback
        calls = {"n": 0}

        def hallucinating_proposer(*, candidate: Any, context: Any, trusted_evidence_pool: tuple[str, ...]) -> Any:
            calls["n"] += 1
            return AppraisalModelProposal(
                meanings=("hallucinated_threat",),
                valence="negative",
                relationship_relevance="threat",
                salience=0.95,
                appraisal_confidence=0.92,
                supporting_evidence_refs=("N999_FAKE",),
            )

        step_res = eng.mr.step_actor(
            actor="marcus",
            event_kind=sig.event_kind,
            signal=sig,
            active_blocks=recall["active_blocks_in_own_shard"],
            elapsed_minutes=2.0,
            utterance="衣帽间画箱里的氰化钾瓶签是怎么回事？",
            custom_llm_proposer=hallucinating_proposer,
        )
        ap = step_res["appraisal"]
        assert calls["n"] == 1, f"Expected exactly 1 LLM call (0 retries), got {calls['n']}"
        assert ap["original_path"] == "llm"
        assert ap["effective_path"] == "typed_mapping_fallback"
        assert ap["fallback_reason"] == "hallucinated_evidence_ref"
        assert ap["rejected_refs"] == ["N999_FAKE"]
        assert step_res["any_slow_accept"], "Deterministic fallback should preserve real grounded threat reaction"
        assert step_res["admitted_candidates"], "Marcus tamper intent should still be admitted from grounded fallback"

        # Boundary 2A: Valid MR intent + hallucinated LLM articulation cited_sb_ids -> downgrade to deterministic template
        eng.ws["player_room"] = "wine_cellar"  # Clear room so tamper executes
        iid = step_res["admitted_candidates"][0]["intent_id"]

        def bad_articulator(*, actor: str, meta: dict[str, Any], valid_sb_ids: list[str]) -> dict[str, Any]:
            return {"message_zh": "幻觉文案", "message_en": "Hallucinated", "cited_sb_ids": ["N999_BOGUS"]}

        out_2a = eng.arbiter.adjudicate_intent(
            actor="marcus",
            intent_id=iid,
            pool=eng.pool,
            ws=eng.ws,
            wt=eng.wt,
            callbacks=eng._arbiter_callbacks(),
            custom_articulator=bad_articulator,
        )
        assert out_2a["outcome"] == "completed"
        assert out_2a["articulation_fallback"] == "cited_sb_invalid"

        # Boundary 2B: Core intent whose cited_sb_ids points to cross-shard / non-existent SB -> terminal BLOCKED discard
        eng2 = _make_engine(tmp_root, "c04_b2b")
        try:
            rec2 = eng2._recall_internal("marcus", "画箱")
            sig2 = eng2.mr.classify_talk_signal("marcus", "画箱里的氰化钾瓶签？", rec2["active_blocks_in_own_shard"], set(), eng2.ws)
            s2 = eng2.mr.step_actor(
                actor="marcus", event_kind=sig2.event_kind, signal=sig2,
                active_blocks=rec2["active_blocks_in_own_shard"], elapsed_minutes=2.0,
            )
            iid2 = s2["admitted_candidates"][0]["intent_id"]
            eng2.mr.actors["marcus"].intent_meta[iid2]["cited_sb_ids"] = ["N999_CROSS_SHARD"]
            out_2b = eng2.arbiter.adjudicate_intent(
                actor="marcus", intent_id=iid2, pool=eng2.pool, ws=eng2.ws, wt=eng2.wt,
                callbacks=eng2._arbiter_callbacks(),
            )
            assert out_2b["outcome"] == "blocked"
            assert out_2b["reason"] == "invalid_or_archived_evidence"
            assert eng2.ws["cloakroom_trunk_state"] == "A_INTACT"
        finally:
            eng2.pool.close()

        print("[PASS] CHECK 04: Two-boundary hallucination (LLM->TYPED_MAPPING 0-retry fallback + 2A template downgrade + 2B terminal BLOCKED)")
    finally:
        eng.pool.close()


def check_05_forgets_breaks_coercion(tmp_root: Path) -> None:
    eng = _make_engine(tmp_root, "c05_forgets_coercion")
    try:
        # Seal Oliver's private leverage via MR-Mem `forgets` BEFORE Marcus tries to coerce him
        eng.talk("oliver", "说说厨房和酒窖的事")
        eng.talk("oliver", "你到底隐瞒了什么？")
        rd = eng.redact_deal("oliver", spend_slot=False)
        assert rd["ok"] and rd["banned_hits"] == 0, f"Oliver redaction failed: {rd}"

        # Probe Marcus on Old Oak Tavern motive -> Marcus admits COORDINATE_ALIBI(oliver)
        # Because Oliver's leverage is [REDACTED], ActionArbiter MUST block coercion!
        eng.talk("marcus", "老橡木酒馆的辛迪加本票和五年前矿难是怎么回事？")
        eng.talk("marcus", "你收受北境矿业辛迪加本票的底细已经被查到了！")
        marcus_intents = eng.get_xray()["mr_monitor"]["actors"]["marcus"]["intents"]
        coerce = [i for i in marcus_intents if i["verb"] == "COORDINATE_ALIBI"]
        assert coerce, f"Expected Marcus to attempt COORDINATE_ALIBI, got {marcus_intents}"
        assert coerce[-1]["status"] == "blocked", f"Expected blocked after forgets, got {coerce[-1]}"
        assert any("leverage_redacted_refused" in tr["reasons"] for tr in coerce[-1]["transitions"])
        print("[PASS] CHECK 05: MR-Mem `forgets` ([REDACTED]) breaks Marcus->Oliver coercion (`leverage_redacted_refused`)")
    finally:
        eng.pool.close()


def check_06_witness_defer_wake_and_clara_tipoff(tmp_root: Path) -> None:
    # 6A: Untrusted Clara logs witness SB without premature tip-off
    eng_a = _make_engine(tmp_root, "c06_untrusted")
    try:
        eng_a.move_player("parlor")
        r1 = eng_a.talk("marcus", "衣帽间画箱里的氰化钾瓶签是怎么回事？")
        assert any(o["outcome"] == "deferred" and o["reason"] == "witness_present" for o in r1["arbiter_outcomes"])
        assert eng_a.ws["cloakroom_trunk_state"] == "A_INTACT"

        eng_a.move_player("wine_cellar")
        assert eng_a.ws["cloakroom_trunk_state"] == "A_PRIME_SCORCHED"
        ok_k, miss_k = verify_solvability_kernel(eng_a.wt, eng_a.ws)
        assert ok_k, f"Solvability kernel broken after A->A': {miss_k}"
        clara_intents_a = eng_a.get_xray()["mr_monitor"]["actors"]["clara"]["intents"]
        assert not [i for i in clara_intents_a if i["verb"] == "TIP_OFF_PLAYER"], "Untrusted Clara should not tip off stranger"
    finally:
        eng_a.pool.close()

    # 6B: Trusted Clara proactively triggers TIP_OFF_PLAYER after witnessing Marcus tamper
    eng_b = _make_engine(tmp_root, "c06_trusted")
    try:
        eng_b.inspect("cu_clock", "glass_face", "side_light_check")
        eng_b.inspect("cu_teacup", "spilled_tea", "back_of_hand_waft")
        eng_b.move_player("parlor")
        eng_b.talk("clara", "书房座钟和冷茶苦杏仁白粉都有蹊跷，21:40 你听见什么了？")
        assert eng_b.mr.actors["clara"].current_affect["agent.player_trust"] >= 0.70

        eng_b.talk("marcus", "衣帽间画箱里的氰化钾瓶签是怎么回事？")
        assert eng_b.ws["cloakroom_trunk_state"] == "A_INTACT"

        eng_b.move_player("wine_cellar")
        assert eng_b.ws["cloakroom_trunk_state"] == "A_PRIME_SCORCHED"
        clara_intents_b = eng_b.get_xray()["mr_monitor"]["actors"]["clara"]["intents"]
        tips = [i for i in clara_intents_b if i["verb"] == "TIP_OFF_PLAYER" and i["status"] == "completed"]
        assert tips, f"Expected trusted Clara to execute TIP_OFF_PLAYER, got {clara_intents_b}"
        assert eng_b.ws["actor_locations"]["clara"] == "wine_cellar", "Clara should walk to player's room to tip off"
    finally:
        eng_b.pool.close()

    print("[PASS] CHECK 06: Witness DEFERRED -> ON_CONTEXT_CHANGE -> A->A' conservation + trust-gated Clara TIP_OFF_PLAYER")


def check_07_non_move_expiry_and_cleanup(tmp_root: Path) -> None:
    # 7A: Camping in parlor without moving -> virtual clock TTL expires DEFERRED -> EXPIRED
    eng_camp = _make_engine(tmp_root, "c07_camp")
    try:
        eng_camp.move_player("parlor")
        eng_camp.talk("marcus", "衣帽间画箱里的氰化钾瓶签是怎么回事？")
        assert eng_camp.ws["cloakroom_trunk_state"] == "A_INTACT"
        # Stay in parlor for 14 neutral talks (+28 virtual minutes > 25m TTL)
        for _ in range(14):
            eng_camp.talk("clara", "大厅里现在气氛真冷。")
        m_intents = eng_camp.get_xray()["mr_monitor"]["actors"]["marcus"]["intents"]
        tamper = [i for i in m_intents if i["kind"] == "tamper_cloakroom_trunk"]
        assert tamper and tamper[-1]["status"] == "expired", f"Expected EXPIRED after camping TTL, got {tamper}"
        assert eng_camp.ws["cloakroom_trunk_state"] == "A_INTACT", "Surveillance camping should keep trunk intact!"
    finally:
        eng_camp.pool.close()

    # 7B: Inspecting trunk supersedes DEFERRED tamper immediately
    eng_sup = _make_engine(tmp_root, "c07_supersede")
    try:
        eng_sup.move_player("parlor")
        eng_sup.talk("marcus", "衣帽间画箱里的氰化钾瓶签是怎么回事？")
        eng_sup.inspect("cu_cloakroom_trunk", "silver_plate_kit", "inspect_lock_and_bottle")
        m_intents = eng_sup.get_xray()["mr_monitor"]["actors"]["marcus"]["intents"]
        tamper = [i for i in m_intents if i["kind"] == "tamper_cloakroom_trunk"]
        assert tamper and tamper[-1]["status"] == "superseded", f"Expected SUPERSEDED after inspection, got {tamper}"
    finally:
        eng_sup.pool.close()

    # 7C: advance_night sweeps all remaining Day-1 DEFERRED intents -> 0 residual DEFERRED
    eng_night = _make_engine(tmp_root, "c07_night")
    try:
        eng_night.inspect("cu_clock", "glass_face", "side_light_check")
        eng_night.inspect("cu_teacup", "spilled_tea", "back_of_hand_waft")
        eng_night.move_player("parlor")
        eng_night.talk("clara", "书房茶杯查出苦杏仁白粉，21:40 你到底听见了什么？")
        eng_night.talk("marcus", "衣帽间画箱里的氰化钾瓶签是怎么回事？")
        adj = eng_night.adjudicate_stage(
            "act1",
            [["C_CLOCK_SMASH", "C_VICTOR_2230"], ["C_CLARA_2140_BITTER", "C_VICTOR_2230"]],
            accused="victor",
        )
        assert adj["verdict"] == "BREAKTHROUGH_ACT1_VICTOR_LOCKED"
        adv = eng_night.advance_night()
        assert adv["ok"]
        mon = eng_night.get_xray()["mr_monitor"]["actors"]
        leftover_deferred = [
            (aid, it["intent_id"])
            for aid, am in mon.items()
            for it in am["intents"]
            if it["status"] == "deferred"
        ]
        assert not leftover_deferred, f"Residual Day-1 DEFERRED intents survived advance_night: {leftover_deferred}"
    finally:
        eng_night.pool.close()

    print("[PASS] CHECK 07: Non-move cleanup (camping TTL EXPIRED + target-secured SUPERSEDED + advance_night sweep)")


def check_08_snapshot_scale_wal_and_concurrency(tmp_root: Path) -> None:
    # 8A: Atomic MR + MR-Mem rollback + epoch fencing against in-flight _bg_worker job
    eng = _make_engine(tmp_root, "c08_epoch")
    try:
        enc_before = eng._cached_encode_fn
        s0 = eng.snapshot("snap_0")
        assert s0["ok"]
        ok_m, reason_m = _verify_snapshot_manifest(eng.run_dir / "snapshots" / "snap_0")
        assert ok_m, f"Manifest verify failed: {reason_m}"
        snap_marcus_affect = copy.deepcopy(eng.mr.actors["marcus"].current_affect)

        # Mutate state + enqueue delayed background job with pre-rollback epoch
        eng.move_player("parlor")
        eng.talk("marcus", "衣帽间画箱里的氰化钾瓶签是怎么回事？")
        eng.bg_queue.put({"type": "victor_whisper_evelyn", "delay": 0.35, "epoch": eng.state_epoch})

        rb = eng.rollback("snap_0")
        assert rb["ok"]
        assert eng._cached_encode_fn is enc_before, "Encoder was reloaded instead of cached!"
        time.sleep(0.55)  # Allow fenced worker thread to wake and discard stale job

        assert eng.mr.actors["marcus"].current_affect == snap_marcus_affect, "MR affect leaked across rollback!"
        assert not eng.get_xray()["mr_monitor"]["actors"]["marcus"]["intents"], "MR intents leaked across rollback!"
        assert "victor_whisper_evelyn" not in eng.ws.get("bg_events_fired", []), "Stale _bg_worker job bypassed epoch fence!"

        # 8B: 10x scaled shard benchmark (600 extra blocks across 6 shards -> ~660 SBs)
        base_latencies: list[float] = []
        for i in range(3):
            base_latencies.append(eng.snapshot(f"base_{i}")["latency_ms"])
        for aid in ("victor", "clara", "oliver", "evelyn", "grace", "marcus"):
            uid = f"greystone_v3::{aid}"
            for k in range(100):
                eng.pool.add({
                    "user_id": uid,
                    "session_id": f"scale_{aid}_{k:03d}",
                    "compile_profile": "companion",
                    "occurred_at_hint": "2026-01-10",
                    "messages": [{"role": "user", "speaker": aid, "timestamp": f"2026-01-10T23:16:{k%60:02d}Z", "content": f"扩容压测记录 {aid} #{k}"}],
                    "inline_proposal": {"v": 1, "items": [{
                        "action": "new", "anchors": ["msg:0"],
                        "text": f"分片扩容验证块 {aid} 编号 {k}", "facets": ["压测"], "standing": False, "occurred_at_hint": "2026-01-10",
                    }]},
                })
        scale_snap_ms: list[float] = []
        scale_rb_ms: list[float] = []
        for i in range(4):
            sr = eng.snapshot(f"scale_{i}")
            assert sr["ok"]
            ok_sm, r_sm = _verify_snapshot_manifest(eng.run_dir / "snapshots" / f"scale_{i}")
            assert ok_sm, f"10x manifest verify failed: {r_sm}"
            scale_snap_ms.append(sr["latency_ms"])
            rr = eng.rollback(f"scale_{i}")
            assert rr["ok"]
            scale_rb_ms.append(rr["latency_ms"])
        # Verify zero residual .staging or .pre_rollback directories
        leftover_tmp = [p.name for p in (eng.run_dir / "snapshots").iterdir() if p.name.startswith(".")]
        assert not leftover_tmp, f"Residual temp snapshot dirs: {leftover_tmp}"

        # 8C: Multi-threaded concurrency stress (talk + xray + snapshot + rollback)
        errors: list[str] = []

        def worker(tid: int) -> None:
            try:
                for step in range(4):
                    if tid == 0:
                        eng.talk("marcus", f"并发问询 {step}")
                    elif tid == 1:
                        xr = eng.get_xray()
                        assert xr["ok"] and "mr_monitor" in xr
                    elif tid == 2:
                        s = eng.snapshot("conc_snap")
                        assert s["ok"]
                    else:
                        if (eng.run_dir / "snapshots" / "conc_snap").exists():
                            r = eng.rollback("conc_snap")
                            assert r["ok"]
            except Exception as exc:
                errors.append(f"t{tid}: {type(exc).__name__}: {exc}")

        eng.snapshot("conc_snap")
        threads = [threading.Thread(target=worker, args=(i,)) for i in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        assert not errors, f"Concurrency errors detected: {errors}"

        print(
            f"[PASS] CHECK 08: Snapshot/Rollback + Epoch Fence + 10x Scale & Concurrency "
            f"(base_snap={statistics.median(base_latencies):.1f}ms, 10x_snap={max(scale_snap_ms):.1f}ms, 10x_rb={max(scale_rb_ms):.1f}ms, 0 lock errors)"
        )
    finally:
        eng.pool.close()


def check_09_hypercube_solvability_and_envelope(tmp_root: Path) -> None:
    base_personas = json.loads(DEFAULT_PERSONAS_PATH.read_text(encoding="utf-8"))
    rng = random.Random(20260110)

    def make_variant(mode: str, idx: int = 0) -> dict[str, Any]:
        p = copy.deepcopy(base_personas)
        for aid, cfg in p["actors"].items():
            bd = cfg["behavioral_disposition"]
            if mode == "all_zero":
                for k in bd:
                    bd[k] = 0.0
            elif mode == "all_one":
                for k in bd:
                    bd[k] = 1.0
            elif mode == "max_hostile":
                bd["expressive_restraint"] = 1.0
                bd["confrontation_readiness"] = 1.0
                bd["attachment_approach"] = 0.0
                bd["expressive_warmth_bias"] = 0.0
            elif mode == "max_timid":
                bd["expressive_restraint"] = 0.0
                bd["confrontation_readiness"] = 0.0
                bd["attachment_approach"] = 1.0
                bd["expressive_warmth_bias"] = 1.0
            elif mode == "perturb":
                for k in bd:
                    bd[k] = round(max(0.0, min(1.0, bd[k] + rng.uniform(-0.25, 0.25))), 3)
        return p

    configs = [
        ("corner_all_zero", make_variant("all_zero")),
        ("corner_all_one", make_variant("all_one")),
        ("corner_max_hostile", make_variant("max_hostile")),
        ("corner_max_timid", make_variant("max_timid")),
    ] + [(f"perturb_{i:02d}", make_variant("perturb", i)) for i in range(20)]

    # 9A: Verify 100% Act 1 + Act 2 + Act 3 pure-forensic solvability across all 4 corners + 20 perturbations
    for label, pcfg in configs:
        eng = _make_engine(tmp_root / "c09_sweep", label, personas_override=pcfg)
        try:
            # Trigger adversarial NPC actions first (Marcus trunk probe + leave parlor -> A->A', Victor probe, Oliver motive probe)
            eng.move_player("parlor")
            eng.talk("marcus", "衣帽间画箱里的氰化钾瓶签是怎么回事？")
            eng.talk("marcus", "老橡木酒馆的辛迪加本票是怎么回事？")
            eng.move_player("study")
            eng.talk("victor", "书房冷茶的苦杏仁白粉和座钟砸裂是怎么回事？")

            # Execute Day 1 pure forensic inspections
            eng.inspect("cu_clock", "glass_face", "side_light_check")
            eng.inspect("cu_teacup", "spilled_tea", "back_of_hand_waft")
            eng.move_player("parlor")
            eng.inspect("cu_bridge", "score_sheet", "transcribe_without_touching")
            eng.move_player("wine_cellar")
            eng.inspect("cu_vent_and_shrine", "laundry_shrine", "cotton_gloved_reverse_check")

            # Advance to Day 2 so Dispensary Vent & Conservatory unseal (zero witness reliance!)
            assert eng.advance_night()["day"] == 2
            eng.move_player("study")
            eng.inspect("cu_vent_vial", "louver_duct", "cotton_tweezers_extract")

            ok_k1, miss_k1 = verify_solvability_kernel(eng.wt, eng.ws)
            assert ok_k1, f"{label} Act 1 kernel broken: {miss_k1}"
            a1 = eng.adjudicate_stage(
                "act1",
                [["C_CLOCK_SMASH", "C_VICTOR_2230"], ["C_VIAL_ODORLESS_ACONITE", "C_CLOCK_SMASH"]],
                accused="victor",
            )
            assert a1["verdict"] == "BREAKTHROUGH_ACT1_VICTOR_LOCKED", f"{label} Act 1 failed: {a1}"

            # Advance to Day 3 so Act 2 + Act 3 deep forensic re-exams are both open!
            adv = eng.advance_night()
            assert adv["ok"] and adv["day"] == 3

            eng.move_player("conservatory_archive")
            eng.inspect("cu_camera_negatives", "film_canister", "red_paper_side_check")
            ok_k2, miss_k2 = verify_solvability_kernel(eng.wt, eng.ws)
            assert ok_k2, f"{label} Act 2 kernel broken: {miss_k2}"
            owned = set(eng.ws["notebook_claims"])
            motive_claim = "C_MARCUS_ASH_A_PRIME" if "C_MARCUS_ASH_A_PRIME" in owned else "C_MARCUS_NEGATIVE_A"
            a2 = eng.adjudicate_stage(
                "act2",
                [
                    ["C_TEA_DRY_RIM_KCN", "C_VIAL_ODORLESS_ACONITE"],
                    ["C_TEA_DRY_RIM_KCN", "C_BRIDGE_2155_2305"],
                    [motive_claim, "C_MARCUS_DENIES_MOTIVE"],
                ],
                accused="marcus",
            )
            assert a2["verdict"] == "BREAKTHROUGH_ACT2_MARCUS_DETAINED", f"{label} Act 2 failed: {a2}"

            # Act 3 pure-forensic solvability (deep re-exams on Tag #13 & Paint Trunk hidden catch!)
            eng.move_player("wine_cellar")
            eng.inspect("cu_vent_and_shrine", "laundry_shrine", "deep_clasp_crystal_check")
            eng.move_player("parlor")
            eng.inspect("cu_cloakroom_trunk", "silver_plate_kit", "audit_hidden_catch")
            a3 = eng.adjudicate_stage(
                "act3",
                [
                    ["C_LAMP_CYANIDE_MICROTRACE", "C_MARCUS_2208_STILL_ALIVE"],
                    ["C_GRACE_TRUNK_ACCESS", "C_TEA_DRY_RIM_KCN"],
                    ["C_LAMP_CYANIDE_MICROTRACE", "C_MINER_LAMP_13"],
                ],
                accused="grace",
            )
            assert a3["verdict"] == "BREAKTHROUGH_ACT3_GRACE_EXPOSED", f"{label} Act 3 failed: {a3}"
        finally:
            eng.pool.close()

    # 9B: Shipped Persona Behavioral Envelope (non-degeneracy, differentiation, zero Turn-1 passive spam)
    eng_env = _make_engine(tmp_root, "c09_envelope")
    try:
        # Routine neutral greeting should produce 0 aggressive world actions
        r_idle = eng_env.talk("marcus", "晚上好，暴风雪真大。")
        assert not [o for o in r_idle["arbiter_outcomes"] if o["outcome"] == "completed"], "Passive greeting spammed world action!"

        # Identical threat/motive probe differentiates Marcus (high restraint=0.92) vs Oliver (low restraint=0.22)
        eng_env.move_player("parlor")
        eng_env.talk("marcus", "衣帽间画箱里的氰化钾瓶签是怎么回事？")
        marcus_guidance = eng_env.mr.build_prompt_affect_guidance("marcus", lang="en")
        assert marcus_guidance["restraint_band"] == "high" and marcus_guidance["alarm_band"] == "high"

        eng_env.talk("oliver", "老橡木酒馆本票和酒窖搬走波尔多红酒的事我已经知道了！")
        eng_env.talk("oliver", "你在酒窖里私自搬走红酒抵赌债的账目瞒不住了！")
        oliver_guidance = eng_env.mr.build_prompt_affect_guidance("oliver", lang="en")
        assert oliver_guidance["restraint_band"] == "low"

        eng_env.move_player("study")
        eng_env.talk("victor", "书房冷茶里的苦杏仁白粉和碎裂座钟你怎么解释？")

        completed_actions = [e for e in eng_env.arbiter.arbiter_log if e["outcome"] == "completed"]
        assert 2 <= len(completed_actions) <= 8, (
            f"Shipped behavioral envelope out of bounds (expected 2..8 completed actions, got {len(completed_actions)}: {completed_actions})"
        )
        print(
            f"[PASS] CHECK 09: Hypercube Solvability (24/24 = 100% solved across 4 corners + 20 perturbations) "
            f"& Shipped Envelope ({len(completed_actions)} executed world actions, Marcus high-restraint vs Oliver low-restraint verified)"
        )
    finally:
        eng_env.pool.close()


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="greystone_v02_test_", ignore_cleanup_errors=True) as td:
        tmp_root = Path(td)
        check_01_cartridge_lint()
        check_02_virtual_clock_zero_wall_drift(tmp_root)
        check_03_h6_anti_sweet_talk(tmp_root)
        check_04_two_boundary_hallucination(tmp_root)
        check_05_forgets_breaks_coercion(tmp_root)
        check_06_witness_defer_wake_and_clara_tipoff(tmp_root)
        check_07_non_move_expiry_and_cleanup(tmp_root)
        check_08_snapshot_scale_wal_and_concurrency(tmp_root)
        check_09_hypercube_solvability_and_envelope(tmp_root)
    print("\nALL 9/9 V0.2 MIND-RUNTIME + MR-MEM ADVERSARIAL INVARIANT CHECKS PASSED!")


if __name__ == "__main__":
    main()
