resource "aws_vpc" "hub" {
  cidr_block           = var.hub_vpc_cidr
  enable_dns_support   = true
  enable_dns_hostnames = true
  tags = merge(local.common_tags, { Name = "${var.name_prefix}-hub-vpc" })
}

resource "aws_vpc" "spoke" {
  cidr_block           = var.spoke_vpc_cidr
  enable_dns_support   = true
  enable_dns_hostnames = true
  tags = merge(local.common_tags, { Name = "${var.name_prefix}-spoke-vpc" })
}

resource "aws_subnet" "hub_public" {
  count                   = var.az_count
  vpc_id                  = aws_vpc.hub.id
  availability_zone       = local.azs[count.index]
  cidr_block              = cidrsubnet(var.hub_vpc_cidr, 8, count.index)
  map_public_ip_on_launch = true
  tags = merge(local.common_tags, { Name = "${var.name_prefix}-hub-public-${count.index + 1}" })
}

resource "aws_subnet" "hub_private" {
  count             = var.az_count
  vpc_id            = aws_vpc.hub.id
  availability_zone = local.azs[count.index]
  cidr_block        = cidrsubnet(var.hub_vpc_cidr, 8, 16 + count.index)
  tags = merge(local.common_tags, { Name = "${var.name_prefix}-hub-private-${count.index + 1}" })
}

resource "aws_subnet" "spoke_private" {
  count             = var.az_count
  vpc_id            = aws_vpc.spoke.id
  availability_zone = local.azs[count.index]
  cidr_block        = cidrsubnet(var.spoke_vpc_cidr, 8, 16 + count.index)
  tags = merge(local.common_tags, { Name = "${var.name_prefix}-spoke-private-${count.index + 1}" })
}

resource "aws_internet_gateway" "hub" {
  vpc_id = aws_vpc.hub.id
  tags   = merge(local.common_tags, { Name = "${var.name_prefix}-hub-igw" })
}

resource "aws_route_table" "hub_public" {
  vpc_id = aws_vpc.hub.id
  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.hub.id
  }
  tags = merge(local.common_tags, { Name = "${var.name_prefix}-hub-public-rt" })
}

resource "aws_route_table_association" "hub_public" {
  count          = var.az_count
  subnet_id      = aws_subnet.hub_public[count.index].id
  route_table_id = aws_route_table.hub_public.id
}

resource "aws_eip" "nat" {
  count  = var.enable_nat_gateways ? var.az_count : 0
  domain = "vpc"
  tags   = merge(local.common_tags, { Name = "${var.name_prefix}-nat-eip-${count.index + 1}" })
}

resource "aws_nat_gateway" "hub" {
  count         = var.enable_nat_gateways ? var.az_count : 0
  allocation_id = aws_eip.nat[count.index].id
  subnet_id     = aws_subnet.hub_public[count.index].id
  depends_on    = [aws_internet_gateway.hub]
  tags          = merge(local.common_tags, { Name = "${var.name_prefix}-hub-nat-${count.index + 1}" })
}

resource "aws_ec2_transit_gateway" "core" {
  description                     = "Hub-and-spoke routing for ${var.name_prefix}"
  amazon_side_asn                 = 64520
  default_route_table_association = "disable"
  default_route_table_propagation = "disable"
  dns_support                     = "enable"
  vpn_ecmp_support                = "enable"
  tags                            = merge(local.common_tags, { Name = "${var.name_prefix}-tgw" })
}

resource "aws_ec2_transit_gateway_vpc_attachment" "hub" {
  subnet_ids         = aws_subnet.hub_private[*].id
  transit_gateway_id = aws_ec2_transit_gateway.core.id
  vpc_id             = aws_vpc.hub.id
  dns_support        = "enable"
  tags               = merge(local.common_tags, { Name = "${var.name_prefix}-hub-attachment" })
}

resource "aws_ec2_transit_gateway_vpc_attachment" "spoke" {
  subnet_ids         = aws_subnet.spoke_private[*].id
  transit_gateway_id = aws_ec2_transit_gateway.core.id
  vpc_id             = aws_vpc.spoke.id
  dns_support        = "enable"
  tags               = merge(local.common_tags, { Name = "${var.name_prefix}-spoke-attachment" })
}

resource "aws_ec2_transit_gateway_route_table" "core" {
  transit_gateway_id = aws_ec2_transit_gateway.core.id
  tags               = merge(local.common_tags, { Name = "${var.name_prefix}-tgw-rt" })
}

resource "aws_ec2_transit_gateway_route_table_association" "hub" {
  transit_gateway_attachment_id  = aws_ec2_transit_gateway_vpc_attachment.hub.id
  transit_gateway_route_table_id = aws_ec2_transit_gateway_route_table.core.id
}

