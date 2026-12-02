from pathlib import Path

from network_assurance.cli import main


def test_cli_validate_and_flowlog_report(tmp_path, capsys):
    root = Path(__file__).parents[1]
    code = main(["validate", "--config", str(root / "config" / "topology.json")])
    output = capsys.readouterr().out
    assert code == 0
    assert "checks passed" in output

    report = tmp_path / "flowlog-summary.json"
    code = main(["flowlogs", "--input", str(root / "samples" / "vpc-flow-logs.txt"), "--json-out", str(report)])
    output = capsys.readouterr().out
    assert code == 0
    assert "rejected_management_port_attempts: 5" in output
    assert report.exists()


def test_terraform_contains_required_networking_and_observability_resources():
    root = Path(__file__).parents[1] / "terraform"
    source = "\n".join(path.read_text(encoding="utf-8") for path in root.glob("*.tf"))
    for token in (
        'resource "aws_vpc"',
        'resource "aws_ec2_transit_gateway"',
        'resource "aws_ec2_transit_gateway_vpc_attachment"',
        'resource "aws_route"',
        'resource "aws_security_group"',
        'resource "aws_flow_log"',
        'resource "aws_vpn_connection"',
        'resource "aws_nat_gateway"',
    ):
        assert token in source


def test_terraform_defaults_do_not_create_costly_nat_or_vpn():
    variables = (Path(__file__).parents[1] / "terraform" / "variables.tf").read_text(encoding="utf-8")
    assert 'variable "enable_nat_gateways"' in variables
    assert 'default     = false' in variables
    assert 'variable "enable_site_to_site_vpn"' in variables
