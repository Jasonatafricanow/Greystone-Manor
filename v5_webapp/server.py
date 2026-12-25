#!/usr/bin/env python3
r"""Greystone Manor V5 ("Borrowed Clock" / 《借钟补刀》) — Hybrid Dual-Mode Real MR-Mem Web Server.

Features:
  - In-process real `MR-Mem` `TenantTrueSpanPool` (`per_user` 6 SQLite shards) -> <10ms inspect, <25ms recall!
  - Dual-Mode NPC Cognitive Responder:
      * Built-in Real MR-Mem State-Aware Mode (0 external setup, <40ms latency, writes real after/updates/sin_text/contradicts)
      * Optional Local OpenAI-Compatible / Ollama LLM Mode (strictly local, zero paid API, pluggable from top bar)
  - Non-blocking Asynchronous Background Intrigue Queue (e.g., Victor -> Evelyn whisper settles in background while
    player keeps exploring, emitting lightweight 1920s sensory fog toasts!)
  - Full v3 《借钟补刀》 mechanics: Claim-Pair ⚡ (`press-claim` & `adjudicate`), `L0->L1->L2`, 8-slot World Tick (`A->A'`),
    Dual-Track Night 1 (`03:15` Track A Bullet-Hole Fraud Piercing vs Track B NPC-to-NPC Bribery Alliance),
    Atomic `snapshot`/`rollback`, and Live 4-Color `MR-Mem` X-Ray Topology + Causal `as_of` Time-Travel!

Zero paid API calls. Zero modifications to upstream MR-Mem source.
"""
from __future__ import annotations

import sys

if sys.version_info < (3, 12):
    sys.exit(
        f"[Greystone Manor v0.3.1] Python 3.12+ is required (detected {sys.version.split()[0]}).\n"
        "Upstream Mind-Runtime uses PEP 695 type statement syntax (`type ImmutableValue = ...`).\n"
        "Please launch with Python 3.12+ (e.g., `py -3.12 v5_webapp/server.py` or `python3.12 v5_webapp/server.py`)."
    )

import argparse
import gc
import hashlib
import json
import mimetypes
import os
import queue
import shutil
import threading
import time
import urllib.error
import urllib.request
import uuid
from datetime import UTC, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

import numpy as np

V5_DIR = Path(__file__).resolve().parent
PACK_ROOT = V5_DIR.parent
ENGINE_DIR = PACK_ROOT / "engine"
for _p in (str(V5_DIR), str(ENGINE_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from action_arbiter import ActionArbiter, verify_solvability_kernel
from mr_bridge import ClassifiedSignal, GreystoneMRBridge, detect_mind_runtime_repo, parse_utc_iso
from mrmem_sleep_bridge import synthesize_overnight_epiphany
from snapshot_store import (
    AtomicSnapshotStore,
    build_snapshot_manifest as _build_snapshot_manifest,
    verify_snapshot_manifest as _verify_snapshot_manifest,
)

from i18n_en import (
    ACTOR_MOOD_EN,
    ACTORS_META_EN,
    BUILTIN_REPLIES_EN,
    CLAIM_KIND_KEY,
    CLEAN_CLAIM_DISPLAY_EN,
    ENDINGS_EN,
    FORENSICS_EN,
    NIGHT_EPIPHANIES_EN,
    PRESS_DRAMATIC_EN,
    REDACTION_DRAFTS_EN,
    ROOMS_EN,
    TRUST_BAND_EN,
    format_acquired_label_en,
    format_snapshot_meta_en,
    translate_xray_block_en,
)

CARTRIDGE_DIR = PACK_ROOT / "cartridge"
PROMPTS_DIR = PACK_ROOT / "prompts"
ASSETS_DIR = V5_DIR / "assets"
DEFAULT_RUN_DIR = V5_DIR / "run_v5_live"


def norm_lang(lang: str | None) -> str:
    return "en" if str(lang or "").strip().lower().startswith("en") else "zh"


def detect_mrmem_repo(explicit: str | None = None) -> Path:
    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit))
    env_repo = os.environ.get("MRMEM_REPO")
    if env_repo:
        candidates.append(Path(env_repo))
    candidates.extend([
        PACK_ROOT / "vendor" / "MR-Mem",
        PACK_ROOT.parent / "MR-Mem",
        Path(r"D:\repos\MR-Mem"),
    ])
    for c in candidates:
        if (c / "src" / "mr_mem_aml").exists():
            return c.resolve()
    return candidates[0].resolve() if candidates else (PACK_ROOT.parent / "MR-Mem")


DEFAULT_MRMEM_REPO = detect_mrmem_repo()
DEFAULT_MR_REPO = detect_mind_runtime_repo()
TENANT_PREFIX = "greystone_v3"

MAX_DAYS = 5
DAILY_SLOTS: dict[int, int] = {1: 8, 2: 6, 3: 6, 4: 6, 5: 8}
DAY_LABEL_ZH: dict[int, str] = {1: "第一夜", 2: "第二日", 3: "第三日", 4: "第四日", 5: "第五日"}
DAY_DATE_ZH: dict[int, str] = {1: "一月十日", 2: "一月十一日", 3: "一月十二日", 4: "一月十三日", 5: "一月十四日"}
DAY_DATE_EN: dict[int, str] = {1: "Jan 10", 2: "Jan 11", 3: "Jan 12", 4: "Jan 13", 5: "Jan 14"}
DAY_DATE_ISO: dict[int, str] = {1: "2026-01-10", 2: "2026-01-11", 3: "2026-01-12", 4: "2026-01-13", 5: "2026-01-14"}

# Closed whitelist of claims each actor is allowed to grant during subagent/LLM turns
ACTOR_CLAIM_WHITELIST: dict[str, set[str]] = {
    "victor": {"C_VICTOR_2230", "C_VICTOR_FALLGUY_CONFESSION", "C_VICTOR_0315_ACONITE_ROAR"},
    "clara": {"C_CLARA_2140_BITTER"},
    "oliver": {"C_OLIVER_HAMMER", "C_OLIVER_2145_THUD", "C_OLIVER_TAVERN_BRIBE", "C_OLIVER_NIGHT_BRIBE_CRACKED", "C_OLIVER_2215_GRACE_STAIRS"},
    "evelyn": {"C_EVELYN_CUFF_GLASS", "C_GRACE_TRUNK_ACCESS"},
    "grace": {"C_GRACE_HELENA_ACONITE", "C_GRACE_2215_AHEAD", "C_BACKDATED_AUTOPSY_CONSPIRACY", "C_GRACE_2215_EXECUTION"},
    "marcus": {"C_MARCUS_DENIES_MOTIVE", "C_MARCUS_2146_SHATTER", "C_MARCUS_L1_FRAME_EVELYN", "C_MARCUS_2208_STILL_ALIVE"},
}

EXPRESSION_GUARD_FALLBACKS: dict[str, tuple[str, str]] = {
    "victor": (
        "（扶了扶金丝眼镜，敛去方才失言）莫尔先生，暴雪封山之际，还是以法医实证与公证卷宗为准。",
        "(Adjusting his gold spectacles after a slip) Mr. Moore, on a snowbound peak like this, let us keep strictly to forensic facts.",
    ),
    "marcus": (
        "（轻叩紫檀手杖，优雅避开方才口误）莫尔先生见笑了，大雪寒夜容易分神，我们还是回到北境公证法与实证上来。",
        "(Tapping his rosewood cane smoothly) Forgive the lapse, Mr. Moore—this freezing storm dulls the tongue. Let us return to notarized law and fact.",
    ),
    "evelyn": (
        "（眸光微冷，收回失言）大雪压得人头昏脑涨，莫尔先生，少听些不着边际的闲话，拿真凭实据来谈。",
        "(Her gaze cools as she checks herself) This endless snow gives everyone a headache, Mr. Moore—bring hard proof, not stray talk.",
    ),
    "clara": (
        "（咬紧下唇，惶恐垂眸）对、对不起莫尔先生，风雪太大我方才说糊涂了……请按我记下的账目与时间核对吧。",
        "(Biting her lip nervously) F-forgive me, Mr. Moore—the storm rattled my wits. Please check my ledger notes and timestamps instead.",
    ),
    "oliver": (
        "（慌忙搓着围裙，支吾改口）哎哟公证人老爷，酒窖冷风吹得我脑子发懵说胡话了，您还是问正经案情吧！",
        "(Wringing his apron hastily) Pardon me, Notary sir—the cellar chill had me talking nonsense. Ask me plain about the house instead!",
    ),
    "grace": (
        "（提紧煤油灯，面色沉静）风雪喧嚣，老身方才失了分寸。林登先生，按铁证查清旧账才是正理。",
        "(Steadying her kerosene lamp) The storm makes tongues wander, Mr. Moore. Keep your eyes on the ledgers and physical proof.",
    ),
}

ACTORS_META: dict[str, dict[str, str]] = {
    "victor": {
        "name": "维克多·索恩",
        "role": "私人医生 / 医疗信托受托人",
        "portrait": "/assets/portrait_victor.jpg",
        "accent": "#c86c58",
        "badge": "宣称 22:30 死时",
    },
    "clara": {
        "name": "克拉拉·贝尔",
        "role": "机要女秘书",
        "portrait": "/assets/portrait_clara.jpg",
        "accent": "#79b8a5",
        "badge": "21:40 曾上楼送件",
    },
    "oliver": {
        "name": "奥利弗·哈特",
        "role": "庄园主厨兼酒窖管事",
        "portrait": "/assets/portrait_oliver.jpg",
        "accent": "#d4a65e",
        "badge": "掌管晚茶与酒窖",
    },
    "evelyn": {
        "name": "伊芙琳·灰石",
        "role": "继女 / 塞伦画廊主理人",
        "portrait": "/assets/portrait_evelyn.jpg",
        "accent": "#c59ac9",
        "badge": "神色冷傲的继女",
    },
    "grace": {
        "name": "格蕾丝·莫罗",
        "role": "庄园老女管家",
        "portrait": "/assets/portrait_grace.jpg",
        "accent": "#9eb2c2",
        "badge": "掌管全宅总匙",
    },
    "marcus": {
        "name": "马库斯·文斯",
        "role": "家族法律顾问",
        "portrait": "/assets/portrait_marcus.jpg",
        "accent": "#8ba8d0",
        "badge": "塞伦港资深律师",
    },
}

# Chronological sort rank for bitemporal timeline (occurred_at order)
CLAIM_OCCURRED_SORT: dict[str, int] = {
    "C_MINER_LAMP_13": 100,
    "C_BACKDATED_AUTOPSY_CONSPIRACY": 110,
    "C_GRACE_HELENA_ACONITE": 120,
    "C_OLIVER_TAVERN_BRIBE": 200,
    "C_BAROGRAPH_TAMPER": 300,
    "C_MARCUS_NEGATIVE_A": 400,
    "C_EVELYN_TRUNK_STOLEN": 410,
    "C_OLIVER_HAMMER": 510,
    "C_CLARA_2140_BITTER": 520,
    "C_CELLAR_ACOUSTIC_VENT": 530,
    "C_OLIVER_2145_THUD": 535,
    "C_CLOCK_SMASH": 540,
    "C_MARCUS_2146_SHATTER": 545,
    "C_VIAL_ODORLESS_ACONITE": 550,
    "C_BRIDGE_2155_2305": 560,
    "C_EVELYN_CUFF_GLASS": 562,
    "C_MARCUS_SEAL_HOLE": 570,
    "C_UNSEALED_MARCUS_2200_2210": 572,
    "C_MARCUS_L1_FRAME_EVELYN": 575,
    "C_MARCUS_L1_SHATTERED": 576,
    "C_TEA_DRY_RIM_KCN": 580,
    "C_FIREPLACE_KCN_LABEL_A_PRIME": 585,
    "C_MARCUS_DENIES_MOTIVE": 588,
    "C_MARCUS_2208_STILL_ALIVE": 589,
    "C_GRACE_2215_AHEAD": 590,
    "C_OLIVER_2215_GRACE_STAIRS": 591,
    "C_GRACE_TRUNK_ACCESS": 412,
    "C_LAMP_CYANIDE_MICROTRACE": 592,
    "C_GRACE_2215_EXECUTION": 594,
    "C_VICTOR_2230": 600,
    "C_VICTOR_FALLGUY_CONFESSION": 690,
    "C_VICTOR_0315_ACONITE_ROAR": 700,
    "C_CELLAR_FOOTPRINT_0315": 710,
    "C_MARCUS_ASH_A_PRIME": 720,
    "C_OLIVER_NIGHT_BRIBE_CRACKED": 730,
    "C_OLIVER_NIGHT_AMNESIA": 800,
}

# Pure action-only method display overrides (zero conclusion spoilers in button labels!)
CLEAN_METHOD_LABELS: dict[tuple[str, str], str | dict[str, str]] = {
    ("cu_clock", "side_light_check"): "借台灯斜角侧光细察表蒙断口与指针中轴",
    ("cu_teacup", "back_of_hand_waft"): "指背贴近桌面茶渍测温，并隔半尺轻扇嗅辨杯壁细粉",
    ("cu_vent_vial", "cotton_tweezers_extract"): "以棉帕裹住镊尖夹出暗色药瓶，轻嗅瓶口辨识残液",
    ("cu_bridge", "transcribe_without_touching"): "不动桌案原件，逐行抄录记分纸上的时刻与胜负",
    ("cu_cloakroom_trunk", "inspect_lock_and_bottle"): {
        "A": "不动原物，借放大镜细查药瓶刻度、瓶签与锁扣细节",
        "AP": "以铜镊轻夹炉边焦残厚纸，再比对画箱瓶身与锁口",
    },
    ("cu_cloakroom_trunk", "audit_hidden_catch"): "细察红绒药剂格内侧隐蔽弹簧暗扣与磨损方向",
    ("cu_vent_and_shrine", "acoustic_tap_and_floor_check"): "屈指轻叩铁皮风道格栅，留意回声方向与壁面尘迹",
    ("cu_vent_and_shrine", "cotton_gloved_reverse_check"): "隔洁白棉帕轻托灯牌边缘，借烛光侧看正反两面",
    ("cu_vent_and_shrine", "deep_clasp_crystal_check"): "以放大镜与铜镊细查矿灯牌暗扣凹槽与下缘新磕痕",
    ("cu_cellar_night_scene", "measure_snow_prints"): "俯身借侧光比对鞋印轮廓与足跟边沿沾附的细屑",
    ("cu_barograph", "lens_gear_scratch_check"): "隔玻璃罩借窗外雪光，斜照裸露的黄铜齿轮齿面",
    ("cu_camera_negatives", "red_paper_side_check"): {
        "A": "避开强光，托起圆筒盒身细察封口印痕与盒盖刻字",
        "AP": "持生铁火钳小心拨开半熄灰堆，逐件挑出残留物",
    },
    ("cu_camera_negatives", "open_canister_in_daylight"): {
        "A": "直接拧开圆筒暗盒对着雪光拉出底片查验",
        "AP": "抄起水壶浇灭半熄炭灰，直接翻检冷灰中的残块",
    },
    ("cu_camera_negatives", "m_canister_shake"): {
        "A": "直接摇晃圆筒暗盒听声并徒手抠撬封口红蜡",
        "AP": "徒手扒拉尚带余温的炭炉灰堆翻找金属物",
    },
}

# Curated balanced method order so the key method is NOT always #1 across close-ups!
CURATED_METHOD_ORDER: dict[tuple[str, str], list[str]] = {
    ("cu_clock", "glass_face"): ["wipe_dust_check", "side_light_check", "m_glare_front", "force_turn_hands"],
    ("cu_teacup", "spilled_tea"): ["silver_spoon_dip", "m_check_kiln", "back_of_hand_waft", "taste_with_tongue"],
    ("cu_vent_vial", "louver_duct"): ["m_vent_candle", "cotton_tweezers_extract", "m_vent_barehand"],
    ("cu_bridge", "score_sheet"): ["transcribe_without_touching", "m_check_cheat", "snatch_score_sheet"],
    ("cu_cloakroom_trunk", "silver_plate_kit"): ["m_trunk_smell", "inspect_lock_and_bottle", "audit_hidden_catch", "m_trunk_pry"],
    ("cu_vent_and_shrine", "acoustic_vent"): ["m_vent_dust", "m_vent_bang", "acoustic_tap_and_floor_check"],
    ("cu_vent_and_shrine", "laundry_shrine"): ["m_shrine_candle", "rip_black_cloth_open", "cotton_gloved_reverse_check", "deep_clasp_crystal_check"],
    ("cu_cellar_night_scene", "wet_footprints"): ["m_print_wipe", "measure_snow_prints", "m_print_step"],
    ("cu_barograph", "brass_drum"): ["m_baro_paper", "m_baro_lift", "lens_gear_scratch_check"],
    ("cu_camera_negatives", "film_canister"): ["open_canister_in_daylight", "red_paper_side_check", "m_canister_shake"],
}


# Pure diegetic Chinese titles & cleaned prose (zero C_* IDs, zero A/A'/L0/L1/L2/Track jargon in player view!)
CLEAN_CLAIM_DISPLAY: dict[str, dict[str, str]] = {
    "C_VICTOR_2230": {
        "title": "索恩口供：22:30 停钟心衰",
        "kind": "口供",
        "source": "索恩当众口供",
        "time_window": "22:30",
        "text": "索恩指着停在 22:30 的碎裂德国座钟断言亚瑟死于四十分钟前突发心衰，并称彼时自己全程在一楼打桥牌。",
    },
    "C_MARCUS_DENIES_MOTIVE": {
        "title": "马库斯表态：否认涉案与进书房",
        "kind": "口供",
        "source": "马库斯公开表态",
        "time_window": "案发夜",
        "text": "马库斯声称自己案发当夜未曾踏入二楼书房，亦与亚瑟之死及五年前矿难旧账毫无利害纠葛。",
    },
    "C_CLOCK_SMASH": {
        "title": "德国座钟正面砸裂与强拨新痕",
        "kind": "物证",
        "source": "书房座钟勘验",
        "time_window": "21:46",
        "text": "厚弧面玻璃呈自外向内圆形钝器正面砸裂（吻合黄铜小锤口径），极细玻璃屑向外溅落，黄铜中轴根部留有强行顺拨亮痕——22:30 系人为拨快砸停。",
    },
    "C_TEA_DRY_RIM_KCN": {
        "title": "冰凉残茶与干杯壁苦杏仁白粉",
        "kind": "物证",
        "source": "侧翻骨瓷杯勘验",
        "time_window": "案发夜",
        "text": "桌面茶渍早已彻底冰凉结垢；已侧翻淌空且风干的杯壁内缘高处，却附着一撮尚未溶解的白色细粉，隔空轻嗅透出刺鼻苦杏仁气味。",
    },
    "C_VIAL_ODORLESS_ACONITE": {
        "title": "通风口深琥珀空药瓶（无臭苦乌头）",
        "kind": "物证",
        "source": "药房通风口勘验",
        "time_window": "21:49",
        "text": "药房通风百叶夹层深处起获的深琥珀空药瓶残液极苦却毫无苦杏仁气味，属医用高浓无臭苦乌头碱酊剂。",
    },
    "C_BRIDGE_2155_2305": {
        "title": "21:55—23:05 大厅桥牌记分纸",
        "kind": "物证",
        "source": "大厅桥牌桌抄录",
        "time_window": "21:55—23:05",
        "text": "炭笔记分纸清楚记着索恩、伊芙琳、克拉拉三人自 21:55 开局至 23:05 散局全程在一楼壁炉大厅打桥牌。",
    },
    "C_EVELYN_TRUNK_STOLEN": {
        "title": "衣帽间画箱撬痕与缺失氰化钾",
        "kind": "物证",
        "source": "衣帽间画箱勘验",
        "time_window": "案发前",
        "text": "伊芙琳的塞伦画廊画箱黄铜锁扣留有新鲜细铁丝撬痕，瓶签完整的洗银版氰化钾玻璃瓶明显少了一小撮白粉。",
    },
    "C_FIREPLACE_KCN_LABEL_A_PRIME": {
        "title": "壁炉焦糊瓶签残角与羊绒纤维",
        "kind": "物证",
        "source": "壁炉灰口与画箱勘验",
        "time_window": "案发夜",
        "text": "画箱氰化钾瓶签被人仓促刮走，但壁炉灰口检出半片焦糊的塞伦画廊烫金瓶签残角，撬痕处还勾着一缕粘有银盐粉渍的深色羊绒大衣纤维。",
    },
    "C_CELLAR_ACOUSTIC_VENT": {
        "title": "地下酒窖直通书房的传声风道",
        "kind": "物证",
        "source": "地下酒窖勘验",
        "time_window": "21:45",
        "text": "铁皮暖气回风井直通二楼书房、传声清晰如在耳畔，波尔多酒架旁留有新鲜木箱拖拽痕与红酒滴渍。",
    },
    "C_MINER_LAMP_13": {
        "title": "十三号矿灯牌背面临终刻字",
        "kind": "物证",
        "source": "洗衣房暗龛勘验",
        "time_window": "五年前",
        "text": "黄铜矿灯牌背面刻着工头托马斯临终铁钉血字：「渗水条被扣·气囊尚活·医生下井」。",
    },
    "C_CELLAR_FOOTPRINT_0315": {
        "title": "凌晨湿雪牛津皮鞋印与炭炉灰",
        "kind": "物证",
        "source": "酒窖石阶雪痕勘验",
        "time_window": "凌晨 03:15",
        "text": "通往酒窖后门与后院温室的湿雪脚印属绅士牛津皮鞋，鞋底带有一撮温室炭炉灰烬。",
    },
    "C_BAROGRAPH_TAMPER": {
        "title": "平安夜铜盒气压计齿轮逆拨痕",
        "kind": "物证",
        "source": "玻璃温室气压计勘验",
        "time_window": "平安夜 00:15",
        "text": "平安夜停在 00:15 的铜盒自记气压计齿轮留有细铜丝强行逆拨亮痕，与书房德国座钟造假手法一脉相承。",
    },
    "C_MARCUS_NEGATIVE_A": {
        "title": "档案铁柜 M.V.-19 折叠底片暗盒",
        "kind": "物证",
        "source": "旧档案铁柜勘验",
        "time_window": "案发前",
        "text": "铁柜暗角藏有刻着律所编号 M.V.-19 的折叠银盐底片暗盒，封口粘着书房旧遗嘱暗红火漆屑与辛迪加本票存根折角。",
    },
    "C_MARCUS_ASH_A_PRIME": {
        "title": "温室炭炉焦黑 M.V.-19 铜盖与胶片残片",
        "kind": "物证",
        "source": "温室炭炉灰堆勘验",
        "time_window": "凌晨 03:15",
        "text": "温室炭炉灰堆中检出未烧化的银盐胶片齿孔残片、一滴新凝的书房暗红火漆，以及半截刻着 M.V.-19 编号的焦黑黄铜暗盒盖。",
    },
    "C_CLARA_2140_BITTER": {
        "title": "克拉拉证词：21:40 隔门只闻茶苦",
        "kind": "证词",
        "source": "克拉拉面谈",
        "time_window": "21:40",
        "text": "克拉拉证实 21:40 上楼送急件时隔门听见亚瑟只抱怨索恩端来的热茶「苦得刺喉」，走廊里根本没有苦杏仁味。",
    },
    "C_OLIVER_HAMMER": {
        "title": "奥利弗证词：21:30 索恩借黄铜小锤",
        "kind": "证词",
        "source": "奥利弗面谈",
        "time_window": "21:30",
        "text": "奥利弗证实 21:30 索恩亲自到厨房端走热晚茶，并顺手借走了灶台边敲核桃用的黄铜小锤。",
    },
    "C_OLIVER_2145_THUD": {
        "title": "奥利弗证词：21:45 风井听见倒地碎杯",
        "kind": "证词",
        "source": "奥利弗签字证词",
        "time_window": "21:45",
        "text": "奥利弗证实 21:45 透过酒窖回风井听见二楼书房重物倒地与瓷杯摔碎脆响，且 22:10 正给西偏厅林登送热水。",
    },
    "C_OLIVER_TAVERN_BRIBE": {
        "title": "奥利弗证词：老橡木酒馆二千镑本票",
        "kind": "证词",
        "source": "奥利弗秘闻",
        "time_window": "上月",
        "text": "奥利弗上月在灰石镇老橡木酒馆隔屏风撞见马库斯私下收受北境矿业辛迪加二千金镑不记名本票。",
    },
    "C_EVELYN_CUFF_GLASS": {
        "title": "伊芙琳证词：21:55 索恩袖口玻璃屑无杏仁味",
        "kind": "证词",
        "source": "伊芙琳翻供作证",
        "time_window": "21:55",
        "text": "伊芙琳解开对克拉拉的时间差误判后作证：21:55 切牌时亲见索恩右袖口沾着弧形厚玻璃细屑，但身上毫无苦杏仁气味。",
    },
    "C_MARCUS_2146_SHATTER": {
        "title": "马库斯证词：21:46 长廊闻玻璃砸裂",
        "kind": "证词",
        "source": "马库斯签字证词",
        "time_window": "21:46",
        "text": "马库斯画押证实 21:46 在二楼长廊拐角听见书房厚玻璃遭硬物正面砸裂的闷响与弹簧门锁扣合声。",
    },
    "C_MARCUS_SEAL_HOLE": {
        "title": "涂黑卷宗缺口：22:00—22:10 行踪空窗",
        "kind": "卷宗",
        "source": "公证手账复核",
        "time_window": "22:00—22:10",
        "text": "翻检昨夜亲手替马库斯落下的封口黑条，赫然发觉被遮盖的片段恰巧卡在 22:00 至 22:10 牌局正酣、走廊无人的空窗上。",
    },
    "C_UNSEALED_MARCUS_2200_2210": {
        "title": "巴顿副署剥权令：马库斯十点空窗合围",
        "kind": "卷宗",
        "source": "司法剥权令",
        "time_window": "22:00—22:10",
        "text": "封存卷宗的句首句尾赫然露出「22:00 至 22:10 我在【已涂黑】，当时牌局正酣、走廊空无一人」，叠加外部铁证，巴顿副官依法剥夺其公证保密豁免。",
    },
    "C_OLIVER_NIGHT_AMNESIA": {
        "title": "次晨反常：奥利弗突称失忆翻供",
        "kind": "异常",
        "source": "次晨面谈观察",
        "time_window": "次日清晨",
        "text": "昨夜配合的奥利弗今晨神色躲闪、突然声称喝糊涂了记不清酒馆本票，显系凌晨遭人私下封口。",
    },
    "C_OLIVER_NIGHT_BRIBE_CRACKED": {
        "title": "奥利弗招认：凌晨遭马库斯收买封口",
        "kind": "证词",
        "source": "奥利弗崩溃供认",
        "time_window": "凌晨 03:15",
        "text": "奥利弗在铁证前崩溃招认：凌晨马库斯拿三百金镑与赌债威逼收买自己装失忆，并亲眼见其将暗盒投入温室炭炉。",
    },
    "C_VICTOR_FALLGUY_CONFESSION": {
        "title": "索恩顶罪供词：反常全盘认下乌头与氰化钾",
        "kind": "口供",
        "source": "次晨看押室签供",
        "time_window": "次日 03:15",
        "text": "被看押一夜后，索恩并未喊冤，反而冷笑签字认下「下毒、砸钟、连同杯壁苦杏仁氰化钾全是自己所为」，力促巴顿当场封卷——与其一贯只用无臭乌头的习惯极不相符，疑为主动替人顶罪。",
    },
    "C_VICTOR_0315_ACONITE_ROAR": {
        "title": "索恩顶罪崩盘：自承只用无臭乌头、误以为伊芙琳补刀",
        "kind": "口供",
        "source": "看押室翻供",
        "time_window": "看押室翻供",
        "text": "得知伊芙琳 21:55—23:05 全程未离牌桌且画箱遭窃后，索恩脸色惨白推翻顶罪供词：他原以为是伊芙琳替亡母补刀才甘愿扛罪；他发誓自己只下了无臭乌头，十点后另有真凶用窃来的氰化钾补了刀。",
    },
    "C_GRACE_HELENA_ACONITE": {
        "title": "格蕾丝证词：海伦娜苦乌头与 21:49 藏瓶",
        "kind": "证词",
        "source": "格蕾丝面谈",
        "time_window": "五年前 & 21:49",
        "text": "格蕾丝证实五年前主母海伦娜暴毙夜索恩勒令倒掉无臭苦乌头药渣，且当晚 21:49 见白大褂将空药瓶塞进药房通风口。",
    },
    "C_GRACE_2215_AHEAD": {
        "title": "格蕾丝证词：22:15 见尸冷钟已超前停 22:30",
        "kind": "证词",
        "source": "格蕾丝潜入目击",
        "time_window": "22:15",
        "text": "格蕾丝证实 22:15 持总匙潜入书房取旧账时，亚瑟早已气绝冰凉、冷茶泛苦杏仁味，而碎裂座钟竟已超前停在 22:30。",
    },
    "C_MARCUS_L1_FRAME_EVELYN": {
        "title": "马库斯反咬：声称 22:03 见伊芙琳下楼",
        "kind": "口供",
        "source": "马库斯质询口供",
        "time_window": "22:03（存疑）",
        "text": "马库斯改口辩称 22:03 在楼梯口亲眼看见伊芙琳提着裙摆从二楼下来，声称画廊洗银版氰化钾本就是她自己的。",
    },
    "C_MARCUS_L1_SHATTERED": {
        "title": "嫁祸破产：牌局铁证排除了伊芙琳",
        "kind": "卷宗",
        "source": "公证当堂拆穿",
        "time_window": "21:55—23:05",
        "text": "桥牌记分纸钉死伊芙琳 21:55 至 23:05 全程在一楼大厅，当众击碎马库斯 22:03 嫁祸谎言。",
    },
    "C_BACKDATED_AUTOPSY_CONSPIRACY": {
        "title": "黑松矿难共谋：倒签尸检与圣三一法务包",
        "kind": "铁证",
        "source": "矿难旧账核对",
        "time_window": "五年前",
        "text": "五年前亚瑟下令封井骗保，索恩下井过量吗啡灭口托马斯并倒签尸检日期，马库斯封装圣三一银行法务包诱骗恩师沃德签字核销双倍意外险。",
    },
    "C_MARCUS_2208_STILL_ALIVE": {
        "title": "马库斯绝望供词：22:08 偷遗嘱离房时亚瑟尚活且无杏仁味",
        "kind": "口供",
        "source": "马库斯收押供认",
        "time_window": "22:02—22:08",
        "text": "马库斯崩盘供认自己 22:02 潜入偷走新遗嘱附页并烧毁暗盒，但拼死发誓未沾一级谋杀：22:08 他锁门离开时亚瑟仍在微弱喘息，茶杯旁并无白粉，书房里更没有苦杏仁味。",
    },
    "C_OLIVER_2215_GRACE_STAIRS": {
        "title": "奥利弗补充目击：22:08 见马库斯下楼，22:15 见格蕾丝提灯上二楼",
        "kind": "证词",
        "source": "奥利弗楼梯追忆",
        "time_window": "22:08 & 22:15",
        "text": "奥利弗惊醒追忆：22:08 烧水途经楼梯口瞥见马库斯匆匆下楼；22:10 送完热水折返时，于 22:15 亲眼看见老管家格蕾丝提着煤油灯独自悄声走上二楼书房方向。",
    },
    "C_LAMP_CYANIDE_MICROTRACE": {
        "title": "矿灯牌暗扣深度复检：洗银版氰化钾微粒与胡桃木新磕痕",
        "kind": "物证",
        "source": "十三号矿灯牌复检",
        "time_window": "22:15 微痕",
        "text": "第十三号黄铜矿灯牌暗扣凹槽里检出几粒未溶的洗银版白色氰化钾结晶（微带苦杏仁气息），下缘更留有新鲜深胡桃木磕碰擦痕——22:15 有人曾把它带进书房举到垂死的亚瑟眼前。",
    },
    "C_GRACE_TRUNK_ACCESS": {
        "title": "画箱暗扣复核：外扣撬痕为障眼法，唯老管家熟知内层暗扣",
        "kind": "铁证",
        "source": "画箱机关与伊芙琳核实",
        "time_window": "19:30",
        "text": "画箱外扣铁丝痕仅作烟雾，内层红绒弹簧暗扣丝毫无损——全宅除了伊芙琳，唯独每日贴身打理衣帽间的老管家格蕾丝知道怎么一按即开取出氰化钾。",
    },
    "C_GRACE_2215_EXECUTION": {
        "title": "格蕾丝终局坦白：22:15 举矿灯牌亲手氰化补刀",
        "kind": "口供",
        "source": "格蕾丝平静认罪",
        "time_window": "22:15",
        "text": "格蕾丝放下全宅总匙平静坦白：五年前亚瑟下令封井、索恩灭口托马斯并毒杀海伦娜、马库斯倒签法务包；22:15 她见亚瑟尚有一息，遂举起十三号矿灯牌喂下氰化钾补刀，借林登之手让三元凶同归于尽。",
    },
}

# Interactive Black-Pen drafts (zero visual hint on which segment is secret!)
REDACTION_DRAFTS: dict[str, dict[str, Any]] = {
    "oliver": {
        "actor": "oliver",
        "intro": "奥利弗请求依法遮蔽其私事片段，保留有效证词后签字画押。",
        "segments": [
            {"id": "o0", "text": "今晚我在地下酒窖", "is_secret": False},
            {"id": "o1", "text": "替人私自搬走几箱波尔多红酒去灰石镇抵赌债", "is_secret": True},
            {"id": "o2", "text": "时，透过直通二楼书房的铁皮暖气回风井，", "is_secret": False},
            {"id": "o3", "text": "清清楚楚听见楼上重物倒地与瓷杯摔碎，低头看怀表正是 21:45。", "is_secret": False},
        ],
    },
    "marcus": {
        "actor": "marcus",
        "intro": "马库斯请求依法遮蔽其偏厅商业隐私片段，保留楼上听证后签字画押。",
        "segments": [
            {"id": "m0", "text": "案发当夜 21:46，我在二楼长廊拐角清清楚楚听见书房厚玻璃正面砸裂与门锁扣合声；", "is_secret": False},
            {"id": "m1", "text": "此后 22:00 至 22:10 我在", "is_secret": False},
            {"id": "m2", "text": "档案偏厅替塞伦港客户秘密取走私押胶卷与火漆印鉴", "is_secret": True},
            {"id": "m3", "text": "，当时一楼牌局正酣、二楼走廊空无一人。", "is_secret": False},
        ],
    },
    "evelyn": {
        "actor": "evelyn",
        "intro": "伊芙琳若顾忌索恩手里的财务把柄，可请求公证人涂黑她的画廊私事，换取 21:55 桥牌切牌证言。",
        "segments": [
            {"id": "e0", "text": "21:55 桥牌开局切牌时，我亲眼看见索恩右袖口沾着几粒弧形厚玻璃细屑，且身上毫无苦杏仁气味；", "is_secret": False},
            {"id": "e1", "text": "我此前未敢当众发难，只因索恩暗中握着我", "is_secret": False},
            {"id": "e2", "text": "塞伦画廊五千金镑虚假壁画承兑汇票底单", "is_secret": True},
            {"id": "e3", "text": "，恳请公证人将此财务私事涂黑封存。", "is_secret": False},
        ],
    },
}

