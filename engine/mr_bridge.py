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
    """Implements Mind-Runtime SemanticAppraisalModelPort deterministically."""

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

        pool_set = set(trusted_evidence_pool)
        grounded_refs = tuple(r for r in self._signal.evidence_refs if r in pool_set)
        return AppraisalModelProposal(
            meanings=self._signal.meanings,
            valence=self._signal.valence,
            relationship_relevance=self._signal.relationship_relevance,
            salience=self._signal.salience,
            appraisal_confidence=self._signal.confidence,
            supporting_evidence_refs=grounded_refs,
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
        for d in cfg["dimensions"]:
            dim = d["dimension"]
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
        self.persona = PersonaProfile(
            persona_id=cfg["persona_id"],
            dimensions=tuple(dim_profiles),
            version=int(cfg.get("version", 1)),
            behavioral_disposition=self.disposition,
            schema_version=2,
        )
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
        self.state_version: int = 1
        self.step_seq: int = 0
        self.defer_counts: dict[str, int] = {}
        self.intent_meta: dict[str, dict[str, Any]] = {}
        self.contribution_log: list[dict[str, Any]] = []
        self.homeostasis_log: list[dict[str, Any]] = []
        self.appraisal_log: list[dict[str, Any]] = []
        self.guard_log: list[dict[str, Any]] = []
        self.last_expression: str | None = None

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
        self.state_version = int(data.get("state_version", 1))
        self.step_seq = int(data.get("step_seq", 0))
        self.defer_counts = {str(k): int(v) for k, v in (data.get("defer_counts") or {}).items()}
        self.intent_meta = dict(data.get("intent_meta") or {})
        self.contribution_log = list(data.get("contribution_log") or [])[-24:]
        self.homeostasis_log = list(data.get("homeostasis_log") or [])[-24:]
        self.appraisal_log = list(data.get("appraisal_log") or [])[-20:]
        self.guard_log = list(data.get("guard_log") or [])[-16:]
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
    ) -> dict[str, Any]:
        """Run one full in-process Mind-Runtime cognitive step for one actor."""
        from mind_runtime.contracts import (
            AppraisalPath,
            IntentEngineInput,
            IntentStatus,
            ProjectedMindState,
            RuntimeState,
            SemanticAppraisalContext,
            SemanticEventCandidate,
            Situation,
            SyncFields,
        )
        from mind_runtime.dynamics.engine import Impulse
        from mind_runtime.emotional_transition.appraisal import SemanticAppraisalProducer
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

        situation = Situation(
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
            history=None,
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

        # ---- 4. Build ProjectedMindState & run DeterministicIntentEngine ----
        inst.state_version += 1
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

        admitted_candidates: list[dict[str, Any]] = []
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
            "current_affect": {k: round(float(v), 4) for k, v in inst.current_affect.items()},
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

    def build_prompt_affect_guidance(self, actor: str, lang: str = "zh") -> dict[str, Any]:
        """Qualitative posture summary for local LLM prompts (Rule #2: zero raw float leaks)."""
        inst = self.actors[actor]
        a = inst.current_affect
        restraint = inst.disposition.expressive_restraint
        alarm = a.get("agent.alarm", 0.2)
        trust = a.get("agent.player_trust", 0.3)
        agitation = a.get("agent.agitation", 0.2)
        is_en = lang == "en"

        if restraint >= 0.80 and alarm >= 0.55:
            tone = (
                "Internally alarmed yet outwardly ice-cold, measured, and polite; never admit panic."
                if is_en
                else "内心已高度警觉，但凭借极强克制力在言辞上保持礼貌从容，绝不直接表露慌张。"
            )
        elif agitation >= 0.58 and restraint < 0.45:
            tone = (
                "Visibly rattled, defensive, and rushed; anxiety leaks into short, hesitant phrasing."
                if is_en
                else "情绪明显紧绷慌乱，措辞急促躲闪，紧张感会从语气与细微动作中自然流露。"
            )
        elif trust >= 0.65:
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
            "restraint_band": "high" if restraint >= 0.75 else ("low" if restraint <= 0.40 else "moderate"),
            "alarm_band": "high" if alarm >= 0.55 else ("moderate" if alarm >= 0.35 else "low"),
            "trust_band": "high" if trust >= 0.65 else ("moderate" if trust >= 0.40 else "low"),
        }

    def get_monitor_payload(self) -> dict[str, Any]:
        """Read-only MR Affect & Intent Monitor payload for X-Ray Tab 2."""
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
            "max_reconsiderations": self.max_reconsiderations,
            "actors": actors_out,
        }
