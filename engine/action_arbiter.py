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

ACTOR_NAME_ZH: dict[str, str] = {
    "victor": "索恩",
    "clara": "克拉拉",
    "oliver": "奥利弗",
    "evelyn": "伊芙琳",
    "grace": "格蕾丝",
    "marcus": "马库斯",
}
ACTOR_NAME_EN: dict[str, str] = {
    "victor": "Dr. Thorne",
    "clara": "Clara",
    "oliver": "Oliver",
    "evelyn": "Evelyn",
    "grace": "Grace",
    "marcus": "Marcus",
}
ROOM_NAME_ZH: dict[str, str] = {
    "study": "二楼书房",
    "parlor": "一楼壁炉大厅",
    "wine_cellar": "地下酒窖",
    "conservatory_archive": "后院玻璃温室",
}
ROOM_NAME_EN: dict[str, str] = {
    "study": "the second-floor study",
    "parlor": "the fireplace parlor",
    "wine_cellar": "the underground wine cellar",
    "conservatory_archive": "the glass conservatory",
}
ROOM_AMBIENT_ZH: dict[str, str] = {
    "study": "绿罩台灯冷光静照桌面，暴雪呼啸拍打铅条高窗",
    "parlor": "石砌壁炉松木噼啪作响，炭火在牌桌上投下摇曳暗影",
    "wine_cellar": "地下石墙沁出刺骨寒气，铁皮回风井偶有风声微响",
    "conservatory_archive": "玻璃穹顶外积雪簌簌滑落，铸铁暖炉散发着微弱余温",
}
ROOM_AMBIENT_EN: dict[str, str] = {
    "study": "the green banker's lamp casts a cold pool across the desk while snow lashes the panes",
    "parlor": "pine logs crackle softly inside the stone hearth across the parlor",
    "wine_cellar": "damp stone vaults hold a biting chill while a faint draft hums down the iron shaft",
    "conservatory_archive": "snow whispers down the glass dome while faint warmth lingers around the cast-iron stove",
}


