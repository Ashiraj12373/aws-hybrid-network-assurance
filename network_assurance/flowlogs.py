"""Parser and summary metrics for AWS VPC Flow Logs (version 2 space-delimited format)."""
from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass
import ipaddress
from typing import Iterable


@dataclass(frozen=True)
class FlowRecord:
    source: str
    destination: str
    source_port: int
    destination_port: int
    protocol: int
    packets: int
    bytes: int
    action: str
    start: int
    end: int


@dataclass(frozen=True)
class FlowSummary:
    records_parsed: int
    accepted_records: int
    rejected_records: int
    total_bytes: int
    unique_source_ips: int
    rejected_source_ips: int
    rejected_management_port_attempts: int
    malformed_lines: int
    skipped_lines: int

    def to_dict(self) -> dict:
        return asdict(self)


def parse_flow_line(line: str) -> FlowRecord:
    fields = line.split()
    if len(fields) < 14:
        raise ValueError(f"Expected at least 14 fields, received {len(fields)}")
    # Version 2 field order: version, account, interface, srcaddr, dstaddr,
    # srcport, dstport, protocol, packets, bytes, start, end, action, log-status.
    source = str(ipaddress.ip_address(fields[3]))
    destination = str(ipaddress.ip_address(fields[4]))
    action = fields[12].upper()
    if action not in {"ACCEPT", "REJECT"}:
        raise ValueError(f"Unsupported action: {action}")
    values = [int(fields[i]) for i in (5, 6, 7, 8, 9, 10, 11)]
    src_port, dst_port, protocol, packets, byte_count, start, end = values
    if not (0 <= src_port <= 65535 and 0 <= dst_port <= 65535):
        raise ValueError("Port outside valid TCP/UDP range")
    if min(protocol, packets, byte_count, start, end) < 0 or end < start:
        raise ValueError("Invalid negative counters or time range")
    return FlowRecord(source, destination, src_port, dst_port, protocol, packets, byte_count, action, start, end)


def summarize_flow_logs(lines: Iterable[str]) -> FlowSummary:
    records: list[FlowRecord] = []
    malformed = 0
    skipped = 0
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        if line.upper() in {"NODATA", "SKIPDATA"}:
            skipped += 1
            continue
        try:
            records.append(parse_flow_line(line))
        except (ValueError, TypeError):
            malformed += 1
    actions = Counter(record.action for record in records)
    rejected = [record for record in records if record.action == "REJECT"]
    management_ports = {22, 3389, 5985, 5986}
    return FlowSummary(
        records_parsed=len(records),
        accepted_records=actions["ACCEPT"],
        rejected_records=actions["REJECT"],
        total_bytes=sum(record.bytes for record in records),
        unique_source_ips=len({record.source for record in records}),
        rejected_source_ips=len({record.source for record in rejected}),
        rejected_management_port_attempts=sum(1 for record in rejected if record.destination_port in management_ports),
        malformed_lines=malformed,
        skipped_lines=skipped,
    )
