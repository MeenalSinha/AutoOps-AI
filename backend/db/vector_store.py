"""
AutoOps AI - Vector Store
Real semantic search using scikit-learn TfidfVectorizer + cosine similarity.
- sklearn TF-IDF: industry-standard implementation with sublinear TF, IDF smoothing
- Supports N-gram range (1,2) for phrase matching
- Dynamic document addition with incremental index rebuild
- Interface is FAISS/Pinecone swap-in compatible
"""

import logging
import numpy as np
from typing import List, Dict, Any, Optional
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

logger = logging.getLogger(__name__)

# ── Store ──────────────────────────────────────────────────────────────────────
_store: Dict[str, Any] = {
    "documents": [],
    "matrix": None,       # scipy sparse TF-IDF matrix
    "vectorizer": None,   # fitted TfidfVectorizer
    "initialized": False,
}

KNOWLEDGE_DOCS = [
    {
        "id": "kb_001", "title": "Payment Service Runbook",
        "content": (
            "Payment failures checkout: check Stripe API status, verify webhook endpoints, "
            "review CloudWatch transaction logs. Fix: restart payment-service pod, "
            "clear Redis cache. HTTP 503 PAYMENT_DECLINED means rate limits or card issuer decline. "
            "Check Stripe dashboard error rates. Revenue impact must be escalated immediately."
        ),
        "category": "runbook", "tags": ["payment", "stripe", "outage", "checkout", "billing", "503"],
    },
    {
        "id": "kb_002", "title": "Database Outage Response",
        "content": (
            "Database outage RDS postgres: check health dashboard, enable read replica failover, "
            "notify DBA team via PagerDuty. Recovery 15-30 minutes. "
            "Connection pool exhausted: increase max_connections, scale pgbouncer connection pooler. "
            "Run SHOW PROCESSLIST to find blocking queries. Check slow query log."
        ),
        "category": "runbook", "tags": ["database", "rds", "outage", "postgres", "connection", "pool", "sql"],
    },
    {
        "id": "kb_003", "title": "Security Incident Policy",
        "content": (
            "Security breach vulnerability: escalate to CISO within 1 hour. "
            "Preserve logs do not delete. Isolate affected systems immediately. "
            "No vulnerability details shared externally before patch released. "
            "Notify Legal if user PII affected. Incident commander takes ownership. "
            "Create private incident channel. Do not use public channels."
        ),
        "category": "policy", "tags": ["security", "ciso", "vulnerability", "breach", "escalation", "pii"],
    },
    {
        "id": "kb_004", "title": "GDPR Data Privacy Policy",
        "content": (
            "GDPR PII data breach: notify DPO within 24 hours internally. "
            "GDPR Article 33 supervisory authority notification within 72 hours. "
            "Anonymize logs before external sharing. "
            "PCI card data breach: QSA notification required. "
            "Do not include personal data in GitHub issues or Jira tickets. "
            "User data must be handled per data processing agreement."
        ),
        "category": "compliance", "tags": ["gdpr", "pii", "privacy", "legal", "compliance", "pci", "data"],
    },
    {
        "id": "kb_005", "title": "API Rate Limiting Guide",
        "content": (
            "HTTP 429 rate limit error: implement exponential backoff 1s 2s 4s 8s. "
            "Check per-client quota settings in API gateway. "
            "Fix: increase Redis TTL for rate-limiter keys. Scale API gateway horizontally. "
            "Circuit breaker pattern prevents cascade failure. "
            "Use token bucket or leaky bucket algorithm. Monitor RPS metrics."
        ),
        "category": "guide", "tags": ["api", "rate-limit", "429", "performance", "backoff", "redis", "throttle"],
    },
    {
        "id": "kb_006", "title": "Critical P0 Outage Escalation",
        "content": (
            "P0 critical complete service outage: page on-call engineer within 5 minutes via PagerDuty. "
            "Create #incident-YYYYMMDD Slack channel immediately. "
            "Post status page update within 10 minutes. "
            "Send 15-minute stakeholder update cadence. "
            "Bridge call required if outage exceeds 30 minutes. "
            "VP Engineering notification mandatory for P0 and P1 incidents."
        ),
        "category": "policy", "tags": ["outage", "p0", "critical", "escalation", "sla", "on-call", "pagerduty"],
    },
    {
        "id": "kb_007", "title": "Authentication Session Issues",
        "content": (
            "Auth authentication failure 401 403: check JWT secret rotation schedule, "
            "verify OAuth provider status page, review Redis session store health. "
            "Fix: rotate API keys, clear session cache, verify JWKS endpoint accessibility. "
            "Check token expiry TTL settings. Validate OAuth callback URLs. "
            "Review nginx auth_request configuration. Check cookie domain settings."
        ),
        "category": "runbook", "tags": ["auth", "jwt", "oauth", "session", "token", "login", "403", "401"],
    },
    {
        "id": "kb_008", "title": "Memory Leak OOM Response",
        "content": (
            "OOM out-of-memory high memory usage: capture heap dump immediately with jmap or memory_profiler. "
            "Identify object retention sources, check for unclosed connections or unbounded caches. "
            "Short-term fix: restart affected pod to recover service. "
            "Long-term: implement object pooling, tune garbage collection settings. "
            "Profile with async-profiler or py-spy. Check for N+1 query patterns causing data accumulation."
        ),
        "category": "guide", "tags": ["memory", "oom", "leak", "heap", "performance", "gc", "profiling"],
    },
    {
        "id": "kb_009", "title": "Kubernetes Deployment Issues",
        "content": (
            "Kubernetes pod CrashLoopBackOff: check previous container logs with kubectl logs -p. "
            "ImagePullBackOff: verify registry credentials and image tag exists. "
            "Rollback deployment: kubectl rollout undo deployment name. "
            "Check CPU memory resource requests vs limits. "
            "Pending pod: check node capacity and affinity rules. "
            "OOMKilled: increase memory limits or fix memory leak."
        ),
        "category": "runbook", "tags": ["kubernetes", "k8s", "docker", "deploy", "rollback", "pod", "container", "crashloop"],
    },
    {
        "id": "kb_010", "title": "Performance Degradation Response",
        "content": (
            "Slow response high latency performance: check APM traces in Datadog or Jaeger. "
            "Identify bottleneck service in distributed trace. "
            "Database slow queries: run EXPLAIN ANALYZE and add missing indexes. "
            "CPU spike: profile with py-spy or async-profiler, check for tight loops. "
            "Check for N+1 query patterns. Review connection pool utilization. "
            "Enable query cache or Redis caching for expensive operations."
        ),
        "category": "guide", "tags": ["performance", "slow", "latency", "cpu", "database", "apm", "trace", "n+1"],
    },
]


