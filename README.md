![InvestigAIte logo](./InvestigAIte.png)

## Overview

InvestigAIte helps investigators gather information from multiple sources and turn it into a concise, report-ready summary. The app supports natural-language questions, routes the request to the best data source, and brings the result together in a single review flow.

The current repository is a working baseline for an investigator-facing workflow. It is intended to reduce manual research effort and help analysts focus on case evaluation rather than repeated data collection.

## Project purpose

The system is meant to help investigators answer questions spanning three core categories:

- transactional data for patterns, trends, and activity analysis
- investigative reports for prior case history, findings, and related context
- manuals and reference materials for regulatory and procedural guidance

Workflow:

1. a user asks a question in the Streamlit UI
2. an Amazon Bedrock model classifies the request and selects the best source
3. AWS Lambda functions retrieve the relevant information
4. the app composes a summary and can build a report from saved findings

## How it runs

The app runs on your own machine. Everything it calls lives in AWS and is built by Terraform in one step:

- demo data in S3, from the [data](data/README.md) folder
- an Athena table over the transaction data
- two Bedrock knowledge bases, over the case reports and the reference document
- the [Lambda functions](lambda/README.md) that answer questions from those sources

Nothing in the backend bills by the hour, so it costs a few cents a month when idle.

## Repository layout

- `app.py`: Streamlit application and investigative workflow
- `app_utils.py`: reusable AWS helper functions for Lambda invocation and context building
- `data/`: demo data that Terraform uploads to S3
- `lambda/`: source for the Lambda functions the app calls
- `terraform/`: the AWS backend
- `tests/`: unit tests for the helper logic

See [ARCHITECTURE.md](ARCHITECTURE.md) for how a question flows through the system.

## Get started

You need Python 3.13, Terraform, the AWS CLI signed in to your account, and Bedrock model access as listed in [terraform/README.md](terraform/README.md#before-you-start).

### 1. Clone the repository

```bash
git clone <repo-url>
cd demo-investigAIte
```

### 2. Build the backend

```bash
cd terraform
cp terraform.tfvars.example terraform.tfvars
terraform init
terraform apply
terraform output -raw dotenv > ../.env
cd ..
```

This creates the AWS resources and writes the app's settings to `.env`. Details and troubleshooting are in [terraform/README.md](terraform/README.md).

### 3. Install the app

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install -r requirements-dev.txt
```

On Windows PowerShell:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### Run the app

```bash
streamlit run app.py
```

The app opens at `http://localhost:8501`. It uses your AWS CLI credentials to call Bedrock and the Lambda functions. Wait a minute or two after the first apply before asking about case reports, so the knowledge base sync can finish.

Questions to try:

- Which buyers received the most oxycodone?
- What did prior investigations of Northfen Care Pharmacy find?

### Shut down

Stop the app with Ctrl+C. To remove the AWS resources, run `terraform destroy` in the `terraform` folder.

## Developer workflow and quality gates

The project should keep these basics in place:

- unit tests for core logic and helper behavior
- a baseline security review for dependencies and code
- clear architecture and operational documentation
- environment-driven configuration instead of hardcoded secrets

## Testing

The project includes a lightweight test suite for helper logic and AWS integration wrappers.

```bash
python -m pytest
```

## Security baseline

- AWS CLI profiles or short-lived credentials, never keys in the repo
- no secrets checked into version control; `.env` is gitignored
- each Lambda function has its own least-privilege role
- all buckets block public access

## Documentation set

- [ARCHITECTURE.md](ARCHITECTURE.md): system overview, repository map, data flow, and end-to-end explanation
- [DATA_SOURCES.md](DATA_SOURCES.md): expected source types, schemas, and safe data-handling guidance
- [data/README.md](data/README.md): the demo data and where it comes from
- [lambda/README.md](lambda/README.md): the Lambda functions and their settings
- [terraform/README.md](terraform/README.md): building and removing the AWS backend

## Contributing

When contributing to this repo:

1. keep application configuration in environment variables
2. prefer AWS CLI profiles over static credentials
3. validate tests before proposing a merge
4. update the architecture when the system changes
5. keep the repo clear and easy for the next engineer to understand

## Notes

This repository is intended to remain understandable to the next engineer without relying on tribal knowledge. The architecture, security posture, and operational flow should stay clear as the project evolves.
