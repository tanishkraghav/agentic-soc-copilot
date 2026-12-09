"""MITRE ATT&CK technique enrichment and recommended containment playbooks."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class MitreContext:
    """Structured MITRE ATT&CK reference entry."""

    technique_id: str
    name: str
    tactic: str
    description: str
    recommended_actions: tuple[str, ...]


_MITRE_CATALOG: dict[str, MitreContext] = {
    "T1498": MitreContext(
        technique_id="T1498",
        name="Network Denial of Service",
        tactic="Impact",
        description="High-volume traffic aimed at exhausting network bandwidth or service slots.",
        recommended_actions=(
            "Rate-limit or block source IP at edge firewall/WAF",
            "Enable upstream DDoS mitigation profile on targeted VIPs",
        ),
    ),
    "T1110": MitreContext(
        technique_id="T1110",
        name="Brute Force",
        tactic="Credential Access",
        description="Repeated authentication attempts against SSH/RDP/web login services.",
        recommended_actions=(
            "Block offending source IP on perimeter firewall",
            "Verify auth logs for any successful login from source IP",
            "Enforce key-based SSH auth and fail2ban/lockout policy",
        ),
    ),
    "T1046": MitreContext(
        technique_id="T1046",
        name="Network Service Discovery",
        tactic="Discovery",
        description="Port/service enumeration probing exposed hosts and open ports.",
        recommended_actions=(
            "Review firewall rules for exposed non-standard ports",
            "Monitor source IP for follow-on exploitation attempts",
        ),
    ),
    "T1190": MitreContext(
        technique_id="T1190",
        name="Exploit Public-Facing Application",
        tactic="Initial Access",
        description="Attempted exploitation of exposed web/API services.",
        recommended_actions=(
            "Inspect WAF and application access logs for payload traces",
            "Block source IP and verify service patch level",
        ),
    ),
    "T1021": MitreContext(
        technique_id="T1021",
        name="Remote Services",
        tactic="Lateral Movement",
        description="Suspicious access targeting SMB (445), RDP (3389), or SSH (22).",
        recommended_actions=(
            "Restrict administrative ports to VPN/bastion subnets",
            "Audit host session and process creation logs on target IPs",
        ),
    ),
}


def lookup_mitre_technique(technique_id: str) -> MitreContext:
    """Return MITRE ATT&CK metadata for a technique ID, or a safe fallback."""
    key = technique_id.strip().upper()
    if key in _MITRE_CATALOG:
        return _MITRE_CATALOG[key]

    return MitreContext(
        technique_id=key,
        name="Unmapped Technique",
        tactic="Unknown",
        description="Technique ID not in local MITRE catalog; requires analyst verification.",
        recommended_actions=(
            "Inspect raw packet/flow logs for protocol and payload context",
            "Correlate target host telemetry before taking containment action",
        ),
    )
