# Lambda functions

Source for the three Lambda functions behind the app. Terraform does not deploy them yet, so create them by hand with the settings below.

## Functions

| Folder | What it does | Called by the app |
|---|---|---|
| `arcos-nl-sql-handler/` | Turns a question into Athena SQL over the ARCOS table, runs it and summarizes the result | Yes, as `ARCOS_LAMBDA_NAME` |
| `dea6-bedrock-kb-handler/` | Retrieves matching case reports from a Bedrock knowledge base and writes an answer | Yes, as `DEA6_LAMBDA_NAME` |
| `cfr-bedrock-kb-handler/` | Retrieves matching CFR passages from a Bedrock knowledge base and writes an answer | No, kept for reference |

## Settings

All three use the same settings.

| Setting | Value |
|---|---|
| Runtime | Python 3.14 |
| Handler | `lambda_function.lambda_handler` |
| Architecture | x86_64 |
| Memory | 128 MB |
| Timeout | 60 seconds |
| Layers and packages | None, only `boto3` from the runtime |
| Environment variables | None |

## Values to edit

Each function has a few constants at the top of `lambda_function.py`. Change them to match your account before deploying.

| Function | Constant | Set it to |
|---|---|---|
| All | `region_name` | The region the function runs in |
| All | `MODEL_ID` | A Bedrock model your account can use |
| `arcos-nl-sql-handler` | `ATHENA_DATABASE` | The Athena database, `arcos_db` if you use [arcos_table.sql](arcos_table.sql) |
| `arcos-nl-sql-handler` | `ATHENA_OUTPUT` | An S3 location for query results, outside the `arcos` data bucket |
| `dea6-bedrock-kb-handler` | `KB_ID` | The ID of the knowledge base over the `dea6` bucket |
| `cfr-bedrock-kb-handler` | `KB_ID` | The ID of the knowledge base over the `cfr` bucket |

Keep `ATHENA_OUTPUT` out of the `arcos` bucket. The table reads every file in that bucket, so query results saved there would be read back as data.

## Permissions

Give each function's role the basic Lambda logging policy plus:

| Function | Needs |
|---|---|
| `arcos-nl-sql-handler` | Bedrock model invocation, Athena queries, Glue catalog read, read on the `arcos` bucket, read and write on the query results location |
| `dea6-bedrock-kb-handler` | Bedrock model invocation and knowledge base retrieval |
| `cfr-bedrock-kb-handler` | Bedrock model invocation and knowledge base retrieval |

## Supporting resources

Create these after `terraform apply` has uploaded the [demo data](../data/README.md).

### Athena table

Run [arcos_table.sql](arcos_table.sql) in the Athena query editor, with the `arcos` bucket name filled in.

### Knowledge bases

Create two Bedrock knowledge bases with S3 Vectors as the vector store.

| Knowledge base | Data source | Embedding model |
|---|---|---|
| Case reports | The `dea6` bucket | Amazon Titan Text Embeddings V2 |
| CFR | The `cfr` bucket | Amazon Titan Embeddings G1 Text |

Sync each one, then put its ID in the matching function's `KB_ID`.
