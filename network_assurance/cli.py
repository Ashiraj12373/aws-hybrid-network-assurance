from __future__ import annotations

import argparse
import json
from pathlib import Path

from .flowlogs import summarize_flow_logs
from .policy import validate_design


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="netassure", description="AWS network design preflight and VPC Flow Log analyzer")
    sub = parser.add_subparsers(dest="command", required=True)
    validate = sub.add_parser("validate", help="Run offline network architecture and security policy checks")
    validate.add_argument("--config", default="config/topology.json")
    analyze = sub.add_parser("flowlogs", help="Analyze a VPC Flow Logs text export")
    analyze.add_argument("--input", default="samples/vpc-flow-logs.txt")
    analyze.add_argument("--json-out", default="reports/flowlog-summary.json")
    args = parser.parse_args(argv)

    if args.command == "validate":
        try:
            design = json.loads(Path(args.config).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"ERROR: could not read design: {exc}")
            return 2
        findings = validate_design(design)
        failures = [finding for finding in findings if not finding.passed]
        print(f"Design: {design.get('project', 'Unnamed')}")
        print(f"Automated policy checks: {len(findings)}")
        for finding in findings:
            print(f"{'PASS' if finding.passed else 'FAIL'}  {finding.code} - {finding.detail}")
        print(f"\nResult: {len(findings) - len(failures)}/{len(findings)} checks passed")
        return 1 if failures else 0

    try:
        lines = Path(args.input).read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        print(f"ERROR: could not read flow logs: {exc}")
        return 2
    summary = summarize_flow_logs(lines)
    out = Path(args.json_out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary.to_dict(), indent=2) + "\n", encoding="utf-8")
    print("VPC Flow Logs summary")
    for key, value in summary.to_dict().items():
        print(f"{key}: {value}")
    print(f"\nJSON report: {out}")
    return 0 if summary.records_parsed else 1


if __name__ == "__main__":
    raise SystemExit(main())
