"""Silver layer: parse raw emails and classify with LLM.

Scheduled job - runs every 15-30 minutes or triggered after ingest.
Reads unprocessed bronze records, parses content, classifies, writes to silver.
"""

import logging
import sys
import os
import uuid
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from config.prompts import CLASSIFY_PROMPT
from src.db import (
    read_table, write_row, update_rows,
    BRONZE_EMAILS, SILVER_PARSED,
)
from src.email_parser import parse_email
from src.llm_client import generate_json

log = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)


def process_unprocessed():
    """Find unprocessed bronze emails, parse and classify them."""
    unprocessed = read_table(BRONZE_EMAILS, filters={"processed": False})
    log.info(f"Found {len(unprocessed)} unprocessed emails")

    results = []
    for email in unprocessed:
        try:
            result = process_one(email)
            results.append(result)
        except Exception as e:
            log.error(f"Failed to process email {email.get('id')}: {e}")
            results.append({"id": email.get("id"), "status": "error", "error": str(e)})

    return results


def process_one(email: dict) -> dict:
    """Parse and classify a single email."""
    email_id = email["id"]
    sender = email.get("sender", "")
    subject = email.get("subject", "")
    body_html = email.get("body_html", "")
    body_text = email.get("body_text", "")

    # Reconstruct attachments from parallel arrays
    att_names = email.get("attachment_names") or []
    att_data = email.get("attachment_data") or []
    attachments = [
        {"name": n, "content": d}
        for n, d in zip(att_names, att_data)
    ]
    urls = email.get("urls_found") or []

    # Parse the email
    parsed = parse_email(sender, subject, body_html, body_text, attachments, urls)

    if not parsed["is_broker"]:
        # Not a known broker - mark as processed and skip
        update_rows(BRONZE_EMAILS, {"processed": True}, {"id": email_id})
        log.info(f"Skipping non-broker email {email_id} from {sender}")
        return {"id": email_id, "status": "skipped", "reason": "not_broker"}

    # Classify with LLM
    content_preview = parsed["full_text"][:500]
    prompt = CLASSIFY_PROMPT.format(subject=subject, content=content_preview)

    classification = generate_json(prompt, tier="extract")

    silver_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()

    silver_row = {
        "id": silver_id,
        "bronze_id": email_id,
        "broker": parsed["broker"],
        "is_broker": True,
        "classification": classification.get("classification", "other"),
        "classification_confidence": classification.get("confidence", 0.0),
        "sub_topics": classification.get("sub_topics", []),
        "source_type": parsed["source_type"],
        "extracted_text": parsed["full_text"],
        "parsed_at": now,
        "summarized": False,
    }

    write_row(SILVER_PARSED, silver_row)
    update_rows(BRONZE_EMAILS, {"processed": True}, {"id": email_id})

    log.info(
        f"Classified email {email_id} as {classification.get('classification')} "
        f"(confidence={classification.get('confidence')}) from {parsed['broker']}"
    )

    return {
        "id": email_id,
        "silver_id": silver_id,
        "status": "processed",
        "classification": classification.get("classification"),
        "broker": parsed["broker"],
    }


if __name__ == "__main__":
    results = process_unprocessed()
    for r in results:
        print(r)
