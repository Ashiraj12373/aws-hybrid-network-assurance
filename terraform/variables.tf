variable "aws_region" {
  description = "AWS region used for the lab."
  type        = string
  default     = "us-east-1"
}

variable "name_prefix" {
  description = "Prefix applied to resource names."
  type        = string
  default     = "net-assurance"
}

variable "environment" {
  description = "Environment tag."
  type        = string
  default     = "portfolio-lab"
}

variable "hub_vpc_cidr" {
  description = "CIDR for the shared-services/egress hub VPC."
  type        = string
  default     = "10.0.0.0/16"
}

variable "spoke_vpc_cidr" {
  description = "CIDR for the workload spoke VPC."
  type        = string
  default     = "10.20.0.0/16"
}

variable "az_count" {
  description = "Number of Availability Zones to use (2 or 3)."
  type        = number
  default     = 2
  validation {
    condition     = var.az_count >= 2 && var.az_count <= 3
    error_message = "az_count must be 2 or 3."
  }
}

variable "admin_cidr" {
  description = "Narrow administrator source CIDR allowed to SSH to the workload security group."
  type        = string
  default     = "203.0.113.10/32"
  validation {
    condition     = can(cidrnetmask(var.admin_cidr)) && try(tonumber(split("/", var.admin_cidr)[1]) >= 24, false)
    error_message = "admin_cidr must be a valid IPv4 CIDR with a prefix length of /24 or narrower."
  }
}

variable "enable_nat_gateways" {
  description = "Create one NAT Gateway per AZ in the hub. NAT Gateways incur hourly and data-processing charges."
  type        = bool
  default     = false
}

variable "enable_spoke_egress" {
  description = "Route spoke default traffic through the TGW to the hub. Requires NAT Gateways to be enabled."
  type        = bool
  default     = false
}

variable "enable_site_to_site_vpn" {
  description = "Create an optional AWS Site-to-Site VPN attached to the Transit Gateway."
  type        = bool
  default     = false
}

variable "customer_gateway_ip" {
  description = "Public IP of the customer gateway device; required when VPN is enabled."
  type        = string
  default     = ""
}

variable "customer_gateway_bgp_asn" {
  description = "BGP ASN configured on the customer gateway device."
  type        = number
  default     = 65000
  validation {
    condition     = var.customer_gateway_bgp_asn >= 1 && var.customer_gateway_bgp_asn <= 4294967294
    error_message = "customer_gateway_bgp_asn must be a valid 32-bit private or public ASN."
  }
}

variable "on_prem_cidrs" {
  description = "On-premises network prefixes routed over the optional BGP Site-to-Site VPN."
  type        = list(string)
  default     = []
  validation {
    condition     = alltrue([for cidr in var.on_prem_cidrs : can(cidrnetmask(cidr))]) && length(var.on_prem_cidrs) == length(toset(var.on_prem_cidrs))
    error_message = "On-premises prefixes must be unique valid IPv4 CIDR blocks."
  }
}

variable "flow_log_retention_days" {
  description = "CloudWatch Logs retention period for VPC Flow Logs."
  type        = number
  default     = 30
  validation {
    condition     = var.flow_log_retention_days >= 30
    error_message = "Flow log retention must be at least 30 days."
  }
}
