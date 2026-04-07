"""
AutoOps AI - External Web Search Service
Searches external sources (StackOverflow, GitHub Issues, Dev docs)
using the requests library synchronously run in an executor.
Falls back gracefully if network is unavailable.
"""

import asyncio
import logging
import urllib.request
import urllib.parse
import urllib.error
import json
import re
from typing import List, Dict, Any, Optional

logger = logging.getLogger(__name__)

# ── DuckDuckGo Instant Answer API (no key required) ───────────────────────────

DDGO_URL = "https://api.duckduckgo.com/"
GITHUB_SEARCH_URL = "https://api.github.com/search/issues"
SO_SEARCH_URL = "https://api.stackexchange.com/2.3/search/advanced"

_search_available: Optional[bool] = None   # cached after first probe


async def _is_network_available() -> bool:
    """Quick probe to check if outbound HTTP works."""
    global _search_available
    if _search_available is not None:
        return _search_available
    try:
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, _probe_network)
        _search_available = True
        logger.info("External web search: network available")
    except Exception:
        _search_available = False
        logger.info("External web search: network unavailable — using KB only")
    return _search_available


def _probe_network():
    req = urllib.request.Request(
        "https://api.duckduckgo.com/?q=test&format=json&no_html=1",
        headers={"User-Agent": "AutoOps-AI/1.0"},
    )
    urllib.request.urlopen(req, timeout=5)


def _ddgo_search(query: str, max_results: int = 3) -> List[Dict[str, Any]]:
    """DuckDuckGo Instant Answer API (free, no key)."""
    params = urllib.parse.urlencode({
        "q": query,
        "format": "json",
        "no_html": "1",
        "skip_disambig": "1",
    })
    url = f"{DDGO_URL}?{params}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "AutoOps-AI/1.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode())

        results = []
        # Abstract (main answer)
        if data.get("Abstract"):
            results.append({
                "title": data.get("Heading", query),
                "snippet": data["Abstract"][:300],
                "url": data.get("AbstractURL", ""),
                "source": "DuckDuckGo",
            })
        # Related topics
        for topic in data.get("RelatedTopics", [])[:max_results]:
            if isinstance(topic, dict) and topic.get("Text"):
                results.append({
                    "title": topic.get("Text", "")[:80],
                    "snippet": topic.get("Text", "")[:300],
                    "url": topic.get("FirstURL", ""),
                    "source": "DuckDuckGo",
                })
        return results[:max_results]
    except Exception as e:
        logger.debug(f"DuckDuckGo search failed: {e}")
        return []


def _stackoverflow_search(query: str, max_results: int = 3) -> List[Dict[str, Any]]:
    """StackExchange API v2.3 — free, no key for basic search."""
    params = urllib.parse.urlencode({
        "q": query,
        "site": "stackoverflow",
        "sort": "relevance",
        "accepted": "True",
        "pagesize": max_results,
        "filter": "withbody",
    })
    url = f"{SO_SEARCH_URL}?{params}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "AutoOps-AI/1.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode())

        results = []
        for item in data.get("items", [])[:max_results]:
            snippet = re.sub(r"<[^>]+>", "", item.get("body", ""))[:300]
            results.append({
                "title": item.get("title", "")[:100],
                "snippet": snippet,
                "url": item.get("link", ""),
                "source": "StackOverflow",
                "score": item.get("score", 0),
                "is_answered": item.get("is_answered", False),
            })
        return results
    except Exception as e:
        logger.debug(f"StackOverflow search failed: {e}")
        return []


def _github_search(query: str, max_results: int = 3) -> List[Dict[str, Any]]:
    """GitHub Issues search — no auth for public repos."""
    params = urllib.parse.urlencode({
        "q": f"{query} is:issue is:open",
        "sort": "reactions",
        "per_page": max_results,
    })
    url = f"{GITHUB_SEARCH_URL}?{params}"
    try:
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "AutoOps-AI/1.0",
                "Accept": "application/vnd.github.v3+json",
            },
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode())

        results = []
        for item in data.get("items", [])[:max_results]:
            results.append({
                "title": item.get("title", "")[:100],
                "snippet": (item.get("body") or "")[:300],
                "url": item.get("html_url", ""),
                "source": "GitHub Issues",
                "reactions": item.get("reactions", {}).get("total_count", 0),
                "repo": item.get("repository_url", "").split("/")[-2:],
            })
        return results
    except Exception as e:
        logger.debug(f"GitHub search failed: {e}")
        return []


async def search_external(
    query: str,
    incident_type: str = "unknown",
    max_results: int = 5,
) -> List[Dict[str, Any]]:
    """
    Search external sources for solutions.
    Sources: DuckDuckGo, StackOverflow, GitHub Issues.
    Returns combined results, gracefully handles network unavailability.
    """
    if not await _is_network_available():
        return _get_fallback_results(query, incident_type)

    loop = asyncio.get_event_loop()

    # Run all searches concurrently in executor
    ddgo_future = loop.run_in_executor(None, _ddgo_search, query, 2)
    so_future = loop.run_in_executor(None, _stackoverflow_search, query, 2)
    gh_future = loop.run_in_executor(None, _github_search, query, 2)

    try:
        ddgo, so, gh = await asyncio.gather(ddgo_future, so_future, gh_future, return_exceptions=True)

        results = []
        for r in [ddgo, so, gh]:
            if isinstance(r, list):
                results.extend(r)

        if results:
            logger.info(f"External search '{query[:40]}': {len(results)} results")
            return results[:max_results]
    except Exception as e:
        logger.warning(f"External search failed: {e}")

    return _get_fallback_results(query, incident_type)


def _get_fallback_results(query: str, incident_type: str) -> List[Dict[str, Any]]:
    """Static curated fallback results when network is unavailable."""
    fallbacks = {
        "outage": [
            {
                "title": "SRE Incident Response Checklist",
                "snippet": "Standard outage response: 1) Acknowledge incident 2) Assess scope 3) Communicate status 4) Implement fix 5) Verify resolution 6) Write postmortem",
                "url": "https://sre.google/sre-book/managing-incidents/",
                "source": "Google SRE Book",
            },
        ],
        "security": [
            {
                "title": "OWASP Incident Response Guide",
                "snippet": "Security incidents: isolate affected systems, preserve forensic evidence, notify security team, assess data exposure, patch vulnerability, conduct post-incident review",
                "url": "https://owasp.org/www-community/Incident_Response",
                "source": "OWASP",
            },
        ],
        "bug": [
            {
                "title": "Debugging Production Issues",
                "snippet": "Production bugs: reproduce in staging, check recent deployments, review error logs, identify root cause, create hotfix branch, test thoroughly before deploy",
                "url": "https://martinfowler.com/articles/practical-test-pyramid.html",
                "source": "Martin Fowler",
            },
        ],
        "performance": [
            {
                "title": "Web Performance Optimization",
                "snippet": "Performance issues: profile with APM, identify bottlenecks, check N+1 queries, add caching layer, optimize database indexes, scale horizontally",
                "url": "https://web.dev/performance/",
                "source": "web.dev",
            },
        ],
    }
    return fallbacks.get(incident_type, fallbacks.get("bug", []))
