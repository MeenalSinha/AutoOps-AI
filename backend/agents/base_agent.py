"""
AutoOps AI - Base Agent Class
Fixed: retry off-by-one (was running max_retries+1 times), proper asyncio timeout,
       Pydantic v2 model_dump(), datetime.now(UTC).
"""

import logging
import time
import asyncio
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Dict, Any, Optional

from core.models import AgentRole, AgentStatus, AgentLog, WorkflowState

logger = logging.getLogger(__name__)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class BaseAgent(ABC):
    """Base class for all AutoOps AI agents."""

    role: AgentRole
    name: str
    description: str

    def __init__(self):
        self._status = AgentStatus.IDLE

    def log(
        self,
        state: WorkflowState,
        message: str,
        agent_status: AgentStatus = AgentStatus.RUNNING,
        data: Optional[Dict[str, Any]] = None,
        duration_ms: Optional[int] = None,
    ):
        """Append a structured log entry to the workflow state."""
        log_entry = AgentLog(
            agent=self.role,
            status=agent_status,
            message=message,
            timestamp=utcnow(),
            data=data,
            duration_ms=duration_ms,
        )
        state.agent_logs.append(log_entry)
        logger.info(f"[{self.name}] {message}")

    @abstractmethod
    async def run(self, state: WorkflowState) -> WorkflowState:
        """Execute the agent's task and return updated state."""
        pass

    async def safe_run(self, state: WorkflowState) -> WorkflowState:
        """
        Run with error handling, timeout, and retry logic.
        Fixed: attempt starts at 1, retries MAX_AGENT_RETRIES times on failure.
        """
        from core.config import settings
        max_retries = settings.MAX_AGENT_RETRIES
        timeout_s = settings.AGENT_TIMEOUT_SECONDS

        for attempt in range(1, max_retries + 2):  # attempts: 1..max_retries+1
            try:
                start = time.monotonic()
                self._status = AgentStatus.RUNNING

                # Wrap with timeout
                result = await asyncio.wait_for(
                    self.run(state),
                    timeout=float(timeout_s),
                )

                self._status = AgentStatus.COMPLETED
                duration = int((time.monotonic() - start) * 1000)
                logger.info(f"[{self.name}] Completed in {duration}ms (attempt {attempt})")
                return result

            except asyncio.TimeoutError:
                self._status = AgentStatus.FAILED
                msg = f"Agent timed out after {timeout_s}s (attempt {attempt}/{max_retries + 1})"
                logger.error(f"[{self.name}] {msg}")
                if attempt > max_retries:
                    self.log(state, msg, AgentStatus.FAILED)
                    state.error = msg
                    return state
                self.log(state, f"Timeout, retrying... ({attempt}/{max_retries + 1})", AgentStatus.WAITING)
                await asyncio.sleep(2 ** attempt)  # exponential backoff

            except Exception as e:
                self._status = AgentStatus.FAILED
                logger.error(f"[{self.name}] Error (attempt {attempt}): {type(e).__name__}: {e}")
                if attempt > max_retries:
                    msg = f"Agent failed after {max_retries + 1} attempts: {type(e).__name__}: {e}"
                    self.log(state, msg, AgentStatus.FAILED)
                    state.error = msg
                    return state
                self.log(
                    state,
                    f"Error: {e}. Retrying ({attempt}/{max_retries + 1})...",
                    AgentStatus.WAITING,
                )
                await asyncio.sleep(2 ** attempt)

        return state  # should not reach here

    def get_status(self) -> AgentStatus:
        return self._status
