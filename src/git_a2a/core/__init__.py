"""Core components for Git+A2A orchestration platform."""

from .task import Task, TaskStatus, TaskResult
from .agent import Agent, AgentCard, AgentCapabilities
from .orchestrator import Orchestrator

__all__ = [
    "Task",
    "TaskStatus",
    "TaskResult",
    "Agent",
    "AgentCard",
    "AgentCapabilities",
    "Orchestrator",
]
