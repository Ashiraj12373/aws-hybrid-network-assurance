"""Offline network policy checks for the AWS hub-and-spoke reference design."""
from __future__ import annotations

import ipaddress
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Finding:
    code: str
    passed: bool
    detail: str


def _network(value: str):
    return ipaddress.ip_network(value, strict=True)


def validate_design(design: dict[str, Any]) -> list[Finding]:
    findings: list[Finding] = []

    def add(code: str, passed: bool, detail: str) -> None:
        findings.append(Finding(code, bool(passed), detail))

    add("project_name", bool(design.get("project")), "Project metadata is present")
    az_count = design.get("availability_zone_count")
    add("multi_az", isinstance(az_count, int) and 2 <= az_count <= 3, f"AZ count: {az_count}; expected 2 or 3")

    vpcs = design.get("vpcs", {})
    parsed_vpcs = {}
    for name in ("hub", "spoke"):
        try:
            network = _network(vpcs[name]["cidr"])
            parsed_vpcs[name] = network
            add(f"{name}_cidr_valid", True, f"{name} CIDR {network} is canonical")
        except (KeyError, ValueError, TypeError) as exc:
            add(f"{name}_cidr_valid", False, f"Invalid {name} CIDR: {exc}")
    if "hub" in parsed_vpcs and "spoke" in parsed_vpcs:
        add("vpc_cidrs_non_overlapping", not parsed_vpcs["hub"].overlaps(parsed_vpcs["spoke"]), f"Hub {parsed_vpcs['hub']} / spoke {parsed_vpcs['spoke']}")

    all_subnets: dict[str, list[tuple[str, Any]]] = {"hub": [], "spoke": []}
    subnet_sets = {
        "hub": {"public_subnets": vpcs.get("hub", {}).get("public_subnets", []), "private_subnets": vpcs.get("hub", {}).get("private_subnets", [])},
        "spoke": {"private_subnets": vpcs.get("spoke", {}).get("private_subnets", [])},
    }
    for vpc_name, groups in subnet_sets.items():
        parent = parsed_vpcs.get(vpc_name)
        for group_name, cidrs in groups.items():
            add(f"{vpc_name}_{group_name}_az_coverage", len(cidrs) >= (az_count if isinstance(az_count, int) else 2), f"{len(cidrs)} subnets for {az_count} AZs")
            for index, cidr in enumerate(cidrs):
                code = f"{vpc_name}_{group_name}_{index}_valid"
                try:
                    subnet = _network(cidr)
                    inside = parent is not None and subnet.subnet_of(parent)
                    add(code, inside, f"{subnet} is within {parent}")
                    if inside:
                        all_subnets[vpc_name].append((f"{group_name}[{index}]", subnet))
                except (ValueError, TypeError) as exc:
                    add(code, False, f"Invalid subnet CIDR: {exc}")
        subnet_entries = all_subnets[vpc_name]
        overlaps = []
        for idx, (left_name, left_net) in enumerate(subnet_entries):
            for right_name, right_net in subnet_entries[idx + 1:]:
                if left_net.overlaps(right_net):
                    overlaps.append((left_name, right_name))
        add(f"{vpc_name}_subnets_non_overlapping", not overlaps, f"Overlapping subnet pairs: {overlaps}")

    tgw = design.get("transit_gateway", {})
    bgp_asn = tgw.get("bgp_asn")
    add("tgw_bgp_asn_valid", isinstance(bgp_asn, int) and 1 <= bgp_asn <= 4294967294, f"Transit Gateway ASN: {bgp_asn}")
    route_targets = {(route.get("destination"), route.get("target")) for route in tgw.get("routes", [])}
    for name, network in parsed_vpcs.items():
        add(f"tgw_route_{name}_present", (str(network), name) in route_targets, f"Route for {network} targets {name}")
    allowed_targets = {"hub", "spoke"}
    invalid_targets = sorted({target for _, target in route_targets if target not in allowed_targets})
    add("tgw_route_targets_valid", not invalid_targets, f"Unknown targets: {invalid_targets}")

    features = design.get("features", {})
    nat_enabled = bool(features.get("nat_gateway_enabled"))
    default_to_hub = bool(features.get("spoke_default_route_to_hub"))
    default_route_present = ("0.0.0.0/0", "hub") in route_targets
    add("spoke_egress_route_coherent", (not default_to_hub and not default_route_present) or (default_to_hub and nat_enabled and default_route_present), "Spoke default egress requires a TGW default route and NAT egress in the hub")
    if features.get("site_to_site_vpn_enabled"):
        gateway_ip = features.get("customer_gateway_ip")
        try:
            ipaddress.ip_address(gateway_ip)
            ip_valid = True
        except (ValueError, TypeError):
            ip_valid = False
        add("vpn_customer_gateway_ip_valid", ip_valid, f"Customer gateway IP: {gateway_ip}")
        vpn_asn = features.get("customer_gateway_bgp_asn")
        add("vpn_customer_gateway_asn_valid", isinstance(vpn_asn, int) and 1 <= vpn_asn <= 4294967294, f"Customer gateway BGP ASN: {vpn_asn}")
        on_prem_cidrs = features.get("on_prem_cidrs", [])
        add("vpn_on_prem_routes_present", bool(on_prem_cidrs), f"On-premises prefixes: {on_prem_cidrs}")
        invalid_on_prem = []
        parsed_on_prem = []
        for cidr in on_prem_cidrs:
            try:
                parsed_cidr = _network(cidr)
                parsed_on_prem.append(parsed_cidr)
            except (ValueError, TypeError):
                invalid_on_prem.append(cidr)
        add("vpn_on_prem_routes_valid", not invalid_on_prem, f"Invalid on-premises CIDRs: {invalid_on_prem}")
        overlap_pairs = []
        all_local_networks = list(parsed_vpcs.values())
        for remote in parsed_on_prem:
            if any(remote.overlaps(local) for local in all_local_networks):
                overlap_pairs.append(str(remote))
        for index, remote in enumerate(parsed_on_prem):
            if any(remote.overlaps(other) for other in parsed_on_prem[index + 1:]):
                overlap_pairs.append(f"duplicate/overlapping:{remote}")
        add("vpn_on_prem_routes_non_overlapping", not overlap_pairs, f"Overlapping remote prefixes: {overlap_pairs}")
    else:
        add("vpn_disabled_by_default", True, "Site-to-site VPN is opt-in")

    ingress = design.get("security_group_ingress", [])
    add("security_group_ingress_present", bool(ingress), f"{len(ingress)} ingress rules")
    for index, rule in enumerate(ingress):
        cidr = rule.get("cidr", "")
        try:
            parsed = ipaddress.ip_network(cidr, strict=True)
            not_world_open = parsed.prefixlen > 0
            add(f"ingress_{index}_not_world_open", not_world_open, f"{rule.get('purpose')}: {parsed}")
        except (ValueError, TypeError):
            add(f"ingress_{index}_cidr_valid", False, f"Invalid security group source CIDR: {cidr}")
        if rule.get("from_port") == 22 or rule.get("to_port") == 22:
            try:
                parsed = _network(cidr)
                add(f"ingress_{index}_ssh_restricted", parsed.prefixlen >= 24, f"SSH source {parsed}; at least /24 restriction required")
            except (ValueError, TypeError):
                add(f"ingress_{index}_ssh_restricted", False, "SSH source CIDR is invalid")

    flow_logs = design.get("flow_logs", {})
    add("flow_logs_enabled", flow_logs.get("enabled") is True, "VPC Flow Logs must be enabled")
    add("flow_logs_all_traffic", flow_logs.get("traffic_type") == "ALL", f"Traffic type: {flow_logs.get('traffic_type')}")
    retention = flow_logs.get("retention_days")
    add("flow_logs_retention", isinstance(retention, int) and retention >= 30, f"Retention: {retention} days; minimum 30")
    add("flow_logs_encrypted", flow_logs.get("encryption") in {"aws-managed", "customer-managed"}, f"Encryption: {flow_logs.get('encryption')}")

    return findings