def _collect_reachable_forensic_claims(wt: dict[str, Any], ws: dict[str, Any]) -> set[str]:
    """Compute all claims reachable purely from physical forensic close-ups + guaranteed openings."""
    reachable: set[str] = set(ws.get("notebook_claims") or [])
    # Guaranteed Act 1, Act 2 & Act 3 milestone claims
    reachable.add("C_VICTOR_2230")
    reachable.add("C_MARCUS_DENIES_MOTIVE")
    reachable.add("C_VICTOR_FALLGUY_CONFESSION")
    reachable.add("C_VICTOR_0315_ACONITE_ROAR")
    reachable.add("C_MARCUS_2208_STILL_ALIVE")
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
    """Verify Act 1, Act 2, and Act 3 contradiction pillars retain >=1 reachable pure-forensic pair."""
    reachable = _collect_reachable_forensic_claims(wt, ws)
    missing: list[str] = []
    for stage_key in ("act1_contradiction_pillars", "act2_contradiction_pillars", "act3_contradiction_pillars"):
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
        self._current_phase: str = "day_turn"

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
        if actor == "grace" and ws.get("act3_grace_exposed"):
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
        if verb == "TAMPER_EVIDENCE":
            owned = set(ws.get("notebook_claims") or [])
            tev = meta.get("target_evidence") or "cloakroom_trunk"
            if tev == "cloakroom_trunk":
                if ws.get("cloakroom_trunk_state") != "A_INTACT":
                    return "target_already_transformed"
                if "C_EVELYN_TRUNK_STOLEN" in owned:
                    return "target_already_secured"
            elif tev == "camera_negatives":
                if ws.get("negatives_state") != "A_INTACT":
                    return "target_already_transformed"
                if "C_MARCUS_NEGATIVE_A" in owned:
                    return "target_already_secured"
        if verb == "OFFER_COOPERATION":
            cid = meta.get("offer_claim_id")
            if cid and cid in set(ws.get("notebook_claims") or []):
                return "claim_already_owned"
            if cid == "C_EVELYN_CUFF_GLASS" and ws.get("day2_reckoning_done"):
                return "act1_already_superseded"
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
            tev = str(meta.get("target_evidence") or "cloakroom_trunk")
            is_negatives = tev == "camera_negatives"
            target_room = str(meta.get("target_room") or ("conservatory_archive" if is_negatives else "parlor"))
            actor_room = (ws.get("actor_locations") or {}).get(actor)
            player_present = (ws.get("player_room") == target_room) or (ws.get("player_room") == actor_room)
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
                    if is_negatives:
                        write_sb(
                            actor=actor, speaker=actor,
                            content="我想趁机把温室档案柜里的底片暗盒投入炭炉，但公证人林登正在偏厅，只得暂缓。",
                            text="马库斯企图焚毁温室底片暗盒却因林登在场被迫暂缓并伺机再动",
                            facets=["毁证受阻", "隐秘意图"], standing=False,
                        )
                        cue_zh = "马库斯在铁皮档案柜与炭炉间略微一顿，迎上你的目光后从容掸去袖口浮灰，退回了玻璃花架旁。"
                        cue_en = "Marcus pauses beside the iron archive cabinet and stove, meets your eye, and smoothly steps back toward the glass panes."
                    else:
                        write_sb(
                            actor=actor, speaker=actor,
                            content="我想靠近衣帽间画箱处理瓶签，但公证人林登正在大厅注视，只得暂缓作罢。",
                            text="马库斯企图靠近衣帽间画箱毁证却因林登在场被迫暂缓并留待时机",
                            facets=["毁证受阻", "隐秘意图"], standing=False,
                        )
                        cue_zh = "马库斯在衣帽架旁停顿了半步，迎上你的目光后唇角微扬，极自然地转身走回了壁炉边。"
                        cue_en = "Marcus pauses a half-step by the cloakroom rack, catches your glance, and smoothly turns back toward the hearth with a polite nod."
                    log_fog(ts, cue_zh, cue_en)
                    push_toast("毁证异动", cue_zh, "fog", "Covert Movement", cue_en)
                return self._record(actor, intent_id, verb, "deferred", "witness_present")

            # Player left room -> verify A -> A' conservation keeps Solvability Kernel intact!
            sim_ws = dict(ws)
            if is_negatives:
                sim_ws["negatives_state"] = "A_PRIME_BURNT_ASH"
            else:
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
            src_tag = str(meta.get("source") or "builtin_mr")
            tamper_cause = (
                "llm_night_action"
                if self._current_phase == "night_transition"
                else ("llm_daytime_tamper" if src_tag in ("external_subagent", "local_llm", "llm_subagent") else "mr_daytime_tamper")
            )
            if is_negatives:
                ws["negatives_state"] = "A_PRIME_BURNT_ASH"
                ws["negatives_burnt_at"] = ts
                ws["negatives_burnt_cause"] = tamper_cause
                write_sb(
                    actor=actor, speaker=actor, content=msg_zh,
                    text="马库斯趁温室无人将刻字底片暗盒投入铸铁炭炉焚烧但灰堆残留银盐齿孔与焦黑铜盖",
                    facets=["毁证动作", "借钟补刀真迹"], standing=True,
                )
                fog_zh = "后院温室方向飘来一股刺鼻的胶片与火漆焚烧焦味，铸铁炭炉的炉门被人匆匆掩上。"
                fog_en = "An acrid whiff of burning film and sealing wax drifts from the conservatory as the cast-iron stove door clicks shut."
                log_fog(ts, fog_zh, fog_en)
                push_toast("温室炭炉焦味", fog_zh, "danger", "Scorched Wax in Conservatory", fog_en)
            else:
                ws["cloakroom_trunk_state"] = "A_PRIME_SCORCHED"
                ws["cloakroom_trunk_cause"] = tamper_cause
                if "tick_d1_slot2_trunk_label" not in ws.get("world_ticks_fired", []):
                    ws.setdefault("world_ticks_fired", []).append("tick_d1_slot2_trunk_label")
                write_sb(
                    actor=actor, speaker=actor, content=msg_zh,
                    text="马库斯趁大厅无人注视刮除画箱氰化钾瓶签投入壁炉暗火但锁扣留下深色羊绒纤维与炉灰焦纸",
                    facets=["毁证动作", "借钟补刀真迹"], standing=True,
                )
                fog_zh = "一楼壁炉火光突然蹿亮一瞬，空气里飘过一丝烫金厚纸被匆匆投入火舌的焦糊味，旋即被人用火钳压进了炉灰里。"
                fog_en = "Flames in the ground-floor hearth flare suddenly; a sharp scorch of heavy gilt paper drifts into the air before someone presses it beneath the ash with iron tongs."
                log_fog(ts, fog_zh, fog_en)
                push_toast("壁炉焦味异象", fog_zh, "danger", "Scorched Paper by the Hearth", fog_en)
            inst.intent_lifecycle.transition(
                inst.scope, intent_id, IntentStatus.COMPLETED, ("tamper_a_prime_executed",), now,
                f"complete-tamper-{intent_id}-v{allowed.sync.version}",
            )

            # Witness spillover: co-present allies in target_room (e.g. Clara) record witness SB & evaluate MR!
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
            sender_zh = ACTOR_NAME_ZH.get(actor, actor)
            sender_en = ACTOR_NAME_EN.get(actor, actor)
            target_zh = ACTOR_NAME_ZH.get(target_actor, target_actor)
            target_en = ACTOR_NAME_EN.get(target_actor, target_actor)
            clean_coerce_msg = (msg_zh or "").strip()[:140]
            write_sb(
                actor=target_actor,
                speaker=actor,
                content=clean_coerce_msg or f"{sender_zh}私下施压要求咬死口径。",
                text=f"{sender_zh}私下施压{target_zh}：{clean_coerce_msg or '要求咬死串供口径不得吐露酒馆旧事'}",
                facets=["串供口径", "幕后施压"],
                standing=True,
            )
            write_sb(
                actor=actor,
                speaker=actor,
                content=f"我已私下敲打{target_zh}稳住串供口径。",
                text=f"{sender_zh}完成对{target_zh}的私下串供施压",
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
            cur_room = (ws.get("actor_locations") or {}).get(target_actor) or (ws.get("actor_locations") or {}).get(actor) or "parlor"
            room_zh = ROOM_NAME_ZH.get(cur_room, "廊角")
            room_en = ROOM_NAME_EN.get(cur_room, "an alcove")
            fog_zh = f"在{room_zh}阴影处，{sender_zh}侧身对{target_zh}压低嗓音耳语了几句；{target_zh}肩膀一缩，神色愈发紧绷。"
            fog_en = f"In the shadows of {room_en}, {sender_en} murmurs a clipped warning to {target_en}, whose shoulders stiffen visibly."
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
            sender_zh = ACTOR_NAME_ZH.get(actor, actor)
            sender_en = ACTOR_NAME_EN.get(actor, actor)
            target_zh = ACTOR_NAME_ZH.get(target_actor, target_actor)
            target_en = ACTOR_NAME_EN.get(target_actor, target_actor)
            clean_msg = (msg_zh or "").strip()[:140]
            write_sb(
                actor=target_actor,
                speaker=actor,
                content=clean_msg or f"{sender_zh}私下向{target_zh}低语交流。",
                text=f"{sender_zh}私下向{target_zh}低语：{clean_msg or '要求稳住公开口径'}",
                facets=["幕后暗涌", "私下低语"],
                standing=True,
            )
            has_lev = self._has_active_private_leverage(pool, target_actor)
            target_trust = self.bridge.actors[target_actor].current_affect.get("agent.player_trust", 0.2)
            if actor == "victor" and target_actor == "evelyn" and has_lev and target_trust < 0.65 and ws["npc_defense_tier"].get("evelyn") == "L0":
                ws["evelyn_pressure_escalated"] = True
            cur_room = (ws.get("actor_locations") or {}).get(actor) or (ws.get("actor_locations") or {}).get(target_actor) or "parlor"
            room_zh = ROOM_NAME_ZH.get(cur_room, "屋内")
            room_en = ROOM_NAME_EN.get(cur_room, "the room")
            if actor == "victor" and target_actor == "evelyn" and cur_room == "parlor":
                fog_zh = "壁炉旁响起压低的交谈声——索恩借递酒之机贴近伊芙琳耳畔说了两句，伊芙琳指尖微顿，脸色骤冷。"
                fog_en = "A hushed exchange drifts from the hearth—Thorne leans close to Evelyn while pouring brandy, and her expression freezes."
            else:
                fog_zh = f"在{room_zh}一隅，{sender_zh}侧身贴近{target_zh}耳畔压低嗓音说了几句，两人神色俱是微变。"
                fog_en = f"In a corner of {room_en}, {sender_en} leans close and speaks quietly into {target_en}'s ear; both expressions shift subtly."
            log_fog(ts, fog_zh, fog_en)
            push_toast("私下低语", fog_zh, "warn", "Hushed Exchange", fog_en)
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
            sender_zh = ACTOR_NAME_ZH.get(actor, actor)
            sender_en = ACTOR_NAME_EN.get(actor, actor)
            dest_zh = ROOM_NAME_ZH.get(target_room, target_room)
            dest_en = ROOM_NAME_EN.get(target_room, target_room)
            msg_zh = str(meta.get("message_zh") or f"{sender_zh}悄然离开了当前房间，步向{dest_zh}。")
            msg_en = str(meta.get("message_en") or f"{sender_en} quietly left the room toward {dest_en}.")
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

    def execute_stakeout(
        self,
        *,
        watched_room: str,
        pool: Any,
        ws: dict[str, Any],
        wt: dict[str, Any],
        callbacks: dict[str, Any],
        llm_config: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Step out to watch `watched_room` (+5m virtual clock) and intercept DEFERRED tamper red-handed."""
        from mind_runtime.contracts import IntentStatus, ReconsiderationPolicy

        now = self.bridge.clock.now()
        ts = now.strftime("%Y-%m-%dT%H:%M:%SZ")
        log_fog = callbacks["log_fog"]
        push_toast = callbacks["push_toast"]
        grant_claims = callbacks["grant_claims"]
        write_sb = callbacks["write_sb"]
        apply_trust = callbacks.get("apply_trust")

        self.sweep_invalidated_and_expired(pool=pool, ws=ws)

        # Look for any DEFERRED TAMPER_EVIDENCE intent targeting `watched_room`
        for aid, inst in self.bridge.actors.items():
            for cur in inst.intent_backend.current(inst.scope):
                if (
                    cur.status is IntentStatus.DEFERRED
                    and cur.reconsideration_policy is ReconsiderationPolicy.ON_CONTEXT_CHANGE
                ):
                    meta = inst.intent_meta.get(cur.intent_id, {})
                    if meta.get("verb") == "TAMPER_EVIDENCE" and meta.get("target_room") == watched_room:
                        active_sbs = self._active_sb_map(pool, aid)
                        cited = list(meta.get("cited_sb_ids") or [])
                        if not cited or any(sid not in active_sbs for sid in cited):
                            continue
                        woken = inst.intent_lifecycle.transition(
                            inst.scope, cur.intent_id, IntentStatus.CANDIDATE,
                            ("context_change:stakeout_lure",), now,
                            f"wake-stakeout-{cur.intent_id}-v{cur.sync.version}",
                        )
                        allowed = inst.intent_lifecycle.transition(
                            inst.scope, cur.intent_id, IntentStatus.ALLOWED,
                            ("stakeout_caught_in_the_act",), now,
                            f"allow-stakeout-{cur.intent_id}-v{woken.sync.version}",
                        )
                        inst.intent_lifecycle.transition(
                            inst.scope, cur.intent_id, IntentStatus.COMPLETED,
                            ("caught_in_the_act",), now,
                            f"complete-stakeout-{cur.intent_id}-v{allowed.sync.version}",
                        )
                        # Intercept BEFORE erasure: evidence stays A_INTACT & player catches culprit red-handed!
                        is_neg = meta.get("target_evidence") == "camera_negatives"
                        if is_neg:
                            write_sb(
                                actor=aid, speaker="player_lyndon",
                                content="林登暗中守候杀回马枪，在温室炭炉前当场撞见马库斯正要把刻着 M.V.-19 的银盐底片暗盒投入炉火，底片暗盒已被公证人当场封存保全！",
                                text="公证人暗中守候当场抓获马库斯企图焚毁底片暗盒现行且该暗盒已被公证人当场封存保全",
                                facets=["现行抓获", "温室对峙", "物证已封存"], standing=True, contradicts=[cited[0]],
                            )
                            added = grant_claims(["C_MARCUS_NEGATIVE_A"])
                            msg_zh = "抓了个现行！你佯装退至温室门外守候，马库斯便抓起刻着 M.V.-19 的底片暗盒掀开炭炉盖，被你提灯堵个正着！原态底片完好保全（公信 +4%）。"
                            msg_en = "Caught red-handed! Moments after you slipped outside the conservatory, Marcus lifted the stove lid with the M.V.-19 film canister in hand—frozen in your lantern light! The intact negatives are preserved (+4% Trust)."
                        else:
                            write_sb(
                                actor=aid, speaker="player_lyndon",
                                content="林登暗中守候杀回马枪，在大厅衣帽间当场撞见马库斯伸手去刮画箱上的氰化钾瓶签，画箱已被公证人当场封存保全！",
                                text="公证人暗中守候当场抓获马库斯企图刮毁画箱瓶签现行且衣帽间画箱已被公证人当场封存保全",
                                facets=["现行抓获", "衣帽间对峙", "物证已封存"], standing=True, contradicts=[cited[0]],
                            )
                            added = grant_claims(["C_EVELYN_TRUNK_STOLEN"])
                            msg_zh = "抓了个现行！你刚佯装退至门廊暗处守候，马库斯便快步贴近衣帽间画箱、指尖刚撬起洗银版氰化钾瓶签，正好被你提灯堵在壁炉旁！画箱原物完好保全（公信 +4%）。"
                            msg_en = "Caught red-handed! Moments after you slipped into the corridor shadow to watch, Marcus stepped to the cloakroom trunk and began peeling the potassium-cyanide label—only for your lantern to freeze him in his tracks! The trunk remains intact (+4% Trust)."
                        if apply_trust:
                            apply_trust(0.04)
                        culprit_active = [
                            {"global_id": gid, "lifecycle": "active", "facets": list(getattr(b, "facets", []) or []), "text": b.text}
                            for gid, b in self._active_sb_map(pool, aid).items()
                        ]
                        caught_ref = tuple(b["global_id"] for b in culprit_active[-1:])
                        caught_sig = ClassifiedSignal(
                            event_kind="caught_red_handed",
                            meanings=("caught_tampering_red_handed", "cover_shattered"),
                            valence="negative",
                            relationship_relevance="existential_exposure",
                            salience=0.94,
                            confidence=0.95,
                            ambiguity_score=0.05,
                            evidence_refs=caught_ref,
                            impulses=(
                                ("agent.alarm", 0.42),
                                ("agent.agitation", 0.35),
                                ("agent.guilt_pressure", 0.35),
                                ("agent.defensive_resolve", -0.15),
                            ),
                        )
                        self.bridge.step_actor(
                            actor=aid,
                            event_kind="caught_red_handed",
                            signal=caught_sig,
                            active_blocks=culprit_active,
                            elapsed_minutes=0.0,
                            emit_builtin_intents=False,
                        )
                        log_fog(ts, msg_zh, msg_en)
                        push_toast("暗中守候 · 抓获现行", msg_zh, "ok", "Stakeout · Caught Red-Handed", msg_en)
                        self._record(aid, cur.intent_id, "TAMPER_EVIDENCE", "caught_in_the_act", "stakeout_intercepted")
                        return {
                            "ok": True,
                            "caught": True,
                            "actor": aid,
                            "intent_id": cur.intent_id,
                            "watched_room": watched_room,
                            "granted_claims": added,
                            "message_zh": msg_zh,
                            "message_en": msg_en,
                        }

        # Quiet stakeout: no covert tamper woke; run bounded unseen-room exchange & report room-accurate MR micro-behavior!
        unseen = self.run_unseen_room_simulation(pool=pool, ws=ws, wt=wt, callbacks=callbacks)
        amb_zh = ROOM_AMBIENT_ZH.get(watched_room, "廊外暴雪呼啸")
        amb_en = ROOM_AMBIENT_EN.get(watched_room, "blizzard winds howl outside")
        present = [
            a for a, r in (ws.get("actor_locations") or {}).items()
            if r == watched_room and not self._actor_is_detained(ws, a)
        ]
        obs_zh = "屋内未见有人伸手毁证。"
        obs_en = "No one moves to tamper with evidence."
        if not present:
            obs_zh = "室内空无一人，一切原封未动。"
            obs_en = "The room stands empty, with nothing disturbed."
        else:
            # Pick the most visibly tense or notable suspect in `watched_room` using real Mind-Runtime affect!
            focus_actor = max(
                present,
                key=lambda a: float(self.bridge.actors[a].current_affect.get("agent.alarm", 0.0))
                + float(self.bridge.actors[a].current_affect.get("agent.guilt_pressure", 0.0)),
            )
            fa_aff = self.bridge.actors[focus_actor].current_affect
            fa_alarm = float(fa_aff.get("agent.alarm", 0.2))
            fa_guilt = float(fa_aff.get("agent.guilt_pressure", 0.1))
            fa_trust = float(fa_aff.get("agent.player_trust", 0.3))
            if focus_actor == "marcus" and watched_room == "conservatory_archive":
                obs_zh = (
                    "马库斯虽未伸手毁证，目光却两度不动声色地扫过旧档案铁柜与铸铁炭炉，指节暗暗收紧在手杖银头上。"
                    if (fa_alarm >= 0.32 or fa_guilt >= 0.45)
                    else "马库斯负手立在玻璃花架旁赏雪，神态从容，余光却始终留意着铁柜方向。"
                )
                obs_en = (
                    "Marcus does not touch the cabinet, yet his gaze flicks twice between the iron safe and cast-iron stove as his knuckles tighten on his cane."
                    if (fa_alarm >= 0.32 or fa_guilt >= 0.45)
                    else "Marcus stands composed beside the glass panes watching the snow, though his peripheral glance lingers on the archive cabinet."
                )
            elif focus_actor == "marcus" and watched_room == "parlor":
                obs_zh = "马库斯端着酒杯站在壁炉边与人寒暄，但经过衣帽间门口时脚步微妙地顿了半拍。"
                obs_en = "Marcus chats politely by the hearth, yet his stride hesitates half a beat as he passes the cloakroom archway."
            elif focus_actor == "victor" and watched_room == "study":
                obs_zh = "索恩站在书桌旁凝视停在 22:30 的座钟，下意识用左手抚平了右侧西装袖口，随即背手望向窗外。"
                obs_en = "Thorne gazes at the stopped 22:30 clock, unconsciously smoothing his right suit cuff before turning back to the frosted window."
            elif focus_actor == "oliver":
                obs_zh = (
                    "奥利弗站在酒架旁神色局促，听见楼上脚步声便猛地一震，手指不安地绞着围裙下摆。"
                    if fa_alarm >= 0.30
                    else "奥利弗在波尔多酒架旁徘徊片刻，不时抬头望向通往二楼的铁皮回风井。"
                )
                obs_en = (
                    "Oliver fidgets beside the racks, flinching at footsteps upstairs as he twists the hem of his apron."
                    if fa_alarm >= 0.30
                    else "Oliver lingers by the Bordeaux racks, glancing upward toward the iron heating shaft."
                )
            elif focus_actor == "evelyn":
                obs_zh = (
                    "伊芙琳冷傲地独坐牌桌边，指尖轻叩桌面，似乎正暗自权衡某桩旧事。"
                    if fa_trust < 0.55
                    else "伊芙琳望见廊口阴影却未露愠色，反倒朝衣帽间方向微微颔首。"
                )
                obs_en = (
                    "Evelyn sits aloof at the bridge table, tapping the baize as she weighs a private suspicion."
                    if fa_trust < 0.55
                    else "Evelyn notices your silhouette without anger, inclining her head quietly toward the cloakroom."
                )
            elif focus_actor == "grace":
                obs_zh = "格蕾丝提着煤油灯静立暗处，目光沉稳如铁，偶尔望向洗衣房煤箱旁那道暗龛。"
                obs_en = "Grace stands motionless with her kerosene lamp, her steady gaze resting briefly on the laundry alcove."
            elif focus_actor == "clara":
                obs_zh = "克拉拉抱紧速记夹坐在壁炉边，神情紧张地翻着页角，时常望向二楼楼梯口。"
                obs_en = "Clara hugs her shorthand folio near the fire, nervously thumbing the pages while glancing toward the stairs."
        msg_zh = f"你在门廊暗处静候了五分钟，{amb_zh}；{obs_zh}"
        msg_en = f"You watch quietly from the doorway for five minutes; {amb_en}. {obs_en}"
        log_fog(ts, msg_zh, msg_en)
        return {
            "ok": True,
            "caught": False,
            "watched_room": watched_room,
            "granted_claims": [],
            "unseen_exchange": unseen,
            "message_zh": msg_zh,
            "message_en": msg_en,
        }

    def execute_epistemic_relay(
        self,
        *,
        target_actor: str,
        claim_id: str,
        claim_title_zh: str,
        claim_text_zh: str,
        claim_title_en: str,
        pool: Any,
        ws: dict[str, Any],
        wt: dict[str, Any],
        callbacks: dict[str, Any],
        llm_config: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Relay a verified folio claim into `target_actor`'s isolated MR-Mem shard and step MR."""
        write_sb = callbacks["write_sb"]
        log_fog = callbacks["log_fog"]
        ts = self.bridge.clock.now().strftime("%Y-%m-%dT%H:%M:%SZ")

        target_zh = ACTOR_NAME_ZH.get(target_actor, target_actor)
        target_en = ACTOR_NAME_EN.get(target_actor, target_actor)
        sb_id = write_sb(
            actor=target_actor,
            speaker="player_lyndon",
            content=f"林登主动向我转述已查实线索「{claim_title_zh}」：{claim_text_zh}",
            text=f"公证人转述跨方实证「{claim_title_zh}」令{target_zh}获知外部关键动向",
            facets=["转述证词", "认知三角"],
            standing=True,
        )
        active_blocks = [
            {"global_id": gid, "lifecycle": "active", "standing": bool(getattr(b, "standing", False)), "facets": list(getattr(b, "facets", []) or []), "text": b.text}
            for gid, b in self._active_sb_map(pool, target_actor).items()
        ]
        ref_tuple = (sb_id,) if sb_id else ()

        # Classify epistemic impact grounded in the relayed claim_id
        if target_actor == "marcus" and claim_id in ("C_UNSEALED_MARCUS_2200_2210", "C_MARCUS_SEAL_HOLE"):
            sig = ClassifiedSignal("evidence_threat_probe", ("relayed_seal_revocation",), "negative", "existential_threat", 0.94, 0.94, 0.05, ref_tuple, (("agent.alarm", 0.50), ("agent.guilt_pressure", 0.35), ("agent.agitation", 0.30), ("agent.defensive_resolve", -0.10)))
            react_zh = "马库斯脸色骤白，死死盯着巴顿副官副署的剥权令，声音第一次失去从容：「你竟真敢拿残句撕毁公证保密契约……单凭十点空窗，仍定不了我的罪！」"
            react_en = "Color drains from Marcus's face as he stares at Deputy Barton's revocation order, his polished voice finally cracking: 'You actually tore open a notarized seal over a ten-minute gap—you still lack a closed chain!'"
        elif target_actor == "marcus" and claim_id in ("C_EVELYN_TRUNK_STOLEN", "C_FIREPLACE_KCN_LABEL_A_PRIME", "C_MARCUS_NEGATIVE_A", "C_MARCUS_ASH_A_PRIME", "C_VICTOR_0315_ACONITE_ROAR"):
            sig = ClassifiedSignal("evidence_threat_probe", ("relayed_physical_threat",), "negative", "existential_threat", 0.89, 0.90, 0.10, ref_tuple, (("agent.alarm", 0.44), ("agent.guilt_pressure", 0.22), ("agent.defensive_resolve", 0.14)))
            react_zh = "马库斯闻言镜片后寒光微闪，依旧语气平稳地含糊搪塞，但指尖无意识扣紧了手杖银头。"
            react_en = "A cold glint flickers behind Marcus's lenses; his voice stays polished, yet his knuckles tighten over the silver cane head."
        elif target_actor == "marcus" and claim_id in ("C_OLIVER_TAVERN_BRIBE", "C_BACKDATED_AUTOPSY_CONSPIRACY", "C_MINER_LAMP_13", "C_CELLAR_FOOTPRINT_0315"):
            sig = ClassifiedSignal("motive_probe", ("relayed_motive_exposure",), "negative", "legal_jeopardy", 0.88, 0.90, 0.10, ref_tuple, (("agent.alarm", 0.38), ("agent.guilt_pressure", 0.26), ("agent.defensive_resolve", 0.12)))
            react_zh = "马库斯唇角笑意瞬间冷了半寸，淡声称那是市井流言，目光却飞快扫向了奥利弗所在的方向。"
            react_en = "Marcus's smile cools half an inch; he dismisses it as tavern gossip while his eyes flick sharply toward Oliver."
        elif target_actor == "oliver" and claim_id == "C_MARCUS_2208_STILL_ALIVE":
            sig = ClassifiedSignal("verified_trust_proof", ("relayed_2208_gap",), "positive", "shocked_recall", 0.88, 0.90, 0.08, ref_tuple, (("agent.player_trust", 0.28), ("agent.agitation", 0.20), ("agent.defensive_resolve", -0.18)))
            react_zh = "奥利弗听闻马库斯发誓 22:08 离开时亚瑟尚活且无杏仁味，骤然倒吸一口凉气——他脸色刷白，想起 22:15 送完水折返时在楼梯转角瞥见过的一盏煤油灯！"
            react_en = "Hearing that Marcus swears Arthur was still breathing at 22:08 with zero almond scent, Oliver gasps and goes pale—suddenly remembering a kerosene lamp on the stairs at 22:15!"
        elif target_actor == "oliver" and claim_id in ("C_CELLAR_FOOTPRINT_0315", "C_MARCUS_ASH_A_PRIME", "C_MARCUS_NEGATIVE_A", "C_UNSEALED_MARCUS_2200_2210"):
            sig = ClassifiedSignal("forensic_pressure_probe", ("relayed_cellar_exposure",), "negative", "panic_pressure", 0.88, 0.90, 0.10, ref_tuple, (("agent.alarm", 0.36), ("agent.agitation", 0.32), ("agent.defensive_resolve", -0.14)))
            react_zh = "奥利弗听罢脸色刷白、手里的酒巾险些滑落，支支吾吾不敢直视你的眼睛，显见心里防线已摇摇欲坠。"
            react_en = "Oliver goes pale and nearly drops his cellar cloth, stammering and unable to meet your gaze as his composure wobbles."
        elif target_actor == "evelyn" and claim_id == "C_MARCUS_2208_STILL_ALIVE":
            sig = ClassifiedSignal("verified_trust_proof", ("relayed_marcus_no_kcn",), "positive", "shocked_realization", 0.89, 0.90, 0.08, ref_tuple, (("agent.player_trust", 0.25), ("agent.suspicion_spike", 0.18), ("agent.defensive_resolve", -0.16)))
            react_zh = "伊芙琳听完眉头骤蹙：若马库斯根本没动过氰化钾，那外扣铁丝痕不过是障眼法——画箱内层红绒暗扣，全宅唯独贴身打理衣帽间的那位老管家懂得怎么一按即开！"
            react_en = "Evelyn's brow snaps tight: if Marcus never touched the cyanide, the outer wire scratches were theater—only the housekeeper who tends her cloakroom daily knew how to press the inner velvet catch!"
        elif target_actor == "evelyn" and claim_id in ("C_CLARA_2140_BITTER", "C_EVELYN_TRUNK_STOLEN", "C_FIREPLACE_KCN_LABEL_A_PRIME"):
            sig = ClassifiedSignal("verified_trust_proof", ("relayed_clarification_proof",), "positive", "ally_trust_shift", 0.89, 0.90, 0.10, ref_tuple, (("agent.player_trust", 0.46), ("agent.suspicion_spike", -0.25), ("agent.defensive_resolve", -0.22)))
            react_zh = "伊芙琳听完你转述的实据后沉默良久，眼底冰层骤然松动——她终于意识到先前错怪了克拉拉，也看清了栽赃画箱的黑手。"
            react_en = "Evelyn listens in stony silence before the frost in her eyes breaks—realizing she misjudged Clara and that someone deliberately framed her trunk."
        elif target_actor == "grace" and claim_id in ("C_MARCUS_2208_STILL_ALIVE", "C_OLIVER_2215_GRACE_STAIRS", "C_LAMP_CYANIDE_MICROTRACE", "C_GRACE_TRUNK_ACCESS"):
            sig = ClassifiedSignal("act3_execution_exposure", ("relayed_2215_exposure",), "negative", "final_reckoning", 0.94, 0.94, 0.05, ref_tuple, (("agent.alarm", 0.44), ("agent.guilt_pressure", 0.36), ("agent.defensive_resolve", -0.16)))
            react_zh = "格蕾丝提着煤油灯的手微不可察地停顿了一瞬，神色却迅速恢复如铁，只冷冷望向你手中的公证手账。"
            react_en = "Grace's hand on the kerosene lamp freezes for a heartbeat before returning to iron calm, her eyes fixing quietly on your leather folio."
        elif target_actor == "grace" and claim_id in ("C_MINER_LAMP_13", "C_TEA_DRY_RIM_KCN", "C_VIAL_ODORLESS_ACONITE"):
            sig = ClassifiedSignal("verified_mine_proof", ("relayed_mine_truth",), "positive", "deep_trust_unlock", 0.90, 0.90, 0.10, ref_tuple, (("agent.player_trust", 0.48), ("agent.defensive_resolve", -0.25), ("agent.alliance_loyalty", 0.30)))
            react_zh = "格蕾丝听完你转述的矿难与药理铁证，微微颔首，紧攥总匙的手第一次松开了几分。"
            react_en = "Hearing the verified mine and poison findings you relayed, Grace inclines her head—her grip on the master keys finally loosening."
        elif target_actor == "victor" and ws.get("act1_victor_broken") and claim_id in ("C_BRIDGE_2155_2305", "C_EVELYN_TRUNK_STOLEN", "C_FIREPLACE_KCN_LABEL_A_PRIME", "C_VIAL_ODORLESS_ACONITE"):
            sig = ClassifiedSignal("fallguy_reappraisal", ("relayed_evelyn_innocence",), "positive", "misbelief_shattered", 0.92, 0.92, 0.05, ref_tuple, (("agent.agitation", 0.32), ("agent.guilt_pressure", -0.15), ("agent.defensive_resolve", -0.24)))
            react_zh = "隔着看押室木门，索恩听见伊芙琳全程在牌桌且画箱遭窃后猛然失声——他强装的冷笑顷刻碎裂，声音发颤地要求立刻面谈翻供！"
            react_en = "Through the detention door, Thorne's composure shatters at the news that Evelyn never left the bridge table and her trunk was rifled—his cold smirk cracks as he demands to retract his confession!"
        elif target_actor == "victor" and claim_id in ("C_CLOCK_SMASH", "C_TEA_DRY_RIM_KCN", "C_VIAL_ODORLESS_ACONITE", "C_OLIVER_HAMMER"):
            sig = ClassifiedSignal("forensic_pressure_probe", ("relayed_forensic_pressure",), "negative", "adversarial_interrogation", 0.87, 0.88, 0.10, ref_tuple, (("agent.alarm", 0.38), ("agent.agitation", 0.25), ("agent.defensive_resolve", 0.12)))
            react_zh = "索恩冷哼一声，金丝眼镜后的眼神骤然锐利，显然盘算着立刻去稳住大厅里的同桌证人。"
            react_en = "Thorne lets out a tight scoff, eyes sharpening behind gold rims as he calculates how to keep the parlor witnesses in line."
        else:
            sig = ClassifiedSignal("verified_trust_proof", ("relayed_case_update",), "positive", "investigative_update", 0.82, 0.84, 0.15, ref_tuple, (("agent.player_trust", 0.18), ("agent.suspicion_spike", 0.08)))
            react_zh = f"对方听罢你转述的「{claim_title_zh}」，神色微动，暗暗记在了心上。"
            react_en = f"Hearing your relayed finding ({claim_title_en}), they absorb it quietly and file it away."

        mr_step = self.bridge.step_actor(
            actor=target_actor,
            event_kind=sig.event_kind,
            signal=sig,
            active_blocks=active_blocks,
            elapsed_minutes=0.0,
            utterance=claim_title_zh,
            llm_config=llm_config,
        )
        outcomes = self.adjudicate_all_candidates(
            actor=target_actor, pool=pool, ws=ws, wt=wt, callbacks=callbacks, llm_config=llm_config,
        )
        log_fog(ts, f"认知传话 → {target_zh}：「{claim_title_zh}」。{react_zh}", f"Epistemic relay -> {target_en}: \"{claim_title_en}\". {react_en}")
        self._record(target_actor, f"relay-{claim_id}", "EPISTEMIC_RELAY", "completed", f"relayed:{claim_id}")
        return {
            "ok": True,
            "target_actor": target_actor,
            "claim_id": claim_id,
            "written_sb_id": sb_id,
            "reaction_zh": react_zh,
            "reaction_en": react_en,
            "mr_step": mr_step,
            "arbiter_outcomes": outcomes,
        }

    def run_unseen_room_simulation(
        self,
        *,
        pool: Any,
        ws: dict[str, Any],
        wt: dict[str, Any],
        callbacks: dict[str, Any],
    ) -> dict[str, Any] | None:
        """Bounded action-stepped unseen-room NPC<->NPC exchange (<=1 exchange per step)."""
        fired = set(ws.get("unseen_exchanges_fired") or [])
        player_room = ws.get("player_room")
        locs = ws.get("actor_locations") or {}
        by_room: dict[str, list[str]] = {}
        for aid, r in locs.items():
            if r != player_room and not self._actor_is_detained(ws, aid):
                by_room.setdefault(r, []).append(aid)

        write_sb = callbacks["write_sb"]
        log_fog = callbacks["log_fog"]
        push_toast = callbacks["push_toast"]
        ts = self.bridge.clock.now().strftime("%Y-%m-%dT%H:%M:%SZ")

        # Pair 1: Clara <-> Evelyn unseen rumor relay in parlor once Clara trusts Lyndon or witnessed tamper
        for r, members in by_room.items():
            mset = set(members)
            if {"clara", "evelyn"}.issubset(mset) and "unseen_clara_evelyn_rumor" not in fired:
                clara_trust = self.bridge.actors["clara"].current_affect.get("agent.player_trust", 0.4)
                clara_sbs = self._active_sb_map(pool, "clara")
                has_news = clara_trust >= 0.58 or any("目击毁证" in set(getattr(b, "facets", []) or []) or "转述证词" in set(getattr(b, "facets", []) or []) for b in clara_sbs.values())
                if has_news:
                    ws.setdefault("unseen_exchanges_fired", []).append("unseen_clara_evelyn_rumor")
                    ev_sb = write_sb(
                        actor="evelyn",
                        speaker="clara",
                        content="（无人房低语）伊芙琳小姐，林登公证人查到的书房冷茶绝非偶然，请千万提防有人在衣帽间做手脚。",
                        text="克拉拉在无人大厅悄悄向伊芙琳传递书房毒茶与衣帽间异动流言",
                        facets=["流言传闻", "幕后暗涌"],
                        standing=False,
                    )
                    ev_active = [
                        {"global_id": gid, "lifecycle": "active", "facets": list(getattr(b, "facets", []) or []), "text": b.text}
                        for gid, b in self._active_sb_map(pool, "evelyn").items()
                    ]
                    sig = ClassifiedSignal("rumor_relay", ("ally_warning_received",), "positive", "cautious_alliance", 0.82, 0.82, 0.10, (ev_sb,) if ev_sb else (), (("agent.player_trust", 0.14), ("agent.suspicion_spike", -0.12)))
                    self.bridge.step_actor(actor="evelyn", event_kind="rumor_relay", signal=sig, active_blocks=ev_active, elapsed_minutes=0.0)
                    fog_zh = "楼下大厅隐约传来两名女子压低嗓音的急促交谈，见楼梯有动静便立刻戛然而止。"
                    fog_en = "Hushed, urgent women's voices drift up from the parlor below, falling abruptly silent as the stairs creak."
                    log_fog(ts, fog_zh, fog_en)
                    push_toast("别室低语", fog_zh, "fog", "Hushed Voices Elsewhere", fog_en)
                    return self._record("clara", "unseen_clara_evelyn_rumor", "RUMOR_RELAY", "completed", f"unseen_room:{r}")

            # Pair 2: Marcus <-> Oliver unseen pressure exchange when Marcus is alarmed & player is elsewhere
            if {"marcus", "oliver"}.issubset(mset) and "unseen_marcus_oliver_pressure" not in fired:
                marcus_alarm = self.bridge.actors["marcus"].current_affect.get("agent.alarm", 0.2)
                if marcus_alarm >= 0.45:
                    ws.setdefault("unseen_exchanges_fired", []).append("unseen_marcus_oliver_pressure")
                    has_lev = self._has_active_private_leverage(pool, "oliver")
                    if has_lev:
                        ol_sb = write_sb(
                            actor="oliver",
                            speaker="marcus",
                            content="（别室压迫）奥利弗，公证人正在四处打听酒馆和酒窖，你心里清楚该闭嘴。",
                            text="马库斯趁林登不在大厅低声警告奥利弗咬死酒馆与酒窖口风",
                            facets=["流言传闻", "幕后施压"],
                            standing=False,
                        )
                        ol_active = [
                            {"global_id": gid, "lifecycle": "active", "facets": list(getattr(b, "facets", []) or []), "text": b.text}
                            for gid, b in self._active_sb_map(pool, "oliver").items()
                        ]
                        sig = ClassifiedSignal("coercion_whisper", ("unseen_pressure_received",), "negative", "coerced_anxiety", 0.84, 0.84, 0.10, (ol_sb,) if ol_sb else (), (("agent.alarm", 0.22), ("agent.agitation", 0.25)))
                        self.bridge.step_actor(actor="oliver", event_kind="coercion_whisper", signal=sig, active_blocks=ol_active, elapsed_minutes=0.0)
                        fog_zh = "隔壁房门缝里漏出一声短促低沉的警告，紧接着是瓷盘轻碰托盘的慌乱声响。"
                        fog_en = "A low, clipped warning slips past an adjacent doorway, followed by the nervous rattle of china on a tray."
                        log_fog(ts, fog_zh, fog_en)
                        push_toast("别室暗流", fog_zh, "warn", "Undertow in Another Room", fog_en)
                        return self._record("marcus", "unseen_marcus_oliver_pressure", "RUMOR_RELAY", "completed", f"unseen_room:{r}")
                    else:
                        # Oliver's leverage was [REDACTED] -> unseen pressure fails cleanly!
                        return self._record("marcus", "unseen_marcus_oliver_pressure", "RUMOR_RELAY", "blocked", "leverage_redacted_refused")
        return None

    def record_external_hold(
        self,
        *,
        actor: str,
        source: str = "subagent_night",
        reason: str = "hold_steady",
        phase: str | None = None,
    ) -> dict[str, Any]:
        """Audit explicit HOLD_STEADY proposals submitted during night_actions."""
        ts_slug = self.bridge.clock.now().strftime("%H%M")
        return self._record(
            actor,
            f"intent-{actor}-{source}-{ts_slug}-hold_steady",
            "HOLD_STEADY",
            "completed",
            reason,
            phase=phase or self._current_phase,
            source=source,
        )

    def _record(
        self,
        actor: str,
        intent_id: str,
        verb: str,
        outcome: str,
        reason: str,
        articulation_fallback: str | None = None,
        phase: str | None = None,
        source: str | None = None,
    ) -> dict[str, Any]:
        resolved_source = source
        if not resolved_source and actor in self.bridge.actors:
            meta = self.bridge.actors[actor].intent_meta.get(intent_id)
            if isinstance(meta, dict) and meta.get("source"):
                resolved_source = str(meta["source"])
        entry = {
            "at": self.bridge.clock.now().strftime("%Y-%m-%dT%H:%M:%SZ"),
            "phase": phase or self._current_phase,
            "source": resolved_source or "builtin_mr",
            "actor": actor,
            "intent_id": intent_id,
            "verb": verb,
            "outcome": outcome,
            "reason": reason,
            "articulation_fallback": articulation_fallback,
        }
        self.arbiter_log.append(entry)
        self.arbiter_log = self.arbiter_log[-64:]
        return entry
