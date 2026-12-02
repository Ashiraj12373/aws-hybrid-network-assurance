terraform {
  required_version = ">= 1.5.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 7.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
  default_tags {
    tags = {
      Project     = var.name_prefix
      Environment = var.environment
      ManagedBy   = "Terraform"
    }
  }
}

data "aws_availability_zones" "available" {
  state = "available"
}

locals {
  azs = slice(data.aws_availability_zones.available.names, 0, var.az_count)
  common_tags = {
    Project     = var.name_prefix
    Environment = var.environment
  }
  on_prem_route_entries = var.enable_site_to_site_vpn ? flatten([
    for subnet_index in range(var.az_count) : [
      for cidr in var.on_prem_cidrs : {
        key          = "${subnet_index}-${replace(cidr, "/", "_")}" 
        subnet_index = subnet_index
        cidr         = cidr
      }
    ]
  ]) : []
}
