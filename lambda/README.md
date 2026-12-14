# Lambda functions

Source for the three Lambda functions behind the app. [Terraform](../terraform/README.md) packages and deploys them, so there is nothing to set up by hand.

## Functions

| Folder | What it does | Called by the app |
|---|---|---|
| `arcos-nl-sql-handler/` | Turns a question into Athena SQL over the ARCOS table, runs it and summarizes the result | Yes, as `ARCOS_LAMBDA_NAME` |
| `dea6-bedrock-kb-handler/` | Retrieves matching case reports from a Bedrock knowledge base and writes an answer | Yes, as `DEA6_LAMBDA_NAME` |
| `cfr-bedrock-kb-handler/` | Retrieves matching CFR passages from a Bedrock knowledge base and writes an answer | No, kept for reference |

Each function is a single `lambda_function.py` that needs only `boto3`, which the Lambda runtime provides.

## Request and response

The app sends every function the same payload:

```json
{ "question": "...", "history": [{ "role": "user", "content": "..." }] }
```

Each function returns an `answer`. The ARCOS function also returns the `sql` it ran and the result rows.

## Settings

Each function reads its settings from environment variables, which Terraform fills in.

| Variable | Used by | Meaning |
|---|---|---|
| `MODEL_ID` | All | Bedrock model or inference profile that writes the SQL and answers |
| `KB_ID` | DEA-6 and CFR | Knowledge base to search |
| `ATHENA_DATABASE` | ARCOS | Athena database that holds the table |
| `ATHENA_OUTPUT` | ARCOS | S3 location for query results |

The ARCOS function's prompt refers to the table as `arcos_db.arcos_data`. If you rename the table in Terraform, change the prompt to match.

## Permissions

Terraform gives each function its own role with only what it uses. The policies are in [lambda.tf](../terraform/lambda.tf).
