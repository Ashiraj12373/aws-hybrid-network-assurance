# AWS Hybrid Network Assurance

A Terraform reference implementation and Python validation toolkit for an AWS hub-and-spoke network. The Terraform layer defines two VPCs connected through AWS Transit Gateway, subnet routing across Availability Zones, restricted workload security-group ingress, VPC Flow Logs, and optional NAT and BGP Site-to-Site VPN connectivity. The Python layer performs offline network-policy checks and analyzes VPC Flow Logs exports.

> **Scope:** the included Terraform is an infrastructure definition, not proof of a live AWS deployment. Local tests do not call AWS. The included Flow Logs file is a synthetic test fixture, not production telemetry. `terraform plan` and `terraform apply` have not been run in this build environment.

## Architecture

![AWS hub-and-spoke architecture](docs/architecture.png)

### Reference network

| Component | Design |
|---|---|
| Hub VPC | `10.0.0.0/16`; public and private subnets across 2 AZs |
| Spoke VPC | `10.20.0.0/16`; private workload subnets across 2 AZs |
| Connectivity | AWS Transit Gateway with a dedicated route table, VPC attachments, associations, and route propagation |
| Segmentation | Workload security group allows HTTPS from the hub CIDR and SSH only from a configurable administrator CIDR |
| Private service access | S3 Gateway VPC endpoint on spoke private route tables |
| Observability | VPC Flow Logs for both VPCs, `ALL` traffic, CloudWatch Logs retention set to 30 days |
| Optional egress | Per-AZ NAT Gateways in the hub; disabled by default to avoid accidental NAT charges |
| Optional hybrid link | AWS Site-to-Site VPN attached to the Transit Gateway, using BGP and propagated routes |

The customer gateway and VPN are opt-in. When enabling VPN, provide the real public IP of the on-premises VPN device, its BGP ASN, and on-premises CIDR prefixes. Route entries are generated in each private route table. Direct Connect is not provisioned: it depends on a separately ordered AWS Direct Connect connection, a Direct Connect Gateway, and virtual-interface configuration.

## Features

- **Terraform network foundation:** hub/spoke VPCs, public/private subnets, Internet Gateway, optional NAT Gateways, Transit Gateway, VPC attachments, route tables, and S3 Gateway Endpoint.
- **Routing controls:** hub-to-spoke and spoke-to-hub routes, TGW route-table associations/propagation, optional default egress through the hub, and optional BGP VPN propagation.
- **Network access policy:** restricted administrator SSH CIDR and HTTPS from the shared-services hub.
- **Flow-log observability:** Flow Logs for both VPCs delivered to a retained CloudWatch Logs group through an IAM role.
- **Offline policy validator:** VPC overlap, subnet containment/overlap, AZ coverage, TGW route targets, egress/NAT dependency, VPN parameters, security-group source ranges, and Flow Logs settings.
- **Flow Logs analyzer:** parses version-2 records, separates ACCEPT/REJECT decisions, counts rejected management-port traffic, and reports malformed or skipped lines.

## Measured validation results

The following results come from the included Python tests and synthetic fixture. They are not AWS production measurements.

| Validation | Result |
|---|---:|
| Offline architecture/security policy checks | **30 / 30 passed** |
| Automated Python tests | **35 passed** |
| Sample VPC Flow Logs records parsed | **12** |
| ACCEPT / REJECT decisions in fixture | **6 / 6** |
| Rejected SSH/RDP management-port attempts | **5** |
| Malformed / skipped lines | **0 / 1** |
| Unique source IPs in fixture | **11** |

![Policy validation and flow-log analysis output](screenshots/validation-and-flowlogs.png)

## Repository structure

```text
aws-hybrid-network-assurance/
├── terraform/
│   ├── versions.tf                 # AWS provider and AZ discovery
│   ├── variables.tf                # CIDRs, AZs, NAT/VPN switches, logging controls
│   ├── main.tf                     # VPCs, TGW, routes, SG, Flow Logs, optional VPN
│   ├── outputs.tf                  # VPC/TGW/subnet/log group outputs
│   └── terraform.tfvars.example
├── config/topology.json            # Offline design policy input
├── network_assurance/
│   ├── policy.py                   # Network architecture and security checks
│   ├── flowlogs.py                 # VPC Flow Logs v2 parser and summarizer
│   └── cli.py                      # validate / flowlogs commands
├── samples/vpc-flow-logs.txt       # Synthetic fixture with ACCEPT/REJECT examples
├── tests/                          # 35 automated tests
├── docs/architecture.dot           # Editable Graphviz source
├── docs/architecture.png           # Architecture diagram
├── screenshots/                    # Captured CLI output
└── reports/                         # Reproducible output and JSON summary
```

## Run locally on Windows

Python 3.10+ is required for local checks. These commands do not require AWS credentials or Terraform.

Open **Command Prompt** in the repository folder:

