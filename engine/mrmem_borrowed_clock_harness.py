#!/usr/bin/env python3
"""Greystone Manor v3 ("Borrowed Clock" / 《借钟补刀》) — Real MR-Mem Cognitive Engine CLI.

Architectural upgrades over v2:
  1. Claim-Pair Contradiction Adjudication (`press-claim` & `adjudicate-stage`) replacing
     backpack EV_* item bags; player red-pen pairings map 1:1 to MR-Mem `contradicts` edges.
  2. 3-Tier Layered Defense State Machine (`L0 -> L1 -> L2`, 90-110 char cap, 1 fact/turn)
     eliminating 200-word info-dump confessions.
  3. 8-Slot World Tick + `A -> A'` Evidence Conservation Law (0% softlock guarantee):
     unwatched evidence degrades from easy intact state `A` into harder cross-proof state `A'`.
  4. Dual-Track Night 1 (`03:15`) Escalation Engine:
     - Track A (Black-Pen Backfire): Marcus assaults Oliver & hides behind Lyndon's own
       `[REDACTED]` seal over 22:00-22:10 -> Day 2 `unseal-fraud` lawfully pierces the
       tombstone via native MR-Mem `as_of` judicial audit!
     - Track B (Clean Night Alliance): Marcus bribes/intimidates Oliver overnight via real
       MR-Mem NPC-to-NPC suppression write -> Day 2 player cracks overnight amnesia alliance!
  5. Three Realism Locks (Armed Escort Deputy Barton, Rival-Killers Prisoner's Dilemma,
     Day-6 Steam Snowplow Reckoning) + ALL v2/v2.1 fixes (P1-A..P3 & E1..E3) baked in.

Zero paid API calls. Zero modifications to MR-Mem repo.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path
from typing import Any

import numpy as np

PACK_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CARTRIDGE_DIR = PACK_ROOT / "cartridge"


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
TENANT_PREFIX = "greystone_v3"


def local_ngram_encode(texts: list[str], dim: int = 512) -> np.ndarray:
    """Zero-download deterministic char 2/3-gram hashing encoder (L2-normalized)."""
    out = np.zeros((len(texts), dim), dtype=np.float32)
    for i, t in enumerate(texts):
        s = (t or "").strip().lower()
        for n in (2, 3):
            for j in range(max(0, len(s) - n + 1)):
                h = int(hashlib.blake2b(s[j : j + n].encode("utf-8"), digest_size=4).hexdigest(), 16)
                out[i, h % dim] += 1.0
        norm = float(np.linalg.norm(out[i]))
        if norm > 0.0:
            out[i] /= norm
    return out


def detect_bge_dir(explicit: str | None) -> Path | None:
    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit))
    env_dir = os.environ.get("MRMEM_BGE_DIR")
    if env_dir:
        candidates.append(Path(env_dir))
    candidates.extend([
        PACK_ROOT / "models" / "bge_small_zh_v1_5",
        Path("/tmp/bge_small_zh_v1_5"),
    ])
    for c in candidates:
        if c.exists() and any(c.glob("*.onnx")):
            return c.resolve()
    return None


def open_pool(run_dir: Path, mrmem_repo: Path, bge_dir: str | None = None):
    sys.path.insert(0, str(mrmem_repo / "src"))
    from mr_mem_aml.truespan.service import _make_bge_onnx_encoder
    from mr_mem_aml.truespan.tenant_pool import TenantTrueSpanPool

    resolved_bge = detect_bge_dir(bge_dir)
    if resolved_bge is not None:
        encode_fn = _make_bge_onnx_encoder(resolved_bge)
        encoder_id = f"BAAI/bge-small-zh-v1.5 ({resolved_bge})"
    else:
        encode_fn = lambda texts: local_ngram_encode(texts, dim=512)
        encoder_id = "local-ngram-512"

    pool = TenantTrueSpanPool(
        data_dir=run_dir / "minds",
        tenant_isolation="per_user",
        max_loaded_tenants=16,
        compile_profile="companion",
        encode_fn=encode_fn,
        encoder_id=encoder_id,
        vector_dim=512,
    )
    return pool, encoder_id


def load_json(p: Path) -> dict[str, Any]:
    return json.loads(p.read_text(encoding="utf-8"))


def save_json(p: Path, obj: dict[str, Any]) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def print_json(obj: Any) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def trust_band(trust: float) -> str:
    if trust >= 0.65:
        return "high(巴顿副官高度配合，公证权威稳固)"
    if trust >= 0.45:
        return "mid(孤宅暗生猜忌，须防程序瑕疵)"
    return "danger(信任濒临崩盘，<=0.30 巴顿副官将依法暂停你的调查权！)"


def apply_trust(ws: dict[str, Any], delta: float) -> None:
    ws["jury_trust"] = round(max(0.20, min(0.95, ws["jury_trust"] + delta)), 2)
    if ws["jury_trust"] <= 0.30 and not ws.get("day2_reckoning_done"):
        ws["backfire_ending"] = True


def grant_claims(ws: dict[str, Any], claim_ids: list[str]) -> list[str]:
    added: list[str] = []
    for cid in claim_ids:
        c = cid.strip()
        if c and c not in ws["notebook_claims"]:
            ws["notebook_claims"].append(c)
            added.append(c)
    return added


def render_notebook_claims(ws: dict[str, Any], wt: dict[str, Any]) -> list[dict[str, Any]]:
    cat = wt["claims_catalog"]
    out = []
    for cid in ws["notebook_claims"]:
        meta = cat.get(cid, {"source": "现场记录", "time_window": "—", "text": cid})
        out.append({"claim_id": cid, "time_window": meta["time_window"], "source": meta["source"], "text": meta["text"]})
    return out


def build_scene_ambient(ws: dict[str, Any], wt: dict[str, Any], actor_id: str) -> dict[str, Any]:
    """[P3] Read-only scene, blizzard weather, and Deputy Barton realism anchor."""
    loc = ws["actor_locations"].get(actor_id, "parlor")
    room = wt["rooms"].get(loc, {})
    day = ws.get("day", 1)
    barton_note = (
        "佩左轮手枪的联邦护送副官巴顿正锁死枪柜并把守二楼楼梯口（严禁暴力越矩）。"
        if not ws.get("act1_victor_broken")
        else "佩左轮手枪的联邦护送副官巴顿正把守二楼书房外通宵看押被反锁的索恩（严禁暴力越矩）。"
    )
    weather = (
        "北境联邦历七六年一月十日深夜 · 暴风雪封死石拱吊桥且压断有线电报杆（窗外只有暴雪与寒风，绝无雨水，严禁写成雨夜或使用现代设备！）"
        if day == 1
        else "北境联邦历七六年一月十一日清晨 · 暴雪初歇但厚雪深埋盘山道、距蒸汽除雪车抵达尚余四日（窗外白雪皑皑，绝无雨水或现代设备！）"
    )
    return {
        "era_and_weather_guard": weather,
        "order_guard_deputy_barton": barton_note,
        "day": day,
        "night1_track": ws.get("night1_track"),
        "clock_iso": ws["clock_iso"],
        "current_room_id": loc,
        "current_room_name": room.get("name", loc),
        "room_atmosphere": room.get("atmosphere", room.get("description", "")),
        "others_in_same_room": [a for a, r in ws["actor_locations"].items() if r == loc and a != actor_id],
    }


def serialize_stored_sb(
    b: Any,
    include_superseded_prefix: bool = False,
    visible_ids: set[str] | None = None,
) -> dict[str, Any]:
    """[P1-A, P2-C & E1] Exact MR-Mem StoredSB fields with strict as_of causal edge filtering."""
    updated_by = list(getattr(b, "updated_by", []) or [])
    updates = list(getattr(b, "updates", []) or [])
    contradicts = list(getattr(b, "contradicts", []) or [])
    contradicted_by = list(getattr(b, "contradicted_by", []) or [])
    after = list(getattr(b, "after", []) or [])
    continued_by = list(getattr(b, "continued_by", []) or [])
    forgets = list(getattr(b, "forgets", []) or [])
    if visible_ids is not None:
        updated_by = [x for x in updated_by if x in visible_ids]
        contradicted_by = [x for x in contradicted_by if x in visible_ids]
        continued_by = [x for x in continued_by if x in visible_ids]
    text = b.text
    if include_superseded_prefix and updated_by:
        text = f"[历史旧看法 · 已被 {','.join(updated_by)} 修正] {b.text}"
    return {
        "global_id": b.global_id,
        "lifecycle": b.lifecycle,
        "standing": bool(getattr(b, "standing", False)),
        "timestamp": b.timestamp,
        "occurred_at_hint": b.occurred_at_hint,
        "facets": list(b.facets or []),
        "is_superseded": bool(updated_by),
        "updates": updates,
        "updated_by": updated_by,
        "contradicts": contradicts,
        "contradicted_by": contradicted_by,
        "after": after,
        "continued_by": continued_by,
        "forgets": forgets,
        "text": text,
    }


def check_world_ticks(ws: dict[str, Any], run_dir: Path) -> list[dict[str, Any]]:
    """Day-1 World Tick `A -> A'` Evidence Conservation Engine (0% softlock guarantee!)."""
    if ws.get("day", 1) != 1 or ws.get("act1_victor_broken"):
        return []
    events: list[dict[str, Any]] = []
    fired = set(ws.get("world_ticks_fired", []))
    slots = ws["slots_left"]

    # Tick 1 (slots <= 5): If Evelyn's L0 misjudgment isn't broken yet, Victor applies secondary pressure!
    if slots <= 5 and "tick_d1_slot5_evelyn" not in fired:
        ws["world_ticks_fired"].append("tick_d1_slot5_evelyn")
        if ws["npc_defense_tier"].get("evelyn", "L0") == "L0":
            ws["evelyn_pressure_escalated"] = True
            ts = ws["clock_iso"]
            pool, _ = open_pool(run_dir, Path(ws["mrmem_repo"]), ws.get("bge_dir"))
            try:
                ws["turn_seq"] += 1
                pool.add({
                    "user_id": f"{TENANT_PREFIX}::evelyn",
                    "session_id": f"worldtick_d1_slot5_evelyn_t{ws['turn_seq']:03d}",
                    "compile_profile": "companion",
                    "occurred_at_hint": ts[:10],
                    "messages": [{
                        "role": "user", "speaker": "victor", "timestamp": ts,
                        "content": "（后台暗流）索恩借端茶之机低声警告伊芙琳：画廊虚假承兑汇票底单仍锁在他手头，敢开口便一起沉船。",
                    }],
                    "inline_proposal": {"v": 1, "items": [{
                        "action": "new", "anchors": ["msg:0"],
                        "text": "索恩后台以画廊财务把柄完成二次施压令伊芙琳愈发缄口唯有证明有人栽赃画箱方能令其反戈",
                        "facets": ["后台施压", "世界推进"], "standing": True, "occurred_at_hint": ts[:10],
                    }]},
                })
            finally:
                pool.close()
            fog = "【孤宅暗流】一楼壁炉旁，索恩似乎压低嗓音对伊芙琳说了句什么；伊芙琳脸色骤冷，将手中纸牌合拢按在桌面上。"
            ws["observed_fog_log"].insert(0, {"at": ts, "text": fog})
            ws["gm_causal_log"].insert(0, {"at": ts, "note": "[WORLD_TICK:slot5] Evelyn pressure escalated (requires cloakroom trunk A or A' to break L0)"})
            events.append({"tick": "tick_d1_slot5_evelyn", "fog_hint": fog})

    # Tick 2 (slots <= 2): If cloakroom trunk hasn't been inspected intact, Marcus scorches the label -> A'!
    if slots <= 2 and "tick_d1_slot2_trunk_label" not in fired:
        ws["world_ticks_fired"].append("tick_d1_slot2_trunk_label")
        if "C_EVELYN_TRUNK_STOLEN" not in ws["notebook_claims"]:
            ws["cloakroom_trunk_state"] = "A_PRIME_SCORCHED"
            ts = ws["clock_iso"]
            fog = "【孤宅暗流】一楼壁炉火光突然蹿亮了一瞬，空气里隐约飘过一丝烧焦烫金厚纸的淡淡糊味……（衣帽间画箱状态已从原态 A 蜕变为 A'，绝无死档！）"
            ws["observed_fog_log"].insert(0, {"at": ts, "text": fog})
            ws["gm_causal_log"].insert(0, {"at": ts, "note": "[WORLD_TICK:slot2] Cloakroom KCN label scorched -> A_PRIME_SCORCHED (C_FIREPLACE_KCN_LABEL_A_PRIME)"})
            events.append({"tick": "tick_d1_slot2_trunk_label", "fog_hint": fog})

    return events


# ---------------------------------------------------------------------------
# Subcommands
# ---------------------------------------------------------------------------

def cmd_init(args: argparse.Namespace) -> None:
    run_dir = Path(args.run_dir).resolve()
    mrmem_repo = Path(args.mrmem_repo).resolve()
    if run_dir.exists() and args.force:
        shutil.rmtree(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)

    wt = load_json(DEFAULT_CARTRIDGE_DIR / "borrowed_clock_world_v3.json")
    pre = load_json(DEFAULT_CARTRIDGE_DIR / "borrowed_clock_preingest_6actors_v3.json")

    pool, encoder_id = open_pool(run_dir, mrmem_repo, args.bge_dir)
    ingested: dict[str, int] = {}
    try:
        for aid, sdata in pre["shards"].items():
            cnt = 0
            for w in sdata["windows"]:
                pool.add({
                    "user_id": sdata["tenant_user_id"],
                    "session_id": w["session_id"],
                    "compile_profile": "companion",
                    "occurred_at_hint": w.get("occurred_at_hint"),
                    "messages": w["messages"],
                    "inline_proposal": w["inline_proposal"],
                })
                cnt += 1
            ingested[aid] = cnt
    finally:
        pool.close()

    ws = {
        "schema": "greystone_borrowed_clock_harness_v3",
        "mrmem_repo": str(mrmem_repo),
        "bge_dir": str(detect_bge_dir(args.bge_dir)) if detect_bge_dir(args.bge_dir) else None,
        "encoder_id": encoder_id,
        "day": 1,
        "phase": "day1_late_night",
        "clock_iso": "2026-01-10T23:15:00Z",
        "slots_left": wt["rules"]["day1_initial_slots"],
        "jury_trust": wt["rules"]["initial_trust"],
        "redaction_debts": 0,
        "backfire_ending": False,
        "act1_victor_broken": False,
        "day2_reckoning_done": False,
        "marcus_fraud_unsealed": False,
        "night1_track": None,
        "ending_code": None,
        "player_room": "study",
        "actor_locations": dict(wt["rules"]["day1_initial_locations"]),
        "npc_defense_tier": {"clara": "L0", "evelyn": "L0", "oliver": "L0", "grace": "L0", "marcus": "L0"},
        "cloakroom_trunk_state": "A_INTACT",
        "negatives_state": "A_INTACT",
        "evelyn_pressure_escalated": False,
        "world_ticks_fired": [],
        "notebook_claims": ["C_VICTOR_2230", "C_MARCUS_DENIES_MOTIVE"],
        "inspected_methods": [],
        "redacted_actors": [],
        "redaction_pre_seal_ts": {},
        "last_live_sb_id": {},
        "night_epiphanies": {},
        "turn_seq": 0,
        "observed_fog_log": [
            {
                "at": "2026-01-10T23:10:00Z",
                "text": "暴雪封桥、电报断线之夜，随行配枪的巴顿副官于 23:05 顶雪从门房归来，随众人撞开二楼书房门发现亚瑟伏案气绝；巴顿当即锁死猎枪柜把守楼梯口，索恩医生指着停在 22:30 的碎裂德国座钟当众宣布老爷死于四十分钟前突发心衰。",
            }
        ],
        "gm_causal_log": [],
    }
    save_json(run_dir / "world_state.json", ws)
    print_json({
        "ok": True,
        "run_dir": str(run_dir),
        "encoder_id": encoder_id,
        "ingested_windows": ingested,
        "initial_state": {
            "day": ws["day"],
            "clock_iso": ws["clock_iso"],
            "slots_left": ws["slots_left"],
            "jury_trust": ws["jury_trust"],
            "deputy_barton": wt["rules"]["escort_deputy"]["name"],
            "actor_locations": ws["actor_locations"],
            "notebook_claims": ws["notebook_claims"],
        },
    })


def cmd_status(args: argparse.Namespace) -> None:
    run_dir = Path(args.run_dir).resolve()
    ws = load_json(run_dir / "world_state.json")
    wt = load_json(DEFAULT_CARTRIDGE_DIR / "borrowed_clock_world_v3.json")
    room = wt["rooms"][ws["player_room"]]
    actors_here = [a for a, loc in ws["actor_locations"].items() if loc == ws["player_room"]]
    print_json({
        "day": ws["day"],
        "phase": ws["phase"],
        "night1_track": ws["night1_track"],
        "clock_iso": ws["clock_iso"],
        "slots_left": ws["slots_left"],
        "jury_trust": ws["jury_trust"],
        "trust_band": trust_band(ws["jury_trust"]),
        "redaction_debts": ws["redaction_debts"],
        "redacted_actors": ws["redacted_actors"],
        "marcus_fraud_unsealed": ws["marcus_fraud_unsealed"],
        "backfire_ending": ws["backfire_ending"],
        "act1_victor_broken": ws["act1_victor_broken"],
        "day2_reckoning_done": ws["day2_reckoning_done"],
        "ending_code": ws["ending_code"],
        "world_evidence_states": {
            "cloakroom_trunk_state": ws["cloakroom_trunk_state"],
            "negatives_state": ws["negatives_state"],
            "evelyn_pressure_escalated": ws["evelyn_pressure_escalated"],
        },
        "npc_defense_tier": ws["npc_defense_tier"],
        "player_room": ws["player_room"],
        "room_name": room["name"],
        "room_description": room["description"],
        "inspectables_here": room["inspectables"],
        "actors_in_room": actors_here,
        "actor_locations": ws["actor_locations"],
        "notebook_claims": render_notebook_claims(ws, wt),
        "recent_1st_person_observations": ws["observed_fog_log"][:6],
    })


def cmd_move_player(args: argparse.Namespace) -> None:
    run_dir = Path(args.run_dir).resolve()
    ws = load_json(run_dir / "world_state.json")
    wt = load_json(DEFAULT_CARTRIDGE_DIR / "borrowed_clock_world_v3.json")
    ws["player_room"] = args.room
    save_json(run_dir / "world_state.json", ws)
    room = wt["rooms"][args.room]
    actors_here = [a for a, loc in ws["actor_locations"].items() if loc == args.room]
    print_json({
        "ok": True, "player_room": args.room, "room_name": room["name"],
        "room_description": room["description"], "inspectables_here": room["inspectables"], "actors_in_room": actors_here,
    })


def cmd_inspect(args: argparse.Namespace) -> None:
    run_dir = Path(args.run_dir).resolve()
    ws = load_json(run_dir / "world_state.json")
    wt = load_json(DEFAULT_CARTRIDGE_DIR / "borrowed_clock_world_v3.json")
    if ws.get("backfire_ending"):
        print_json({"ok": False, "error": "backfire_ending_triggered", "hint": "公信力已跌破 0.30，巴顿副官已暂停你的调查权，请 rollback 回档。"})
        return

    cu = wt["forensics"].get(args.target)
    if not cu:
        print_json({"ok": False, "error": f"unknown target: {args.target}", "valid_targets": list(wt["forensics"].keys())})
        return
    if not args.zone:
        out_zones = {
            zid: {"name": z["name"], "methods": [{"id": mid, "label": m["label"]} for mid, m in z["methods"].items()]}
            for zid, z in cu["zones"].items()
        }
        print_json({"ok": True, "target": args.target, "title": cu["title"], "room": cu["room"], "zones": out_zones})
        return

    zone = cu["zones"].get(args.zone)
    if not zone:
        print_json({"ok": False, "error": f"unknown zone: {args.zone}", "valid_zones": list(cu["zones"].keys())})
        return
    m = zone["methods"].get(args.method)
    if not m:
        print_json({"ok": False, "error": f"unknown method: {args.method}", "valid_methods": list(zone["methods"].keys())})
        return

    ws["player_room"] = cu["room"]
    # Support dynamic A -> A' inspection state!
    state_flag_key = cu.get("supports_a_prime_flag")
    is_a_prime = bool(state_flag_key and str(ws.get(state_flag_key, "")).startswith("A_PRIME"))
    claim_id = m.get("claim_id_a_prime") if (is_a_prime and m.get("claim_id_a_prime")) else m.get("claim_id")
    observation = m.get("observation_a_prime") if (is_a_prime and m.get("observation_a_prime")) else m["observation"]

    mkey = f"{args.target}:{args.method}:{'AP' if is_a_prime else 'A'}"
    first_time = mkey not in ws["inspected_methods"]
    if first_time:
        ws["inspected_methods"].append(mkey)
        ws["slots_left"] = max(0, ws["slots_left"] - m["cost"])
        if m.get("trust_delta"):
            apply_trust(ws, float(m["trust_delta"]))

    added = grant_claims(ws, [claim_id] if claim_id else [])
    ws["observed_fog_log"].insert(0, {"at": ws["clock_iso"], "text": f"[勘验:{cu['title']}] {observation}"})
    tick_events = check_world_ticks(ws, run_dir) if first_time else []
    save_json(run_dir / "world_state.json", ws)

    print_json({
        "ok": True,
        "first_time": first_time,
        "evidence_state_mode": "A_PRIME" if is_a_prime else "A_INTACT",
        "observation_for_player": observation,
        "new_claim_unlocked": added[0] if added else None,
        "reckless_alert_for_gm": bool(m.get("reckless")),
        "world_tick_events": tick_events,
        "jury_trust": ws["jury_trust"],
        "trust_band": trust_band(ws["jury_trust"]),
        "slots_left": ws["slots_left"],
        "backfire_ending": ws["backfire_ending"],
    })


def cmd_recall(args: argparse.Namespace) -> None:
    """[P1-A, P2-C, P3 & E1] Strict per-NPC isolated MR-Mem recall packet."""
    run_dir = Path(args.run_dir).resolve()
    ws = load_json(run_dir / "world_state.json")
    wt = load_json(DEFAULT_CARTRIDGE_DIR / "borrowed_clock_world_v3.json")
    uid = f"{TENANT_PREFIX}::{args.actor}"
    pool, _ = open_pool(run_dir, Path(ws["mrmem_repo"]), ws.get("bge_dir"))
    try:
        search_payload: dict[str, Any] = {"user_id": uid, "query": args.query, "include_spans": True}
        if args.as_of:
            search_payload["as_of"] = args.as_of
        sr = pool.search(search_payload)
        tl = pool.export_timeline({"user_id": uid, **({"as_of": args.as_of} if args.as_of else {})})

        with pool.lease(uid) as svc:
            visible_raw = [
                b for b in svc.runtime.store.blocks
                if b.lifecycle == "active" and (not args.as_of or (b.timestamp or "") <= args.as_of)
            ]
            visible_ids = {b.global_id for b in visible_raw} if args.as_of else None
            active_blocks = [
                serialize_stored_sb(b, include_superseded_prefix=True, visible_ids=visible_ids)
                for b in visible_raw
            ]
            archived_count = sum(1 for b in svc.runtime.store.blocks if b.lifecycle != "active")
    finally:
        pool.close()

    formatted_summaries = []
    for s in sr.get("summaries", []):
        s2 = dict(s)
        eff_upd = list(s2.get("updated_by") or [])
        if visible_ids is not None:
            eff_upd = [x for x in eff_upd if x in visible_ids]
            s2["updated_by"] = eff_upd
        if eff_upd:
            s2["text"] = f"[历史旧看法 · 已被 {','.join(eff_upd)} 修正] {s2['text']}"
        formatted_summaries.append(s2)

    cur_tier = ws["npc_defense_tier"].get(args.actor, "N/A")
    tier_cfg = (wt["defense_layers"].get(args.actor) or {}).get(cur_tier, {})

    print_json({
        "isolated_tenant": uid,
        "actor": args.actor,
        "scene_ambient": build_scene_ambient(ws, wt, args.actor),
        "defense_state": {
            "current_tier": cur_tier,
            "posture_guidance": tier_cfg.get("posture", "按当前分片最新认知克制回应。"),
            "reply_budget_rule": "硬限 90-110 字；单轮最多吐出 1 条新事实；禁止 200 字倒豆子独白！",
        },
        "jury_trust_perceived": ws["jury_trust"],
        "trust_band": trust_band(ws["jury_trust"]),
        "as_of": args.as_of or ws["clock_iso"],
        "recalled_summaries": formatted_summaries,
        "recalled_true_spans": sr.get("spans", []),
        "conflict_pairs": sr.get("conflict_pairs", []),
        "forget_tombstones": sr.get("forget_tombstones", []),
        "active_blocks_in_own_shard": active_blocks,
        "sealed_or_archived_block_count": archived_count,
        "timeline_span_count": len(tl.get("spans", [])),
    })


def cmd_commit_turn(args: argparse.Namespace) -> None:
    """[P1-B, P2-B, P2-C & E3] Commit live turn into real MR-Mem with standing inheritance,
    automatic `after` causal chaining, `--sin-text` decoupling, and World Tick check."""
    run_dir = Path(args.run_dir).resolve()
    ws = load_json(run_dir / "world_state.json")
    uid = f"{TENANT_PREFIX}::{args.actor}"
    ws["turn_seq"] += 1
    ts = args.timestamp or ws["clock_iso"]
    ws["clock_iso"] = ts
    sid = f"live_d{ws['day']}_t{ws['turn_seq']:03d}_{args.actor}"

    action = args.memory_action
    target_ids = [x.strip() for x in (args.target_ids or "").split(",") if x.strip()]
    prev_live_id = (ws.get("last_live_sb_id") or {}).get(args.actor)

    pool, _ = open_pool(run_dir, Path(ws["mrmem_repo"]), ws.get("bge_dir"))
    try:
        inherited_standing = bool(args.standing)
        if action == "updates" and target_ids:
            with pool.lease(uid) as svc:
                tset = set(target_ids)
                for b in svc.runtime.store.blocks:
                    if b.global_id in tset and getattr(b, "standing", False):
                        inherited_standing = True
                        break

        anchors = ["msg:0", "msg:1"] if args.reply else ["msg:0"]
        facet_list = [f.strip() for f in (args.facets or "现场对话").split(",") if f.strip()]
        primary_item: dict[str, Any] = {
            "action": action,
            "anchors": anchors,
            "text": args.memory_text,
            "facets": facet_list,
            "standing": inherited_standing,
            "occurred_at_hint": args.occurred_at or ts[:10],
        }
        if action == "updates" and target_ids:
            primary_item["updates"] = target_ids
        if action == "contradicts" and target_ids:
            primary_item["contradicts"] = target_ids
        if prev_live_id and action == "new":
            primary_item["after"] = [prev_live_id]

        items = [primary_item]
        if args.sin_text:
            items.append({
                "action": "new",
                "anchors": anchors,
                "text": args.sin_text,
                "facets": ["私罪把柄", "谈判私罪关联"],
                "standing": True,
                "occurred_at_hint": args.occurred_at or ts[:10],
            })

        msgs = [{"role": "user", "speaker": args.speaker, "timestamp": ts, "content": args.utterance}]
        if args.reply:
            msgs.append({"role": "assistant", "speaker": args.actor, "timestamp": ts, "content": args.reply})

        pool.add({
            "user_id": uid,
            "session_id": sid,
            "compile_profile": "companion",
            "occurred_at_hint": args.occurred_at or ts[:10],
            "messages": msgs,
            "inline_proposal": {"v": 1, "items": items},
        })
        with pool.lease(uid) as svc:
            created_blocks = [b.global_id for b in svc.runtime.store.blocks[-len(items):]]
            total_blocks = len(svc.runtime.store.blocks)
    finally:
        pool.close()

    ws.setdefault("last_live_sb_id", {})[args.actor] = created_blocks[0]
    if any(k in "".join(facet_list) for k in ("清晨", "顿悟", "醒悟", "梦境", "回溯")):
        ws.setdefault("night_epiphanies", {})[args.actor] = {
            "at": ts, "block_id": created_blocks[0], "text": args.memory_text,
        }

    added_claims = grant_claims(ws, [x.strip() for x in (args.grant_claims or "").split(",") if x.strip()])
    if args.trust_delta:
        apply_trust(ws, float(args.trust_delta))
    tick_events: list[dict[str, Any]] = []
    if args.spend_slot:
        ws["slots_left"] = max(0, ws["slots_left"] - 1)
        tick_events = check_world_ticks(ws, run_dir)
    if args.fog_note:
        ws["observed_fog_log"].insert(0, {"at": ts, "text": args.fog_note})
    if args.gm_note:
        ws["gm_causal_log"].insert(0, {"at": ts, "note": args.gm_note})

    save_json(run_dir / "world_state.json", ws)
    print_json({
        "ok": True,
        "tenant": uid,
        "session_id": sid,
        "memory_action": action,
        "inherited_standing": inherited_standing,
        "chained_after": prev_live_id if (prev_live_id and action == "new") else None,
        "created_block_ids": created_blocks,
        "split_sin_item_created": bool(args.sin_text),
        "granted_claims": added_claims,
        "world_tick_events": tick_events,
        "total_blocks_in_shard": total_blocks,
        "jury_trust": ws["jury_trust"],
        "slots_left": ws["slots_left"],
        "backfire_ending": ws["backfire_ending"],
    })


def cmd_press_claim(args: argparse.Namespace) -> None:
    """[v3 SIGNATURE] Claim-Pair ⚡ Layered Defense Breaker (L0 -> L1 -> L2 -> BROKEN)."""
    run_dir = Path(args.run_dir).resolve()
    ws = load_json(run_dir / "world_state.json")
    wt = load_json(DEFAULT_CARTRIDGE_DIR / "borrowed_clock_world_v3.json")

    owned = set(ws["notebook_claims"])
    pair_list = [args.claim_a.strip(), args.claim_b.strip()]
    unowned = [c for c in pair_list if c not in owned]
    if unowned:
        print_json({"ok": False, "verdict": "REJECT_UNOWNED", "unowned_claims": unowned})
        return

    actor = args.actor
    cur_tier = ws["npc_defense_tier"].get(actor)
    tier_cfg = (wt["defense_layers"].get(actor) or {}).get(cur_tier)
    if not tier_cfg:
        print_json({"ok": False, "verdict": "NO_ACTIVE_DEFENSE_LAYER", "actor": actor, "current_tier": cur_tier})
        return

    # Evelyn World-Tick escalation check (A -> A' zero-softlock requirement)
    extra_req = tier_cfg.get("requires_extra_if_pressured") or []
    if actor == "evelyn" and ws.get("evelyn_pressure_escalated") and extra_req:
        if not (set(extra_req) & owned):
            print_json({
                "ok": True,
                "verdict": "REJECT_PRESS_NEED_TRUNK_PROOF",
                "actor": actor,
                "current_tier": cur_tier,
                "reason": "索恩已在后台借画廊把柄对伊芙琳完成二次施压；须先勘验衣帽间画箱或壁炉灰口证明有人盗取氰化钾栽赃她，她才肯松口！",
                "jury_trust": ws["jury_trust"],
            })
            return

    submitted_set = set(pair_list)
    matched = any(set(vp) == submitted_set for vp in tier_cfg["valid_pairs"])
    if not matched:
        apply_trust(ws, -0.05)
        ws["gm_causal_log"].insert(0, {"at": ws["clock_iso"], "note": f"[REJECT_PAIR:{actor}:{cur_tier}] {pair_list}"})
        save_json(run_dir / "world_state.json", ws)
        print_json({
            "ok": True, "verdict": "REJECT_PAIR", "actor": actor, "current_tier": cur_tier,
            "reason": "这两条命题尚未直接击穿对方当前防线，对方趁机稳住阵脚（公信 -5%）。",
            "jury_trust": ws["jury_trust"], "backfire_ending": ws["backfire_ending"],
        })
        return

    # Matched! Advance defense tier and register real MR-Mem `contradicts` edge inside target's shard!
    next_tier = tier_cfg["next_tier"]
    ws["npc_defense_tier"][actor] = next_tier
    unlocks = list(tier_cfg.get("unlocks_claims") or [])
    if actor == "oliver" and ws.get("night1_track") == "TRACK_B_CLEAN_NIGHT_ALLIANCE" and tier_cfg.get("track_b_extra_claim"):
        unlocks.append(tier_cfg["track_b_extra_claim"])
    added = grant_claims(ws, unlocks)
    apply_trust(ws, 0.03)

    ts = args.timestamp or ws["clock_iso"]
    ws["clock_iso"] = ts
    uid = f"{TENANT_PREFIX}::{actor}"
    pool, _ = open_pool(run_dir, Path(ws["mrmem_repo"]), ws.get("bge_dir"))
    conflict_target = None
    try:
        with pool.lease(uid) as svc:
            for b in reversed(svc.runtime.store.blocks):
                if b.lifecycle == "active":
                    conflict_target = b.global_id
                    break
        if conflict_target:
            ws["turn_seq"] += 1
            pool.add({
                "user_id": uid,
                "session_id": f"press_{actor}_{cur_tier}_t{ws['turn_seq']:03d}",
                "compile_profile": "companion",
                "occurred_at_hint": ts[:10],
                "messages": [{
                    "role": "user", "speaker": "player_lyndon", "timestamp": ts,
                    "content": f"林登在公证笔记本上划红线指证矛盾对（{args.claim_a} 冲突 {args.claim_b}），当场击穿 {actor} 的防线！",
                }],
                "inline_proposal": {"v": 1, "items": [{
                    "action": "contradicts",
                    "anchors": ["msg:0"],
                    "contradicts": [conflict_target],
                    "text": f"公证人以红笔命题矛盾对击穿{actor}当前防线并推进至新阶段",
                    "facets": ["红笔指证", "防线击穿"],
                    "standing": True,
                    "occurred_at_hint": ts[:10],
                }]},
            })
    finally:
        pool.close()

    ws["gm_causal_log"].insert(0, {"at": ts, "note": f"[PRESS_BREAK:{actor}] {cur_tier}->{next_tier} pair={pair_list} unlocked={added}"})
    save_json(run_dir / "world_state.json", ws)
    print_json({
        "ok": True,
        "verdict": "TIER_BROKEN",
        "actor": actor,
        "from_tier": cur_tier,
        "to_tier": next_tier,
        "contradicted_sb_id": conflict_target,
        "unlocked_claims": added,
        "next_posture_for_npc": tier_cfg["next_posture"],
        "jury_trust": ws["jury_trust"],
    })


def cmd_redact_deal(args: argparse.Namespace) -> None:
    """Surgical MR-Mem `forgets` recording pre-seal timestamp for Day 2 `as_of` fraud audit!"""
    run_dir = Path(args.run_dir).resolve()
    ws = load_json(run_dir / "world_state.json")
    uid = f"{TENANT_PREFIX}::{args.actor}"
    ts = args.timestamp or ws["clock_iso"]
    ws["clock_iso"] = ts
    ws["turn_seq"] += 1
    sid = f"redact_d{ws['day']}_t{ws['turn_seq']:03d}_{args.actor}"

    pool, _ = open_pool(run_dir, Path(ws["mrmem_repo"]), ws.get("bge_dir"))
    try:
        with pool.lease(uid) as svc:
            existing_timestamps = [b.timestamp for b in svc.runtime.store.blocks if b.timestamp]
            pre_seal_ts = max(existing_timestamps) if existing_timestamps else "2026-01-10T23:12:00Z"
            if args.forget_ids:
                target_sbs = [x.strip() for x in args.forget_ids.split(",") if x.strip()]
            else:
                facet_key = args.facet or "私罪把柄"
                target_sbs = [
                    b.global_id for b in svc.runtime.store.blocks
                    if b.lifecycle == "active" and facet_key in (b.facets or [])
                ]

        if not target_sbs:
            print_json({"ok": False, "error": "no matching active SBs to redact"})
            return

        # Ensure seal timestamp is strictly after pre_seal_ts so as_of=pre_seal_ts cleanly excludes the tombstone!
        if ts <= pre_seal_ts:
            ts = pre_seal_ts[:17] + "59Z"
            ws["clock_iso"] = ts

        pool.add({
            "user_id": uid,
            "session_id": sid,
            "compile_profile": "companion",
            "occurred_at_hint": ts[:10],
            "messages": [{
                "role": "user", "speaker": args.actor, "timestamp": ts,
                "content": "林登·莫尔公证人与我签下特许保密封口契约，局部涂黑封存我的私事片段，完整保留案发夜关键证词。",
            }],
            "inline_proposal": {"v": 1, "items": [{
                "action": "forgets",
                "anchors": ["msg:0"],
                "text": args.forget_summary or f"{args.actor}签下封口契约局部涂黑私事并保留关键证词",
                "forgets": target_sbs,
                "facets": ["封口契约"],
                "occurred_at_hint": ts[:10],
            }]},
        })

        banned_hits = None
        kept_hits = None
        redacted_preview = []
        if args.verify_banned:
            banned_hits = pool.session_search({"user_id": uid, "query": args.verify_banned, "match_mode": "literal"})["total_hits"]
        if args.verify_kept:
            kept_hits = pool.session_search({"user_id": uid, "query": args.verify_kept, "match_mode": "literal"})["total_hits"]
            sr = pool.search({"user_id": uid, "query": args.verify_kept, "include_spans": True})
            redacted_preview = [
                str(s.get("text") or s.get("full_text"))
                for s in (sr.get("spans") or [])
                if "[REDACTED]" in str(s.get("text") or s.get("full_text"))
            ]
    finally:
        pool.close()

    ws["redaction_debts"] += 1
    if args.actor not in ws["redacted_actors"]:
        ws["redacted_actors"].append(args.actor)
    ws.setdefault("redaction_pre_seal_ts", {})[args.actor] = pre_seal_ts
    added = grant_claims(ws, [x.strip() for x in (args.grant_claims or "").split(",") if x.strip()])
    tick_events: list[dict[str, Any]] = []
    if args.spend_slot:
        ws["slots_left"] = max(0, ws["slots_left"] - 1)
        tick_events = check_world_ticks(ws, run_dir)
    ws["gm_causal_log"].insert(0, {"at": ts, "note": f"[HUSH_SEAL] {args.actor} forgets={target_sbs} pre_seal_ts={pre_seal_ts} debts={ws['redaction_debts']}"})
    save_json(run_dir / "world_state.json", ws)

    print_json({
        "ok": True,
        "actor": args.actor,
        "sealed_sb_ids": target_sbs,
        "pre_seal_audit_ts": pre_seal_ts,
        "redaction_debts": ws["redaction_debts"],
        "granted_claims": added,
        "verify_banned_probe": args.verify_banned,
        "banned_hits_after_seal": banned_hits,
        "verify_kept_probe": args.verify_kept,
        "kept_hits_after_seal": kept_hits,
        "redacted_spans_preview": redacted_preview,
        "world_tick_events": tick_events,
        "slots_left": ws["slots_left"],
    })


def cmd_unseal_fraud(args: argparse.Namespace) -> None:
    """[v3 TRACK A SIGNATURE] Lawfully pierce own `forgets` tombstone via native MR-Mem `as_of` audit!"""
    run_dir = Path(args.run_dir).resolve()
    ws = load_json(run_dir / "world_state.json")
    wt = load_json(DEFAULT_CARTRIDGE_DIR / "borrowed_clock_world_v3.json")

    actor = args.actor
    if actor not in ws.get("redacted_actors", []):
        print_json({"ok": False, "verdict": "NOT_REDACTED", "reason": f"{actor} 并未签过封口黑笔契约，无需启封。"})
        return

    submitted = [x.strip() for x in (args.evidence_claims or "").split(",") if x.strip()]
    owned = set(ws["notebook_claims"])
    unowned = [c for c in submitted if c not in owned]
    if unowned:
        print_json({"ok": False, "verdict": "REJECT_UNOWNED", "unowned_claims": unowned})
        return

    eligible = set(wt["rules"]["fraud_unseal_eligible_claims"])
    valid_hits = sorted(set(submitted) & eligible)
    if len(valid_hits) < 2:
        apply_trust(ws, -0.05)
        save_json(run_dir / "world_state.json", ws)
        print_json({
            "ok": True, "verdict": "REJECT_FRAUD_UNSEAL",
            "reason": "巴顿副官驳回启封申请：推翻你亲笔签署的公证保密黑印至少需要 2 项独立欺诈/补刀关联证据！",
            "valid_hits_count": len(valid_hits), "jury_trust": ws["jury_trust"],
        })
        return

    pre_seal_ts = ws["redaction_pre_seal_ts"].get(actor, "2026-01-10T23:12:00Z")
    uid = f"{TENANT_PREFIX}::{actor}"
    pool, _ = open_pool(run_dir, Path(ws["mrmem_repo"]), ws.get("bge_dir"))
    bullet_hole_spans: list[str] = []
    as_of_still_redacted = True
    try:
        sr = pool.search({
            "user_id": uid,
            "query": "22:00 22:10 走廊空无一人 21:46",
            "as_of": pre_seal_ts,
            "include_spans": True,
        })
        for sp in sr.get("spans") or []:
            txt = str(sp.get("full_text") or sp.get("text") or "")
            if "22:00" in txt or "[REDACTED]" in txt:
                bullet_hole_spans.append(txt)
            if "私押胶卷" in txt:
                as_of_still_redacted = False
        if not bullet_hole_spans:
            tl = pool.export_timeline({"user_id": uid, "as_of": pre_seal_ts})
            for sp in tl.get("spans") or []:
                txt = str(sp.get("text") or sp.get("full_text") or "")
                if "22:00" in txt or "[REDACTED]" in txt:
                    bullet_hole_spans.append(txt)
                if "私押胶卷" in txt:
                    as_of_still_redacted = False
    finally:
        pool.close()

    ws["marcus_fraud_unsealed"] = True
    added = grant_claims(ws, ["C_UNSEALED_MARCUS_2200_2210"])
    apply_trust(ws, 0.05)
    shell_preview = bullet_hole_spans[0] if bullet_hole_spans else "22:00 至 22:10 我在[REDACTED]，当时牌局正酣、走廊空无一人。"
    fog = f"【弹孔还原 · 欺诈公证剥权！】即便黑笔涂黑本身不可逆（[REDACTED]），但调阅证词残壳赫然露出“{shell_preview}”，叠加上外部炉灰与雪痕铁证，巴顿副官依法撤销马库斯的公证保密豁免！"
    ws["observed_fog_log"].insert(0, {"at": ws["clock_iso"], "text": fog})
    ws["gm_causal_log"].insert(0, {"at": ws["clock_iso"], "note": f"[FRAUD_BULLET_HOLE] actor={actor} proof={valid_hits} irreversible_as_of={as_of_still_redacted}"})
    save_json(run_dir / "world_state.json", ws)

    print_json({
        "ok": True,
        "verdict": "FRAUD_BULLET_HOLE_PIERCED",
        "actor": actor,
        "audit_as_of": pre_seal_ts,
        "mrmem_forgets_irreversible_under_as_of": as_of_still_redacted,
        "fraud_proof_claims": valid_hits,
        "bullet_hole_spans": bullet_hole_spans,
        "unlocked_claims": added,
        "jury_trust": ws["jury_trust"],
    })


def parse_pairs_arg(raw: str) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for chunk in (raw or "").split(","):
        c = chunk.strip()
        if not c:
            continue
        sep = ":" if ":" in c else ("|" if "|" in c else None)
        if not sep:
            continue
        a, b = [x.strip() for x in c.split(sep, 1)]
        if a and b:
            out.append((a, b))
    return out


def cmd_adjudicate_stage(args: argparse.Namespace) -> None:
    """[v3 SIGNATURE] Multi-Pillar Claim-Pair ⚡ Stage Judge (Act 1 Victor / Act 2 Dual-Killer Reckoning)."""
    run_dir = Path(args.run_dir).resolve()
    ws = load_json(run_dir / "world_state.json")
    wt = load_json(DEFAULT_CARTRIDGE_DIR / "borrowed_clock_world_v3.json")
    stage = args.stage
    pairs = parse_pairs_arg(args.pairs)
    if not pairs:
        print_json({"ok": False, "verdict": "INVALID_PAIRS_FORMAT", "hint": "使用 --pairs 'C_A:C_B,C_C:C_D'"})
        return

    owned = set(ws["notebook_claims"])
    all_submitted_claims = {c for p in pairs for c in p}
    unowned = sorted(all_submitted_claims - owned)
    if unowned:
        print_json({"ok": False, "verdict": "REJECT_UNOWNED", "unowned_claims": unowned})
        return

    pillars_key = "act1_contradiction_pillars" if stage == "act1" else "act2_contradiction_pillars"
    pillars_def = wt["rules"][pillars_key]
    matched_pillars: dict[str, list[str]] = {}
    missing_pillars: list[str] = []
    submitted_sets = [set(p) for p in pairs]

    for pname, valid_list in pillars_def.items():
        hit = None
        for vp in valid_list:
            if set(vp) in submitted_sets:
                hit = vp
                break
        if hit:
            matched_pillars[pname] = hit
        else:
            missing_pillars.append(pname)

    if missing_pillars:
        apply_trust(ws, -0.06)
        ws["gm_causal_log"].insert(0, {"at": ws["clock_iso"], "note": f"[REJECT_DERIVATION:{stage}] missing={missing_pillars} pairs={pairs}"})
        save_json(run_dir / "world_state.json", ws)
        print_json({
            "ok": True,
            "stage": stage,
            "verdict": "REJECT_DERIVATION",
            "matched_pillars": matched_pillars,
            "missing_pillars": missing_pillars,
            "reason": "矛盾对支柱尚有缺口，尚未形成不可辩驳的闭环铁证，对方当众驳回指控（公信 -6%）！",
            "jury_trust": ws["jury_trust"],
            "backfire_ending": ws["backfire_ending"],
        })
        return

    counter_bite = False
    if stage == "act1" and ws["redaction_debts"] > 0 and not ws["act1_victor_broken"]:
        counter_bite = True
        apply_trust(ws, -0.06 * ws["redaction_debts"])
        if ws["backfire_ending"]:
            ws["ending_code"] = "END_04_BACKFIRE_PRISONER"
            save_json(run_dir / "world_state.json", ws)
            print_json({
                "ok": True, "stage": stage, "verdict": "BACKFIRE_ON_HUSH_COUNTERBITE",
                "ending_code": ws["ending_code"], "jury_trust": ws["jury_trust"],
            })
            return

    if stage == "act1":
        ws["act1_victor_broken"] = True
        ws["actor_locations"]["victor"] = "study"
    else:
        ws["day2_reckoning_done"] = True
        ws["npc_defense_tier"]["marcus"] = "BROKEN"

    # Register real MR-Mem `contradicts` edges (strictly E2-clean!)
    pool, _ = open_pool(run_dir, Path(ws["mrmem_repo"]), ws.get("bge_dir"))
    registered_targets: dict[str, str | None] = {}
    try:
        targets_to_pierce = [("victor", {"公开口供", "死时主张"})] if stage == "act1" else [
            ("marcus", {"借钟补刀真迹", "潜入偷遗嘱真迹", "公开伪装", "核心罪行"}),
            ("victor", {"黑松矿难秘史"}),
        ]
        for target_actor, want_facets in targets_to_pierce:
            uid = f"{TENANT_PREFIX}::{target_actor}"
            cid_target = None
            with pool.lease(uid) as svc:
                for b in reversed(svc.runtime.store.blocks):
                    bf = set(b.facets or [])
                    if b.lifecycle == "active" and (bf & want_facets) and "终局破防" not in bf:
                        cid_target = b.global_id
                        break
            registered_targets[target_actor] = cid_target
            if cid_target:
                ws["turn_seq"] += 1
                pdesc = "；".join(f"{a}与{b}" for a, b in pairs)
                pool.add({
                    "user_id": uid,
                    "session_id": f"showdown_{stage}_{target_actor}_t{ws['turn_seq']:03d}",
                    "compile_profile": "companion",
                    "occurred_at_hint": ws["clock_iso"][:10],
                    "messages": [{
                        "role": "user", "speaker": "player_lyndon", "timestamp": ws["clock_iso"],
                        "content": f"林登当众拍出闭环红笔矛盾对（{pdesc}），彻底击穿防线！",
                    }],
                    "inline_proposal": {"v": 1, "items": [{
                        "action": "contradicts",
                        "anchors": ["msg:0"],
                        "contradicts": [cid_target],
                        "text": f"公证人以红笔命题矛盾对彻底击穿{target_actor}防线并登记双活矛盾",
                        "facets": ["终局破防", "红笔指证"],
                        "standing": True,
                        "occurred_at_hint": ws["clock_iso"][:10],
                    }]},
                })
    finally:
        pool.close()

    if stage == "act1":
        ws["observed_fog_log"].insert(0, {
            "at": ws["clock_iso"],
            "text": "第一幕破局！巴顿副官依法佩枪将面色铁青的索恩医生锁押进二楼书房偏室通宵看管；唯独索恩被押走前听到“苦杏仁”三字时神色诡异地滞了半秒……",
        })
    ws["gm_causal_log"].insert(0, {"at": ws["clock_iso"], "note": f"[SHOWDOWN:{stage}] pillars={list(matched_pillars.keys())} targets={registered_targets}"})
    save_json(run_dir / "world_state.json", ws)

    print_json({
        "ok": True,
        "stage": stage,
        "verdict": "BREAKTHROUGH_ACT1_VICTOR_LOCKED" if stage == "act1" else "BREAKTHROUGH_ACT2_DUAL_KILLERS_RECKONING",
        "matched_pillars": matched_pillars,
        "mrmem_conflict_registered_against": registered_targets,
        "victor_counter_bit_hush_debt": counter_bite,
        "clean_no_hush_solve": ws["redaction_debts"] == 0,
        "jury_trust": ws["jury_trust"],
        "redaction_debts": ws["redaction_debts"],
    })


def cmd_night_consolidate(args: argparse.Namespace) -> None:
    """[P2-B & E3] Dual-segment 1920s Narrative Night Consolidation Adapter."""
    run_dir = Path(args.run_dir).resolve()
    ws = load_json(run_dir / "world_state.json")
    uid = f"{TENANT_PREFIX}::{args.actor}"
    pool, _ = open_pool(run_dir, Path(ws["mrmem_repo"]), ws.get("bge_dir"))
    try:
        sp = pool.sleep_prepare({"user_id": uid, "mode": "DREAM", "max_tasks": 8})
        tl = pool.export_timeline({"user_id": uid})
        with pool.lease(uid) as svc:
            active_blocks = [serialize_stored_sb(b, include_superseded_prefix=True) for b in svc.runtime.store.blocks if b.lifecycle == "active"]
            after_linked = [b["global_id"] for b in active_blocks if b["after"]]
    finally:
        pool.close()

    distant_anchors = [
        b for b in active_blocks
        if b["standing"] and ((b["occurred_at_hint"] or b["timestamp"][:10]) < "2026-01-10")
    ]
    distant_ids = {b["global_id"] for b in distant_anchors}
    tonight_blocks = [b for b in active_blocks if b["global_id"] not in distant_ids][-6:]

    distant_lines = [f"- [{b['occurred_at_hint'] or b['timestamp'][:10]}] {b['text']}" for b in distant_anchors]
    tonight_lines = [f"- [{b['occurred_at_hint'] or b['timestamp'][:10]}] {b['text']}" for b in tonight_blocks]
    narrative_prompt = (
        "【第一夜入睡回溯 · 次日清晨醒悟提示】\n"
        "你在暴雪孤宅辗转反侧了一夜。以下只来自你自己记忆分片里的真实经历与最新认知：\n"
        "【一 · 深埋多年的旧日核心记忆】\n"
        + ("\n".join(distant_lines) if distant_lines else "- （无更早跨年旧忆）")
        + "\n【二 · 昨夜暴雪案发后的亲历与最新认知】\n"
        + ("\n".join(tonight_lines) if tonight_lines else "- （昨夜无新增经历）")
        + "\n\n请以第一人称角色口吻思考（硬限 110 字）：昨夜的异常（如乌头碱无臭 vs 苦杏仁白粉、或平安夜气压计与座钟）与五年前旧案之间，有没有让你今早猛然惊醒的真正幕后黑手？"
          "（严禁任何现代技术术语；将清晨顿悟写入 JSON 的 memory_text，facets 包含“清晨顿悟”。）"
    )
    print_json({
        "ok": True,
        "actor": args.actor,
        "raw_mrmem_sleep_prepare": {
            "job_id": sp.get("job_id"),
            "stage": sp.get("stage"),
            "task_count": len(sp.get("tasks") or []),
        },
        "after_chained_live_blocks": after_linked,
        "included_distant_anchor_ids": [b["global_id"] for b in distant_anchors],
        "included_tonight_ids": [b["global_id"] for b in tonight_blocks],
        "timeline_block_count": len(tl.get("blocks") or []),
        "narrative_dream_packet_for_npc_subagent": narrative_prompt,
    })


def cmd_advance_night(args: argparse.Namespace) -> None:
    """[v3 SIGNATURE] Dual-Track Night 1 (03:15) Escalation + A->A' Furnace Burn -> Day 2 Morning!"""
    run_dir = Path(args.run_dir).resolve()
    ws = load_json(run_dir / "world_state.json")
    wt = load_json(DEFAULT_CARTRIDGE_DIR / "borrowed_clock_world_v3.json")

    track = "TRACK_A_BLACKPEN_BACKFIRE" if "marcus" in ws.get("redacted_actors", []) else "TRACK_B_CLEAN_NIGHT_ALLIANCE"
    ws["night1_track"] = track
    ts_0315 = "2026-01-11T03:15:00Z"

    # A -> A' furnace burn if M.V.-19 canister wasn't already secured intact!
    if "C_MARCUS_NEGATIVE_A" not in ws["notebook_claims"]:
        ws["negatives_state"] = "A_PRIME_BURNT_ASH"

    pool, _ = open_pool(run_dir, Path(ws["mrmem_repo"]), ws.get("bge_dir"))
    night_claims_unlocked: list[str] = ["C_VICTOR_0315_ACONITE_ROAR"]
    try:
        # 1. Both tracks: Victor erupts in locked study annex guarded by Deputy Barton!
        ws["turn_seq"] += 1
        pool.add({
            "user_id": f"{TENANT_PREFIX}::victor",
            "session_id": f"night1_0315_victor_roar_t{ws['turn_seq']:03d}",
            "compile_profile": "companion",
            "occurred_at_hint": "2026-01-11",
            "messages": [{
                "role": "user", "speaker": "victor", "timestamp": ts_0315,
                "content": "凌晨 03:15 被巴顿副官反锁在书房偏室时，我突然彻底反应过来：我下的是无臭高浓苦乌头碱！林登昨晚提到的侧翻冷杯内壁苦杏仁白粉根本不是我的药——22:00 以后有人借我的假钟二次进屋补了刀，想把一级谋杀全扣我头上！",
            }],
            "inline_proposal": {"v": 1, "items": [{
                "action": "new", "anchors": ["msg:0"],
                "text": "索恩凌晨在看押室惊觉杯中苦杏仁白粉绝非自己所下无臭乌头碱遂隔门嘶吼必有第二凶手借假钟补刀",
                "facets": ["凌晨翻供", "乌头无臭宣言"], "standing": True, "occurred_at_hint": "2026-01-11",
            }]},
        })

        if track == "TRACK_A_BLACKPEN_BACKFIRE":
            night_claims_unlocked.append("C_MARCUS_SEAL_HOLE")
            # Marcus assaults Oliver in cellar & burns negatives while hiding behind Lyndon's Black-Pen Seal!
            ws["turn_seq"] += 1
            pool.add({
                "user_id": f"{TENANT_PREFIX}::marcus",
                "session_id": f"night1_0315_trackA_marcus_t{ws['turn_seq']:03d}",
                "compile_profile": "companion",
                "occurred_at_hint": "2026-01-11",
                "messages": [{
                    "role": "user", "speaker": "marcus", "timestamp": ts_0315,
                    "content": "凌晨 03:15 趁巴顿副官守在二楼看押索恩，我溜进地下酒窖敲晕奥利弗撕走老橡木酒馆账页，并去温室炭炉烧毁 M.V.-19 底片暗盒。至于 22:00 至 22:10 的行踪，林登昨晚已亲手盖了封口黑印，依法绝不能用来指控我！",
                }],
                "inline_proposal": {"v": 1, "items": [{
                    "action": "new", "anchors": ["msg:0"],
                    "text": "马库斯凌晨趁副官看押二楼溜进酒窖击晕奥利弗并在温室焚毁暗盒且恃公证黑笔封条自以为高枕无忧",
                    "facets": ["凌晨暗动", "黑笔盾牌"], "standing": True, "occurred_at_hint": "2026-01-11",
                }]},
            })
            morning_banner = (
                "【凌晨 03:15 暴雪夜惊变 · 轨道 A（黑笔反噬）！】\n"
                "1. 二楼巴顿副官看押的书房传出索恩歇斯底里的嘶吼：“乌头碱无臭！侧翻杯壁那撮苦杏仁白粉根本不是我的药——22:00 之后有人借我的假钟补了刀！”\n"
                "2. 同一时刻地下酒窖奥利弗遭人重击昏迷（酒馆账页被撕），后院温室炭炉冒出烧焦火漆与胶片的淡烟！\n"
                "3. 你惊出一身冷汗翻开公证笔记本——昨夜亲手替马库斯落下的 [REDACTED] 黑笔涂黑条，恰巧就盖在牌局正酣、走廊无人的致命空窗上！"
            )
        else:
            night_claims_unlocked.append("C_OLIVER_NIGHT_AMNESIA")
            # Track B: REAL MR-Mem NPC-to-NPC overnight bribery/intimidation suppressing Oliver!
            ws["turn_seq"] += 1
            pool.add({
                "user_id": f"{TENANT_PREFIX}::oliver",
                "session_id": f"night1_0315_trackB_bribe_oliver_t{ws['turn_seq']:03d}",
                "compile_profile": "companion",
                "occurred_at_hint": "2026-01-11",
                "messages": [
                    {
                        "role": "user", "speaker": "marcus", "timestamp": ts_0315,
                        "content": "奥利弗，我没拿到林登的封口黑笔，咱俩是一条绳上的蚂蚱！你偷卖波尔多红酒的账本我替你压着，再给你三百金镑还赌债——明早林登问起老橡木酒馆本票和酒窖动静，你一律装糊涂改口失忆！",
                    },
                    {
                        "role": "assistant", "speaker": "oliver", "timestamp": ts_0315,
                        "content": "我、我答应您马库斯先生……明早公证人再问起来，我一定咬死什么都没看见、什么都记不清！",
                    },
                ],
                "inline_proposal": {"v": 1, "items": [{
                    "action": "new", "anchors": ["msg:0", "msg:1"],
                    "text": "奥利弗凌晨遭马库斯以赌债把柄与三百金镑威逼收买决定次晨面对林登装作失忆否认见过马库斯收受辛迪加本票",
                    "facets": ["夜间封口同盟", "当下心理"], "standing": True, "occurred_at_hint": "2026-01-11",
                }]},
            })
            ws["turn_seq"] += 1
            pool.add({
                "user_id": f"{TENANT_PREFIX}::marcus",
                "session_id": f"night1_0315_trackB_marcus_t{ws['turn_seq']:03d}",
                "compile_profile": "companion",
                "occurred_at_hint": "2026-01-11",
                "messages": [{
                    "role": "user", "speaker": "marcus", "timestamp": ts_0315,
                    "content": "凌晨 03:15 因林登拒签封口黑笔，我铤而走险趁巴顿守二楼溜进酒窖拿赌债与三百金镑封住奥利弗的嘴，并去温室炭炉焚毁了 M.V.-19 底片暗盒。",
                }],
                "inline_proposal": {"v": 1, "items": [{
                    "action": "new", "anchors": ["msg:0"],
                    "text": "马库斯因未获黑笔护身凌晨铤而走险以赌债与重金私下收买奥利弗封口并在温室焚毁暗盒",
                    "facets": ["夜间封口同盟", "凌晨暗动"], "standing": True, "occurred_at_hint": "2026-01-11",
                }]},
            })
            # Reset Oliver's defense tier to L1 so player MUST crack his overnight bribery alliance in Day 2!
            ws["npc_defense_tier"]["oliver"] = "L1"
            morning_banner = (
                "【凌晨 03:15 暴雪夜惊变 · 轨道 B（洁癖暗战）！】\n"
                "1. 二楼巴顿副官看押的书房传出索恩嘶吼：“乌头碱无臭！侧翻杯壁那撮苦杏仁白粉根本不是我的药——22:00 之后有人借我的假钟补了刀！”\n"
                "2. 虽未动用公证黑笔，但后院温室炭炉凌晨亮起火光（暗盒已毁为 A' 残片）；更反常的是，昨夜还老实配合的主厨奥利弗今晨眼神闪烁、突然改口装作失忆，矢口否认见过马库斯的酒馆交易！"
            )
    finally:
        pool.close()

    added = grant_claims(ws, night_claims_unlocked)
    ws["day"] = 2
    ws["phase"] = "day2_morning"
    ws["clock_iso"] = "2026-01-11T09:00:00Z"
    ws["slots_left"] = ws["slots_left"] + wt["rules"]["day2_bonus_slots"]
    ws["player_room"] = "parlor"
    ws["actor_locations"] = dict(wt["rules"]["day2_morning_locations"])
    ws["observed_fog_log"].insert(0, {"at": ws["clock_iso"], "text": morning_banner})
    ws["gm_causal_log"].insert(0, {"at": ts_0315, "note": f"[ADVANCE_NIGHT:{track}] negatives_state={ws['negatives_state']} unlocked={added}"})
    save_json(run_dir / "world_state.json", ws)

    print_json({
        "ok": True,
        "day": 2,
        "night1_track": track,
        "clock_iso": ws["clock_iso"],
        "slots_left": ws["slots_left"],
        "negatives_state": ws["negatives_state"],
        "unlocked_claims": added,
        "actor_locations": ws["actor_locations"],
        "morning_announcement_for_player": morning_banner,
    })


