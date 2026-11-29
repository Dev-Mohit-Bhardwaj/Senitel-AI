"""Temporal Attack Progression Detection Engine for SENTINEL AI."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple


# Configurable mapping from dataset attack labels to behavioral security stages
DEFAULT_STAGE_MAPPING: Dict[str, str] = {
    "BENIGN": "BENIGN",
    "NORMAL": "BENIGN",
    "PORTSCAN": "RECONNAISSANCE",
    "RECONNAISSANCE": "RECONNAISSANCE",
    "ANALYSIS": "RECONNAISSANCE",
    "FTP-PATATOR": "CREDENTIAL_ACCESS",
    "SSH-PATATOR": "CREDENTIAL_ACCESS",
    "WEB ATTACK - BRUTE FORCE": "CREDENTIAL_ACCESS",
    "BRUTE FORCE": "CREDENTIAL_ACCESS",
    "WEB ATTACK - XSS": "EXPLOITATION",
    "WEB ATTACK - SQL INJECTION": "EXPLOITATION",
    "INFILTRATION": "EXPLOITATION",
    "HEARTBLEED": "EXPLOITATION",
    "EXPLOITS": "EXPLOITATION",
    "FUZZERS": "EXPLOITATION",
    "BACKDOORS": "EXPLOITATION",
    "SHELLCODE": "EXPLOITATION",
    "BOT": "COMMAND_AND_CONTROL",
    "WORMS": "COMMAND_AND_CONTROL",
    "DDOS": "IMPACT_DOS",
    "DOS HULK": "IMPACT_DOS",
    "DOS GOLDENEYE": "IMPACT_DOS",
    "DOS SLOWLORIS": "IMPACT_DOS",
    "DOS SLOWHTTPTEST": "IMPACT_DOS",
    "DOS": "IMPACT_DOS",
}

# Configurable meaningful behavioral transitions (stage_from, stage_to) -> rule description & weight
DEFAULT_TRANSITION_RULES: Dict[Tuple[str, str], Dict[str, Any]] = {
    ("RECONNAISSANCE", "CREDENTIAL_ACCESS"): {
        "name": "Reconnaissance -> Authentication Probing",
        "description": "Service/port discovery followed by repeated authentication-targeted activity.",
        "weight": 0.25,
    },
    ("RECONNAISSANCE", "EXPLOITATION"): {
        "name": "Reconnaissance -> Exploitation-Related Activity",
        "description": "Discovery activity followed by web/service exploitation patterns.",
        "weight": 0.30,
    },
    ("RECONNAISSANCE", "IMPACT_DOS"): {
        "name": "Reconnaissance -> Service Disruption Behavior",
        "description": "Discovery probing followed by high-volume denial-of-service behavior.",
        "weight": 0.24,
    },
    ("CREDENTIAL_ACCESS", "EXPLOITATION"): {
        "name": "Authentication Attempts -> Exploitation Activity",
        "description": "Repeated credential-targeted traffic followed by suspicious access/exploitation.",
        "weight": 0.32,
    },
    ("CREDENTIAL_ACCESS", "COMMAND_AND_CONTROL"): {
        "name": "Authentication Attempts -> Outbound Beaconing/Bot Pattern",
        "description": "Credential probing followed by anomalous bot/command-channel traffic.",
        "weight": 0.34,
    },
    ("EXPLOITATION", "COMMAND_AND_CONTROL"): {
        "name": "Exploitation Activity -> Suspicious Outbound Bot Traffic",
        "description": "Exploitation-related flows followed by persistent bot/C2-like communication.",
        "weight": 0.35,
    },
    ("EXPLOITATION", "IMPACT_DOS"): {
        "name": "Exploitation Activity -> Denial-of-Service Behavior",
        "description": "Exploitation attempts followed by disruptive volumetric traffic.",
        "weight": 0.26,
    },
}


def parse_event_timestamp(raw_ts: Optional[str]) -> Tuple[Optional[datetime], bool]:
    """Parse ISO or CICIDS day-first timestamp into UTC datetime; return (dt, is_synthetic_fallback)."""
    if raw_ts is None or str(raw_ts).strip() in ("", "None", "nan", "NaT"):
        return None, True
    text = str(raw_ts).strip()
    for fmt in (
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%dT%H:%M:%S.%f",
        "%Y-%m-%d %H:%M:%S",
        "%d/%m/%Y %H:%M:%S",
        "%d/%m/%Y %H:%M",
    ):
        try:
            dt = datetime.strptime(text, fmt)
            return dt.replace(tzinfo=timezone.utc), False
        except ValueError:
            continue
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc), False
    except ValueError:
        return None, True


def map_attack_stage(prediction: str, stage_mapping: Optional[Dict[str, str]] = None) -> str:
    mapping = stage_mapping or DEFAULT_STAGE_MAPPING
    norm = str(prediction).strip().upper()
    if norm in mapping:
        return mapping[norm]
    if "BENIGN" in norm or "NORMAL" in norm:
        return "BENIGN"
    if "SCAN" in norm or "RECON" in norm:
        return "RECONNAISSANCE"
    if "PATATOR" in norm or "BRUTE" in norm:
        return "CREDENTIAL_ACCESS"
    if "DOS" in norm:
        return "IMPACT_DOS"
    if "BOT" in norm:
        return "COMMAND_AND_CONTROL"
    return "EXPLOITATION"


@dataclass
class SecurityEventRecord:
    event_id: str
    flow_id: str
    prediction: str
    confidence: float
    timestamp_raw: Optional[str]
    source_ip: Optional[str] = None
    destination_ip: Optional[str] = None
    source_port: Optional[int] = None
    destination_port: Optional[int] = None
    protocol: Optional[str] = None
    parsed_ts: Optional[datetime] = field(default=None, init=False)
    missing_timestamp: bool = field(default=False, init=False)
    stage: str = field(default="BENIGN", init=False)

    def __post_init__(self) -> None:
        dt, missing = parse_event_timestamp(self.timestamp_raw)
        self.parsed_ts = dt
        self.missing_timestamp = missing
        self.stage = map_attack_stage(self.prediction)


class AttackProgressionEngine:
    """
    Sliding-window temporal correlation and progression assessment engine.
    Evaluates suspicious flow sequences without fabricating confirmed attack chains.
    """

    def __init__(
        self,
        window_seconds: int = 300,
        min_confidence_for_correlation: float = 0.45,
        stage_mapping: Optional[Dict[str, str]] = None,
        transition_rules: Optional[Dict[Tuple[str, str], Dict[str, Any]]] = None,
    ) -> None:
        self.window_seconds = window_seconds
        self.min_confidence_for_correlation = min_confidence_for_correlation
        self.stage_mapping = stage_mapping or DEFAULT_STAGE_MAPPING
        self.transition_rules = transition_rules or DEFAULT_TRANSITION_RULES

    def analyze_events(self, events: List[SecurityEventRecord]) -> List[Dict[str, Any]]:
        """
        Analyze a collection of security events:
        1. Filter benign/low-confidence noise while tracking presence
        2. Order events chronologically (preserving arrival order when timestamps missing)
        3. Group by best available endpoint correlation key
        4. Slice into sliding temporal windows and assess evidence-based progression
        """
        suspicious = [
            e
            for e in events
            if e.stage != "BENIGN" and e.confidence >= self.min_confidence_for_correlation
        ]
        if not suspicious:
            return []

        # Sort chronologically when timestamps exist; preserve arrival order for missing timestamps
        indexed = list(enumerate(suspicious))
        indexed.sort(
            key=lambda pair: (
                1 if pair[1].parsed_ts is None else 0,
                pair[1].parsed_ts.timestamp() if pair[1].parsed_ts is not None else 0.0,
                pair[0],
            )
        )
        ordered_events = [pair[1] for pair in indexed]

        # Correlate by best available endpoint key
        groups: Dict[str, Tuple[str, List[SecurityEventRecord]]] = {}
        for ev in ordered_events:
            corr_key, corr_type = self._correlation_key(ev)
            if corr_key not in groups:
                groups[corr_key] = (corr_type, [])
            groups[corr_key][1].append(ev)

        cases: List[Dict[str, Any]] = []
        for corr_key, (corr_type, group_events) in groups.items():
            # Split into sliding windows if timestamps are available and span > window_seconds
            windows = self._split_into_windows(group_events)
            for win_idx, win_events in enumerate(windows):
                assessment = self._assess_window(corr_key, corr_type, win_events, win_idx)
                cases.append(assessment)

        cases.sort(key=lambda c: (c["risk_score"], c["event_count"]), reverse=True)
        return cases

    @staticmethod
    def _clean_ip(ip: Optional[str]) -> Optional[str]:
        if ip is None:
            return None
        val = str(ip).strip()
        if not val or val.lower() in ("none", "nan", "unknown", "null"):
            return None
        return val

    def _correlation_key(self, ev: SecurityEventRecord) -> Tuple[str, str]:
        src = self._clean_ip(ev.source_ip)
        dst = self._clean_ip(ev.destination_ip)
        if src and dst:
            return f"pair:{src}->{dst}", "SOURCE_DESTINATION_PAIR"
        if src:
            return f"src:{src}", "SOURCE_ENDPOINT_ONLY"
        if dst:
            return f"dst:{dst}", "DESTINATION_ENDPOINT_ONLY"
        proto = (ev.protocol or "UNKNOWN").strip()
        port = str(ev.destination_port) if ev.destination_port is not None else "ANY"
        return f"service:{proto}:{port}", "SERVICE_PORT_FALLBACK"

    def _split_into_windows(self, events: List[SecurityEventRecord]) -> List[List[SecurityEventRecord]]:
        if len(events) <= 1:
            return [events]

        windows: List[List[SecurityEventRecord]] = []
        current: List[SecurityEventRecord] = []
        window_start: Optional[datetime] = None

        for ev in events:
            if ev.parsed_ts is None:
                # Without timestamps, keep correlated by endpoint in one batch with explicit warning
                current.append(ev)
                continue
            if window_start is None:
                window_start = ev.parsed_ts
                current.append(ev)
            elif (ev.parsed_ts - window_start).total_seconds() <= self.window_seconds:
                current.append(ev)
            else:
                windows.append(current)
                current = [ev]
                window_start = ev.parsed_ts

        if current:
            windows.append(current)
        return windows

    def _assess_window(
        self,
        corr_key: str,
        corr_type: str,
        win_events: List[SecurityEventRecord],
        win_idx: int,
    ) -> Dict[str, Any]:
        stages_sequence: List[str] = []
        categories_sequence: List[str] = []
        time_gaps_sec: List[Optional[float]] = []
        missing_ts_count = 0

        for i, ev in enumerate(win_events):
            stages_sequence.append(ev.stage)
            categories_sequence.append(ev.prediction)
            if ev.missing_timestamp:
                missing_ts_count += 1
            if i == 0:
                time_gaps_sec.append(None)
            else:
                prev = win_events[i - 1]
                if ev.parsed_ts is not None and prev.parsed_ts is not None:
                    gap = max(0.0, (ev.parsed_ts - prev.parsed_ts).total_seconds())
                    time_gaps_sec.append(round(gap, 2))
                else:
                    time_gaps_sec.append(None)

        # Unique ordered stages
        distinct_stages: List[str] = []
        for st in stages_sequence:
            if not distinct_stages or distinct_stages[-1] != st:
                distinct_stages.append(st)

        # Evaluate transition rules across observed stage progression
        matched_transitions: List[Dict[str, Any]] = []
        seen_pairs = set()
        for i in range(len(stages_sequence)):
            for j in range(i + 1, len(stages_sequence)):
                pair = (stages_sequence[i], stages_sequence[j])
                if pair[0] != pair[1] and pair in self.transition_rules and pair not in seen_pairs:
                    seen_pairs.add(pair)
                    rule = self.transition_rules[pair]
                    matched_transitions.append(
                        {
                            "from_stage": pair[0],
                            "to_stage": pair[1],
                            "rule_name": rule["name"],
                            "description": rule["description"],
                            "weight": rule["weight"],
                        }
                    )

        event_count = len(win_events)
        mean_conf = sum(e.confidence for e in win_events) / max(1, event_count)
        valid_gaps = [g for g in time_gaps_sec if g is not None]
        span_seconds = round(sum(valid_gaps), 2) if valid_gaps else 0.0

        # Evidence-based risk scoring
        count_score = min(0.28, 0.06 * event_count)
        endpoint_score = {
            "SOURCE_DESTINATION_PAIR": 0.20,
            "SOURCE_ENDPOINT_ONLY": 0.14,
            "DESTINATION_ENDPOINT_ONLY": 0.12,
            "SERVICE_PORT_FALLBACK": 0.06,
        }.get(corr_type, 0.08)

        transition_score = min(0.38, sum(t["weight"] for t in matched_transitions))
        if not matched_transitions and len(set(stages_sequence)) >= 2:
            transition_score = 0.16

        proximity_score = 0.0
        if event_count >= 2 and valid_gaps:
            avg_gap = sum(valid_gaps) / len(valid_gaps)
            proximity_score = 0.10 if avg_gap <= 60 else (0.06 if avg_gap <= self.window_seconds else 0.02)

        confidence_factor = 0.85 + 0.15 * mean_conf
        risk_score = round(
            min(1.0, (count_score + endpoint_score + transition_score + proximity_score) * confidence_factor),
            4,
        )

        # Assign progression status based strictly on accumulated evidence
        if matched_transitions and event_count >= 3 and risk_score >= 0.65:
            status = "HIGH_RISK_PROGRESSION"
        elif matched_transitions or (event_count >= 3 and risk_score >= 0.42) or (event_count >= 5):
            status = "POTENTIAL_PROGRESSION"
        elif event_count >= 1:
            status = "SUSPICIOUS"
        else:
            status = "NORMAL"

        evidence: List[str] = [
            f"Observed {event_count} suspicious flow(s) correlated via {corr_type.replace('_', ' ').lower()} ({corr_key}).",
            f"Mean ML classification confidence across sequence: {mean_conf:.1%}.",
        ]
        if matched_transitions:
            names = ", ".join(t["rule_name"] for t in matched_transitions)
            evidence.append(f"Detected stage transition pattern(s): {names}.")
        elif event_count >= 2:
            evidence.append(
                f"Repeated {stages_sequence[0]} activity ({event_count} events) within {span_seconds}s window."
            )
        else:
            evidence.append("Isolated suspicious event; no multi-stage progression observed yet.")

        if corr_type in ("SOURCE_ENDPOINT_ONLY", "DESTINATION_ENDPOINT_ONLY", "SERVICE_PORT_FALLBACK"):
            evidence.append("Partial endpoint metadata available; correlation confidence adjusted accordingly.")
        if missing_ts_count > 0:
            evidence.append(
                f"{missing_ts_count} event(s) lacked valid timestamps and were evaluated in arrival order."
            )

        src_ips = sorted({ip for e in win_events if (ip := self._clean_ip(e.source_ip))})
        dst_ips = sorted({ip for e in win_events if (ip := self._clean_ip(e.destination_ip))})

        first_ts = next((e.timestamp_raw for e in win_events if e.timestamp_raw), None)
        last_ts = next((e.timestamp_raw for e in reversed(win_events) if e.timestamp_raw), None)

        case_hash = hashlib.sha1(f"{corr_key}:{win_idx}:{first_ts}:{event_count}".encode()).hexdigest()[:10].upper()

        timeline = [
            {
                "step": idx + 1,
                "event_id": ev.event_id,
                "flow_id": ev.flow_id,
                "timestamp": ev.timestamp_raw,
                "prediction": ev.prediction,
                "stage": ev.stage,
                "confidence": round(ev.confidence, 4),
                "source_ip": self._clean_ip(ev.source_ip),
                "destination_ip": self._clean_ip(ev.destination_ip),
                "destination_port": ev.destination_port,
                "protocol": ev.protocol,
                "gap_from_previous_sec": time_gaps_sec[idx],
            }
            for idx, ev in enumerate(win_events)
        ]

        return {
            "case_id": f"PROG-{case_hash}",
            "correlation_key": corr_key,
            "correlation_type": corr_type,
            "status": status,
            "risk_score": risk_score,
            "event_count": event_count,
            "mean_confidence": round(mean_conf, 4),
            "window_span_seconds": span_seconds,
            "first_seen": first_ts,
            "last_seen": last_ts,
            "source_ips": src_ips,
            "destination_ips": dst_ips,
            "attack_stages": distinct_stages,
            "attack_categories": list(dict.fromkeys(categories_sequence)),
            "matched_transitions": matched_transitions,
            "evidence": evidence,
            "disclaimer": (
                "Progression status reflects temporal and endpoint correlation of ML-classified "
                "network flows; it does not confirm attacker identity or intent."
            ),
            "timeline": timeline,
        }
