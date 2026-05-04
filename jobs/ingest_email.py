"""Bronze layer: ingest raw email data from Power Automate.

Can be triggered via Databricks REST API, webhook, or run as a notebook cell.
"""

import json
import logging
import sys
import os
import uuid
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.db import write_row, BRONZE_EMAILS
from src.email_parser import resolve_broker, extract_urls_from_html

log = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)


def ingest(data: dict) -> dict:
    """Store raw email data in bronze_emails table.

    Args:
        data: dict with keys: sender, subject, body_html, body_text,
              attachments (list of {name, content}), received_at
    """
    email_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()

    sender = data.get("sender", "")
    subject = data.get("subject", "")
    body_html = data.get("body_html", "")
    body_text = data.get("body_text", "")
    attachments = data.get("attachments", [])
    received_at = data.get("received_at", now)

    attachment_names = [a.get("name", "") for a in attachments]
    attachment_data = [a.get("content", "") for a in attachments]
    urls = extract_urls_from_html(body_html)

    # Check if this is a known broker
    broker = resolve_broker(sender)
    is_broker = broker is not None

    row = {
        "id": email_id,
        "sender": sender,
        "subject": subject,
        "body_html": body_html,
        "body_text": body_text,
        "attachment_names": attachment_names,
        "attachment_data": attachment_data,
        "urls_found": urls,
        "received_at": received_at,
        "ingested_at": now,
        "processed": False,
    }

    try:
        write_row(BRONZE_EMAILS, row)
        log.info(f"Ingested email {email_id} from {sender} (broker={broker})")
        return {
            "status": "ok",
            "id": email_id,
            "broker": broker,
            "is_broker": is_broker,
        }
    except Exception as e:
        log.error(f"Failed to ingest email: {e}")
        return {"status": "error", "error": str(e)}


# When called as a script (from Power Automate webhook or API):
if __name__ == "__main__":
    if len(sys.argv) > 1:
        data = json.loads(sys.argv[1])
    else:
        data = json.load(sys.stdin)
    result = ingest(data)
    print(json.dumps(result))
