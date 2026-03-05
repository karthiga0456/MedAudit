"""
Base agent infrastructure shared by all pipeline agents.
"""
from __future__ import annotations

import time
import uuid
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

logger = logging.getLogger(__name__)


class AgentStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"


@dataclass
class AgentMessage:
    """Immutable envelope passed between agents."""
    agent_name: str
    status: AgentStatus
    payload: dict[str, Any]
    reasoning_steps: list[str] = field(default_factory=list)
    latency_ms: float = 0.0
    message_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> dict:
        return {
            "agent_name": self.agent_name,
            "status": self.status.value,
            "payload": self.payload,
            "reasoning_steps": self.reasoning_steps,
            "latency_ms": round(self.latency_ms, 2),
            "message_id": self.message_id,
            "timestamp": self.timestamp,
        }


@dataclass
class AgentContext:
    """
    Shared mutable context that flows through the entire pipeline.
    Each agent reads from and writes to this object.
    """
    bill_id: str
    user_id: str
    raw_text: str = ""
    bill_data: dict[str, Any] = field(default_factory=dict)
    risk_data: dict[str, Any] = field(default_factory=dict)
    insurance_data: dict[str, Any] = field(default_factory=dict)
    decision_data: dict[str, Any] = field(default_factory=dict)
    messages: list[AgentMessage] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def add_message(self, msg: AgentMessage) -> None:
        self.messages.append(msg)
        logger.info(
            "[%s] status=%s latency=%.1fms",
            msg.agent_name, msg.status.value, msg.latency_ms,
        )


class BaseAgent(ABC):
    """Abstract base for all pipeline agents."""

    name: str = "BaseAgent"

    def run(self, ctx: AgentContext) -> AgentMessage:
        t0 = time.perf_counter()
        try:
            payload = self._execute(ctx)
            status = AgentStatus.SUCCESS
        except Exception as exc:
            logger.exception("[%s] execution failed: %s", self.name, exc)
            payload = {"error": str(exc)}
            status = AgentStatus.FAILED

        latency = (time.perf_counter() - t0) * 1000
        msg = AgentMessage(
            agent_name=self.name,
            status=status,
            payload=payload,
            reasoning_steps=payload.pop("_reasoning_steps", []),
            latency_ms=latency,
        )
        ctx.add_message(msg)
        return msg

    @abstractmethod
    def _execute(self, ctx: AgentContext) -> dict[str, Any]:
        """Implement agent logic; return payload dict."""
