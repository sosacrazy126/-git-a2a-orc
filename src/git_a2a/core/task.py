"""Task management and lifecycle tracking."""

import uuid
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Union
from pydantic import BaseModel, Field


class TaskStatus(str, Enum):
    """Task lifecycle states."""
    SUBMITTED = "submitted"
    QUEUED = "queued"
    WORKING = "working"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class TaskResult(BaseModel):
    """Result of a task execution."""
    success: bool
    output: Any
    artifacts: Dict[str, Any] = Field(default_factory=dict)
    metrics: Dict[str, float] = Field(default_factory=dict)
    error_message: Optional[str] = None
    execution_time: Optional[float] = None
    agent_id: Optional[str] = None
    commit_sha: Optional[str] = None


class Task(BaseModel):
    """Represents a unit of work to be executed by agents."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str
    description: str
    status: TaskStatus = TaskStatus.SUBMITTED
    priority: int = 1
    dependencies: List[str] = Field(default_factory=list)
    assigned_agents: List[str] = Field(default_factory=list)
    required_capabilities: List[str] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)

    # Lifecycle tracking
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    # Results and artifacts
    result: Optional[TaskResult] = None
    artifacts: Dict[str, Any] = Field(default_factory=dict)

    # Git integration
    branch_name: Optional[str] = None
    commit_shas: List[str] = Field(default_factory=list)

    class Config:
        use_enum_values = True

    def to_dict(self) -> Dict[str, Any]:
        """Convert task to dictionary for serialization."""
        return self.dict()

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Task":
        """Create task from dictionary."""
        return cls(**data)

    def update_status(self, status: TaskStatus) -> None:
        """Update task status and timestamps."""
        self.status = status
        self.updated_at = datetime.utcnow()

        if status == TaskStatus.WORKING and not self.started_at:
            self.started_at = datetime.utcnow()
        elif status in [TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED]:
            self.completed_at = datetime.utcnow()

    def add_result(self, result: TaskResult) -> None:
        """Add execution result to task."""
        self.result = result
        self.update_status(
            TaskStatus.COMPLETED if result.success else TaskStatus.FAILED
        )

    def can_start(self) -> bool:
        """Check if task can start execution."""
        return (
            self.status == TaskStatus.SUBMITTED
            and len(self.assigned_agents) > 0
        )

    def is_complete(self) -> bool:
        """Check if task execution is complete."""
        return self.status in [TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED]

    def get_execution_time(self) -> Optional[float]:
        """Get total execution time in seconds."""
        if self.started_at and self.completed_at:
            return (self.completed_at - self.started_at).total_seconds()
        return None
