# Architecture

## Overview

InvestigAIte is a prototype research assistant for investigators. A Streamlit app takes a question, asks Amazon Bedrock which data source fits it, calls a Lambda function to retrieve the answer, and collects findings into a report.

The app runs on the developer's machine. The data, retrieval functions and models are in AWS, and [Terraform](terraform/README.md) builds all of them.

## Components

```mermaid
flowchart LR
    User[Investigator] --> App[Streamlit app, local]
    App -->|classify, explain SQL, write report| Model[Bedrock model]
    App -->|invoke| Arcos[ARCOS Lambda]
    App -->|invoke| Dea6[DEA-6 Lambda]
    Arcos -->|write SQL, summarize| Model
    Arcos -->|run SQL| Athena[Athena table]
    Athena --> ArcosBucket[(arcos bucket)]
    Dea6 -->|retrieve| KB[Bedrock knowledge base]
    Dea6 -->|write answer| Model
    KB --> Vectors[(S3 Vectors index)]
    KB -. sync .-> Dea6Bucket[(dea6 bucket)]
```

| Component | Role | Defined in |
|---|---|---|
| Streamlit app | User interface, routing, report building | `app.py`, `app_utils.py` |
| Bedrock model | Classifies questions, writes SQL and answers, explains SQL, writes reports | `model_id` in Terraform, model IDs in `.env` |
| ARCOS Lambda | Answers questions about transaction data through Athena | `lambda/arcos-nl-sql-handler/` |
| DEA-6 Lambda | Answers questions about case reports through a knowledge base | `lambda/dea6-bedrock-kb-handler/` |
| CFR Lambda | Answers questions about the CFR extract; not called by the app | `lambda/cfr-bedrock-kb-handler/` |
| Athena table | SQL access to `ARCOS.csv` | `terraform/athena.tf` |
| Knowledge bases | Vector search over the case reports and the CFR extract | `terraform/knowledge_bases.tf` |
| Demo data | The files behind the table and knowledge bases | `data/`, `terraform/main.tf` |

## Request flow

1. The investigator types a question in the app.
2. The app builds a payload from the question and the last few turns of the conversation, using the helpers in `app_utils.py`.
3. The app asks the Bedrock model to classify the question as `arcos` or `dea6`.
4. The app invokes the matching Lambda function with the payload.
5. The function retrieves what it needs and asks the model to write an answer:
   - The ARCOS function has the model write Athena SQL, runs it, retries once with the error message if the query fails, and has the model summarize the rows.
   - The DEA-6 function searches its knowledge base for relevant passages and has the model answer from them, citing CFR sections where they apply.
6. The app shows the answer. For ARCOS answers it also shows the SQL, a plain-language explanation of it, and the result rows.
7. The investigator saves findings as they go. The app asks the model to turn the saved findings into a report, which can be downloaded as a Word document.

CFR is not a routing target. Regulatory citations appear inside the ARCOS and DEA-6 answers.

## Data

The demo data and its sources are described in [data/README.md](data/README.md). The kinds of data the app expects are described in [DATA_SOURCES.md](DATA_SOURCES.md).

Athena query results go to their own bucket and expire after seven days. They are kept out of the `arcos` bucket because the table reads every file in it.

## Access and security

- The app uses the developer's AWS credentials. It needs permission to invoke the Bedrock model and the two Lambda functions.
- Each Lambda function has its own role, limited to its model, its knowledge base or table, and its buckets.
- The knowledge bases share a role that can read the source buckets, call the embedding model and use the vector indexes.
- All buckets block public access.
- No credentials or secrets are stored in the repo. `.env` holds only names and model IDs and is gitignored.

This is a prototype. It has no user sign-in, and it has not had a formal security review.

## Calls and protocols

All calls from the app and between AWS services use the AWS APIs over HTTPS. The app serves its interface on `http://localhost:8501`.

## Running it for others

The app has no hosted deployment. To share it beyond one machine, it would need a host for the Streamlit service, sign-in in front of it, and a role for the host in place of personal credentials. The backend would stay as it is.
