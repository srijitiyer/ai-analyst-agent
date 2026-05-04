import base64
import io
import logging
import re
import requests
from bs4 import BeautifulSoup
from PyPDF2 import PdfReader

from config.settings import BROKER_DOMAINS

log = logging.getLogger(__name__)


def resolve_broker(sender_email: str) -> str | None:
    """Match sender email domain against known broker domains."""
    if not sender_email:
        return None
    domain = sender_email.split("@")[-1].lower().strip()
    # Check exact match first, then check if domain ends with a known broker domain
    if domain in BROKER_DOMAINS:
        return BROKER_DOMAINS[domain]
    for broker_domain, broker_name in BROKER_DOMAINS.items():
        if domain.endswith("." + broker_domain) or domain == broker_domain:
            return broker_name
    return None


def extract_text_from_html(html: str) -> str:
    """Strip HTML tags and return plain text."""
    if not html:
        return ""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "head"]):
        tag.decompose()
    text = soup.get_text(separator="\n")
    lines = [line.strip() for line in text.splitlines()]
    return "\n".join(line for line in lines if line)


def extract_urls_from_html(html: str) -> list[str]:
    """Find all URLs in the email HTML body."""
    if not html:
        return []
    soup = BeautifulSoup(html, "html.parser")
    urls = []
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if href.startswith(("http://", "https://")):
            urls.append(href)
    return list(dict.fromkeys(urls))  # deduplicate, preserve order


def download_pdf_from_url(url: str) -> bytes | None:
    """Download a PDF from a URL. Returns bytes or None on failure."""
    try:
        resp = requests.get(url, timeout=30, allow_redirects=True)
        resp.raise_for_status()
        content_type = resp.headers.get("Content-Type", "")
        if "pdf" in content_type.lower() or url.lower().endswith(".pdf"):
            return resp.content
        return None
    except Exception as e:
        log.warning(f"Failed to download PDF from {url}: {e}")
        return None


def extract_text_from_pdf(pdf_bytes: bytes) -> str:
    """Extract text from PDF bytes using PyPDF2."""
    try:
        reader = PdfReader(io.BytesIO(pdf_bytes))
        text_parts = []
        for page in reader.pages:
            page_text = page.extract_text()
            if page_text:
                text_parts.append(page_text)
        return "\n".join(text_parts)
    except Exception as e:
        log.error(f"Failed to extract text from PDF: {e}")
        return ""


def extract_text_from_attachment(name: str, content_base64: str) -> str:
    """Decode base64 attachment. If PDF, extract text. Otherwise return decoded string."""
    try:
        raw = base64.b64decode(content_base64)
    except Exception as e:
        log.error(f"Failed to decode base64 for attachment {name}: {e}")
        return ""

    if name.lower().endswith(".pdf"):
        return extract_text_from_pdf(raw)

    # Try to decode as text
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        try:
            return raw.decode("latin-1")
        except Exception:
            log.warning(f"Could not decode attachment {name} as text")
            return ""


def scrape_portal_page(url: str) -> str | None:
    """Scrape a web page for text content.

    This won't work for auth-walled broker portals - it only handles
    publicly accessible pages or pages with link-based auth tokens.
    """
    try:
        resp = requests.get(url, timeout=30, allow_redirects=True, headers={
            "User-Agent": "Mozilla/5.0 (compatible; research-bot)"
        })
        resp.raise_for_status()
        content_type = resp.headers.get("Content-Type", "")
        if "html" not in content_type.lower():
            return None
        soup = BeautifulSoup(resp.text, "html.parser")
        for tag in soup(["script", "style", "nav", "header", "footer"]):
            tag.decompose()
        text = soup.get_text(separator="\n")
        lines = [line.strip() for line in text.splitlines()]
        clean = "\n".join(line for line in lines if line)
        return clean if len(clean) > 100 else None
    except Exception as e:
        log.warning(f"Failed to scrape {url}: {e}")
        return None


def parse_email(
    sender: str,
    subject: str,
    body_html: str,
    body_text: str,
    attachments: list[dict] | None = None,
    urls: list[str] | None = None,
) -> dict:
    """Orchestrate email parsing. Returns structured result with extracted text.

    Args:
        sender: sender email address
        subject: email subject
        body_html: raw HTML body
        body_text: plain text body (fallback)
        attachments: list of {"name": str, "content": str (base64)}
        urls: pre-extracted URLs (if None, extracted from HTML)
    """
    attachments = attachments or []
    broker = resolve_broker(sender)
    is_broker = broker is not None

    if urls is None:
        urls = extract_urls_from_html(body_html)

    full_text = ""
    source_type = "email_body"

    # Priority 1: PDF attachments
    for att in attachments:
        att_name = att.get("name", "")
        att_content = att.get("content", "")
        if att_name.lower().endswith(".pdf") and att_content:
            text = extract_text_from_attachment(att_name, att_content)
            if text and len(text) > 200:
                full_text = text
                source_type = "pdf_attachment"
                break

    # Priority 2: PDF links in email body
    if not full_text:
        for url in urls:
            if ".pdf" in url.lower():
                pdf_bytes = download_pdf_from_url(url)
                if pdf_bytes:
                    text = extract_text_from_pdf(pdf_bytes)
                    if text and len(text) > 200:
                        full_text = text
                        source_type = "pdf_link"
                        break

    # Priority 3: Scrape portal links
    if not full_text:
        for url in urls:
            if any(d in url for d in BROKER_DOMAINS):
                text = scrape_portal_page(url)
                if text and len(text) > 200:
                    full_text = text
                    source_type = "portal"
                    break

    # Priority 4: Email body text
    if not full_text:
        full_text = extract_text_from_html(body_html) if body_html else (body_text or "")
        source_type = "email_body"

    # Fallback: if we got content from PDF/portal but it's short, append email body
    email_body_text = extract_text_from_html(body_html) if body_html else (body_text or "")
    if source_type != "email_body" and email_body_text:
        full_text = full_text + "\n\n--- Email Body ---\n" + email_body_text

    return {
        "broker": broker,
        "is_broker": is_broker,
        "full_text": full_text,
        "source_type": source_type,
        "urls_found": urls,
    }
