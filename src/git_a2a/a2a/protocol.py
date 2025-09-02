"""A2A Protocol v0.2 implementation for agent communication."""

import json
import uuid
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Union
from pydantic import BaseModel, Field


class MessageType(str, Enum):
    """A2A message types."""
    TASK_REQUEST = "task_request"
    TASK_RESPONSE = "task_response"
    AGENT_DISCOVERY = "agent_discovery"
    AGENT_ANNOUNCE = "agent_announce"
    HEALTH_CHECK = "health_check"
    HEARTBEAT = "heartbeat"
    ERROR = "error"


class A2AMessage(BaseModel):
    """A2A protocol message structure."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    type: MessageType
    from_agent: str
    to_agent: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    ttl: int = 3600  # seconds

    # Message payload
    payload: Dict[str, Any] = Field(default_factory=dict)

    # Protocol metadata
    version: str = "0.2"
    correlation_id: Optional[str] = None

    class Config:
        use_enum_values = True

    def to_json(self) -> str:
        """Serialize message to JSON."""
        return self.json()

    @classmethod
    def from_json(cls, json_str: str) -> "A2AMessage":
        """Deserialize message from JSON."""
        return cls.parse_raw(json_str)

    def is_expired(self) -> bool:
        """Check if message has expired."""
        return (datetime.utcnow() - self.timestamp).total_seconds() > self.ttl


class TaskRequest(A2AMessage):
    """Task execution request message."""
    def __init__(self, **data):
        super().__init__(type=MessageType.TASK_REQUEST, **data)

    @property
    def task_id(self) -> str:
        return self.payload.get("task_id", "")

    @property
    def task_data(self) -> Dict[str, Any]:
        return self.payload.get("task_data", {})

    @property
    def capabilities_required(self) -> List[str]:
        return self.payload.get("capabilities", [])

    @property
    def timeout_seconds(self) -> int:
        return self.payload.get("timeout", 3600)


class TaskResponse(A2AMessage):
    """Task execution response message."""
    def __init__(self, **data):
        super().__init__(type=MessageType.TASK_RESPONSE, **data)

    @property
    def task_id(self) -> str:
        return self.payload.get("task_id", "")

    @property
    def success(self) -> bool:
        return self.payload.get("success", False)

    @property
    def result(self) -> Any:
        return self.payload.get("result")

    @property
    def error_message(self) -> Optional[str]:
        return self.payload.get("error_message")

    @property
    def execution_time(self) -> Optional[float]:
        return self.payload.get("execution_time")

    @property
    def artifacts(self) -> Dict[str, Any]:
        return self.payload.get("artifacts", {})


class AgentDiscovery(A2AMessage):
    """Agent discovery request message."""
    def __init__(self, **data):
        super().__init__(type=MessageType.AGENT_DISCOVERY, **data)

    @property
    def capabilities_filter(self) -> List[str]:
        return self.payload.get("capabilities", [])

    @property
    def agent_types_filter(self) -> List[str]:
        return self.payload.get("agent_types", [])


class AgentAnnounce(A2AMessage):
    """Agent announcement message."""
    def __init__(self, **data):
        super().__init__(type=MessageType.AGENT_ANNOUNCE, **data)

    @property
    def agent_card(self) -> Dict[str, Any]:
        return self.payload.get("agent_card", {})

    @property
    def capabilities(self) -> List[str]:
        return self.agent_card.get("capabilities", [])

    @property
    def endpoints(self) -> Dict[str, str]:
        return self.agent_card.get("endpoints", {})


class HealthCheck(A2AMessage):
    """Health check message."""
    def __init__(self, **data):
        super().__init__(type=MessageType.HEALTH_CHECK, **data)

    @property
    def status(self) -> str:
        return self.payload.get("status", "unknown")

    @property
    def details(self) -> Dict[str, Any]:
        return self.payload.get("details", {})


# Utility functions for message creation
def create_task_request(
    from_agent: str,
    task_id: str,
    task_data: Dict[str, Any],
    capabilities: List[str],
    timeout: int = 3600,
    correlation_id: Optional[str] = None
) -> TaskRequest:
    """Create a task request message."""
    return TaskRequest(
        from_agent=from_agent,
        correlation_id=correlation_id,
        payload={
            "task_id": task_id,
            "task_data": task_data,
            "capabilities": capabilities,
            "timeout": timeout
        }
    )


def create_task_response(
    from_agent: str,
    task_id: str,
    success: bool,
    result: Any = None,
    error_message: Optional[str] = None,
    execution_time: Optional[float] = None,
    artifacts: Optional[Dict[str, Any]] = None,
    correlation_id: Optional[str] = None
) -> TaskResponse:
    """Create a task response message."""
    return TaskResponse(
        from_agent=from_agent,
        correlation_id=correlation_id,
        payload={
            "task_id": task_id,
            "success": success,
            "result": result,
            "error_message": error_message,
            "execution_time": execution_time,
            "artifacts": artifacts or {}
        }
    )


def create_agent_discovery(
    from_agent: str,
    capabilities: Optional[List[str]] = None,
    agent_types: Optional[List[str]] = None
) -> AgentDiscovery:
    """Create an agent discovery message."""
    return AgentDiscovery(
        from_agent=from_agent,
        payload={
            "capabilities": capabilities or [],
            "agent_types": agent_types or []
        }
    )


def create_agent_announce(
    from_agent: str,
    agent_card: Dict[str, Any]
) -> AgentAnnounce:
    """Create an agent announcement message."""
    return AgentAnnounce(
        from_agent=from_agent,
        payload={
            "agent_card": agent_card
        }
    )
