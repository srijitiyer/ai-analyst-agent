import json
import logging
import requests
from openai import AzureOpenAI

from config.settings import (
    AZURE_OPENAI_ENDPOINT,
    AZURE_OPENAI_API_KEY,
    AZURE_OPENAI_API_VERSION,
    MODEL_RESEARCH,
    MODEL_MONITOR,
    MODEL_EXTRACT,
    TOKEN_LIMITS,
    BING_SEARCH_API_KEY,
    BING_SEARCH_ENDPOINT,
)

log = logging.getLogger(__name__)

_client = None


def _get_client() -> AzureOpenAI:
    global _client
    if _client is None:
        _client = AzureOpenAI(
            azure_endpoint=AZURE_OPENAI_ENDPOINT,
            api_key=AZURE_OPENAI_API_KEY,
            api_version=AZURE_OPENAI_API_VERSION,
        )
    return _client


TIER_TO_DEPLOYMENT = {
    "research": MODEL_RESEARCH,
    "monitor": MODEL_MONITOR,
    "extract": MODEL_EXTRACT,
}


def generate(
    prompt: str,
    tier: str = "research",
    system_prompt: str = None,
    temperature: float = 0.3,
    json_mode: bool = False,
) -> str:
    """Call Azure OpenAI with the given prompt and tier."""
    client = _get_client()
    deployment = TIER_TO_DEPLOYMENT.get(tier, MODEL_RESEARCH)
    max_tokens = TOKEN_LIMITS.get(tier, 4096)

    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": prompt})

    kwargs = {
        "model": deployment,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}

    try:
        response = client.chat.completions.create(**kwargs)
        return response.choices[0].message.content
    except Exception as e:
        log.error(f"LLM call failed (tier={tier}): {e}")
        raise


def generate_json(
    prompt: str,
    tier: str = "research",
    system_prompt: str = None,
    temperature: float = 0.1,
) -> dict:
    """Call LLM and parse the response as JSON."""
    raw = generate(
        prompt, tier=tier, system_prompt=system_prompt,
        temperature=temperature, json_mode=True,
    )
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        log.warning("LLM returned invalid JSON, attempting to extract")
        start = raw.find("{")
        end = raw.rfind("}") + 1
        if start >= 0 and end > start:
            return json.loads(raw[start:end])
        raise


def search_web(query: str, count: int = 5) -> list[dict]:
    """Search Bing and return top results."""
    if not BING_SEARCH_API_KEY:
        log.warning("No Bing Search API key configured")
        return []

    headers = {"Ocp-Apim-Subscription-Key": BING_SEARCH_API_KEY}
    params = {"q": query, "count": count, "mkt": "en-CA"}

    try:
        resp = requests.get(BING_SEARCH_ENDPOINT, headers=headers, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        results = []
        for item in data.get("webPages", {}).get("value", []):
            results.append({
                "title": item.get("name", ""),
                "url": item.get("url", ""),
                "snippet": item.get("snippet", ""),
            })
        return results
    except Exception as e:
        log.error(f"Bing search failed: {e}")
        return []
