#!/usr/bin/env python3
"""In-process Mind-Runtime (MR) Cognitive Bridge for Greystone Manor v0.2.

Mounts upstream `Mind-Runtime` read-only in library mode (zero upstream edits,
zero background HTTP daemons, zero wall-clock drift):
  - `PersonaProfile` (schema v2) + `BehavioralDisposition` + `AffectiveDimensionProfile`
  - `DynamicsEngine` (D7.3 ContinuousReturnToBaseline + D7.4 Accumulator/EventOnly + D7.5 Coupling)
  - `SalienceThresholdPolicy` (H1 FAST_ONLY vs H3 SLOW_ACCEPT vs H6 no-evidence prohibition)
  - `SemanticAppraisalProducer` (ADR-0019-R4 trusted_evidence_pool validation + 0-retry LLM -> TYPED_MAPPING fallback)
  - `DeterministicIntentEngine` + `IntentLifecycleService(InMemoryIntentBackend)` + `IntentScheduler`
  - `DeterministicExpressionGuardChain` (1920s blizzard era + anti-repetition)

All timestamps consume the action-stepped virtual `GameClock` (`delta = 0` while idle).
Full 6-actor MR state serializes cleanly into `mr_state.json` for crash-safe atomic snapshot/rollback.
"""
from __future__ import annotations

import importlib.metadata as _im
import json
import os
import re
import sys
import urllib.request
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

PACK_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PERSONAS_PATH = PACK_ROOT / "cartridge" / "borrowed_clock_mr_personas_v3.json"
RUNTIME_ID = "greystone-mr-v02"


class _LocalMindRuntimeDist(_im.Distribution):
    """Standard importlib.metadata Distribution backed by a local read-only checkout."""

    def __init__(self, version_str: str) -> None:
        self._version_str = version_str

    def read_text(self, filename: str) -> str | None:
        if filename == "METADATA":
            return f"Metadata-Version: 2.1\nName: mind-runtime\nVersion: {self._version_str}\n"
        return None

    def locate_file(self, path: Any) -> Any:
        return Path(path)


class _LocalMindRuntimeFinder(_im.DistributionFinder):
    def __init__(self, version_str: str) -> None:
        self._dist = _LocalMindRuntimeDist(version_str)

    def find_distributions(self, context: _im.DistributionFinder.Context | None = None) -> Any:
        name = getattr(context, "name", None) if context is not None else None
        if name is None or str(name).lower().replace("_", "-") == "mind-runtime":
            return [self._dist]
        return []


def _ensure_mind_runtime_metadata(repo: Path) -> None:
    try:
        _im.version("mind-runtime")
        return
    except _im.PackageNotFoundError:
        pass
    ver = "0.3.4"
    pyproj = repo / "pyproject.toml"
    if pyproj.exists():
        m = re.search(r'(?m)^version\s*=\s*"([^"]+)"', pyproj.read_text(encoding="utf-8"))
        if m:
            ver = m.group(1)
    if not any(isinstance(f, _LocalMindRuntimeFinder) for f in sys.meta_path):
        sys.meta_path.append(_LocalMindRuntimeFinder(ver))


def detect_mind_runtime_repo(explicit: str | None = None) -> Path:
    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit))
    env_repo = os.environ.get("MIND_RUNTIME_REPO")
    if env_repo:
        candidates.append(Path(env_repo))
    candidates.extend([
        PACK_ROOT / "vendor" / "Mind-Runtime",
        PACK_ROOT.parent / "Mind-Runtime",
        Path(r"D:\repos\Mind-Runtime"),
    ])
    for c in candidates:
        if (c / "src" / "mind_runtime").exists():
            return c.resolve()
    return candidates[0].resolve() if candidates else (PACK_ROOT.parent / "Mind-Runtime")


def ensure_mind_runtime_imported(mr_repo: Path | None = None) -> Path:
    repo = detect_mind_runtime_repo(str(mr_repo) if mr_repo else None)
    _ensure_mind_runtime_metadata(repo)
    src = str(repo / "src")
    if src not in sys.path:
        sys.path.insert(0, src)
    return repo


def parse_utc_iso(iso_str: str) -> datetime:
    s = (iso_str or "2026-01-10T23:15:00Z").strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


class VirtualGameClock:
    """Action-stepped virtual clock injected into Mind-Runtime (zero wall-clock drift)."""

    def __init__(self, initial_iso: str = "2026-01-10T23:15:00Z") -> None:
        self._now = parse_utc_iso(initial_iso)

    def now(self) -> datetime:
        return self._now

    def sync_iso(self, iso_str: str) -> timedelta:
        target = parse_utc_iso(iso_str)
        delta = target - self._now
        if delta < timedelta(0):
            # Rollback or reset syncs clock cleanly without negative elapsed time
            self._now = target
            return timedelta(0)
        self._now = target
        return delta

    def set_iso(self, iso_str: str) -> None:
        self._now = parse_utc_iso(iso_str)


def lint_personas_cartridge(
    personas_data: dict[str, Any],
    mr_repo: Path | None = None,
) -> list[str]:
    """Validate MR persona cartridge against Mind-Runtime contracts and v0.2 invariants."""
    ensure_mind_runtime_imported(mr_repo)
    from mind_runtime.contracts import (
        AffectiveDimensionProfile,
        BehavioralDisposition,
        ReconsiderationPolicy,
    )
    from mind_runtime.dynamics.persona import PersonaProfile
    from mind_runtime.intents.engine import IntentRule

    violations: list[str] = []
    expected_actors = {"victor", "clara", "oliver", "evelyn", "grace", "marcus"}
    actors = personas_data.get("actors") or {}
    if set(actors.keys()) != expected_actors:
        violations.append(f"actor keys mismatch: {sorted(actors.keys())}")
        return violations

    for aid, cfg in actors.items():
        try:
            bd = BehavioralDisposition(**cfg["behavioral_disposition"])
            dims = tuple(
                AffectiveDimensionProfile(
                    dimension=d["dimension"],
                    baseline=float(d["baseline"]),
                    initial_value=float(d["initial_value"]),
                    sensitivity=float(d["sensitivity"]),
                    recovery_rate=float(d["recovery_rate"]),
                    ceiling=float(d["ceiling"]),
                    floor=float(d["floor"]),
                    growth_profile=tuple((k, float(v)) for k, v in d.get("growth_profile") or []),
                    coupling_profile=tuple((k, float(v)) for k, v in d.get("coupling_profile") or []),
                )
                for d in cfg["dimensions"]
            )
            for d in cfg["dimensions"]:
                if not str(d["dimension"]).startswith("agent."):
                    violations.append(f"{aid}: dimension {d['dimension']} must start with 'agent.'")
                if d.get("tier") not in ("fast", "slow"):
                    violations.append(f"{aid}: dimension {d['dimension']} invalid tier {d.get('tier')}")
                if d.get("policy") not in ("continuous_return_to_baseline", "accumulator", "event_only"):
                    violations.append(f"{aid}: dimension {d['dimension']} invalid policy {d.get('policy')}")
            PersonaProfile(
                persona_id=cfg["persona_id"],
                dimensions=dims,
                version=int(cfg.get("version", 1)),
                behavioral_disposition=bd,
                schema_version=2,
            )
            for r in cfg.get("intent_rules") or []:
                exp_min = r.get("expires_after_minutes")
                if exp_min is None or float(exp_min) <= 0:
                    violations.append(f"{aid}/{r.get('rule_id')}: expires_after_minutes must be finite and > 0")
                    continue
                IntentRule(
                    rule_id=r["rule_id"],
                    kind=r["kind"],
                    base_strength=float(r["base_strength"]),
                    dimension_weights=tuple((k, float(v)) for k, v in r.get("dimension_weights") or []),
                    event_kind=r.get("event_kind"),
                    event_bonus=float(r.get("event_bonus", 0.0)),
                    minimum_strength=float(r["minimum_strength"]),
                    due_at_attribute=None,
                    expires_after=timedelta(minutes=float(exp_min)),
                    reconsideration_policy=ReconsiderationPolicy(r["reconsideration_policy"]),
                )
        except Exception as exc:
            violations.append(f"{aid}: contract validation error: {exc}")
    return violations


# -------------------- Deterministic + Ambiguity-Gated LLM Appraisal --------------------

_FLATTERY_KW = (
    "夸", "佩服", "优雅", "体面", "信任您", "好人", "您真", "通情达理", "辛苦", "漂亮", "喝杯茶", "寒暄",
    "admire", "flatter", "kind", "trust you", "respect", "lovely", "charming", "wonderful", "pleasant",
)
_THREAT_TRUNK_KW = (
    "画箱", "衣帽间", "氰化钾", "瓶签", "壁炉", "底片", "暗盒", "胶卷", "火漆", "22:00", "22:10", "炭炉", "灰堆",
    "trunk", "cloakroom", "cyanide", "label", "hearth", "negative", "canister", "film", "wax", "stove", "ash",
)
_FORENSIC_VICTOR_KW = (
    "苦杏仁", "白粉", "氰化", "座钟", "砸", "玻璃", "划痕", "指针", "乌头", "药瓶", "通风口", "冷茶",
    "almond", "powder", "cyanide", "clock", "smash", "glass", "scratch", "hands", "aconite", "vial", "vent", "cold tea",
)
_MOTIVE_KW = (
    "酒馆", "老橡木", "辛迪加", "本票", "赌债", "矿难", "倒签", "尸检", "红酒", "波尔多", "搬走",
    "tavern", "old oak", "syndicate", "promissory", "gambling", "mine", "backdated", "autopsy", "bordeaux",
)
_TRUST_EVELYN_KW = (
    "时间差", "21:40", "不知情", "误判", "误会", "澄清", "画箱", "栽赃", "袖口", "海伦娜",
    "timing", "misjudg", "misunderstand", "clear", "trunk", "frame", "tamper", "cuff", "helena",
)
_MINE_GRACE_KW = (
    "矿灯", "十三", "托马斯", "沃德", "海伦娜", "乌头", "药瓶", "矿难", "苦杏仁",
    "lamp", "tag", "13", "thomas", "ward", "helena", "aconite", "vial", "mine", "almond",
)


@dataclass(frozen=True)
class ClassifiedSignal:
    event_kind: str
    meanings: tuple[str, ...]
    valence: str
    relationship_relevance: str
    salience: float
    confidence: float
    ambiguity_score: float
    evidence_refs: tuple[str, ...]
    impulses: tuple[tuple[str, float], ...]  # (dimension, raw_delta)