resource "aws_ec2_transit_gateway_route_table_association" "spoke" {
  transit_gateway_attachment_id  = aws_ec2_transit_gateway_vpc_attachment.spoke.id
  transit_gateway_route_table_id = aws_ec2_transit_gateway_route_table.core.id
}

resource "aws_ec2_transit_gateway_route_table_propagation" "hub" {
  transit_gateway_attachment_id  = aws_ec2_transit_gateway_vpc_attachment.hub.id
  transit_gateway_route_table_id = aws_ec2_transit_gateway_route_table.core.id
}

resource "aws_ec2_transit_gateway_route_table_propagation" "spoke" {
  transit_gateway_attachment_id  = aws_ec2_transit_gateway_vpc_attachment.spoke.id
  transit_gateway_route_table_id = aws_ec2_transit_gateway_route_table.core.id
}

resource "aws_ec2_transit_gateway_route" "default_to_hub" {
  count                          = var.enable_spoke_egress ? 1 : 0
  destination_cidr_block         = "0.0.0.0/0"
  transit_gateway_attachment_id  = aws_ec2_transit_gateway_vpc_attachment.hub.id
  transit_gateway_route_table_id = aws_ec2_transit_gateway_route_table.core.id
}

resource "aws_route_table" "hub_private" {
  count  = var.az_count
  vpc_id = aws_vpc.hub.id
  tags   = merge(local.common_tags, { Name = "${var.name_prefix}-hub-private-rt-${count.index + 1}" })
}

resource "aws_route_table_association" "hub_private" {
  count          = var.az_count
  subnet_id      = aws_subnet.hub_private[count.index].id
  route_table_id = aws_route_table.hub_private[count.index].id
}

resource "aws_route" "hub_to_spoke" {
  count                  = var.az_count
  route_table_id         = aws_route_table.hub_private[count.index].id
  destination_cidr_block = var.spoke_vpc_cidr
  transit_gateway_id     = aws_ec2_transit_gateway.core.id
}

resource "aws_route" "hub_private_to_nat" {
  count                  = var.enable_nat_gateways ? var.az_count : 0
  route_table_id         = aws_route_table.hub_private[count.index].id
  destination_cidr_block = "0.0.0.0/0"
  nat_gateway_id         = aws_nat_gateway.hub[count.index].id
}

resource "aws_route_table" "spoke_private" {
  count  = var.az_count
  vpc_id = aws_vpc.spoke.id
  tags   = merge(local.common_tags, { Name = "${var.name_prefix}-spoke-private-rt-${count.index + 1}" })
}

resource "aws_route_table_association" "spoke_private" {
  count          = var.az_count
  subnet_id      = aws_subnet.spoke_private[count.index].id
  route_table_id = aws_route_table.spoke_private[count.index].id
}

resource "aws_route" "spoke_to_hub" {
  count                  = var.az_count
  route_table_id         = aws_route_table.spoke_private[count.index].id
  destination_cidr_block = var.hub_vpc_cidr
  transit_gateway_id     = aws_ec2_transit_gateway.core.id
}

resource "aws_route" "spoke_default_to_tgw" {
  count                  = var.enable_spoke_egress ? var.az_count : 0
  route_table_id         = aws_route_table.spoke_private[count.index].id
  destination_cidr_block = "0.0.0.0/0"
  transit_gateway_id     = aws_ec2_transit_gateway.core.id
  lifecycle {
    precondition {
      condition     = var.enable_nat_gateways
      error_message = "Spoke default egress requires NAT Gateways in the hub."
    }
  }
}


resource "aws_route" "hub_to_on_prem" {
  for_each               = { for item in local.on_prem_route_entries : item.key => item }
  route_table_id         = aws_route_table.hub_private[each.value.subnet_index].id
  destination_cidr_block = each.value.cidr
  transit_gateway_id     = aws_ec2_transit_gateway.core.id
}

resource "aws_route" "spoke_to_on_prem" {
  for_each               = { for item in local.on_prem_route_entries : item.key => item }
  route_table_id         = aws_route_table.spoke_private[each.value.subnet_index].id
  destination_cidr_block = each.value.cidr
  transit_gateway_id     = aws_ec2_transit_gateway.core.id
}

resource "aws_vpc_endpoint" "spoke_s3" {
  vpc_id            = aws_vpc.spoke.id
  service_name      = "com.amazonaws.${var.aws_region}.s3"
  vpc_endpoint_type = "Gateway"
  route_table_ids   = aws_route_table.spoke_private[*].id
  tags              = merge(local.common_tags, { Name = "${var.name_prefix}-spoke-s3-endpoint" })
}