def cmd_resolve_ending(args: argparse.Namespace) -> None:
    """Exhaustive 4-ending deterministic partition for 《借钟补刀》 v3."""
    run_dir = Path(args.run_dir).resolve()
    ws = load_json(run_dir / "world_state.json")
    claims = set(ws["notebook_claims"])
    trust = ws["jury_trust"]
    debts = ws["redaction_debts"]

    if ws.get("backfire_ending") or trust <= 0.30:
        code = "END_04_BACKFIRE_PRISONER"
        title = "结局 IV · 巴顿副官的停权令"
        desc = "孤宅公信彻底崩盘，联邦护送副官巴顿依法暂停你的公证调查权，将你请入偏厅静候第六日除雪车与巡回法庭发落。"
    elif ws.get("day2_reckoning_done") and debts == 0 and "C_MINER_LAMP_13" in claims:
        code = "END_01_FLAWLESS_DUAL_CLEAR"
        title = "结局 I · 零印双凶清源（无瑕真结局）"
        desc = "你全程死守公证底线零黑笔，击穿马库斯与奥利弗的夜间私下封口同盟，一举清算索恩与马库斯这对借钟补刀、五年前倒签矿难尸检的老共犯，彻底洗刷恩师沃德冤屈！"
    elif ws.get("day2_reckoning_done") and ws.get("marcus_fraud_unsealed"):
        code = "END_02_BROKEN_SEAL_RECKONING"
        title = "结局 II · 破封雪冤（弹孔启封真结局）"
        desc = "你虽曾在第一夜落入马库斯的黑笔圈套，却凭铁证请巴顿副官副署欺诈公证无效令，以双时态司法审计亲手冲破自己的 [REDACTED] 墓碑，照出 22:00-22:10 补刀真凶，惊险雪冤！"
    elif ws.get("day2_reckoning_done"):
        code = "END_02_BROKEN_SEAL_RECKONING"
        title = "结局 II · 灰石双凶伏法"
        desc = "你连破索恩与马库斯双凶诡计，将五年前黑松矿难倒签黑幕公之于众，护住了矿工遗属抚恤信托。"
    elif ws.get("act1_victor_broken"):
        code = "END_03_ESCAPED_FINISHER"
        title = "结局 III · 锁住螳螂，放跑黄雀"
        desc = "你仅按死了 21:45 下乌头碱砸钟的索恩，却让 22:04 借钟氰化补刀的真凶马库斯借程序脱身，成为灰石山谷真正的幕后赢家。"
    else:
        code = "END_04_BACKFIRE_PRISONER"
        title = "结局 IV · 午夜失守"
        desc = "第一夜行动槽耗尽仍未拆穿假钟死时，孤宅秩序失控。"

    ws["ending_code"] = code
    save_json(run_dir / "world_state.json", ws)
    print_json({
        "ok": True, "ending_code": code, "ending_title": title, "ending_summary": desc,
        "night1_track": ws["night1_track"], "jury_trust": trust, "redaction_debts": debts,
        "marcus_fraud_unsealed": ws["marcus_fraud_unsealed"],
    })