class DeterministicRuleAppraisalModel:
    """Implements Mind-Runtime SemanticAppraisalModelPort deterministically (history-aware)."""

    def __init__(self, signal: ClassifiedSignal) -> None:
        self._signal = signal

    def propose(
        self,
        *,
        candidate: Any,
        context: Any,
        trusted_evidence_pool: tuple[str, ...],
    ) -> Any:
        from mind_runtime.contracts.appraisal import AppraisalModelProposal
        from mind_runtime.contracts.historical import HistoricalContextBundle

        pool_set = set(trusted_evidence_pool)
        grounded_refs = list(r for r in self._signal.evidence_refs if r in pool_set)
        meanings = list(self._signal.meanings)
        salience = float(self._signal.salience)

        # Read real HistoricalContextBundle pattern summaries (DECISION-030)
        history = getattr(context, "history", None)
        if isinstance(history, HistoricalContextBundle):
            for summary in history.pattern_summaries:
                if summary.match_count >= 2:
                    if self._signal.event_kind == "unbacked_flattery":
                        if "repeated_flattery_fatigue" not in meanings:
                            meanings.append("repeated_flattery_fatigue")
                        # Keep grounded_refs EMPTY for unbacked flattery so H6 holds!
                    elif grounded_refs:
                        if "recurring_probe_pattern" not in meanings:
                            meanings.append("recurring_probe_pattern")
                        salience = min(1.0, salience + 0.05)
                        for mref in summary.matched_refs:
                            if mref in pool_set and mref not in grounded_refs:
                                grounded_refs.append(mref)

        return AppraisalModelProposal(
            meanings=tuple(meanings),
            valence=self._signal.valence,
            relationship_relevance=self._signal.relationship_relevance,
            salience=salience,
            appraisal_confidence=self._signal.confidence,
            supporting_evidence_refs=tuple(grounded_refs),
        )


class MRMemHistoricalContextProvider:
    """Read-only HistoricalContextProvider backed by one actor's isolated MR-Mem shard."""

    def __init__(
        self,
        *,
        actor_id: str,
        active_blocks: list[dict[str, Any]],
        event_history: list[dict[str, Any]],
        now_dt: datetime,
    ) -> None:
        self._actor_id = actor_id
        self._active_blocks = active_blocks
        self._event_history = event_history
        self._now_dt = now_dt

    def query(self, query: Any) -> Any:
        from mind_runtime.contracts import (
            HistoricalContextBundle,
            HistoricalContextItem,
            PatternMatchSummary,
        )

        scope = query.scope
        origin = query.origin_runtime_id
        episodes: list[HistoricalContextItem] = []
        stable_facts: list[HistoricalContextItem] = []
        rel_events: list[HistoricalContextItem] = []
        source_refs: list[str] = []

        for b in self._active_blocks[-10:]:
            if b.get("lifecycle", "active") != "active":
                continue
            gid = str(b.get("global_id") or "")
            if not gid:
                continue
            txt = str(b.get("text") or "").strip() or gid
            facets = set(b.get("facets") or [])
            item = HistoricalContextItem(
                item_id=f"hist-{self._actor_id}-{gid}",
                scope=scope,
                external_id=gid,
                kind="memory_sb",
                proposition=txt[:180],
                source_refs=(gid,),
                confidence=0.9,
                relevance_hint=0.8 if b.get("standing") else 0.6,
            )
            source_refs.append(gid)
            if b.get("standing") or (facets & {"红笔指证", "双时态修正", "转述证词", "封口契约", "现行抓获"}):
                stable_facts.append(item)
            else:
                episodes.append(item)

        pattern_summaries: list[PatternMatchSummary] = []
        for pq in query.pattern_queries:
            matched_ev = [e for e in self._event_history if e.get("event_kind") == pq.signature]
            count = len(matched_ev)
            mrefs: list[str] = []
            for e in matched_ev:
                for r in (e.get("evidence_refs") or []):
                    if r in source_refs and r not in mrefs:
                        mrefs.append(r)
            first_dt = parse_utc_iso(matched_ev[0]["at"]) if matched_ev else None
            last_dt = parse_utc_iso(matched_ev[-1]["at"]) if matched_ev else None
            pattern_summaries.append(
                PatternMatchSummary(
                    summary_id=f"pat-{self._actor_id}-{pq.signature}",
                    scope=scope,
                    origin_runtime_id=origin,
                    match_count=count,
                    first_seen_at=first_dt,
                    last_seen_at=last_dt,
                    matched_refs=tuple(mrefs[:4]),
                    confidence=0.85 if count > 0 else 0.5,
                )
            )

        return HistoricalContextBundle(
            bundle_id=f"hbundle-{query.query_id}",
            scope=scope,
            origin_runtime_id=origin,
            episodes=tuple(episodes[-4:]),
            stable_facts=tuple(stable_facts[-4:]),
            relationship_events=tuple(rel_events[-4:]),
            pattern_summaries=tuple(pattern_summaries),
            source_refs=tuple(dict.fromkeys(source_refs))[:8],
            provider_trace=f"mrmem_shard:{self._actor_id}",
        )


