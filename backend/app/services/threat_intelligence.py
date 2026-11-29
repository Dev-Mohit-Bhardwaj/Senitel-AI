"""Evidence-based Threat Intelligence integration (MITRE ATT&CK, CAPEC, NVD/CVE)."""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

from backend.app.core.config import get_settings
from backend.app.core.logging import get_logger

logger = get_logger("threat_intelligence")

# Curated verified reference catalog from official MITRE ATT&CK & CAPEC definitions
# Used for evidence-based mapping and offline resilience; live STIX sync enriches this cache when network is available.
MITRE_REFERENCE_CATALOG: List[Dict[str, Any]] = [
    {
        "technique_id": "T1046",
        "name": "Network Service Discovery",
        "tactic": "Discovery",
        "description": "Adversaries may attempt to get a listing of services running on remote hosts and local network infrastructure devices, including port and vulnerability scanning.",
        "url": "https://attack.mitre.org/techniques/T1046/",
        "platforms": ["Linux", "Windows", "macOS", "Network"],
        "related_attack_labels": ["PortScan", "Reconnaissance", "Analysis"],
    },
    {
        "technique_id": "T1110",
        "name": "Brute Force",
        "tactic": "Credential Access",
        "description": "Adversaries may use brute force techniques to gain access to accounts when passwords are unknown or when password hashes are obtained.",
        "url": "https://attack.mitre.org/techniques/T1110/",
        "platforms": ["Linux", "Windows", "SaaS", "Network"],
        "related_attack_labels": ["FTP-Patator", "SSH-Patator", "Web Attack - Brute Force", "Brute Force"],
    },
    {
        "technique_id": "T1498",
        "name": "Network Denial of Service",
        "tactic": "Impact",
        "description": "Adversaries may perform Network Denial of Service (DoS) attacks to degrade or block the availability of targeted resources to users.",
        "url": "https://attack.mitre.org/techniques/T1498/",
        "platforms": ["Linux", "Windows", "macOS", "Network"],
        "related_attack_labels": ["DDoS", "DoS"],
    },
    {
        "technique_id": "T1499",
        "name": "Endpoint Denial of Service",
        "tactic": "Impact",
        "description": "Adversaries may perform Endpoint Denial of Service (DoS) attacks to degrade or block the availability of services to users by exhausting application or OS resources.",
        "url": "https://attack.mitre.org/techniques/T1499/",
        "platforms": ["Linux", "Windows", "macOS", "Containers"],
        "related_attack_labels": ["DoS Hulk", "DoS GoldenEye", "DoS slowloris", "DoS Slowhttptest"],
    },
    {
        "technique_id": "T1190",
        "name": "Exploit Public-Facing Application",
        "tactic": "Initial Access",
        "description": "Adversaries may attempt to exploit a weakness in an Internet-facing host or system to initially access a network, such as SQL injection or web vulnerabilities.",
        "url": "https://attack.mitre.org/techniques/T1190/",
        "platforms": ["Linux", "Windows", "Containers", "IaaS"],
        "related_attack_labels": ["Web Attack - Sql Injection", "Web Attack - XSS", "Heartbleed", "Exploits"],
    },
    {
        "technique_id": "T1071",
        "name": "Application Layer Protocol",
        "tactic": "Command and Control",
        "description": "Adversaries may communicate using OSI application layer protocols to avoid detection/network filtering by blending in with existing traffic.",
        "url": "https://attack.mitre.org/techniques/T1071/",
        "platforms": ["Linux", "Windows", "macOS"],
        "related_attack_labels": ["Bot", "Infiltration"],
    },
    {
        "technique_id": "T1041",
        "name": "Exfiltration Over C2 Channel",
        "tactic": "Exfiltration",
        "description": "Adversaries may steal data by exfiltrating it over an existing command and control channel.",
        "url": "https://attack.mitre.org/techniques/T1041/",
        "platforms": ["Linux", "Windows", "macOS"],
        "related_attack_labels": ["Infiltration", "Bot", "Backdoors"],
    },
]