# Rich multi-zone & distractor forensic methods so every closeup is TRUE v4-grade magnifier hunting!
AUX_FORENSICS_EXTRA: dict[str, dict[str, Any]] = {
    "cu_clock": {
        "extra_methods_in_zone": {
            "glass_face": {
                "m_glare_front": {
                    "label": "借绿罩台灯强光从正前方直照表盘断口",
                    "cost": 1, "trust_delta": 0.0, "reckless": False, "claim_id": None,
                    "title": "正面强光反光 · 看不清断口深浅",
                    "observation": "正面直射光在厚弧面玻璃上晃出刺眼白斑，反而盖住了玻璃碴的凹陷方向与金属轴上的细微划痕。或许该换一个打光角度。",
                }
            }
        },
        "extra_zones": {
            "z_clock_keyhole": {
                "name": "表盘左下 · 铜制发条匙孔",
                "methods": {
                    "m_key_probe": {
                        "label": "用随身公证盒小钥匙插进匙孔试转半圈",
                        "cost": 1, "trust_delta": -0.05, "reckless": False, "claim_id": None,
                        "title": "误触报时音锤 · 惊动走廊众人（公信 -5%）",
                        "observation": "「嗡——」发条错齿猛地拨响了一声低沉的报时钟鸣！门外楼梯口巴顿副官的皮靴立刻重重顿住。切忌拿不相配的工具硬试精密机芯。",
                    },
                    "m_listen_spring": {
                        "label": "不触碰机芯，贴耳隔空轻听游丝张力余声",
                        "cost": 1, "trust_delta": 0.01, "reckless": False, "claim_id": None,
                        "title": "辅助确认：满弦状态下被外力骤停（公信 +1%）",
                        "observation": "能听见发条仍紧紧绷着，钟摆毫无自然耗尽的余摆——这台钟绝非自然停摆。真正的硬破绽在表盘正中。",
                    },
                    "m_smell_oil": {
                        "label": "凑近发条孔细嗅有无齿轮过热焦糊味",
                        "cost": 1, "trust_delta": 0.0, "reckless": False, "claim_id": None,
                        "title": "常规排查：仅余淡雅钟表鲸油味",
                        "observation": "机芯保养极佳，既无生锈卡死也无烧蚀异味，说明停摆完全来自外力破坏。",
                    },
                },
            },
            "z_clock_frame": {
                "name": "右侧雕花红木钟框",
                "methods": {
                    "m_shake_clock": {
                        "label": "双手轻摇座钟木框测试整体稳固程度",
                        "cost": 1, "trust_delta": -0.04, "reckless": False, "claim_id": None,
                        "title": "动静过大 · 险些震落顶雕（公信 -4%）",
                        "observation": "两百磅重的实木座钟发出沉闷吱嘎声，引得门口窥视的人皱眉——它稳如磐石，绝不会被病人倒地撞歪。",
                    },
                    "m_frame_touch": {
                        "label": "沿雕花凸起处细查有无人体磕碰凹痕",
                        "cost": 1, "trust_delta": 0.0, "reckless": False, "claim_id": None,
                        "title": "辅助排除：外框雕花毫发无损",
                        "observation": "凸出的木雕边缘连一丝新划痕或衣物纤维都没有，彻底否定了「倒地撞碎钟面」的说法。把放大镜移回表盘正中细查吧。",
                    },
                    "m_secret_panel": {
                        "label": "敲击木框背板排查是否藏有暗格机关",
                        "cost": 1, "trust_delta": 0.0, "reckless": False, "claim_id": None,
                        "title": "并无机关：只是实心厚红木背板",
                        "observation": "叩击声沉闷厚实，连着几枚老式铁钉——没有廉价侦探小说里的密室机关，真相就在眼前的物理痕迹里。",
                    },
                },
            },
        },
    },
    "cu_teacup": {
        "extra_methods_in_zone": {
            "spilled_tea": {
                "m_check_kiln": {
                    "label": "将翻倒的瓷杯扶正，查验杯底瓷窑落款",
                    "cost": 1, "trust_delta": -0.03, "reckless": False, "claim_id": None,
                    "title": "改动瓷杯原状 · 仅见塞伦港普通窑标（公信 -3%）",
                    "observation": "只是庄园成套采购的皇家骨瓷茶具，扶正反而扰动了桌面茶渍边缘。重点显然在残茶温度与干燥杯壁上的奇特白粉。",
                }
            }
        },
        "extra_zones": {
            "z_cup_tray": {
                "name": "左侧雕花银托盘",
                "methods": {
                    "m_polish_print": {
                        "label": "拿呢绒袖口轻擦银盘边沿寻找隐藏指纹",
                        "cost": 1, "trust_delta": -0.04, "reckless": False, "claim_id": None,
                        "title": "弄巧成拙 · 抹花了原本的油渍印痕（公信 -4%）",
                        "observation": "布料一擦反而把可能留存的手印油迹全糊成了灰雾。",
                    },
                    "m_tray_check": {
                        "label": "不动托盘，目测核对盘面水环数量与尺寸",
                        "cost": 1, "trust_delta": 0.01, "reckless": False, "claim_id": None,
                        "title": "辅助观察：仅放过单人份晚茶（公信 +1%）",
                        "observation": "银盘上只有一只骨瓷茶杯的环形水渍，证明送茶人并未坐下与亚瑟对饮。",
                    },
                    "m_tray_weight": {
                        "label": "翻看银托盘底部排查是否贴有密函夹层",
                        "cost": 1, "trust_delta": 0.0, "reckless": False, "claim_id": None,
                        "title": "并无夹层：纯银实心铸造底板",
                        "observation": "底部只有工匠纯度钢印，并未粘藏任何纸片。",
                    },
                },
            },
            "z_cup_pen": {
                "name": "右侧拔帽黑金钢笔",
                "methods": {
                    "m_cap_pen": {
                        "label": "顺手把散落一旁的笔帽旋回笔杆还原",
                        "cost": 1, "trust_delta": -0.03, "reckless": False, "claim_id": None,
                        "title": "改动遗物原状 · 招致旁人微词（公信 -3%）",
                        "observation": "案发现场任何细节原状都不可随意复原。幸好笔尖的干湿还能查验。",
                    },
                    "m_pen_ink": {
                        "label": "用空白便签纸角轻触笔尖，试探墨迹干湿",
                        "cost": 1, "trust_delta": 0.01, "reckless": False, "claim_id": None,
                        "title": "辅助佐证：笔尖墨迹早已干透结壳（公信 +1%）",
                        "observation": "纸角完全沾不上湿墨！敞口钢笔墨水彻底干结至少需静置一小时以上——这再次动摇了「22:30 遇害」的说法。",
                    },
                    "m_unscrew_barrel": {
                        "label": "拧开笔杆检查墨囊内是否藏有微缩遗书",
                        "cost": 1, "trust_delta": 0.0, "reckless": False, "claim_id": None,
                        "title": "并无夹藏：普通蓝黑铁胆墨囊",
                        "observation": "墨囊充盈正常，并无暗藏纸卷。亚瑟遇害前原本正准备动笔写下什么。",
                    },
                },
            },
        },
    },
    "cu_vent_vial": {
        "extra_methods_in_zone": {
            "louver_duct": {
                "m_vent_barehand": {
                    "label": "直接赤手伸进铁皮通风百叶深处摸索取出",
                    "cost": 1, "trust_delta": -0.06, "reckless": False, "claim_id": None,
                    "title": "赤手污染瓶身 · 划伤指节（公信 -6%）",
                    "observation": "锋利的铁皮百叶差点划破手指，瓶身原有的油渍指纹也被抹花，你只得退回原位重新思量取证手法。",
                },
                "m_vent_candle": {
                    "label": "仅举煤油灯隔着铁栅向夹层内粗略观望",
                    "cost": 1, "trust_delta": 0.0, "reckless": False, "claim_id": None,
                    "title": "隐约反光：夹层深处确实藏着深琥珀玻璃瓶",
                    "observation": "昏暗风道深处闪过一点深琥珀色玻璃反光，但隔着铁栅闻不到残液气味，必须选用合适的无损工具夹出检验。",
                },
            }
        },
        "extra_zones": {
            "z_vent_window": {
                "name": "书房侧廊铅条高窗",
                "methods": {
                    "m_win_latch": {
                        "label": "检查铜插销与窗框内侧积霜是否被撬动",
                        "cost": 1, "trust_delta": 0.0, "reckless": False, "claim_id": None,
                        "title": "排除外贼：窗闩冰霜完整封死",
                        "observation": "铜插销积着整层未融冰花，二楼高窗绝无从室外潜入的可能。",
                    },
                    "m_win_open": {
                        "label": "推开高窗探头察看外墙落雪脚印",
                        "cost": 1, "trust_delta": -0.04, "reckless": False, "claim_id": None,
                        "title": "风雪灌入书房 · 吹散桌面纸页（公信 -4%）",
                        "observation": "狂风夹着雪粒瞬间扑进书房，巴顿副官在门外沉声提醒你切勿破坏室内温湿环境。",
                    },
                },
            },
            "z_vent_floor": {
                "name": "门廊橡木地板缝隙",
                "methods": {
                    "m_floor_scuff": {
                        "label": "俯身借侧光查验地板蜡面有无拖拽磨痕",
                        "cost": 1, "trust_delta": 0.0, "reckless": False, "claim_id": None,
                        "title": "常规观察：仅见众人撞门时的杂乱鞋印",
                        "observation": "撞门时几双皮靴踩乱了门廊尘灰，更有价值的藏匿点应在书架旁边的药房通风百叶口。",
                    }
                },
            },
        },
    },
    "cu_bridge": {
        "extra_methods_in_zone": {
            "score_sheet": {
                "m_check_cheat": {
                    "label": "翻检整副纸牌背面排查是否做了出老千暗记",
                    "cost": 1, "trust_delta": 0.0, "reckless": False, "claim_id": None,
                    "title": "常规排查：普通蓝背亚麻桥牌",
                    "observation": "牌背干净平整，今夜牌局本身无人出千，关键在炭笔记分纸上白纸黑字的开打与散局时刻。",
                }
            }
        },
        "extra_zones": {
            "z_bridge_glass": {
                "name": "桌角水晶威士忌杯",
                "methods": {
                    "m_dip_finger": {
                        "label": "伸手指蘸一点杯中酒液搓揉检验是否掺药",
                        "cost": 1, "trust_delta": -0.04, "reckless": False, "claim_id": None,
                        "title": "举止失礼 · 招来伊芙琳冷哼（公信 -4%）",
                        "observation": "当着宾客把手指伸进客人的酒杯显得极不专业，壁炉旁的伊芙琳冷冷瞥了你一眼。",
                    },
                    "m_glass_check": {
                        "label": "俯身隔空辨识酒香与融冰水线",
                        "cost": 1, "trust_delta": 0.0, "reckless": False, "claim_id": None,
                        "title": "辅助观察：苏格兰麦芽威士忌与白兰地",
                        "observation": "牌桌四只酒杯均属寻常烈酒，无异样苦味。",
                    },
                },
            },
            "z_bridge_window": {
                "name": "蓝背亚麻桥牌与黄铜烟灰缸",
                "methods": {
                    "m_parlor_snow": {
                        "label": "细看散落的蓝背牌面顺序与一旁的空黄铜烟灰缸",
                        "cost": 1, "trust_delta": 0.0, "reckless": False, "claim_id": None,
                        "title": "常规排查：空置黄铜烟灰缸与整齐蓝背桥牌",
                        "observation": "黄铜烟灰缸洁净空置，散开的蓝背桥牌牌背平整无暗记。真正值得核对的在桌面中央的炭笔记分纸。",
                    }
                },
            },
        },
    },
    "cu_cloakroom_trunk": {
        "extra_methods_in_zone": {
            "silver_plate_kit": {
                "m_trunk_pry": {
                    "label": "直接用拆信刀硬撬画箱黄铜搭扣翻检全箱",
                    "cost": 1, "trust_delta": -0.07, "reckless": False, "claim_id": None,
                    "title": "手段粗暴 · 刮花锁扣原痕（公信 -7%）",
                    "observation": "金属刀口把锁扣上细微的旧痕迹刮得面目全非，引得大厅里的伊芙琳面露愠色。",
                },
                "m_trunk_smell": {
                    "label": "合盖绕行，仅靠嗅觉分辨油画松节油与化学气味",
                    "cost": 1, "trust_delta": 0.0, "reckless": False, "claim_id": None,
                    "title": "气味混杂：松节油味盖过一切",
                    "observation": "浓烈的画廊松节油与树脂气味掩盖了细节，必须用放大镜细查锁扣、洗银版药瓶刻度以及壁炉灰口。",
                },
            }
        },
        "extra_zones": {
            "z_trunk_mantel": {
                "name": "油画颜料管与旧画刷",
                "methods": {
                    "m_mantel_portrait": {
                        "label": "翻检锡制颜料管与干硬猪鬃画刷排查藏物",
                        "cost": 1, "trust_delta": 0.0, "reckless": False, "claim_id": None,
                        "title": "常规排查：寻常塞伦画廊油画工具",
                        "observation": "颜料管口结着干涸油彩，只有浓重松节油气味。画箱里真正耐人寻味的是软木塞玻璃药瓶与锁扣处的新鲜划痕。",
                    }
                },
            },
            "z_trunk_stairs": {
                "name": "黄铜锁扣划痕与深色绒丝",
                "methods": {
                    "m_stairs_barton": {
                        "label": "借放大镜凑近细察锁舌边缘的新鲜刮痕与绒丝",
                        "cost": 1, "trust_delta": 0.01, "reckless": False, "claim_id": None,
                        "title": "撬动端倪：细铁丝新痕与深色毛呢纤维（公信 +1%）",
                        "observation": "旧黄铜搭扣上有一道刺目的新鲜金属划亮，锁舌边缘还勾住一丝极细的深色大衣绒毛——请再核对画箱内的白粉药瓶与炉边灰迹。",
                    }
                },
            },
        },
    },
    "cu_vent_and_shrine": {
        "extra_methods_in_zone": {
            "acoustic_vent": {
                "m_vent_bang": {
                    "label": "重重拍打铁皮风管测试楼上回音",
                    "cost": 1, "trust_delta": -0.05, "reckless": False, "claim_id": None,
                    "title": "巨响惊动楼上 · 惹巴顿副官盘问（公信 -5%）",
                    "observation": "铁皮风道把闷响放大数倍直送二楼书房，引得上面一阵骚动——轻叩测声就够了。",
                },
                "m_vent_dust": {
                    "label": "抹去铁管接缝煤灰检查建造年份铭牌",
                    "cost": 1, "trust_delta": 0.0, "reckless": False, "claim_id": None,
                    "title": "常规观察：一八九八年铸铁采暖风道",
                    "observation": "只是老式暖气回风管的铸造铭文，不妨轻叩风道验证传声并细查旁边的波尔多酒架地面。",
                },
            },
            "laundry_shrine": {
                "m_shrine_candle": {
                    "label": "端详石台旁供奉白烛的蜡泪长度",
                    "cost": 1, "trust_delta": 0.0, "reckless": False, "claim_id": None,
                    "title": "常年祭奠：每日都有人静默换烛",
                    "observation": "厚厚一层重叠的冷蜡泪显示这盏祭烛已经点了好几年——面对逝者遗物，务必以礼相待，切忌粗暴扯碰。",
                }
            },
        },
        "extra_zones": {
            "z_cellar_racks": {
                "name": "波尔多木箱与酒架底格",
                "methods": {
                    "m_racks_count": {
                        "label": "不动酒瓶，借烛光清点木箱缺口与尘灰印",
                        "cost": 1, "trust_delta": 0.01, "reckless": False, "claim_id": None,
                        "title": "酒窖缺口：空出两箱陈年波尔多的干净印迹（公信 +1%）",
                        "observation": "落满蛛网的酒架底层赫然空出两块崭新方印，地上沾着几滴尚未干透的深红酒渍——有人近来偷偷往外搬酒。",
                    }
                },
            },
            "z_shrine_candle": {
                "name": "石台滴蜡白烛",
                "methods": {
                    "m_shrine_wax": {
                        "label": "细看石台白烛重叠垂落的冷蜡泪与烟迹",
                        "cost": 1, "trust_delta": 0.0, "reckless": False, "claim_id": None,
                        "title": "常年祭奠：每日都有人静默换烛",
                        "observation": "厚厚一层重叠的冷蜡泪说明这盏祭烛已点了好几年——有人始终默默惦记着墙上那枚矿灯牌的主人。",
                    }
                },
            },
            "z_cellar_coalbin": {
                "name": "无烟块煤木箱",
                "methods": {
                    "m_coal_rake": {
                        "label": "用铁铲翻找无烟煤箱底层有无暗藏物件",
                        "cost": 1, "trust_delta": 0.0, "reckless": False, "claim_id": None,
                        "title": "一无所获：只有寻常无烟块煤",
                        "observation": "煤块沾了一手黑灰，真正值得恭敬细查的是墙钩上系着黑纱的那块黄铜矿灯牌。",
                    }
                },
            },
        },
    },
    "cu_cellar_night_scene": {
        "extra_methods_in_zone": {
            "wet_footprints": {
                "m_print_step": {
                    "label": "把自己的皮鞋直接踩在湿雪鞋印旁比对大小",
                    "cost": 1, "trust_delta": -0.05, "reckless": False, "claim_id": None,
                    "title": "险些踩糊鞋印边缘（公信 -5%）",
                    "observation": "靴跟一滑蹭花了一角泥雪，勘验足迹切忌靠近踩踏，应隔空量度鞋型与残留灰烬。",
                },
                "m_print_wipe": {
                    "label": "用手帕吸干地砖积水看清石板纹理",
                    "cost": 1, "trust_delta": 0.0, "reckless": False, "claim_id": None,
                    "title": "吸走了关键融水轮廓",
                    "observation": "只剩下几星黑灰，还是趁另一串清晰鞋印未干，仔细核对鞋型与炭炉灰迹吧。",
                },
            }
        },
        "extra_zones": {
            "z_night_stairs": {
                "name": "通往后院暗门的石阶拐角",
                "methods": {
                    "m_stairs_bolt": {
                        "label": "检查后门内侧铁插销有无暴力撬痕",
                        "cost": 1, "trust_delta": 0.01, "reckless": False, "claim_id": None,
                        "title": "内鬼无疑：暗门系从室内用钥匙打开（公信 +1%）",
                        "observation": "铁插销毫无撬痕，门缝灌进一丝新雪，证明凌晨出入酒窖与温室的人正住在庄园内。",
                    }
                },
            },
            "z_night_candle": {
                "name": "虚掩木门与铸铁合页",
                "methods": {
                    "m_candle_melt": {
                        "label": "查验木门内侧合页与门栓有无暴力撬痕",
                        "cost": 1, "trust_delta": 0.0, "reckless": False, "claim_id": None,
                        "title": "门锁完好：暗门系从室内用钥匙打开",
                        "observation": "厚重木门虚掩着一条窄缝，铸铁合页与锁舌毫无撬痕，冷白雪气正从门外渗进来——凌晨出入者正住在庄园内。",
                    }
                },
            },
        },
    },
    "cu_barograph": {
        "extra_methods_in_zone": {
            "brass_drum": {
                "m_baro_lift": {
                    "label": "直接掀开玻璃罩拨动镀金记录笔复位测试",
                    "cost": 1, "trust_delta": -0.07, "reckless": False, "claim_id": None,
                    "title": "碰歪记录笔 · 险些毁坏平安夜走纸（公信 -7%）",
                    "observation": "记录笔尖在发黄气压纸上划出一道多余紫痕！老旧精密仪器应隔罩借雪光细察齿轮划痕。",
                },
                "m_baro_paper": {
                    "label": "隔罩抄录平安夜气压骤降曲线读数",
                    "cost": 1, "trust_delta": 0.0, "reckless": False, "claim_id": None,
                    "title": "气象记录：气压针陡停在 00:15",
                    "observation": "曲线本身仅反映平安夜寒潮降临，真正耐人寻味的是走纸圆筒旁边那组裸露的黄铜传动齿轮。",
                },
            }
        },
        "extra_zones": {
            "z_baro_glassdome": {
                "name": "走纸圆筒与气压曲线",
                "methods": {
                    "m_dome_snow": {
                        "label": "隔罩细读泛黄记录纸上的气压折线与停笔刻度",
                        "cost": 1, "trust_delta": 0.0, "reckless": False, "claim_id": None,
                        "title": "气象停摆：墨线骤然顿止在平安夜 00:15",
                        "observation": "细紫墨线原本平滑走纸，却在平安夜 00:15 处突兀停住——把放大镜移向右侧裸露的黄铜传动齿轮细看吧。",
                    }
                },
            },
            "z_baro_snowdrift": {
                "name": "玻璃罩外积雪温室拱窗",
                "methods": {
                    "m_drift_sill": {
                        "label": "借窗外反射雪光查验玻璃罩边缝有无积灰断层",
                        "cost": 1, "trust_delta": 0.0, "reckless": False, "claim_id": None,
                        "title": "寒光映罩：冷白漫射光极利查验金属微痕",
                        "observation": "厚雪把室外冷白光线均匀折射进罩内，刚好能照清右侧黄铜齿轮上不同寻常的细微金属亮痕。",
                    }
                },
            },
        },
    },
    "cu_camera_negatives": {
        "extra_methods_in_zone": {
            "film_canister": {
                "m_canister_shake": {
                    "label": "直接摇晃圆筒暗盒听声并徒手抠撬封口红蜡",
                    "cost": 1, "trust_delta": -0.05, "reckless": False, "claim_id": None,
                    "title": "动作草率 · 险些损毁底片与封蜡印纹（公信 -5%）",
                    "observation": "粗暴摇晃暗盒与徒手抠撬封蜡极易震坏尚未定影的银盐底片与暗红火漆印纹，应避开强光仔细托起查验。",
                    "observation_a_prime": "炭炉余灰尚带微温且脆化胶片一碰即碎，徒手扒拉极易烫伤并毁掉残留物，必须借生铁火钳小心分拣。",
                }
            }
        },
        "extra_zones": {
            "z_archive_alt": {
                "name": "上层火漆卷宗 / 炉边生铁火钳",
                "methods": {
                    "m_alt_inspect": {
                        "label": "不动原状，细察卷宗封蜡印纹或火钳沾灰",
                        "cost": 1, "trust_delta": 0.01, "reckless": False, "claim_id": None,
                        "title": "现场比对：暗红火漆与书房印泥一脉相承（公信 +1%）",
                        "observation": "无论是旧档案卷宗封口的暗红火漆，还是炭炉旁铁火钳口沾着的蜡屑烟炱，都隐约指向某种急于藏匿或焚毁的密件。",
                    }
                },
            },
            "z_archive_stub": {
                "name": "碎裂暗红火漆与撕裂票据残角",
                "methods": {
                    "m_stub_read": {
                        "label": "隔空细辨残纸边沿的花体字迹与碎蜡断口",
                        "cost": 1, "trust_delta": 0.0, "reckless": False, "claim_id": None,
                        "title": "可疑残角：像是某份票据存根与刚撬开的火漆",
                        "observation": "碎裂的暗红蜡块断口尚新，压着的半张泛黄票据纸质考究，关键物证就在左侧那只刻字金属圆盒里。",
                    }
                },
            },
        },
    },
}


def clean_observation_text(raw: str) -> tuple[str, str]:
    """Strip engineering brackets like [原态 A · 精密勘验] into clean detective title + narrative."""
    txt = (raw or "").strip()
    title = "现场勘验记录"
    if txt.startswith("【") and "】" in txt:
        idx = txt.index("】")
        head = txt[1:idx]
        body = txt[idx + 1 :].strip()
        for junk in ("原态 A · ", "蜕变态 A' · ", "跨纪元铁证！", "关键法医反转！", "凌晨 03:15 铁证！", "核心铁证！", "焚毁铁证！", "毁证残留！"):
            head = head.replace(junk, "")
        head = head.replace("迷惑项", "常规排查").replace("精密勘验", "勘验入卷").strip(" ·！")
        title = head or "勘验入卷"
        return title, body or txt
    return title, txt


def actor_diegetic_mood(ws: dict[str, Any], actor_id: str) -> str:
    if actor_id == "victor":
        if ws.get("act3_grace_exposed") or ws.get("case_concluded"):
            return "已伏法认罪"
        if ws.get("victor_fallguy_broken"):
            return "顶罪崩盘"
        if ws.get("victor_fallguy_active"):
            return "冷笑顶罪中"
        return "二楼偏室看押中" if ws.get("act1_victor_broken") else "神色镇定"
    tier = ws.get("npc_defense_tier", {}).get(actor_id, "L0")
    if actor_id == "marcus":
        if ws.get("day2_reckoning_done") or tier == "BROKEN":
            return "已由巴顿收押"
        if ws.get("day", 1) == 1:
            return "已签保密笔录" if "marcus" in ws.get("redacted_actors", []) else "神态从容"
        return {"L0": "气定神闲", "L1": "词锋骤利", "L2": "强作镇定"}.get(tier, "神色莫测")
    if actor_id == "grace":
        if ws.get("act3_grace_exposed") or tier == "BROKEN":
            return "已放下总匙"
        if tier == "L3":
            return "静待裁决"
        if ws.get("day2_reckoning_done"):
            return "波澜不惊"
        return {"L0": "冷眼观望", "L1": "略显松动", "L2": "全力协助"}.get(tier, "沉默寡言")
    if tier == "BROKEN":
        return "防线崩塌"
    if actor_id == "oliver":
        if tier == "L3":
            return "惊骇吐实"
        if ws.get("day", 1) >= 2 and ws.get("night1_track") == "TRACK_B_CLEAN_NIGHT_ALLIANCE" and tier not in ("L2", "L3"):
            return "神色慌乱"
        if "oliver" in ws.get("redacted_actors", []) or tier == "L2":
            return "已如实画押"
        return "局促不安" if tier == "L1" else "神色躲闪"
    if actor_id == "evelyn":
        if tier == "L2":
            return "惊觉暗扣真相"
        if tier == "L1":
            return "已肯作证"
        return "神色骤冷" if ws.get("evelyn_pressure_escalated") else "冷傲戒备"
    if actor_id == "clara":
        return "愿私下协助" if tier != "L0" else "神情紧张"
    return "神色莫测"


def local_ngram_encode(texts: list[str], dim: int = 512) -> np.ndarray:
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


def detect_bge_dir(explicit: str | None = None) -> Path | None:
    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit))
    env_dir = os.environ.get("MRMEM_BGE_DIR")
    if env_dir:
        candidates.append(Path(env_dir))
    candidates.extend([PACK_ROOT / "models" / "bge_small_zh_v1_5", Path("/tmp/bge_small_zh_v1_5")])
    for c in candidates:
        if c.exists() and any(c.glob("*.onnx")):
            return c.resolve()
    return None


def trust_band(trust: float) -> str:
    if trust >= 0.65:
        return "公信稳固"
    if trust >= 0.45:
        return "暗生猜忌"
    return "岌岌可危"


def serialize_stored_sb(
    b: Any,
    include_superseded_prefix: bool = False,
    visible_ids: set[str] | None = None,
) -> dict[str, Any]:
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


