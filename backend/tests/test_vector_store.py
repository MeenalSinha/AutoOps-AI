"""AutoOps AI - Vector Store Unit Tests"""

import pytest
import pytest_asyncio
from db.vector_store import init_vector_store, search_knowledge, add_incident_to_store, _tokenize, _cosine


@pytest.mark.asyncio
async def test_init_vector_store():
    await init_vector_store()
    from db.vector_store import _store
    assert _store["initialized"] is True
    assert len(_store["documents"]) >= 10
    assert len(_store["idf"]) > 0


@pytest.mark.asyncio
async def test_search_payment():
    await init_vector_store()
    results = await search_knowledge("payment failure stripe checkout error")
    assert len(results) > 0
    titles = [r["title"] for r in results]
    assert any("Payment" in t for t in titles)


@pytest.mark.asyncio
async def test_search_security():
    await init_vector_store()
    results = await search_knowledge("security breach unauthorized access vulnerability")
    assert len(results) > 0
    assert all("similarity_score" in r for r in results)


@pytest.mark.asyncio
async def test_search_returns_scores():
    await init_vector_store()
    results = await search_knowledge("database connection pool")
    for r in results:
        assert 0.0 <= r["similarity_score"] <= 1.0


@pytest.mark.asyncio
async def test_add_incident_to_store():
    await init_vector_store()
    from db.vector_store import _store
    initial_count = len(_store["documents"])
    await add_incident_to_store("TEST01", "Payment timeout", "Checkout failing", "Restarted service")
    assert len(_store["documents"]) == initial_count + 1


def test_tokenize():
    tokens = _tokenize("Payment service failure")
    assert "payment" in tokens
    assert "service" in tokens
    assert "failure" in tokens


def test_cosine_similarity():
    a = {"foo": 1.0, "bar": 0.5}
    b = {"foo": 1.0, "baz": 0.5}
    score = _cosine(a, b)
    assert 0.0 < score < 1.0


def test_cosine_zero_vectors():
    assert _cosine({}, {"foo": 1.0}) == 0.0
