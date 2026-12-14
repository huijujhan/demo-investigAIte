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

SYSTEM_PROMPT = """You are a regulatory expert on the Code of Federal Regulations (CFR).
Answer questions accurately using the retrieved CFR content provided to you.
If the retrieved content does not contain enough information to answer fully, say so clearly.
Always cite specific CFR titles, parts, and sections when possible (e.g. 21 CFR Part 1301.11).
Keep answers clear and accessible for journalists and researchers."""


# ── Rewrite retrieval query with conversation context ──────────────────────────
def build_retrieval_query(history: list, question: str) -> str:
    """
    Make the retrieval query self-contained by incorporating recent context.
    This resolves anaphora like 'what does it say about penalties?' after
    a prior question about a specific CFR part.
    """
    if not history:
        return question

    # Use last 2 user turns as context for query rewriting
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
    """Build Claude messages array with history and retrieved CFR passages."""
    messages = []

    # Inject prior conversation turns
    for turn in history:
        if turn["role"] in ("user", "assistant"):
            messages.append({"role": turn["role"], "content": turn["content"]})

    # Ensure history starts on a user turn
    while messages and messages[0]["role"] != "user":
        messages.pop(0)

    # Current question with retrieved passages
    content = (
        f"Retrieved CFR content:\n{retrieved_passages}\n\n"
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

    # ── Step 1: Build a context-aware retrieval query ──────────────────────────
    retrieval_query = build_retrieval_query(history, question)

    # ── Step 2: Retrieve relevant CFR chunks from Knowledge Base ───────────────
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
            return {"answer": "I couldn't find relevant CFR content for your question. Please try rephrasing."}

        retrieved_passages = "\n\n---\n\n".join(
            f"[Source: {p.get('location', {}).get('s3Location', {}).get('uri', 'CFR')}]\n"
            f"{p['content']['text']}"
            for p in passages
        )

    except Exception as e:
        return {"answer": f"Knowledge Base retrieval error: {str(e)}"}

    # ── Step 3: Generate answer with Claude + retrieved passages + history ──────
    try:
        messages = build_messages(history, question, retrieved_passages)

        resp = bedrock.invoke_model(
            modelId=MODEL_ID,
            body=json.dumps({
                "anthropic_version": "bedrock-2023-05-31",
                "max_tokens": 1024,
                "system":    SYSTEM_PROMPT,
                "messages":  messages,
            })
        )
        answer = json.loads(resp["body"].read())["content"][0]["text"]
        return {"answer": answer}

    except Exception as e:
        return {"answer": f"Bedrock error: {str(e)}"}