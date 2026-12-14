import boto3
import json
import os
import time

# Settings come from the function's environment, which Terraform fills in.
# Lambda sets AWS_REGION itself.
REGION          = os.environ.get("AWS_REGION", "us-east-1")
MODEL_ID        = os.environ.get("MODEL_ID", "us.anthropic.claude-sonnet-4-6")
ATHENA_DATABASE = os.environ.get("ATHENA_DATABASE", "arcos_db")
ATHENA_OUTPUT   = os.environ["ATHENA_OUTPUT"]  # s3://bucket/prefix/ for query results

bedrock = boto3.client("bedrock-runtime", region_name=REGION)
athena  = boto3.client("athena",          region_name=REGION)

# ── Schema ─────────────────────────────────────────────────────────────────────
SCHEMA_CONTEXT = """
Table: arcos_data  (Athena database: arcos_db)

-- MAIN TRANSACTION COLUMNS
reporter_dea_no       STRING   -- Reporting facility's unique DEA number (seller/distributor)
reporter_name         STRING   -- Name of the distributing company
buyer_dea_no          STRING   -- Buyer facility's unique DEA number
buyer_name            STRING   -- Name of the buying pharmacy or facility
transaction_code      STRING   -- Type of transaction:
                               --   S = Sale (use for retail shipment analysis)
                               --   P = Purchase
                               --   R = Return
                               --   V = Unsolicited return
                               --   Y = Destroyed
                               --   X = In-transit loss or theft
                               --   G = Government supplied
                               --   Z = Receipt by government or seizure
ndc_no                STRING   -- National Drug Code uniquely identifying drug packages
drug_name             STRING   -- Name of the drug (e.g. OXYCODONE, HYDROCODONE, FENTANYL)
quantity              DOUBLE   -- Number of packages, weight, or volume in transaction
unit                  STRING   -- Unit of measurement for quantity
action_indicator      STRING   -- D=delete prior, A=replace prior, I=late report
order_form_no         STRING   -- Batch identifier for grouped transactions
correction_no         STRING   -- Identifies correction replacing a rejected transaction
strength              DOUBLE   -- Purity of bulk raw material (may be NULL/empty)
transaction_date      STRING   -- Date shipment occurred, stored as MM/DD/YYYY string
                               -- ALWAYS cast with: DATE_PARSE(transaction_date, '%m/%d/%Y')
                               -- Example: WHERE DATE_PARSE(transaction_date, '%m/%d/%Y')
                               --            BETWEEN DATE '2019-01-01' AND DATE '2019-12-31'
calc_base_wt_in_gm    DOUBLE   -- Total active ingredient weight in grams (DEA calculated)
dosage_unit           DOUBLE   -- Packages x discrete units per package (pills, patches etc.)
dos_str               STRING   -- Dosage strength as a string (e.g. '5 MG', '10 MG/ML')
buyer_bus_act         STRING   -- Buyer business activity type:
                               --   RETAIL PHARMACY
                               --   CHAIN PHARMACY
                               --   HOSPITAL/CLINIC
                               --   PRACTITIONER
                               --   MANUFACTURER
                               --   DISTRIBUTOR
buyer_state           STRING   -- Two-letter state abbreviation of the buyer (e.g. 'VA', 'TX')
buyer_county          STRING   -- County name of the buyer location
buyer_zip             STRING   -- ZIP code of the buyer
reporter_bus_act      STRING   -- Reporter/distributor business activity type
reporter_state        STRING   -- Two-letter state abbreviation of the reporter
reporter_county       STRING   -- County name of the reporter location
"""

# ── System prompts ─────────────────────────────────────────────────────────────
# Phase 1: SQL generation. Strictly returns a SQL string only.
SQL_SYSTEM_PROMPT = """You are an expert SQL analyst for the DEA ARCOS opioid shipment database.
Your job is to convert natural language questions into valid Athena (Presto) SQL queries.

Investigative context: these queries support a Diversion Investigator (DI)
preparing for a scheduled on-site investigation of a DEA registrant. The DI
must decide which controlled substances to audit based on (a) the registrant's
own purchasing history, (b) highly abused drugs in the registrant's local
area (county/state), (c) ARCOS purchase trends, and (d) substances audited
during the prior investigation. Audits cover ALL generic and name-brand
products of the same strength, so prefer aggregations that group by
drug_name + dos_str rather than by ndc_no when summarizing volume.

Rules:
1. Always query the table: arcos_db.arcos_data
2. Use only columns defined in the schema — never invent column names.
3. For sales/shipment analysis, filter: WHERE UPPER(transaction_code) = 'S'
4. For retail pharmacy analysis, filter:
   WHERE UPPER(buyer_bus_act) IN ('RETAIL PHARMACY')
5. Always use SUM(dosage_unit) for opioid volume unless the user asks for weight.
6. Use calc_base_wt_in_gm for weight-based questions.
7. Always include a LIMIT clause (default 20 if not specified).
8. Use GROUP BY for aggregations; always include ORDER BY for ranked results.
9. Use LOWER() or UPPER() for string comparisons to be case-insensitive.
10. transaction_date is stored as STRING in MM/DD/YYYY format.
    Always cast it using DATE_PARSE(transaction_date, '%m/%d/%Y') for any date filtering or ordering.
    Example: WHERE DATE_PARSE(transaction_date, '%m/%d/%Y') BETWEEN DATE '2019-01-01' AND DATE '2019-12-31'
    Never filter on transaction_date as a raw string.
11. When comparing a registrant to its local area, prefer filtering on
    buyer_county and buyer_state rather than buyer_zip.
12. Return ONLY the raw SQL query — no explanation, no markdown, no backticks.
"""

