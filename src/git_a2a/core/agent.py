"""Agent management and capabilities."""

import uuid
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Union
from pydantic import BaseModel, Field


class AgentType(str, Enum):
    """Types of agents supported."""
    CLI = "cli"
    API = "api"
    CONTAINER = "container"
    WEBHOOK = "webhook"


class AgentCapabilities(str, Enum):
    """Agent capability categories."""
    GENERATE = "generate"
    REVIEW = "review"
    TEST = "test"
    SECURITY = "security"
    ARCHITECTURE = "architecture"
    DEBUG = "debug"
    OPTIMIZE = "optimize"
    DOCUMENT = "document"


class AgentHealth(str, Enum):
    """Agent health status."""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"


class AgentCard(BaseModel):
    """Agent Card as defined by A2A protocol v0.2."""
    id: str
    name: str
    description: str
    version: str
    type: AgentType
    capabilities: List[AgentCapabilities]
    endpoints: Dict[str, str]
    metadata: Dict[str, Any] = Field(default_factory=dict)

    # Authentication and security
    public_key: Optional[str] = None
    jwt_audience: Optional[str] = None

    # Operational limits
    max_concurrent_tasks: int = 1
    timeout_seconds: int = 3600
    cost_per_task: float = 0.0

    # Health monitoring
    health_status: AgentHealth = AgentHealth.UNKNOWN
    last_health_check: Optional[datetime] = None
    consecutive_failures: int = 0

    class Config:
        use_enum_values = True

    def supports_capability(self, capability: AgentCapabilities) -> bool:
        """Check if agent supports a specific capability."""
        return capability in self.capabilities

    def is_available(self) -> bool:
        """Check if agent is available for task assignment."""
        return (
            self.health_status in [AgentHealth.HEALTHY, AgentHealth.DEGRADED]
            and self.consecutive_failures < 3
        )

    def update_health(self, success: bool) -> None:
        """Update agent health based on task execution result."""
        if success:
            self.health_status = AgentHealth.HEALTHY
            self.consecutive_failures = 0
        else:
            self.consecutive_failures += 1
            if self.consecutive_failures >= 3:
                self.health_status = AgentHealth.UNHEALTHY
            elif self.consecutive_failures >= 1:
                self.health_status = AgentHealth.DEGRADED

        self.last_health_check = datetime.utcnow()


class Agent(BaseModel):
    """Runtime representation of an agent."""

    card: AgentCard
    config: Dict[str, Any] = Field(default_factory=dict)

    # Runtime state
    active_tasks: List[str] = Field(default_factory=list)
    total_tasks_completed: int = 0
    total_tasks_failed: int = 0

    # Performance metrics
    average_execution_time: float = 0.0
    success_rate: float = 1.0

    class Config:
        use_enum_values = True

    def __init__(self, **data):
        super().__init__(**data)
        if not self.card.id:
            self.card.id = str(uuid.uuid4())

    @property
    def id(self) -> str:
        """Get agent ID."""
        return self.card.id

    @property
    def name(self) -> str:
        """Get agent name."""
        return self.card.name

    def can_handle_task(self, capabilities: List[str]) -> bool:
        """Check if agent can handle a task with given capabilities."""
        agent_caps = [cap.value for cap in self.card.capabilities]
        return all(cap in agent_caps for cap in capabilities)

    def has_capacity(self) -> bool:
        """Check if agent has capacity for new tasks."""
        return len(self.active_tasks) < self.card.max_concurrent_tasks

    def assign_task(self, task_id: str) -> bool:
        """Assign a task to this agent."""
        if not self.has_capacity():
            return False

        if task_id not in self.active_tasks:
            self.active_tasks.append(task_id)
        return True

    def complete_task(self, task_id: str, success: bool) -> None:
        """Mark task as completed."""
        if task_id in self.active_tasks:
            self.active_tasks.remove(task_id)

        self.total_tasks_completed += 1
        if not success:
            self.total_tasks_failed += 1

        # Update success rate
        total = self.total_tasks_completed
        if total > 0:
            self.success_rate = (total - self.total_tasks_failed) / total

    def to_agent_card(self) -> AgentCard:
        """Export as Agent Card for A2A registry."""
        return self.card
