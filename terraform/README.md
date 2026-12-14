# Terraform baseline for the current architecture

This directory contains a baseline Terraform configuration for the current InvestigAIte proof of concept. The intent is to codify the present deployment assumptions in a repeatable way so the manual AWS setup can be validated and then transitioned into a supported IaC workflow.

## Scope

The baseline is designed around the current repo assumptions:

- EC2-hosted Streamlit application in AWS commercial us-east-2
- standard VPC layout with public and private subnets
- IAM role and instance profile for EC2-based AWS access
- Bedrock and Lambda access through the AWS SDK
- optional ALB front-end toggle for alternate ingress patterns
- CloudWatch logging and S3 artifact storage support
- one S3 bucket per demo dataset, filled from the [data](../data/README.md) folder

This is intentionally a current-state starting point, not a production-grade reference design. The live AWS environment should be validated against the actual deployed resources before using this as the authoritative source of truth.

## Architecture represented

```mermaid
flowchart LR
    User -->|HTTPS| ALB{ALB / restricted ingress}
    ALB --> EC2[EC2: Streamlit app]
    EC2 -->|AWS SDK| Bedrock[Amazon Bedrock]
    EC2 -->|AWS SDK| Lambda[AWS Lambda]
    EC2 -->|logs| CW[CloudWatch Logs]
    EC2 -->|artifacts| S3[S3 artifact bucket]
    VPC[VPC / public + private subnets] --> EC2
    VPC --> Lambda
```

## Files

- `main.tf` — VPC, subnets, security groups, EC2, IAM role, log group, optional S3 bucket, and the demo data buckets with their files
- `variables.tf` — configurable deployment inputs
- `outputs.tf` — key values for validation and handoff
- `terraform.tfvars.example` — example variable values for a new deployment

## End-to-end deployment workflow

### 1. Authenticate to AWS

Configure your AWS CLI credentials before you run Terraform.

For a user profile:

```bash
aws configure
```

PowerShell:

```powershell
aws configure
```

Or, if a profile already exists:

```bash
export AWS_PROFILE=my-profile
export AWS_REGION=us-east-2
aws sts get-caller-identity
```

PowerShell equivalent:

```powershell
$env:AWS_PROFILE = "my-profile"
$env:AWS_REGION = "us-east-2"
aws sts get-caller-identity
```

You should see your account ID and ARN. This confirms the CLI is authenticated and ready to use.

Example output:

```text
{
  "UserId": "AIDA...",
  "Account": "123456789012",
  "Arn": "arn:aws:iam::123456789012:user/my-user"
}
```

### 2. Install Terraform

Use the Terraform installation method approved for the workstation or environment. In a government or enterprise-managed environment, this may be delivered through an internal package repository, a managed software baseline, or the official installer package rather than a local package manager such as winget.

For a Windows workstation where a direct download is required, use the official HashiCorp release page:

- download URL: https://developer.hashicorp.com/terraform/downloads
- choose the Windows AMD64 zip archive
- save the zip to a known location such as `C:\Tools\terraform` or another approved working directory
- extract the `terraform.exe` file
- add the folder containing `terraform.exe` to your system `PATH`

Example PowerShell steps:

```powershell
New-Item -ItemType Directory -Force -Path "C:\Tools\terraform" | Out-Null
# Download the Windows AMD64 zip from the official HashiCorp releases page
# Extract the zip contents to C:\Tools\terraform
$env:PATH += ";C:\Tools\terraform"
terraform version
```

If the organization enforces an approved software baseline, use that managed installation path instead of a local download. The key requirement is that Terraform be installed and validated before running `terraform init` or `terraform plan`.

Expected output after installation verification:

```text
Terraform v1.8.5
on windows_amd64
```

### 3. Clone and prepare the repo

```bash
git clone <repo-url>
cd demo-investigAIte
```

Then move into the Terraform directory:

```bash
cd terraform
```

Expected result: you are now in the Terraform configuration directory containing `main.tf`, `variables.tf`, and `outputs.tf`.

### 4. Configure the deployment values

Copy the example variable file and adjust it for the target environment:

```bash
cp terraform.tfvars.example terraform.tfvars
```

PowerShell:

```powershell
Copy-Item terraform.tfvars.example terraform.tfvars
```

Update the values in `terraform.tfvars` so they align with your AWS account and environment. The default file is intentionally simple and suitable for a validation environment.

Example variable file shape:

```hcl
aws_region = "us-east-2"
project_name = "investigaite"
instance_type = "t3.small"
```

### 5. Initialize Terraform

```bash
terraform init
```

Expected output should include provider installation and a successful initialization message similar to:

```text
Initializing the backend...
Initializing provider plugins...
Terraform has been successfully initialized!
```

### 6. Review the deployment plan

```bash
terraform plan
```

Expected output includes a plan summary and resource creation details such as:

```text
Plan: 9 to add, 0 to change, 0 to destroy.
```

Review:

- VPC and subnet definitions
- security groups
- IAM roles
- EC2 instance creation
- CloudWatch log group
- optional S3 bucket creation
- demo data buckets and one upload per file under `data/`

### 7. Apply the environment

```bash
terraform apply
```

Expected output during a successful apply includes a final summary like:

```text
Apply complete! Resources: 9 added, 0 changed, 0 destroyed.
```

When prompted, confirm the apply. This creates the validation environment from the current repo baseline.

### 8. Connect the demo data

The apply creates a bucket for each dataset and uploads the files from the `data` folder. List the bucket names with:

```bash
terraform output demo_data_buckets
```

Bucket names end with your AWS account ID so they are unique. To choose your own, set `demo_data_bucket_names` in `terraform.tfvars`. To skip the buckets, set `create_demo_data_buckets = false`.

Terraform does not index the files or deploy the Lambda functions. Follow [lambda/README.md](../lambda/README.md) to create the Athena table, the Bedrock knowledge bases and the functions.

### 9. Validate the deployed app

Once the EC2 instance is available, connect to it and check the service:

```bash
ssh -i <your-key.pem> ec2-user@<public-ip>
sudo systemctl status investigAIte --no-pager
curl -I http://localhost:8501
```

If the service is running, the app should respond on port 8501.

For a Windows workstation, use the same approach with SSH from PowerShell:

```powershell
ssh -i <your-key.pem> ec2-user@<public-ip>
sudo systemctl status investigAIte --no-pager
curl.exe -I http://localhost:8501
```

If the service is running, the app should respond on port 8501.

A successful service check usually looks like this:

```text
● investigAIte.service - InvestigAIte Streamlit Service
   Loaded: loaded (/etc/systemd/system/investigaite.service; enabled; vendor preset: enabled)
   Active: active (running) since ...
```

### 10. Tear down the validation environment

When validation is complete, tear down the test deployment to avoid leaving AWS resources running:

```bash
terraform destroy
```

Expected output should end with a clean destruction summary similar to:

```text
Destroy complete! Resources: 9 destroyed.
```

This removes the transient VPC, EC2 instance, IAM role, security groups, the demo data buckets with their uploaded files, and any associated validation resources created for the test run. The files under `data/` in the repo are not touched.

## Important notes

- Replace the placeholder CIDR ranges with the real network ranges used in the environment.
- Keep the ingress model limited to the minimum required access for the pilot.
- Prefer IAM roles and EC2 instance profiles over static AWS access keys.
- Confirm the actual Lambda names and model IDs before using this baseline in a real deployment.
- Treat this as a transition artifact until the AWS environment is validated and the Terraform config is reconciled with the live inventory.
- Keep the validation deployment isolated and ephemeral so it does not become a permanent environment with lingering cost or risk.
