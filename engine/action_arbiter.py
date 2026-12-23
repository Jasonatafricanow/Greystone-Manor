#!/usr/bin/env python3
"""Deterministic ActionArbiter & Solvability Conservation Guard for Greystone Manor v0.2.

Enforces the strict boundary between Mind-Runtime cognitive Intents (desires,
never permissions) and deterministic Game Harness physics + MR-Mem isolation:
  - Legal IntentLifecycleService transitions (`DEFERRED` for witness blocks vs terminal `BLOCKED`)
  - Two-boundary `cited_sb_ids` verification (articulation fallback vs hard `BLOCKED` discard)
  - Witness-presence deferral -> `ON_CONTEXT_CHANGE` wake -> `max_reconsiderations` / TTL `EXPIRED`
  - Continuous cause/target/`forgets` invalidation -> `SUPERSEDED`
  - `A -> A'` forensic conservation + Pure-Forensic Solvability Kernel invariance
"""
from __future__ import annotations

import json
import urllib.request
from typing import Any

from mr_bridge import ClassifiedSignal, GreystoneMRBridge


def _collect_reachable_forensic_claims(wt: dict[str, Any], ws: dict[str, Any]) -> set[str]:
    """Compute all claims reachable purely from physical forensic close-ups + guaranteed openings."""
    reachable: set[str] = set(ws.get("notebook_claims") or [])
    # Guaranteed Act 1 opening + Act 2 opening claims
    reachable.add("C_VICTOR_2230")
    reachable.add("C_MARCUS_DENIES_MOTIVE")
    reachable.add("C_VICTOR_0315_ACONITE_ROAR")
    for _tid, f in (wt.get("forensics") or {}).items():
        flag_k = f.get("supports_a_prime_flag")
        is_ap = bool(flag_k and str(ws.get(flag_k, "")).startswith("A_PRIME"))
        for _zid, z in (f.get("zones") or {}).items():
            for _mid, m in (z.get("methods") or {}).items():
                cid = m.get("claim_id_a_prime") if (is_ap and m.get("claim_id_a_prime")) else m.get("claim_id")
                if cid:
                    reachable.add(cid)
    return reachable


def verify_solvability_kernel(wt: dict[str, Any], ws: dict[str, Any]) -> tuple[bool, list[str]]:
    """Verify Act 1 & Act 2 contradiction pillars retain >=1 reachable pure-forensic pair."""
    reachable = _collect_reachable_forensic_claims(wt, ws)
    missing: list[str] = []
    for stage_key in ("act1_contradiction_pillars", "act2_contradiction_pillars"):
        pillars = (wt.get("rules") or {}).get(stage_key) or {}
        for pname, pairs in pillars.items():
            if not any(set(pair).issubset(reachable) for pair in pairs):
                missing.append(f"{stage_key}.{pname}")
    return (len(missing) == 0, missing)


