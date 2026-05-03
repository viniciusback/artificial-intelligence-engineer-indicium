"""
LangChain tool: search for recent SRAG news using Tavily.

Falls back to a DuckDuckGo-based search if Tavily is unavailable,
so the agent can always retrieve contextual news.
"""

import logging
import os
from typing import Any

from langchain_core.tools import tool

logger = logging.getLogger(__name__)

_QUERIES = [
    "Síndrome Respiratória Aguda Grave SRAG surto 2025",
    "SRAG internações UTI Brasil 2025",
    "influenza gripe SRAG aumento casos 2025",
]


def _search_tavily(query: str, max_results: int = 5) -> list[dict]:
    from tavily import TavilyClient
    api_key = os.getenv("TAVILY_API_KEY", "")
    if not api_key:
        raise EnvironmentError("TAVILY_API_KEY not set")
    client = TavilyClient(api_key=api_key)
    response = client.search(query=query, max_results=max_results, search_depth="advanced")
    return response.get("results", [])


def _search_duckduckgo(query: str, max_results: int = 5) -> list[dict]:
    """Fallback: use DuckDuckGo Instant Answer API (no key required)."""
    import urllib.parse
    import urllib.request
    import json

    encoded = urllib.parse.quote(query)
    url = f"https://api.duckduckgo.com/?q={encoded}&format=json&no_html=1&skip_disambig=1"
    try:
        with urllib.request.urlopen(url, timeout=10) as resp:
            data = json.loads(resp.read().decode())
        results = []
        for item in data.get("RelatedTopics", [])[:max_results]:
            if "Text" in item:
                results.append({"title": item.get("Text", "")[:100], "content": item.get("Text", ""), "url": item.get("FirstURL", "")})
        return results
    except Exception as exc:
        logger.warning("DuckDuckGo fallback failed: %s", exc)
        return []


def _run_search(query: str, max_results: int = 5) -> list[dict]:
    try:
        results = _search_tavily(query, max_results)
        logger.info("Tavily returned %d results for: %s", len(results), query)
        return results
    except Exception as exc:
        logger.warning("Tavily unavailable (%s), falling back to DuckDuckGo.", exc)
        return _search_duckduckgo(query, max_results)


@tool
def search_srag_news(query: str = "Síndrome Respiratória Aguda Grave SRAG 2025") -> dict[str, Any]:
    """
    Search for recent news articles about SRAG (Síndrome Respiratória Aguda Grave).

    Use this tool to find current context about disease outbreaks, government
    responses, and epidemiological trends to enrich the metrics in the report.

    Args:
        query: Search query string. Defaults to a broad SRAG query.

    Returns:
        dict with 'articles' list, each containing title, content snippet, and url.
    """
    results = _run_search(query, max_results=5)
    articles = [
        {
            "title": r.get("title", ""),
            "snippet": r.get("content", r.get("snippet", ""))[:500],
            "url": r.get("url", r.get("href", "")),
        }
        for r in results
    ]
    logger.info("News search returned %d articles for query: %s", len(articles), query)
    return {"query": query, "articles": articles}
