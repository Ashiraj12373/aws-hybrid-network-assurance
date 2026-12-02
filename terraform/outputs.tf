output "hub_vpc_id" {
  description = "Hub VPC ID."
  value       = aws_vpc.hub.id
}

output "spoke_vpc_id" {
  description = "Spoke VPC ID."
  value       = aws_vpc.spoke.id
}

output "transit_gateway_id" {
  description = "Transit Gateway ID connecting hub and spoke."
  value       = aws_ec2_transit_gateway.core.id
}

output "hub_private_subnet_ids" {
  description = "Hub private subnet IDs across the selected AZs."
  value       = aws_subnet.hub_private[*].id
}

output "spoke_private_subnet_ids" {
  description = "Spoke private subnet IDs across the selected AZs."
  value       = aws_subnet.spoke_private[*].id
}

output "flow_log_group_name" {
  description = "CloudWatch Logs group receiving VPC Flow Logs."
  value       = aws_cloudwatch_log_group.flow_logs.name
}

output "vpn_tunnel_outside_addresses" {
  description = "Outside IPs for optional Site-to-Site VPN tunnels; empty when VPN is disabled."
  value       = var.enable_site_to_site_vpn ? [aws_vpn_connection.on_prem[0].tunnel1_address, aws_vpn_connection.on_prem[0].tunnel2_address] : []
}