class ActionArbiter:
    """Adjudicates Mind-Runtime Intents into legal world & MR-Mem consequences."""

    def __init__(self, bridge: GreystoneMRBridge, tenant_prefix: str = "greystone_v3") -> None:
        self.bridge = bridge
        self.tenant_prefix = tenant_prefix
        self.arbiter_log: list[dict[str, Any]] = []

    def _active_sb_map(self, pool: Any, actor: str) -> dict[str, Any]:
        uid = f"{self.tenant_prefix}::{actor}"
        with pool.lease(uid) as svc:
            return {
                b.global_id: b
                for b in svc.runtime.store.blocks
                if b.lifecycle == "active"
            }

    def _has_active_private_leverage(self, pool: Any, actor: str) -> bool:
        active = self._active_sb_map(pool, actor)
        return any("私罪把柄" in set(getattr(b, "facets", []) or []) for b in active.values())

    def _actor_is_detained(self, ws: dict[str, Any], actor: str) -> bool:
        if actor == "victor" and ws.get("act1_victor_broken"):
            return True
        if actor == "marcus" and ws.get("day2_reckoning_done"):
            return True
        return False

    def _optional_llm_articulate(
        self,
        *,
        actor: str,
        meta: dict[str, Any],
        valid_sb_ids: list[str],
        llm_config: dict[str, Any] | None,
        custom_articulator: Any | None = None,
    ) -> tuple[str, str, str | None]:
        """Optional local LLM phrasing for woken intents; falls back cleanly on invalid cited_sb_ids."""
        default_zh = str(meta.get("message_zh") or "")
        default_en = str(meta.get("message_en") or default_zh)
        if custom_articulator is None and not (llm_config or {}).get("enabled"):
            return default_zh, default_en, None

        try:
            if custom_articulator is not None:
                parsed = custom_articulator(actor=actor, meta=meta, valid_sb_ids=valid_sb_ids)
            else:
                url = str((llm_config or {}).get("base_url") or "").strip()
                if not (url.startswith("http://127.0.0.1") or url.startswith("http://localhost")):
                    return default_zh, default_en, None
                payload = {
                    "model": (llm_config or {}).get("model", "qwen2.5:7b"),
                    "temperature": 0.2,
                    "max_tokens": 120,
                    "messages": [
                        {
                            "role": "system",
                            "content": (
                                "You are articulating a brief 1920s detective-story covert NPC action message. "
                                "Return ONE JSON object: {\"message_zh\": str, \"message_en\": str, \"cited_sb_ids\": list[str]}. "
                                "cited_sb_ids MUST be a non-empty subset of allowed_sb_ids."
                            ),
                        },
                        {
                            "role": "user",
                            "content": json.dumps(
                                {
                                    "actor": actor,
                                    "verb": meta.get("verb"),
                                    "target_actor": meta.get("target_actor"),
                                    "allowed_sb_ids": valid_sb_ids,
                                    "baseline_zh": default_zh,
                                    "baseline_en": default_en,
                                },
                                ensure_ascii=False,
                            ),
                        },
                    ],
                }
                req = urllib.request.Request(
                    url,
                    data=json.dumps(payload).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=8.0) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                txt = str(data["choices"][0]["message"]["content"])
                s, e = txt.find("{"), txt.rfind("}")
                if s == -1 or e <= s:
                    return default_zh, default_en, "articulation_json_invalid"
                parsed = json.loads(txt[s : e + 1])

            cited = [str(x) for x in (parsed.get("cited_sb_ids") or [])]
            valid_set = set(valid_sb_ids)
            # Boundary 2A: LLM articulation cited invalid/non-existent SB while core intent cause_refs are valid -> downgrade!
            if not cited or any(c not in valid_set for c in cited):
                return default_zh, default_en, "cited_sb_invalid"
            msg_zh = str(parsed.get("message_zh") or "").strip() or default_zh
            msg_en = str(parsed.get("message_en") or "").strip() or default_en
            return msg_zh[:160], msg_en[:240], None
        except Exception:
            return default_zh, default_en, "articulation_provider_error"

    def _check_invalidation_reason(
        self,
        actor: str,
        meta: dict[str, Any],
        ws: dict[str, Any],
        active_sbs: dict[str, Any],
    ) -> str | None:
        """Continuous invalidation check for DEFERRED intents (DEFERRED -> SUPERSEDED)."""
        if self._actor_is_detained(ws, actor):
            return "actor_detained"
        verb = meta.get("verb")
        if verb == "TAMPER_EVIDENCE" and meta.get("target_evidence") == "cloakroom_trunk":
            owned = set(ws.get("notebook_claims") or [])
            if ws.get("cloakroom_trunk_state") != "A_INTACT":
                return "target_already_transformed"
            if "C_EVELYN_TRUNK_STOLEN" in owned:
                return "target_already_secured"
        if verb == "OFFER_COOPERATION":
            cid = meta.get("offer_claim_id")
            if cid and cid in set(ws.get("notebook_claims") or []):
                return "claim_already_owned"
        cited = list(meta.get("cited_sb_ids") or [])
        if cited and any(cid not in active_sbs for cid in cited):
            return "cause_forgotten_or_archived"
        return None

    def sweep_invalidated_and_expired(
        self,
        *,
        pool: Any,
        ws: dict[str, Any],
    ) -> list[dict[str, Any]]:
        """Run virtual-clock expiry + continuous cause/target invalidation across all 6 actors."""
        from mind_runtime.contracts import IntentStatus

        now = self.bridge.clock.now()
        events: list[dict[str, Any]] = []
        for aid, inst in self.bridge.actors.items():
            # 1. Virtual-clock TTL expiry via upstream IntentScheduler.tick()
            before_exp = {
                i.intent_id
                for i in inst.intent_backend.current(inst.scope)
                if i.status is IntentStatus.EXPIRED
            }
            inst.intent_scheduler.tick(inst.scope, now)
            for cur in inst.intent_backend.current(inst.scope):
                if cur.status is IntentStatus.EXPIRED and cur.intent_id not in before_exp:
                    events.append({"actor": aid, "intent_id": cur.intent_id, "outcome": "expired", "reason": "scheduler_expired"})

            # 2. Cause / target / detention / forgets invalidation -> SUPERSEDED
            active_sbs = self._active_sb_map(pool, aid)
            for cur in inst.intent_backend.current(inst.scope):
                if cur.status not in (IntentStatus.CANDIDATE, IntentStatus.DEFERRED):
                    continue
                meta = inst.intent_meta.get(cur.intent_id, {})
                reason = self._check_invalidation_reason(aid, meta, ws, active_sbs)
                if reason:
                    inst.intent_lifecycle.transition(
                        inst.scope,
                        cur.intent_id,
                        IntentStatus.SUPERSEDED,
                        (reason,),
                        now,
                        f"invalidate-{cur.intent_id}-v{cur.sync.version}-{reason}",
                    )
                    events.append({"actor": aid, "intent_id": cur.intent_id, "outcome": "superseded", "reason": reason})
        return events

    def wake_on_context_change(
        self,
        *,
        reason: str,
        pool: Any,
        ws: dict[str, Any],
        wt: dict[str, Any],
        callbacks: dict[str, Any],
        llm_config: dict[str, Any] | None = None,
        custom_articulator: Any | None = None,
        depth: int = 0,
    ) -> list[dict[str, Any]]:
        """Re-wake DEFERRED(ON_CONTEXT_CHANGE) intents across actors and adjudicate them."""
        from mind_runtime.contracts import IntentStatus, ReconsiderationPolicy

        if depth > 2:
            return []
        outcomes = self.sweep_invalidated_and_expired(pool=pool, ws=ws)
        now = self.bridge.clock.now()
        for aid, inst in self.bridge.actors.items():
            for cur in inst.intent_backend.current(inst.scope):
                if (
                    cur.status is IntentStatus.DEFERRED
                    and cur.reconsideration_policy is ReconsiderationPolicy.ON_CONTEXT_CHANGE
                ):
                    woken = inst.intent_lifecycle.transition(
                        inst.scope,
                        cur.intent_id,
                        IntentStatus.CANDIDATE,
                        (f"context_change:{reason}",),
                        now,
                        f"wake-{cur.intent_id}-v{cur.sync.version}-{reason}",
                    )
                    res = self.adjudicate_intent(
                        actor=aid,
                        intent_id=woken.intent_id,
                        pool=pool,
                        ws=ws,
                        wt=wt,
                        callbacks=callbacks,
                        llm_config=llm_config,
                        custom_articulator=custom_articulator,
                        depth=depth,
                    )
                    outcomes.append(res)
        return outcomes

    def adjudicate_all_candidates(
        self,
        *,
        actor: str,
        pool: Any,
        ws: dict[str, Any],
        wt: dict[str, Any],
        callbacks: dict[str, Any],
        llm_config: dict[str, Any] | None = None,
        custom_articulator: Any | None = None,
        depth: int = 0,
    ) -> list[dict[str, Any]]:
        """Adjudicate every current CANDIDATE intent for one actor."""
        from mind_runtime.contracts import IntentStatus

        inst = self.bridge.actors[actor]
        results: list[dict[str, Any]] = []
        for cur in inst.intent_backend.current(inst.scope):
            if cur.status is IntentStatus.CANDIDATE:
                results.append(
                    self.adjudicate_intent(
                        actor=actor,
                        intent_id=cur.intent_id,
                        pool=pool,
                        ws=ws,
                        wt=wt,
                        callbacks=callbacks,
                        llm_config=llm_config,
                        custom_articulator=custom_articulator,
                        depth=depth,
                    )
                )
        return results

    def adjudicate_intent(
        self,
        *,
        actor: str,
        intent_id: str,
        pool: Any,
        ws: dict[str, Any],
        wt: dict[str, Any],
        callbacks: dict[str, Any],
        llm_config: dict[str, Any] | None = None,
        custom_articulator: Any | None = None,
        depth: int = 0,
    ) -> dict[str, Any]:
        """Adjudicate one CANDIDATE intent under strict MR-Mem + physical + solvability invariants."""
        from mind_runtime.contracts import IntentStatus

        inst = self.bridge.actors[actor]
        now = self.bridge.clock.now()
        ts = now.strftime("%Y-%m-%dT%H:%M:%SZ")
        cur = next((i for i in inst.intent_backend.current(inst.scope) if i.intent_id == intent_id), None)
        if cur is None or cur.status is not IntentStatus.CANDIDATE:
            return {"actor": actor, "intent_id": intent_id, "outcome": "skipped", "reason": "not_candidate"}

        meta = inst.intent_meta.get(intent_id, {})
        verb = str(meta.get("verb") or "HOLD_STEADY")
        active_sbs = self._active_sb_map(pool, actor)

        # ---- 1. Hard detention guard ----
        if self._actor_is_detained(ws, actor) and verb != "HOLD_STEADY":
            inst.intent_lifecycle.transition(
                inst.scope, intent_id, IntentStatus.BLOCKED, ("actor_detained",), now,
                f"block-detained-{intent_id}-v{cur.sync.version}",
            )
            return self._record(actor, intent_id, verb, "blocked", "actor_detained")

        # ---- 2. Boundary 2B: Strict active own-shard cited_sb_ids grounding ----
        cited_sb_ids = list(meta.get("cited_sb_ids") or [])
        if verb != "HOLD_STEADY":
            if not cited_sb_ids or any(sid not in active_sbs for sid in cited_sb_ids):
                inst.intent_lifecycle.transition(
                    inst.scope,
                    intent_id,
                    IntentStatus.BLOCKED,
                    ("invalid_or_archived_evidence",),
                    now,
                    f"block-evidence-{intent_id}-v{cur.sync.version}",
                )
                return self._record(actor, intent_id, verb, "blocked", "invalid_or_archived_evidence")

        # ---- 3. Target-already-obsolete check -> SUPERSEDED ----
        inv_reason = self._check_invalidation_reason(actor, meta, ws, active_sbs)
        if inv_reason:
            inst.intent_lifecycle.transition(
                inst.scope, intent_id, IntentStatus.SUPERSEDED, (inv_reason,), now,
                f"supersede-obsolete-{intent_id}-v{cur.sync.version}",
            )
            return self._record(actor, intent_id, verb, "superseded", inv_reason)

        # ---- 4. Verb-specific physical & epistemic gates ----
        log_fog = callbacks["log_fog"]
        push_toast = callbacks["push_toast"]
        grant_claims = callbacks["grant_claims"]
        write_sb = callbacks["write_sb"]

        if verb == "TAMPER_EVIDENCE":
            target_room = str(meta.get("target_room") or "parlor")
            player_present = ws.get("player_room") == target_room
            barton_guarding = target_room == "study"  # Deputy Barton guards stairs/study
            if player_present or barton_guarding:
                d_cnt = inst.defer_counts.get(intent_id, 0) + 1
                inst.defer_counts[intent_id] = d_cnt
                if d_cnt > inst.max_reconsiderations:
                    inst.intent_lifecycle.transition(
                        inst.scope, intent_id, IntentStatus.EXPIRED, ("reconsideration_cap_reached",), now,
                        f"expire-cap-{intent_id}-v{cur.sync.version}",
                    )
                    return self._record(actor, intent_id, verb, "expired", "reconsideration_cap_reached")
                inst.intent_lifecycle.transition(
                    inst.scope, intent_id, IntentStatus.DEFERRED, ("witness_present",), now,
                    f"defer-witness-{intent_id}-v{cur.sync.version}",
                )
                if d_cnt == 1:
                    write_sb(
                        actor=actor,
                        speaker=actor,
                        content="我想靠近衣帽间画箱处理瓶签，但公证人林登正在大厅注视，只得暂缓作罢。",
                        text="马库斯企图靠近衣帽间画箱毁证却因林登在场被迫暂缓并留待时机",
                        facets=["毁证受阻", "隐秘意图"],
                        standing=False,
                    )
                    cue_zh = "马库斯在衣帽架旁停顿了半步，迎上你的目光后唇角微扬，极自然地转身走回了壁炉边。"
                    cue_en = "Marcus pauses a half-step by the cloakroom rack, catches your glance, and smoothly turns back toward the hearth with a polite nod."
                    log_fog(ts, cue_zh, cue_en)
                    push_toast("衣帽间异动", cue_zh, "fog", "Movement by the Cloakroom", cue_en)
                return self._record(actor, intent_id, verb, "deferred", "witness_present")

            # Player left room -> verify A -> A' conservation keeps Solvability Kernel intact!
            sim_ws = dict(ws)
            sim_ws["cloakroom_trunk_state"] = "A_PRIME_SCORCHED"
            ok_kernel, missing_p = verify_solvability_kernel(wt, sim_ws)
            if not ok_kernel:
                inst.intent_lifecycle.transition(
                    inst.scope, intent_id, IntentStatus.BLOCKED, ("solvability_guard_reject",), now,
                    f"block-solv-{intent_id}-v{cur.sync.version}",
                )
                return self._record(actor, intent_id, verb, "blocked", f"solvability_guard:{missing_p}")

            msg_zh, msg_en, art_fb = self._optional_llm_articulate(
                actor=actor, meta=meta, valid_sb_ids=cited_sb_ids,
                llm_config=llm_config, custom_articulator=custom_articulator,
            )
            allowed = inst.intent_lifecycle.transition(
                inst.scope, intent_id, IntentStatus.ALLOWED, ("room_clear_conservation_ok",), now,
                f"allow-tamper-{intent_id}-v{cur.sync.version}",
            )
            ws["cloakroom_trunk_state"] = "A_PRIME_SCORCHED"
            if "tick_d1_slot2_trunk_label" not in ws.get("world_ticks_fired", []):
                ws.setdefault("world_ticks_fired", []).append("tick_d1_slot2_trunk_label")
            write_sb(
                actor=actor,
                speaker=actor,
                content=msg_zh,
                text="马库斯趁大厅无人注视刮除画箱氰化钾瓶签投入壁炉暗火但锁扣留下深色羊绒纤维与炉灰焦纸",
                facets=["毁证动作", "借钟补刀真迹"],
                standing=True,
            )
            fog_zh = "一楼壁炉火光突然蹿亮一瞬，空气里飘过一丝烫金厚纸被匆匆投入火舌的焦糊味，旋即被人用火钳压进了炉灰里。"
            fog_en = "Flames in the ground-floor hearth flare suddenly; a sharp scorch of heavy gilt paper drifts into the air before someone presses it beneath the ash with iron tongs."
            log_fog(ts, fog_zh, fog_en)
            push_toast("壁炉焦味异象", fog_zh, "danger", "Scorched Paper by the Hearth", fog_en)
            inst.intent_lifecycle.transition(
                inst.scope, intent_id, IntentStatus.COMPLETED, ("tamper_a_prime_executed",), now,
                f"complete-tamper-{intent_id}-v{allowed.sync.version}",
            )

            # Witness spillover: co-present allies in parlor (e.g. Clara) record witness SB & evaluate MR!
            for other_id, loc in list((ws.get("actor_locations") or {}).items()):
                if other_id == actor or loc != target_room:
                    continue
                if other_id == "clara":
                    wit_id = write_sb(
                        actor="clara",
                        speaker="clara",
                        content="我亲眼看见马库斯趁林登离开一楼大厅，贴近衣帽间画箱后匆匆把一片烫金厚纸塞进壁炉灰里！",
                        text="克拉拉目击马库斯趁林登离开大厅后靠近画箱并向壁炉投入焦糊烫金纸签",
                        facets=["目击毁证", "现场证词"],
                        standing=True,
                    )
                    clara_active = [
                        {"global_id": gid, "lifecycle": "active", "facets": list(getattr(b, "facets", []) or []), "text": b.text}
                        for gid, b in self._active_sb_map(pool, "clara").items()
                    ]
                    wit_sig = ClassifiedSignal(
                        event_kind="witnessed_suspicious_activity",
                        meanings=("eyewitness_tamper_observed",),
                        valence="negative",
                        relationship_relevance="urgent_ally_warning",
                        salience=0.88,
                        confidence=0.90,
                        ambiguity_score=0.10,
                        evidence_refs=(wit_id,) if wit_id else (),
                        impulses=(("agent.alarm", 0.30), ("agent.agitation", 0.25)),
                    )
                    self.bridge.step_actor(
                        actor="clara",
                        event_kind="witnessed_suspicious_activity",
                        signal=wit_sig,
                        active_blocks=clara_active,
                        elapsed_minutes=0.0,
                    )
                    self.adjudicate_all_candidates(
                        actor="clara", pool=pool, ws=ws, wt=wt, callbacks=callbacks,
                        llm_config=llm_config, custom_articulator=custom_articulator, depth=depth + 1,
                    )
            return self._record(actor, intent_id, verb, "completed", "tamper_a_prime_executed", articulation_fallback=art_fb)

        if verb == "COORDINATE_ALIBI":
            target_actor = str(meta.get("target_actor") or "")
            if not target_actor or target_actor not in self.bridge.actors:
                inst.intent_lifecycle.transition(
                    inst.scope, intent_id, IntentStatus.BLOCKED, ("invalid_target_actor",), now,
                    f"block-target-{intent_id}-v{cur.sync.version}",
                )
                return self._record(actor, intent_id, verb, "blocked", "invalid_target_actor")

            # Epistemic forgets check: if target's private leverage SB was [REDACTED], coercion drops below SLOW_ACCEPT!
            has_leverage = self._has_active_private_leverage(pool, target_actor)
            target_active = [
                {"global_id": gid, "lifecycle": "active", "facets": list(getattr(b, "facets", []) or []), "text": b.text}
                for gid, b in self._active_sb_map(pool, target_actor).items()
            ]
            if not has_leverage:
                # Target's MR receives low-salience coercion attempt -> refuses (SLOW_ACCEPT never granted)
                weak_sig = ClassifiedSignal(
                    event_kind="coercion_whisper",
                    meanings=("hollow_coercion_after_redaction",),
                    valence="negative",
                    relationship_relevance="failed_intimidation",
                    salience=0.35,  # Below SLOW_ACCEPT!
                    confidence=0.80,
                    ambiguity_score=0.10,
                    evidence_refs=(),
                    impulses=(("agent.defensive_resolve", 0.18), ("agent.agitation", 0.08)),
                )
                self.bridge.step_actor(
                    actor=target_actor,
                    event_kind="coercion_whisper",
                    signal=weak_sig,
                    active_blocks=target_active,
                    elapsed_minutes=0.0,
                )
                inst.intent_lifecycle.transition(
                    inst.scope, intent_id, IntentStatus.BLOCKED, ("leverage_redacted_refused",), now,
                    f"block-redacted-{intent_id}-v{cur.sync.version}",
                )
                return self._record(actor, intent_id, verb, "blocked", "leverage_redacted_refused")

            # Verify Solvability Kernel stays 100% intact
            ok_kernel, _ = verify_solvability_kernel(wt, ws)
            if not ok_kernel:
                inst.intent_lifecycle.transition(
                    inst.scope, intent_id, IntentStatus.BLOCKED, ("solvability_guard_reject",), now,
                    f"block-solv-{intent_id}-v{cur.sync.version}",
                )
                return self._record(actor, intent_id, verb, "blocked", "solvability_guard_reject")

            msg_zh, msg_en, art_fb = self._optional_llm_articulate(
                actor=actor, meta=meta, valid_sb_ids=cited_sb_ids,
                llm_config=llm_config, custom_articulator=custom_articulator,
            )
            allowed = inst.intent_lifecycle.transition(
                inst.scope, intent_id, IntentStatus.ALLOWED, ("coercion_leverage_active",), now,
                f"allow-coerce-{intent_id}-v{cur.sync.version}",
            )
            write_sb(
                actor=target_actor,
                speaker=actor,
                content=msg_zh,
                text=f"{actor}私下以酒窖把柄施压{target_actor}要求咬死串供口径不得吐露酒馆旧事",
                facets=["串供口径", "幕后施压"],
                standing=True,
            )
            write_sb(
                actor=actor,
                speaker=actor,
                content=f"我已私下敲打{target_actor}稳住串供口径。",
                text=f"{actor}完成对{target_actor}的私下串供施压",
                facets=["串供口径", "幕后暗涌"],
                standing=True,
            )
            # Step target's MR with active leverage evidence -> slow defensive_resolve increases
            t_active_after = [
                {"global_id": gid, "lifecycle": "active", "facets": list(getattr(b, "facets", []) or []), "text": b.text}
                for gid, b in self._active_sb_map(pool, target_actor).items()
            ]
            lev_refs = tuple(
                b["global_id"] for b in t_active_after if "私罪把柄" in set(b["facets"])
            )[:1]
            coerce_sig = ClassifiedSignal(
                event_kind="coercion_whisper",
                meanings=("active_leverage_coercion",),
                valence="negative",
                relationship_relevance="coerced_compliance",
                salience=0.86,
                confidence=0.85,
                ambiguity_score=0.10,
                evidence_refs=lev_refs,
                impulses=(("agent.alarm", 0.30), ("agent.defensive_resolve", 0.20)),
            )
            self.bridge.step_actor(
                actor=target_actor,
                event_kind="coercion_whisper",
                signal=coerce_sig,
                active_blocks=t_active_after,
                elapsed_minutes=0.0,
            )
            if ws["npc_defense_tier"].get(target_actor) == "L0":
                ws["npc_defense_tier"][target_actor] = "L1"
            fog_zh = "廊角阴影里，马库斯侧身对奥利弗低声耳语了几句；主厨的肩膀猛地一缩，脸色愈发发白。"
            fog_en = "In the shadow of the alcove, Marcus murmurs a few words to Oliver; the chef's shoulders stiffen and the color drains from his face."
            log_fog(ts, fog_zh, fog_en)
            push_toast("暗角低语", fog_zh, "warn", "Hushed Exchange", fog_en)
            inst.intent_lifecycle.transition(
                inst.scope, intent_id, IntentStatus.COMPLETED, ("coordinate_alibi_executed",), now,
                f"complete-coerce-{intent_id}-v{allowed.sync.version}",
            )
            return self._record(actor, intent_id, verb, "completed", "coordinate_alibi_executed", articulation_fallback=art_fb)

        if verb == "WHISPER_NPC":
            target_actor = str(meta.get("target_actor") or "")
            if not target_actor or target_actor not in self.bridge.actors:
                inst.intent_lifecycle.transition(
                    inst.scope, intent_id, IntentStatus.BLOCKED, ("invalid_target_actor",), now,
                    f"block-target-{intent_id}-v{cur.sync.version}",
                )
                return self._record(actor, intent_id, verb, "blocked", "invalid_target_actor")
            msg_zh, msg_en, art_fb = self._optional_llm_articulate(
                actor=actor, meta=meta, valid_sb_ids=cited_sb_ids,
                llm_config=llm_config, custom_articulator=custom_articulator,
            )
            allowed = inst.intent_lifecycle.transition(
                inst.scope, intent_id, IntentStatus.ALLOWED, ("whisper_authorized",), now,
                f"allow-whisper-{intent_id}-v{cur.sync.version}",
            )
            target_room = meta.get("target_room")
            if target_room and target_room in (wt.get("rooms") or {}) and not self._actor_is_detained(ws, actor):
                ws["actor_locations"][actor] = target_room
            write_sb(
                actor=target_actor,
                speaker=actor,
                content=msg_zh,
                text=f"{actor}私下低语施压{target_actor}要求稳住公开口径",
                facets=["幕后暗涌", "后台施压"],
                standing=True,
            )
            has_lev = self._has_active_private_leverage(pool, target_actor)
            target_trust = self.bridge.actors[target_actor].current_affect.get("agent.player_trust", 0.2)
            if target_actor == "evelyn" and has_lev and target_trust < 0.65 and ws["npc_defense_tier"].get("evelyn") == "L0":
                ws["evelyn_pressure_escalated"] = True
            fog_zh = "壁炉旁响起压低的交谈声——索恩借递酒之机贴近伊芙琳耳畔说了两句，伊芙琳指尖微顿，脸色骤冷。"
            fog_en = "A hushed exchange drifts from the hearth—Thorne leans close to Evelyn while pouring brandy, and her expression freezes."
            log_fog(ts, fog_zh, fog_en)
            push_toast("壁炉暗流", fog_zh, "warn", "Hearthside Undertow", fog_en)
            inst.intent_lifecycle.transition(
                inst.scope, intent_id, IntentStatus.COMPLETED, ("whisper_npc_executed",), now,
                f"complete-whisper-{intent_id}-v{allowed.sync.version}",
            )
            return self._record(actor, intent_id, verb, "completed", "whisper_npc_executed", articulation_fallback=art_fb)

        if verb == "OFFER_COOPERATION":
            offer_cid = str(meta.get("offer_claim_id") or "")
            authorized = set(inst.cfg.get("authorized_claims") or [])
            if not offer_cid or offer_cid not in authorized:
                inst.intent_lifecycle.transition(
                    inst.scope, intent_id, IntentStatus.BLOCKED, ("unauthorized_offer_claim",), now,
                    f"block-offer-{intent_id}-v{cur.sync.version}",
                )
                return self._record(actor, intent_id, verb, "blocked", "unauthorized_offer_claim")
            msg_zh, msg_en, art_fb = self._optional_llm_articulate(
                actor=actor, meta=meta, valid_sb_ids=cited_sb_ids,
                llm_config=llm_config, custom_articulator=custom_articulator,
            )
            allowed = inst.intent_lifecycle.transition(
                inst.scope, intent_id, IntentStatus.ALLOWED, ("trust_threshold_verified",), now,
                f"allow-offer-{intent_id}-v{cur.sync.version}",
            )
            grant_claims([offer_cid])
            log_fog(ts, msg_zh, msg_en)
            push_toast("主动合作证词", msg_zh, "ok", "Voluntary Cooperation", msg_en)
            inst.intent_lifecycle.transition(
                inst.scope, intent_id, IntentStatus.COMPLETED, ("offer_cooperation_executed",), now,
                f"complete-offer-{intent_id}-v{allowed.sync.version}",
            )
            return self._record(actor, intent_id, verb, "completed", "offer_cooperation_executed", articulation_fallback=art_fb)

        if verb == "TIP_OFF_PLAYER":
            msg_zh, msg_en, art_fb = self._optional_llm_articulate(
                actor=actor, meta=meta, valid_sb_ids=cited_sb_ids,
                llm_config=llm_config, custom_articulator=custom_articulator,
            )
            allowed = inst.intent_lifecycle.transition(
                inst.scope, intent_id, IntentStatus.ALLOWED, ("witness_sb_grounded",), now,
                f"allow-tip-{intent_id}-v{cur.sync.version}",
            )
            if not self._actor_is_detained(ws, actor):
                ws["actor_locations"][actor] = ws.get("player_room", "parlor")
            log_fog(ts, msg_zh, msg_en)
            push_toast("私下报信", msg_zh, "ok", "Urgent Tip-Off", msg_en)
            inst.intent_lifecycle.transition(
                inst.scope, intent_id, IntentStatus.COMPLETED, ("tip_off_player_executed",), now,
                f"complete-tip-{intent_id}-v{allowed.sync.version}",
            )
            return self._record(actor, intent_id, verb, "completed", "tip_off_player_executed", articulation_fallback=art_fb)

        if verb == "MOVE_ROOM":
            target_room = str(meta.get("target_room") or "")
            if target_room not in (wt.get("rooms") or {}):
                inst.intent_lifecycle.transition(
                    inst.scope, intent_id, IntentStatus.BLOCKED, ("unknown_target_room",), now,
                    f"block-room-{intent_id}-v{cur.sync.version}",
                )
                return self._record(actor, intent_id, verb, "blocked", "unknown_target_room")
            allowed = inst.intent_lifecycle.transition(
                inst.scope, intent_id, IntentStatus.ALLOWED, ("move_room_permitted",), now,
                f"allow-move-{intent_id}-v{cur.sync.version}",
            )
            ws["actor_locations"][actor] = target_room
            msg_zh = str(meta.get("message_zh") or f"{actor}悄然离开了当前房间。")
            msg_en = str(meta.get("message_en") or f"{actor} quietly left the room.")
            log_fog(ts, msg_zh, msg_en)
            push_toast("脚步声动静", msg_zh, "fog", "Footsteps Nearby", msg_en)
            inst.intent_lifecycle.transition(
                inst.scope, intent_id, IntentStatus.COMPLETED, ("move_room_executed",), now,
                f"complete-move-{intent_id}-v{allowed.sync.version}",
            )
            # NPC room movement is itself a CONTEXT_CHANGE event for other actors' DEFERRED intents
            self.wake_on_context_change(
                reason=f"npc_move:{actor}:{target_room}",
                pool=pool, ws=ws, wt=wt, callbacks=callbacks,
                llm_config=llm_config, custom_articulator=custom_articulator, depth=depth + 1,
            )
            return self._record(actor, intent_id, verb, "completed", "move_room_executed")

        # Default HOLD_STEADY
        allowed = inst.intent_lifecycle.transition(
            inst.scope, intent_id, IntentStatus.ALLOWED, ("hold_steady",), now,
            f"allow-hold-{intent_id}-v{cur.sync.version}",
        )
        inst.intent_lifecycle.transition(
            inst.scope, intent_id, IntentStatus.COMPLETED, ("hold_steady_done",), now,
            f"complete-hold-{intent_id}-v{allowed.sync.version}",
        )
        return self._record(actor, intent_id, verb, "completed", "hold_steady")

    def _record(
        self,
        actor: str,
        intent_id: str,
        verb: str,
        outcome: str,
        reason: str,
        articulation_fallback: str | None = None,
    ) -> dict[str, Any]:
        entry = {
            "at": self.bridge.clock.now().strftime("%Y-%m-%dT%H:%M:%SZ"),
            "actor": actor,
            "intent_id": intent_id,
            "verb": verb,
            "outcome": outcome,
            "reason": reason,
            "articulation_fallback": articulation_fallback,
        }
        self.arbiter_log.append(entry)
        self.arbiter_log = self.arbiter_log[-48:]
        return entry
