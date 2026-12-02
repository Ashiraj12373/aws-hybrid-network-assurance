from pathlib import Path
import pytest

from network_assurance.flowlogs import parse_flow_line, summarize_flow_logs


SAMPLE = Path(__file__).parents[1] / "samples" / "vpc-flow-logs.txt"


def test_sample_flow_logs_produce_expected_classification_counts():
    summary = summarize_flow_logs(SAMPLE.read_text(encoding="utf-8").splitlines())
    assert summary.records_parsed == 12
    assert summary.accepted_records == 6
    assert summary.rejected_records == 6
    assert summary.rejected_management_port_attempts == 5
    assert summary.rejected_source_ips == 5
    assert summary.unique_source_ips == 11
    assert summary.malformed_lines == 0
    assert summary.skipped_lines == 1


def test_flow_log_byte_count_is_non_negative():
    summary = summarize_flow_logs(SAMPLE.read_text(encoding="utf-8").splitlines())
    assert summary.total_bytes == 44020


def test_parser_normalizes_ipv4_and_action():
    line = SAMPLE.read_text(encoding="utf-8").splitlines()[0].replace("ACCEPT", "accept")
    record = parse_flow_line(line)
    assert record.action == "ACCEPT"
    assert record.destination_port == 443


def test_parser_rejects_short_record():
    with pytest.raises(ValueError, match="at least 14 fields"):
        parse_flow_line("2 123 eni-1 10.0.0.1")


def test_parser_rejects_invalid_ip_address():
    line = SAMPLE.read_text(encoding="utf-8").splitlines()[0].replace("10.20.1.10", "999.0.0.1", 1)
    with pytest.raises(ValueError):
        parse_flow_line(line)


def test_parser_rejects_port_out_of_range():
    line = SAMPLE.read_text(encoding="utf-8").splitlines()[0].replace("51000 443", "70000 443")
    with pytest.raises(ValueError, match="Port"):
        parse_flow_line(line)


def test_parser_rejects_unknown_action():
    line = SAMPLE.read_text(encoding="utf-8").splitlines()[0].replace("ACCEPT", "UNKNOWN")
    with pytest.raises(ValueError, match="Unsupported action"):
        parse_flow_line(line)


def test_summary_tracks_malformed_and_skipped_lines():
    lines = SAMPLE.read_text(encoding="utf-8").splitlines() + ["broken row", "SKIPDATA"]
    summary = summarize_flow_logs(lines)
    assert summary.malformed_lines == 1
    assert summary.skipped_lines == 2