def _doc_to_text(doc: Dict[str, Any]) -> str:
    """Convert a document to a single string for vectorization."""
    title = doc.get("title", "")
    content = doc.get("content", "")
    tags = " ".join(doc.get("tags", []))
    # Repeat title and tags to boost their weight
    return f"{title} {title} {content} {tags} {tags}"


def _rebuild_index() -> None:
    """
    Fit TfidfVectorizer on all documents and build the TF-IDF matrix.
    Uses sklearn's battle-tested implementation:
    - sublinear_tf=True: log(1+tf) smoothing prevents high-freq term dominance
    - ngram_range=(1,2): unigrams + bigrams for phrase matching
    - min_df=1: include all terms (small corpus)
    - analyzer='word': word-level tokenization
    """
    docs = _store["documents"]
    if not docs:
        return

    corpus = [_doc_to_text(d) for d in docs]

    vectorizer = TfidfVectorizer(
        sublinear_tf=True,
        ngram_range=(1, 2),
        min_df=1,
        analyzer="word",
        token_pattern=r"[a-z0-9][a-z0-9\-_+]{1,}",  # include hyphenated terms
        strip_accents="unicode",
        lowercase=True,
    )
    matrix = vectorizer.fit_transform(corpus)
    _store["vectorizer"] = vectorizer
    _store["matrix"] = matrix


async def init_vector_store() -> None:
    """Initialize the vector store with the built-in knowledge base."""
    _store["documents"] = list(KNOWLEDGE_DOCS)
    _rebuild_index()
    _store["initialized"] = True
    vocab_size = len(_store["vectorizer"].vocabulary_) if _store["vectorizer"] else 0
    logger.info(
        f"Vector store initialized: {len(KNOWLEDGE_DOCS)} documents, "
        f"{vocab_size} vocabulary terms (sklearn TF-IDF)"
    )


async def search_knowledge(query: str, top_k: int = 4) -> List[Dict[str, Any]]:
    """
    Search knowledge base using sklearn TF-IDF + cosine similarity.
    Returns up to top_k documents sorted by relevance score descending.
    """
    if not _store["initialized"]:
        await init_vector_store()

    vectorizer: TfidfVectorizer = _store["vectorizer"]
    matrix = _store["matrix"]

    if vectorizer is None or matrix is None:
        logger.warning("Vector store not ready — returning empty results")
        return []

    # Transform query using fitted vectorizer
    try:
        query_vec = vectorizer.transform([query])
    except Exception as e:
        logger.error(f"Query vectorization failed: {e}")
        return []

    # Compute cosine similarities
    scores = cosine_similarity(query_vec, matrix).flatten()

    # Get top_k indices sorted by score
    top_indices = np.argsort(scores)[::-1][:top_k]

    results = []
    for idx in top_indices:
        score = float(scores[idx])
        if score > 0.01:  # minimum relevance threshold
            doc = _store["documents"][idx]
            results.append({**doc, "similarity_score": round(score, 4)})

    return results


async def add_incident_to_store(
    incident_id: str,
    title: str,
    description: str,
    resolution: str,
) -> None:
    """
    Add a resolved incident to the vector store for future retrieval.
    Rebuilds the TF-IDF index after insertion.
    """
    doc = {
        "id": f"incident_{incident_id}",
        "title": f"[Past Incident] {title}",
        "content": (
            f"{description[:600]}. "
            f"Resolution: {resolution[:600]}"
        ),
        "category": "past_incident",
        "tags": ["incident", "resolution", "postmortem"],
    }
    _store["documents"].append(doc)
    _rebuild_index()  # Rebuild with new document included
    logger.info(
        f"Incident {incident_id} added to vector store "
        f"(total: {len(_store['documents'])} documents)"
    )
