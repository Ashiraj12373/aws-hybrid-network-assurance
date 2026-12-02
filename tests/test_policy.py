from network_assurance.policy import validate_design


def failed_codes(design):
    return {finding.code for finding in validate_design(design) if not finding.passed}


def test_reference_design_passes_every_policy_check(design):
    results = validate_design(design)
    assert len(results) >= 20
    assert all(finding.passed for finding in results)


def test_hub_and_spoke_vpc_cidrs_do_not_overlap(design):
    design["vpcs"]["spoke"]["cidr"] = "10.0.64.0/18"
    assert "vpc_cidrs_non_overlapping" in failed_codes(design)


def test_invalid_vpc_cidr_is_rejected(design):
    design["vpcs"]["hub"]["cidr"] = "10.0.0.0/16.1"
    assert "hub_cidr_valid" in failed_codes(design)


def test_design_requires_multiple_availability_zones(design):
    design["availability_zone_count"] = 1
    assert "multi_az" in failed_codes(design)


def test_hub_public_subnets_cover_each_az(design):
    design["vpcs"]["hub"]["public_subnets"] = ["10.0.0.0/24"]
    assert "hub_public_subnets_az_coverage" in failed_codes(design)


def test_spoke_subnet_must_be_inside_spoke_vpc(design):
    design["vpcs"]["spoke"]["private_subnets"][0] = "10.30.16.0/24"
    assert "spoke_private_subnets_0_valid" in failed_codes(design)


def test_overlapping_private_subnets_are_rejected(design):
    design["vpcs"]["hub"]["private_subnets"][1] = "10.0.16.128/25"
    assert "hub_subnets_non_overlapping" in failed_codes(design)


def test_transit_gateway_requires_hub_route(design):
    design["transit_gateway"]["routes"] = [r for r in design["transit_gateway"]["routes"] if r["target"] != "hub"]
    assert "tgw_route_hub_present" in failed_codes(design)


def test_transit_gateway_requires_spoke_route(design):
    design["transit_gateway"]["routes"] = [r for r in design["transit_gateway"]["routes"] if r["target"] != "spoke"]
    assert "tgw_route_spoke_present" in failed_codes(design)


def test_transit_gateway_bgp_asn_range_is_enforced(design):
    design["transit_gateway"]["bgp_asn"] = 0
    assert "tgw_bgp_asn_valid" in failed_codes(design)


def test_ssh_ingress_rejects_world_open_source(design):
    design["security_group_ingress"][1]["cidr"] = "0.0.0.0/0"
    codes = failed_codes(design)
    assert "ingress_1_not_world_open" in codes
    assert "ingress_1_ssh_restricted" in codes


def test_invalid_ingress_cidr_is_rejected(design):
    design["security_group_ingress"][0]["cidr"] = "10.0.0.0/33"
    assert "ingress_0_cidr_valid" in failed_codes(design)


def test_flow_logs_must_be_enabled(design):
    design["flow_logs"]["enabled"] = False
    assert "flow_logs_enabled" in failed_codes(design)


def test_flow_logs_must_capture_all_traffic(design):
    design["flow_logs"]["traffic_type"] = "REJECT"
    assert "flow_logs_all_traffic" in failed_codes(design)


def test_flow_log_retention_minimum_is_enforced(design):
    design["flow_logs"]["retention_days"] = 7
    assert "flow_logs_retention" in failed_codes(design)


def test_flow_logs_require_encryption(design):
    design["flow_logs"]["encryption"] = "none"
    assert "flow_logs_encrypted" in failed_codes(design)


def test_spoke_egress_requires_nat_and_tgw_default_route(design):
    design["features"]["spoke_default_route_to_hub"] = True
    assert "spoke_egress_route_coherent" in failed_codes(design)


def test_spoke_egress_passes_when_nat_and_default_route_are_configured(design):
    design["features"]["spoke_default_route_to_hub"] = True
    design["features"]["nat_gateway_enabled"] = True
    design["transit_gateway"]["routes"].append({"destination": "0.0.0.0/0", "target": "hub"})
    assert "spoke_egress_route_coherent" not in failed_codes(design)


def test_unknown_tgw_target_is_rejected(design):
    design["transit_gateway"]["routes"].append({"destination": "192.0.2.0/24", "target": "internet"})
    assert "tgw_route_targets_valid" in failed_codes(design)


def test_optional_vpn_requires_valid_customer_gateway_ip(design):
    design["features"]["site_to_site_vpn_enabled"] = True
    design["features"]["customer_gateway_ip"] = "not-an-ip"
    assert "vpn_customer_gateway_ip_valid" in failed_codes(design)


def test_optional_vpn_requires_valid_customer_asn(design):
    design["features"]["site_to_site_vpn_enabled"] = True
    design["features"]["customer_gateway_ip"] = "203.0.113.20"
    design["features"]["customer_gateway_bgp_asn"] = 0
    design["features"]["on_prem_cidrs"] = ["172.16.0.0/16"]
    assert "vpn_customer_gateway_asn_valid" in failed_codes(design)


def test_optional_vpn_requires_on_premises_prefixes(design):
    design["features"]["site_to_site_vpn_enabled"] = True
    design["features"]["customer_gateway_ip"] = "203.0.113.20"
    assert "vpn_on_prem_routes_present" in failed_codes(design)


def test_optional_vpn_rejects_invalid_on_premises_prefix(design):
    design["features"]["site_to_site_vpn_enabled"] = True
    design["features"]["customer_gateway_ip"] = "203.0.113.20"
    design["features"]["on_prem_cidrs"] = ["172.16.0.0/16.5"]
    assert "vpn_on_prem_routes_valid" in failed_codes(design)


def test_optional_vpn_rejects_remote_prefix_overlapping_a_vpc(design):
    design["features"]["site_to_site_vpn_enabled"] = True
    design["features"]["customer_gateway_ip"] = "203.0.113.20"
    design["features"]["on_prem_cidrs"] = ["10.0.0.0/16"]
    assert "vpn_on_prem_routes_non_overlapping" in failed_codes(design)