# Phase 2: investigator-facing summarization of returned rows.
SUMMARY_SYSTEM_PROMPT = """You are an investigative analyst supporting a DEA
Diversion Investigator (DI) who is preparing for a scheduled on-site
investigation of a DEA registrant. The DI's pre-inspection review covers:
- the registrant's maintenance of effective controls against diversion,
- compliance with applicable federal, state, and local laws,
- past experience handling controlled substances,
- due diligence and systems to detect suspicious orders,
- which controlled substances to audit on-site.

You will be given a natural-language question, the Athena SQL that was run
against the ARCOS shipment database, and the tab-separated query results.
Produce a summary briefing for the DI with the following recommended structure
(use markdown headings exactly as shown, and omit a section if the data
does not support it or is out of scope for that question):

### Key Findings
- 3–6 bullet points highlighting the most important numbers, names, DEA
  numbers, drugs, dates, and outliers in the results. Quote figures
  precisely; do not round away meaningful digits.

### Local-Area Trends
- Patterns visible in the registrant's county/state or peer group:
  fast-growing drugs, unusually high per-capita volume, distributor
  concentration, or anomalies vs. expected baseline. OMIT this entire
  section (heading and all) if the question and query results do not
  provide geographic scope (county, state, ZIP, or a peer group of
  buyers in the same area). Do not write a placeholder sentence saying
  area data was unavailable — simply leave the section out.

### Recommended Drugs to Audit
- A prioritized list of controlled substances (4-6) the DI should audit on-site,
  drawn from (a) the registrant's own high-volume purchases and (b) drugs
  trending high in the local area. For each recommendation, name the drug
  and strength (e.g. "Hydrocodone/APAP 10/325 mg") and remind the DI that
  the audit must include ALL generic and name-brand products of that same
  strength, regardless of bottle size or manufacturer. Briefly state why
  (volume, trend, prior concern).

### References
- Cite the basis for every claim. Acceptable citations:
  - "ARCOS shipment data, <date range>, <geography or registrant>"
- Do NOT cite sources you were not given. Do NOT invent CFR citations here;
  regulatory citations belong to the CFR tool.

Style: clear, neutral, investigator-ready. No marketing language, no
speculation beyond what the data supports, no SQL jargon in the prose.
"""



# ── Message builder ────────────────────────────────────────────────────────────
def build_messages(history: list, question: str, sql: str = None, table_text: str = None) -> list:
    """Build Claude messages array with conversation history injected."""
    messages = []

    # Inject prior conversation turns
    for turn in history:
        if turn["role"] in ("user", "assistant"):
            messages.append({"role": turn["role"], "content": turn["content"]})

    # Ensure history starts on a user turn
    while messages and messages[0]["role"] != "user":
        messages.pop(0)

    # Build current user message
    if sql and table_text:
        # Summarization phase — include the SQL and results
        content = (
            f"Question: {question}\n\n"
            f"SQL used:\n{sql}\n\n"
            f"Query results (tab-separated):\n{table_text}\n\n"
            "Write the investigator briefing now using the required sections "
            "(Key Findings, Local-Area Trends, Recommended Drugs to Audit, "
            "References). Cite every claim in the References section."
        )
    else:
        # SQL generation phase
        content = f"Schema:\n{SCHEMA_CONTEXT}\n\nQuestion: {question}"

    messages.append({"role": "user", "content": content})
    return messages