```cmd
py -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 1. Run the offline network-policy checks

```cmd
python -m network_assurance validate --config config\topology.json
```

### 2. Analyze the included VPC Flow Logs sample

```cmd
python -m network_assurance flowlogs --input samples\vpc-flow-logs.txt --json-out reports\flowlog-summary.json
```

The analyzer recognizes the version-2 field order (`srcaddr`, `dstaddr`, ports, protocol, packet/byte counts, start/end, action, and log status). It skips `NODATA`/`SKIPDATA` markers and reports malformed records separately.

### 3. Run all tests

```cmd
python -m pytest -q
```

Run all local checks in one session:

```cmd
python -m network_assurance validate --config config\topology.json
python -m network_assurance flowlogs --input samples\vpc-flow-logs.txt --json-out reports\flowlog-summary.json
python -m pytest -q
```

## Deploy the AWS reference infrastructure

Only proceed with an AWS account, an AWS CLI profile, an installed Terraform CLI, and a deliberate review of the resources and expected charges. The Python tests are offline and do not create AWS resources.

### 1. Configure Terraform variables

```cmd
cd terraform
copy terraform.tfvars.example terraform.tfvars
notepad terraform.tfvars
```

Set `aws_region`, `admin_cidr` to your current trusted public IP in `/32` notation, and the VPC CIDRs appropriate to your environment. Keep NAT and VPN disabled for an initial low-feature plan.

### 2. Configure AWS credentials and initialize Terraform

```cmd
aws configure --profile network-lab
set AWS_PROFILE=network-lab
terraform init
terraform fmt -recursive
terraform validate
terraform plan -out network-lab.tfplan
```

`terraform validate` checks the Terraform configuration after provider initialization. This step must be run in your own Terraform-enabled environment; it was not available in the local build container.

### 3. Optional hybrid VPN configuration

To add a Site-to-Site VPN, set the following in `terraform.tfvars` using real environment values:

```hcl
enable_site_to_site_vpn = true
customer_gateway_ip     = "<PUBLIC_IP_OF_ON_PREM_VPN_DEVICE>"
customer_gateway_bgp_asn = 65000
on_prem_cidrs           = ["172.16.0.0/16"]
```

The on-premises device must use a compatible BGP/IPsec configuration. Review the AWS-generated tunnel configuration and route advertisements before connecting production networks.

### 4. Optional internet egress through the hub

NAT Gateways and default egress are disabled by default. To enable them, set:

```hcl
enable_nat_gateways = true
enable_spoke_egress  = true
```

This creates one NAT Gateway per selected AZ and routes spoke default traffic through the Transit Gateway and hub. NAT Gateways and Transit Gateway attachments/data processing can incur AWS charges.

### 5. Apply and clean up

After reviewing the plan and cost implications:

```cmd
terraform apply network-lab.tfplan
```

When finished, destroy the lab resources:

```cmd
terraform destroy
```

VPC Flow Logs may incur CloudWatch Logs ingestion and storage charges. Transit Gateway attachments, VPN tunnels, NAT Gateways, and data processing may also be billable. Check current AWS pricing before deployment and verify that all resources are destroyed when the lab is no longer needed.

## Design notes and limitations

- The default Terraform variables do not enable NAT Gateways, spoke default-route egress, or Site-to-Site VPN. The VPCs, Transit Gateway, attachments, Flow Logs, and CloudWatch Logs group are still real AWS resources if applied and can incur charges.
- The offline Python policy file mirrors the intended architecture; it is not a parser for Terraform state and does not prove that the deployed AWS route tables match the design.
- The fixture demonstrates parsing and classification logic, not a real attack or live security event.
- Direct Connect is documented as a possible extension, not implemented in Terraform.
- No EC2 instances are provisioned; the workload security group is ready to attach to a workload resource added later.

## CI

GitHub Actions runs the Python tests and offline checks. It also initializes and validates the Terraform configuration; it does not apply infrastructure or require AWS credentials.

## Resume-ready project entry

**AWS Hybrid Network Provisioning & Traffic Assurance | AWS VPC, Transit Gateway, Terraform, BGP VPN, VPC Flow Logs, Python**

- Built a Terraform hub-and-spoke network blueprint spanning **2 VPCs and 2 Availability Zones**, defining Transit Gateway attachments/routes, private subnet segmentation, restricted SSH/HTTPS access, S3 endpoint routing, and optional BGP Site-to-Site VPN connectivity.
- Passed **30/30 offline network-policy checks** and **35 automated tests**; parsed **12 VPC Flow Log records**, classifying all 6 ACCEPT/6 REJECT events and flagging 5 rejected SSH/RDP management-port attempts with zero malformed records.

The Flow Logs metrics above are measured on the repository's synthetic fixture. Do not present them as production AWS traffic or claim an AWS deployment until you have applied and verified it in your own account.

## License and use

Portfolio/educational reference. Review AWS architecture, security policy, regional service availability, and current pricing before deployment.