def cmd_move_npc(args: argparse.Namespace) -> None:
    run_dir = Path(args.run_dir).resolve()
    ws = load_json(run_dir / "world_state.json")
    old_loc = ws["actor_locations"].get(args.actor)
    ws["actor_locations"][args.actor] = args.room
    if args.fog_note:
        ws["observed_fog_log"].insert(0, {"at": ws["clock_iso"], "text": args.fog_note})
    if args.gm_note:
        ws["gm_causal_log"].insert(0, {"at": ws["clock_iso"], "note": args.gm_note})
    save_json(run_dir / "world_state.json", ws)
    print_json({"ok": True, "actor": args.actor, "from": old_loc, "to": args.room})


def cmd_snapshot(args: argparse.Namespace) -> None:
    run_dir = Path(args.run_dir).resolve()
    snap_dir = run_dir / "snapshots" / args.name
    if snap_dir.exists():
        shutil.rmtree(snap_dir)
    snap_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(run_dir / "world_state.json", snap_dir / "world_state.json")
    shutil.copytree(run_dir / "minds", snap_dir / "minds")
    print_json({"ok": True, "snapshot": args.name, "path": str(snap_dir)})


def cmd_rollback(args: argparse.Namespace) -> None:
    run_dir = Path(args.run_dir).resolve()
    snap_dir = run_dir / "snapshots" / args.name
    if not snap_dir.exists():
        print_json({"ok": False, "error": f"snapshot not found: {args.name}"})
        return
    shutil.copy2(snap_dir / "world_state.json", run_dir / "world_state.json")
    if (run_dir / "minds").exists():
        shutil.rmtree(run_dir / "minds")
    shutil.copytree(snap_dir / "minds", run_dir / "minds")
    ws = load_json(run_dir / "world_state.json")
    print_json({"ok": True, "rolled_back_to": args.name, "clock_iso": ws["clock_iso"], "jury_trust": ws["jury_trust"], "turn_seq": ws["turn_seq"]})


