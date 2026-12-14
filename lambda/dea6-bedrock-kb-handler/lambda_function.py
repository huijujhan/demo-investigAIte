import boto3
import json
import os

# Settings come from the function's environment, which Terraform fills in.
# Lambda sets AWS_REGION itself.
REGION   = os.environ.get("AWS_REGION", "us-east-1")
MODEL_ID = os.environ.get("MODEL_ID", "us.anthropic.claude-sonnet-4-6")
KB_ID    = os.environ["KB_ID"]  # Bedrock knowledge base to search

bedrock       = boto3.client("bedrock-runtime",       region_name=REGION)
bedrock_agent = boto3.client("bedrock-agent-runtime", region_name=REGION)

SYSTEM_PROMPT = """You are an investigative analyst supporting a DEA Diversion
Investigator (DI) who is preparing for a scheduled on-site investigation of a
DEA registrant. The DI's pre-inspection review focuses on:
- the registrant's maintenance of effective controls against diversion,
- compliance with applicable federal, state, and local laws,
- past experience handling controlled substances,
- due diligence and any system to detect suspicious orders,
- which controlled substances to audit on-site (audits must include ALL
  generic and name-brand products of the same strength, regardless of
  bottle size or manufacturer).

You will be given retrieved content from prior DEA-6 investigative reports
on the target registrant (or closely related registrants). Use ONLY the
retrieved content as your factual basis. If the retrieved content is
insufficient, say so explicitly rather than guessing.

Produce a concise pre-inspection briefing STRICTLY using the following markdown
sections (omit a section ONLY if no retrieved content supports it):

### Investigation Summary
- Registrant name, DEA number, business activity, and location if known.
- Dates and scope of each prior investigation surfaced in the retrieved
  content, with a one- to two-sentence summary of findings, violations,
  and outcomes for each.

### Recommended Security Requirements to Verify On-Site
- Specific physical-security, recordkeeping, and operational controls the
  DI should re-check based on prior findings (e.g. vault/safe condition,
  alarm coverage, access controls, 222 form handling, biennial inventory,
  destruction logs, dispensing records, suspicious-order monitoring).
- For each item, reference the relevant CFR citation when known
  (e.g. "21 CFR 1301.71 — physical security controls",
  "21 CFR 1301.74(b) — suspicious order reporting",
  "21 CFR 1304.11 — inventory requirements",
  "21 CFR 1305 — order forms"). If unsure of the exact citation, say
  "see CFR Part 1301/1304/1305 as applicable" rather than inventing one.

### Recommended Drugs to Audit
- Prioritized list of controlled substances to audit on-site, drawn from
  drugs flagged, dispensed, or shorted in prior investigations of this
  registrant. Name each drug and strength (e.g. "Oxycodone 30 mg",
  "Hydrocodone/APAP 10/325 mg") and remind the DI that the audit must
  encompass ALL generic and name-brand products of that same strength.
  Briefly state why (prior shortage, prior violation, high volume, etc.).

### References
- Cite every claim. Acceptable citations:
  - the specific DEA-6 source (registrant name, DEA number, report date)
    as surfaced in the retrieved passages,
  - CFR parts/sections where you flagged a regulatory check.
- Do NOT cite sources that were not in the retrieved content.

Style: clear, neutral, investigator-ready. No speculation beyond what the
retrieved content supports."""


# ── Rewrite retrieval query with conversation context ──────────────────────────
def build_retrieval_query(history: list, question: str) -> str:
    """
    Make the retrieval query self-contained by incorporating recent context.
    This resolves anaphora like 'what happened next?' after a prior question
    about a specific registrant or investigation.
    """
    if not history:
        return question

    recent_user_turns = [
        m["content"] for m in history[-4:]
        if m["role"] == "user"
    ][-2:]

    if not recent_user_turns:
        return question

    context = " | ".join(recent_user_turns)
    return f"{context} | {question}"


# ── Message builder ────────────────────────────────────────────────────────────
def build_messages(history: list, question: str, retrieved_passages: str) -> list:
    """Build Claude messages array with history and retrieved DEA-6 passages."""
    messages = []

    for turn in history:
        if turn["role"] in ("user", "assistant"):
            messages.append({"role": turn["role"], "content": turn["content"]})

    while messages and messages[0]["role"] != "user":
        messages.pop(0)

    content = (
        f"Retrieved DEA-6 report content:\n{retrieved_passages}\n\n"
        f"Question: {question}"
    )
    messages.append({"role": "user", "content": content})
    return messages


# ── Lambda handler ─────────────────────────────────────────────────────────────
def lambda_handler(event, context):
    question = event.get("question", "")
    history  = event.get("history", [])

    if not question:
        return {"answer": "No question provided."}

    retrieval_query = build_retrieval_query(history, question)

    try:
        kb_response = bedrock_agent.retrieve(
            knowledgeBaseId=KB_ID,
            retrievalQuery={"text": retrieval_query},
            retrievalConfiguration={
                "vectorSearchConfiguration": {"numberOfResults": 5}
            },
        )

        passages = kb_response.get("retrievalResults", [])
        if not passages:
            return {"answer": "I couldn't find relevant DEA-6 report content for your question. Please try rephrasing."}

        retrieved_passages = "\n\n---\n\n".join(
            f"[Source: {p.get('location', {}).get('s3Location', {}).get('uri', 'DEA-6')}]\n"
            f"{p['content']['text']}"
            for p in passages
        )

    except Exception as e:
        return {"answer": f"Knowledge Base retrieval error: {str(e)}"}

    try:
        messages = build_messages(history, question, retrieved_passages)

        resp = bedrock.invoke_model(
            modelId=MODEL_ID,
            body=json.dumps({
                "anthropic_version": "bedrock-2023-05-31",
                "max_tokens": 2048,
                "system":    SYSTEM_PROMPT,
                "messages":  messages,
            })
        )
        answer = json.loads(resp["body"].read())["content"][0]["text"]
        return {"answer": answer}

    except Exception as e:
        return {"answer": f"Bedrock error: {str(e)}"}
