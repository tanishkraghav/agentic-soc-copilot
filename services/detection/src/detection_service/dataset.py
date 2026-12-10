"""Synthetic CICIDS-style network flow generator for training & imbalanced evals."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import numpy as np

from detection_service.features import FlowRecord

ATTACK_CLASSES: tuple[str, ...] = (
    "BENIGN",
    "DDoS",
    "SSH-Patator",
    "PortScan",
    "WebAttack",
    "Remote-Scan",
)


def _sample_flow(
    attack_class: str,
    rng: np.random.Generator,
    timestamp: datetime,
) -> FlowRecord:
    """Generate one realistic flow profile with controlled class overlap."""
    if attack_class == "BENIGN":
        dst_port = int(rng.choice([80, 443, 443, 53, 8080]))
        dur = float(rng.uniform(40.0, 2200.0))
        fwd_pkts = int(rng.integers(4, 30))
        bwd_pkts = int(rng.integers(3, 28))
        fwd_len = float(rng.uniform(120.0, 680.0))
        bwd_len = float(rng.uniform(150.0, 950.0))
        syn = int(rng.integers(1, 2))
        ack = int(rng.integers(2, 16))
        bps = float(rng.uniform(800.0, 45_000.0))
        pps = float(rng.uniform(5.0, 120.0))
        src_ip = str(rng.choice(["10.0.2.15", "10.0.2.18", "10.0.3.22", "10.0.4.10"]))
    elif attack_class == "DDoS":
        dst_port = int(rng.choice([80, 443]))
        dur = float(rng.uniform(120.0, 900.0))
        fwd_pkts = int(rng.integers(120, 900))
        bwd_pkts = int(rng.integers(0, 6))
        fwd_len = float(rng.uniform(40.0, 140.0))
        bwd_len = float(rng.uniform(0.0, 60.0))
        syn = int(rng.integers(20, 180))
        ack = int(rng.integers(0, 5))
        bps = float(rng.uniform(120_000.0, 950_000.0))
        pps = float(rng.uniform(900.0, 6500.0))
        src_ip = "185.220.101.45"
    elif attack_class == "SSH-Patator":
        dst_port = 22
        dur = float(rng.uniform(300.0, 1800.0))
        fwd_pkts = int(rng.integers(18, 65))
        bwd_pkts = int(rng.integers(10, 45))
        fwd_len = float(rng.uniform(60.0, 150.0))
        bwd_len = float(rng.uniform(70.0, 180.0))
        syn = int(rng.integers(2, 6))
        ack = int(rng.integers(10, 40))
        bps = float(rng.uniform(4000.0, 24_000.0))
        pps = float(rng.uniform(40.0, 180.0))
        src_ip = "45.155.205.91"
    elif attack_class == "PortScan":
        dst_port = int(rng.choice([21, 23, 8080, 8443, 9000, 3306]))
        dur = float(rng.uniform(1.0, 25.0))
        fwd_pkts = int(rng.integers(1, 4))
        bwd_pkts = int(rng.integers(0, 2))
        fwd_len = float(rng.uniform(40.0, 74.0))
        bwd_len = float(rng.uniform(0.0, 54.0))
        syn = int(rng.integers(1, 3))
        ack = int(rng.integers(0, 2))
        bps = float(rng.uniform(1500.0, 18_000.0))
        pps = float(rng.uniform(80.0, 450.0))
        src_ip = "203.0.113.77"
    elif attack_class == "WebAttack":
        dst_port = int(rng.choice([80, 443, 8080]))
        dur = float(rng.uniform(150.0, 1400.0))
        fwd_pkts = int(rng.integers(12, 42))
        bwd_pkts = int(rng.integers(8, 30))
        fwd_len = float(rng.uniform(420.0, 1280.0))
        bwd_len = float(rng.uniform(180.0, 620.0))
        syn = 1
        ack = int(rng.integers(8, 28))
        bps = float(rng.uniform(18_000.0, 85_000.0))
        pps = float(rng.uniform(25.0, 140.0))
        src_ip = "198.51.100.88"
    else:  # Remote-Scan (SMB / RDP probing)
        dst_port = int(rng.choice([445, 3389]))
        dur = float(rng.uniform(10.0, 120.0))
        fwd_pkts = int(rng.integers(3, 12))
        bwd_pkts = int(rng.integers(1, 6))
        fwd_len = float(rng.uniform(54.0, 160.0))
        bwd_len = float(rng.uniform(40.0, 140.0))
        syn = int(rng.integers(2, 6))
        ack = int(rng.integers(1, 6))
        bps = float(rng.uniform(2500.0, 22_000.0))
        pps = float(rng.uniform(35.0, 240.0))
        src_ip = "198.51.100.23"

    return FlowRecord(
        timestamp=timestamp,
        src_ip=src_ip,
        dst_ip=f"10.0.1.{int(rng.integers(10, 40))}",
        dst_port=dst_port,
        protocol="TCP",
        flow_duration_ms=round(dur, 2),
        total_fwd_packets=fwd_pkts,
        total_bwd_packets=bwd_pkts,
        fwd_packet_len_mean=round(fwd_len, 2),
        bwd_packet_len_mean=round(bwd_len, 2),
        syn_flag_count=syn,
        ack_flag_count=ack,
        bytes_per_sec=round(bps, 2),
        packets_per_sec=round(pps, 2),
    )


def generate_labeled_flows(
    *,
    counts_by_class: dict[str, int],
    seed: int = 42,
    base_time: datetime | None = None,
) -> tuple[list[FlowRecord], list[str]]:
    """Generate shuffled labeled flow samples matching the requested class counts."""
    rng = np.random.default_rng(seed)
    t0 = base_time or datetime(2026, 12, 9, 8, 0, 0, tzinfo=UTC)
    flows: list[FlowRecord] = []
    labels: list[str] = []

    idx = 0
    for cls_name, count in counts_by_class.items():
        for _ in range(count):
            flows.append(_sample_flow(cls_name, rng, t0 + timedelta(seconds=idx)))
            labels.append(cls_name)
            idx += 1

    perm = rng.permutation(len(flows))
    return [flows[i] for i in perm], [labels[i] for i in perm]