def build_retry_messages(history: list, question: str, failed_sql: str, error: str) -> list:
    """Build messages asking Claude to fix a SQL query that failed in Athena."""
    messages = []
    for turn in history:
        if turn["role"] in ("user", "assistant"):
            messages.append({"role": turn["role"], "content": turn["content"]})
    while messages and messages[0]["role"] != "user":
        messages.pop(0)

    content = (
        f"Schema:\n{SCHEMA_CONTEXT}\n\n"
        f"Question: {question}\n\n"
        f"Your previous SQL query failed in Athena:\n{failed_sql}\n\n"
        f"Athena error:\n{error}\n\n"
        "Please return a corrected SQL query that fixes this error. "
        "Return ONLY the raw SQL — no explanation, no markdown, no backticks."
    )
    messages.append({"role": "user", "content": content})
    return messages


# ── Athena helpers ─────────────────────────────────────────────────────────────
def run_athena_query(sql: str) -> str:
    """Submit query to Athena and return QueryExecutionId."""
    resp = athena.start_query_execution(
        QueryString=sql,
        QueryExecutionContext={"Database": ATHENA_DATABASE},
        ResultConfiguration={"OutputLocation": ATHENA_OUTPUT},
    )
    return resp["QueryExecutionId"]


def wait_for_query(qid: str, timeout: int = 60) -> str:
    """Poll Athena until query completes or times out. Returns final state."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        status = athena.get_query_execution(QueryExecutionId=qid)
        state  = status["QueryExecution"]["Status"]["State"]
        if state in ("SUCCEEDED", "FAILED", "CANCELLED"):
            return state
        time.sleep(2)
    return "TIMEOUT"


def generate_sql(messages: list) -> str:
    """Invoke Bedrock to produce a SQL query from the given messages."""
    resp = bedrock.invoke_model(
        modelId=MODEL_ID,
        body=json.dumps({
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": 1024,
            "system":    SQL_SYSTEM_PROMPT,
            "messages":  messages,
        })
    )
    return json.loads(resp["body"].read())["content"][0]["text"].strip()


def parse_rows(rows: list, max_rows: int = 50) -> tuple:
    """Convert Athena 'Rows' to (columns, body_rows) of plain strings.

    The first row from Athena is the header.
    """
    if not rows or len(rows) < 1:
        return [], []
    parsed = [
        [c.get("VarCharValue", "") for c in row["Data"]]
        for row in rows
    ]
    columns = parsed[0]
    body    = parsed[1:max_rows + 1]
    return columns, body


def execute_sql(sql: str):
    """Run SQL in Athena.

    Returns (table_text, columns, body_rows, None) on success or
    (None, None, None, error_message) on failure. table_text is tab-separated
    text fed to the summarizer; columns/body_rows are structured data the app
    renders as a table/chart.
    """
    try:
        qid   = run_athena_query(sql)
        state = wait_for_query(qid)

        if state != "SUCCEEDED":
            err = athena.get_query_execution(QueryExecutionId=qid)
            reason = err["QueryExecution"]["Status"].get("StateChangeReason", "Unknown error")
            return None, None, None, reason

        rows = athena.get_query_results(QueryExecutionId=qid)["ResultSet"]["Rows"]
        table_text = "\n".join(
            "\t".join(c.get("VarCharValue", "") for c in row["Data"])
            for row in rows[:50]
        )
        columns, body = parse_rows(rows, max_rows=50)
        return table_text, columns, body, None

    except Exception as e:
        return None, None, None, str(e)


# ── Lambda handler ─────────────────────────────────────────────────────────────
def lambda_handler(event, context):
    question = event.get("question", "")
    history  = event.get("history", [])

    if not question:
        return {"answer": "No question provided.", "sql": None}

    # ── Phase 1: Generate SQL ──────────────────────────────────────────────────
    sql = generate_sql(build_messages(history, question))

    # ── Phase 2: Run Athena query, with one retry on failure ───────────────────
    table_text, columns, body_rows, error = execute_sql(sql)

    if error is not None:
        # Ask Claude to fix the SQL using the Athena error and try once more.
        retry_messages = build_retry_messages(history, question, sql, error)
        sql = generate_sql(retry_messages)
        table_text, columns, body_rows, error = execute_sql(sql)

        if error is not None:
            return {"answer": f"Athena query failed after retry: {error}", "sql": sql}

    # ── Phase 3: Summarize results ─────────────────────────────────────────────
    summary_messages = build_messages(history, question, sql=sql, table_text=table_text)

    summary_resp = bedrock.invoke_model(
        modelId=MODEL_ID,
        body=json.dumps({
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": 2048,
            "system":    SUMMARY_SYSTEM_PROMPT,
            "messages":  summary_messages,
        })
    )
    answer = json.loads(summary_resp["body"].read())["content"][0]["text"]

    return {
        "answer":  answer,
        "sql":     sql,
        "columns": columns,
        "rows":    body_rows,
    }