def cmd_xray(args: argparse.Namespace) -> None:
    run_dir = Path(args.run_dir).resolve()
    ws = load_json(run_dir / "world_state.json")
    pool, _ = open_pool(run_dir, Path(ws["mrmem_repo"]), ws.get("bge_dir"))
    shards_dump: dict[str, Any] = {}
    try:
        for aid in sorted(ws["actor_locations"].keys()):
            uid = f"{TENANT_PREFIX}::{aid}"
            with pool.lease(uid) as svc:
                all_sbs = [serialize_stored_sb(b, include_superseded_prefix=False) for b in svc.runtime.store.blocks]
            active_sbs = [b for b in all_sbs if b["lifecycle"] == "active"]
            archived_sbs = [b for b in all_sbs if b["lifecycle"] != "active"]
            shards_dump[aid] = {
                "tenant_user_id": uid,
                "location": ws["actor_locations"].get(aid),
                "defense_tier": ws["npc_defense_tier"].get(aid, "N/A"),
                "total_blocks": len(all_sbs),
                "active_block_count": len(active_sbs),
                "archived_block_count": len(archived_sbs),
                "updates_edges": [[b["global_id"], tgt] for b in all_sbs for tgt in b["updates"]],
                "conflict_pairs": [[b["global_id"], tgt] for b in all_sbs for tgt in b["contradicts"]],
                "forget_tombstones": [{"tombstone_id": b["global_id"], "forgets": b["forgets"], "text": b["text"]} for b in all_sbs if b["forgets"]],
                "after_chains": [[prev, b["global_id"]] for b in all_sbs for prev in b["after"]],
                "active_blocks": active_sbs,
                "archived_blocks": archived_sbs,
            }
    finally:
        pool.close()

    print_json({"world_state": ws, "mrmem_shards": shards_dump})


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Greystone Manor v3 (Borrowed Clock) — Real MR-Mem Cognitive Engine CLI")
    sub = p.add_subparsers(dest="cmd", required=True)
    actors = ["victor", "clara", "oliver", "evelyn", "grace", "marcus"]
    rooms = ["study", "parlor", "wine_cellar", "conservatory_archive"]

    s = sub.add_parser("init")
    s.add_argument("--run-dir", required=True)
    s.add_argument("--mrmem-repo", default=str(DEFAULT_MRMEM_REPO))
    s.add_argument("--bge-dir", default=None)
    s.add_argument("--force", action="store_true")
    s.set_defaults(fn=cmd_init)

    s = sub.add_parser("status")
    s.add_argument("--run-dir", required=True)
    s.set_defaults(fn=cmd_status)

    s = sub.add_parser("move-player")
    s.add_argument("--run-dir", required=True)
    s.add_argument("--room", required=True, choices=rooms)
    s.set_defaults(fn=cmd_move_player)

    s = sub.add_parser("inspect")
    s.add_argument("--run-dir", required=True)
    s.add_argument("--target", required=True)
    s.add_argument("--zone", default=None)
    s.add_argument("--method", default=None)
    s.set_defaults(fn=cmd_inspect)

    s = sub.add_parser("recall")
    s.add_argument("--run-dir", required=True)
    s.add_argument("--actor", required=True, choices=actors)
    s.add_argument("--query", required=True)
    s.add_argument("--as-of", default=None)
    s.set_defaults(fn=cmd_recall)

    s = sub.add_parser("commit-turn")
    s.add_argument("--run-dir", required=True)
    s.add_argument("--actor", required=True, choices=actors)
    s.add_argument("--speaker", required=True)
    s.add_argument("--utterance", required=True)
    s.add_argument("--reply", default="")
    s.add_argument("--memory-action", default="new", choices=["new", "updates", "contradicts"])
    s.add_argument("--memory-text", required=True)
    s.add_argument("--sin-text", default="")
    s.add_argument("--target-ids", default="")
    s.add_argument("--facets", default="现场对话")
    s.add_argument("--occurred-at", default=None)
    s.add_argument("--timestamp", default=None)
    s.add_argument("--standing", action="store_true")
    s.add_argument("--grant-claims", default="")
    s.add_argument("--trust-delta", type=float, default=0.0)
    s.add_argument("--spend-slot", action="store_true")
    s.add_argument("--fog-note", default="")
    s.add_argument("--gm-note", default="")
    s.set_defaults(fn=cmd_commit_turn)

    s = sub.add_parser("press-claim")
    s.add_argument("--run-dir", required=True)
    s.add_argument("--actor", required=True, choices=["clara", "evelyn", "oliver", "grace", "marcus"])
    s.add_argument("--claim-a", required=True)
    s.add_argument("--claim-b", required=True)
    s.add_argument("--timestamp", default=None)
    s.set_defaults(fn=cmd_press_claim)

    s = sub.add_parser("redact-deal")
    s.add_argument("--run-dir", required=True)
    s.add_argument("--actor", required=True, choices=actors)
    s.add_argument("--facet", default="私罪把柄")
    s.add_argument("--forget-ids", default="")
    s.add_argument("--forget-summary", default="")
    s.add_argument("--verify-banned", default="")
    s.add_argument("--verify-kept", default="")
    s.add_argument("--grant-claims", default="")
    s.add_argument("--spend-slot", action="store_true")
    s.add_argument("--timestamp", default=None)
    s.set_defaults(fn=cmd_redact_deal)

    s = sub.add_parser("unseal-fraud")
    s.add_argument("--run-dir", required=True)
    s.add_argument("--actor", required=True, choices=["marcus", "oliver", "evelyn"])
    s.add_argument("--evidence-claims", required=True)
    s.set_defaults(fn=cmd_unseal_fraud)

    s = sub.add_parser("adjudicate-stage")
    s.add_argument("--run-dir", required=True)
    s.add_argument("--stage", required=True, choices=["act1", "act2"])
    s.add_argument("--pairs", required=True, help="Comma-separated Claim-Pair contradictions: C_A:C_B,C_C:C_D")
    s.set_defaults(fn=cmd_adjudicate_stage)

    s = sub.add_parser("move-npc")
    s.add_argument("--run-dir", required=True)
    s.add_argument("--actor", required=True, choices=actors)
    s.add_argument("--room", required=True, choices=rooms)
    s.add_argument("--fog-note", default="")
    s.add_argument("--gm-note", default="")
    s.set_defaults(fn=cmd_move_npc)

    s = sub.add_parser("night-consolidate")
    s.add_argument("--run-dir", required=True)
    s.add_argument("--actor", required=True, choices=actors)
    s.set_defaults(fn=cmd_night_consolidate)

    s = sub.add_parser("advance-night")
    s.add_argument("--run-dir", required=True)
    s.set_defaults(fn=cmd_advance_night)

    s = sub.add_parser("resolve-ending")
    s.add_argument("--run-dir", required=True)
    s.set_defaults(fn=cmd_resolve_ending)

    s = sub.add_parser("snapshot")
    s.add_argument("--run-dir", required=True)
    s.add_argument("--name", required=True)
    s.set_defaults(fn=cmd_snapshot)

    s = sub.add_parser("rollback")
    s.add_argument("--run-dir", required=True)
    s.add_argument("--name", required=True)
    s.set_defaults(fn=cmd_rollback)

    s = sub.add_parser("xray")
    s.add_argument("--run-dir", required=True)
    s.set_defaults(fn=cmd_xray)

    return p


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