resource "aws_security_group" "workload" {
  name        = "${var.name_prefix}-workload-sg"
  description = "Restrict application access to hub HTTPS and approved admin CIDR."
  vpc_id      = aws_vpc.spoke.id
  ingress {
    description = "HTTPS from shared-services hub"
    protocol    = "tcp"
    from_port   = 443
    to_port     = 443
    cidr_blocks = [var.hub_vpc_cidr]
  }
  ingress {
    description = "SSH from administrator source only"
    protocol    = "tcp"
    from_port   = 22
    to_port     = 22
    cidr_blocks = [var.admin_cidr]
  }
  egress {
    description = "Egress controlled by subnet routes and upstream inspection"
    protocol    = "-1"
    from_port   = 0
    to_port     = 0
    cidr_blocks = ["0.0.0.0/0"]
  }
  tags = merge(local.common_tags, { Name = "${var.name_prefix}-workload-sg" })
}

resource "aws_cloudwatch_log_group" "flow_logs" {
  name              = "/network-assurance/${var.name_prefix}/vpc-flow-logs"
  retention_in_days = var.flow_log_retention_days
  tags              = local.common_tags
}

data "aws_iam_policy_document" "flow_logs_assume_role" {
  statement {
    effect  = "Allow"
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["vpc-flow-logs.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "flow_logs" {
  name               = "${var.name_prefix}-flow-logs-role"
  assume_role_policy = data.aws_iam_policy_document.flow_logs_assume_role.json
  tags               = local.common_tags
}

data "aws_iam_policy_document" "flow_logs_write" {
  statement {
    effect    = "Allow"
    actions   = ["logs:CreateLogStream", "logs:PutLogEvents", "logs:DescribeLogStreams"]
    resources = ["${aws_cloudwatch_log_group.flow_logs.arn}:*"]
  }
}

resource "aws_iam_role_policy" "flow_logs" {
  name   = "${var.name_prefix}-flow-logs-write"
  role   = aws_iam_role.flow_logs.id
  policy = data.aws_iam_policy_document.flow_logs_write.json
}

resource "aws_flow_log" "vpc" {
  for_each             = { hub = aws_vpc.hub.id, spoke = aws_vpc.spoke.id }
  vpc_id               = each.value
  traffic_type         = "ALL"
  log_destination_type = "cloud-watch-logs"
  log_destination      = aws_cloudwatch_log_group.flow_logs.arn
  iam_role_arn         = aws_iam_role.flow_logs.arn
  log_format           = "$${version} $${account-id} $${interface-id} $${srcaddr} $${dstaddr} $${srcport} $${dstport} $${protocol} $${packets} $${bytes} $${start} $${end} $${action} $${log-status}"
  tags                 = merge(local.common_tags, { Name = "${var.name_prefix}-${each.key}-flow-log" })
  depends_on           = [aws_iam_role_policy.flow_logs]
}

resource "aws_customer_gateway" "on_prem" {
  count      = var.enable_site_to_site_vpn ? 1 : 0
  bgp_asn    = var.customer_gateway_bgp_asn
  ip_address = var.customer_gateway_ip
  type       = "ipsec.1"
  tags       = merge(local.common_tags, { Name = "${var.name_prefix}-customer-gateway" })
  lifecycle {
    precondition {
      condition     = can(cidrhost("${var.customer_gateway_ip}/32", 0))
      error_message = "Set customer_gateway_ip to the public IPv4 address of your on-premises VPN device."
    }
    precondition {
      condition     = length(var.on_prem_cidrs) > 0
      error_message = "Provide one or more on_prem_cidrs when Site-to-Site VPN is enabled."
    }
  }
}

resource "aws_vpn_connection" "on_prem" {
  count              = var.enable_site_to_site_vpn ? 1 : 0
  customer_gateway_id = aws_customer_gateway.on_prem[0].id
  transit_gateway_id  = aws_ec2_transit_gateway.core.id
  type                = "ipsec.1"
  static_routes_only  = false
  tags                = merge(local.common_tags, { Name = "${var.name_prefix}-site-vpn" })
}

resource "aws_ec2_transit_gateway_route_table_association" "vpn" {
  count                          = var.enable_site_to_site_vpn ? 1 : 0
  transit_gateway_attachment_id  = aws_vpn_connection.on_prem[0].transit_gateway_attachment_id
  transit_gateway_route_table_id = aws_ec2_transit_gateway_route_table.core.id
}

resource "aws_ec2_transit_gateway_route_table_propagation" "vpn" {
  count                          = var.enable_site_to_site_vpn ? 1 : 0
  transit_gateway_attachment_id  = aws_vpn_connection.on_prem[0].transit_gateway_attachment_id
  transit_gateway_route_table_id = aws_ec2_transit_gateway_route_table.core.id
}
