"""Tests for MITRE ATT&CK, CAPEC, and NVD/CVE threat intelligence service."""

from __future__ import annotations

from pathlib import Path

from backend.app.services.threat_intelligence import ThreatIntelligenceService


def test_mitre_and_capec_catalogs_return_verified_entries(tmp_path: Path):
    svc = ThreatIntelligenceService(cache_dir=tmp_path)
    mitre = svc.get_mitre_techniques(query="T1046")
    assert mitre["count"] >= 1
    assert mitre["items"][0]["technique_id"] == "T1046"

    capec = svc.get_capec_patterns(query="Brute Force")
    assert capec["count"] >= 1
    assert capec["items"][0]["capec_id"] == "CAPEC-112"


def test_evidence_based_attack_mapping_skips_benign_and_low_confidence(tmp_path: Path):
    svc = ThreatIntelligenceService(cache_dir=tmp_path)
    benign_map = svc.map_attack_to_intelligence("BENIGN", 0.99)
    assert benign_map["mitre_techniques"] == []
    assert benign_map["capec_patterns"] == []

    low_conf = svc.map_attack_to_intelligence("DDoS", 0.30)
    assert low_conf["mitre_techniques"] == []

    ddos_map = svc.map_attack_to_intelligence("DDoS", 0.96, destination_port=80)
    assert any(t["technique_id"] == "T1498" for t in ddos_map["mitre_techniques"])
    assert any(c["capec_id"] == "CAPEC-125" for c in ddos_map["capec_patterns"])


def test_nvd_lookup_graceful_failure_when_offline(tmp_path: Path, monkeypatch):
    svc = ThreatIntelligenceService(cache_dir=tmp_path, timeout=1.0)

    def _fail(*args, **kwargs):
        raise RuntimeError("Simulated offline network")

    monkeypatch.setattr("httpx.Client.get", _fail)
    res = svc.lookup_cve(cve_id="CVE-2014-0160")
    assert res["source_status"] == "unavailable"
    assert res["items"] == []
    assert "Core ML detection remains fully operational" in res["message"]