CAPEC_REFERENCE_CATALOG: List[Dict[str, Any]] = [
    {
        "capec_id": "CAPEC-300",
        "name": "Port Scanning",
        "severity": "Low",
        "description": "An adversary uses a combination of techniques to probe network ports and infer running services and firewall configurations.",
        "url": "https://capec.mitre.org/data/definitions/300.html",
        "related_mitre": ["T1046"],
        "related_attack_labels": ["PortScan", "Reconnaissance"],
    },
    {
        "capec_id": "CAPEC-112",
        "name": "Brute Force",
        "severity": "Medium",
        "description": "An adversary tries many possible authentication values systematically to gain unauthorized access.",
        "url": "https://capec.mitre.org/data/definitions/112.html",
        "related_mitre": ["T1110"],
        "related_attack_labels": ["FTP-Patator", "SSH-Patator", "Web Attack - Brute Force"],
    },
    {
        "capec_id": "CAPEC-125",
        "name": "Flooding",
        "severity": "High",
        "description": "An adversary consumes network bandwidth or service capacity by sending overwhelming volumes of requests or malformed packets.",
        "url": "https://capec.mitre.org/data/definitions/125.html",
        "related_mitre": ["T1498"],
        "related_attack_labels": ["DDoS", "DoS", "DoS Hulk", "DoS GoldenEye"],
    },
    {
        "capec_id": "CAPEC-469",
        "name": "HTTP DoS",
        "severity": "High",
        "description": "An adversary sends slow, incomplete, or resource-intensive HTTP requests to exhaust web server connection pools.",
        "url": "https://capec.mitre.org/data/definitions/469.html",
        "related_mitre": ["T1499"],
        "related_attack_labels": ["DoS slowloris", "DoS Slowhttptest"],
    },
    {
        "capec_id": "CAPEC-66",
        "name": "SQL Injection",
        "severity": "High",
        "description": "An adversary crafts input that alters backend SQL queries executed by an application.",
        "url": "https://capec.mitre.org/data/definitions/66.html",
        "related_mitre": ["T1190"],
        "related_attack_labels": ["Web Attack - Sql Injection"],
    },
    {
        "capec_id": "CAPEC-63",
        "name": "Cross-Site Scripting (XSS)",
        "severity": "Medium",
        "description": "An adversary embeds malicious scripts into web responses executed by victim browsers.",
        "url": "https://capec.mitre.org/data/definitions/63.html",
        "related_mitre": ["T1190"],
        "related_attack_labels": ["Web Attack - XSS"],
    },
    {
        "capec_id": "CAPEC-94",
        "name": "Adversary in the Middle / Protocol Manipulation",
        "severity": "High",
        "description": "An adversary exploits protocol implementation weaknesses (such as TLS heartbeat memory disclosure) or establishes covert channels.",
        "url": "https://capec.mitre.org/data/definitions/94.html",
        "related_mitre": ["T1190", "T1071"],
        "related_attack_labels": ["Heartbleed", "Infiltration", "Bot"],
    },
]