class LocalLLMAppraisalModel:
    """Bounded local OpenAI-compatible/Ollama appraisal estimator (strictly localhost)."""

    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        utterance: str,
        actor: str,
        timeout_s: float = 8.0,
        custom_proposer: Any | None = None,
    ) -> None:
        self._base_url = base_url
        self._model = model
        self._utterance = utterance
        self._actor = actor
        self._timeout_s = timeout_s
        self._custom_proposer = custom_proposer
        self.last_raw_refs: tuple[str, ...] = ()

    def propose(
        self,
        *,
        candidate: Any,
        context: Any,
        trusted_evidence_pool: tuple[str, ...],
    ) -> Any:
        from mind_runtime.contracts.appraisal import AppraisalModelProposal

        if self._custom_proposer is not None:
            prop = self._custom_proposer(
                candidate=candidate,
                context=context,
                trusted_evidence_pool=trusted_evidence_pool,
            )
            self.last_raw_refs = tuple(getattr(prop, "supporting_evidence_refs", ()) or ())
            return prop

        url = (self._base_url or "").strip()
        if not (url.startswith("http://127.0.0.1") or url.startswith("http://localhost")):
            raise ValueError("local-only LLM URL required")

        schema_hint = (
            "Return strictly ONE JSON object with keys: "
            "meanings (non-empty list of short strings), valence ('negative'|'neutral'|'positive'), "
            "relationship_relevance (short string), salience (float 0.0-1.0), "
            "appraisal_confidence (float 0.0-1.0), supporting_evidence_refs (list of IDs strictly chosen from trusted_evidence_pool; empty list if unbacked)."
        )
        payload = {
            "model": self._model,
            "temperature": 0.2,
            "max_tokens": 140,
            "messages": [
                {"role": "system", "content": schema_hint},
                {
                    "role": "user",
                    "content": json.dumps(
                        {
                            "actor": self._actor,
                            "event_kind": candidate.kind,
                            "utterance": self._utterance,
                            "trusted_evidence_pool": list(trusted_evidence_pool),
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
        with urllib.request.urlopen(req, timeout=self._timeout_s) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        txt = str(data["choices"][0]["message"]["content"])
        s, e = txt.find("{"), txt.rfind("}")
        if s == -1 or e <= s:
            raise ValueError("LLM appraisal output lacks JSON object")
        parsed = json.loads(txt[s : e + 1])
        refs = tuple(str(x) for x in (parsed.get("supporting_evidence_refs") or []))
        self.last_raw_refs = refs
        return AppraisalModelProposal(
            meanings=tuple(str(x) for x in (parsed.get("meanings") or ["ambiguous_probe"])),
            valence=str(parsed.get("valence") or "neutral"),
            relationship_relevance=str(parsed.get("relationship_relevance") or "investigative"),
            salience=float(parsed["salience"]) if parsed.get("salience") is not None else None,
            appraisal_confidence=float(parsed.get("appraisal_confidence", 0.5)),
            supporting_evidence_refs=refs,
        )


def _select_active_sb_refs(
    active_blocks: list[dict[str, Any]],
    prefer_facets: tuple[str, ...] = (),
    prefer_terms: tuple[str, ...] = (),
    limit: int = 2,
) -> tuple[str, ...]:
    """Select grounded active SB global_ids exclusively from this actor's own shard."""
    scored: list[tuple[int, str]] = []
    for b in active_blocks:
        if b.get("lifecycle", "active") != "active":
            continue
        gid = str(b.get("global_id") or "")
        if not gid:
            continue
        facets = set(b.get("facets") or [])
        txt = str(b.get("text") or "").lower()
        score = 0
        if prefer_facets and (facets & set(prefer_facets)):
            score += 3
        if prefer_terms and any(t.lower() in txt for t in prefer_terms):
            score += 2
        if b.get("standing"):
            score += 1
        scored.append((score, gid))
    scored.sort(key=lambda x: (-x[0], x[1]))
    top = [gid for sc, gid in scored if sc > 0][:limit]
    if not top and scored:
        top = [scored[-1][1]]
    return tuple(top)


class ActorMRInstance:
    """Isolated per-actor Mind-Runtime cognitive instance (in-process)."""

    def __init__(
        self,
        actor_id: str,
        cfg: dict[str, Any],
        homeostasis_cfg: dict[str, Any],
        clock: VirtualGameClock,
        max_reconsiderations: int = 3,
    ) -> None:
        from mind_runtime.contracts import (
            AffectiveDimensionProfile,
            BehavioralDisposition,
            ReconsiderationPolicy,
            Scope,
            ScopeDomain,
        )
        from mind_runtime.dynamics.engine import DynamicsEngine
        from mind_runtime.dynamics.persona import PersonaProfile
        from mind_runtime.dynamics.policies import (
            AccumulatorPolicy,
            ContinuousReturnToBaselinePolicy,
            EventOnlyPolicy,
        )
        from mind_runtime.homeostasis.policy import (
            FixedSalienceThresholdConfig,
            SalienceThresholdPolicy,
        )
        from mind_runtime.intents.engine import DeterministicIntentEngine, IntentRule
        from mind_runtime.intents.lifecycle import IntentLifecycleService
        from mind_runtime.intents.persistence import InMemoryIntentBackend
        from mind_runtime.intents.scheduler import IntentScheduler
        from mind_runtime.surface.adapter import SurfaceProductionAdapter
        from mind_runtime.surface.recipe import ALL_DECLARED_DYNAMICS_ROOTS, candidate_recipe

        self.actor_id = actor_id
        self.cfg = cfg
        self.clock = clock
        self.max_reconsiderations = int(max_reconsiderations)
        self.scope = Scope(
            domain=ScopeDomain.AGENT,
            agent_id=actor_id,
            persona_id=cfg["persona_id"],
        )
        self.disposition = BehavioralDisposition(**cfg["behavioral_disposition"])
        self.dim_tiers: dict[str, str] = {}
        self.dim_policies: dict[str, Any] = {}
        policy_map = {
            "continuous_return_to_baseline": ContinuousReturnToBaselinePolicy(),
            "accumulator": AccumulatorPolicy(),
            "event_only": EventOnlyPolicy(),
        }
        dim_profiles = []
        declared_dim_names: set[str] = set()
        for d in cfg["dimensions"]:
            dim = d["dimension"]
            declared_dim_names.add(dim)
            self.dim_tiers[dim] = d["tier"]
            self.dim_policies[dim] = policy_map[d["policy"]]
            dim_profiles.append(
                AffectiveDimensionProfile(
                    dimension=dim,
                    baseline=float(d["baseline"]),
                    initial_value=float(d["initial_value"]),
                    sensitivity=float(d["sensitivity"]),
                    recovery_rate=float(d["recovery_rate"]),
                    ceiling=float(d["ceiling"]),
                    floor=float(d["floor"]),
                    growth_profile=tuple((k, float(v)) for k, v in d.get("growth_profile") or []),
                    coupling_profile=tuple((k, float(v)) for k, v in d.get("coupling_profile") or []),
                )
            )
        # Mount canonical ADR-0031 Surface roots (`agent.affect.*`) directly on PersonaProfile
        self.surface_roots: tuple[str, ...] = tuple(ALL_DECLARED_DYNAMICS_ROOTS)
        for sroot in self.surface_roots:
            if sroot not in declared_dim_names:
                self.dim_tiers[sroot] = "surface_root"
                self.dim_policies[sroot] = ContinuousReturnToBaselinePolicy()
                dim_profiles.append(
                    AffectiveDimensionProfile(
                        dimension=sroot,
                        baseline=0.25,
                        initial_value=0.25,
                        sensitivity=0.8,
                        recovery_rate=0.0004,
                        ceiling=1.0,
                        floor=0.0,
                        growth_profile=(),
                        coupling_profile=(),
                    )
                )
        self.persona = PersonaProfile(
            persona_id=cfg["persona_id"],
            dimensions=tuple(dim_profiles),
            version=int(cfg.get("version", 1)),
            behavioral_disposition=self.disposition,
            schema_version=2,
        )
        self._surface_adapter = SurfaceProductionAdapter()
        self._surface_recipe = candidate_recipe()
        self.dynamics = DynamicsEngine(persona=self.persona, policies=self.dim_policies)
        self.homeostasis = SalienceThresholdPolicy(
            config=FixedSalienceThresholdConfig(
                salience_floor_fast_apply=float(homeostasis_cfg.get("salience_floor_fast_apply", 0.62)),
                salience_floor_slow_accept=float(homeostasis_cfg.get("salience_floor_slow_accept", 0.80)),
                confidence_floor_slow=float(homeostasis_cfg.get("confidence_floor_slow", 0.78)),
            ),
            clock=self.clock,
        )
        self.rule_specs: dict[str, dict[str, Any]] = {}
        rules: list[IntentRule] = []
        for r in cfg.get("intent_rules") or []:
            self.rule_specs[r["kind"]] = dict(r)
            rules.append(
                IntentRule(
                    rule_id=r["rule_id"],
                    kind=r["kind"],
                    base_strength=float(r["base_strength"]),
                    dimension_weights=tuple((k, float(v)) for k, v in r.get("dimension_weights") or []),
                    event_kind=r.get("event_kind"),
                    event_bonus=float(r.get("event_bonus", 0.0)),
                    minimum_strength=float(r["minimum_strength"]),
                    due_at_attribute=None,
                    expires_after=timedelta(minutes=float(r["expires_after_minutes"])),
                    reconsideration_policy=ReconsiderationPolicy(r["reconsideration_policy"]),
                )
            )
        self.intent_engine = DeterministicIntentEngine(tuple(rules), runtime_id=RUNTIME_ID)
        self.intent_backend = InMemoryIntentBackend()
        self.intent_lifecycle = IntentLifecycleService(self.intent_backend)
        self.intent_scheduler = IntentScheduler(self.intent_lifecycle)

        # Live mutable state serialized into mr_state.json
        self.current_affect: dict[str, float] = {
            p.dimension: float(p.initial_value) for p in self.persona.dimensions
        }
        self._sync_surface_roots()
        self.state_version: int = 1
        self.step_seq: int = 0
        self.defer_counts: dict[str, int] = {}
        self.intent_meta: dict[str, dict[str, Any]] = {}
        self.contribution_log: list[dict[str, Any]] = []
        self.homeostasis_log: list[dict[str, Any]] = []
        self.appraisal_log: list[dict[str, Any]] = []
        self.guard_log: list[dict[str, Any]] = []
        self.event_history: list[dict[str, Any]] = []
        self.longitudinal_records: list[dict[str, Any]] = self._seed_longitudinal_records()
        self.last_surface: dict[str, Any] | None = None
        self.last_patterns: list[dict[str, Any]] = []
        self.last_expression: str | None = None
        self.project_surface(interaction_id=f"{actor_id}-init")

    def _seed_longitudinal_records(self) -> list[dict[str, Any]]:
        """Seed pre-ingest baseline appraisal records so occurrence reappraisals form real trajectories."""
        seeds: dict[str, list[dict[str, Any]]] = {
            "evelyn": [{
                "record_id": "la-evelyn-seed-clara",
                "relationship_id": "rel-lyndon-evelyn",
                "source_occurrence_id": "occ-clara-2140-tea",
                "source_refs": ["N5"],
                "source_occurred_at": "2026-01-10T21:40:00Z",
                "assessed_at": "2026-01-10T23:10:00Z",
                "valence": "negative",
                "verbal_repair_signal": False,
                "behavioral_repair_signal": False,
            }],
            "grace": [{
                "record_id": "la-grace-seed-ward",
                "relationship_id": "rel-lyndon-grace",
                "source_occurrence_id": "occ-black-pine-mine",
                "source_refs": ["N1"],
                "source_occurred_at": "2021-01-10T12:00:00Z",
                "assessed_at": "2026-01-10T23:10:00Z",
                "valence": "negative",
                "verbal_repair_signal": False,
                "behavioral_repair_signal": False,
            }],
            "marcus": [{
                "record_id": "la-marcus-seed-trunk",
                "relationship_id": "rel-lyndon-marcus",
                "source_occurrence_id": "occ-cloakroom-trunk",
                "source_refs": ["N4"],
                "source_occurred_at": "2026-01-10T22:04:00Z",
                "assessed_at": "2026-01-10T23:10:00Z",
                "valence": "neutral",
                "verbal_repair_signal": False,
                "behavioral_repair_signal": False,
            }],
            "victor": [{
                "record_id": "la-victor-seed-fallguy",
                "relationship_id": "rel-lyndon-victor",
                "source_occurrence_id": "occ-evelyn-kcn-suspicion",
                "source_refs": ["N6"],
                "source_occurred_at": "2026-01-10T23:13:00Z",
                "assessed_at": "2026-01-10T23:13:00Z",
                "valence": "negative",
                "verbal_repair_signal": False,
                "behavioral_repair_signal": False,
            }],
        }
        return list(seeds.get(self.actor_id, []))

    def _sync_surface_roots(self) -> None:
        """Deterministically derive the 7 ADR-0031 Surface roots from detective affect state."""
        a = self.current_affect
        alarm = float(a.get("agent.alarm", 0.2))
        agit = float(a.get("agent.agitation", 0.2))
        susp = float(a.get("agent.suspicion_spike", 0.2))
        trust = float(a.get("agent.player_trust", 0.25))
        def_res = float(a.get("agent.defensive_resolve", 0.5))
        guilt = float(a.get("agent.guilt_pressure", 0.25))
        loyal = float(a.get("agent.alliance_loyalty", 0.25))

        def _c(x: float) -> float:
            return round(max(0.0, min(1.0, x)), 4)

        a["agent.affect.anger"] = _c(alarm * 0.65 + agit * 0.35)
        a["agent.affect.diligence_pressure"] = _c(def_res * 0.75 - agit * 0.45)
        a["agent.affect.closeness_craving"] = _c(trust * 0.70 + loyal * 0.30)
        a["agent.affect.sharing_urge"] = _c(trust * 0.65 + (1.0 - def_res) * 0.35)
        a["agent.affect.curiosity"] = _c(susp * 0.70 + 0.15)
        a["agent.affect.sadness"] = _c(guilt * 0.80)
        a["agent.affect.longing"] = _c(loyal * 0.60 + trust * 0.25)

    def project_surface(self, interaction_id: str) -> dict[str, Any]:
        """Run upstream Mind-Runtime DeterministicSurfaceProjector (ADR-0031) + ExpressionMap."""
        from mind_runtime.expression.expression_map import map_surface_to_qualitative_guidance
        from mind_runtime.surface.recipe import (
            CANDIDATE_RECIPE_DIGEST,
            CANDIDATE_RECIPE_ID,
            CANDIDATE_RECIPE_VERSION,
        )

        self._sync_surface_roots()
        scope_d = {
            "domain": "agent",
            "agent_id": self.actor_id,
            "persona_id": self.persona.persona_id,
        }
        owner_d = {
            "owner_runtime_id": RUNTIME_ID,
            "owner_persona_id": self.persona.persona_id,
        }
        proj_id = f"proj-{interaction_id}"
        ref = f"interaction:{interaction_id}"

        dim_defs = [
            {
                "dimension": p.dimension,
                "baseline": p.baseline,
                "initial_value": p.initial_value,
                "sensitivity": p.sensitivity,
                "recovery_rate": p.recovery_rate,
                "ceiling": p.ceiling,
                "floor": p.floor,
                "growth_profile": [[k, v] for k, v in p.growth_profile],
                "coupling_profile": [[k, v] for k, v in p.coupling_profile],
            }
            for p in self.persona.dimensions
        ]
        states_d = [
            {
                "dimension": p.dimension,
                "state_id": f"rs-{self.actor_id}-{p.dimension}-v{self.state_version}",
                "version": self.state_version,
                "runtime_id": RUNTIME_ID,
                "scope": scope_d,
                "owner": owner_d,
                "value": float(self.current_affect.get(p.dimension, p.initial_value)),
                "value_type": "scalar",
                "bounds": [p.floor, p.ceiling],
            }
            for p in self.persona.dimensions
        ]
        supplied = {
            "runtime_id": RUNTIME_ID,
            "scope": scope_d,
            "owner": owner_d,
            "interaction_or_tick_ref": ref,
            "expected_source_projection_id": proj_id,
            "evaluation_ref": f"eval-{interaction_id}",
            "recipe": self._surface_recipe,
            "recipe_bindings": [{
                "recipe_id": CANDIDATE_RECIPE_ID,
                "recipe_version": CANDIDATE_RECIPE_VERSION,
                "recipe_digest": CANDIDATE_RECIPE_DIGEST,
            }],
            "persona": {
                "persona_id": self.persona.persona_id,
                "persona_version": self.persona.version,
                "persona_content_digest": self.persona.persona_content_digest,
                "content": {
                    "persona_id": self.persona.persona_id,
                    "profile_version": self.persona.version,
                    "schema_version": 2,
                    "behavioral_disposition": self.disposition.to_dict(),
                    "dimensions": dim_defs,
                },
            },
            "projected_dynamics": {
                "runtime_id": RUNTIME_ID,
                "scope": scope_d,
                "owner": owner_d,
                "interaction_or_tick_ref": ref,
                "source_projection_id": proj_id,
                "source_phase": "projected",
                "persona_binding": {
                    "persona_id": self.persona.persona_id,
                    "persona_version": self.persona.version,
                    "persona_content_digest": self.persona.persona_content_digest,
                },
                "states": states_d,
            },
        }
        surf = self._surface_adapter.project(supplied)
        if surf.status == "AVAILABLE" and surf.controls is not None:
            guidance = map_surface_to_qualitative_guidance(surf)
            summary = {
                "status": "AVAILABLE",
                "recipe_id": surf.controls["recipe_id"],
                "recipe_version": surf.controls["recipe_version"],
                "recipe_digest": surf.controls["recipe_digest"][:16],
                "controls_id": surf.controls["controls_id"][:24],
                "values": dict(surf.controls["values"]),
                "guidance": guidance,
            }
        else:
            summary = {
                "status": str(surf.status),
                "reasons": list(surf.reasons),
                "values": {},
                "guidance": {"directness": "moderate", "restraint": "moderate", "warmth": "moderate"},
            }
        self.last_surface = summary
        return summary

    def compute_longitudinal_view(self, as_of_iso: str | None = None) -> dict[str, Any]:
        """Run upstream Mind-Runtime derive_longitudinal_affect_view() at virtual `as_of`."""
        from mind_runtime.contracts.longitudinal_affect import (
            LongitudinalAffectQuery,
            LongitudinalAffectRecord,
        )
        from mind_runtime.emotional_transition.longitudinal import derive_longitudinal_affect_view

        as_of_dt = parse_utc_iso(as_of_iso) if as_of_iso else self.clock.now()
        typed_recs = [
            LongitudinalAffectRecord(
                record_id=r["record_id"],
                relationship_id=r["relationship_id"],
                source_occurrence_id=r.get("source_occurrence_id"),
                source_refs=tuple(r.get("source_refs") or ()),
                source_occurred_at=parse_utc_iso(r["source_occurred_at"]),
                assessed_at=parse_utc_iso(r["assessed_at"]),
                valence=r["valence"],
                verbal_repair_signal=bool(r.get("verbal_repair_signal", False)),
                behavioral_repair_signal=bool(r.get("behavioral_repair_signal", False)),
            )
            for r in self.longitudinal_records
        ]
        view = derive_longitudinal_affect_view(
            typed_recs,
            query=LongitudinalAffectQuery(
                owner_scope=self.scope,
                relationship_id=f"rel-lyndon-{self.actor_id}",
                as_of=as_of_dt,
            ),
        )
        return {
            "as_of": as_of_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "total_occurrences": view.total_occurrence_count,
            "raw_records": view.raw_record_count,
            "positive": view.positive_count,
            "negative": view.negative_count,
            "neutral": view.neutral_count,
            "recent_predominant": view.recent_segment.predominant_valence,
            "streak": view.recent_segment.consecutive_valence_streak,
            "streak_valence": view.recent_segment.streak_valence,
            "repair_assessment": view.repair_evidence.repair_assessment,
            "trajectories": [
                {
                    "occurrence_id": tr.occurrence_id,
                    "has_reappraisal": tr.has_reappraisal,
                    "initial_valence": tr.initial_valence,
                    "effective_valence": tr.effective_valence,
                    "revisions": len(tr.revisions),
                }
                for tr in view.revision_trajectories[-6:]
            ],
        }

    def to_dict(self) -> dict[str, Any]:
        """Serialize full in-process MR state including versioned Intent history."""
        current_intents = self.intent_backend.current(self.scope)
        intents_dump: list[dict[str, Any]] = []
        for cur in current_intents:
            hist = self.intent_backend.history(self.scope, cur.intent_id)
            trans = self.intent_backend.transitions(self.scope, cur.intent_id)
            intents_dump.append({
                "initial": {
                    "intent_id": hist[0].intent_id,
                    "kind": hist[0].kind,
                    "strength": hist[0].strength,
                    "earliest_at": hist[0].earliest_at.isoformat() if hist[0].earliest_at else None,
                    "due_at": hist[0].due_at.isoformat() if hist[0].due_at else None,
                    "expires_at": hist[0].expires_at.isoformat() if hist[0].expires_at else None,
                    "reconsideration_policy": hist[0].reconsideration_policy.value,
                    "cause_refs": list(hist[0].cause_refs),
                    "state_refs": list(hist[0].state_refs),
                    "idempotency_key": hist[0].sync.idempotency_key,
                },
                "transitions": [
                    {
                        "to_status": t.to_status.value,
                        "reason_codes": list(t.reason_codes),
                        "occurred_at": t.occurred_at.isoformat(),
                        "idempotency_key": t.sync.idempotency_key,
                    }
                    for t in trans
                ],
            })
        return {
            "actor_id": self.actor_id,
            "persona_id": self.persona.persona_id,
            "disposition_digest": self.persona.persona_content_digest,
            "current_affect": {k: round(float(v), 4) for k, v in self.current_affect.items()},
            "state_version": self.state_version,
            "step_seq": self.step_seq,
            "defer_counts": dict(self.defer_counts),
            "intent_meta": dict(self.intent_meta),
            "intents": intents_dump,
            "contribution_log": self.contribution_log[-24:],
            "homeostasis_log": self.homeostasis_log[-24:],
            "appraisal_log": self.appraisal_log[-20:],
            "guard_log": self.guard_log[-16:],
            "event_history": self.event_history[-40:],
            "longitudinal_records": self.longitudinal_records[-40:],
            "last_surface": self.last_surface,
            "last_patterns": self.last_patterns[-8:],
            "last_expression": self.last_expression,
        }

    def restore_from_dict(self, data: dict[str, Any]) -> None:
        """Reconstruct exact MR state & InMemoryIntentBackend from mr_state.json."""
        from mind_runtime.contracts import Intent, IntentStatus, ReconsiderationPolicy, SyncFields
        from mind_runtime.intents.lifecycle import IntentLifecycleService
        from mind_runtime.intents.persistence import InMemoryIntentBackend
        from mind_runtime.intents.scheduler import IntentScheduler

        self.current_affect = {
            p.dimension: float((data.get("current_affect") or {}).get(p.dimension, p.initial_value))
            for p in self.persona.dimensions
        }
        self._sync_surface_roots()
        self.state_version = int(data.get("state_version", 1))
        self.step_seq = int(data.get("step_seq", 0))
        self.defer_counts = {str(k): int(v) for k, v in (data.get("defer_counts") or {}).items()}
        self.intent_meta = dict(data.get("intent_meta") or {})
        self.contribution_log = list(data.get("contribution_log") or [])[-24:]
        self.homeostasis_log = list(data.get("homeostasis_log") or [])[-24:]
        self.appraisal_log = list(data.get("appraisal_log") or [])[-20:]
        self.guard_log = list(data.get("guard_log") or [])[-16:]
        self.event_history = list(data.get("event_history") or [])[-40:]
        self.longitudinal_records = list(data.get("longitudinal_records") or self._seed_longitudinal_records())[-40:]
        self.last_surface = data.get("last_surface")
        self.last_patterns = list(data.get("last_patterns") or [])[-8:]
        self.last_expression = data.get("last_expression")

        # Rebuild append-only Intent backend faithfully
        self.intent_backend = InMemoryIntentBackend()
        self.intent_lifecycle = IntentLifecycleService(self.intent_backend)
        self.intent_scheduler = IntentScheduler(self.intent_lifecycle)
        for rec in data.get("intents") or []:
            init = rec["initial"]
            intent = Intent(
                intent_id=init["intent_id"],
                scope=self.scope,
                origin_runtime_id=RUNTIME_ID,
                kind=init["kind"],
                strength=float(init["strength"]),
                earliest_at=parse_utc_iso(init["earliest_at"]) if init.get("earliest_at") else None,
                due_at=parse_utc_iso(init["due_at"]) if init.get("due_at") else None,
                expires_at=parse_utc_iso(init["expires_at"]) if init.get("expires_at") else None,
                reconsideration_policy=ReconsiderationPolicy(init["reconsideration_policy"]),
                cause_refs=tuple(init.get("cause_refs") or ()),
                state_refs=tuple(init.get("state_refs") or ()),
                status=IntentStatus.CANDIDATE,
                sync=SyncFields(
                    scope=self.scope,
                    origin_runtime_id=RUNTIME_ID,
                    object_id=init["intent_id"],
                    version=1,
                    idempotency_key=init["idempotency_key"],
                ),
            )
            self.intent_lifecycle.admit(intent)
            for t in rec.get("transitions") or []:
                self.intent_lifecycle.transition(
                    self.scope,
                    intent.intent_id,
                    IntentStatus(t["to_status"]),
                    tuple(t.get("reason_codes") or ("restored",)),
                    parse_utc_iso(t["occurred_at"]),
                    t["idempotency_key"],
                )


class GreystoneMRBridge:
    """Orchestrates 6 isolated in-process Mind-Runtime instances over virtual GameClock."""

    def __init__(
        self,
        personas_path: Path | None = None,
        personas_override: dict[str, Any] | None = None,
        mr_repo: Path | None = None,
        initial_clock_iso: str = "2026-01-10T23:15:00Z",
    ) -> None:
        self.mr_repo = ensure_mind_runtime_imported(mr_repo)
        if personas_override is not None:
            self.personas_data = json.loads(json.dumps(personas_override))
        else:
            p = (personas_path or DEFAULT_PERSONAS_PATH).resolve()
            self.personas_data = json.loads(p.read_text(encoding="utf-8"))

        violations = lint_personas_cartridge(self.personas_data, self.mr_repo)
        if violations:
            raise ValueError(f"Invalid MR persona cartridge: {violations}")

        self.clock = VirtualGameClock(initial_clock_iso)
        self.homeostasis_cfg = dict(self.personas_data.get("homeostasis") or {})
        self.max_reconsiderations = int(self.personas_data.get("max_reconsiderations", 3))
        self.action_clock_minutes = dict(self.personas_data.get("action_clock_minutes") or {})
        self.actors: dict[str, ActorMRInstance] = {
            aid: ActorMRInstance(
                aid,
                cfg,
                self.homeostasis_cfg,
                self.clock,
                max_reconsiderations=self.max_reconsiderations,
            )
            for aid, cfg in (self.personas_data.get("actors") or {}).items()
        }
        self._expr_guard = self._build_expression_guard()

    @staticmethod
    def _build_expression_guard() -> Any:
        from mind_runtime.expression.guards import (
            DeterministicExpressionGuardChain,
            ExpressionGuardConfig,
            TemporalConflictRule,
        )

        cfg = ExpressionGuardConfig(
            prefix_length=12,
            transport_markers=("「", "\"", "……"),
            banned_openings=("作为一个AI", "作为一名AI", "As an AI"),
            temporal_rules=(
                TemporalConflictRule(
                    rule_id="era_blizzard_no_rain_or_modern",
                    incompatible_dayparts=("blizzard_night", "blizzard_morning"),
                    phrases=("暴雨", "大雨倾盆", "手机", "微信", "监控录像", "smartphone", "CCTV", "pouring rain"),
                    temporal_fact_key="scene.weather_era",
                ),
            ),
        )
        return DeterministicExpressionGuardChain(cfg)

    def reset(self, clock_iso: str = "2026-01-10T23:15:00Z") -> None:
        self.clock.set_iso(clock_iso)
        self.actors = {
            aid: ActorMRInstance(
                aid,
                cfg,
                self.homeostasis_cfg,
                self.clock,
                max_reconsiderations=self.max_reconsiderations,
            )
            for aid, cfg in (self.personas_data.get("actors") or {}).items()
        }

    def export_state(self) -> dict[str, Any]:
        return {
            "schema": "greystone_mr_state_v02",
            "runtime_id": RUNTIME_ID,
            "clock_iso": self.clock.now().strftime("%Y-%m-%dT%H:%M:%SZ"),
            "actors": {aid: inst.to_dict() for aid, inst in sorted(self.actors.items())},
        }

    def save_state(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(self.export_state(), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    def load_state(self, path: Path) -> bool:
        if not path.exists():
            return False
        data = json.loads(path.read_text(encoding="utf-8"))
        self.clock.set_iso(data.get("clock_iso", "2026-01-10T23:15:00Z"))
        actors_data = data.get("actors") or {}
        for aid, inst in self.actors.items():
            if aid in actors_data:
                inst.restore_from_dict(actors_data[aid])
        return True

    def advance_virtual_clock(self, new_clock_iso: str, decay_all_actors: bool = True) -> dict[str, Any]:
        """Advance virtual clock by explicit game step (never wall time) & expire stale intents."""
        delta = self.clock.sync_iso(new_clock_iso)
        expired_ids: dict[str, list[str]] = {}
        for aid, inst in self.actors.items():
            if decay_all_actors and delta > timedelta(0):
                res = inst.dynamics.step(current=inst.current_affect, elapsed=delta, impulses=())
                # Recovery only updates fast dimensions (slow Accumulator/EventOnly dimensions NEVER mutate from elapsed time!)
                for dim, val in res.proposed:
                    if inst.dim_tiers.get(dim) == "fast":
                        inst.current_affect[dim] = float(val)
                if res.contributions:
                    inst.contribution_log.append({
                        "at": self.clock.now().strftime("%Y-%m-%dT%H:%M:%SZ"),
                        "event": "clock_decay",
                        "elapsed_s": int(delta.total_seconds()),
                        "items": [
                            {"dim": c.dimension, "source": c.source, "amount": round(c.amount, 4)}
                            for c in res.contributions
                            if abs(c.amount) >= 1e-4
                        ],
                    })
                    inst.contribution_log = inst.contribution_log[-24:]
            before_exp = {
                i.intent_id
                for i in inst.intent_backend.current(inst.scope)
                if i.status.value == "expired"
            }
            inst.intent_scheduler.tick(inst.scope, self.clock.now())
            after_exp = {
                i.intent_id
                for i in inst.intent_backend.current(inst.scope)
                if i.status.value == "expired"
            }
            newly_exp = sorted(after_exp - before_exp)
            if newly_exp:
                expired_ids[aid] = newly_exp
        return {"elapsed_s": int(delta.total_seconds()), "expired_intents": expired_ids}

    def classify_talk_signal(
        self,
        actor: str,
        utterance: str,
        active_blocks: list[dict[str, Any]],
        owned_claims: set[str],
        ws: dict[str, Any],
    ) -> ClassifiedSignal:
        """Deterministic semantic event classifier grounded in actor's own active MR-Mem shard."""
        u = (utterance or "").strip()
        ul = u.lower()

        # Pure unbacked flattery / sweet-talk check (H6 showcase: empty evidence_refs!)
        has_substantive_probe = any(
            k in ul
            for k in (_THREAT_TRUNK_KW + _FORENSIC_VICTOR_KW + _MOTIVE_KW + _TRUST_EVELYN_KW + _MINE_GRACE_KW)
        )
        if any(k in ul for k in _FLATTERY_KW) and not has_substantive_probe:
            return ClassifiedSignal(
                event_kind="unbacked_flattery",
                meanings=("social_flattery_unbacked",),
                valence="positive",
                relationship_relevance="surface_rapport",
                salience=0.66,
                confidence=0.82,
                ambiguity_score=0.15,
                evidence_refs=(),  # H6: zero evidence -> Homeostasis forbids SLOW_*
                impulses=(
                    ("agent.agitation", -0.06),
                    ("agent.player_trust", 0.22),  # Proposed slow delta -> MUST be blocked by H6!
                ),
            )

        if actor == "marcus":
            if any(k in ul for k in _THREAT_TRUNK_KW):
                refs = _select_active_sb_refs(active_blocks, prefer_facets=("借钟补刀真迹", "核心罪行", "私罪把柄"), prefer_terms=("画箱", "氰化钾", "底片", "22:00"))
                return ClassifiedSignal(
                    event_kind="evidence_threat_probe",
                    meanings=("direct_evidence_threat", "exposure_risk"),
                    valence="negative",
                    relationship_relevance="existential_threat",
                    salience=0.88 if refs else 0.72,
                    confidence=0.86,
                    ambiguity_score=0.20,
                    evidence_refs=refs,
                    impulses=(
                        ("agent.alarm", 0.42),
                        ("agent.suspicion_spike", 0.30),
                        ("agent.defensive_resolve", 0.14),
                        ("agent.guilt_pressure", 0.15),
                    ),
                )
            if any(k in ul for k in _MOTIVE_KW):
                refs = _select_active_sb_refs(active_blocks, prefer_facets=("私罪把柄", "核心罪行", "借钟补刀真迹"), prefer_terms=("辛迪加", "本票", "矿难", "酒馆"))
                return ClassifiedSignal(
                    event_kind="motive_probe",
                    meanings=("motive_exposure_risk",),
                    valence="negative",
                    relationship_relevance="legal_jeopardy",
                    salience=0.85 if refs else 0.70,
                    confidence=0.84,
                    ambiguity_score=0.25,
                    evidence_refs=refs,
                    impulses=(
                        ("agent.alarm", 0.36),
                        ("agent.guilt_pressure", 0.22),
                        ("agent.defensive_resolve", 0.10),
                    ),
                )

        if actor == "victor":
            if any(k in ul for k in _FORENSIC_VICTOR_KW):
                refs = _select_active_sb_refs(active_blocks, prefer_facets=("公开口供", "死时主张", "作案细节"), prefer_terms=("乌头", "座钟", "茶", "22:30"))
                return ClassifiedSignal(
                    event_kind="forensic_pressure_probe",
                    meanings=("alibi_pressure", "forensic_challenge"),
                    valence="negative",
                    relationship_relevance="adversarial_interrogation",
                    salience=0.86 if refs else 0.70,
                    confidence=0.85,
                    ambiguity_score=0.20,
                    evidence_refs=refs,
                    impulses=(
                        ("agent.alarm", 0.38),
                        ("agent.agitation", 0.22),
                        ("agent.defensive_resolve", 0.12),
                    ),
                )

        if actor == "evelyn":
            has_trunk = bool({"C_EVELYN_TRUNK_STOLEN", "C_FIREPLACE_KCN_LABEL_A_PRIME"} & owned_claims)
            if any(k in ul for k in _TRUST_EVELYN_KW) and ("C_CLARA_2140_BITTER" in owned_claims or has_trunk):
                refs = _select_active_sb_refs(active_blocks, prefer_facets=("双时态误判", "关键目击证词", "私罪把柄"), prefer_terms=("克拉拉", "画箱", "索恩"))
                return ClassifiedSignal(
                    event_kind="verified_trust_proof",
                    meanings=("bitemporal_clarification", "frame_proof_verified"),
                    valence="positive",
                    relationship_relevance="ally_trust_shift",
                    salience=0.88 if refs else 0.72,
                    confidence=0.88,
                    ambiguity_score=0.18,
                    evidence_refs=refs,
                    impulses=(
                        ("agent.player_trust", 0.45),
                        ("agent.suspicion_spike", -0.25),
                        ("agent.defensive_resolve", -0.22),
                    ),
                )

        if actor == "grace":
            has_mine = bool({"C_MINER_LAMP_13", "C_TEA_DRY_RIM_KCN", "C_VIAL_ODORLESS_ACONITE"} & owned_claims)
            if any(k in ul for k in _MINE_GRACE_KW) and has_mine:
                refs = _select_active_sb_refs(active_blocks, prefer_facets=("黑松矿难秘史", "核心目击"), prefer_terms=("海伦娜", "乌头", "矿难", "托马斯"))
                return ClassifiedSignal(
                    event_kind="verified_mine_proof",
                    meanings=("ward_legacy_verified", "mine_truth_alignment"),
                    valence="positive",
                    relationship_relevance="deep_trust_unlock",
                    salience=0.89 if refs else 0.70,
                    confidence=0.87,
                    ambiguity_score=0.18,
                    evidence_refs=refs,
                    impulses=(
                        ("agent.player_trust", 0.48),
                        ("agent.defensive_resolve", -0.25),
                        ("agent.alliance_loyalty", 0.30),
                    ),
                )

        if actor == "clara":
            if bool({"C_CLOCK_SMASH", "C_TEA_DRY_RIM_KCN"} & owned_claims) and any(k in ul for k in _FORENSIC_VICTOR_KW):
                refs = _select_active_sb_refs(active_blocks, prefer_facets=("关键目击", "现场对话"), prefer_terms=("21:40", "茶", "苦"))
                return ClassifiedSignal(
                    event_kind="verified_trust_proof",
                    meanings=("shared_forensic_truth",),
                    valence="positive",
                    relationship_relevance="ally_reassurance",
                    salience=0.84 if refs else 0.65,
                    confidence=0.85,
                    ambiguity_score=0.20,
                    evidence_refs=refs,
                    impulses=(
                        ("agent.player_trust", 0.30),
                        ("agent.agitation", 0.16),
                    ),
                )

        if actor == "oliver":
            if any(k in ul for k in _MOTIVE_KW):
                refs = _select_active_sb_refs(active_blocks, prefer_facets=("私罪把柄", "酒窖听证"), prefer_terms=("酒馆", "波尔多", "搬走", "21:45"))
                return ClassifiedSignal(
                    event_kind="motive_probe",
                    meanings=("secret_exposure_panic",),
                    valence="negative",
                    relationship_relevance="coercive_anxiety",
                    salience=0.84 if refs else 0.68,
                    confidence=0.84,
                    ambiguity_score=0.22,
                    evidence_refs=refs,
                    impulses=(
                        ("agent.alarm", 0.38),
                        ("agent.agitation", 0.34),
                        ("agent.guilt_pressure", 0.18),
                    ),
                )

        # Default ambiguous or routine utterance
        refs = _select_active_sb_refs(active_blocks, limit=1)
        is_ambiguous = len(u) >= 8 and not has_substantive_probe
        return ClassifiedSignal(
            event_kind="routine_inquiry",
            meanings=("general_investigative_exchange",),
            valence="neutral",
            relationship_relevance="routine_dialogue",
            salience=0.45,
            confidence=0.72,
            ambiguity_score=0.68 if is_ambiguous else 0.25,
            evidence_refs=refs if len(u) >= 8 else (),
            impulses=(("agent.suspicion_spike", 0.05),),
        )

    def step_actor(
        self,
        *,
        actor: str,
        event_kind: str,
        signal: ClassifiedSignal,
        active_blocks: list[dict[str, Any]],
        elapsed_minutes: float = 0.0,
        utterance: str = "",
        llm_config: dict[str, Any] | None = None,
        custom_llm_proposer: Any | None = None,
        extra_context_facts: tuple[tuple[str, str], ...] = (),
        emit_builtin_intents: bool = True,
    ) -> dict[str, Any]:
        """Run one full in-process Mind-Runtime cognitive step for one actor."""
        from mind_runtime.contracts import (
            AppraisalPath,
            IntentEngineInput,
            IntentStatus,
            Observation,
            ProjectedMindState,
            RuntimeState,
            SemanticAppraisalContext,
            SemanticEventCandidate,
            Situation,
            SyncFields,
        )
        from mind_runtime.dynamics.engine import Impulse
        from mind_runtime.emotional_transition.appraisal import SemanticAppraisalProducer
        from mind_runtime.emotional_transition.history import BoundedHistoricalContextAdapter
        from mind_runtime.homeostasis.contracts import CandidateStateDelta, StateUpdateDisposition

        inst = self.actors[actor]
        inst.step_seq += 1
        now = self.clock.now()
        interaction_id = f"{actor}-step-{inst.step_seq:04d}"

        active_sb_ids = tuple(
            str(b["global_id"])
            for b in active_blocks
            if b.get("lifecycle", "active") == "active" and b.get("global_id")
        )
        situation_id = f"sit-{interaction_id}"
        trusted_pool = tuple(dict.fromkeys((*active_sb_ids, situation_id)))

        # ---- 0. Read-only BoundedHistoricalContextAdapter (MR-Mem -> PatternMatchSummary) ----
        prelim_situation = Situation(
            situation_id=situation_id,
            scope=inst.scope,
            origin_runtime_id=RUNTIME_ID,
            derived_facts=(
                ("actor", actor),
                ("event_kind", event_kind),
                *extra_context_facts,
            ),
            effective_state_ref=f"state-{actor}-v{inst.state_version}",
            observed_at=now,
            historical_context=None,
            persona_id=inst.persona.persona_id,
            relationship_ids=(f"rel-lyndon-{actor}",),
            evidence_refs=active_sb_ids or (situation_id,),
        )
        hist_provider = MRMemHistoricalContextProvider(
            actor_id=actor,
            active_blocks=active_blocks,
            event_history=inst.event_history,
            now_dt=now,
        )
        obs_id = f"obs-{interaction_id}"
        obs = Observation(
            id=obs_id,
            interaction_id=interaction_id,
            scope=inst.scope,
            type="typed_event",
            key="typed_event.observed",
            value={"kind": event_kind},
            confidence=signal.confidence,
            observed_at=now,
            evidence_refs=active_sb_ids[:2] or (situation_id,),
            origin_runtime_id=RUNTIME_ID,
            sync=SyncFields(
                scope=inst.scope,
                origin_runtime_id=RUNTIME_ID,
                object_id=obs_id,
                version=1,
                idempotency_key=f"idem-{obs_id}",
            ),
        )
        hist_adapter = BoundedHistoricalContextAdapter(provider=hist_provider, budget=8)
        history_bundle = hist_adapter.read(
            interaction_id=interaction_id,
            context=prelim_situation,
            observations=(obs,),
            scope=inst.scope,
            clock=now,
        )
        situation = Situation(
            situation_id=situation_id,
            scope=inst.scope,
            origin_runtime_id=RUNTIME_ID,
            derived_facts=prelim_situation.derived_facts,
            effective_state_ref=prelim_situation.effective_state_ref,
            observed_at=now,
            historical_context=history_bundle,
            persona_id=inst.persona.persona_id,
            relationship_ids=prelim_situation.relationship_ids,
            evidence_refs=prelim_situation.evidence_refs,
        )

        # Candidate evidence refs strictly grounded in active own-shard SBs (or empty for H6 unbacked flattery)
        cand_refs = tuple(r for r in signal.evidence_refs if r in set(active_sb_ids))
        candidate = SemanticEventCandidate(
            candidate_id=f"cand-{interaction_id}",
            scope=inst.scope,
            origin_runtime_id=RUNTIME_ID,
            kind=event_kind,
            attributes=(("utterance_len", str(len(utterance or ""))),),
            confidence=signal.confidence,
            evidence_refs=cand_refs,
        )
        appraisal_ctx = SemanticAppraisalContext(
            candidate=candidate,
            situation=situation,
            persona=inst.persona.dimensions,
            history=history_bundle,
        )

        # ---- 1. Appraisal (Ambiguity-gated LLM -> 0-retry deterministic TYPED_MAPPING fallback) ----
        use_llm = (
            custom_llm_proposer is not None
            or (
                bool((llm_config or {}).get("enabled"))
                and signal.ambiguity_score >= 0.55
            )
        )
        original_path = AppraisalPath.LLM.value if use_llm else AppraisalPath.TYPED_MAPPING.value
        effective_path = original_path
        fallback_reason: str | None = None
        rejected_refs: list[str] = []

        accepted = None
        if use_llm:
            llm_model = LocalLLMAppraisalModel(
                base_url=str((llm_config or {}).get("base_url") or ""),
                model=str((llm_config or {}).get("model") or "qwen2.5:7b"),
                utterance=utterance,
                actor=actor,
                custom_proposer=custom_llm_proposer,
            )
            producer = SemanticAppraisalProducer(model=llm_model)
            accepted = producer.accept(
                candidate=candidate,
                context=appraisal_ctx,
                interaction_id=interaction_id,
                persona_id=inst.persona.persona_id,
                route_abstention_reasons=(),
                projection_scope=inst.scope,
            )
            if accepted.status != "ACCEPTED":
                pool_set = set(trusted_pool)
                rejected_refs = [r for r in llm_model.last_raw_refs if r not in pool_set]
                fallback_reason = (
                    "hallucinated_evidence_ref"
                    if rejected_refs
                    else (accepted.reasons[0] if accepted.reasons else "llm_appraisal_error")
                )
                effective_path = "typed_mapping_fallback"
                accepted = None

        if accepted is None:
            det_producer = SemanticAppraisalProducer(model=DeterministicRuleAppraisalModel(signal))
            accepted = det_producer.accept(
                candidate=candidate,
                context=appraisal_ctx,
                interaction_id=interaction_id,
                persona_id=inst.persona.persona_id,
                route_abstention_reasons=(),
                projection_scope=inst.scope,
            )

        appraisal = accepted.appraisal
        # Only retain active SB IDs as concrete evidence_refs for Homeostasis H6 (situation_id alone is NOT evidence!)
        sb_evidence_refs = tuple(r for r in appraisal.evidence_refs if r in set(active_sb_ids))

        pattern_hits = [
            {
                "summary_id": ps.summary_id,
                "match_count": ps.match_count,
                "matched_refs": list(ps.matched_refs),
            }
            for ps in (history_bundle.pattern_summaries if history_bundle is not None else ())
            if ps.match_count > 0
        ]
        inst.last_patterns = pattern_hits[-8:]
        inst.event_history.append({
            "at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "event_kind": event_kind,
            "valence": appraisal.valence,
            "evidence_refs": list(sb_evidence_refs),
        })
        inst.event_history = inst.event_history[-40:]

        # Record occurrence-level LongitudinalAffectRecord for as_of reappraisal trajectories
        occ_map = {
            ("evelyn", "verified_trust_proof"): ("occ-clara-2140-tea", "2026-01-10T21:40:00Z"),
            ("evelyn", "red_pen_tier_broken"): ("occ-clara-2140-tea", "2026-01-10T21:40:00Z"),
            ("victor", "fallguy_reappraisal"): ("occ-evelyn-kcn-suspicion", "2026-01-10T23:13:00Z"),
            ("victor", "red_pen_tier_broken"): ("occ-evelyn-kcn-suspicion", "2026-01-10T23:13:00Z"),
            ("grace", "verified_mine_proof"): ("occ-black-pine-mine", "2021-01-10T12:00:00Z"),
            ("grace", "red_pen_tier_broken"): ("occ-black-pine-mine", "2021-01-10T12:00:00Z"),
            ("grace", "act3_execution_exposure"): ("occ-grace-2215-execution", "2026-01-10T22:15:00Z"),
            ("marcus", "evidence_threat_probe"): ("occ-cloakroom-trunk", "2026-01-10T22:04:00Z"),
            ("marcus", "red_pen_tier_broken"): ("occ-cloakroom-trunk", "2026-01-10T22:04:00Z"),
        }
        occ_id, occ_at = occ_map.get(
            (actor, event_kind),
            (f"occ-{actor}-{event_kind}", now.strftime("%Y-%m-%dT%H:%M:%SZ")),
        )
        inst.longitudinal_records.append({
            "record_id": f"la-{interaction_id}",
            "relationship_id": f"rel-lyndon-{actor}",
            "source_occurrence_id": occ_id,
            "source_refs": list(sb_evidence_refs or (situation_id,)),
            "source_occurred_at": occ_at,
            "assessed_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "valence": appraisal.valence,
            "verbal_repair_signal": event_kind in ("verified_trust_proof", "verified_mine_proof"),
            "behavioral_repair_signal": bool(sb_evidence_refs and appraisal.valence == "positive"),
        })
        inst.longitudinal_records = inst.longitudinal_records[-40:]

        appraisal_record = {
            "at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "event_kind": event_kind,
            "original_path": original_path,
            "effective_path": effective_path,
            "fallback_reason": fallback_reason,
            "rejected_refs": rejected_refs,
            "salience": appraisal.salience,
            "confidence": appraisal.confidence,
            "evidence_refs": list(sb_evidence_refs),
            "meanings": list(appraisal.meanings),
            "pattern_hits": pattern_hits,
        }
        inst.appraisal_log.append(appraisal_record)
        inst.appraisal_log = inst.appraisal_log[-20:]

        # ---- 2. DynamicsEngine.step() (virtual elapsed delta + impulses + coupling) ----
        impulses = tuple(
            Impulse(dimension=dim, amount=float(amt), source_ref=event_kind)
            for dim, amt in signal.impulses
        )
        dyn_res = inst.dynamics.step(
            current=inst.current_affect,
            elapsed=timedelta(minutes=max(0.0, float(elapsed_minutes))),
            impulses=impulses,
        )

        # ---- 3. Homeostasis Gate (SalienceThresholdPolicy: H1 FAST_ONLY vs H3 SLOW_ACCEPT vs H6) ----
        homeo_decisions: list[dict[str, Any]] = []
        any_slow_accept = False
        proposed_map = dict(dyn_res.proposed)
        for dim, proposed_val in proposed_map.items():
            prior_val = float(inst.current_affect.get(dim, proposed_val))
            if abs(proposed_val - prior_val) < 1e-5:
                continue
            tier = inst.dim_tiers[dim]
            if tier == "surface_root":
                continue
            delta_cand = CandidateStateDelta(
                target_dimension=dim,
                proposed_value=float(proposed_val),
                scope=inst.scope,
                evidence_refs=sb_evidence_refs,
                salience=appraisal.salience,
                confidence=appraisal.confidence,
                source_event_ref=candidate.candidate_id,
                observed_at=now,
            )
            decision = inst.homeostasis.decide(delta_cand, prior_val)
            applied = False
            if tier == "fast":
                if decision.decision in (
                    StateUpdateDisposition.FAST_APPLY,
                    StateUpdateDisposition.FAST_ONLY,
                    StateUpdateDisposition.SLOW_ACCEPT,
                    StateUpdateDisposition.SLOW_DAMP,
                ):
                    inst.current_affect[dim] = float(proposed_val)
                    applied = True
            else:
                # Slow tier: ONLY SLOW_ACCEPT may mutate canonical slow state (enforces H1 + H6)
                if decision.decision == StateUpdateDisposition.SLOW_ACCEPT:
                    inst.current_affect[dim] = float(proposed_val)
                    applied = True
                    any_slow_accept = True
            homeo_decisions.append({
                "at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "dim": dim,
                "tier": tier,
                "prior": round(prior_val, 4),
                "proposed": round(float(proposed_val), 4),
                "applied": applied,
                "disposition": decision.decision.value,
                "reason_code": decision.reason_code,
                "salience": appraisal.salience,
                "evidence_refs": list(sb_evidence_refs),
            })

        if homeo_decisions:
            inst.homeostasis_log.extend(homeo_decisions)
            inst.homeostasis_log = inst.homeostasis_log[-24:]

        if dyn_res.contributions:
            inst.contribution_log.append({
                "at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "event": event_kind,
                "elapsed_s": int(max(0.0, float(elapsed_minutes)) * 60),
                "items": [
                    {"dim": c.dimension, "source": c.source, "amount": round(c.amount, 4)}
                    for c in dyn_res.contributions
                    if abs(c.amount) >= 1e-4
                ],
            })
            inst.contribution_log = inst.contribution_log[-24:]

        # ---- 4. Build ProjectedMindState, Project ADR-0031 Surface & Run DeterministicIntentEngine ----
        inst.state_version += 1
        surface_summary = inst.project_surface(interaction_id=interaction_id)
        proj_states = tuple(
            RuntimeState(
                state_id=f"rs-{actor}-{dim}-v{inst.state_version}",
                scope=inst.scope,
                dimension=dim,
                value=float(inst.current_affect[dim]),
                status="active",
                valid_from=now,
                valid_until=None,
                relevant_until=None,
                last_observed_at=now,
                evidence_refs=sb_evidence_refs or (situation_id,),
                transition_refs=(f"tr-{interaction_id}",),
                updated_at=now,
                origin_runtime_id=RUNTIME_ID,
                version=inst.state_version,
                sync=SyncFields(
                    scope=inst.scope,
                    origin_runtime_id=RUNTIME_ID,
                    object_id=f"rs-{actor}-{dim}-v{inst.state_version}",
                    version=inst.state_version,
                    idempotency_key=f"idem-rs-{actor}-{dim}-v{inst.state_version}",
                ),
            )
            for dim in sorted(inst.current_affect.keys())
        )
        projected = ProjectedMindState(
            projection_id=f"proj-{interaction_id}",
            scope=inst.scope,
            origin_runtime_id=RUNTIME_ID,
            projected_states=proj_states,
            sync=SyncFields(
                scope=inst.scope,
                origin_runtime_id=RUNTIME_ID,
                object_id=f"proj-{interaction_id}",
                version=1,
                idempotency_key=f"idem-proj-{interaction_id}",
            ),
            committed=True,
        )

        # First expire any stale intents at current virtual clock
        inst.intent_scheduler.tick(inst.scope, now)

        admitted_candidates: list[dict[str, Any]] = []
        if emit_builtin_intents:
            ie_res = inst.intent_engine.evaluate(
                IntentEngineInput(
                    interaction_id=interaction_id,
                    scope=inst.scope,
                    origin_runtime_id=RUNTIME_ID,
                    context=situation,
                    projected=projected,
                    accepted_events=(candidate,),
                    clock=now,
                    persona_version=inst.persona.version,
                    persona_content_digest=inst.persona.persona_content_digest,
                )
            )

            for cand_intent in ie_res.candidates:
                spec = inst.rule_specs.get(cand_intent.kind, {})
                if spec.get("requires_slow_accept") and not any_slow_accept:
                    continue
                # Bound queue: supersede any older DEFERRED/CANDIDATE intent of the same kind
                for existing in inst.intent_backend.current(inst.scope):
                    if existing.kind == cand_intent.kind and existing.status in (
                        IntentStatus.CANDIDATE,
                        IntentStatus.DEFERRED,
                    ):
                        inst.intent_lifecycle.transition(
                            inst.scope,
                            existing.intent_id,
                            IntentStatus.SUPERSEDED,
                            ("superseded_by_newer_candidate",),
                            now,
                            f"supersede-{existing.intent_id}-by-{cand_intent.intent_id}",
                        )
                inst.intent_lifecycle.admit(cand_intent)
                inst.defer_counts[cand_intent.intent_id] = 0
                inst.intent_meta[cand_intent.intent_id] = {
                    "actor": actor,
                    "kind": cand_intent.kind,
                    "verb": spec.get("verb", "HOLD_STEADY"),
                    "target_actor": spec.get("target_actor"),
                    "target_room": spec.get("target_room"),
                    "target_evidence": spec.get("target_evidence"),
                    "offer_claim_id": spec.get("offer_claim_id"),
                    "cited_sb_ids": list(sb_evidence_refs),
                    "message_zh": spec.get("message_zh", ""),
                    "message_en": spec.get("message_en", ""),
                    "requires_slow_accept": bool(spec.get("requires_slow_accept")),
                }
                admitted_candidates.append({
                    "intent_id": cand_intent.intent_id,
                    "kind": cand_intent.kind,
                    "strength": round(cand_intent.strength, 4),
                    "verb": spec.get("verb", "HOLD_STEADY"),
                    "cited_sb_ids": list(sb_evidence_refs),
                    "expires_at": cand_intent.expires_at.isoformat() if cand_intent.expires_at else None,
                })

        return {
            "actor": actor,
            "interaction_id": interaction_id,
            "appraisal": appraisal_record,
            "homeostasis_decisions": homeo_decisions,
            "any_slow_accept": any_slow_accept,
            "current_affect": {
                k: round(float(v), 4)
                for k, v in inst.current_affect.items()
                if inst.dim_tiers.get(k) in ("fast", "slow")
            },
            "surface": surface_summary,
            "pattern_hits": pattern_hits,
            "admitted_candidates": admitted_candidates,
            "disposition": inst.disposition.to_dict(),
        }

    def guard_expression(
        self,
        *,
        actor: str,
        text: str,
        day: int,
        interaction_id: str,
    ) -> dict[str, Any]:
        """Run upstream Mind-Runtime DeterministicExpressionGuardChain on an NPC reply."""
        from mind_runtime.contracts import (
            DecisionContext,
            ExpressionContextItem,
            ExpressionContextKind,
            ExpressionGuardInput,
        )

        inst = self.actors[actor]
        daypart = "blizzard_night" if day == 1 else "blizzard_morning"
        items: list[ExpressionContextItem] = [
            ExpressionContextItem(
                item_id=f"fact-weather-{interaction_id}",
                kind=ExpressionContextKind.FACT,
                key="scene.weather_era",
                value=daypart,
                source_refs=(f"day:{day}",),
                priority=1,
            )
        ]
        if inst.last_expression:
            items.append(
                ExpressionContextItem(
                    item_id=f"prior-{interaction_id}",
                    kind=ExpressionContextKind.PRIOR_EXPRESSION,
                    key="previous_expression",
                    value=inst.last_expression,
                    source_refs=("prior_turn",),
                    priority=2,
                )
            )
        dctx = DecisionContext(
            context_id=f"dctx-{interaction_id}",
            scope=inst.scope,
            origin_runtime_id=RUNTIME_ID,
            interaction_ref=interaction_id,
            situation_ref=f"sit-{interaction_id}",
            effective_user_state_ref="user-lyndon",
            projected_agent_state_ref=f"proj-{interaction_id}",
            relationship_state_refs=(f"rel-lyndon-{actor}",),
            historical_context_ref=None,
            assessment_trace_ref=f"assess-{interaction_id}",
            intent_ref="intent-dialogue",
            policy_result_ref="policy-dialogue",
            relevant_persona_ref=inst.persona.persona_id,
            goals_refs=("goal-survive-blizzard",),
            selected_intent_kind="dialogue_reply",
            selected_action_type="reply",
            attempt=0,
            expression_context=tuple(items),
        )
        res = self._expr_guard.guard(
            ExpressionGuardInput(
                draft_id=f"draft-{interaction_id}",
                decision_context=dctx,
                expression=text or "……",
                attempt=0,
            )
        )
        entry = {
            "at": self.clock.now().strftime("%Y-%m-%dT%H:%M:%SZ"),
            "disposition": res.disposition.value,
            "violations": list(res.violations),
        }
        inst.guard_log.append(entry)
        inst.guard_log = inst.guard_log[-16:]
        if res.disposition.value == "accept":
            inst.last_expression = text
        return entry

    def admit_external_proposed_action(
        self,
        *,
        actor: str,
        proposed_action: dict[str, Any] | None,
        legacy_private_intent: dict[str, Any] | None = None,
        source: str = "llm_subagent",
    ) -> dict[str, Any] | None:
        """Admit a closed-world LLM / Subagent proposed_action into upstream IntentLifecycleService."""
        from mind_runtime.contracts import Intent, IntentStatus, ReconsiderationPolicy, SyncFields

        if actor not in self.actors:
            return None
        pa = dict(proposed_action) if isinstance(proposed_action, dict) else {}
        # Backward-compatible translation of legacy v0.1 private_intent if proposed_action omitted
        if not pa and isinstance(legacy_private_intent, dict):
            if legacy_private_intent.get("private_talk_to"):
                pa = {
                    "verb": "WHISPER_NPC",
                    "target_actor": legacy_private_intent.get("private_talk_to"),
                    "target_room": legacy_private_intent.get("move_to_room") or None,
                    "message": legacy_private_intent.get("private_message") or "",
                    "cited_sb_ids": legacy_private_intent.get("cited_sb_ids") or [],
                }
            elif legacy_private_intent.get("move_to_room"):
                pa = {
                    "verb": "MOVE_ROOM",
                    "target_room": legacy_private_intent.get("move_to_room"),
                    "message": legacy_private_intent.get("private_message") or "",
                    "cited_sb_ids": legacy_private_intent.get("cited_sb_ids") or [],
                }
        if not pa:
            return None

        verb = str(pa.get("verb") or "HOLD_STEADY").strip().upper()
        allowed_verbs = {
            "TAMPER_EVIDENCE",
            "WHISPER_NPC",
            "COORDINATE_ALIBI",
            "OFFER_COOPERATION",
            "TIP_OFF_PLAYER",
            "MOVE_ROOM",
            "HOLD_STEADY",
        }
        if verb not in allowed_verbs:
            verb = "HOLD_STEADY"
        if verb == "HOLD_STEADY":
            return {"intent_id": None, "verb": "HOLD_STEADY", "admitted": False, "source": source}

        inst = self.actors[actor]
        inst.step_seq += 1
        now = self.clock.now()
        ttl_mins = {"TAMPER_EVIDENCE": 25, "WHISPER_NPC": 15, "COORDINATE_ALIBI": 15, "MOVE_ROOM": 15}.get(verb, 45)
        target_ev = pa.get("target_evidence")
        target_room = pa.get("target_room")
        if verb == "TAMPER_EVIDENCE":
            if target_ev == "camera_negatives":
                target_room = target_room or "conservatory_archive"
            else:
                target_ev = target_ev or "cloakroom_trunk"
                target_room = target_room or "parlor"

        kind_slug = f"ext_{verb.lower()}_{target_ev or pa.get('target_actor') or target_room or 'act'}"
        intent_id = f"intent-{actor}-ext-{inst.step_seq:04d}-{verb.lower()}"
        cited = [str(x).strip() for x in (pa.get("cited_sb_ids") or []) if str(x).strip()]
        cause_refs = tuple(cited) if cited else (f"ext-proposal-{actor}-{inst.step_seq}",)

        # Bound queue: supersede any older active DEFERRED/CANDIDATE of the same verb+target kind
        for existing in inst.intent_backend.current(inst.scope):
            if existing.kind == kind_slug and existing.status in (IntentStatus.CANDIDATE, IntentStatus.DEFERRED):
                inst.intent_lifecycle.transition(
                    inst.scope, existing.intent_id, IntentStatus.SUPERSEDED,
                    ("superseded_by_external_proposal",), now,
                    f"supersede-ext-{existing.intent_id}-by-{intent_id}",
                )

        # Compute strength grounded in current MR affect
        alarm = float(inst.current_affect.get("agent.alarm", 0.3))
        trust = float(inst.current_affect.get("agent.player_trust", 0.3))
        strength = round(min(1.0, max(0.55, (trust + 0.35) if verb in ("OFFER_COOPERATION", "TIP_OFF_PLAYER") else (alarm + 0.35))), 3)

        cand = Intent(
            intent_id=intent_id,
            scope=inst.scope,
            origin_runtime_id=RUNTIME_ID,
            kind=kind_slug,
            strength=strength,
            earliest_at=now,
            due_at=None,
            expires_at=now + timedelta(minutes=ttl_mins),
            reconsideration_policy=ReconsiderationPolicy.ON_CONTEXT_CHANGE,
            cause_refs=cause_refs,
            state_refs=(f"state-{actor}-v{inst.state_version}",),
            status=IntentStatus.CANDIDATE,
            sync=SyncFields(
                scope=inst.scope,
                origin_runtime_id=RUNTIME_ID,
                object_id=intent_id,
                version=1,
                idempotency_key=f"idem-{intent_id}-v1",
            ),
        )
        inst.intent_lifecycle.admit(cand)
        inst.defer_counts[intent_id] = 0
        msg = str(pa.get("message") or "").strip()
        inst.intent_meta[intent_id] = {
            "actor": actor,
            "kind": kind_slug,
            "verb": verb,
            "source": source,
            "target_actor": pa.get("target_actor"),
            "target_room": target_room,
            "target_evidence": target_ev,
            "offer_claim_id": pa.get("offer_claim_id"),
            "cited_sb_ids": cited,
            "message_zh": msg or f"{actor}执行自主行动（{verb}）",
            "message_en": msg or f"{actor} executes autonomous action ({verb})",
            "rationale": str(pa.get("rationale") or ""),
            "requires_slow_accept": False,
        }
        return {"intent_id": intent_id, "verb": verb, "kind": kind_slug, "cited_sb_ids": cited, "admitted": True, "source": source}

    def apply_overnight_two_way_entropy(self, day_entering: int, ws: dict[str, Any]) -> dict[str, Any]:
        """Two-Way Entropy Law (Days 3-5): culprits grow more desperate/error-prone while allies lean in."""
        shifts: dict[str, dict[str, float]] = {}
        if day_entering < 3:
            return shifts
        for aid, inst in self.actors.items():
            a = inst.current_affect
            if aid == "marcus" and not ws.get("day2_reckoning_done"):
                a["agent.guilt_pressure"] = round(min(1.0, a["agent.guilt_pressure"] + 0.10), 4)
                a["agent.alarm"] = round(min(1.0, a["agent.alarm"] + 0.14), 4)
                a["agent.defensive_resolve"] = round(max(0.20, a["agent.defensive_resolve"] - 0.06), 4)
                shifts[aid] = {"guilt_pressure": a["agent.guilt_pressure"], "alarm": a["agent.alarm"]}
            elif aid == "victor" and not ws.get("act1_victor_broken"):
                a["agent.alarm"] = round(min(1.0, a["agent.alarm"] + 0.12), 4)
                a["agent.guilt_pressure"] = round(min(1.0, a["agent.guilt_pressure"] + 0.08), 4)
                shifts[aid] = {"guilt_pressure": a["agent.guilt_pressure"], "alarm": a["agent.alarm"]}
            elif aid == "grace" and ws.get("day2_reckoning_done") and not ws.get("act3_grace_exposed"):
                # Act 3: once Marcus is detained, Grace's 5-year secret begins weighing on her resolve
                a["agent.guilt_pressure"] = round(min(1.0, a["agent.guilt_pressure"] + 0.09), 4)
                a["agent.alarm"] = round(min(1.0, a["agent.alarm"] + 0.11), 4)
                a["agent.defensive_resolve"] = round(max(0.20, a["agent.defensive_resolve"] - 0.06), 4)
                shifts[aid] = {"guilt_pressure": a["agent.guilt_pressure"], "alarm": a["agent.alarm"]}
            elif aid in ("clara", "evelyn", "grace") or (aid == "oliver" and ws.get("day2_reckoning_done")):
                # Casual-player anti-doom-spiral lifeline: witnesses grow uneasy under prolonged blizzard and lean toward Lyndon
                a["agent.player_trust"] = round(min(0.95, a["agent.player_trust"] + 0.08), 4)
                a["agent.defensive_resolve"] = round(max(0.15, a["agent.defensive_resolve"] - 0.06), 4)
                shifts[aid] = {"player_trust": a["agent.player_trust"]}
            inst.project_surface(interaction_id=f"{aid}-dawn-d{day_entering}")
        return shifts

    def build_prompt_affect_guidance(self, actor: str, lang: str = "zh") -> dict[str, Any]:
        """Qualitative posture summary derived via upstream ADR-0031 Surface + ExpressionMap."""
        inst = self.actors[actor]
        surf = inst.last_surface or inst.project_surface(interaction_id=f"{actor}-prompt")
        bands = surf.get("guidance") or {"directness": "moderate", "restraint": "moderate", "warmth": "moderate"}
        a = inst.current_affect
        alarm = a.get("agent.alarm", 0.2)
        trust = a.get("agent.player_trust", 0.3)
        restraint_band = bands.get("restraint", "moderate")
        directness_band = bands.get("directness", "moderate")
        warmth_band = bands.get("warmth", "moderate")
        is_en = lang == "en"

        if restraint_band == "high" and alarm >= 0.55:
            tone = (
                "Internally alarmed yet outwardly ice-cold, measured, and polite; never admit panic."
                if is_en
                else "内心已高度警觉，但凭借极强克制力在言辞上保持礼貌从容，绝不直接表露慌张。"
            )
        elif restraint_band == "low" and alarm >= 0.48:
            tone = (
                "Visibly rattled, defensive, and rushed; anxiety leaks into short, hesitant phrasing."
                if is_en
                else "情绪明显紧绷慌乱，措辞急促躲闪，紧张感会从语气与细微动作中自然流露。"
            )
        elif warmth_band == "high" or trust >= 0.65:
            tone = (
                "Earned trust through concrete evidence; willing to share sensitive facts cautiously."
                if is_en
                else "因你拿出了确凿实证而建立起信任，愿意压低声音向你吐露关键隐情。"
            )
        else:
            tone = (
                "Guarded and observant; weigh every word carefully."
                if is_en
                else "审慎观望，措辞克制，不轻易交底。"
            )
        return {
            "posture_guidance": tone,
            "surface_status": surf.get("status", "UNAVAILABLE"),
            "surface_recipe_digest": surf.get("recipe_digest"),
            "directness_band": directness_band,
            "restraint_band": restraint_band,
            "warmth_band": warmth_band,
            "alarm_band": "high" if alarm >= 0.55 else ("moderate" if alarm >= 0.35 else "low"),
            "trust_band": "high" if trust >= 0.65 else ("moderate" if trust >= 0.40 else "low"),
        }

    def get_monitor_payload(self, as_of: str | None = None) -> dict[str, Any]:
        """Read-only MR Affect, Surface, Pattern & Longitudinal Monitor payload for X-Ray Tab 2."""
        actors_out: dict[str, Any] = {}
        for aid, inst in sorted(self.actors.items()):
            intents_view: list[dict[str, Any]] = []
            for cur in inst.intent_backend.current(inst.scope):
                trans = inst.intent_backend.transitions(inst.scope, cur.intent_id)
                meta = inst.intent_meta.get(cur.intent_id, {})
                intents_view.append({
                    "intent_id": cur.intent_id,
                    "kind": cur.kind,
                    "verb": meta.get("verb", "HOLD_STEADY"),
                    "status": cur.status.value,
                    "strength": round(cur.strength, 3),
                    "reconsideration_policy": cur.reconsideration_policy.value,
                    "expires_at": cur.expires_at.strftime("%Y-%m-%dT%H:%M:%SZ") if cur.expires_at else None,
                    "defer_count": inst.defer_counts.get(cur.intent_id, 0),
                    "max_reconsiderations": inst.max_reconsiderations,
                    "cause_refs": list(cur.cause_refs),
                    "cited_sb_ids": list(meta.get("cited_sb_ids") or []),
                    "target_actor": meta.get("target_actor"),
                    "target_room": meta.get("target_room"),
                    "target_evidence": meta.get("target_evidence"),
                    "transitions": [
                        {
                            "from": t.from_status.value,
                            "to": t.to_status.value,
                            "reasons": list(t.reason_codes),
                            "at": t.occurred_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
                        }
                        for t in trans
                    ],
                })
            fast_dims = {
                k.replace("agent.", ""): round(float(v), 3)
                for k, v in inst.current_affect.items()
                if inst.dim_tiers.get(k) == "fast"
            }
            slow_dims = {
                k.replace("agent.", ""): round(float(v), 3)
                for k, v in inst.current_affect.items()
                if inst.dim_tiers.get(k) == "slow"
            }
            actors_out[aid] = {
                "persona_id": inst.persona.persona_id,
                "disposition_digest": inst.persona.persona_content_digest[:16],
                "disposition": inst.disposition.to_dict(),
                "fast_affect": fast_dims,
                "slow_state": slow_dims,
                "surface": inst.last_surface or inst.project_surface(interaction_id=f"{aid}-mon"),
                "pattern_hits": inst.last_patterns[-6:],
                "longitudinal": inst.compute_longitudinal_view(as_of_iso=as_of),
                "recent_contributions": inst.contribution_log[-8:],
                "recent_homeostasis": inst.homeostasis_log[-8:],
                "recent_appraisals": inst.appraisal_log[-6:],
                "recent_guards": inst.guard_log[-4:],
                "intents": intents_view,
            }
        return {
            "runtime_id": RUNTIME_ID,
            "mr_repo": str(self.mr_repo),
            "virtual_clock_iso": self.clock.now().strftime("%Y-%m-%dT%H:%M:%SZ"),
            "as_of": as_of or self.clock.now().strftime("%Y-%m-%dT%H:%M:%SZ"),
            "max_reconsiderations": self.max_reconsiderations,
            "actors": actors_out,
        }
