# Terraform

Builds the AWS backend for InvestigAIte in one step. The Streamlit app runs on your own machine and calls this backend.

## What it creates

| Part | Resources | File |
|---|---|---|
| Demo data | One S3 bucket per folder under [data](../data/README.md), with the files uploaded | `main.tf` |
| Athena | The `arcos_db.arcos_data` table over the ARCOS file, and a bucket for query results | `athena.tf` |
| Knowledge bases | Two Bedrock knowledge bases, for the case reports and the CFR extract, with their vectors in S3 Vectors | `knowledge_bases.tf` |
| Lambda functions | The three functions under [lambda](../lambda/README.md), with a role and log group each | `lambda.tf` |

```mermaid
flowchart LR
    App[Streamlit app on your machine] -->|classify, explain, report| Bedrock[Bedrock model]
    App -->|invoke| Arcos[ARCOS Lambda]
    App -->|invoke| Dea6[DEA-6 Lambda]
    Arcos --> Athena[Athena table] --> ArcosData[(arcos bucket)]
    Arcos --> Bedrock
    Dea6 --> KB[Knowledge base] --> Dea6Data[(dea6 bucket)]
    Dea6 --> Bedrock
```

## Before you start

- Terraform 1.5 or later.
- The AWS CLI, signed in to the account you want to use. Check with `aws sts get-caller-identity`.
- Bedrock access in your region to the model in `model_id` and to Amazon Titan Text Embeddings V2.

## Steps

### 1. Choose your settings

```bash
cd terraform
cp terraform.tfvars.example terraform.tfvars
```

On Windows PowerShell use `Copy-Item` instead of `cp`.

The defaults work as they are. Change `environment` if someone else already runs this in the same AWS account, and give the Lambda functions different names too.

### 2. Apply

```bash
terraform init
terraform apply
```

The apply takes a few minutes. Its last step starts a sync of each knowledge base, which finishes a minute or two after the apply returns.

### 3. Write the app settings

```bash
terraform output -raw dotenv > ../.env
```

Then run the app as described in the [main README](../README.md#run-the-app).

### 4. Tear down

```bash
terraform destroy
```

This removes everything above, including the buckets and their uploaded files. The files in the repo are not touched.

## Changing things

- To change the demo data, edit the files under `data/` and apply again. Terraform uploads what changed and starts a new sync.
- To change a Lambda function, edit its `lambda_function.py` and apply again.

## Cost

Nothing here bills by the hour. Storage for the demo data and vectors comes to a few cents a month, and each question costs a small amount in Bedrock, Lambda and Athena usage.

## If something fails

| Symptom | Likely cause |
|---|---|
| Apply fails with an access denied error on a model | The model is not enabled for your account in that region |
| The DEA-6 answers say no relevant content was found | The knowledge base sync has not finished yet |
| Apply fails because a name already exists | Another deployment in the account uses the same `environment` or Lambda names |

To check a sync, use the IDs from `terraform output`:

```bash
aws bedrock-agent list-ingestion-jobs --knowledge-base-id <id> --data-source-id <id>
```