class ThreatIntelligenceService:
    """Provides evidence-based MITRE ATT&CK, CAPEC, and NVD/CVE intelligence with caching."""

    NVD_API_URL = "https://services.nvd.nist.gov/rest/json/cves/2.0"
    MITRE_STIX_URL = "https://raw.githubusercontent.com/mitre-attack/attack-stix-data/master/enterprise-attack/enterprise-attack.json"

    def __init__(self, cache_dir: Optional[Path] = None, timeout: Optional[float] = None) -> None:
        settings = get_settings()
        self.cache_dir = cache_dir or settings.THREAT_INTEL_CACHE_DIR
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.timeout = timeout or settings.THREAT_INTEL_TIMEOUT_SECONDS
        self.nvd_api_key = settings.NVD_API_KEY
        self._last_nvd_request_ts = 0.0
        self._nvd_cache_file = self.cache_dir / "nvd_cve_cache.json"
        self._mitre_cache_file = self.cache_dir / "mitre_attack_cache.json"

    def _load_json_cache(self, path: Path) -> Dict[str, Any]:
        if not path.exists():
            return {}
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}

    def _save_json_cache(self, path: Path, data: Dict[str, Any]) -> None:
        try:
            path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except OSError as exc:
            logger.warning("Failed to persist threat intel cache %s: %s", path, exc)

    def get_mitre_techniques(
        self,
        query: Optional[str] = None,
        tactic: Optional[str] = None,
        sync_live: bool = False,
    ) -> Dict[str, Any]:
        """Return MITRE ATT&CK techniques from live/cached STIX or verified reference catalog."""
        source_status = "verified_reference_catalog"
        sync_message = "Using verified MITRE ATT&CK reference definitions."
        catalog = list(MITRE_REFERENCE_CATALOG)

        cached = self._load_json_cache(self._mitre_cache_file)
        if cached.get("techniques") and not sync_live:
            catalog = cached["techniques"]
            source_status = "cached_official_stix"
            sync_message = f"Loaded {len(catalog)} MITRE ATT&CK techniques from local STIX cache."
        elif sync_live:
            live_result = self._try_sync_mitre_stix()
            if live_result["ok"]:
                catalog = live_result["techniques"]
                source_status = "live_official_stix"
                sync_message = f"Synchronized {len(catalog)} techniques from official MITRE ATT&CK STIX feed."
            else:
                source_status = "offline_reference_fallback"
                sync_message = f"Live MITRE STIX feed unavailable ({live_result['error']}); using verified local catalog."

        filtered = catalog
        if query:
            q = query.strip().lower()
            filtered = [
                t
                for t in filtered
                if q in t["technique_id"].lower()
                or q in t["name"].lower()
                or q in t["description"].lower()
                or any(q in lbl.lower() for lbl in t.get("related_attack_labels", []))
            ]
        if tactic:
            tac = tactic.strip().lower()
            filtered = [t for t in filtered if tac in t.get("tactic", "").lower()]

        return {
            "source": "MITRE ATT&CK",
            "official_url": "https://attack.mitre.org/",
            "source_status": source_status,
            "message": sync_message,
            "count": len(filtered),
            "items": filtered,
        }

    def _try_sync_mitre_stix(self) -> Dict[str, Any]:
        """Attempt bounded download of official MITRE ATT&CK STIX data; never crash on failure."""
        try:
            with httpx.Client(timeout=self.timeout, follow_redirects=True) as client:
                resp = client.get(self.MITRE_STIX_URL)
                resp.raise_for_status()
                bundle = resp.json()

            label_hints = {t["technique_id"]: t.get("related_attack_labels", []) for t in MITRE_REFERENCE_CATALOG}
            techniques: List[Dict[str, Any]] = []
            for obj in bundle.get("objects", []):
                if obj.get("type") != "attack-pattern" or obj.get("revoked") or obj.get("x_mitre_deprecated"):
                    continue
                ext_refs = obj.get("external_references", [])
                mitre_ref = next((r for r in ext_refs if r.get("source_name") == "mitre-attack"), None)
                if not mitre_ref:
                    continue
                tech_id = mitre_ref.get("external_id", "")
                if not tech_id or "." in tech_id:
                    continue
                phases = [p.get("phase_name", "").replace("-", " ").title() for p in obj.get("kill_chain_phases", [])]
                techniques.append(
                    {
                        "technique_id": tech_id,
                        "name": obj.get("name", ""),
                        "tactic": ", ".join(phases) or "Enterprise",
                        "description": (obj.get("description", "") or "")[:450],
                        "url": mitre_ref.get("url", f"https://attack.mitre.org/techniques/{tech_id}/"),
                        "platforms": obj.get("x_mitre_platforms", []),
                        "related_attack_labels": label_hints.get(tech_id, []),
                    }
                )
            if techniques:
                self._save_json_cache(
                    self._mitre_cache_file,
                    {
                        "synced_at_utc": datetime.now(timezone.utc).isoformat(),
                        "techniques": techniques,
                    },
                )
                return {"ok": True, "techniques": techniques}
            return {"ok": False, "error": "Empty STIX bundle returned."}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def get_capec_patterns(
        self,
        query: Optional[str] = None,
        severity: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Return CAPEC attack patterns filtered by query/severity."""
        filtered = list(CAPEC_REFERENCE_CATALOG)
        if query:
            q = query.strip().lower()
            filtered = [
                c
                for c in filtered
                if q in c["capec_id"].lower()
                or q in c["name"].lower()
                or q in c["description"].lower()
                or any(q in lbl.lower() for lbl in c.get("related_attack_labels", []))
            ]
        if severity:
            sev = severity.strip().lower()
            filtered = [c for c in filtered if c.get("severity", "").lower() == sev]

        return {
            "source": "CAPEC",
            "official_url": "https://capec.mitre.org/",
            "source_status": "verified_reference_catalog",
            "message": "CAPEC attack pattern definitions aligned with MITRE ATT&CK.",
            "count": len(filtered),
            "items": filtered,
        }

    def lookup_cve(
        self,
        cve_id: Optional[str] = None,
        keyword: Optional[str] = None,
        limit: int = 10,
    ) -> Dict[str, Any]:
        """
        Query NVD 2.0 CVE API with caching, rate limiting, timeout, and graceful offline degradation.
        Never fabricates CVEs when NVD is unreachable.
        """
        cache = self._load_json_cache(self._nvd_cache_file)
        cache_key = f"id:{cve_id}" if cve_id else f"kw:{(keyword or 'network').lower()}:{limit}"

        if cache_key in cache:
            entry = cache[cache_key]
            return {
                "source": "NVD / CVE",
                "official_url": "https://nvd.nist.gov/",
                "source_status": "cached",
                "message": "Returned cached NVD vulnerability intelligence.",
                "count": len(entry.get("items", [])),
                "items": entry.get("items", []),
            }

        # Enforce polite NVD API rate limiting
        min_gap = 0.7 if self.nvd_api_key else 6.2
        elapsed = time.monotonic() - self._last_nvd_request_ts
        if self._last_nvd_request_ts > 0 and elapsed < min_gap:
            time.sleep(min_gap - elapsed)

        params: Dict[str, Any] = {"resultsPerPage": min(max(1, limit), 20)}
        if cve_id:
            params["cveId"] = cve_id.strip().upper()
        elif keyword:
            params["keywordSearch"] = keyword.strip()
        else:
            return {
                "source": "NVD / CVE",
                "official_url": "https://nvd.nist.gov/",
                "source_status": "ready",
                "message": "Provide a CVE ID (e.g. CVE-2014-0160) or vulnerability keyword to query NVD.",
                "count": 0,
                "items": [],
            }

        headers = {"User-Agent": "SENTINEL-AI/1.0"}
        if self.nvd_api_key:
            headers["apiKey"] = self.nvd_api_key

        try:
            self._last_nvd_request_ts = time.monotonic()
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.get(self.NVD_API_URL, params=params, headers=headers)
                resp.raise_for_status()
                payload = resp.json()

            items = self._parse_nvd_vulnerabilities(payload)
            cache[cache_key] = {
                "fetched_at_utc": datetime.now(timezone.utc).isoformat(),
                "items": items,
            }
            self._save_json_cache(self._nvd_cache_file, cache)
            return {
                "source": "NVD / CVE",
                "official_url": "https://nvd.nist.gov/",
                "source_status": "live",
                "message": f"Retrieved {len(items)} record(s) from official NVD 2.0 API.",
                "count": len(items),
                "items": items,
            }
        except Exception as exc:
            logger.warning("NVD API unavailable for %s: %s", cache_key, exc)
            return {
                "source": "NVD / CVE",
                "official_url": "https://nvd.nist.gov/",
                "source_status": "unavailable",
                "message": f"Official NVD API could not be reached ({type(exc).__name__}: {exc}). Core ML detection remains fully operational.",
                "count": 0,
                "items": [],
            }

    @staticmethod
    def _parse_nvd_vulnerabilities(payload: Dict[str, Any]) -> List[Dict[str, Any]]:
        results: List[Dict[str, Any]] = []
        for wrapper in payload.get("vulnerabilities", []):
            cve = wrapper.get("cve", {})
            cve_id = cve.get("id", "")
            descs = cve.get("descriptions", [])
            en_desc = next((d.get("value", "") for d in descs if d.get("lang") == "en"), "")
            metrics = cve.get("metrics", {})
            cvss_score = None
            severity = "UNKNOWN"
            for key in ("cvssMetricV31", "cvssMetricV30", "cvssMetricV2"):
                metric_list = metrics.get(key)
                if metric_list:
                    data = metric_list[0].get("cvssData", {})
                    cvss_score = data.get("baseScore")
                    severity = data.get("baseSeverity") or metric_list[0].get("baseSeverity", "UNKNOWN")
                    break
            refs = [r.get("url") for r in cve.get("references", [])[:4] if r.get("url")]
            results.append(
                {
                    "cve_id": cve_id,
                    "description": en_desc,
                    "cvss_score": cvss_score,
                    "severity": str(severity).upper(),
                    "published": cve.get("published"),
                    "last_modified": cve.get("lastModified"),
                    "references": refs,
                    "url": f"https://nvd.nist.gov/vuln/detail/{cve_id}",
                }
            )
        return results

    def map_attack_to_intelligence(
        self,
        attack_category: str,
        confidence: float,
        destination_port: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Map a predicted attack category to candidate MITRE ATT&CK and CAPEC entries
        strictly when sufficient behavioral evidence exists.
        """
        norm = attack_category.strip().lower()
        if norm in ("benign", "normal") or confidence < 0.50:
            return {
                "mitre_techniques": [],
                "capec_patterns": [],
                "cve_note": "No CVE assigned: benign or low-confidence flow without vulnerability evidence.",
            }

        mitre_matches = []
        for tech in MITRE_REFERENCE_CATALOG:
            labels_lower = [l.lower() for l in tech.get("related_attack_labels", [])]
            if norm in labels_lower or any(lbl in norm for lbl in labels_lower):
                evidence = (
                    f"Behavioral match for predicted category '{attack_category}' "
                    f"(classifier confidence {confidence:.1%}"
                    + (f", dst_port={destination_port}" if destination_port else "")
                    + ")."
                )
                mitre_matches.append(
                    {
                        "technique_id": tech["technique_id"],
                        "name": tech["name"],
                        "tactic": tech["tactic"],
                        "url": tech["url"],
                        "mapping_confidence": round(min(0.95, confidence * 0.92), 3),
                        "evidence": evidence,
                    }
                )

        capec_matches = []
        for cap in CAPEC_REFERENCE_CATALOG:
            labels_lower = [l.lower() for l in cap.get("related_attack_labels", [])]
            if norm in labels_lower or any(lbl in norm for lbl in labels_lower):
                capec_matches.append(
                    {
                        "capec_id": cap["capec_id"],
                        "name": cap["name"],
                        "severity": cap["severity"],
                        "url": cap["url"],
                    }
                )

        cve_note = (
            "Heartbleed traffic signature warrants checking CVE-2014-0160 via NVD lookup."
            if "heartbleed" in norm
            else "No specific CVE automatically attributed from flow-level telemetry alone."
        )

        return {
            "mitre_techniques": mitre_matches,
            "capec_patterns": capec_matches,
            "cve_note": cve_note,
        }