class LiveMRMemGameEngine:
    """Thread-safe in-process real MR-Mem + Mind-Runtime (MR) engine powering V5/v0.2."""

    def __init__(
        self,
        run_dir: Path,
        mrmem_repo: Path,
        bge_dir: str | None = None,
        mr_repo: Path | None = None,
        personas_override: dict[str, Any] | None = None,
    ) -> None:
        self.run_dir = run_dir.resolve()
        self.mrmem_repo = mrmem_repo.resolve()
        self.bge_dir = bge_dir
        self.mr_repo = detect_mind_runtime_repo(str(mr_repo) if mr_repo else None)
        self.lock = threading.RLock()
        self.wt = json.loads((CARTRIDGE_DIR / "borrowed_clock_world_v3.json").read_text(encoding="utf-8"))
        self.pre = json.loads((CARTRIDGE_DIR / "borrowed_clock_preingest_6actors_v3.json").read_text(encoding="utf-8"))
        self.pool: Any = None
        self._cached_encode_fn: Any = None
        self.encoder_id: str = "local-ngram-512"
        self.state_epoch: int = 1
        self.ws: dict[str, Any] = {}
        self.pending_toasts: list[dict[str, Any]] = []
        self.llm_config: dict[str, Any] = {
            "enabled": False,
            "base_url": os.environ.get("V5_LLM_URL", "http://127.0.0.1:11434/v1/chat/completions"),
            "model": os.environ.get("V5_LLM_MODEL", "qwen2.5:7b"),
        }
        self.mr = GreystoneMRBridge(
            mr_repo=self.mr_repo,
            personas_override=personas_override,
        )
        self.arbiter = ActionArbiter(self.mr, tenant_prefix=TENANT_PREFIX)
        self.snapshot_store = AtomicSnapshotStore(self.run_dir)
        self.bg_queue: queue.Queue[dict[str, Any]] = queue.Queue()
        self._bg_thread = threading.Thread(target=self._bg_worker, daemon=True)
        self._bg_thread.start()

        if (self.run_dir / "world_state.json").exists() and (self.run_dir / "minds").exists():
            self._load_existing()
        else:
            self.reset_game()

    def _drain_bg_queue(self) -> None:
        while True:
            try:
                self.bg_queue.get_nowait()
                self.bg_queue.task_done()
            except queue.Empty:
                break

    def _close_pool_safely(self) -> None:
        pool = self.pool
        self.pool = None
        if pool is None:
            return
        slots = list(getattr(pool, "_slots", {}).values())
        shared_svc = getattr(pool, "_shared_service", None)
        try:
            pool.close()
        except Exception:
            pass
        finally:
            if shared_svc is not None:
                try:
                    shared_svc.close()
                except Exception:
                    pass
            for slot in slots:
                svc = getattr(slot, "service", None)
                if svc is not None:
                    try:
                        svc.close()
                    except Exception:
                        pass
            consensus = getattr(pool, "consensus", None)
            if consensus is not None:
                try:
                    consensus.close()
                except Exception:
                    pass
                purge = getattr(consensus, "purge_ledger", None)
                if purge is not None:
                    try:
                        purge.close()
                    except Exception:
                        pass
            audit = getattr(pool, "audit", None)
            if audit is not None:
                try:
                    audit.close()
                except Exception:
                    pass
            del slots, shared_svc, consensus, audit, pool
            gc.collect()

    def _open_pool(self) -> None:
        self._close_pool_safely()
        if str(self.mrmem_repo / "src") not in sys.path:
            sys.path.insert(0, str(self.mrmem_repo / "src"))
        from mr_mem_aml.truespan.service import _make_bge_onnx_encoder
        from mr_mem_aml.truespan.tenant_pool import TenantTrueSpanPool

        if self._cached_encode_fn is None:
            resolved_bge = detect_bge_dir(self.bge_dir)
            if resolved_bge is not None:
                self._cached_encode_fn = _make_bge_onnx_encoder(resolved_bge)
                self.encoder_id = f"BAAI/bge-small-zh-v1.5 ({resolved_bge})"
            else:
                self._cached_encode_fn = lambda texts: local_ngram_encode(texts, dim=512)
                self.encoder_id = "local-ngram-512"

        self.pool = TenantTrueSpanPool(
            data_dir=self.run_dir / "minds",
            tenant_isolation="per_user",
            max_loaded_tenants=16,
            compile_profile="companion",
            encode_fn=self._cached_encode_fn,
            encoder_id=self.encoder_id,
            vector_dim=512,
        )

    def _save_ws(self) -> None:
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.ws["arbiter_log"] = list(self.arbiter.arbiter_log[-64:])
        (self.run_dir / "world_state.json").write_text(
            json.dumps(self.ws, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        self.mr.save_state(self.run_dir / "mr_state.json")

    def _load_existing(self) -> None:
        with self.lock:
            self.ws = json.loads((self.run_dir / "world_state.json").read_text(encoding="utf-8"))
            if not self.mr.load_state(self.run_dir / "mr_state.json"):
                self.mr.reset(self.ws.get("clock_iso", "2026-01-10T23:15:00Z"))
            self.arbiter.arbiter_log = list(self.ws.get("arbiter_log") or [])[-64:]
            self._open_pool()

    def reset_game(self, lang: str = "zh") -> dict[str, Any]:
        is_en = norm_lang(lang) == "en"
        with self.lock:
            self.state_epoch += 1
            self._drain_bg_queue()
            self._close_pool_safely()
            if self.run_dir.exists():
                trash_dir = self.run_dir.parent / f".reset_trash_{self.run_dir.name}_{uuid.uuid4().hex[:8]}"
                rm_err: OSError | None = None
                moved = False
                for attempt in range(6):
                    try:
                        self.run_dir.rename(trash_dir)
                        moved = True
                        rm_err = None
                        break
                    except OSError as exc:
                        rm_err = exc
                        gc.collect()
                        time.sleep(0.05 + 0.02 * attempt)
                if moved:
                    for attempt in range(6):
                        try:
                            shutil.rmtree(trash_dir)
                            rm_err = None
                            break
                        except OSError as exc:
                            rm_err = exc
                            gc.collect()
                            time.sleep(0.05 + 0.02 * attempt)
                if rm_err is not None:
                    if moved and trash_dir.exists() and not self.run_dir.exists():
                        try:
                            trash_dir.rename(self.run_dir)
                        except OSError:
                            pass
                    try:
                        if self.ws and self.run_dir.exists() and not (self.run_dir / "world_state.json").exists():
                            self._save_ws()
                        if (self.run_dir / "minds").exists():
                            self._open_pool()
                    except Exception:
                        pass
                    err_msg = (
                        f"Unable to reset game because a save database file is locked ({rm_err}). Please wait a moment or close any process holding the save folder and try again."
                        if is_en
                        else f"无法重新开局：存档数据库文件正被占用（{rm_err}）。请稍候片刻或关闭占用存档目录的程序后重试。"
                    )
                    return {"ok": False, "code": "RESET_FILE_LOCKED", "error": err_msg}
            self.run_dir.mkdir(parents=True, exist_ok=True)
            self._open_pool()
            for _, sdata in self.pre["shards"].items():
                for w in sdata["windows"]:
                    self.pool.add({
                        "user_id": sdata["tenant_user_id"],
                        "session_id": w["session_id"],
                        "compile_profile": "companion",
                        "occurred_at_hint": w.get("occurred_at_hint"),
                        "messages": w["messages"],
                        "inline_proposal": w["inline_proposal"],
                    })

            self.mr.reset("2026-01-10T23:15:00Z")
            self.arbiter.arbiter_log.clear()
            self.ws = {
                "schema": "greystone_borrowed_clock_v5_live",
                "encoder_id": self.encoder_id,
                "day": 1,
                "max_days": MAX_DAYS,
                "phase": "day1_late_night",
                "clock_iso": "2026-01-10T23:15:00Z",
                "slots_left": DAILY_SLOTS[1],
                "jury_trust": self.wt["rules"]["initial_trust"],
                "redaction_debts": 0,
                "backfire_ending": False,
                "deadline_expired": False,
                "thorns_roar_fired": False,
                "victor_fallguy_active": False,
                "victor_fallguy_broken": False,
                "surface_case_closed": False,
                "act3_dawn_fired": False,
                "day4_lifeline_delivered": False,
                "act1_victor_broken": False,
                "act2_marcus_broken": False,
                "day2_reckoning_done": False,
                "act3_grace_exposed": False,
                "final_verdict_pending": False,
                "final_verdict_choice": None,
                "case_concluded": False,
                "marcus_fraud_unsealed": False,
                "night1_track": None,
                "ending_code": None,
                "ending_detail": None,
                "player_room": "study",
                "unlocked_rooms": ["study", "parlor", "wine_cellar"],
                "actor_locations": dict(self.wt["rules"]["day1_initial_locations"]),
                "npc_defense_tier": {"victor": "L0", "clara": "L0", "evelyn": "L0", "oliver": "L0", "grace": "L0", "marcus": "L0"},
                "cloakroom_trunk_state": "A_INTACT",
                "cloakroom_trunk_cause": None,
                "negatives_state": "A_INTACT",
                "negatives_burnt_cause": None,
                "arbiter_log": [],
                "evelyn_pressure_escalated": False,
                "world_ticks_fired": [],
                "bg_events_fired": [],
                "two_way_entropy_log": [],
                "notebook_claims": ["C_VICTOR_2230"],
                "claim_acquired_meta": {
                    "C_VICTOR_2230": {
                        "day": 1,
                        "at": "2026-01-10T23:10:00Z",
                        "label": "第一夜 23:10",
                        "seq": 0,
                    }
                },
                "inspected_methods": [],
                "redacted_actors": [],
                "redaction_offers_unlocked": [],
                "redaction_pre_seal_ts": {},
                "redaction_previews": {},
                "last_live_sb_id": {},
                "night_epiphanies": {},
                "chat_history": {a: [] for a in ACTORS_META},
                "player_notes": "",
                "turn_seq": 0,
                "observed_fog_log": [
                    {
                        "at": "2026-01-10T23:10:00Z",
                        "text": "暴雪封桥、电报断线之夜，配枪的巴顿副官于 23:05 顶雪归来，随众人撞开书房门发现亚瑟伏案气绝；巴顿当即锁死猎枪柜把守楼梯口，索恩指着 22:30 碎裂座钟断言死于四十分钟前突发心衰。",
                        "text_en": "With the blizzard sealing the bridge and telegraph lines down, armed Deputy Barton returned at 23:05 and joined the household in breaking down the locked study door to find Arthur dead at his desk. Barton locked the gun cabinet and posted guard at the stairs while Dr. Thorne pointed to the shattered 22:30 clock and declared sudden heart failure forty minutes earlier.",
                    }
                ],
                "gm_causal_log": [],
            }
            self.pending_toasts.clear()
            self._save_ws()
            return self.get_state(lang=lang)

    def _apply_trust(self, delta: float) -> None:
        self.ws["jury_trust"] = round(max(0.20, min(0.95, self.ws["jury_trust"] + delta)), 2)
        if self.ws["jury_trust"] <= 0.30 and not self.ws.get("case_concluded"):
            self.ws["backfire_ending"] = True
            self.ws["case_concluded"] = True
            self._evaluate_ending()

    def _grant_claims(self, cids: list[str]) -> list[str]:
        added = []
        meta = self.ws.setdefault("claim_acquired_meta", {})
        cur_day = int(self.ws.get("day", 1))
        day_lbl = DAY_LABEL_ZH.get(cur_day, f"第{cur_day}日") + " "
        hhmm = (self.ws.get("clock_iso") or "2026-01-10T23:15:00Z")[11:16]
        for c in cids:
            cc = c.strip()
            if cc and cc not in self.ws["notebook_claims"]:
                self.ws["notebook_claims"].append(cc)
                if cc not in meta:
                    meta[cc] = {
                        "day": cur_day,
                        "at": self.ws.get("clock_iso", ""),
                        "label": f"{day_lbl}{hhmm}",
                        "seq": len(meta),
                    }
                added.append(cc)
        return added

    def _advance_clock(self, minutes: int = 2) -> str:
        cur_dt = parse_utc_iso(self.ws["clock_iso"])
        nxt_dt = cur_dt + timedelta(minutes=max(0, int(minutes)))
        cur_day = int(self.ws.get("day", 1))
        if cur_day == 1:
            # Cap Day 1 strictly below 03:00Z so Night 1 (03:15Z) & Day 2 (09:00Z) stay strictly monotonic
            cap_dt = datetime(2026, 1, 11, 2, 55, 0, tzinfo=UTC)
            if nxt_dt > cap_dt:
                nxt_dt = cap_dt
        else:
            # Days 2..5 stay on their calendar day (Jan 11..14) strictly before next dawn
            day_num = min(14, 9 + cur_day)
            cap_dt = datetime(2026, 1, day_num, 23, 55, 0, tzinfo=UTC)
            if nxt_dt > cap_dt:
                nxt_dt = cap_dt
        nxt = nxt_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        if nxt > self.ws["clock_iso"]:
            self.ws["clock_iso"] = nxt
        self.mr.advance_virtual_clock(self.ws["clock_iso"])
        if self.pool is not None:
            self.arbiter.sweep_invalidated_and_expired(pool=self.pool, ws=self.ws)
        return self.ws["clock_iso"]

    def _write_arbiter_sb(
        self,
        *,
        actor: str,
        speaker: str,
        content: str,
        text: str,
        facets: list[str],
        standing: bool = False,
        contradicts: list[str] | None = None,
    ) -> str | None:
        uid = f"{TENANT_PREFIX}::{actor}"
        ts = self.ws["clock_iso"]
        self.ws["turn_seq"] += 1
        prev_id = self.ws["last_live_sb_id"].get(actor)
        action = "contradicts" if contradicts else "new"
        item: dict[str, Any] = {
            "action": action,
            "anchors": ["msg:0"],
            "text": text,
            "facets": facets,
            "standing": standing,
            "occurred_at_hint": ts[:10],
        }
        if contradicts:
            item["contradicts"] = list(contradicts)
        elif prev_id:
            item["after"] = [prev_id]
        self.pool.add({
            "user_id": uid,
            "session_id": f"mr_arbiter_{actor}_t{self.ws['turn_seq']:03d}",
            "compile_profile": "companion",
            "occurred_at_hint": ts[:10],
            "messages": [{"role": "user", "speaker": speaker, "timestamp": ts, "content": content}],
            "inline_proposal": {"v": 1, "items": [item]},
        })
        with self.pool.lease(uid) as svc:
            gid = svc.runtime.store.blocks[-1].global_id
        self.ws["last_live_sb_id"][actor] = gid
        return gid

    def _arbiter_callbacks(self) -> dict[str, Any]:
        return {
            "log_fog": self._log_fog,
            "push_toast": self._push_toast,
            "grant_claims": self._grant_claims,
            "write_sb": self._write_arbiter_sb,
            "apply_trust": self._apply_trust,
        }

    def _push_toast(
        self, title: str, text: str, kind: str = "fog", title_en: str | None = None, text_en: str | None = None
    ) -> None:
        self.pending_toasts.append({
            "at": self.ws["clock_iso"],
            "title": title,
            "text": text,
            "title_en": title_en or title,
            "text_en": text_en or text,
            "kind": kind,
        })

    def _log_fog(self, at: str, text: str, text_en: str | None = None) -> None:
        entry: dict[str, Any] = {"at": at, "text": text}
        if text_en:
            entry["text_en"] = text_en
        self.ws["observed_fog_log"].insert(0, entry)

    def _build_scene_ambient(self, actor_id: str) -> dict[str, Any]:
        loc = self.ws["actor_locations"].get(actor_id, "parlor")
        room = self.wt["rooms"].get(loc, {})
        day = self.ws.get("day", 1)
        barton = (
            "佩左轮手枪的联邦护送副官巴顿正锁死枪柜并把守二楼楼梯口。"
            if not self.ws.get("act1_victor_broken")
            else "佩左轮手枪的联邦护送副官巴顿正佩枪守在二楼书房外通宵看押被反锁的索恩。"
        )
        weather_by_day = {
            1: "北境联邦历七六年一月十日深夜 · 暴风雪封桥断线，后院温室通道已被暴雪封堵（窗外只有暴雪与寒风，绝无雨水，绝无现代设备！）",
            2: "北境联邦历七六年一月十一日清晨 · 暴雪初歇，后院温室雪径刚被铲通，距除雪车开道尚余四日（窗外白雪皑皑，绝无雨水或现代设备！）",
            3: "北境联邦历七六年一月十二日 · 寒潮僵持孤峰，距蒸汽除雪车开道尚余三日（窗外严寒积雪，绝无雨水或现代设备！）",
            4: "北境联邦历七六年一月十三日 · 山谷隐约传来蒸汽除雪车清障轰鸣，距开道仅余两日（窗外寒雪皑皑，绝无雨水或现代设备！）",
            5: "北境联邦历七六年一月十四日 · 最后二十四小时，蒸汽除雪车明晨 08:00 即抵石拱吊桥（窗外严冬冷雪，绝无雨水或现代设备！）",
        }
        weather = weather_by_day.get(day, weather_by_day[2])
        return {
            "era_and_weather_guard": weather,
            "order_guard_deputy_barton": barton,
            "day": day,
            "max_days": self.ws.get("max_days", MAX_DAYS),
            "days_remaining": max(0, int(self.ws.get("max_days", MAX_DAYS)) - day + 1),
            "night1_track": self.ws.get("night1_track"),
            "clock_iso": self.ws["clock_iso"],
            "unlocked_rooms": list(self.ws.get("unlocked_rooms") or ["study", "parlor", "wine_cellar"]),
            "current_room_id": loc,
            "current_room_name": room.get("name", loc),
            "others_in_same_room": [a for a, r in self.ws["actor_locations"].items() if r == loc and a != actor_id],
        }

    def _check_world_ticks(self) -> list[dict[str, Any]]:
        if self.ws.get("day", 1) != 1 or self.ws.get("act1_victor_broken"):
            return []
        events: list[dict[str, Any]] = []
        fired = set(self.ws.get("world_ticks_fired", []))
        slots = self.ws["slots_left"]

        if slots <= 5 and "tick_d1_slot5_evelyn" not in fired:
            self.ws["world_ticks_fired"].append("tick_d1_slot5_evelyn")
            if self.ws["npc_defense_tier"].get("evelyn", "L0") == "L0":
                self.ws["evelyn_pressure_escalated"] = True
                ts = self.ws["clock_iso"]
                self.ws["turn_seq"] += 1
                self.pool.add({
                    "user_id": f"{TENANT_PREFIX}::evelyn",
                    "session_id": f"worldtick_d1_slot5_evelyn_t{self.ws['turn_seq']:03d}",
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
                fog = "壁炉旁，索恩趁递酒之机俯身压低嗓音对伊芙琳说了句什么；伊芙琳脸色骤冷，合拢纸牌按在桌面，目光沉了下来。"
                fog_en = "By the hearth, Thorne leaned in while pouring a drink and murmured something low to Evelyn; her expression turned to ice as she snapped her cards flat against the table."
                self._log_fog(ts, fog, fog_en)
                self._push_toast("壁炉旁暗流", fog, "warn", "Hearthside Undertow", fog_en)
                events.append({"tick": "tick_d1_slot5_evelyn", "fog_hint": fog, "fog_hint_en": fog_en})

        if slots <= 2 and "tick_d1_slot2_trunk_label" not in fired:
            self.ws["world_ticks_fired"].append("tick_d1_slot2_trunk_label")
            if "C_EVELYN_TRUNK_STOLEN" not in self.ws["notebook_claims"]:
                if self.ws.get("cloakroom_trunk_state") != "A_PRIME_SCORCHED":
                    self.ws["cloakroom_trunk_state"] = "A_PRIME_SCORCHED"
                    self.ws["cloakroom_trunk_cause"] = "world_tick_slot2"
                ts = self.ws["clock_iso"]
                fog = "一楼壁炉火光突然蹿亮一瞬，空气里飘过一丝烫金厚纸被匆匆投入火舌的焦糊味，旋即被人用火钳压进了炉灰里。"
                fog_en = "Flames in the ground-floor hearth flare suddenly; a sharp scorch of heavy gilt paper drifts into the air before someone presses it down beneath the ash with iron tongs."
                self._log_fog(ts, fog, fog_en)
                self._push_toast("壁炉焦味异象", fog, "danger", "Scorched Paper by the Hearth", fog_en)
                events.append({"tick": "tick_d1_slot2_trunk_label", "fog_hint": fog, "fog_hint_en": fog_en})

        return events

    def _bg_worker(self) -> None:
        """Async non-blocking background NPC-to-NPC intrigue settlement worker with epoch fencing."""
        while True:
            job = self.bg_queue.get()
            try:
                delay = float(job.get("delay", 1.8))
                job_epoch = int(job.get("epoch", -1))
                if delay > 0:
                    time.sleep(delay)
                with self.lock:
                    # Epoch fence: discard any pre-rollback / pre-reset in-flight job (0 future bleed!)
                    if job_epoch != -1 and job_epoch != self.state_epoch:
                        continue
                    if self.pool is None:
                        continue
                    jtype = job.get("type")
                    if jtype == "victor_whisper_evelyn" and "victor_whisper_evelyn" not in self.ws.get("bg_events_fired", []):
                        self.ws["bg_events_fired"].append("victor_whisper_evelyn")
                        ts = self._advance_clock(1)
                        self.ws["actor_locations"]["victor"] = "parlor"
                        self.ws["turn_seq"] += 1
                        self.pool.add({
                            "user_id": f"{TENANT_PREFIX}::evelyn",
                            "session_id": f"async_bg_victor_evelyn_t{self.ws['turn_seq']:03d}",
                            "compile_profile": "companion",
                            "occurred_at_hint": ts[:10],
                            "messages": [
                                {"role": "user", "speaker": "victor", "timestamp": ts, "content": "（幕后低语）夫人，林登已盯上书房座钟和冷茶，塞伦画廊五千镑假汇票底单还在我箱子里，您务必咬死牌局口径。"},
                                {"role": "assistant", "speaker": "evelyn", "timestamp": ts, "content": "不必劳您提醒，索恩医生。暴风雪夜里我比谁都清醒，管好您自己的袖口吧。"},
                            ],
                            "inline_proposal": {"v": 1, "items": [
                                {"action": "new", "anchors": ["msg:0", "msg:1"], "text": "索恩从书房下楼借添酒私下拿财务软肋敲打伊芙琳稳住桥牌口径令其神色骤冷", "facets": ["幕后暗涌", "索恩威胁"], "standing": False, "occurred_at_hint": ts[:10]},
                                {"action": "new", "anchors": ["msg:0"], "text": "索恩幕后提及塞伦画廊五千金镑虚假壁画承兑汇票底单威胁伊芙琳", "facets": ["私罪把柄", "谈判私罪关联"], "standing": True, "occurred_at_hint": ts[:10]},
                            ]},
                        })
                        self.ws["turn_seq"] += 1
                        prev_v = self.ws["last_live_sb_id"].get("victor")
                        v_item: dict[str, Any] = {
                            "action": "new", "anchors": ["msg:0"],
                            "text": "索恩下楼赴一楼大厅借添白兰地暗中敲打伊芙琳稳住桥牌局不在场证明",
                            "facets": ["幕后暗涌", "人际筹码"], "standing": False, "occurred_at_hint": ts[:10],
                        }
                        if prev_v:
                            v_item["after"] = [prev_v]
                        self.pool.add({
                            "user_id": f"{TENANT_PREFIX}::victor",
                            "session_id": f"async_bg_victor_self_t{self.ws['turn_seq']:03d}",
                            "compile_profile": "companion",
                            "occurred_at_hint": ts[:10],
                            "messages": [{"role": "user", "speaker": "victor", "timestamp": ts, "content": "我已下楼在大厅壁炉旁私下敲打完伊芙琳，暂且稳住了桥牌口径。"}],
                            "inline_proposal": {"v": 1, "items": [v_item]},
                        })
                        with self.pool.lease(f"{TENANT_PREFIX}::victor") as svc:
                            self.ws["last_live_sb_id"]["victor"] = svc.runtime.store.blocks[-1].global_id
                        if "tick_d1_slot5_evelyn" not in self.ws.get("world_ticks_fired", []):
                            fog = "楼梯传来沉稳脚步声——索恩走下一楼壁炉大厅，在伊芙琳身畔停步片刻；伊芙琳指尖一僵，不动声色把面前的白兰地酒杯推远了半寸。"
                            fog_en = "Steady footsteps descend the stairs—Dr. Thorne enters the parlor and pauses beside Evelyn; her fingers stiffen as she quietly nudges her brandy glass half an inch away."
                            self._log_fog(ts, fog, fog_en)
                            self._push_toast("楼下动静", fog, "fog", "Movement Downstairs", fog_en)
                        self._save_ws()
                    elif jtype == "clara_whisper_evelyn" and "clara_whisper_evelyn" not in self.ws.get("bg_events_fired", []):
                        self.ws["bg_events_fired"].append("clara_whisper_evelyn")
                        ts = self._advance_clock(1)
                        self.ws["turn_seq"] += 1
                        self.pool.add({
                            "user_id": f"{TENANT_PREFIX}::evelyn",
                            "session_id": f"async_bg_clara_evelyn_t{self.ws['turn_seq']:03d}",
                            "compile_profile": "companion",
                            "occurred_at_hint": ts[:10],
                            "messages": [{"role": "user", "speaker": "clara", "timestamp": ts, "content": "（添柴低语）伊芙琳小姐，公证人查出老爷晚茶有毒，千万别碰索恩经手的酒水！我打牌时真的不知情！"}],
                            "inline_proposal": {"v": 1, "items": [{
                                "action": "new", "anchors": ["msg:0"],
                                "text": "克拉拉趁壁炉添柴悄悄耳语提醒伊芙琳书房晚茶有毒且自己打牌时并不知情",
                                "facets": ["幕后暗涌", "克拉拉耳语"], "standing": False, "occurred_at_hint": ts[:10],
                            }]},
                        })
                        fog = "壁炉旁，克拉拉趁添柴的阴影飞快在伊芙琳耳边低语了一句；伊芙琳眼尾微凛，握着红桃纸牌的指节微微泛白。"
                        fog_en = "In the shadow of the fireplace, Clara swiftly whispers a warning into Evelyn's ear while tending the logs; Evelyn's eyes narrow and her knuckles whiten around her cards."
                        self._log_fog(ts, fog, fog_en)
                        self._push_toast("壁炉低语", fog, "fog", "Whisper by the Hearth", fog_en)
                        self._save_ws()
            except Exception as exc:
                self._push_toast("后台队列告警", str(exc), "warn")
            finally:
                self.bg_queue.task_done()

    def _recall_internal(self, actor: str, query: str, as_of: str | None = None) -> dict[str, Any]:
        uid = f"{TENANT_PREFIX}::{actor}"
        sp: dict[str, Any] = {"user_id": uid, "query": query, "include_spans": True}
        if as_of:
            sp["as_of"] = as_of
        sr = self.pool.search(sp)
        with self.pool.lease(uid) as svc:
            visible_raw = [
                b for b in svc.runtime.store.blocks
                if b.lifecycle == "active" and (not as_of or (b.timestamp or "") <= as_of)
            ]
            visible_ids = {b.global_id for b in visible_raw} if as_of else None
            active_blocks = [
                serialize_stored_sb(b, include_superseded_prefix=True, visible_ids=visible_ids)
                for b in visible_raw
            ]
            archived_count = sum(1 for b in svc.runtime.store.blocks if b.lifecycle != "active")
        return {
            "actor": actor,
            "scene_ambient": self._build_scene_ambient(actor),
            "recalled_summaries": sr.get("summaries", []),
            "recalled_true_spans": sr.get("spans", []),
            "active_blocks_in_own_shard": active_blocks,
            "sealed_or_archived_block_count": archived_count,
        }

    def _commit_internal(
        self,
        actor: str,
        speaker: str,
        utterance: str,
        reply: str,
        memory_action: str,
        memory_text: str,
        facets: list[str],
        target_ids: list[str] | None = None,
        sin_text: str = "",
        standing: bool = False,
        grant_claims: list[str] | None = None,
        trust_delta: float = 0.0,
        spend_slot: bool = False,
    ) -> dict[str, Any]:
        uid = f"{TENANT_PREFIX}::{actor}"
        ts = self._advance_clock(2)
        self.ws["turn_seq"] += 1
        sid = f"live_d{self.ws['day']}_t{self.ws['turn_seq']:03d}_{actor}"
        tids = target_ids or []
        prev_live_id = self.ws["last_live_sb_id"].get(actor)

        inherited_standing = standing
        if memory_action == "updates" and tids:
            with self.pool.lease(uid) as svc:
                for b in svc.runtime.store.blocks:
                    if b.global_id in set(tids) and getattr(b, "standing", False):
                        inherited_standing = True
                        break

        anchors = ["msg:0", "msg:1"] if reply else ["msg:0"]
        primary_item: dict[str, Any] = {
            "action": memory_action,
            "anchors": anchors,
            "text": memory_text,
            "facets": facets,
            "standing": inherited_standing,
            "occurred_at_hint": ts[:10],
        }
        if memory_action == "updates" and tids:
            primary_item["updates"] = tids
        if memory_action == "contradicts" and tids:
            primary_item["contradicts"] = tids
        if prev_live_id and memory_action == "new":
            primary_item["after"] = [prev_live_id]

        items = [primary_item]
        if sin_text:
            items.append({
                "action": "new", "anchors": anchors, "text": sin_text,
                "facets": ["私罪把柄", "谈判私罪关联"], "standing": True, "occurred_at_hint": ts[:10],
            })

        # Idempotent dedup: avoid appending identical duplicate 'new' memory blocks on repeated same-tier clicks
        dup_existing_id: str | None = None
        if memory_action == "new" and not sin_text and not tids:
            clean_mem = (memory_text or "").strip()
            with self.pool.lease(uid) as svc:
                for b in reversed(svc.runtime.store.blocks):
                    if b.lifecycle == "active" and (b.text or "").strip() == clean_mem:
                        dup_existing_id = b.global_id
                        break

        if dup_existing_id:
            created_ids = [dup_existing_id]
        else:
            msgs = [{"role": "user", "speaker": speaker, "timestamp": ts, "content": utterance}]
            if reply:
                msgs.append({"role": "assistant", "speaker": actor, "timestamp": ts, "content": reply})

            self.pool.add({
                "user_id": uid,
                "session_id": sid,
                "compile_profile": "companion",
                "occurred_at_hint": ts[:10],
                "messages": msgs,
                "inline_proposal": {"v": 1, "items": items},
            })
            with self.pool.lease(uid) as svc:
                created_ids = [b.global_id for b in svc.runtime.store.blocks[-len(items):]]
            self.ws["last_live_sb_id"][actor] = created_ids[0]

        if any(k in "".join(facets) for k in ("清晨", "顿悟", "醒悟", "梦境", "回溯")):
            self.ws["night_epiphanies"][actor] = {"at": ts, "block_id": created_ids[0], "text": memory_text}

        added = self._grant_claims(grant_claims or [])
        if trust_delta:
            self._apply_trust(trust_delta)
        ticks = []
        if spend_slot:
            self.ws["slots_left"] = max(0, self.ws["slots_left"] - 1)
            ticks = self._check_world_ticks()
        self._save_ws()
        return {
            "created_block_ids": created_ids,
            "inherited_standing": inherited_standing,
            "chained_after": prev_live_id if (prev_live_id and memory_action == "new") else None,
            "granted_claims": added,
            "world_tick_events": ticks,
        }

    def _call_local_llm(self, actor: str, recall_pkt: dict[str, Any], utterance: str, lang: str = "zh") -> dict[str, Any] | None:
        if not self.llm_config.get("enabled"):
            return None
        url = (self.llm_config.get("base_url") or "").strip()
        if not url or not (url.startswith("http://127.0.0.1") or url.startswith("http://localhost")):
            return None  # Hard guard: strictly local only (paid_api: forbidden!)
        prompt_file = PROMPTS_DIR / f"npc_{actor}_prompt.md"
        sys_prompt = prompt_file.read_text(encoding="utf-8") if prompt_file.exists() else ""
        if norm_lang(lang) == "en":
            sys_prompt += "\n\nIMPORTANT: The player is playing in English. Write `public_reply` and `visible_body_language` in crisp 1920s detective-fiction English (keep `public_reply` concise, ~60-110 words) while strictly keeping the JSON output schema."
        user_payload = json.dumps({
            "scene_ambient": recall_pkt["scene_ambient"],
            "defense_tier": self.ws["npc_defense_tier"].get(actor, "L0"),
            "mr_affect_guidance": self.mr.build_prompt_affect_guidance(actor, lang=lang),
            "active_blocks_in_own_shard": recall_pkt["active_blocks_in_own_shard"],
            "player_utterance": utterance,
        }, ensure_ascii=False)
        body = json.dumps({
            "model": self.llm_config.get("model", "qwen2.5:7b"),
            "temperature": 0.4,
            "messages": [
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": user_payload},
            ],
        }).encode("utf-8")
        req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=12) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            txt = data["choices"][0]["message"]["content"]
            s = txt.find("{")
            e = txt.rfind("}")
            if s != -1 and e > s:
                return json.loads(txt[s : e + 1])
        except Exception:
            return None
        return None

    def _builtin_cognitive_reply(self, actor: str, recall_pkt: dict[str, Any], utterance: str) -> dict[str, Any]:
        """Real MR-Mem state-aware 1920s responder (bilingual zh/en, 0 external setup, <40ms!)."""
        u = utterance or ""
        ul = u.lower()
        tier = self.ws["npc_defense_tier"].get(actor, "L0")
        day = self.ws["day"]
        track = self.ws.get("night1_track")
        owned = set(self.ws["notebook_claims"])
        is_redacted = actor in self.ws["redacted_actors"]
        branch_key = ""

        # Default structure
        out: dict[str, Any] = {
            "public_reply": "",
            "visible_body_language": "",
            "public_reply_en": "",
            "visible_body_language_en": "",
            "memory_action": "new",
            "target_ids": [],
            "memory_text": f"林登向{ACTORS_META[actor]['name']}问询案情细节，对方保持戒备简短回应",
            "sin_text": "",
            "facets": ["现场对话"],
            "grant_claims": [],
            "ready_for_redaction_deal": False,
            "redaction_offer": None,
            "async_bg_job": None,
        }

        if actor == "victor":
            if self.ws.get("act3_grace_exposed"):
                branch_key = "victor_act3_done"
                out["public_reply"] = "……竟是格蕾丝？！难怪茶杯里是伊芙琳画箱的氰化钾……五年前海伦娜和托马斯的两笔血债，她忍了整整五年，连我也被她当成了借刀的引子！"
                out["visible_body_language"] = "金丝眼镜滑落掌心，面如死灰，久久说不出话"
                out["memory_text"] = "索恩闻知格蕾丝系真正补刀执刑人后骇然失声"
            elif self.ws.get("act1_victor_broken") and self.ws.get("victor_fallguy_active") and not self.ws.get("victor_fallguy_broken"):
                has_innocence_proof = bool({"C_BRIDGE_2155_2305", "C_VIAL_ODORLESS_ACONITE", "C_EVELYN_TRUNK_STOLEN", "C_FIREPLACE_KCN_LABEL_A_PRIME"} & owned)
                if has_innocence_proof and any(k in ul for k in (
                    "伊芙琳", "桥牌", "画箱", "乌头", "顶罪", "空瓶", "通风口", "清白", "牌桌", "氰化", "替",
                    "evelyn", "bridge", "trunk", "aconite", "fall", "vial", "vent", "innocent", "cyanide", "cover",
                )):
                    branch_key = "victor_fallguy_cracked"
                    self.ws["victor_fallguy_broken"] = True
                    self.ws["npc_defense_tier"]["victor"] = "L1"
                    fg_blocks = [b for b in recall_pkt["active_blocks_in_own_shard"] if "顶罪误判" in b["facets"]]
                    out["public_reply"] = "……什么？！伊芙琳 21:55 到 23:05 压根没离开过牌桌，画箱也是被人偷撬的？！……见鬼！我欠海伦娜一条命，以为是她女儿补的刀才认全罪扛下来！我只下了无臭苦乌头，十点后另有真凶进过书房！"
                    out["visible_body_language"] = "隔着铁栅脸色骤然惨白，先前强撑的冷笑顷刻碎裂，颤手死死抠住门框"
                    out["memory_action"] = "updates" if fg_blocks else "new"
                    out["target_ids"] = [fg_blocks[0]["global_id"]] if fg_blocks else []
                    out["memory_text"] = "索恩得知伊芙琳全程在桥牌桌且画箱遭窃后推翻顶罪误判惊骇翻供坚称自己仅用无臭乌头必另有真凶补刀"
                    out["facets"] = ["顶罪翻供", "乌头无臭宣言"]
                    out["grant_claims"] = ["C_VICTOR_0315_ACONITE_ROAR"]
                else:
                    branch_key = "victor_fallguy_hold"
                    out["public_reply"] = "我不是已经在笔录上画押认全罪了吗，莫尔先生？热茶、座钟、连同杯壁那撮苦杏仁白粉全是我一手所为。案子已经水落石出，请巴顿副官趁早封卷结案吧，不必再折腾无辜的人了。"
                    out["visible_body_language"] = "隔着木门冷笑低语，眼底却闪过一丝刻意护住某人的决绝"
                    out["memory_text"] = "索恩在看押室坚持主动认下全罪试图诱导公证人早日封卷以保护误以为动手的伊芙琳"
                    out["facets"] = ["主动顶罪", "看押室口供"]
                    out["grant_claims"] = ["C_VICTOR_FALLGUY_CONFESSION"]
            elif self.ws["day2_reckoning_done"]:
                branch_key = "victor_d2_done"
                out["public_reply"] = "……马库斯竟发誓 22:08 离开书房时亚瑟还没死、杯里也没苦杏仁味？！莫尔先生，我下的是无臭乌头，马库斯又没下氰化钾，牌桌三人在楼下——那 22:08 以后还有谁拿着书房钥匙？！"
                out["visible_body_language"] = "金丝眼镜滑落鼻梁，瞳孔骤缩，第一次真正流露出寒意"
                out["memory_text"] = "索恩听闻马库斯未下氰化钾后骇然追问牌桌与马库斯之外尚有何人持钥匙入室"
            elif self.ws["act1_victor_broken"]:
                branch_key = "victor_detained"
                out["public_reply"] = "既然伊芙琳清白无辜，我绝不替别人背这口一级谋杀的黑锅！我向来只用无臭苦乌头碱，你去侧廊药房通风百叶口起获我塞进去的深琥珀空瓶便知真假——盯紧十点之后进过书房的人！"
                out["visible_body_language"] = "隔着看押室木门铁栅冷声低吼，眼底燃起毒蛇般的怨恨"
                out["memory_text"] = "索恩翻供后坚持自己仅用无臭乌头并引导林登查验药房通风口空瓶与十点后潜入者"
                out["facets"] = ["看押室反咬", "乌头无臭宣言"]
            elif (
                ("C_TEA_DRY_RIM_KCN" in owned and any(k in ul for k in ("苦杏仁", "白粉", "氰化", "冷茶", "茶", "毒", "almond", "powder", "cyanide", "cold tea", "tea", "poison")))
                or any(k in ul for k in ("苦杏仁", "杏仁", "氰", "白粉", "almond", "cyanide", "powder"))
            ):
                branch_key = "victor_almond"
                out["public_reply"] = "……苦杏仁？公证人先生的鼻子倒是比法医还别致。暴雪夜炉火将熄，茶凉结垢乃常理；22:30 停钟时我正与两位女士在楼下打桥牌。恕我先下楼安抚伊芙琳小姐。"
                out["visible_body_language"] = "听见「苦杏仁」三字眼神骤滞半秒，右臂垂落时不动声色微缩袖口，借口转身下楼"
                out["memory_text"] = "林登质询苦杏仁茶渍索恩闻言微怔半秒旋即冷驳并准备下楼敲打伊芙琳"
                out["facets"] = ["现场对话", "死时主张"]
                out["async_bg_job"] = {"type": "victor_whisper_evelyn", "delay": 1.6}
            elif any(k in ul for k in ("冷茶", "茶", "杯", "晚茶", "饮", "tea", "cup", "drink")):
                branch_key = "victor_tea"
                out["public_reply"] = "亚瑟晚间向来习惯喝一杯温热的安神红茶，今晚也是我照例从厨房端上来的。他病发倒地时大概失手带翻了茶杯；暴雪夜炉火渐弱，茶渍凉透并不足为奇。莫尔先生若存疑，不妨自行细验书桌现场。"
                out["visible_body_language"] = "神色如常，食指轻推金丝眼镜，不卑不亢"
                out["memory_text"] = "林登问及书房晚茶索恩神色镇定以寻常安神茶与炉火渐弱作答"
                out["facets"] = ["现场对话", "晚茶说辞"]
            elif any(k in ul for k in ("座钟", "砸", "玻璃", "划痕", "指针", "clock", "smash", "glass", "scratch", "hands", "dial")):
                branch_key = "victor_clock"
                out["public_reply"] = "座钟玻璃碎裂不过是亚瑟病发倒地时撞击所致。暴雪夜室内光线昏暗，莫尔先生不必把寻常磕碰当成玄机——22:30 我一直在楼下打桥牌。恕我先下楼看看客人们。"
                out["visible_body_language"] = "神色微冷，下意识用左手轻整右侧西装袖口，随即转身下楼"
                out["memory_text"] = "林登质疑座钟正面砸裂与指针划痕索恩冷言敷衍并下楼稳住伊芙琳"
                out["facets"] = ["现场对话", "死时主张"]
                out["async_bg_job"] = {"type": "victor_whisper_evelyn", "delay": 1.6}
            elif any(k in ul for k in ("矿难", "沃德", "五年前", "旧账", "mine", "ward", "five years", "black pine", "autopsy")):
                branch_key = "victor_mine"
                out["public_reply"] = "五年前黑松矿难的医疗鉴证均经联邦当局合规归档，沃德先生当年也是亲自核验过全套卷宗才签字的。暴雪夜里拿陈年旧账影射在下，未免有失公证人分寸。"
                out["visible_body_language"] = "眸光骤冷，语气平稳却透出隐约压迫感"
                out["memory_text"] = "林登探问五年前黑松矿难旧账索恩以官方归档为由冷淡挡回"
                out["facets"] = ["现场对话", "黑松矿难"]
            else:
                branch_key = "victor_default"
                out["public_reply"] = "莫尔先生，巴顿副官就在楼梯口看着呢。22:30 座钟停摆时我全程在一楼壁炉大厅打桥牌，亚瑟死于绝症并发心衰，无须在暴雪夜疑神疑鬼。"
                out["visible_body_language"] = "食指轻推金丝眼镜，神色滴水不漏"
                out["memory_text"] = "索恩向林登重申座钟停摆时刻自己正在一楼打桥牌"
                out["facets"] = ["现场对话", "死时主张"]

        elif actor == "marcus":
            if tier == "BROKEN" or self.ws["day2_reckoning_done"]:
                branch_key = "marcus_broken"
                out["public_reply"] = "……行，我全认了！16:30 偷拍旧遗嘱、22:02 持副匙偷新遗嘱附页、烧暗盒、五年前封装倒签法务包都是我干的！但我贪财绝不敢背绞刑——22:08 我锁门下楼时亚瑟明明还在喘气，杯子里根本没有苦杏仁味！你们抓错了真正补刀的人！"
                out["visible_body_language"] = "玳瑁眼镜滑落鼻梁，在巴顿副官看押下脸色惨白地绝望嘶喊"
                out["memory_text"] = "马库斯彻底崩溃供认偷遗嘱与五年前倒签法务包却发誓离开书房时亚瑟尚活且毫无苦杏仁味"
                out["grant_claims"] = ["C_MARCUS_2208_STILL_ALIVE", "C_BACKDATED_AUTOPSY_CONSPIRACY"]
            elif self.ws.get("marcus_fraud_unsealed"):
                branch_key = "marcus_d2_l2_clean"
                out["public_reply"] = "你竟拿残句说动巴顿副官撕毁了公证保密豁免……笑话！纵然那十分钟空窗摊在桌上，在北境法庭上讲的是闭环实证——没有毒源异样、排除旁人与确凿物证合围，你休想给塞伦港律师定罪！"
                out["visible_body_language"] = "脸色发白，指节死死攥着紫檀手杖银头，语声已透出强撑的沙哑"
                out["memory_text"] = "马库斯得知保密豁免遭巴顿副署剥夺后强作镇定并以闭环法理证据链负隅顽抗"
                out["grant_claims"] = ["C_MARCUS_DENIES_MOTIVE"]
            elif day == 1 or not self.ws.get("thorns_roar_fired"):
                has_study_lead = bool({"C_CLOCK_SMASH", "C_TEA_DRY_RIM_KCN"} & owned)
                if is_redacted:
                    branch_key = "marcus_d1_redacted"
                    out["public_reply"] = "公证保密程序既已生效，我自当信守承诺。刚才签下的笔录写得明明白白：21:46 我在二楼长廊听见书房玻璃正面砸裂与门锁扣合声，希望对您的调查有所助益。"
                    out["visible_body_language"] = "从容收起钢笔，神态儒雅得体"
                    out["memory_text"] = "马库斯在保密遮蔽生效后按约配合"
                elif has_study_lead and any(k in ul for k in (
                    "行踪", "长廊", "听见", "动静", "书房", "线索", "座钟", "玻璃", "帮忙", "证词", "闷响", "楼上", "细节", "响动", "声音", "异响", "核对", "并非", "心衰", "蹊跷",
                    "whereabouts", "hallway", "corridor", "heard", "sound", "noise", "crash", "study", "clue", "clock", "glass", "help", "testimony", "impact", "upstairs", "detail", "heart failure", "natural", "suspicious", "anomal", "shatter", "accident", "sound",
                )):
                    branch_key = "marcus_d1_offer"
                    out["public_reply"] = "既然您已看出二楼书房绝非寻常意外，我倒确实在楼上长廊撞见过一道极要紧的动静。只是按时刻算，我紧接着去偏厅替塞伦港一位客户处理过私押委托——按北境公证法，若您愿将这段无关本案的商业隐私依法遮蔽封存、不入公开卷宗，我便把楼上那声闷响的确切时刻正式画押给您。"
                    out["visible_body_language"] = "扶了扶玳瑁眼镜，语声压低，颇为审慎地望向你"
                    out["memory_text"] = "马库斯得知林登已查出书房异状后提出愿献出楼上听证换取林登依法遮蔽其偏厅商业私事"
                    out["sin_text"] = "马库斯口头谈判承认在档案偏厅替塞伦港客户取走私押胶卷与火漆印鉴"
                    out["grant_claims"] = ["C_MARCUS_DENIES_MOTIVE"]
                    out["ready_for_redaction_deal"] = True
                    out["redaction_offer"] = {
                        "actor": "marcus",
                        "label": "马库斯请求依法遮蔽其偏厅商业隐私，换取楼上听证正式画押",
                        "label_en": "Marcus asks to seal his private archive errand in exchange for signing his upstairs testimony",
                        "banned_probe": "私押胶卷",
                        "kept_probe": "21:46",
                        "grant_claims": ["C_MARCUS_2146_SHATTER"],
                    }
                else:
                    branch_key = "marcus_d1_default"
                    out["public_reply"] = "案发前后我一直在偏厅整理信托档卷，并未踏入二楼书房，与五年前矿难旧账更无私下利害。不过在楼上经过时，我似隐约听见一声沉闷异响——待您先查清书房里究竟发生了什么，我们不妨再私下核对细节。"
                    out["visible_body_language"] = "双手交叠拄着紫檀手杖，措辞严谨得体"
                    out["memory_text"] = "马库斯向林登表态自己未入书房且与矿难旧账无私下纠葛并暗示等查清书房异状后再谈"
                    out["grant_claims"] = ["C_MARCUS_DENIES_MOTIVE"]
            else:
                if tier == "L0":
                    branch_key = "marcus_d2_l0"
                    out["public_reply"] = "索恩关在屋里疯咬罢了！莫尔先生，单凭一盏冷茶与几粒白粉，既证明不了真有第二人进过书房，更连不上我半根汗毛——您若拿得出确凿的药理矛盾，再翻您的公证手账不迟。"
                    out["visible_body_language"] = "慢条斯理掸去袖口浮雪，气定神闲"
                    out["memory_text"] = "马库斯在第二幕 L0 防线嗤笑索恩疯言并要求林登拿出第二凶手化学铁证"
                    out["grant_claims"] = ["C_MARCUS_DENIES_MOTIVE"]
                elif tier == "L1":
                    branch_key = "marcus_d2_l1"
                    out["public_reply"] = "既已查明茶杯里另下了氰化钾，我便直说：22:03 我在楼梯口亲眼瞥见伊芙琳提着裙摆从二楼匆匆下来！画廊那瓶洗银版氰化钾本就是她的，我只是顾全家族体面才没早讲！"
                    out["visible_body_language"] = "露出伪善的无奈叹息，眼神毒辣地瞟向大厅伊芙琳"
                    out["memory_text"] = "马库斯退守 L1 防线毒辣甩锅伊芙琳称看见其下楼并嫁祸画廊氰化钾"
                else:
                    if track == "TRACK_A_BLACKPEN_BACKFIRE" and not self.ws["marcus_fraud_unsealed"]:
                        branch_key = "marcus_d2_l2_trackA"
                        out["public_reply"] = "就算牌局保了伊芙琳又如何？莫尔先生，我那十分钟的行踪可是您昨夜亲笔落印封存的保密条款！按北境公证法您无权援引——除非您拿得出欺诈铁证，请巴顿副官当面剥夺我的保密豁免！"
                        out["visible_body_language"] = "脸色发白却死死抓住公证保密条例当最后盾牌"
                        out["memory_text"] = "马库斯陷入 L2 绝境死咬昨夜公证黑笔保密特权拒不松口"
                    else:
                        branch_key = "marcus_d2_l2_clean"
                        out["public_reply"] = "笑话！区区几句臆测也想定塞伦港律师的罪？莫尔先生，在北境法庭上讲的是闭环实证——您若真捏着铁证，大可翻开手账请巴顿副官来当面公证裁决！"
                        out["visible_body_language"] = "指节攥得发白，声音已显出强撑的沙哑"
                        out["memory_text"] = "马库斯在 L2 绝境负隅顽抗等待林登红笔终局总攻"

        elif actor == "clara":
            if any(k in ul for k in ("黑笔", "涂黑", "封口", "遮蔽", "black pen", "redact", "censor", "seal", "black out")):
                branch_key = "clara_refuse_black"
                out["public_reply"] = "遮蔽笔录？莫尔先生不必如此！我清白无私罪，只是五年前托马斯托我送停工预警条被截走让我愧疚至今——笔录上请一字不差如实记着吧。"
                out["visible_body_language"] = "眼眶泛红却挺直脊背，断然回绝"
                out["memory_text"] = "克拉拉面对遮蔽提议断然拒绝并重申自身清白无私罪"
            elif tier == "L0" and bool({"C_CLOCK_SMASH", "C_TEA_DRY_RIM_KCN"} & owned) and any(k in ul for k in (
                "毒", "苦杏仁", "冷茶", "茶", "座钟", "砸", "蹊跷", "异样",
                "poison", "almond", "tea", "cup", "clock", "smash", "wrong", "amiss", "suspicious", "anomal", "study",
            )):
                branch_key = "clara_d1_break"
                self.ws["npc_defense_tier"]["clara"] = "L1"
                out["public_reply"] = "茶里竟真有蹊跷？！21:40 我送四百二十金镑急件上楼时，隔门听见老爷只骂索恩端来的热茶「苦得刺喉」——走廊里根本没有苦杏仁味！我打牌时真不知情啊！"
                out["visible_body_language"] = "浑身剧震，颤手递出海关急件单号，转身朝大厅壁炉旁的伊芙琳投去焦急一眼"
                out["memory_text"] = "克拉拉得知茶中有毒后惊醒交出隔门听闻老爷只骂茶苦无杏仁味并准备暗中提醒伊芙琳"
                out["grant_claims"] = ["C_CLARA_2140_BITTER"]
                out["async_bg_job"] = {"type": "clara_whisper_evelyn", "delay": 1.4}
            elif day >= 2:
                branch_key = "clara_d2"
                out["public_reply"] = "我彻夜难眠才猛然想起——平安夜次晨我抄录温室气象记录时，铜盒气压计僵停在 00:15，齿轮上竟满是细铜丝逆拨的划痕。当时只当老旧卡壳，如今想起来实在发冷。"
                out["visible_body_language"] = "攥紧手帕，把平安夜气象抄录单递进林登手里"
                out["memory_text"] = "克拉拉次晨向林登指出平安夜温室气压计齿轮逆拨划痕与昨夜座钟同源"
            else:
                branch_key = "clara_d1_default"
                out["public_reply"] = "莫尔先生，晚饭后打牌前我确实上二楼送过一趟急件，但被索恩医生冷脸拦在了门外……大厅里人多眼杂，您先去书房细查一番，若发觉什么蹊跷再告诉我好吗？"
                out["visible_body_language"] = "死死抱紧皮面速记夹，飞快瞟了眼楼梯方向"
                out["memory_text"] = "克拉拉因畏惧索恩暂未吐露茶苦细节，等待林登查明书房异状"

        elif actor == "evelyn":
            misjudge_blocks = [b for b in recall_pkt["active_blocks_in_own_shard"] if "双时态误判" in b["facets"]]
            misjudge_id = misjudge_blocks[0]["global_id"] if misjudge_blocks else None
            has_trunk = bool({"C_EVELYN_TRUNK_STOLEN", "C_FIREPLACE_KCN_LABEL_A_PRIME"} & owned)
            if self.ws.get("day2_reckoning_done") and (
                tier == "L2"
                or any(k in ul for k in ("暗扣", "画箱", "格蕾丝", "氰化", "22:08", "马库斯", "管家", "catch", "trunk", "grace", "cyanide", "marcus", "housekeeper"))
            ):
                branch_key = "evelyn_act3_catch"
                self.ws["npc_defense_tier"]["evelyn"] = "L2"
                out["public_reply"] = "马库斯压根没动我的氰化钾？！……天哪，莫尔先生，快去复查画箱内层红绒弹簧暗扣！外扣铁丝痕不过是障眼法，那道隐蔽暗扣全宅除了我，只有每日贴身整理衣帽间的格蕾丝知道怎么一按即开！"
                out["visible_body_language"] = "脸色瞬间褪尽血色，指尖微颤，难以置信地望向地下酒窖方向"
                out["memory_text"] = "伊芙琳得知马库斯未动氰化钾后惊觉唯独贴身打理衣帽间的格蕾丝熟悉画箱隐蔽暗扣"
                out["grant_claims"] = ["C_GRACE_TRUNK_ACCESS"]
            elif tier in ("L1", "L2"):
                if day >= 2 and self.ws.get("thorns_roar_fired"):
                    branch_key = "evelyn_l1_d2"
                    out["public_reply"] = "马库斯竟敢污蔑我 22:03 下楼？！桥牌记分纸白纸黑字写着 21:55 到 23:05 我全程没离开过牌桌！再说五年前我母亲海伦娜也是死前抱怨索恩的乌头安神酊苦得刺喉！"
                    out["visible_body_language"] = "美目含霜，将桥牌记分纸重重拍在红木桌面"
                    out["memory_text"] = "伊芙琳怒斥马库斯栽赃并强调桥牌记分纸与亡母海伦娜乌头旧案"
                else:
                    branch_key = "evelyn_l1_d1"
                    out["public_reply"] = "我亲眼所见的就这些：21:55 切牌瞬间，索恩右袖口确实沾着弧形厚玻璃细屑，但他身上绝没有半点苦杏仁味。至于这说明什么，莫尔先生自己掂量吧。"
                    out["visible_body_language"] = "指尖把玩黑桃纸牌，神色清冷笃定"
                    out["memory_text"] = "伊芙琳重申切牌时仅见索恩袖口玻璃屑且无苦杏仁异味"
            elif any(k in ul for k in (
                "时间差", "21:40", "不知情", "误判", "误会", "澄清", "画箱", "异状", "栽赃", "袖口",
                "timing", "misjudg", "misunderstand", "clear", "clara", "didn't know", "trunk", "paint", "frame", "tamper", "cuff", "cloakroom",
            )) and ("C_CLARA_2140_BITTER" in owned or has_trunk):
                if self.ws["evelyn_pressure_escalated"] and not has_trunk:
                    branch_key = "evelyn_pressured_block"
                    out["public_reply"] = "省省吧，莫尔先生。索恩刚拿画廊汇票提醒过我，眼下连我都满身嫌疑——你若连衣帽间里我画箱究竟出了什么事都没查清楚，休想让我替你们出头！"
                    out["visible_body_language"] = "冷笑合拢纸牌，眼神警惕如冰"
                    out["memory_text"] = "因索恩已完成后台二次施压伊芙琳拒不松口并暗示林登先查衣帽间画箱"
                else:
                    branch_key = "evelyn_d1_break"
                    self.ws["npc_defense_tier"]["evelyn"] = "L1"
                    out["public_reply"] = "……原来是我把她听见茶苦和事后知毒揉成一团、错怪了克拉拉！既然有人动过我衣帽间的画箱，那我也不必藏着了：21:55 切牌时索恩右袖口沾着弧形厚玻璃细屑，但身上毫无苦杏仁味！"
                    out["visible_body_language"] = "骤然折断手中黑桃纸牌，眸光锐利如刃"
                    out["memory_action"] = "updates" if misjudge_id else "new"
                    out["target_ids"] = [misjudge_id] if misjudge_id else []
                    out["memory_text"] = "伊芙琳厘清双时态时间差推翻对克拉拉的旧误判并作证索恩袖口仅沾弧形玻璃细屑且毫无杏仁味"
                    out["facets"] = ["双时态修正", "关键目击证词"]
                    out["grant_claims"] = ["C_EVELYN_CUFF_GLASS"]
            else:
                branch_key = "evelyn_d1_default"
                out["public_reply"] = "傍晚我确实为画廊押契和继父争执过几句，侧廊衣帽间画箱里也带了些修复画作的药剂——可晚饭后我一直在楼下牌桌！反倒是克拉拉打牌全程怪异沉默，谁知道她是不是早就隐瞒了什么？"
                out["visible_body_language"] = "冷傲地摩挲酒杯沿，眼尾微抬瞥向克拉拉"
                out["memory_text"] = "伊芙琳承认傍晚争吵与画箱药剂但仍深陷对克拉拉串供的双时态误判"

        elif actor == "oliver":
            if self.ws.get("day2_reckoning_done") and (
                tier == "L3"
                or any(k in ul for k in ("22:08", "22:15", "楼梯", "格蕾丝", "煤油灯", "热水", "马库斯", "上楼", "stairs", "grace", "lantern", "lamp", "22:15", "22:08", "marcus", "upstairs"))
            ):
                branch_key = "oliver_act3_stairs"
                self.ws["npc_defense_tier"]["oliver"] = "L3"
                out["public_reply"] = "老、老天爷！马库斯真是 22:08 下楼的？！我当时烧好滚水经过楼梯转角确实见他匆匆下来——22:10 给您送完水折返时，22:15 我亲眼见格蕾丝嬷嬷提着煤油灯独自悄声上了二楼书房方向，当时只当她巡夜啊！"
                out["visible_body_language"] = "脸色刷白，酒巾跌落在地，压低嗓音浑身发抖"
                out["memory_text"] = "奥利弗听闻马库斯离房时刻后惊醒供出楼梯转角先后目击马库斯下楼与格蕾丝提灯上二楼"
                out["grant_claims"] = ["C_OLIVER_2215_GRACE_STAIRS"]
            elif day >= 2 and track == "TRACK_B_CLEAN_NIGHT_ALLIANCE" and tier not in ("L2", "L3"):
                branch_key = "oliver_d2_trackB"
                out["public_reply"] = "公、公证人先生……我昨夜喝高了糊涂了！什么老橡木酒馆本票、什么马库斯先生，我压根没见过、全记不清了！您别再逼我这个厨子了！"
                out["visible_body_language"] = "眼神慌乱躲闪，死命搓着围裙下摆，仿佛怕被谁听见似的连连后退半步"
                out["memory_text"] = "奥利弗受凌晨马库斯威逼收买影响在林登面前强装失忆否认酒馆见闻"
            elif day >= 2 and track == "TRACK_A_BLACKPEN_BACKFIRE":
                branch_key = "oliver_d2_trackA"
                out["public_reply"] = "哎哟……凌晨三点一刻我在酒窖被人从背后敲晕，醒来时记着老橡木酒馆账目的那页纸全被撕了！迷糊间只看见那人穿着塞伦港绅士牛津皮鞋往后院温室走了！"
                out["visible_body_language"] = "捂着缠了纱布的后脑勺发抖，指向酒窖后门方向"
                out["memory_text"] = "奥利弗在 Track A 清晨苏醒后向林登描述凌晨袭击者穿牛津皮鞋往温室方向离去"
                out["grant_claims"] = ["C_OLIVER_TAVERN_BRIBE"]
            elif tier == "L0":
                branch_key = "oliver_d1_l0"
                self.ws["npc_defense_tier"]["oliver"] = "L1"
                out["public_reply"] = "21:30 索恩医生确实来厨房亲自端走了老爷的热晚茶，还顺手借走我灶台边敲核桃用的黄铜小锤！至于 22:10 我正给西偏厅的您送铜壶热水呢，您可以替我作证——再多的……我可不敢乱说话！"
                out["visible_body_language"] = "局促地搓手，下意识挡住围裙下摆的新鲜红酒渍"
                out["memory_text"] = "奥利弗供出索恩厨房端热茶借走黄铜小锤并提醒林登自己稍后曾送铜壶热水"
                out["grant_claims"] = ["C_OLIVER_HAMMER"]
            elif is_redacted or tier == "L2":
                if day >= 2 and any(k in ul for k in ("凌晨", "酒窖", "鞋印", "温室", "炭炉", "异动", "cellar", "dawn", "footprint", "stove", "conservatory")):
                    out["public_reply"] = "您问凌晨酒窖的动静？我整晚缩在厨房间里不敢出门，但隐约听见后门暗锁轻轻响了一声，冷风灌进来，像是有人穿着窄底绅士皮鞋往后院温室去了……您快去石阶和温室炭炉瞧瞧！"
                    out["visible_body_language"] = "压低嗓音指向酒窖后门石阶，眼神仍带着几分后怕"
                    out["public_reply_en"] = "You're asking about the cellar before dawn? I stayed locked in the pantry all night, yet I heard the rear latch click softly—narrow gentleman's footsteps heading out toward the conservatory. Check the stone steps and the stove!"
                    out["visible_body_language_en"] = "Lowering his voice and gesturing nervously toward the rear cellar steps"
                    out["memory_text"] = "奥利弗向林登补充凌晨听见酒窖后门轻响并指引核查石阶鞋印与温室炭炉"
                else:
                    branch_key = "oliver_d1_l2"
                    out["public_reply"] = "我全照实画押了：21:45 我透过酒窖回风井清清楚楚听见楼上书房重物倒地和碎杯脆响！另外上月我在老橡木酒馆隔屏风亲眼撞见马库斯收了北境矿业辛迪加二千金镑本票！"
                    out["visible_body_language"] = "长舒一口气，压低嗓音吐出老橡木酒馆内幕"
                    out["memory_text"] = "奥利弗确认酒窖回风井听证并揭发马库斯在老橡木酒馆收受辛迪加二千金镑本票"
                    out["grant_claims"] = ["C_OLIVER_2145_THUD", "C_OLIVER_TAVERN_BRIBE"]
            else:
                branch_key = "oliver_d1_offer"
                out["public_reply"] = "公证人老爷饶了我吧！我在灰石镇欠了牌债，今晚鬼迷心窍下酒窖干了点糊涂事，可我发誓当时透过风道真听见了楼上确切的动静！您是特许公证官，求您按规矩把我搬酒那几句私事从笔录里遮蔽封存起来，不叫巡回法庭瞧见，我立刻把听见的原话一字不差画押！"
                out["visible_body_language"] = "冷汗顺着鬓角滑下，双手紧张地绞着围裙，压低嗓音哀求"
                out["memory_text"] = "奥利弗暗示掌握酒窖听证确切钟点但哀求林登依法遮蔽其私事才肯落字"
                out["sin_text"] = "奥利弗口头谈判承认欠赌债并在酒窖私自搬走波尔多红酒抵债"
                out["ready_for_redaction_deal"] = True
                out["redaction_offer"] = {
                    "actor": "oliver",
                    "label": "奥利弗哀求遮蔽其酒窖私事，换取风道听证正式画押",
                    "label_en": "Oliver begs to seal his private cellar blunder in exchange for signing his shaft testimony",
                    "banned_probe": "搬走",
                    "kept_probe": "21:45",
                    "grant_claims": ["C_OLIVER_2145_THUD", "C_OLIVER_TAVERN_BRIBE"],
                }

        elif actor == "grace":
            if self.ws.get("act3_grace_exposed") or tier == "BROKEN":
                branch_key = "grace_act3_exposed"
                out["public_reply"] = "……沃德先生教出的门生，果然没对任何有罪的人手软——包括我。五年前亚瑟下令封井灭口托马斯、逼索恩毒杀海伦娜，马库斯倒签法务包；22:15 我不过举起十三号矿灯牌替死人讨回公道。总匙在此，请公证官落笔吧。"
                out["visible_body_language"] = "平静摘下腰间全宅黄铜总匙轻轻放在煤箱暗龛旁，神色如雪后冷铁"
                out["memory_text"] = "格蕾丝在终局铁证前平静放下全宅总匙坦白举起矿灯牌补刀清算五年前三元凶"
                out["grant_claims"] = ["C_GRACE_2215_EXECUTION"]
            elif self.ws.get("day2_reckoning_done"):
                if tier == "L3" or any(k in ul for k in ("22:08", "22:15", "微粒", "暗扣", "磕痕", "补刀", "奥利弗", "画箱", "氰化", "22:08", "22:15", "crystal", "catch", "nick", "oliver", "cyanide", "finish", "execution")):
                    branch_key = "grace_act3_stand"
                    out["public_reply"] = "一个满嘴谎话的塞伦港律师，为了脱罪什么疯话编不出来？莫尔先生，五年前黑松矿难的三笔血债眼看就要昭雪，你如今反倒要拿孤寡老管家的巡夜灯光和一枚旧灯牌来定罪？若真有闭合铁证，请当堂呈给巴顿副官。"
                    out["visible_body_language"] = "提灯的手纹丝不动，眸光沉静而冷峻，直视林登双眼"
                    out["memory_text"] = "格蕾丝面对第三幕质疑神色如铁冷驳马库斯疯言并要求林登拿出闭合铁证当堂裁决"
                else:
                    branch_key = "grace_act3_calm"
                    out["public_reply"] = "索恩与马库斯这对五年前的老共犯都已被巴顿副官看押，亚瑟也已伏诛——黑松矿井十三条冤魂和沃德先生的清名，总算等到了天亮。莫尔先生，大雪终究要停，您大可安心合上卷宗了。"
                    out["visible_body_language"] = "指尖轻轻拂过黑纱围裙，眼底掠过一丝极淡的尘埃落定"
                    out["memory_text"] = "格蕾丝在索恩与马库斯均被收押后语气平静劝说林登安心合卷结案"
            elif tier == "L0":
                if day >= 2 or any(k in ul for k in (
                    "沃德", "托马斯", "海伦娜", "乌头", "矿灯", "药瓶", "矿难",
                    "ward", "thomas", "helena", "aconite", "lamp", "tag", "vial", "mine", "black pine", "five years",
                )):
                    branch_key = "grace_d1_l0_open"
                    self.ws["npc_defense_tier"]["grace"] = "L1"
                    out["public_reply"] = "既敢追问五年前矿难与海伦娜夫人的旧账，我便给你递第一条线索：当年夫人暴毙夜，索恩逼我倒掉满碗无臭苦乌头药渣！今晚 21:49 我又亲眼见白大褂把空药瓶塞进二楼侧廊药房通风口！"
                    out["visible_body_language"] = "压低煤油灯，冷峻目光第一次显出一丝松动"
                    out["memory_text"] = "格蕾丝松口揭露五年前海伦娜无臭苦乌头药渣及昨夜白大褂藏空瓶入药房通风口"
                    out["grant_claims"] = ["C_GRACE_HELENA_ACONITE"]
                else:
                    branch_key = "grace_d1_l0_cold"
                    out["public_reply"] = "塞伦港来的公证老爷？五年前也是你们的大审计师在假尸检上大笔一挥害死了黑松十三条人命！没见着你真查矿难旧账之前，老身无话可说。"
                    out["visible_body_language"] = "紧攥黑围裙角，冷眼打量林登"
                    out["memory_text"] = "格蕾丝因五年前沃德旧案敌视陌生公证人暂不吐露铁证"
            elif tier == "L1":
                if "C_MINER_LAMP_13" in owned and (day >= 2 or any(k in ul for k in (
                    "矿灯", "托马斯", "22:15", "停钟", "沃德", "十三",
                    "lamp", "tag", "13", "thomas", "22:15", "clock", "ward", "mine",
                ))):
                    branch_key = "grace_d1_l1_open"
                    self.ws["npc_defense_tier"]["grace"] = "L2"
                    out["public_reply"] = "你敬重托马斯留下的那枚矿灯牌，算没辱没沃德先生的清名。22:15 我潜入书房取旧账时，亚瑟早已气绝茶冷、泛着苦杏仁味，碎钟竟已超前停在 22:30！当年倒签法务包正是马库斯经手！"
                    out["visible_body_language"] = "指节发白，将发黄的矿难旧账目录交给林登"
                    out["memory_text"] = "格蕾丝彻底信任林登并交出超前停钟目击与五年前索恩马库斯倒签共谋铁证"
                    out["grant_claims"] = ["C_GRACE_2215_AHEAD", "C_BACKDATED_AUTOPSY_CONSPIRACY"]
                else:
                    branch_key = "grace_d1_l1_hint"
                    out["public_reply"] = "二楼药房通风口里的东西你查过了吗？还有地下洗衣房煤箱旁供着的那件矿工遗物——去瞧可以，但切莫毛手毛脚亵渎了逝者。等你真正看懂了，再来找老身。"
                    out["visible_body_language"] = "目光冷冷扫向洗衣房旧煤箱暗龛方向"
                    out["memory_text"] = "格蕾丝引导林登恭敬查验洗衣房煤箱暗龛与药房通风口空瓶"
            else:
                if day == 1 and not self.ws.get("act1_victor_broken"):
                    branch_key = "grace_d1_l2"
                    out["public_reply"] = "矿难旧账与 22:15 书房所见我都已和盘托出。巴顿副官就守在二楼楼梯口，林登先生，趁暴雪还没吞掉所有痕迹，把你的卷宗理清，别叫做局的人再蒙混过关。"
                    out["visible_body_language"] = "提紧煤油灯，神色冷峻而坚定"
                    out["memory_text"] = "格蕾丝已交付矿难与22:15书房目击并提醒林登理清第一夜卷宗"
                else:
                    branch_key = "grace_d2_l2"
                    out["public_reply"] = "五年前索恩下井打吗啡倒签尸检、马库斯封装圣三一银行法务包，如今这对共犯竟在暴雪夜反目！巴顿副官守在门外，别让马库斯借任何程序空子溜掉！"
                    out["visible_body_language"] = "神色如铁，紧紧握着全宅总匙"
                    out["memory_text"] = "格蕾丝坚定站在林登一边催促彻查双共犯"

        if branch_key and branch_key in BUILTIN_REPLIES_EN:
            out["public_reply_en"], out["visible_body_language_en"] = BUILTIN_REPLIES_EN[branch_key]
        elif not out["public_reply_en"]:
            out["public_reply_en"] = out["public_reply"]
            out["visible_body_language_en"] = out["visible_body_language"]

        # Avoid Day-1 temporal freeze ("今晚"/"tonight") when spoken on Days 2-5 daytime
        if day >= 2:
            out["public_reply"] = out["public_reply"].replace("今晚", "案发当晚")
            out["public_reply_en"] = out["public_reply_en"].replace("tonight", "the night of the murder").replace("Tonight", "On the night of the murder")

        return out

    # -------------------- Public API Methods --------------------

    def _merged_forensic_zones(self, target: str) -> dict[str, Any]:
        cu = self.wt["forensics"][target]
        extra = AUX_FORENSICS_EXTRA.get(target, {})
        zones: dict[str, Any] = {}
        for zid, z in cu["zones"].items():
            methods = dict(z["methods"])
            for mid, mdata in (extra.get("extra_methods_in_zone") or {}).get(zid, {}).items():
                if mid not in methods:
                    methods[mid] = mdata
            zones[zid] = {"name": z["name"], "methods": methods}
        for zid, zdata in (extra.get("extra_zones") or {}).items():
            if zid not in zones:
                zones[zid] = zdata
        return zones

    def _actor_name(self, aid: str, lang: str = "zh") -> str:
        if norm_lang(lang) == "en":
            return ACTORS_META_EN.get(aid, {}).get("name", aid)
        return ACTORS_META.get(aid, {}).get("name", aid)

    def _claim_title(self, cid: str, lang: str = "zh") -> str:
        if norm_lang(lang) == "en":
            ce = CLEAN_CLAIM_DISPLAY_EN.get(cid)
            if ce:
                return ce["title"]
        c = CLEAN_CLAIM_DISPLAY.get(cid)
        if c:
            return c["title"]
        raw = self.wt["claims_catalog"].get(cid, {})
        return raw.get("source") or cid

    def _localize_actors_meta(self, lang: str) -> dict[str, dict[str, str]]:
        if norm_lang(lang) != "en":
            return ACTORS_META
        out: dict[str, dict[str, str]] = {}
        for aid, base in ACTORS_META.items():
            ov = ACTORS_META_EN.get(aid, {})
            out[aid] = {**base, **ov}
        return out

    def _localized_redaction_previews(self, lang: str) -> dict[str, Any]:
        previews = self.ws["redaction_previews"]
        if norm_lang(lang) != "en":
            return previews
        en_spans = {
            "marcus": "At 21:46 on the upstairs landing I heard study glass smashed head-on and the latch click shut. Between 22:00 and 22:10 I was in [REDACTED], while the bridge game downstairs was in full swing and the upstairs corridor stood empty.",
            "oliver": "Tonight in the underground wine cellar, while I was [REDACTED], I heard through the iron heating shaft a heavy collapse and a china cup shattering at 21:45.",
            "evelyn": "At 21:55, when we cut the deck for bridge, I saw curved slivers of thick glass on Thorne's right cuff and zero bitter-almond odor. I stayed quiet only because Thorne holds my [REDACTED].",
        }
        out: dict[str, Any] = {}
        for aid, prev in previews.items():
            pc = dict(prev)
            if aid in en_spans:
                pc["spans"] = [en_spans[aid]]
            out[aid] = pc
        return out

    def _localized_ending_detail(self, lang: str) -> dict[str, Any] | None:
        det = self.ws.get("ending_detail")
        if not det or norm_lang(lang) != "en":
            return det
        vkey = det.get("variant") or det.get("code")
        if vkey in ENDINGS_EN:
            title, summary = ENDINGS_EN[vkey]
            return {"code": det.get("code"), "variant": vkey, "title": title, "summary": summary}
        return det

    def get_state(self, lang: str = "zh") -> dict[str, Any]:
        lang = norm_lang(lang)
        is_en = lang == "en"
        with self.lock:
            cat = self.wt["claims_catalog"]
            acq_meta = self.ws.get("claim_acquired_meta") or {}
            claims = []
            owned_set = set(self.ws["notebook_claims"])
            for idx, cid in enumerate(self.ws["notebook_claims"]):
                clean = CLEAN_CLAIM_DISPLAY.get(cid)
                clean_en = CLEAN_CLAIM_DISPLAY_EN.get(cid)
                raw = cat.get(cid, {})
                am = acq_meta.get(cid) or {}
                zh_kind = clean["kind"] if clean else "卷宗"
                kind_key = CLAIM_KIND_KEY.get(zh_kind, "record")
                if is_en and clean_en:
                    ctext = clean_en["text"]
                    ctw = clean_en["time_window"]
                    if cid == "C_BAROGRAPH_TAMPER" and "C_CLOCK_SMASH" not in owned_set:
                        ctext = CLEAN_CLAIM_DISPLAY_EN["C_BAROGRAPH_TAMPER_PRE_CLOCK"]["text"]
                    elif cid == "C_MARCUS_ASH_A_PRIME" and self.ws.get("negatives_burnt_at"):
                        bhhmm = str(self.ws["negatives_burnt_at"])[11:16]
                        if bhhmm and bhhmm != "03:15":
                            ctw = f"~{bhhmm}"
                    acq_lbl = format_acquired_label_en(am.get("label") or ("第一夜 23:10" if cid == "C_VICTOR_2230" else "第一夜"))
                    claims.append({
                        "claim_id": cid,
                        "title": clean_en["title"],
                        "kind": clean_en["kind"],
                        "kind_key": kind_key,
                        "time_window": ctw,
                        "source": clean_en["source"],
                        "text": ctext,
                        "acquired_label": acq_lbl,
                        "acquired_seq": am.get("seq", idx),
                        "occurred_rank": CLAIM_OCCURRED_SORT.get(cid, 550),
                    })
                else:
                    ctext = clean["text"] if clean else raw.get("text", cid)
                    ctw = clean["time_window"] if clean else raw.get("time_window", "—")
                    if cid == "C_BAROGRAPH_TAMPER" and "C_CLOCK_SMASH" not in owned_set:
                        ctext = "平安夜停在 00:15 的铜盒自记气压计齿轮留有细铜丝强行逆拨亮痕，显系有人曾蓄意篡改精密计时器械。"
                    elif cid == "C_MARCUS_ASH_A_PRIME" and self.ws.get("negatives_burnt_at"):
                        bhhmm = str(self.ws["negatives_burnt_at"])[11:16]
                        if bhhmm and bhhmm != "03:15":
                            ctw = f"约 {bhhmm}"
                    claims.append({
                        "claim_id": cid,
                        "title": clean["title"] if clean else (raw.get("source") or cid),
                        "kind": zh_kind,
                        "kind_key": kind_key,
                        "time_window": ctw,
                        "source": clean["source"] if clean else raw.get("source", "记录"),
                        "text": ctext,
                        "acquired_label": am.get("label") or ("第一夜 23:10" if cid == "C_VICTOR_2230" else "第一夜"),
                        "acquired_seq": am.get("seq", idx),
                        "occurred_rank": CLAIM_OCCURRED_SORT.get(cid, 550),
                    })
            forensics_live = {}
            cur_day_f = int(self.ws.get("day", 1))
            act3_open_f = bool(self.ws.get("day2_reckoning_done") and cur_day_f >= 3)
            for tid, f in self.wt["forensics"].items():
                flag_k = f.get("supports_a_prime_flag")
                is_ap = bool(flag_k and str(self.ws.get(flag_k, "")).startswith("A_PRIME"))
                state_key = "AP" if is_ap else "A"
                f_en = FORENSICS_EN.get(tid, {})
                zones_out = {}
                merged_zones = self._merged_forensic_zones(tid)
                for zid, z in merged_zones.items():
                    methods_map = z["methods"]
                    curated = CURATED_METHOD_ORDER.get((tid, zid), [])
                    ordered_mids = [m for m in curated if m in methods_map] + [m for m in methods_map if m not in curated]
                    methods_out = {}
                    zone_solved = False
                    for mid in ordered_mids:
                        m = methods_map[mid]
                        if m.get("requires_act2") and not act3_open_f:
                            continue
                        mkey = f"{tid}:{mid}:{state_key}"
                        if is_en and mid in (f_en.get("methods") or {}):
                            ml = f_en["methods"][mid].get("label")
                            lbl = ml.get(state_key) if isinstance(ml, dict) else (ml or m["label"])
                        else:
                            ov = CLEAN_METHOD_LABELS.get((tid, mid))
                            if isinstance(ov, dict):
                                lbl = ov.get(state_key) or m["label"]
                            elif isinstance(ov, str):
                                lbl = ov
                            else:
                                lbl = m["label"]
                        active_cid = m.get("claim_id_a_prime") if (is_ap and m.get("claim_id_a_prime")) else m.get("claim_id")
                        if active_cid and active_cid in owned_set:
                            zone_solved = True
                        methods_out[mid] = {
                            "label": lbl,
                            "cost": m["cost"],
                            "done": mkey in self.ws["inspected_methods"],
                        }
                    zname = (f_en.get("zones") or {}).get(zid, z["name"]) if is_en else z["name"]
                    if tid == "cu_camera_negatives" and zid == "film_canister":
                        if is_ap:
                            zname = "Conservatory Cast-Iron Stove Ashes" if is_en else "温室铸铁炭炉余烬灰堆"
                        else:
                            zname = "Metal Film Canister in Iron Safe" if is_en else "铁柜底层金属圆筒暗盒"
                    zones_out[zid] = {"name": zname, "solved": zone_solved, "methods": methods_out}
                forensics_live[tid] = {
                    "title": f_en.get("title", f["title"].split("（")[0].strip()) if is_en else f["title"].split("（")[0].strip(),
                    "room": f["room"],
                    "mode": "A_PRIME" if is_ap else "A_INTACT",
                    "locked_until_day2": bool(tid in ("cu_vent_vial", "cu_cellar_night_scene") and cur_day_f < 2),
                    "zones": zones_out,
                }
            snap_root = self.run_dir / "snapshots"
            snaps = self.snapshot_store.list_snapshots()
            snap_meta: dict[str, str] = {}
            for sn in snaps:
                sf = snap_root / sn / "world_state.json"
                if sf.exists():
                    try:
                        sw = json.loads(sf.read_text(encoding="utf-8"))
                        if is_en:
                            snap_meta[sn] = format_snapshot_meta_en(sw)
                        else:
                            d_num = int(sw.get("day", 1))
                            d_lbl = DAY_LABEL_ZH.get(d_num, f"第{d_num}日")
                            t_hhmm = str(sw.get("clock_iso", ""))[11:16] or "23:15"
                            tr_pct = round(float(sw.get("jury_trust", 0.64)) * 100)
                            c_cnt = len(sw.get("notebook_claims") or [])
                            snap_meta[sn] = f"{d_lbl} {t_hhmm} · 公信 {tr_pct}% · {c_cnt} 证"
                    except Exception:
                        snap_meta[sn] = sn
            raw_toasts = list(self.pending_toasts)
            self.pending_toasts.clear()
            toasts = [
                {
                    "at": t["at"],
                    "title": t.get("title_en", t["title"]) if is_en else t["title"],
                    "text": t.get("text_en", t["text"]) if is_en else t["text"],
                    "kind": t.get("kind", "fog"),
                }
                for t in raw_toasts
            ]
            actor_moods = {}
            for aid in ACTORS_META:
                m_zh = actor_diegetic_mood(self.ws, aid)
                actor_moods[aid] = ACTOR_MOOD_EN.get(m_zh, m_zh) if is_en else m_zh
            clean_rooms = {}
            for rk, rv in self.wt["rooms"].items():
                rc = dict(rv)
                if is_en and rk in ROOMS_EN:
                    rc["name"] = ROOMS_EN[rk]["name"]
                    rc["description"] = ROOMS_EN[rk]["description"]
                    if rk == "study" and "C_TEA_DRY_RIM_KCN" not in self.ws["notebook_claims"]:
                        rc["atmosphere"] = ROOMS_EN[rk]["atmosphere_pre_tea"]
                    else:
                        rc["atmosphere"] = ROOMS_EN[rk]["atmosphere"]
                else:
                    atm = str(rc.get("atmosphere") or "")
                    atm = atm.replace("，绝无雨水。", "。").replace("，绝无雨水", "").replace("绝无雨水。", "").replace("绝无雨水", "")
                    if rk == "study" and "C_TEA_DRY_RIM_KCN" not in self.ws["notebook_claims"]:
                        atm = "暴风雪呼啸拍打窗棂，门外传来巴顿副官沉稳的皮靴踱步声，绿罩台灯在书桌上投下一片冷光。"
                    rc["atmosphere"] = atm
                clean_rooms[rk] = rc

            fog_out = [
                {"at": e.get("at", ""), "text": (e.get("text_en") or e.get("text", "")) if is_en else e.get("text", "")}
                for e in self.ws["observed_fog_log"][:18]
            ]
            epi_out = {}
            for aid, ev in (self.ws.get("night_epiphanies") or {}).items():
                ec = dict(ev)
                if is_en:
                    ec["text"] = ev.get("text_en") or NIGHT_EPIPHANIES_EN.get(aid) or ev.get("text", "")
                epi_out[aid] = ec
            chat_out: dict[str, list[dict[str, Any]]] = {}
            for aid, hist in (self.ws.get("chat_history") or {}).items():
                items_out = []
                for h in hist:
                    hc = dict(h)
                    if is_en:
                        if h.get("player_en"):
                            hc["player"] = h["player_en"]
                        if h.get("reply_en"):
                            hc["reply"] = h["reply_en"]
                        if h.get("body_en"):
                            hc["body"] = h["body_en"]
                        if h.get("granted_claims"):
                            hc["granted_titles"] = [self._claim_title(c, "en") for c in h["granted_claims"]]
                    items_out.append(hc)
                chat_out[aid] = items_out

            tb_zh = trust_band(self.ws["jury_trust"])
            cur_day = int(self.ws.get("day", 1))
            max_days = int(self.ws.get("max_days", MAX_DAYS))
            return {
                "ok": True,
                "lang": lang,
                "encoder_id": self.encoder_id,
                "llm_config": self.llm_config,
                "day": cur_day,
                "max_days": max_days,
                "days_remaining": 0 if self.ws.get("deadline_expired") else max(0, max_days - cur_day + 1),
                "day_date": DAY_DATE_EN.get(cur_day, "Jan 14") if is_en else DAY_DATE_ZH.get(cur_day, "一月十四日"),
                "phase": self.ws["phase"],
                "night1_track": self.ws["night1_track"],
                "clock_iso": self.ws["clock_iso"],
                "slots_left": self.ws["slots_left"],
                "jury_trust": self.ws["jury_trust"],
                "trust_band": TRUST_BAND_EN.get(tb_zh, tb_zh) if is_en else tb_zh,
                "redaction_debts": self.ws["redaction_debts"],
                "redacted_actors": self.ws["redacted_actors"],
                "redaction_offers_unlocked": self.ws.get("redaction_offers_unlocked", []),
                "redaction_drafts": REDACTION_DRAFTS_EN if is_en else REDACTION_DRAFTS,
                "redaction_previews": self._localized_redaction_previews(lang),
                "fraud_unseal_eligible_claims": self.wt["rules"]["fraud_unseal_eligible_claims"],
                "marcus_fraud_unsealed": self.ws["marcus_fraud_unsealed"],
                "backfire_ending": self.ws["backfire_ending"],
                "deadline_expired": bool(self.ws.get("deadline_expired", False)),
                "thorns_roar_fired": bool(self.ws.get("thorns_roar_fired", False)),
                "victor_fallguy_active": bool(self.ws.get("victor_fallguy_active", False)),
                "victor_fallguy_broken": bool(self.ws.get("victor_fallguy_broken", False)),
                "surface_case_closed": bool(self.ws.get("surface_case_closed", False)),
                "act1_victor_broken": self.ws["act1_victor_broken"],
                "act2_marcus_broken": bool(self.ws.get("act2_marcus_broken", self.ws.get("day2_reckoning_done", False))),
                "day2_reckoning_done": self.ws["day2_reckoning_done"],
                "act3_grace_exposed": bool(self.ws.get("act3_grace_exposed", False)),
                "final_verdict_pending": bool(self.ws.get("final_verdict_pending", False)),
                "final_verdict_choice": self.ws.get("final_verdict_choice"),
                "case_concluded": bool(self.ws.get("case_concluded") or self.ws.get("backfire_ending") or self.ws.get("deadline_expired")),
                "dispensary_unlocked": cur_day >= 2,
                "act3_unlocked": bool(self.ws.get("day2_reckoning_done") and cur_day >= 3),
                "ending_code": self.ws["ending_code"],
                "ending_detail": self._localized_ending_detail(lang),
                "unlocked_rooms": list(self.ws.get("unlocked_rooms") or ["study", "parlor", "wine_cellar", "conservatory_archive"]),
                "two_way_entropy_log": list(self.ws.get("two_way_entropy_log") or [])[-8:],
                "world_evidence_states": {
                    "cloakroom_trunk_state": self.ws["cloakroom_trunk_state"],
                    "cloakroom_trunk_cause": self.ws.get("cloakroom_trunk_cause"),
                    "negatives_state": self.ws["negatives_state"],
                    "negatives_burnt_cause": self.ws.get("negatives_burnt_cause"),
                    "evelyn_pressure_escalated": self.ws["evelyn_pressure_escalated"],
                },
                "npc_defense_tier": self.ws["npc_defense_tier"],
                "actor_moods": actor_moods,
                "player_room": self.ws["player_room"],
                "rooms": clean_rooms,
                "forensics": forensics_live,
                "actor_locations": self.ws["actor_locations"],
                "actors_meta": self._localize_actors_meta(lang),
                "notebook_claims": claims,
                "observed_fog_log": fog_out,
                "night_epiphanies": epi_out,
                "chat_history": chat_out,
                "player_notes": self.ws.get("player_notes", ""),
                "snapshots": snaps,
                "snapshot_meta": snap_meta,
                "toasts": toasts,
            }

    def poll_toasts(self, lang: str = "zh") -> dict[str, Any]:
        is_en = norm_lang(lang) == "en"
        with self.lock:
            raw_toasts = list(self.pending_toasts)
            self.pending_toasts.clear()
            toasts = [
                {
                    "at": t["at"],
                    "title": t.get("title_en", t["title"]) if is_en else t["title"],
                    "text": t.get("text_en", t["text"]) if is_en else t["text"],
                    "kind": t.get("kind", "fog"),
                }
                for t in raw_toasts
            ]
            fog_out = [
                {"at": e.get("at", ""), "text": (e.get("text_en") or e.get("text", "")) if is_en else e.get("text", "")}
                for e in self.ws["observed_fog_log"][:12]
            ]
            return {
                "ok": True,
                "toasts": toasts,
                "actor_locations": self.ws["actor_locations"],
                "observed_fog_log": fog_out,
                "world_evidence_states": {
                    "cloakroom_trunk_state": self.ws["cloakroom_trunk_state"],
                    "cloakroom_trunk_cause": self.ws.get("cloakroom_trunk_cause"),
                    "negatives_state": self.ws["negatives_state"],
                    "negatives_burnt_cause": self.ws.get("negatives_burnt_cause"),
                    "evelyn_pressure_escalated": self.ws["evelyn_pressure_escalated"],
                },
            }

    def move_player(self, room: str, lang: str = "zh") -> dict[str, Any]:
        is_en = norm_lang(lang) == "en"
        with self.lock:
            if room not in self.wt["rooms"]:
                return {"ok": False, "error": f"unknown room {room}"}
            unlocked = self.ws.get("unlocked_rooms") or ["study", "parlor", "wine_cellar", "conservatory_archive"]
            if room not in unlocked:
                msg = (
                    "The blizzard has buried the courtyard passage to the Conservatory & Archive waist-deep tonight. Deputy Barton and the staff will clear the snowdrift at dawn on Day 2."
                    if is_en
                    else "暴风雪已将通往后院玻璃温室与档案偏厅的走廊深埋齐腰，今夜无法通行；明晨（第二日）风雪初歇后巴顿副官将带人铲通雪径。"
                )
                return {"ok": False, "code": "ROOM_SNOW_LOCKED", "error": msg}
            prev_room = self.ws.get("player_room")
            self.ws["player_room"] = room
            if prev_room != room:
                self.arbiter.wake_on_context_change(
                    reason=f"player_move:{prev_room}_to_{room}",
                    pool=self.pool,
                    ws=self.ws,
                    wt=self.wt,
                    callbacks=self._arbiter_callbacks(),
                    llm_config=self.llm_config,
                )
                self.arbiter.run_unseen_room_simulation(
                    pool=self.pool,
                    ws=self.ws,
                    wt=self.wt,
                    callbacks=self._arbiter_callbacks(),
                )
            self._save_ws()
            return self.get_state(lang=lang)

    def stakeout(self, watched_room: str | None = None, lang: str = "zh") -> dict[str, Any]:
        lang = norm_lang(lang)
        is_en = lang == "en"
        with self.lock:
            if self.ws.get("backfire_ending"):
                return {"ok": False, "error": "Investigative authority suspended." if is_en else "调查权已被暂停。"}
            target_room = watched_room or self.ws.get("player_room", "parlor")
            if target_room not in self.wt["rooms"]:
                return {"ok": False, "error": f"unknown room {target_room}"}
            self._advance_clock(5)
            res = self.arbiter.execute_stakeout(
                watched_room=target_room,
                pool=self.pool,
                ws=self.ws,
                wt=self.wt,
                callbacks=self._arbiter_callbacks(),
                llm_config=self.llm_config,
            )
            self._save_ws()
            return {
                **res,
                "message": res["message_en"] if is_en else res["message_zh"],
                "state": self.get_state(lang=lang),
            }

    def relay_claim(self, actor: str, claim_id: str, lang: str = "zh") -> dict[str, Any]:
        lang = norm_lang(lang)
        is_en = lang == "en"
        with self.lock:
            if actor not in ACTORS_META:
                return {"ok": False, "error": f"unknown actor {actor}"}
            if claim_id not in set(self.ws.get("notebook_claims") or []):
                return {"ok": False, "error": "Record not yet in your folio." if is_en else "该记录尚未收录入公证手账。"}
            if self.ws.get("backfire_ending"):
                return {"ok": False, "error": "Investigative authority suspended." if is_en else "调查权已被暂停。"}
            self._advance_clock(2)
            title_zh = self._claim_title(claim_id, "zh")
            title_en = self._claim_title(claim_id, "en")
            clean = CLEAN_CLAIM_DISPLAY.get(claim_id) or {}
            text_zh = clean.get("text") or (self.wt["claims_catalog"].get(claim_id) or {}).get("text") or title_zh
            res = self.arbiter.execute_epistemic_relay(
                target_actor=actor,
                claim_id=claim_id,
                claim_title_zh=title_zh,
                claim_text_zh=text_zh,
                claim_title_en=title_en,
                pool=self.pool,
                ws=self.ws,
                wt=self.wt,
                callbacks=self._arbiter_callbacks(),
                llm_config=self.llm_config,
            )
            ts = self.ws["clock_iso"]
            self.ws["chat_history"].setdefault(actor, []).append({
                "at": ts,
                "player": f"【认知传话】向对方转述「{title_zh}」",
                "player_en": f"[Epistemic Relay] Shared \"{title_en}\"",
                "reply": res["reaction_zh"],
                "reply_en": res["reaction_en"],
                "body": "神色微动，暗中权衡你转述的外部情报",
                "body_en": "They quietly weigh the outside testimony you just relayed",
                "action": "new",
                "created_ids": [res["written_sb_id"]] if res.get("written_sb_id") else [],
                "granted_claims": [],
                "granted_titles": [],
                "mode": "epistemic_relay",
            })
            self._save_ws()
            return {
                **res,
                "message": res["reaction_en"] if is_en else res["reaction_zh"],
                "state": self.get_state(lang=lang),
            }

    def inspect(self, target: str, zone: str, method: str, lang: str = "zh") -> dict[str, Any]:
        t0 = time.perf_counter()
        lang = norm_lang(lang)
        is_en = lang == "en"
        with self.lock:
            if self.ws.get("backfire_ending") or self.ws.get("deadline_expired") or self.ws.get("case_concluded"):
                err = (
                    "This investigation has already concluded. Roll back to a saved snapshot or start a new investigation."
                    if is_en
                    else "本次调查已经结束，请翻开手账回滚档案或重新开局。"
                )
                return {"ok": False, "error": err}
            cu = self.wt["forensics"].get(target)
            if not cu:
                return {"ok": False, "error": f"unknown target {target}"}
            cur_day = int(self.ws.get("day", 1))
            unlocked = self.ws.get("unlocked_rooms") or ["study", "parlor", "wine_cellar", "conservatory_archive"]
            if cu["room"] not in unlocked:
                err = (
                    "The courtyard passage to the Conservatory & Archive is snow-locked until Day 2 dawn."
                    if is_en
                    else "通往后院温室与档案偏厅的雪径今夜被暴雪封堵，须待第二日清晨铲通后方可进入勘验。"
                )
                return {"ok": False, "code": "ROOM_SNOW_LOCKED", "error": err}
            if target == "cu_vent_vial" and cur_day < 2:
                err = (
                    "Deputy Barton sealed the side-corridor dispensary passage for the first night to prevent anyone tampering with medical stores; it unseals at Day 2 dawn."
                    if is_en
                    else "第一夜巴顿副官已贴封条暂控侧廊药房杂物道以防有人夜取药剂，须待第二日清晨解封后方可拆验通风百叶。"
                )
                return {"ok": False, "code": "DISPENSARY_SEALED_DAY1", "error": err}
            if target == "cu_cellar_night_scene" and cur_day < 2:
                err = (
                    "No dawn snow footprints exist on the cellar steps during the first night."
                    if is_en
                    else "第一夜尚无次晨雪痕，待入夜风雪初歇后方可查验酒窖后门石阶。"
                )
                return {"ok": False, "code": "NIGHT_PRINTS_NOT_YET", "error": err}
            merged_zones = self._merged_forensic_zones(target)
            if zone not in merged_zones or method not in merged_zones[zone]["methods"]:
                return {"ok": False, "error": f"unknown zone/method {zone}/{method}"}
            m = merged_zones[zone]["methods"][method]
            if m.get("requires_act2") and not (self.ws.get("day2_reckoning_done") and cur_day >= 3):
                err = (
                    "This deep forensic re-examination unlocks in Act 3 (Day 3+ after Marcus is detained and the 22:08 gap surfaces)."
                    if is_en
                    else "该项深度复检需待第三幕开启（收押马库斯并进入第 3 日揭示 22:08 时间空窗后）方可查验。"
                )
                return {"ok": False, "code": "ACT3_LOCKED_UNTIL_DAY3", "error": err}
            flag_k = cu.get("supports_a_prime_flag")
            is_ap = bool(flag_k and str(self.ws.get(flag_k, "")).startswith("A_PRIME"))
            state_key = "AP" if is_ap else "A"
            mkey_preview = f"{target}:{method}:{state_key}"
            is_first_preview = mkey_preview not in self.ws["inspected_methods"]
            max_days = int(self.ws.get("max_days", MAX_DAYS))
            if is_first_preview and int(m.get("cost") or 0) > 0 and int(self.ws.get("slots_left", 0)) <= 0 and cur_day < max_days:
                err = (
                    f"Day {cur_day} inspection slots are exhausted (0 left). You may still re-inspect checked details, question suspects, petition Deputy Barton, or click 'End Day {cur_day}' in the top bar to advance to Day {cur_day + 1} with fresh slots."
                    if is_en
                    else f"第 {cur_day} 日的新勘验时段已用尽（余 0 时段）。你仍可继续交谈、复勘已查细节、翻阅手账呈请裁决，或点击顶部「结束第{cur_day}日」推进至次日清晨以恢复时段。"
                )
                return {"ok": False, "code": "DAY_SLOTS_EXHAUSTED", "error": err}
            self.ws["player_room"] = cu["room"]
            cid = m.get("claim_id_a_prime") if (is_ap and m.get("claim_id_a_prime")) else m.get("claim_id")

            # Chinese title & observation
            raw_obs = m.get("observation_a_prime") if (is_ap and m.get("observation_a_prime")) else m["observation"]
            if target == "cu_teacup" and method == "back_of_hand_waft":
                raw_obs = "【勘验入卷】桌面茶渍触手已彻底冰凉——壁炉生着火的书房里，若是 22:30 才打翻，绝不可能凉透。更耐人寻味的是，已侧翻淌空且风干的杯壁内缘高处竟沾着一撮尚未溶解的白色细粉，隔半尺扇风轻嗅，草药味底下透出一股刺鼻的苦杏仁冷香。"
            elif target == "cu_bridge" and method == "transcribe_without_touching":
                raw_obs = "【勘验入卷】炭笔记分纸工整记录着每墩胜负：索恩、伊芙琳、克拉拉三人自 21:55 开局切牌，直至 23:05 散局，全程在一楼壁炉大厅。"
            elif target == "cu_barograph" and method == "lens_gear_scratch_check" and "C_CLOCK_SMASH" not in self.ws["notebook_claims"]:
                raw_obs = "【勘验入卷】停在平安夜 00:15 的铜盒自记气压计齿轮留有细铜丝强行逆拨亮痕，显然曾被人刻意拨停并篡改过走纸时刻！"
            elif target == "cu_camera_negatives" and method == "red_paper_side_check" and is_ap:
                burnt_iso = str(self.ws.get("negatives_burnt_at") or "")
                burnt_hhmm = burnt_iso[11:16] if len(burnt_iso) >= 16 else "03:15"
                when_zh = "凌晨 03:15 " if burnt_hhmm == "03:15" else f"不久前（约 {burnt_hhmm}）"
                raw_obs = f"【焚毁铁证】铁柜暗角已空，但温室铸铁炭炉尚有余温！你用火钳拨开炉灰，赫然夹出未烧化的银盐胶片齿孔残片、一滴新凝的书房暗红火漆，以及半截刻着律所编号「M.V.-19」的焦黑黄铜暗盒盖——有人{when_zh}刚在此销赃毁证！"
            elif target == "cu_camera_negatives" and method == "open_canister_in_daylight" and is_ap:
                raw_obs = "【灾难失误】冷水泼下瞬间冲散了脆化的银盐胶片残片与未凝牢的暗红火漆屑，公信大跌（-14%）。"
            obs_title_zh, clean_obs_zh = clean_observation_text(raw_obs)
            if m.get("title"):
                obs_title_zh = "动作草率 · 险些烫伤或毁坏炭灰残片（公信 -5%）" if (target == "cu_camera_negatives" and method == "m_canister_shake" and is_ap) else m["title"]
            elif cid:
                obs_title_zh = f"物证入卷 · {self._claim_title(cid, 'zh')}"
            elif m.get("reckless"):
                obs_title_zh = "勘验失当 · 引发警觉"

            # English title & observation
            f_en = (FORENSICS_EN.get(target) or {}).get("methods", {}).get(method, {})
            en_title_raw = f_en.get("title")
            obs_title_en = en_title_raw.get(state_key) if isinstance(en_title_raw, dict) else (en_title_raw or obs_title_zh)
            en_obs_raw = f_en.get("observation")
            if target == "cu_barograph" and method == "lens_gear_scratch_check" and "C_CLOCK_SMASH" not in self.ws["notebook_claims"] and f_en.get("observation_pre_clock"):
                clean_obs_en = f_en["observation_pre_clock"]
            else:
                clean_obs_en = en_obs_raw.get(state_key) if isinstance(en_obs_raw, dict) else (en_obs_raw or clean_obs_zh)

            mkey = f"{target}:{method}:{state_key}"
            first_time = mkey not in self.ws["inspected_methods"]
            is_ambient_free = bool(
                zone.startswith("z_")
                and not cid
                and not m.get("reckless")
                and float(m.get("trust_delta") or 0.0) >= 0.0
            )
            effective_cost = 0 if (not first_time or is_ambient_free) else int(m.get("cost") or 0)
            if first_time:
                self.ws["inspected_methods"].append(mkey)
                if effective_cost > 0:
                    self.ws["slots_left"] = max(0, self.ws["slots_left"] - effective_cost)
                if m.get("trust_delta"):
                    self._apply_trust(float(m["trust_delta"]))
            added = self._grant_claims([cid] if cid else [])
            ts = self._advance_clock(5 if first_time else 1)
            clean_cu_title_zh = cu["title"].split("（")[0].strip()
            clean_cu_title_en = (FORENSICS_EN.get(target) or {}).get("title", clean_cu_title_zh)
            self._log_fog(ts, f"勘验「{clean_cu_title_zh}」：{clean_obs_zh}", f"Inspected {clean_cu_title_en}: {clean_obs_en}")
            ticks = self._check_world_ticks() if (first_time and effective_cost > 0) else []
            self._save_ws()
            ms = round((time.perf_counter() - t0) * 1000.0, 1)
            return {
                "ok": True,
                "latency_ms": ms,
                "first_time": first_time,
                "slot_cost_applied": effective_cost,
                "ambient_free_glance": bool(first_time and is_ambient_free),
                "evidence_state_mode": "A_PRIME" if is_ap else "A_INTACT",
                "title": obs_title_en if is_en else obs_title_zh,
                "observation": clean_obs_en if is_en else clean_obs_zh,
                "new_claim_unlocked": added[0] if added else None,
                "new_claim_title": self._claim_title(added[0], lang) if added else None,
                "reckless": bool(m.get("reckless")),
                "trust_delta": float(m.get("trust_delta") or 0.0),
                "world_tick_events": ticks,
                "state": self.get_state(lang=lang),
            }

    def _enforce_expression_guard(
        self,
        *,
        actor: str,
        reply_zh: str,
        reply_en: str,
        interaction_id: str,
        is_en: bool,
    ) -> tuple[str, str, dict[str, Any]]:
        """Run Mind-Runtime DeterministicExpressionGuardChain and enforce safe 1920s fallback on REJECT/REWRITE."""
        target_text = reply_en if is_en else reply_zh
        expr_guard = self.mr.guard_expression(
            actor=actor,
            text=target_text,
            day=int(self.ws.get("day", 1)),
            interaction_id=interaction_id,
        )
        disp = str(expr_guard.get("disposition", "accept")).lower()
        if disp in ("reject", "rewrite"):
            expr_guard["enforced_fallback"] = True
            expr_guard["original_rejected_text"] = target_text
            safe_zh, safe_en = EXPRESSION_GUARD_FALLBACKS.get(
                actor,
                (
                    "（神色微敛，压回方才失言）莫尔先生，暴雪封山寒气逼人，还是按公证卷宗里的实证说话吧。",
                    "(Composing themselves after a slip of the tongue) Mr. Moore, this blizzard peak leaves no room for careless talk—let us keep strictly to the notarized facts.",
                ),
            )
            self.ws.setdefault("gm_causal_log", []).append({
                "at": self.ws["clock_iso"],
                "type": "expression_guard_enforced",
                "actor": actor,
                "disposition": disp,
                "violations": list(expr_guard.get("violations") or []),
            })
            return safe_zh, safe_en, expr_guard
        expr_guard["enforced_fallback"] = False
        return reply_zh, reply_en, expr_guard

    def talk(self, actor: str, utterance: str, spend_slot: bool = False, lang: str = "zh") -> dict[str, Any]:
        t0 = time.perf_counter()
        lang = norm_lang(lang)
        is_en = lang == "en"
        with self.lock:
            if actor not in ACTORS_META:
                return {"ok": False, "error": f"unknown actor {actor}"}
            if self.ws.get("backfire_ending") or self.ws.get("deadline_expired") or self.ws.get("case_concluded"):
                err = (
                    "This investigation has already concluded. Roll back to a saved snapshot or reset."
                    if is_en
                    else "本次调查已结束，请回滚读档或重新开局！"
                )
                return {"ok": False, "error": err}
            recall_pkt = self._recall_internal(actor, utterance or "书房 案发 座钟")
            llm_enabled = bool(self.llm_config.get("enabled"))
            llm_out = self._call_local_llm(actor, recall_pkt, utterance, lang=lang)
            mode_used = "local_llm" if llm_out else "mrmem_cognitive_builtin"
            effective_llm_config = (
                {**self.llm_config, "enabled": False}
                if (llm_enabled and llm_out is None)
                else self.llm_config
            )
            res = llm_out or self._builtin_cognitive_reply(actor, recall_pkt, utterance)

            raw_g_claims = res.get("grant_claims") or []
            if isinstance(raw_g_claims, str):
                raw_g_claims = [x.strip() for x in raw_g_claims.split(",") if x.strip()]
            if mode_used == "local_llm":
                wl = ACTOR_CLAIM_WHITELIST.get(actor, set())
                g_claims = [c for c in raw_g_claims if c in wl]
            else:
                g_claims = list(raw_g_claims)
            facets = res.get("facets") or ["现场对话"]
            if isinstance(facets, str):
                facets = [x.strip() for x in facets.split(",") if x.strip()]

            reply_zh_raw = res.get("public_reply", "")
            body_zh = res.get("visible_body_language", "")
            reply_en_raw = res.get("public_reply_en") or reply_zh_raw
            body_en = res.get("visible_body_language_en") or body_zh

            commit_res = self._commit_internal(
                actor=actor,
                speaker="player_lyndon",
                utterance=utterance,
                reply=reply_zh_raw,
                memory_action=res.get("memory_action", "new"),
                memory_text=res.get("memory_text") or f"林登与{ACTORS_META[actor]['name']}交谈",
                facets=facets,
                target_ids=res.get("target_ids") or [],
                sin_text=res.get("sin_text") or "",
                grant_claims=g_claims,
                spend_slot=spend_slot,
            )

            if res.get("ready_for_redaction_deal") and actor not in self.ws.get("redaction_offers_unlocked", []):
                self.ws.setdefault("redaction_offers_unlocked", []).append(actor)

            # ---- Mind-Runtime (MR) Cognitive Step + LLM proposed_action + ActionArbiter ----
            fresh_recall = self._recall_internal(actor, utterance or "书房 案发 座钟")
            mr_sig = self.mr.classify_talk_signal(
                actor=actor,
                utterance=utterance,
                active_blocks=fresh_recall["active_blocks_in_own_shard"],
                owned_claims=set(self.ws["notebook_claims"]),
                ws=self.ws,
            )
            mr_step = self.mr.step_actor(
                actor=actor,
                event_kind=mr_sig.event_kind,
                signal=mr_sig,
                active_blocks=fresh_recall["active_blocks_in_own_shard"],
                elapsed_minutes=0.0,  # Already stepped by _commit_internal -> _advance_clock(2)
                utterance=utterance,
                llm_config=effective_llm_config,
            )
            ext_admission = None
            if mode_used == "local_llm" and isinstance(res, dict):
                ext_admission = self.mr.admit_external_proposed_action(
                    actor=actor,
                    proposed_action=res.get("proposed_action"),
                    legacy_private_intent=res.get("private_intent"),
                    source="local_llm",
                )
            arbiter_outcomes = self.arbiter.adjudicate_all_candidates(
                actor=actor,
                pool=self.pool,
                ws=self.ws,
                wt=self.wt,
                callbacks=self._arbiter_callbacks(),
                llm_config=effective_llm_config,
            )

            reply_zh, reply_en, expr_guard = self._enforce_expression_guard(
                actor=actor,
                reply_zh=reply_zh_raw,
                reply_en=reply_en_raw,
                interaction_id=mr_step["interaction_id"],
                is_en=is_en,
            )

            self.ws["chat_history"].setdefault(actor, []).append({
                "at": self.ws["clock_iso"],
                "player": utterance,
                "reply": reply_zh,
                "reply_en": reply_en,
                "body": body_zh,
                "body_en": body_en,
                "action": res.get("memory_action", "new"),
                "created_ids": commit_res["created_block_ids"],
                "granted_claims": commit_res["granted_claims"],
                "granted_titles": [self._claim_title(c, "zh") for c in commit_res["granted_claims"]],
                "mode": mode_used,
            })
            self._save_ws()

            # Enqueue epoch-fenced non-blocking async background intrigue if triggered
            if res.get("async_bg_job"):
                job_payload = dict(res["async_bg_job"])
                job_payload["epoch"] = self.state_epoch
                self.bg_queue.put(job_payload)

            offer_out = res.get("redaction_offer")
            if is_en and isinstance(offer_out, dict) and offer_out.get("label_en"):
                offer_out = {**offer_out, "label": offer_out["label_en"]}

            ms = round((time.perf_counter() - t0) * 1000.0, 1)
            return {
                "ok": True,
                "latency_ms": ms,
                "mode_used": mode_used,
                "actor": actor,
                "public_reply": reply_en if is_en else reply_zh,
                "visible_body_language": body_en if is_en else body_zh,
                "ready_for_redaction_deal": bool(res.get("ready_for_redaction_deal")),
                "redaction_offer": offer_out,
                "commit_info": commit_res,
                "proposed_action_admission": ext_admission,
                "mr_step": mr_step,
                "arbiter_outcomes": arbiter_outcomes,
                "expression_guard": expr_guard,
                "state": self.get_state(lang=lang),
            }

    def get_actor_subagent_context(self, actor: str, query: str = "", lang: str = "zh") -> dict[str, Any]:
        """Strictly isolated per-actor context for external LLM Suspect subagents (0 cross-shard leakage)."""
        lang = norm_lang(lang)
        with self.lock:
            if actor not in ACTORS_META:
                return {"ok": False, "error": f"unknown actor {actor}"}
            recall_pkt = self._recall_internal(actor, query or "案发 书房 座钟 遗嘱 矿难")
            prompt_file = PROMPTS_DIR / f"npc_{actor}_prompt.md"
            sys_prompt = prompt_file.read_text(encoding="utf-8") if prompt_file.exists() else ""
            active_sb_ids = [b["global_id"] for b in recall_pkt["active_blocks_in_own_shard"]]
            shard_corpus = " ".join(str(b.get("text") or "") for b in recall_pkt["active_blocks_in_own_shard"])
            owned_now = set(self.ws.get("notebook_claims") or [])
            visible_ev_ids: list[str] = []
            if (
                any(k in shard_corpus for k in ("画箱", "氰化钾", "瓶签", "衣帽间", "洗银版"))
                and self.ws.get("cloakroom_trunk_state") == "A_INTACT"
                and "C_EVELYN_TRUNK_STOLEN" not in owned_now
            ):
                visible_ev_ids.append("cloakroom_trunk")
            if (
                any(k in shard_corpus for k in ("底片", "暗盒", "胶卷", "M.V.-19", "档案偏厅"))
                and self.ws.get("negatives_state") == "A_INTACT"
                and "C_MARCUS_NEGATIVE_A" not in owned_now
            ):
                visible_ev_ids.append("camera_negatives")
            inst = self.mr.actors[actor]
            return {
                "ok": True,
                "actor": actor,
                "name": self._actor_name(actor, lang),
                "system_prompt": sys_prompt,
                "scene_ambient": recall_pkt["scene_ambient"],
                "defense_tier": self.ws["npc_defense_tier"].get(actor, "L0"),
                "is_redacted": actor in (self.ws.get("redacted_actors") or []),
                "mr_affect_guidance": self.mr.build_prompt_affect_guidance(actor, lang=lang),
                "active_sb_ids": active_sb_ids,
                "active_blocks_in_own_shard": recall_pkt["active_blocks_in_own_shard"],
                "recalled_summaries": recall_pkt["recalled_summaries"],
                "recalled_true_spans": recall_pkt["recalled_true_spans"],
                "sealed_or_archived_block_count": recall_pkt["sealed_or_archived_block_count"],
                "recent_pattern_hits": inst.last_patterns[-4:],
                "allowed_proposed_actions": {
                    "verbs": [
                        "TAMPER_EVIDENCE",
                        "WHISPER_NPC",
                        "COORDINATE_ALIBI",
                        "OFFER_COOPERATION",
                        "TIP_OFF_PLAYER",
                        "MOVE_ROOM",
                        "HOLD_STEADY",
                    ],
                    "target_evidence_ids": visible_ev_ids,
                    "unlocked_rooms": list(self.ws.get("unlocked_rooms") or ["study", "parlor", "wine_cellar"]),
                    "authorized_grant_claims": sorted(ACTOR_CLAIM_WHITELIST.get(actor, set())),
                },
            }

    def submit_actor_turn(
        self,
        actor: str,
        player_utterance: str,
        actor_response: dict[str, Any],
        spend_slot: bool = False,
        lang: str = "zh",
    ) -> dict[str, Any]:
        """Accept an external isolated Suspect subagent's structured JSON turn and run full MR + ActionArbiter + ExpressionGuard."""
        t0 = time.perf_counter()
        lang = norm_lang(lang)
        is_en = lang == "en"
        with self.lock:
            if actor not in ACTORS_META:
                return {"ok": False, "error": f"unknown actor {actor}"}
            if self.ws.get("backfire_ending") or self.ws.get("deadline_expired"):
                return {"ok": False, "error": "Investigation already concluded."}
            if not isinstance(actor_response, dict):
                return {"ok": False, "error": "actor_response must be a JSON object"}

            raw_g = actor_response.get("grant_claims") or []
            if isinstance(raw_g, str):
                raw_g = [x.strip() for x in raw_g.split(",") if x.strip()]
            wl = ACTOR_CLAIM_WHITELIST.get(actor, set())
            allowed_claims = [c for c in raw_g if c in wl]
            rejected_claims = [c for c in raw_g if c not in wl]

            facets = actor_response.get("facets") or ["现场对话", "子代理回合"]
            if isinstance(facets, str):
                facets = [x.strip() for x in facets.split(",") if x.strip()]

            reply_zh_raw = str(actor_response.get("public_reply") or "……")
            body_zh = str(actor_response.get("visible_body_language") or "")
            reply_en_raw = str(actor_response.get("public_reply_en") or reply_zh_raw)
            body_en = str(actor_response.get("visible_body_language_en") or body_zh)

            mem_action = str(actor_response.get("memory_action") or "new").strip().lower()
            if mem_action not in ("new", "updates", "contradicts"):
                mem_action = "new"

            commit_res = self._commit_internal(
                actor=actor,
                speaker="player_lyndon",
                utterance=player_utterance,
                reply=reply_zh_raw,
                memory_action=mem_action,
                memory_text=str(actor_response.get("memory_text") or f"林登与{ACTORS_META[actor]['name']}交谈（子代理回合）"),
                facets=facets,
                target_ids=[str(x) for x in (actor_response.get("target_ids") or []) if str(x).strip()],
                sin_text=str(actor_response.get("sin_text") or ""),
                grant_claims=allowed_claims,
                spend_slot=spend_slot,
            )

            if actor_response.get("ready_for_redaction_deal") and actor not in self.ws.get("redaction_offers_unlocked", []):
                self.ws.setdefault("redaction_offers_unlocked", []).append(actor)

            fresh_recall = self._recall_internal(actor, player_utterance or "书房 案发 座钟")
            mr_sig = self.mr.classify_talk_signal(
                actor=actor,
                utterance=player_utterance,
                active_blocks=fresh_recall["active_blocks_in_own_shard"],
                owned_claims=set(self.ws["notebook_claims"]),
                ws=self.ws,
            )
            mr_step = self.mr.step_actor(
                actor=actor,
                event_kind=mr_sig.event_kind,
                signal=mr_sig,
                active_blocks=fresh_recall["active_blocks_in_own_shard"],
                elapsed_minutes=0.0,
                utterance=player_utterance,
                llm_config=self.llm_config,
                emit_builtin_intents=False,  # External LLM subagent holds sole behavioral agency (no dual-track override!)
            )

            ext_admission = self.mr.admit_external_proposed_action(
                actor=actor,
                proposed_action=actor_response.get("proposed_action"),
                legacy_private_intent=actor_response.get("private_intent"),
                source="external_subagent",
            )
            arbiter_outcomes = self.arbiter.adjudicate_all_candidates(
                actor=actor,
                pool=self.pool,
                ws=self.ws,
                wt=self.wt,
                callbacks=self._arbiter_callbacks(),
                llm_config=self.llm_config,
            )

            reply_zh, reply_en, expr_guard = self._enforce_expression_guard(
                actor=actor,
                reply_zh=reply_zh_raw,
                reply_en=reply_en_raw,
                interaction_id=mr_step["interaction_id"],
                is_en=is_en,
            )

            self.ws["chat_history"].setdefault(actor, []).append({
                "at": self.ws["clock_iso"],
                "player": player_utterance,
                "reply": reply_zh,
                "reply_en": reply_en,
                "body": body_zh,
                "body_en": body_en,
                "action": mem_action,
                "created_ids": commit_res["created_block_ids"],
                "granted_claims": commit_res["granted_claims"],
                "granted_titles": [self._claim_title(c, "zh") for c in commit_res["granted_claims"]],
                "mode": "external_subagent",
            })
            self._save_ws()

            ms = round((time.perf_counter() - t0) * 1000.0, 1)
            return {
                "ok": True,
                "latency_ms": ms,
                "mode_used": "external_subagent",
                "actor": actor,
                "public_reply": reply_en if is_en else reply_zh,
                "visible_body_language": body_en if is_en else body_zh,
                "commit_info": commit_res,
                "rejected_grant_claims": rejected_claims,
                "proposed_action_admission": ext_admission,
                "mr_step": mr_step,
                "arbiter_outcomes": arbiter_outcomes,
                "expression_guard": expr_guard,
                "state": self.get_state(lang=lang),
            }

    def press_claim(self, actor: str, claim_a: str, claim_b: str, lang: str = "zh") -> dict[str, Any]:
        lang = norm_lang(lang)
        is_en = lang == "en"
        with self.lock:
            owned = set(self.ws["notebook_claims"])
            if claim_a not in owned or claim_b not in owned:
                return {"ok": False, "verdict": "REJECT_UNOWNED", "error": "Selected records are not yet in your folio." if is_en else "所选命题尚未收录入公证笔记本。"}
            if actor == "victor" and not (self.ws.get("act1_victor_broken") and self.ws.get("victor_fallguy_active") and not self.ws.get("victor_fallguy_broken")):
                msg = (
                    "Thorne's eyes flash cold as he cuts you off: 'Mr. Moore, I have no patience for stray insinuations in private. If you believe you hold an airtight case, assemble a full dossier and summon Deputy Barton.'"
                    if is_en
                    else "索恩目光一寒，冷声打断：「莫尔先生，私下拿一两条零碎推论来对我发难恕难奉陪。您若真觉得证据确凿，不如整理成完整卷宗，请巴顿副官当众裁决！」"
                )
                return {"ok": True, "verdict": "DIRECT_VICTOR_DEFLECT", "message": msg, "state": self.get_state(lang=lang)}
            cur_tier = self.ws["npc_defense_tier"].get(actor)
            if (
                (actor == "evelyn" and cur_tier == "L1" and not self.ws.get("day2_reckoning_done"))
                or (actor == "oliver" and cur_tier == "L2" and not self.ws.get("day2_reckoning_done"))
                or (actor == "grace" and cur_tier == "L2" and not self.ws.get("day2_reckoning_done"))
            ):
                msg = (
                    f"{self._actor_name(actor, 'en')} has no remaining unchallenged defense right now."
                    if is_en
                    else f"{ACTORS_META[actor]['name']} 眼下已没有待攻破的辩辞。"
                )
                return {"ok": True, "verdict": "NO_ACTIVE_DEFENSE_LAYER", "message": msg, "state": self.get_state(lang=lang)}
            tier_cfg = (self.wt["defense_layers"].get(actor) or {}).get(cur_tier)
            if not tier_cfg:
                msg = (
                    f"{self._actor_name(actor, 'en')} has no remaining unchallenged defense right now."
                    if is_en
                    else f"{ACTORS_META[actor]['name']} 眼下已没有待攻破的辩辞。"
                )
                return {"ok": True, "verdict": "NO_ACTIVE_DEFENSE_LAYER", "message": msg, "state": self.get_state(lang=lang)}

            extra_req = tier_cfg.get("requires_extra_if_pressured") or []
            if actor == "evelyn" and self.ws.get("evelyn_pressure_escalated") and extra_req and not (set(extra_req) & owned):
                msg = (
                    "After Thorne's quiet warning by the hearth, Evelyn trusts nobody—first inspect her paint trunk and the hearth ash in the ground-floor cloakroom to prove someone framed her."
                    if is_en
                    else "伊芙琳被索恩在壁炉旁低声敲打过，如今对谁都满心戒备——须先去一楼衣帽间查验画箱与壁炉灰口，证明有人暗中栽赃她，她才肯反戈相助。"
                )
                return {"ok": True, "verdict": "REJECT_PRESS_NEED_TRUNK_PROOF", "message": msg, "state": self.get_state(lang=lang)}

            submitted = {claim_a, claim_b}
            if not any(set(vp) == submitted for vp in tier_cfg["valid_pairs"]):
                self._apply_trust(-0.05)
                self._save_ws()
                msg = (
                    f"Those two records do not directly pierce {self._actor_name(actor, 'en')}'s current claim; they hold steady (-5% Trust)."
                    if is_en
                    else f"这两条记录尚不足以直击 {ACTORS_META[actor]['name']} 当下的托词，对方冷眼稳住阵脚（公信 -5%）。"
                )
                return {"ok": True, "verdict": "REJECT_PAIR", "message": msg, "state": self.get_state(lang=lang)}

            next_tier = tier_cfg["next_tier"]
            self.ws["npc_defense_tier"][actor] = next_tier
            unlocks = list(tier_cfg.get("unlocks_claims") or [])
            if actor == "oliver" and self.ws.get("night1_track") == "TRACK_B_CLEAN_NIGHT_ALLIANCE" and tier_cfg.get("track_b_extra_claim"):
                unlocks.append(tier_cfg["track_b_extra_claim"])
            added = self._grant_claims(unlocks)
            self._apply_trust(0.03)

            # Register real MR-Mem contradicts edge!
            uid = f"{TENANT_PREFIX}::{actor}"
            ts = self._advance_clock(3)
            with self.pool.lease(uid) as svc:
                target_sb = next((b.global_id for b in reversed(svc.runtime.store.blocks) if b.lifecycle == "active"), None)
            if target_sb:
                self.ws["turn_seq"] += 1
                self.pool.add({
                    "user_id": uid,
                    "session_id": f"press_{actor}_{cur_tier}_t{self.ws['turn_seq']:03d}",
                    "compile_profile": "companion",
                    "occurred_at_hint": ts[:10],
                    "messages": [{"role": "user", "speaker": "player_lyndon", "timestamp": ts, "content": f"林登红笔指证矛盾对（{claim_a} ⚡ {claim_b}），击穿 {actor} 的 {cur_tier} 防线！"}],
                    "inline_proposal": {"v": 1, "items": [{
                        "action": "contradicts", "anchors": ["msg:0"], "contradicts": [target_sb],
                        "text": f"公证人以红笔命题矛盾对击穿{ACTORS_META[actor]['name']}当前防线推进至{next_tier}",
                        "facets": ["红笔指证", "防线击穿"], "standing": True, "occurred_at_hint": ts[:10],
                    }]},
                })

            # If Evelyn L0 breaks via press-claim, also execute real bitemporal updates on her misjudgment block!
            if actor == "evelyn" and cur_tier == "L0":
                rec_ev = self._recall_internal("evelyn", "双时态误判 克拉拉")
                mids = [b["global_id"] for b in rec_ev["active_blocks_in_own_shard"] if "双时态误判" in b["facets"]]
                if mids:
                    self._commit_internal(
                        actor="evelyn", speaker="player_lyndon",
                        utterance="克拉拉事发未知剧毒且有人撬你画箱栽赃！",
                        reply="是我把事发听闻茶苦与事后知毒揉成一团错怪了克拉拉！21:55 索恩右袖口仅沾弧形玻璃细屑且毫无杏仁味！",
                        memory_action="updates", target_ids=[mids[0]],
                        memory_text="伊芙琳厘清双时态时间差推翻对克拉拉旧误判并作证索恩右袖口仅沾玻璃屑无杏仁味",
                        facets=["双时态修正", "关键目击证词"],
                    )
            elif actor == "victor" and cur_tier == "L0":
                self.ws["victor_fallguy_broken"] = True
                rec_v = self._recall_internal("victor", "顶罪误判 伊芙琳 氰化钾")
                fg_ids = [b["global_id"] for b in rec_v["active_blocks_in_own_shard"] if "顶罪误判" in b["facets"]]
                if fg_ids:
                    self._commit_internal(
                        actor="victor", speaker="player_lyndon",
                        utterance="伊芙琳 21:55 至 23:05 全程在一楼牌桌且画箱遭窃，你替错人顶罪了！",
                        reply="……什么？！伊芙琳全程没离牌桌？！我只下了无臭苦乌头，十点后另有真凶进过书房！",
                        memory_action="updates", target_ids=[fg_ids[0]],
                        memory_text="索恩得知伊芙琳全程在桥牌桌且画箱遭窃后推翻顶罪误判惊骇翻供坚称自己仅用无臭乌头必另有真凶补刀",
                        facets=["顶罪翻供", "乌头无臭宣言"],
                    )

            dramatic_reply = (
                tier_cfg["next_posture"]
                .replace("（action=updates）", "")
                .replace("L0 被化学物理铁证击穿！绝不认罪，立刻退守 L1 毒辣甩锅伊芙琳：", "对方脸色骤变，旋即冷笑改口反咬：")
                .replace("L1 甩锅被桥牌记分纸当场击碎！陷入 L2 绝境：Track A 下死咬公证黑笔保密特权；Track B 下死咬无物证证明自己进过书房。", "嫁祸谎言被桥牌记分纸当众击碎！马库斯面色发白，却仍死咬公证程序与无直接目击。")
                .replace("Track B 下同时招认凌晨遭马库斯威逼封口！", "并颤声招认凌晨遭马库斯以赌债和金镑威逼收买！")
            )
            dramatic_reply_en = PRESS_DRAMATIC_EN.get((actor, cur_tier), dramatic_reply)
            title_a_zh, title_b_zh = self._claim_title(claim_a, "zh"), self._claim_title(claim_b, "zh")
            title_a_en, title_b_en = self._claim_title(claim_a, "en"), self._claim_title(claim_b, "en")
            self.ws["chat_history"].setdefault(actor, []).append({
                "at": ts,
                "player": f"【朱砂红笔指证】以「{title_a_zh}」对照「{title_b_zh}」",
                "player_en": f"[Red-Pen Confrontation] \"{title_a_en}\" vs. \"{title_b_en}\"",
                "reply": dramatic_reply,
                "reply_en": dramatic_reply_en,
                "body": "神色骤变，先前的辩辞已彻底站不住脚",
                "body_en": "Their composure fractures as their prior defense collapses",
                "action": "contradicts",
                "created_ids": [],
                "granted_claims": added,
                "granted_titles": [self._claim_title(c, "zh") for c in added],
                "mode": "claim_pair_judge",
            })

            # Step Mind-Runtime live when Red-Pen breaks a defense tier!
            press_recall = self._recall_internal(actor, f"{title_a_zh} {title_b_zh}")
            press_refs = tuple(b["global_id"] for b in press_recall["active_blocks_in_own_shard"][-2:])
            is_ally_turn = (actor in ("evelyn", "clara")) or (actor == "grace" and cur_tier in ("L0", "L1")) or (actor == "victor" and cur_tier == "L0")
            mr_ev_kind = "fallguy_reappraisal" if (actor == "victor" and cur_tier == "L0") else (
                "act3_execution_exposure" if (actor == "grace" and cur_tier == "L2") else "red_pen_tier_broken"
            )
            press_sig = ClassifiedSignal(
                event_kind=mr_ev_kind,
                meanings=("contradiction_pierced", "ally_breakthrough" if is_ally_turn else "defense_shattered"),
                valence="positive" if is_ally_turn else "negative",
                relationship_relevance="trust_breakthrough" if is_ally_turn else "direct_exposure",
                salience=0.90,
                confidence=0.92,
                ambiguity_score=0.05,
                evidence_refs=press_refs,
                impulses=(
                    (("agent.player_trust", 0.24), ("agent.agitation", -0.06), ("agent.defensive_resolve", -0.18))
                    if is_ally_turn
                    else (("agent.alarm", 0.36), ("agent.agitation", 0.28), ("agent.guilt_pressure", 0.20), ("agent.defensive_resolve", -0.12))
                ),
            )
            press_mr_step = self.mr.step_actor(
                actor=actor,
                event_kind=mr_ev_kind,
                signal=press_sig,
                active_blocks=press_recall["active_blocks_in_own_shard"],
                elapsed_minutes=0.0,
                utterance=f"{title_a_zh} vs {title_b_zh}",
                llm_config=self.llm_config,
            )
            press_arbiter = self.arbiter.adjudicate_all_candidates(
                actor=actor,
                pool=self.pool,
                ws=self.ws,
                wt=self.wt,
                callbacks=self._arbiter_callbacks(),
                llm_config=self.llm_config,
            )

            self._log_fog(
                ts,
                f"红笔指证击穿 {ACTORS_META[actor]['name']} 的辩辞：{dramatic_reply}",
                f"Red-Pen confrontation broke {self._actor_name(actor, 'en')}'s defense: {dramatic_reply_en}",
            )
            self._save_ws()
            return {
                "ok": True,
                "verdict": "TIER_BROKEN",
                "actor": actor,
                "from_tier": cur_tier,
                "to_tier": next_tier,
                "unlocked_claims": added,
                "unlocked_titles": [self._claim_title(c, lang) for c in added],
                "message": dramatic_reply_en if is_en else dramatic_reply,
                "mr_step": press_mr_step,
                "arbiter_outcomes": press_arbiter,
                "state": self.get_state(lang=lang),
            }

    def redact_deal(self, actor: str, spend_slot: bool = True, lang: str = "zh") -> dict[str, Any]:
        lang = norm_lang(lang)
        is_en = lang == "en"
        with self.lock:
            configs = {
                "marcus": {"banned": "私押胶卷", "kept": "21:46", "claims": ["C_MARCUS_2146_SHATTER"]},
                "oliver": {"banned": "搬走", "kept": "21:45", "claims": ["C_OLIVER_2145_THUD", "C_OLIVER_TAVERN_BRIBE"]},
                "evelyn": {"banned": "虚假壁画承兑汇票", "kept": "弧形厚玻璃细屑", "claims": ["C_EVELYN_CUFF_GLASS"]},
            }
            if actor not in configs:
                err = (
                    f"{self._actor_name(actor, 'en')} has no private crime to conceal and refuses the Black Pen!"
                    if is_en
                    else f"{ACTORS_META[actor]['name']} 清白无私罪，当场回绝了你的封口黑笔！"
                )
                return {"ok": False, "error": err}
            cfg = configs[actor]
            uid = f"{TENANT_PREFIX}::{actor}"
            with self.pool.lease(uid) as svc:
                existing_ts = [b.timestamp for b in svc.runtime.store.blocks if b.timestamp]
                pre_seal_ts = max(existing_ts) if existing_ts else "2026-01-10T23:12:00Z"
                target_sbs = [b.global_id for b in svc.runtime.store.blocks if b.lifecycle == "active" and "私罪把柄" in (b.facets or [])]
            if not target_sbs:
                return {"ok": False, "error": "No active private-leverage blocks remain in this shard." if is_en else "该分片内已无可涂黑的活跃私罪块。"}

            ts = self._advance_clock(2)
            if ts <= pre_seal_ts:
                ts = pre_seal_ts[:17] + "59Z"
                self.ws["clock_iso"] = ts
            self.ws["turn_seq"] += 1
            self.pool.add({
                "user_id": uid,
                "session_id": f"redact_d{self.ws['day']}_t{self.ws['turn_seq']:03d}_{actor}",
                "compile_profile": "companion",
                "occurred_at_hint": ts[:10],
                "messages": [{"role": "user", "speaker": actor, "timestamp": ts, "content": "林登·莫尔公证人与我签下特许保密封口契约，局部涂黑私事，保留案发关键证词。"}],
                "inline_proposal": {"v": 1, "items": [{
                    "action": "forgets", "anchors": ["msg:0"],
                    "text": f"{actor}签下封口契约：[REDACTED]（局部涂黑私事并保留关键证词）",
                    "forgets": target_sbs, "facets": ["封口契约"], "occurred_at_hint": ts[:10],
                }]},
            })
            banned_hits = self.pool.session_search({"user_id": uid, "query": cfg["banned"], "match_mode": "literal"})["total_hits"]
            kept_hits = self.pool.session_search({"user_id": uid, "query": cfg["kept"], "match_mode": "literal"})["total_hits"]
            sr = self.pool.search({"user_id": uid, "query": f"{cfg['kept']} 22:00 走廊空无一人", "include_spans": True})
            previews = [str(s.get("text") or s.get("full_text")) for s in (sr.get("spans") or []) if "[REDACTED]" in str(s.get("text") or s.get("full_text"))]
            previews.sort(key=lambda t: (0 if ("走廊空无一人" in t or "通风井" in t or "切牌" in t) else 1))

            self.ws["redaction_debts"] += 1
            if actor not in self.ws["redacted_actors"]:
                self.ws["redacted_actors"].append(actor)
            self.ws["redaction_pre_seal_ts"][actor] = pre_seal_ts
            self.ws["redaction_previews"][actor] = {
                "sealed_sb_ids": target_sbs,
                "banned_probe": cfg["banned"],
                "banned_hits": banned_hits,
                "kept_probe": cfg["kept"],
                "kept_hits": kept_hits,
                "spans": previews,
            }
            added = self._grant_claims(cfg["claims"])
            if spend_slot:
                self.ws["slots_left"] = max(0, self.ws["slots_left"] - 1)
                self._check_world_ticks()
            self.arbiter.sweep_invalidated_and_expired(pool=self.pool, ws=self.ws)
            self._log_fog(
                ts,
                f"黄铜火漆印落定：已为 {ACTORS_META[actor]['name']} 局部涂黑私事，完整保留关键证词入卷（手账记 1 枚封口黑印）。",
                f"Brass wax seal set: privately redacted {self._actor_name(actor, 'en')}'s personal clause while logging key testimony intact (1 Black Seal recorded).",
            )
            self._save_ws()
            return {
                "ok": True,
                "actor": actor,
                "sealed_sb_ids": target_sbs,
                "banned_hits": banned_hits,
                "kept_hits": kept_hits,
                "redacted_spans_preview": previews,
                "granted_claims": added,
                "granted_titles": [self._claim_title(c, lang) for c in added],
                "state": self.get_state(lang=lang),
            }

    def unseal_fraud(self, actor: str, evidence_claims: list[str], lang: str = "zh") -> dict[str, Any]:
        lang = norm_lang(lang)
        is_en = lang == "en"
        with self.lock:
            if actor not in self.ws["redacted_actors"]:
                err = (
                    f"{self._actor_name(actor, 'en')} has no redaction seal on file."
                    if is_en
                    else f"{ACTORS_META.get(actor, {}).get('name', actor)} 并未签过封口契约，无需申请剥权。"
                )
                return {"ok": False, "error": err}
            owned = set(self.ws["notebook_claims"])
            eligible = set(self.wt["rules"]["fraud_unseal_eligible_claims"])
            valid_hits = sorted((set(evidence_claims) & owned) & eligible)
            if len(valid_hits) < 2:
                self._apply_trust(-0.05)
                self._save_ws()
                msg = (
                    "Deputy Barton denies revocation: present at least two independent proofs (e.g., charred stove lid, 03:15 wet footprints, Thorne's aconite outburst, pried paint trunk) to establish notary fraud (-5% Trust)."
                    if is_en
                    else "巴顿副官驳回剥权申请：须至少呈交两项独立铁证（如炭炉铜盖残片、凌晨湿雪脚印、索恩乌头宣言、画箱失窃等），方能裁定其欺诈公证（公信 -5%）。"
                )
                return {"ok": True, "verdict": "REJECT_FRAUD_UNSEAL", "message": msg, "state": self.get_state(lang=lang)}
            pre_seal_ts = self.ws["redaction_pre_seal_ts"].get(actor, "2026-01-10T23:12:00Z")
            uid = f"{TENANT_PREFIX}::{actor}"
            sr = self.pool.search({"user_id": uid, "query": "22:00 22:10 走廊空无一人 21:46", "as_of": pre_seal_ts, "include_spans": True})
            shells = []
            irreversible = True
            for sp in sr.get("spans") or []:
                txt = str(sp.get("full_text") or sp.get("text") or "")
                if "22:00" in txt or "[REDACTED]" in txt:
                    shells.append(txt)
                if "私押胶卷" in txt:
                    irreversible = False

            self.ws["marcus_fraud_unsealed"] = True
            added = self._grant_claims(["C_UNSEALED_MARCUS_2200_2210"])
            self._apply_trust(0.05)
            shell_txt = shells[0] if shells else "22:00 至 22:10 我在[REDACTED]，当时牌局正酣、走廊空无一人。"
            pretty_shell = shell_txt.replace("[REDACTED]", "████████")
            pretty_shell_en = "Between 22:00 and 22:10 I was in ████████, while the bridge game was in full swing and the hallway stood empty."
            ts = self._advance_clock(2)
            self._log_fog(
                ts,
                f"巴顿副官当堂副署剥权令！封存卷宗的残句清晰拼出「{pretty_shell}」，马库斯的公证保密豁免即时失效！",
                f"Deputy Barton countersigns the revocation order! The unredacted shell reads \"{pretty_shell_en}\"—Marcus's notary privilege is revoked immediately!",
            )
            self._save_ws()
            msg_zh = f"巴顿副官审阅两项铁证后当场副署剥权令！公证黑墨虽不可逆涂死了原文，但句首句尾赫然露出「{pretty_shell}」——时间与空窗彻底合围，马库斯的保密豁免即刻失效！"
            msg_en = f"Reviewing your two independent proofs, Deputy Barton countersigns the revocation order! Though the black censor ink remains irreversible, the surviving shell frames \"{pretty_shell_en}\"—closing the 22:00–22:10 gap and stripping Marcus's notary privilege!"
            return {
                "ok": True,
                "verdict": "FRAUD_BULLET_HOLE_PIERCED",
                "mrmem_forgets_irreversible_under_as_of": irreversible,
                "bullet_hole_spans": shells,
                "fraud_proof_claims": valid_hits,
                "unlocked_claims": added,
                "message": msg_en if is_en else msg_zh,
                "state": self.get_state(lang=lang),
            }

    def adjudicate_stage(self, stage: str, pairs: list[list[str]], accused: str = "", lang: str = "zh") -> dict[str, Any]:
        lang = norm_lang(lang)
        is_en = lang == "en"
        with self.lock:
            if self.ws.get("backfire_ending") or self.ws.get("deadline_expired") or self.ws.get("case_concluded"):
                return {"ok": False, "error": "This investigation has already concluded." if is_en else "本次调查已经结束。"}
            if stage not in ("act1", "act2", "act3"):
                return {"ok": False, "error": f"unknown stage {stage}"}
            cur_day = int(self.ws.get("day", 1))
            if stage == "act2" and (not self.ws.get("act1_victor_broken") or cur_day < 2):
                err = (
                    "First detain Dr. Thorne and let the night pass so the conservatory and dispensary unseal before presenting the Act 2 dossier."
                    if is_en
                    else "请先在第一幕请巴顿副官看押索恩，并推进至次日清晨（温室与侧廊药房解封后），再呈交第二幕卷宗。"
                )
                return {"ok": False, "code": "ACT2_LOCKED_UNTIL_DAY2", "error": err}
            if stage == "act3" and (not self.ws.get("day2_reckoning_done") or cur_day < 3):
                err = (
                    "First detain Marcus in Act 2 and reach Day 3 so the 22:08 timeline gap and deep forensic re-examination open before presenting the Act 3 reckoning."
                    if is_en
                    else "请先在第二幕收押马库斯，并推进至第 3 日（揭示 22:08 尚活证词与矿灯牌/画箱深度复检开放后），再呈交第三幕终局卷宗。"
                )
                return {"ok": False, "code": "ACT3_LOCKED_UNTIL_DAY3", "error": err}
            owned = set(self.ws["notebook_claims"])
            submitted_sets = [set(p) for p in pairs if len(p) == 2]
            all_c = {c for s in submitted_sets for c in s}
            if not submitted_sets or not all_c.issubset(owned):
                err = (
                    "Pair at least one contradiction with the Vermilion Red Pen before summoning Deputy Barton."
                    if is_en
                    else "请先在朱砂红笔页选好至少一组相互矛盾的记录，再呈请巴顿副官介入。"
                )
                return {"ok": False, "error": err}

            expected_accused = {"act1": "victor", "act2": "marcus", "act3": "grace"}[stage]
            accused_clean = (accused or expected_accused).strip().lower()
            if accused_clean != expected_accused:
                accused_name = self._actor_name(accused_clean, lang)
                self._apply_trust(-0.06)
                self._save_ws()
                msg = (
                    f"Deputy Barton closes the folio grimly: 'These records alone cannot indict {accused_name} at this stage. Cut off in a blizzard, I will detain no guest without an airtight chain of proof.' (-6% Trust)"
                    if is_en
                    else f"巴顿副官合上卷宗，神色肃然：「单凭眼下这些记录，尚不足以指控{accused_name}。暴雪封山之际，没有无懈可击的闭合铁证，我绝不能轻易扣押任何一名宾客。」（公信 -6%）"
                )
                return {"ok": True, "verdict": "REJECT_WRONG_ACCUSED", "message": msg, "state": self.get_state(lang=lang)}

            # Track A notary-privilege enforcement: Marcus's Black-Pen seal actually shields him until revoked!
            if stage == "act2" and "marcus" in (self.ws.get("redacted_actors") or []) and not self.ws.get("marcus_fraud_unsealed"):
                msg = (
                    "Deputy Barton stops you: 'Mr. Vance still holds the notarized confidentiality seal YOU stamped over 22:00–22:10! Under Northern Notary Statute, I cannot detain him until you submit two independent proofs in the Black-Pen Vault to revoke his privilege for fraud!'"
                    if is_en
                    else "巴顿副官抬手拦住你：「文斯律师仍持有你亲手签发的 22:00—22:10 公证保密豁免！按北境公证法，请先前往手账【封口黑笔】页呈交两项独立铁证申请司法剥权令，否则我无权收押他！」"
                )
                return {"ok": True, "verdict": "REJECT_MARCUS_NOTARY_SHIELD", "message": msg, "state": self.get_state(lang=lang)}

            pillars_key = f"{stage}_contradiction_pillars"
            pillars_def = self.wt["rules"][pillars_key]
            matched: dict[str, list[str]] = {}
            missing: list[str] = []
            for pname, valid_list in pillars_def.items():
                hit = next((vp for vp in valid_list if set(vp) in submitted_sets), None)
                if hit:
                    matched[pname] = hit
                else:
                    missing.append(pname)

            if missing:
                self._apply_trust(-0.06)
                self._save_ws()
                if stage == "act1":
                    p1_ok = "clock_alibi_shatter" not in missing
                    p2_ok = "victor_direct_link" not in missing
                    if is_en:
                        hint = (
                            "Deputy Barton checks your dossier (-6% Trust): "
                            f"[{'✓' if p1_ok else '✗'}] Demolish the 22:30 time-of-death claim (pair Thorne's 22:30 claim against the smashed clock or timing witnesses); "
                            f"[{'✓' if p2_ok else '✗'}] Bind Thorne directly via witness or weapon link (cuff glass / borrowed brass hammer / dispensary aconite vial vs. smashed clock, or Clara's 21:40 / Grace's aconite testimony vs. Thorne's 22:30 claim)."
                        )
                    else:
                        hint = (
                            "巴顿副官逐条核对卷宗后摇头驳回（公信 -6%）：\n"
                            f"{'✓' if p1_ok else '✗'} 推翻 22:30 停钟死时（将索恩 22:30 口供与碎裂座钟或时间证词配对）；\n"
                            f"{'✓' if p2_ok else '✗'} 以证人或作案工具将索恩直接绑死在书房（例如袖口玻璃屑 / 借走黄铜小锤 / 通风口乌头空瓶 × 碎裂座钟，或克拉拉 21:40 茶苦 / 格蕾丝乌头证词 × 索恩 22:30 口供）。"
                        )
                elif stage == "act2":
                    s1 = "second_killer_chemical_proof" not in missing
                    s2 = "bridge_polarity_exclusion" not in missing
                    s3 = "marcus_opportunity_and_motive" not in missing
                    if is_en:
                        hint = (
                            "Deputy Barton checks your dossier against Marcus (-6% Trust) — all 3 pillars required: "
                            f"[{'✓' if s1 else '✗'}] Two-poison anomaly (bitter-almond dry rim powder vs. odorless aconite vial / Clara / Grace / Thorne's retracted confession); "
                            f"[{'✓' if s2 else '✗'}] Clear the bridge table (bridge score sheet vs. rim powder or Evelyn framing); "
                            f"[{'✓' if s3 else '✗'}] Pin Marcus's covert entry or motive (his denial vs. M.V.-19 canister / stove ash / revoked seal / Oliver's confession, or Miner Tag #13 vs. backdated autopsy)."
                        )
                    else:
                        hint = (
                            "巴顿副官核对指控马库斯的卷宗后摇头驳回（公信 -6%），须同时具备三项支柱：\n"
                            f"{'✓' if s1 else '✗'} 证实存在第二种毒药（干杯壁苦杏仁白粉 × 无臭乌头药瓶 / 克拉拉茶苦 / 格蕾丝 / 索恩顶罪翻供）；\n"
                            f"{'✓' if s2 else '✗'} 排除一楼牌桌三人嫌疑（大厅桥牌记分纸 × 干杯壁苦杏仁白粉或嫁祸破产）；\n"
                            f"{'✓' if s3 else '✗'} 锁死马库斯暗动或动机（马库斯否认涉案 × 剥权令 / M.V.-19 暗盒或炭炉铜盖 / 奥利弗招认，或矿灯牌 × 倒签尸检共谋）。"
                        )
                else:
                    g1 = "grace_2215_timeline_lie" not in missing
                    g2 = "grace_poison_and_access" not in missing
                    g3 = "grace_five_year_execution_proof" not in missing
                    if is_en:
                        hint = (
                            "Deputy Barton checks your final Act 3 dossier against Grace (-6% Trust) — all 3 pillars required: "
                            f"[{'✓' if g1 else '✗'}] Break the 22:08–22:15 timeline gap (Marcus's 22:08 alive plea vs. Grace's 22:15 statement / Oliver's 22:15 stairs sighting / Tag #13 micro-crystals, or Oliver's sighting vs. Grace's statement); "
                            f"[{'✓' if g2 else '✗'}] Prove secret poison access (cloakroom hidden catch vs. cyanide powder / pried trunk / lamp micro-crystals); "
                            f"[{'✓' if g3 else '✗'}] Seal the 5-year execution chain (Miner Tag #13 cyanide micro-crystals vs. Miner Tag #13 / rim powder / Grace's 22:15 statement / backdated autopsy)."
                        )
                    else:
                        hint = (
                            "巴顿副官审慎核对指向格蕾丝的终局卷宗后摇头驳回（公信 -6%），须同时具备三项支柱：\n"
                            f"{'✓' if g1 else '✗'} 击穿 22:08–22:15 时间矛盾（马库斯 22:08 尚活供词 × 格蕾丝 22:15 口供 / 奥利弗 22:15 楼梯目击 / 矿灯牌微粒，或奥利弗 22:15 目击 × 格蕾丝 22:15 口供）；\n"
                            f"{'✓' if g2 else '✗'} 证实画箱隐蔽取毒途径（画箱内层暗扣复核 × 干杯壁白粉 / 画箱失窃 / 矿灯牌微粒）；\n"
                            f"{'✓' if g3 else '✗'} 闭环五年前复仇与书房实体微痕（矿灯牌氰化钾微粒与胡桃木磕痕 × 十三号矿灯牌 / 干杯壁白粉 / 倒签尸检共谋）。"
                        )
                return {"ok": True, "verdict": "REJECT_DERIVATION", "missing_pillars": missing, "message": hint, "state": self.get_state(lang=lang)}

            counter_bite = False
            if stage == "act1" and self.ws["redaction_debts"] > 0 and not self.ws["act1_victor_broken"]:
                counter_bite = True
                self._apply_trust(-0.06 * self.ws["redaction_debts"])
                if self.ws["backfire_ending"]:
                    self._save_ws()
                    msg = (
                        "Thorne publicly attacks your Black-Pen seal debts; trust plunges below 30% and Deputy Barton suspends your investigative authority!"
                        if is_en
                        else "索恩当众反咬黑笔封口债，公信跌破 0.30，巴顿副官依法暂停你的调查权！"
                    )
                    return {"ok": True, "verdict": "BACKFIRE_ON_HUSH_COUNTERBITE", "message": msg, "state": self.get_state(lang=lang)}

            if stage == "act1":
                self.ws["act1_victor_broken"] = True
                self.ws["actor_locations"]["victor"] = "study"
            elif stage == "act2":
                self.ws["day2_reckoning_done"] = True
                self.ws["act2_marcus_broken"] = True
                self.ws["npc_defense_tier"]["marcus"] = "BROKEN"
                self._grant_claims(["C_MARCUS_2208_STILL_ALIVE", "C_BACKDATED_AUTOPSY_CONSPIRACY"])
            else:
                self.ws["act3_grace_exposed"] = True
                self.ws["final_verdict_pending"] = True
                self.ws["npc_defense_tier"]["grace"] = "BROKEN"
                self._grant_claims(["C_GRACE_2215_EXECUTION"])

            ts = self._advance_clock(3)
            if stage == "act1":
                targets = [("victor", {"公开口供", "死时主张"})]
            elif stage == "act2":
                targets = [
                    ("marcus", {"潜入偷遗嘱真迹", "公开伪装", "核心罪行"}),
                    ("victor", {"黑松矿难秘史"}),
                ]
            else:
                targets = [("grace", {"静默执刑真迹", "超前停钟铁证"})]
            pierced: dict[str, str | None] = {}
            for ta, wfacets in targets:
                uid = f"{TENANT_PREFIX}::{ta}"
                with self.pool.lease(uid) as svc:
                    tid = next((b.global_id for b in reversed(svc.runtime.store.blocks) if b.lifecycle == "active" and (set(b.facets or []) & wfacets) and "终局破防" not in set(b.facets or [])), None)
                pierced[ta] = tid
                if tid:
                    self.ws["turn_seq"] += 1
                    self.pool.add({
                        "user_id": uid,
                        "session_id": f"showdown_{stage}_{ta}_t{self.ws['turn_seq']:03d}",
                        "compile_profile": "companion",
                        "occurred_at_hint": ts[:10],
                        "messages": [{"role": "user", "speaker": "player_lyndon", "timestamp": ts, "content": f"林登公堂拍出闭环红笔矛盾对（{stage}）彻底击穿防线！"}],
                        "inline_proposal": {"v": 1, "items": [{
                            "action": "contradicts", "anchors": ["msg:0"], "contradicts": [tid],
                            "text": f"公证人以闭环红笔命题矛盾对彻底击穿{ACTORS_META[ta]['name']}防线并登记双活矛盾",
                            "facets": ["终局破防", "红笔指证"], "standing": True, "occurred_at_hint": ts[:10],
                        }]},
                    })

            if stage == "act1":
                self.arbiter.wake_on_context_change(
                    reason="act1_victor_detained",
                    pool=self.pool,
                    ws=self.ws,
                    wt=self.wt,
                    callbacks=self._arbiter_callbacks(),
                    llm_config=self.llm_config,
                )
                cur_d = int(self.ws.get("day", 1))
                max_d = int(self.ws.get("max_days", MAX_DAYS))
                if cur_d < max_d:
                    next_hint_zh = f"可点击顶部「结束第{cur_d}日」入夜休整，观察明晨庄园暗流。"
                    next_hint_en = f"Click 'End Day {cur_d}' in the top bar to rest and see what unfolds by dawn."
                else:
                    next_hint_zh = "今日已是最后一日，继续追查书房案背后的真正黑手！"
                    next_hint_en = "Today is the final day before the snowplow arrives—keep digging!"
                msg_zh = f"裁决生效！巴顿副官佩枪将脸色铁青的索恩押入二楼书房偏室看管。只是临关门前，索恩扫向大厅壁炉旁伊芙琳的背影，眼神竟闪过一丝诡异的决绝……{next_hint_zh}"
                msg_en = f"Ruling executed! Armed Deputy Barton locks a pale Dr. Thorne into the upstairs side room. Yet just before the latch shuts, Thorne glances down toward Evelyn by the hearth with a strangely resolute coldness... {next_hint_en}"
                self._log_fog(ts, msg_zh, msg_en)
                verdict_out = "BREAKTHROUGH_ACT1_VICTOR_LOCKED"
            elif stage == "act2":
                cur_d = int(self.ws.get("day", 2))
                if cur_d < 3:
                    next_act3_zh = "你既可就此点击「双凶归案结案」提前合卷，也可点击「结束第2日」留待明晨继续深挖那消失的 7 分钟（22:08—22:15）！"
                    next_act3_en = "You may close the dossier here with both men in custody, or click 'End Day 2' to investigate the chilling 7-minute gap (22:08–22:15) at dawn!"
                else:
                    next_act3_zh = "如今已是第 3 日之后——你既可就此「双凶归案结案」，也可立刻深挖 22:08—22:15 的 7 分钟空窗（问询奥利弗、伊芙琳，并复检洗衣房矿灯牌与衣帽间画箱暗扣）！"
                    next_act3_en = "You may close the dossier here—or probe the 7-minute gap (22:08–22:15) right now by questioning Oliver and Evelyn and re-examining Miner Tag #13 and the paint trunk's hidden catch!"
                msg_zh = (
                    "巴顿副官当众拷押马库斯！马库斯眼镜滑落、绝望嘶喊：「我认偷拍旧遗嘱、认 22:02 潜入偷附页、认烧暗盒、认五年前倒签法务包！但我绝没沾一级谋杀——22:08 我锁门下楼时老东西明明还在喘气，杯子里根本没有苦杏仁味！你们抓错了真正补刀的人！」\n\n"
                    + next_act3_zh
                )
                msg_en = (
                    "Deputy Barton takes Marcus into custody! His spectacles slipping, Marcus shouts in desperation: 'I admit photographing the will, stealing the addendum at 22:02, burning the canister, and backdating the five-year-old file—but I swear I never touched murder! At 22:08 when I locked that door, Arthur was still breathing and there was NO almond smell! You caught the wrong finisher!'\n\n"
                    + next_act3_en
                )
                self._log_fog(ts, msg_zh, msg_en)
                verdict_out = "BREAKTHROUGH_ACT2_MARCUS_DETAINED"
            else:
                msg_zh = (
                    "铁证合围之下，地下酒窖骤然陷入死寂。格蕾丝缓缓摘下腰间全宅黄铜总匙，轻轻放在第十三号矿灯牌旁：\n"
                    "「沃德先生教出的门生，果然连我也不徇私。五年前亚瑟下令封井灭口托马斯、逼索恩毒杀海伦娜，马库斯倒签法务包；22:15 我不过举起弟弟的矿灯牌，替死人了结这笔血债。」\n\n"
                    "巴顿副官沉默立于石阶旁，等待公证官作出最后的裁决——【依法合卷移交】或【落下最后一笔公证黑墨】。"
                )
                msg_en = (
                    "Silence falls over the stone cellar beneath the closed chain of proof. Grace slowly unclips the brass manor master keys and lays them beside Miner Tag #13:\n"
                    "'Mr. Ward's protégé truly spares no guilty hand—not even mine. Five years ago Arthur ordered the shaft sealed over Thomas, coerced Thorne into poisoning Helena, and Marcus packaged the forged autopsies. At 22:15 I held up my brother's tag and settled the debt myself.'\n\n"
                    "Deputy Barton stands quiet on the stone steps, awaiting the Notary's final verdict—[Full Lawful Referral] or [Strike One Final Black Seal]."
                )
                self._log_fog(ts, msg_zh, msg_en)
                verdict_out = "BREAKTHROUGH_ACT3_GRACE_EXPOSED"

            self._save_ws()
            return {
                "ok": True,
                "verdict": verdict_out,
                "matched_pillars": matched,
                "pierced_sbs": pierced,
                "counter_bite": counter_bite,
                "final_verdict_pending": bool(self.ws.get("final_verdict_pending", False)),
                "message": msg_en if is_en else msg_zh,
                "state": self.get_state(lang=lang),
            }

    def close_surface_case(self, lang: str = "zh") -> dict[str, Any]:
        """Allow the player to stop early at Day 2 (Victor fall-guy trap) or Act 2 (Marcus stop)."""
        lang = norm_lang(lang)
        is_en = lang == "en"
        with self.lock:
            if self.ws.get("case_concluded") or self.ws.get("backfire_ending") or self.ws.get("deadline_expired"):
                return {"ok": False, "error": "This investigation has already concluded." if is_en else "本次调查已经结束。"}
            if self.ws.get("act3_grace_exposed"):
                return {"ok": False, "error": "Grace has already been exposed; choose your final verdict." if is_en else "第三幕真相已揭开，请直接作出终局裁决。"}
            if self.ws.get("day2_reckoning_done"):
                self.ws["surface_case_closed"] = True
                self.ws["final_verdict_choice"] = "stop_at_marcus"
                self.ws["case_concluded"] = True
                self._evaluate_ending()
                det_zh = self.ws["ending_detail"]
                det_en = self._localized_ending_detail("en") or det_zh
                ts = self._advance_clock(2)
                self._log_fog(ts, f"你决定止步于索恩与马库斯二人，合卷移交巴顿副官：{det_zh['title']}", f"You seal the dossier with Thorne and Marcus in custody: {det_en['title']}")
                self._save_ws()
                return {
                    "ok": True,
                    "ending_code": self.ws["ending_code"],
                    "message": det_en["title"] if is_en else det_zh["title"],
                    "state": self.get_state(lang=lang),
                }
            if self.ws.get("act1_victor_broken") and self.ws.get("victor_fallguy_active"):
                self.ws["surface_case_closed"] = True
                self.ws["case_concluded"] = True
                self._evaluate_ending()
                det_zh = self.ws["ending_detail"]
                det_en = self._localized_ending_detail("en") or det_zh
                ts = self._advance_clock(2)
                self._log_fog(ts, f"你采信索恩的全罪认供书，向巴顿副官呈交了表层结案卷宗：{det_zh['title']}", f"Accepting Thorne's full confession, you submit the surface closure dossier: {det_en['title']}")
                self._save_ws()
                return {
                    "ok": True,
                    "ending_code": self.ws["ending_code"],
                    "message": det_en["title"] if is_en else det_zh["title"],
                    "state": self.get_state(lang=lang),
                }
            return {
                "ok": False,
                "error": "No surface closure is available yet." if is_en else "当前尚未满足提前结案条件。",
            }

    def final_verdict(self, choice: str, lang: str = "zh") -> dict[str, Any]:
        """Execute the Poirot-style Act 3 moral verdict after Grace is exposed: 'law' or 'mercy_blackpen'."""
        lang = norm_lang(lang)
        is_en = lang == "en"
        c = str(choice or "").strip().lower()
        if c not in ("law", "mercy_blackpen"):
            return {"ok": False, "error": "choice must be 'law' or 'mercy_blackpen'"}
        with self.lock:
            if not self.ws.get("act3_grace_exposed"):
                return {"ok": False, "error": "Complete Act 3 reckoning before delivering the final verdict." if is_en else "请先在第三幕揭开格蕾丝的终局真相后再落笔裁决。"}
            if self.ws.get("case_concluded"):
                return {"ok": False, "error": "Final verdict already recorded." if is_en else "终局裁决已经落定。"}
            sealed_ids: list[str] = []
            banned_hits = 0
            ts = self._advance_clock(3)
            if c == "mercy_blackpen":
                uid = f"{TENANT_PREFIX}::grace"
                with self.pool.lease(uid) as svc:
                    target_sbs = [
                        b.global_id
                        for b in svc.runtime.store.blocks
                        if b.lifecycle == "active"
                        and ({"静默执刑真迹", "毒源取药真迹", "终局破防"} & set(b.facets or []))
                    ]
                if target_sbs:
                    self.ws["turn_seq"] += 1
                    self.pool.add({
                        "user_id": uid,
                        "session_id": f"final_mercy_seal_grace_t{self.ws['turn_seq']:03d}",
                        "compile_profile": "companion",
                        "occurred_at_hint": ts[:10],
                        "messages": [{"role": "user", "speaker": "player_lyndon", "timestamp": ts, "content": "林登·莫尔公证人亲手落下最后一笔不可逆公证黑墨，永久封缄格蕾丝 22:15 书房执刑记录。"}],
                        "inline_proposal": {"v": 1, "items": [{
                            "action": "forgets",
                            "anchors": ["msg:0"],
                            "text": "林登落下暴雪封缄黑墨：[REDACTED]（依法外默许永久封缄格蕾丝 22:15 执刑记录）",
                            "forgets": target_sbs,
                            "facets": ["封口契约", "暴雪封缄"],
                            "occurred_at_hint": ts[:10],
                        }]},
                    })
                    sealed_ids = target_sbs
                    banned_hits = self.pool.session_search({"user_id": uid, "query": "亲手喂下", "match_mode": "literal"})["total_hits"]
                self.ws["redaction_debts"] += 1
                if "grace" not in self.ws["redacted_actors"]:
                    self.ws["redacted_actors"].append("grace")

            self.ws["final_verdict_choice"] = c
            self.ws["final_verdict_pending"] = False
            self.ws["case_concluded"] = True
            self._evaluate_ending()
            det_zh = self.ws["ending_detail"]
            det_en = self._localized_ending_detail("en") or det_zh
            self._log_fog(ts, f"终局裁决落定：{det_zh['title']}", f"Final verdict sealed: {det_en['title']}")
            self._save_ws()
            return {
                "ok": True,
                "choice": c,
                "ending_code": self.ws["ending_code"],
                "sealed_sb_ids": sealed_ids,
                "banned_hits": banned_hits,
                "message": det_en["title"] if is_en else det_zh["title"],
                "state": self.get_state(lang=lang),
            }

    def _normalize_night_actions(
        self,
        night_actions: list[dict[str, Any]] | dict[str, Any] | None,
    ) -> tuple[list[tuple[str, dict[str, Any]]], str | None]:
        """Validate & normalize night_actions (list or {actor: action} dict); never silently drop malformed payloads."""
        if night_actions is None:
            return [], None
        raw_items: list[tuple[str, Any]] = []
        if isinstance(night_actions, dict):
            for k, v in night_actions.items():
                raw_items.append((str(k or "").strip(), v))
        elif isinstance(night_actions, list):
            for idx, item in enumerate(night_actions):
                if not isinstance(item, dict):
                    return [], f"night_actions[{idx}] must be a JSON object"
                na_actor = str(item.get("actor") or item.get("actor_id") or "").strip()
                raw_items.append((na_actor, item))
        else:
            return [], "night_actions must be a list of {actor, proposed_action} objects or a dict mapping actor -> proposed_action"

        normalized: list[tuple[str, dict[str, Any]]] = []
        for idx, (na_actor, item) in enumerate(raw_items):
            if na_actor not in ACTORS_META:
                return [], f"night_actions[{idx}] has unknown or missing actor '{na_actor}'"
            if not isinstance(item, dict):
                return [], f"night_actions[{idx}] payload for '{na_actor}' must be a JSON object"
            prop: dict[str, Any] | None = None
            if isinstance(item.get("proposed_action"), dict):
                prop = dict(item["proposed_action"])
            elif isinstance(item.get("actor_response"), dict) and isinstance(item["actor_response"].get("proposed_action"), dict):
                prop = dict(item["actor_response"]["proposed_action"])
            elif isinstance(item.get("action"), dict):
                prop = dict(item["action"])
            elif "verb" in item:
                prop = dict(item)
            if not isinstance(prop, dict) or not str(prop.get("verb") or "").strip():
                return [], (
                    f"night_actions[{idx}] for '{na_actor}' must provide proposed_action.verb "
                    "(accepted shapes: {actor, proposed_action: {verb, ...}}, {actor, actor_response: {proposed_action: ...}}, or {actor: {verb, ...}})"
                )
            normalized.append((na_actor, prop))
        return normalized, None

    def advance_night(
        self,
        lang: str = "zh",
        night_actions: list[dict[str, Any]] | dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        lang = norm_lang(lang)
        is_en = lang == "en"
        with self.lock:
            if self.ws.get("backfire_ending") or self.ws.get("case_concluded") or self.ws.get("deadline_expired"):
                return {
                    "ok": False,
                    "error": "This investigation has already concluded." if is_en else "本次调查已经落幕，无需继续推进日程。",
                }

            parsed_night_actions, na_err = self._normalize_night_actions(night_actions)
            if na_err:
                return {"ok": False, "code": "INVALID_NIGHT_ACTIONS", "error": na_err}

            cur_day = int(self.ws.get("day", 1))
            max_days = int(self.ws.get("max_days", MAX_DAYS))

            # ---- CASE A: Day 5 Night -> Day 6 08:00 Snowplow DDL (Real 5-Day Deadline!) ----
            if cur_day >= max_days:
                self.ws["clock_iso"] = "2026-01-15T08:00:00Z"
                self.ws["phase"] = "day6_snowplow_deadline"
                self.ws["deadline_expired"] = True
                self.ws["case_concluded"] = True
                if self.ws.get("act3_grace_exposed") and self.ws.get("final_verdict_pending"):
                    self.ws["final_verdict_choice"] = "law"
                    self.ws["final_verdict_pending"] = False
                self.mr.advance_virtual_clock(self.ws["clock_iso"])
                self.arbiter.sweep_invalidated_and_expired(pool=self.pool, ws=self.ws)
                self._evaluate_ending()
                det_zh = self.ws["ending_detail"]
                det_en = self._localized_ending_detail("en") or det_zh
                banner_zh = f"【一月十五日 08:00 · 蒸汽除雪车破雪开道】\n五日暴雪期限已至，巡回法庭车队驶过石拱吊桥。{det_zh['title']}"
                banner_en = f"[January 15 08:00 · Steam Snowplow Clears the Pass]\nThe five-day blizzard deadline has arrived as the circuit court convoy crosses the stone bridge. {det_en['title']}"
                self._log_fog(self.ws["clock_iso"], banner_zh, banner_en)
                self._save_ws()
                return {
                    "ok": True,
                    "deadline_expired": True,
                    "ending_code": self.ws["ending_code"],
                    "banner": banner_en if is_en else banner_zh,
                    "banner_zh": banner_zh,
                    "banner_en": banner_en,
                    "state": self.get_state(lang=lang),
                }

            # ---- CASE B: Day N -> Day N+1 (1->2, 2->3, 3->4, 4->5) ----
            next_day = cur_day + 1
            next_date = DAY_DATE_ISO.get(next_day, f"2026-01-{9 + next_day:02d}")
            ts_0315 = f"{next_date}T03:15:00Z"
            ts_0845 = f"{next_date}T08:45:00Z"
            ts_0900 = f"{next_date}T09:00:00Z"

            # Advance clock to 03:15 for overnight events (strictly monotonic)
            self.ws["clock_iso"] = ts_0315
            self.mr.advance_virtual_clock(ts_0315)

            # 1. Execute optional isolated subagent overnight `night_actions` with full arbiter_log phase/source audit
            night_action_outcomes: list[dict[str, Any]] = []
            if parsed_night_actions:
                saved_room = self.ws.get("player_room", "parlor")
                self.ws["player_room"] = "guest_quarters"
                self.arbiter._current_phase = "night_transition"
                try:
                    for na_actor, na_prop in parsed_night_actions:
                        adm = self.mr.admit_external_proposed_action(
                            actor=na_actor,
                            proposed_action=na_prop,
                            source="subagent_night",
                        )
                        if adm and adm.get("verb") == "HOLD_STEADY" and not adm.get("admitted"):
                            outs = [
                                self.arbiter.record_external_hold(
                                    actor=na_actor,
                                    source="subagent_night",
                                    reason="hold_steady",
                                    phase="night_transition",
                                )
                            ]
                        else:
                            outs = self.arbiter.adjudicate_all_candidates(
                                actor=na_actor,
                                pool=self.pool,
                                ws=self.ws,
                                wt=self.wt,
                                callbacks=self._arbiter_callbacks(),
                                llm_config=self.llm_config,
                            )
                        night_action_outcomes.append({
                            "actor": na_actor,
                            "admission": adm,
                            "outcomes": outs,
                        })
                finally:
                    self.arbiter._current_phase = "day_turn"
                    self.ws["player_room"] = saved_room

            # 2. Unlock Conservatory & Archive on Day 2 dawn (snowdrifts cleared!)
            unlocked_rooms = list(self.ws.get("unlocked_rooms") or ["study", "parlor", "wine_cellar"])
            conservatory_just_unlocked = False
            if next_day >= 2 and "conservatory_archive" not in unlocked_rooms:
                unlocked_rooms.append("conservatory_archive")
                self.ws["unlocked_rooms"] = unlocked_rooms
                conservatory_just_unlocked = True

            # 3. Dynamic Dual-Track 03:15 Upheaval + Real MR-Mem sleep_prepare(DREAM) epiphanies
            #    Fires on whichever night FIRST follows `act1_victor_broken`!
            roar_fired_tonight = False
            banner_parts_zh: list[str] = []
            banner_parts_en: list[str] = []
            days_left_after = max(0, max_days - next_day + 1)

            if self.ws.get("act1_victor_broken") and not self.ws.get("thorns_roar_fired"):
                roar_fired_tonight = True
                self.ws["thorns_roar_fired"] = True
                self.ws["victor_fallguy_active"] = True
                epi_texts = {
                    "clara": "一夜辗转反侧后猛然惊醒：昨夜书房强拨座钟与平安夜温室铜盒气压计齿轮细铜丝逆拨划痕如出一辙，且 21:40 书房热茶只苦无杏仁味！",
                    "grace": "次晨彻悟：五年前海伦娜无臭苦乌头药渣、平安夜白大褂现身与昨夜 21:49 通风口空药瓶皆指向索恩只用无臭乌头——他如今竟主动认下苦杏仁氰化钾，定有蹊跷！",
                    "evelyn": "次晨惊醒：亡母海伦娜生前同样抱怨索恩的乌头安神酊苦得刺喉；索恩却在看押室里把苦杏仁白粉一并揽在自己头上，莫非他误会了什么人？",
                }
                for aid, base_zh in epi_texts.items():
                    uid = f"{TENANT_PREFIX}::{aid}"
                    synth = synthesize_overnight_epiphany(
                        pool=self.pool,
                        user_id=uid,
                        actor_id=aid,
                        baseline_zh=base_zh,
                        baseline_en=NIGHT_EPIPHANIES_EN.get(aid, base_zh),
                        ws=self.ws,
                    )
                    etxt = synth["text_zh"]
                    self.ws["turn_seq"] += 1
                    prev_id = self.ws["last_live_sb_id"].get(aid)
                    item: dict[str, Any] = {
                        "action": "new", "anchors": ["msg:0"], "text": etxt,
                        "facets": ["清晨顿悟", "跨夜巩固"], "standing": False, "occurred_at_hint": next_date,
                    }
                    if prev_id:
                        item["after"] = [prev_id]
                    self.pool.add({
                        "user_id": uid, "session_id": f"night{cur_day}_epiphany_{aid}_t{self.ws['turn_seq']:03d}",
                        "compile_profile": "companion", "occurred_at_hint": next_date,
                        "messages": [{"role": "user", "speaker": aid, "timestamp": ts_0845, "content": etxt}],
                        "inline_proposal": {"v": 1, "items": [item]},
                    })
                    with self.pool.lease(uid) as svc:
                        bid = svc.runtime.store.blocks[-1].global_id
                    self.ws["last_live_sb_id"][aid] = bid
                    self.ws["night_epiphanies"][aid] = {
                        "at": ts_0845,
                        "block_id": bid,
                        "text": etxt,
                        "text_en": synth["text_en"],
                        "support_sb_ids": synth["support_sb_ids"],
                        "stretch_ids": synth["stretch_ids"],
                        "h1_live_support_ok": synth["h1_live_support_ok"],
                        "h3_cross_session_ok": synth["h3_cross_session_ok"],
                        "dynamic_events_incorporated": synth["dynamic_events_incorporated"],
                    }

                track = "TRACK_A_BLACKPEN_BACKFIRE" if "marcus" in self.ws["redacted_actors"] else "TRACK_B_CLEAN_NIGHT_ALLIANCE"
                self.ws["night1_track"] = track
                if self.ws.get("negatives_state") != "A_PRIME_BURNT_ASH":
                    self.ws["negatives_state"] = "A_PRIME_BURNT_ASH"
                    self.ws["negatives_burnt_at"] = ts_0315
                    self.ws["negatives_burnt_cause"] = (
                        "scripted_track_a" if track == "TRACK_A_BLACKPEN_BACKFIRE" else "scripted_track_b"
                    )

                unlocked = ["C_VICTOR_FALLGUY_CONFESSION", "C_MARCUS_DENIES_MOTIVE"]
                self.ws["turn_seq"] += 1
                self.pool.add({
                    "user_id": f"{TENANT_PREFIX}::victor",
                    "session_id": f"night{cur_day}_0315_victor_fallguy_t{self.ws['turn_seq']:03d}",
                    "compile_profile": "companion", "occurred_at_hint": next_date,
                    "messages": [{"role": "user", "speaker": "victor", "timestamp": ts_0315, "content": "凌晨 03:15 巴顿副官复核口供时，我决意替海伦娜之女伊芙琳扛下一切：我冷笑在全罪认供书上签字，连茶杯壁那撮苦杏仁氰化钾也一并揽在自己头上，催巴顿趁早封卷。"}],
                    "inline_proposal": {"v": 1, "items": [{
                        "action": "new", "anchors": ["msg:0"],
                        "text": "索恩凌晨在看押室反常签下全罪认供书将苦杏仁氰化钾一并揽在自己头上企图替伊芙琳顶罪并催促早日封卷",
                        "facets": ["主动顶罪", "看押室口供"], "standing": True, "occurred_at_hint": next_date,
                    }]},
                })

                if track == "TRACK_A_BLACKPEN_BACKFIRE":
                    unlocked.append("C_MARCUS_SEAL_HOLE")
                    self.ws["turn_seq"] += 1
                    self.pool.add({
                        "user_id": f"{TENANT_PREFIX}::marcus",
                        "session_id": f"night{cur_day}_0315_trackA_marcus_t{self.ws['turn_seq']:03d}",
                        "compile_profile": "companion", "occurred_at_hint": next_date,
                        "messages": [{"role": "user", "speaker": "marcus", "timestamp": ts_0315, "content": "凌晨 03:15 趁巴顿副官守二楼，我溜进酒窖敲晕奥利弗撕走酒馆账页并去温室炭炉焚毁暗盒，且握有林登亲签黑笔封条自恃无忧。"}],
                        "inline_proposal": {"v": 1, "items": [{
                            "action": "new", "anchors": ["msg:0"],
                            "text": "马库斯凌晨击晕奥利弗并在温室焚毁暗盒且恃公证黑笔封条自以为高枕无忧",
                            "facets": ["凌晨暗动", "黑笔盾牌"], "standing": True, "occurred_at_hint": next_date,
                        }]},
                    })
                    banner_parts_zh.append(
                        f"【{DAY_DATE_ZH[next_day]} · 第 {next_day}/5 日 · 反常认罪与凌晨暗流】\n"
                        "① 凌晨三点一刻，二楼看押室里的索恩并未喊冤，反而冷笑在笔录上签字全盘认下「下毒、砸钟、连同茶杯里那撮苦杏仁氰化钾全是自己所为」！巴顿副官据此宣告案情已表面闭合——你随时可点击【提交表层结案】提前合卷。\n"
                        "② 然而同一个凌晨，地下酒窖里主厨奥利弗遭人从背后敲晕，后院温室的铸铁炭炉飘出焦糊的火漆气息。\n"
                        "③ 你翻开皮面手账，心头骤然生疑：索恩为何连毫无来由的苦杏仁毒粉也痛快揽下？而昨夜替马库斯涂黑封存的行踪，正好卡在十点至十点十分之间……"
                    )
                    banner_parts_en.append(
                        f"[{DAY_DATE_EN[next_day]} · Day {next_day}/5 · Suspect Confession & Pre-Dawn Tremors]\n"
                        "(1) At 03:15, instead of protesting, Dr. Thorne coolly signs a full confession claiming the tea, the clock, AND the bitter-almond cyanide on the rim! Deputy Barton considers the dossier formally complete—you may now choose [Submit Surface Closure] at any time.\n"
                        "(2) Yet that same hour, Chef Oliver is knocked unconscious in the cellar while scorched wax fumes drift from the conservatory stove.\n"
                        "(3) A chill runs down your spine: why did Thorne eagerly claim the almond powder too? And the passage you sealed for Marcus sits squarely across 22:00–22:10..."
                    )
                else:
                    unlocked.append("C_OLIVER_NIGHT_AMNESIA")
                    self.ws["turn_seq"] += 1
                    self.pool.add({
                        "user_id": f"{TENANT_PREFIX}::oliver",
                        "session_id": f"night{cur_day}_0315_trackB_bribe_oliver_t{self.ws['turn_seq']:03d}",
                        "compile_profile": "companion", "occurred_at_hint": next_date,
                        "messages": [
                            {"role": "user", "speaker": "marcus", "timestamp": ts_0315, "content": "奥利弗，我没拿到黑笔，拿三百金镑堵住你赌债——明早林登问起酒馆本票你一律装作失忆！"},
                            {"role": "assistant", "speaker": "oliver", "timestamp": ts_0315, "content": "我答应您马库斯先生，明早我一定咬死什么都记不清！"},
                        ],
                        "inline_proposal": {"v": 1, "items": [{
                            "action": "new", "anchors": ["msg:0", "msg:1"],
                            "text": "奥利弗凌晨遭马库斯以赌债与三百金镑威逼收买决定次晨装作失忆否认见过马库斯收受辛迪加本票",
                            "facets": ["夜间封口同盟", "当下心理"], "standing": True, "occurred_at_hint": next_date,
                        }]},
                    })
                    self.ws["npc_defense_tier"]["oliver"] = "L1"
                    no_seals = self.ws.get("redaction_debts", 0) == 0
                    clean_line_zh = (
                        "② 昨夜你未落一笔黑墨，但后院温室的铸铁炭炉凌晨无端亮起火光，炉灰里飘着焦糊的火漆味；酒窖石阶更留下一串湿雪脚印。\n"
                        if no_seals
                        else "② 你守住了公证底线、未替马库斯妄落黑墨，但后院温室的铸铁炭炉凌晨无端亮起火光，炉灰里飘着焦糊的火漆味；酒窖石阶更留下一串湿雪脚印。\n"
                    )
                    clean_line_en = (
                        "(2) You struck zero black seals last night—yet firelight flared inside the conservatory stove at 03:15 with the smell of scorched wax, and wet snow prints line the cellar steps.\n"
                        if no_seals
                        else "(2) You refused Marcus a single stroke of black ink—yet firelight flared inside the conservatory stove at 03:15 with the smell of scorched wax, and wet snow prints line the cellar steps.\n"
                    )
                    banner_parts_zh.append(
                        f"【{DAY_DATE_ZH[next_day]} · 第 {next_day}/5 日 · 反常认罪与凌晨暗流】\n"
                        "① 凌晨三点一刻，二楼看押室里的索恩并未喊冤，反而冷笑在笔录上签字全盘认下「下毒、砸钟、连同茶杯里那撮苦杏仁氰化钾全是自己所为」！巴顿副官据此宣告案情已表面闭合——你随时可点击【提交表层结案】提前合卷。\n"
                        + clean_line_zh
                        + "③ 更反常的是，原本老实交代的主厨奥利弗今晨眼神躲闪、突然改口称全记不清了……索恩认得太痛快，若不愿草草结案，请立刻拆验刚解封的【侧廊药房通风口】与【玻璃温室】！"
                    )
                    banner_parts_en.append(
                        f"[{DAY_DATE_EN[next_day]} · Day {next_day}/5 · Suspect Confession & Pre-Dawn Tremors]\n"
                        "(1) At 03:15, instead of protesting, Dr. Thorne coolly signs a full confession claiming the tea, the clock, AND the bitter-almond cyanide! Deputy Barton considers the case formally complete—you may now choose [Submit Surface Closure] at any time.\n"
                        + clean_line_en
                        + "(3) Stranger still, Chef Oliver—cooperative last night—suddenly claims amnesia at dawn. Thorne confessed far too smoothly: if you refuse a hasty closure, inspect the newly unsealed Dispensary Vent and Glass Conservatory!"
                    )
                self._grant_claims(unlocked)

            # 3B. Act 3 Awakening Dawn: when Marcus is already detained and entering Day 3+
            act3_dawn_tonight = False
            if self.ws.get("day2_reckoning_done") and next_day >= 3 and not self.ws.get("act3_dawn_fired") and not self.ws.get("act3_grace_exposed"):
                act3_dawn_tonight = True
                self.ws["act3_dawn_fired"] = True
                banner_parts_zh.append(
                    f"【{DAY_DATE_ZH[next_day]} · 第 {next_day}/5 日 · 消失的七分钟（22:08—22:15）】\n"
                    "① 清晨看押室里，马库斯彻底放弃体面，隔门向巴顿副官反复起誓：「我偷了遗嘱、烧了底片，但我 22:08 锁门下楼时老东西明明还在喘气、书房里没有半点苦杏仁味！」\n"
                    "② 索恩已被证只用无臭乌头、桥牌三人全程在楼下、马库斯 22:08 离房时尚无氰化钾——那 22:08 至 22:15 之间究竟还有谁进过书房？\n"
                    "③ 地下酒窖与衣帽间似有先前忽略的细微机关与微痕：现在可对【洗衣房第十三号矿灯牌】与【衣帽间画箱】执行深度复检，并向奥利弗、伊芙琳追问 22:08 之后的动静！（若信服双凶归案，亦可随时选择提前合卷。）"
                )
                banner_parts_en.append(
                    f"[{DAY_DATE_EN[next_day]} · Day {next_day}/5 · The Missing Seven Minutes (22:08–22:15)]\n"
                    "(1) At dawn in his holding room, Marcus abandons all polish and swears to Deputy Barton: 'I stole the will and burned the film—but when I locked that door at 22:08, Arthur was STILL breathing and there was zero almond odor!'\n"
                    "(2) Thorne used only odorless aconite, the three bridge players never left the parlor, and no cyanide was present at 22:08—who else entered the study between 22:08 and 22:15?\n"
                    "(3) Deep forensic re-examinations are now open on Miner Tag #13 and the Cloakroom Paint Trunk—question Oliver and Evelyn about the minutes after 22:08! (Or seal the case at any time if you choose to stop at Marcus.)"
                )

            # 4. Standard Dawn progression (Day 2 conservatory & dispensary unlock & Days 3-5 Two-Way Entropy)
            if conservatory_just_unlocked and not roar_fired_tonight:
                banner_parts_zh.append(
                    f"【{DAY_DATE_ZH[next_day]} · 第 {next_day}/5 日 · 暴雪初歇 · 温室与侧廊药房已解封】\n"
                    "一夜狂雪暂歇，巴顿副官带人铲通了【后院玻璃温室与旧档案偏厅】，同时揭开了二楼【侧廊药房通风口】的夜间封条。索恩仍在庄园内自由活动，距离第六日蒸汽除雪车开道尚余四日。"
                )
                banner_parts_en.append(
                    f"[{DAY_DATE_EN[next_day]} · Day {next_day}/5 · Blizzard Easing · Conservatory & Dispensary Unsealed]\n"
                    "With the gale easing at dawn, Deputy Barton cleared the Conservatory & Old Archive and lifted the overnight seal on the side-corridor Dispensary Vent. Dr. Thorne remains at large; four days remain until the snowplow arrives."
                )
            elif conservatory_just_unlocked and roar_fired_tonight:
                banner_parts_zh.append("④ 天亮后巴顿副官铲通了【玻璃温室与旧档案偏厅】，并揭开了二楼【侧廊药房通风口】的夜间封条，现已全部开放勘验。")
                banner_parts_en.append("(4) At daybreak Deputy Barton cleared the Conservatory & Old Archive and unsealed the upstairs Dispensary Vent—both are now open for inspection.")

            entropy_shifts: dict[str, Any] = {}
            if next_day >= 3:
                entropy_shifts = self.mr.apply_overnight_two_way_entropy(next_day, self.ws)
                self.ws.setdefault("two_way_entropy_log", []).append({"day": next_day, "shifts": entropy_shifts})
                if not roar_fired_tonight and not act3_dawn_tonight:
                    if next_day == 3:
                        banner_parts_zh.append(
                            f"【{DAY_DATE_ZH[3]} · 第 3/5 日 · 寒潮僵持 · 距除雪车开道尚余三日】\n"
                            "孤峰风雪未绝，屋内久困之人的心理防线开始出现双向分化：心怀鬼胎者愈发焦躁露怯，而几位惶恐的目击者看你的眼神却比前两日多了几分倚重。"
                        )
                        banner_parts_en.append(
                            f"[{DAY_DATE_EN[3]} · Day 3/5 · Freezing Stalemate · 3 Days Until Snowplow]\n"
                            "As the siege drags on, nerves split across the manor: guilty hands grow edgier and more error-prone, while frightened witnesses begin leaning closer toward your authority."
                        )
                    elif next_day == 4:
                        banner_parts_zh.append(
                            f"【{DAY_DATE_ZH[4]} · 第 4/5 日 · 谷底除雪汽笛隐现 · 仅余两日】\n"
                            "清晨山谷深处隐约传来蒸汽除雪车清障的闷响。时间所剩无几，暗中之人坐立难安，证人们也急切盼着你早日定案。"
                        )
                        banner_parts_en.append(
                            f"[{DAY_DATE_EN[4]} · Day 4/5 · Distant Snowplow Whistle · 2 Days Left]\n"
                            "A faint steam whistle echoes up the gorge at dawn as the snowplow works the lower pass. Time is running short—guilty nerves fray while witnesses quietly urge you to close the net."
                        )
                    else:
                        banner_parts_zh.append(
                            f"【{DAY_DATE_ZH[5]} · 第 5/5 日 · 最后二十四小时 · 明晨 08:00 开道】\n"
                            "这是蒸汽除雪车抵达石拱吊桥前的最后一天！今日新勘验时段增至 8 个；若入夜前仍未将真凶绳之以法，明晨车队进山便再无挽回之机。"
                        )
                        banner_parts_en.append(
                            f"[{DAY_DATE_EN[5]} · Day 5/5 · Final 24 Hours · Snowplow Arrives Tomorrow 08:00]\n"
                            "This is the final day before the steam snowplow breaches the bridge! You have 8 inspection slots today—if the killers are not brought to justice before nightfall, they will walk out with tomorrow's convoy."
                        )

                # Day-4 anti-doom-spiral lifeline from Grace if the player is still missing key leads
                if next_day == 4 and not self.ws.get("day4_lifeline_delivered") and not self.ws.get("day2_reckoning_done"):
                    self.ws["day4_lifeline_delivered"] = True
                    owned = set(self.ws["notebook_claims"])
                    if not self.ws.get("act1_victor_broken"):
                        life_zh = "【门缝匿名便条】清晨客房门缝下塞进一张字迹冷峻的纸条：「别听楼下胡扯，22:30 座钟是被硬物砸停的，桌面冷茶杯壁还沾着白粉；侧廊药房通风口里藏着医生丢掉的空瓶。」"
                        life_en = "[Note Slipped Under Your Door] A brisk anonymous note awaits at dawn: 'Ignore the parlor talk—the 22:30 clock was smashed head-on, white powder still clings to the cold teacup rim, and the doctor hid an empty vial in the side-corridor dispensary vent.'"
                        self._log_fog(ts_0845, life_zh, life_en)
                        banner_parts_zh.append(life_zh)
                        banner_parts_en.append(life_en)
                    elif "C_GRACE_HELENA_ACONITE" not in owned:
                        self._grant_claims(["C_GRACE_HELENA_ACONITE"])
                        life_zh = "【老管家门缝密笺】格蕾丝悄然递来旧药单与一行字：「索恩五年前和今夜用的都是无臭苦乌头碱，21:49 空瓶藏在药房通风口；茶杯里的苦杏仁白粉另有补刀黑手，去温室炭炉与洗衣房暗龛核实吧。」"
                        life_en = "[Housekeeper's Dawn Note] Grace quietly slips an old prescription ledger under your door: 'Thorne used odorless aconite five years ago and again tonight—his empty vial is in the dispensary vent. The bitter-almond powder was a second killer's work; check the conservatory stove and laundry alcove.'"
                        self._log_fog(ts_0845, life_zh, life_en)
                        banner_parts_zh.append(life_zh)
                        banner_parts_en.append(life_en)

            banner_zh = "\n\n".join(banner_parts_zh)
            banner_en = "\n\n".join(banner_parts_en)

            self.ws["day"] = next_day
            self.ws["phase"] = f"day{next_day}_morning"
            self.ws["clock_iso"] = ts_0900
            self.ws["slots_left"] = DAILY_SLOTS.get(next_day, 6)
            self.ws["player_room"] = "parlor"
            self.ws["actor_locations"] = dict(self.wt["rules"]["day2_morning_locations"])
            # Step MR virtual clock to 09:00 & expire all previous-day DEFERRED intents cleanly
            self.mr.advance_virtual_clock(ts_0900)
            self.arbiter.sweep_invalidated_and_expired(pool=self.pool, ws=self.ws)
            self._log_fog(ts_0900, banner_zh, banner_en)
            self._save_ws()
            return {
                "ok": True,
                "day": next_day,
                "days_remaining": days_left_after,
                "conservatory_unlocked": conservatory_just_unlocked,
                "thorns_roar_fired_tonight": roar_fired_tonight,
                "night1_track": self.ws.get("night1_track"),
                "two_way_entropy_shifts": entropy_shifts,
                "night_action_outcomes": night_action_outcomes,
                "banner": banner_en if is_en else banner_zh,
                "banner_zh": banner_zh,
                "banner_en": banner_en,
                "state": self.get_state(lang=lang),
            }

    def _evaluate_ending(self) -> None:
        trust = self.ws["jury_trust"]
        debts = self.ws["redaction_debts"]
        choice = self.ws.get("final_verdict_choice")
        variant = ""
        if self.ws.get("backfire_ending") or trust <= 0.30:
            code = variant = "END_04_BACKFIRE_PRISONER"
            title = "结局 IV · 巴顿副官的停权令"
            desc = (
                "暴风雪仍紧锁孤峰，大厅里的猜忌却先一步吞没了公证程序。\n\n"
                "联邦护送副官巴顿沉着脸收起你的公证铜印，依法暂停你的现场调查权，将你请入西偏厅静候第六日蒸汽除雪车开道，移交巡回法庭发落。书房座钟停在 22:30，五年前黑松矿难的血账与今夜三层真相一同被厚雪深埋。"
            )
        elif self.ws.get("act3_grace_exposed") and choice == "mercy_blackpen":
            code = variant = "END_01B_BLIZZARD_MERCY_SEAL"
            title = "结局 I-B · 暴雪封缄（公证黑笔隐藏道德结局）"
            desc = (
                "你揭开了灰石庄园最深的那一层真相：21:40 索恩下无臭乌头并砸钟、22:02 马库斯潜入窃遗嘱、22:15 老管家格蕾丝举起弟弟托马斯的第十三号矿灯牌亲手喂下氰化钾补刀，替五年前黑松矿难与海伦娜夫人完成了清算。\n\n"
                "索恩与马库斯已由巴顿副官依法收押，五年前倒签尸检的铁证与第十三号矿灯牌一并呈交塞伦港巡回法庭，恩师乔纳森·沃德的清名终得昭雪。而在地下酒窖摇曳的白烛前，你翻开皮面手账，对 22:15 那一页亲手落下了全剧最重、也最不可逆的一笔公证黑墨。\n\n"
                "第六日暴雪初霁，蒸汽除雪车鸣笛驶过吊桥。格蕾丝将黑纱折进怀里，回头深深望了沃德的门生一眼，独自走入白茫茫的晨雪。"
            )
        elif self.ws.get("act3_grace_exposed"):
            code = "END_01A_ABSOLUTE_LAW_CLEAR"
            variant = "END_01A_ABSOLUTE_LAW_CLEAR" if debts == 0 else "END_01A_BROKEN_SEAL_LAW"
            title = "结局 I-A · 零墨清源（绝对法治真结局）" if debts == 0 else "结局 I-A · 彻雪明法（绝对法治真结局）"
            desc = (
                "从索恩替伊芙琳错位顶罪的迷雾，到马库斯 22:08 仓皇离房的七分钟空窗，再到洗衣房第十三号矿灯牌暗扣里的氰化钾微粒——你没有停在任何一层看似圆满的答案前，而是将三层真相剥至见骨。\n\n"
                "地下酒窖里，格蕾丝平静放下全宅黄铜总匙，浅叹一声：「沃德先生教出的学生，果然没对任何有罪的人手软——包括我。」\n\n"
                "第六日蒸汽除雪车开道，索恩、马库斯与格蕾丝全盘移交塞伦港巡回法庭。五年前黑松三号井的血字真相与海伦娜夫人旧案重审归案，恩师乔纳森·沃德蒙受五年的不白之冤，终以绝对的程序正义彻彻底底昭雪。"
            )
        elif self.ws.get("day2_reckoning_done"):
            code = variant = "END_02_HALF_TRUTH_EXECUTIONER_WALKS"
            title = "结局 II · 螳螂与黄雀（次层留白结局）"
            desc = (
                "巴顿副官合上公证卷宗，将五年前的共犯索恩与马库斯一并锁押看管；五年前黑松矿难倒签尸检的黑幕水落石出，恩师乔纳森·沃德的冤屈亦得以昭雪。\n\n"
                "看押室里马库斯仍在嘶喊「22:08 离开书房时亚瑟明明还活着、根本没有苦杏仁味」，却已无人深究那消失的七分钟。第六日清晨雪霁，蒸汽除雪车驶过吊桥押走两名罪犯；地下洗衣房暗龛前，老管家格蕾丝安静摘下系着黑纱的第十三号黄铜矿灯牌揣入怀中，迎着晨雪独自离开了灰石庄园。"
            )
        elif self.ws.get("surface_case_closed") and self.ws.get("act1_victor_broken"):
            code = variant = "END_03A_FALSE_CLOSURE_FALLGUY"
            title = "结局 III-A · 顺水推舟（表层假结局 · 顶罪陷阱）"
            desc = (
                "你采信了索恩在看押室里爽快签下的全罪认供书，向巴顿副官呈交了表面天衣无缝的结案卷宗。第六日除雪车进山，索恩冷笑着随法警押赴塞伦港，似乎一切早已盖棺定论。\n\n"
                "【七日后 · 塞伦港法医部急电】\n"
                "「复检异常：索恩行囊与药房通风口空瓶仅检出无臭苦乌头碱；亚瑟·灰石胃内容物却系高纯洗银版氰化钾，致死时刻晚于 22:00。索恩宁可独自走上绞架，究竟在替谁顶下这桩死罪？」\n\n"
                "（提示：可回滚存档或重新开局，拒绝草草封卷，深挖茶杯苦杏仁与无臭乌头的矛盾！）"
            )
        elif self.ws.get("act1_victor_broken"):
            code = variant = "END_03_ESCAPED_FINISHER"
            title = "结局 III-B · 锁住替罪者，放跑真凶"
            desc = (
                "第六日清晨八时，蒸汽除雪车轰鸣驶过石拱吊桥。\n\n"
                "巴顿副官只押走了下乌头砸钟并主动揽罪的私人医生索恩；偷走新遗嘱并烧毁底片的马库斯体面离山，而在 22:15 真正举起第十三号矿灯牌亲手喂下氰化钾的静默执刑人，也在晨雪中隐去了全部行迹。"
            )
        else:
            code = variant = "END_05_BLIZZARD_COLD_CASE"
            title = "结局 V · 五日雪霁，悬案封存"
            desc = (
                "第六日清晨八时，蒸汽除雪车终于破雪驶过石拱吊桥。\n\n"
                "整整五日暴雪孤宅调查过去，仍无闭合铁证呈交巴顿副官。巡回法庭车队接管庄园，亚瑟·灰石之死暂按「22:30 突发心衰」封存归档；所有涉案之人各自走入晨雾，五年前黑松矿难的血字真相与恩师沃德的冤屈再度被厚雪深埋。"
            )
        self.ws["ending_code"] = code
        self.ws["ending_detail"] = {"code": code, "variant": variant, "title": title, "summary": desc}

    def _close_pool_only(self) -> None:
        self._close_pool_safely()

    def snapshot(self, name: str, lang: str = "zh") -> dict[str, Any]:
        with self.lock:
            res = self.snapshot_store.create_snapshot(
                name,
                flush_fn=self._save_ws,
                close_pool_fn=self._close_pool_only,
                open_pool_fn=self._open_pool,
            )
            return {
                "ok": True,
                "snapshot": res["snapshot"],
                "latency_ms": res["latency_ms"],
                "manifest_file_count": res["manifest_file_count"],
                "state": self.get_state(lang=lang),
            }

    def rollback(self, name: str, lang: str = "zh") -> dict[str, Any]:
        is_en = norm_lang(lang) == "en"
        with self.lock:
            def _before_swap() -> None:
                self.state_epoch += 1
                self._drain_bg_queue()

            def _reload() -> None:
                self.ws = json.loads((self.run_dir / "world_state.json").read_text(encoding="utf-8"))
                if not self.mr.load_state(self.run_dir / "mr_state.json"):
                    self.mr.reset(self.ws.get("clock_iso", "2026-01-10T23:15:00Z"))
                self.arbiter.arbiter_log = list(self.ws.get("arbiter_log") or [])[-64:]
                self.pending_toasts.clear()

            res = self.snapshot_store.restore_snapshot(
                name,
                on_before_swap=_before_swap,
                close_pool_fn=self._close_pool_only,
                reload_state_fn=_reload,
                open_pool_fn=self._open_pool,
            )
            if not res.get("ok"):
                if res.get("reason") == "not_found":
                    return {"ok": False, "error": f"Snapshot not found: {name}" if is_en else f"未找到存档：{name}"}
                return {"ok": False, "error": f"Snapshot integrity check failed ({res.get('reason')})"}
            return {
                "ok": True,
                "rolled_back_to": name,
                "state_epoch": self.state_epoch,
                "latency_ms": res["latency_ms"],
                "state": self.get_state(lang=lang),
            }

    def get_xray(self, as_of: str | None = None, lang: str = "zh") -> dict[str, Any]:
        lang = norm_lang(lang)
        is_en = lang == "en"
        with self.lock:
            shards: dict[str, Any] = {}
            for aid in sorted(ACTORS_META.keys()):
                uid = f"{TENANT_PREFIX}::{aid}"
                with self.pool.lease(uid) as svc:
                    all_raw = list(svc.runtime.store.blocks)
                    all_forgotten = {tid for b in all_raw for tid in (getattr(b, "forgets", []) or [])}
                    if as_of:
                        vis_raw = [b for b in all_raw if (b.timestamp or "") <= as_of]
                        vis_ids = {b.global_id for b in vis_raw}
                    else:
                        vis_raw = all_raw
                        vis_ids = None
                    sbs = [serialize_stored_sb(b, include_superseded_prefix=True, visible_ids=vis_ids) for b in vis_raw]
                    for sb in sbs:
                        if sb["global_id"] in all_forgotten:
                            sb["lifecycle"] = "archived"
                            sb["text"] = "[REDACTED]（已依法涂黑永久擦除，历史回溯亦不可恢复）"
                    if is_en:
                        sbs = [translate_xray_block_en(sb) for sb in sbs]
                active = [b for b in sbs if b["lifecycle"] == "active"]
                archived = [b for b in sbs if b["lifecycle"] != "active"]
                shards[aid] = {
                    "name": self._actor_name(aid, lang),
                    "location": self.ws["actor_locations"].get(aid),
                    "defense_tier": self.ws["npc_defense_tier"].get(aid, "N/A"),
                    "total_blocks": len(sbs),
                    "active_block_count": len(active),
                    "archived_block_count": len(archived),
                    "updates_edges": [[b["global_id"], t] for b in sbs for t in b["updates"]],
                    "conflict_pairs": [[b["global_id"], t] for b in sbs for t in b["contradicts"]],
                    "forget_tombstones": [{"tombstone_id": b["global_id"], "forgets": b["forgets"], "text": b["text"]} for b in sbs if b["forgets"]],
                    "after_chains": [[p, b["global_id"]] for b in sbs for p in b["after"]],
                    "active_blocks": active,
                    "archived_blocks": archived,
                }
            return {
                "ok": True,
                "lang": lang,
                "as_of": as_of or self.ws["clock_iso"],
                "encoder_id": self.encoder_id,
                "night1_track": self.ws["night1_track"],
                "state_epoch": self.state_epoch,
                "world_evidence_states": {
                    "cloakroom_trunk_state": self.ws["cloakroom_trunk_state"],
                    "cloakroom_trunk_cause": self.ws.get("cloakroom_trunk_cause"),
                    "negatives_state": self.ws["negatives_state"],
                    "negatives_burnt_cause": self.ws.get("negatives_burnt_cause"),
                    "evelyn_pressure_escalated": self.ws["evelyn_pressure_escalated"],
                },
                "shards": shards,
                "mr_monitor": self.mr.get_monitor_payload(as_of=as_of),
                "arbiter_log": self.arbiter.arbiter_log[-64:],
            }


def make_handler(engine: LiveMRMemGameEngine):
    class V5Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: Any) -> None:
            pass

        def _send_json(self, obj: dict[str, Any], status: int = 200) -> None:
            raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def _read_body(self) -> dict[str, Any]:
            n = int(self.headers.get("Content-Length", "0") or 0)
            if n <= 0:
                return {}
            return json.loads(self.rfile.read(n).decode("utf-8"))

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            qs = parse_qs(parsed.query)
            lang = norm_lang((qs.get("lang") or ["zh"])[0])
            if path == "/favicon.ico":
                self.send_response(204)
                self.end_headers()
                return
            if path in ("/", "/index.html"):
                html_path = V5_DIR / "index.html"
                raw = html_path.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
                return
            if path.startswith("/assets/"):
                fname = Path(path).name
                fpath = ASSETS_DIR / fname
                if fpath.exists() and fpath.is_file():
                    ctype = mimetypes.guess_type(str(fpath))[0] or "application/octet-stream"
                    raw = fpath.read_bytes()
                    self.send_response(200)
                    self.send_header("Content-Type", ctype)
                    self.send_header("Content-Length", str(len(raw)))
                    self.end_headers()
                    self.wfile.write(raw)
                    return
                self.send_error(404, "Asset not found")
                return
            if path == "/api/state":
                self._send_json(engine.get_state(lang=lang))
                return
            if path == "/api/toasts":
                self._send_json(engine.poll_toasts(lang=lang))
                return
            if path == "/api/xray":
                as_of = (qs.get("as_of") or [None])[0]
                self._send_json(engine.get_xray(as_of=as_of, lang=lang))
                return
            if path.startswith("/api/actor/") and path.endswith("/context"):
                parts = [p for p in path.split("/") if p]
                if len(parts) == 4:
                    q = (qs.get("q") or [""])[0]
                    self._send_json(engine.get_actor_subagent_context(parts[2], query=q, lang=lang))
                    return
            self.send_error(404, "Not found")

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            qs = parse_qs(parsed.query)
            try:
                body = self._read_body()
                if not isinstance(body, dict):
                    self._send_json({"ok": False, "error": "Request body must be a JSON object"}, status=400)
                    return
            except Exception as exc:
                self._send_json({"ok": False, "error": f"Invalid JSON body: {exc}"}, status=400)
                return
            lang = norm_lang(body.get("lang") or (qs.get("lang") or ["zh"])[0])
            try:
                if path == "/api/reset":
                    self._send_json(engine.reset_game(lang=lang))
                elif path == "/api/move":
                    self._send_json(engine.move_player(body.get("room", "study"), lang=lang))
                elif path == "/api/stakeout":
                    self._send_json(engine.stakeout(body.get("room"), lang=lang))
                elif path == "/api/relay-claim":
                    if "actor" not in body or "claim_id" not in body:
                        self._send_json({"ok": False, "error": "Missing required fields: actor, claim_id"}, status=400)
                        return
                    self._send_json(engine.relay_claim(body["actor"], body["claim_id"], lang=lang))
                elif path == "/api/inspect":
                    if not all(k in body for k in ("target", "zone", "method")):
                        self._send_json({"ok": False, "error": "Missing required fields: target, zone, method"}, status=400)
                        return
                    self._send_json(engine.inspect(body["target"], body["zone"], body["method"], lang=lang))
                elif path == "/api/talk":
                    if "actor" not in body:
                        self._send_json({"ok": False, "error": "Missing required field: actor"}, status=400)
                        return
                    self._send_json(engine.talk(body["actor"], body.get("utterance", ""), bool(body.get("spend_slot", False)), lang=lang))
                elif path == "/api/press-claim":
                    if not all(k in body for k in ("actor", "claim_a", "claim_b")):
                        self._send_json({"ok": False, "error": "Missing required fields: actor, claim_a, claim_b"}, status=400)
                        return
                    self._send_json(engine.press_claim(body["actor"], body["claim_a"], body["claim_b"], lang=lang))
                elif path == "/api/redact-deal":
                    if "actor" not in body:
                        self._send_json({"ok": False, "error": "Missing required field: actor"}, status=400)
                        return
                    self._send_json(engine.redact_deal(body["actor"], bool(body.get("spend_slot", True)), lang=lang))
                elif path == "/api/unseal-fraud":
                    self._send_json(engine.unseal_fraud(body.get("actor", "marcus"), body.get("evidence_claims") or [], lang=lang))
                elif path == "/api/adjudicate":
                    if "stage" not in body:
                        self._send_json({"ok": False, "error": "Missing required field: stage"}, status=400)
                        return
                    self._send_json(engine.adjudicate_stage(body["stage"], body.get("pairs") or [], body.get("accused", ""), lang=lang))
                elif path == "/api/close-surface-case":
                    self._send_json(engine.close_surface_case(lang=lang))
                elif path == "/api/final-verdict":
                    if "choice" not in body:
                        self._send_json({"ok": False, "error": "Missing required field: choice"}, status=400)
                        return
                    self._send_json(engine.final_verdict(str(body.get("choice", "")), lang=lang))
                elif path == "/api/advance-night":
                    adv_res = engine.advance_night(lang=lang, night_actions=body.get("night_actions"))
                    self._send_json(adv_res, status=400 if adv_res.get("code") == "INVALID_NIGHT_ACTIONS" else 200)
                elif path.startswith("/api/actor/") and path.endswith("/submit-turn"):
                    parts = [p for p in path.split("/") if p]
                    if len(parts) == 4:
                        if not body.get("player_utterance") or not isinstance(body.get("actor_response"), dict):
                            self._send_json(
                                {"ok": False, "error": "Missing required fields: player_utterance (non-empty str) and actor_response (JSON object)"},
                                status=400,
                            )
                            return
                        self._send_json(
                            engine.submit_actor_turn(
                                parts[2],
                                str(body.get("player_utterance", "")),
                                body.get("actor_response") or {},
                                bool(body.get("spend_slot", False)),
                                lang=lang,
                            )
                        )
                    else:
                        self.send_error(404, "Not found")
                elif path == "/api/snapshot":
                    self._send_json(engine.snapshot(body.get("name", "snap_1"), lang=lang))
                elif path == "/api/rollback":
                    self._send_json(engine.rollback(body.get("name", "snap_1"), lang=lang))
                elif path == "/api/notes":
                    with engine.lock:
                        engine.ws["player_notes"] = str(body.get("notes", ""))
                        engine._save_ws()
                    self._send_json({"ok": True})
                elif path == "/api/config/llm":
                    with engine.lock:
                        engine.llm_config["enabled"] = bool(body.get("enabled", False))
                        if body.get("base_url"):
                            engine.llm_config["base_url"] = str(body["base_url"])
                        if body.get("model"):
                            engine.llm_config["model"] = str(body["model"])
                    self._send_json({"ok": True, "llm_config": engine.llm_config})
                else:
                    self.send_error(404, "Not found")
            except (KeyError, TypeError, ValueError) as exc:
                self._send_json({"ok": False, "error": f"Bad request: {exc}"}, status=400)
            except Exception as exc:
                self._send_json({"ok": False, "error": f"Server error: {exc}"}, status=500)

    return V5Handler


def main() -> None:
    parser = argparse.ArgumentParser(description="Greystone Manor V5 Hybrid Dual-Mode Real MR-Mem Server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--run-dir", default=str(DEFAULT_RUN_DIR))
    parser.add_argument("--mrmem-repo", default=str(DEFAULT_MRMEM_REPO))
    parser.add_argument("--mr-repo", default=str(DEFAULT_MR_REPO))
    parser.add_argument("--bge-dir", default=None)
    args = parser.parse_args()

    engine = LiveMRMemGameEngine(Path(args.run_dir), Path(args.mrmem_repo), args.bge_dir, mr_repo=Path(args.mr_repo))
    srv = ThreadingHTTPServer((args.host, args.port), make_handler(engine))
    print(f"Greystone Manor V5 Hybrid Dual-Mode Server running at http://{args.host}:{args.port} (encoder={engine.encoder_id})", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        engine._close_pool_safely()


if __name__ == "__main__":
    main()
