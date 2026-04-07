"""
AutoOps AI - LLM Client (Anthropic Claude)
Production-grade: tenacity retry with exponential backoff,
circuit-breaker awareness, rate-limit handling, JSON extraction robustness.
"""

import httpx
import json
import logging
import re
import asyncio
from typing import Optional, Dict, Any
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
    before_sleep_log,
)

from core.config import settings

logger = logging.getLogger(__name__)


# ── Retry-eligible exceptions ──────────────────────────────────────────────────

class LLMRetryableError(RuntimeError):
    """Raised for transient errors that should be retried."""
    pass


class LLMFatalError(RuntimeError):
    """Raised for permanent errors (bad key, invalid request) — no retry."""
    pass


# ── Client ────────────────────────────────────────────────────────────────────

class LLMClient:
    """
    Async Anthropic Claude Messages API client.
    - Per-request header construction (no stale state)
    - Tenacity retry with exponential backoff on transient errors
    - Robust JSON extraction from model responses
    """

    BASE_URL = "https://api.anthropic.com/v1/messages"

    def _headers(self) -> Dict[str, str]:
        return {
            "x-api-key": settings.ANTHROPIC_API_KEY,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }

    def _build_payload(
        self,
        prompt: str,
        system: Optional[str],
        max_tokens: int,
        temperature: float,
    ) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "model": settings.LLM_MODEL,
            "max_tokens": max_tokens,
            "messages": [{"role": "user", "content": prompt}],
        }
        if system:
            payload["system"] = system
        temperature = max(0.0, min(1.0, temperature))
        if temperature != 1.0:
            payload["temperature"] = temperature
        return payload

    async def _call_api(self, payload: Dict[str, Any]) -> str:
        """Single HTTP call — does NOT retry internally."""
        async with httpx.AsyncClient(timeout=settings.AGENT_TIMEOUT_SECONDS) as client:
            response = await client.post(
                self.BASE_URL,
                headers=self._headers(),
                json=payload,
            )

        # Classify response codes
        if response.status_code == 401:
            raise LLMFatalError("Invalid Anthropic API key (401). Check ANTHROPIC_API_KEY.")
        if response.status_code == 400:
            body = response.text[:500]
            raise LLMFatalError(f"Bad LLM request (400): {body}")
        if response.status_code in (429, 529):
            # Rate limit / overloaded — retryable
            retry_after = int(response.headers.get("retry-after", "5"))
            raise LLMRetryableError(
                f"Anthropic API returned {response.status_code}. "
                f"Retry after {retry_after}s."
            )
        if response.status_code >= 500:
            raise LLMRetryableError(f"Anthropic server error ({response.status_code})")

        response.raise_for_status()
        data = response.json()
        content = data.get("content", [])
        if not content:
            logger.warning("LLM returned empty content blocks")
            return ""
        return content[0].get("text", "")

    async def complete(
        self,
        prompt: str,
        system: Optional[str] = None,
        max_tokens: int = 1500,
        temperature: float = 0.3,
    ) -> str:
        """Complete with automatic retry on transient errors."""
        if not settings.ANTHROPIC_API_KEY:
            raise LLMFatalError(
                "ANTHROPIC_API_KEY not configured. Set it in .env."
            )

        payload = self._build_payload(prompt, system, max_tokens, temperature)

        # Tenacity decorator inline (avoids class-level decorator limitations)
        @retry(
            retry=retry_if_exception_type(LLMRetryableError),
            stop=stop_after_attempt(settings.LLM_MAX_RETRIES),
            wait=wait_exponential(
                multiplier=1,
                min=settings.LLM_RETRY_MIN_WAIT,
                max=settings.LLM_RETRY_MAX_WAIT,
            ),
            before_sleep=before_sleep_log(logger, logging.WARNING),
            reraise=True,
        )
        async def _with_retry():
            return await self._call_api(payload)

        try:
            return await _with_retry()
        except LLMFatalError:
            raise
        except LLMRetryableError as e:
            logger.error(f"LLM call failed after {settings.LLM_MAX_RETRIES} retries: {e}")
            raise RuntimeError(str(e)) from e
        except httpx.TimeoutException:
            raise RuntimeError(f"LLM request timed out after {settings.AGENT_TIMEOUT_SECONDS}s")
        except Exception as e:
            logger.error(f"Unexpected LLM error: {type(e).__name__}: {e}")
            raise

    async def complete_json(
        self,
        prompt: str,
        system: Optional[str] = None,
        max_tokens: int = 1500,
    ) -> Dict[str, Any]:
        """
        Get structured JSON from Claude.
        Returns {} on any failure (agents handle gracefully).
        Robust extraction: handles markdown fences, leading text, etc.
        """
        json_instruction = (
            "\nIMPORTANT: Respond ONLY with a valid JSON object. "
            "No markdown fences, no explanation, no text before or after the JSON object."
        )
        full_system = (system or "") + json_instruction

        try:
            text = await self.complete(prompt, system=full_system, max_tokens=max_tokens)
        except Exception as e:
            logger.warning(f"LLM call failed — using fallback: {e}")
            return {}

        if not text:
            return {}

        return self._extract_json(text)

    @staticmethod
    def _extract_json(text: str) -> Dict[str, Any]:
        """Extract JSON from raw LLM text with multiple fallback strategies."""
        text = text.strip()
        if not text:
            return {}

        def _parse(s: str) -> Dict[str, Any]:
            """Parse string; wrap lists in {items: [...]}."""
            parsed = json.loads(s)
            if isinstance(parsed, dict):
                return parsed
            if isinstance(parsed, list):
                return {"items": parsed}
            return {}

        # Strategy 1: direct parse
        try:
            return _parse(text)
        except (json.JSONDecodeError, Exception):
            pass

        # Strategy 2: strip markdown fences ```json ... ``` or ``` ... ```
        fence_match = re.search(r"```(?:json)?\s*\n?([\s\S]*?)\n?```", text)
        if fence_match:
            try:
                return _parse(fence_match.group(1).strip())
            except (json.JSONDecodeError, Exception):
                pass

        # Strategy 3: find outermost { ... }
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end > start:
            try:
                return _parse(text[start:end + 1])
            except (json.JSONDecodeError, Exception):
                pass

        # Strategy 4: find JSON array [ ... ]
        start = text.find("[")
        end = text.rfind("]")
        if start != -1 and end > start:
            try:
                return _parse(text[start:end + 1])
            except (json.JSONDecodeError, Exception):
                pass

        logger.error(f"JSON extraction failed. Raw text (first 400): {text[:400]}")
        return {}


# Singleton
llm_client = LLMClient()
