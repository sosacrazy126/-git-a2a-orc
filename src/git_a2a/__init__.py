"""Git+A2A Multi-Agent CLI Orchestration Platform.

A distributed orchestration platform that enables CLI-based AI agents
to collaborate using Git as the state store and A2A as the communication protocol.
"""

__version__ = "0.1.0"
__author__ = "Git+A2A Team"
__description__ = "Distributed orchestration platform for AI agents using Git and A2A protocol"

from .core.orchestrator import Orchestrator
from .core.task import Task, TaskStatus
from .core.agent import Agent, AgentCard

__all__ = [
    "Orchestrator",
    "Task",
    "TaskStatus",
    "Agent",
    "AgentCard",
]
