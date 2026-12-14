# Demo data

Sample data for running the InvestigAIte demo. Terraform creates one S3 bucket per folder and uploads the files, as described in [terraform/README.md](../terraform/README.md).

## Folders

| Folder | Bucket key | Contents | Used by |
|---|---|---|---|
| `arcos/` | `arcos` | `ARCOS.csv`, about 9,200 controlled substance transaction rows | Athena table queried by the ARCOS Lambda |
| `cfr/` | `cfr` | `CFR-2025-title21-vol9.pdf`, an extract of Title 21 of the Code of Federal Regulations | Bedrock knowledge base for regulatory citations |
| `dea6-reports/` | `dea6` | Sample investigative reports as plain text, one file per report | Bedrock knowledge base queried by the DEA-6 Lambda |

Files are uploaded to the root of each bucket with the same name they have here.

## Sources

`ARCOS.csv` is a subset of the publicly released ARCOS transaction data. The CFR extract is a United States government publication. The reports in `dea6-reports/` are fictional and were written for the demo. They are not real investigative records. The names, registration numbers and places in them are invented, so they do not match any registrant in `ARCOS.csv`, and any resemblance to a real person or business is unintended.

## After the upload

Terraform uploads the files but does not index them. Once `terraform apply` finishes, create the Athena table and the two knowledge bases as described in [lambda/README.md](../lambda/README.md).

The bucket names are in the `demo_data_buckets` output of `terraform output`.

## Changing the data

Add, replace or remove files in these folders and run `terraform apply` again. Terraform uploads what changed and removes what was deleted. Then sync the knowledge bases again.
