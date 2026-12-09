"""Network flow input contract and numeric feature extraction."""

from __future__ import annotations

from datetime import UTC, datetime

import numpy as np
from pydantic import BaseModel, Field

FEATURE_NAMES: tuple[str, ...] = (
    "dst_port",
    "flow_duration_ms",
    "total_fwd_packets",
    "total_bwd_packets",
    "fwd_packet_len_mean",
    "bwd_packet_len_mean",
    "syn_flag_count",
    "ack_flag_count",
    "bytes_per_sec",
    "packets_per_sec",
)


class FlowRecord(BaseModel):
    """Single network flow record scored by the ML intrusion detector."""

    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    src_ip: str = Field(..., min_length=1)
    dst_ip: str = Field(..., min_length=1)
    dst_port: int = Field(..., ge=0, le=65535)
    protocol: str = Field(default="TCP", min_length=1)
    flow_duration_ms: float = Field(..., ge=0.0)
    total_fwd_packets: int = Field(..., ge=0)
    total_bwd_packets: int = Field(..., ge=0)
    fwd_packet_len_mean: float = Field(..., ge=0.0)
    bwd_packet_len_mean: float = Field(..., ge=0.0)
    syn_flag_count: int = Field(..., ge=0)
    ack_flag_count: int = Field(..., ge=0)
    bytes_per_sec: float = Field(..., ge=0.0)
    packets_per_sec: float = Field(..., ge=0.0)


def flows_to_matrix(flows: list[FlowRecord]) -> np.ndarray:
    """Convert a list of FlowRecord objects into a 2D float64 feature matrix."""
    rows = [
        [
            float(f.dst_port),
            f.flow_duration_ms,
            float(f.total_fwd_packets),
            float(f.total_bwd_packets),
            f.fwd_packet_len_mean,
            f.bwd_packet_len_mean,
            float(f.syn_flag_count),
            float(f.ack_flag_count),
            f.bytes_per_sec,
            f.packets_per_sec,
        ]
        for f in flows
    ]
    return np.asarray(rows, dtype=np.float64)
