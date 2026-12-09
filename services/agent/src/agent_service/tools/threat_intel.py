"""Threat intelligence enrichment tool for IP addresses and file hashes."""

from __future__ import annotations

import ipaddress
import logging

import httpx

from contracts.schemas import ThreatIntelFinding

logger = logging.getLogger(__name__)

# Deterministic local reputation intelligence for offline dev, demos, and golden evals.
_KNOWN_IP_INTEL: dict[str, tuple[str, str]] = {
    "185.220.101.45": (
        "malicious",
        "Known Tor exit node / high-volume DDoS & botnet proxy (94% abuse confidence).",
    ),
    "45.155.205.91": (
        "malicious",
        "Reported across 40+ sensors for automated SSH credential brute-forcing.",
    ),
    "198.51.100.23": (
        "suspicious",
        "External scanner observed probing SMB (445) and RDP (3389) endpoints.",
    ),
    "203.0.113.77": (
        "suspicious",
        "TEST-NET external IP with anomalous port probing; no prior benign baseline.",
    ),
}

_KNOWN_HASH_INTEL: dict[str, tuple[str, str]] = {
    "44d88612fea8a8f36de82e1278abb02f": (
        "malicious",
        "EICAR / known test malware signature flagged by multiple AV engines.",
    ),
}


class ThreatIntelClient:
    """Queries optional live threat intel (AbuseIPDB) with deterministic local fallback."""

    def __init__(self, abuseipdb_api_key: str = "", timeout_seconds: float = 4.0) -> None:
        self.abuseipdb_api_key = abuseipdb_api_key.strip()
        self.timeout_seconds = timeout_seconds

    def lookup_ip(self, ip: str) -> ThreatIntelFinding:
        """Return reputation intel for an IPv4/IPv6 address."""
        if self._is_private_or_loopback(ip):
            return ThreatIntelFinding(
                indicator=ip,
                indicator_type="ip",
                reputation="clean",
                source="rfc1918-internal-check",
                summary="Internal/private network address; not an external threat feed indicator.",
            )

        if self.abuseipdb_api_key:
            live = self._query_abuseipdb(ip)
            if live is not None:
                return live

        if ip in _KNOWN_IP_INTEL:
            reputation, summary = _KNOWN_IP_INTEL[ip]
            return ThreatIntelFinding(
                indicator=ip,
                indicator_type="ip",
                reputation=reputation,  # type: ignore[arg-type]
                source="local-threat-intel-cache",
                summary=summary,
            )

        return ThreatIntelFinding(
            indicator=ip,
            indicator_type="ip",
            reputation="unknown",
            source="local-threat-intel-cache",
            summary="No prior threat intelligence hits found for this external IP.",
        )

    def lookup_hash(self, file_hash: str) -> ThreatIntelFinding:
        """Return reputation intel for an MD5/SHA256 hash."""
        normalized = file_hash.strip().lower()
        if normalized in _KNOWN_HASH_INTEL:
            reputation, summary = _KNOWN_HASH_INTEL[normalized]
            return ThreatIntelFinding(
                indicator=normalized,
                indicator_type="hash",
                reputation=reputation,  # type: ignore[arg-type]
                source="local-threat-intel-cache",
                summary=summary,
            )

        return ThreatIntelFinding(
            indicator=normalized,
            indicator_type="hash",
            reputation="unknown",
            source="local-threat-intel-cache",
            summary="Hash not present in local malware feed.",
        )

    @staticmethod
    def _is_private_or_loopback(ip: str) -> bool:
        try:
            addr = ipaddress.ip_address(ip)
            return addr.is_private or addr.is_loopback
        except ValueError:
            return False

    def _query_abuseipdb(self, ip: str) -> ThreatIntelFinding | None:
        try:
            resp = httpx.get(
                "https://api.abuseipdb.com/api/v2/check",
                headers={"Key": self.abuseipdb_api_key, "Accept": "application/json"},
                params={"ipAddress": ip, "maxAgeInDays": "90"},
                timeout=self.timeout_seconds,
            )
            resp.raise_for_status()
            data = resp.json().get("data", {})
            score = int(data.get("abuseConfidenceScore", 0))
            reports = int(data.get("totalReports", 0))
            reputation = (
                "malicious" if score >= 75 else "suspicious" if score >= 25 else "clean"
            )
            return ThreatIntelFinding(
                indicator=ip,
                indicator_type="ip",
                reputation=reputation,  # type: ignore[arg-type]
                source="abuseipdb-v2",
                summary=f"AbuseIPDB score {score}% across {reports} reports.",
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("AbuseIPDB lookup failed for %s, falling back locally: %s", ip, exc)
            return None
