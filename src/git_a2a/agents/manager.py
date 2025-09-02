"""Agent manager for coordinating agent lifecycle and task assignment."""

import asyncio
import logging
from typing import Dict, List, Optional, Set
from datetime import datetime, timedelta

from ..core.agent import Agent, AgentHealth
from ..core.task import Task, TaskStatus
from .registry import AgentRegistry
from .factory import AgentFactory

logger = logging.getLogger(__name__)


class AgentManager:
    """Manages agent lifecycle, health monitoring, and task assignment.

    Provides high-level operations for agent management including:
    - Health monitoring and automatic recovery
    - Load balancing across agents
    - Circuit breaker patterns
    - Performance tracking
    """

    def __init__(self, registry: AgentRegistry):
        self.registry = registry
        self.circuit_breakers: Dict[str, Dict] = {}

        # Health monitoring settings
        self.health_check_interval = 60  # seconds
        self.failure_threshold = 3
        self.recovery_timeout = 300  # seconds

        # Runtime state
        self._health_monitor_task: Optional[asyncio.Task] = None
        self._running = False

    async def start(self) -> None:
        """Start agent manager and health monitoring."""
        self._running = True
        self._health_monitor_task = asyncio.create_task(self._health_monitor_loop())
        logger.info("Agent manager started")

    async def stop(self) -> None:
        """Stop agent manager and cleanup."""
        self._running = False

        if self._health_monitor_task:
            self._health_monitor_task.cancel()
            try:
                await self._health_monitor_task
            except asyncio.CancelledError:
                pass

        logger.info("Agent manager stopped")

    async def _health_monitor_loop(self) -> None:
        """Continuous health monitoring loop."""
        while self._running:
            try:
                await self.registry.update_all_health_statuses()
                await self._check_circuit_breakers()
                await asyncio.sleep(self.health_check_interval)

            except Exception as e:
                logger.error(f"Health monitoring error: {e}")
                await asyncio.sleep(10)  # Back off on errors

    async def _check_circuit_breakers(self) -> None:
        """Check and update circuit breaker states."""
        now = datetime.utcnow()

        for agent_id, breaker in list(self.circuit_breakers.items()):
            agent = await self.registry.get_agent(agent_id)
            if not agent:
                # Agent no longer exists
                del self.circuit_breakers[agent_id]
                continue

            state = breaker["state"]
            last_failure = breaker.get("last_failure")

            if state == "open":
                # Check if recovery timeout has passed
                if (now - last_failure).total_seconds() > self.recovery_timeout:
                    breaker["state"] = "half-open"
                    logger.info(f"Circuit breaker half-open for agent {agent_id}")

            elif state == "half-open":
                # Test agent health
                if agent.card.health_status == AgentHealth.HEALTHY:
                    breaker["state"] = "closed"
                    breaker["failures"] = 0
                    logger.info(f"Circuit breaker closed for agent {agent_id}")
                else:
                    breaker["state"] = "open"
                    logger.warning(f"Circuit breaker remains open for agent {agent_id}")

    def record_agent_failure(self, agent_id: str) -> None:
        """Record agent failure for circuit breaker."""
        if agent_id not in self.circuit_breakers:
            self.circuit_breakers[agent_id] = {
                "state": "closed",
                "failures": 0,
                "last_failure": None
            }

        breaker = self.circuit_breakers[agent_id]
        breaker["failures"] += 1
        breaker["last_failure"] = datetime.utcnow()

        if breaker["failures"] >= self.failure_threshold:
            breaker["state"] = "open"
            logger.warning(f"Circuit breaker opened for agent {agent_id}")

    def is_agent_available(self, agent_id: str) -> bool:
        """Check if agent is available (not circuit broken)."""
        breaker = self.circuit_breakers.get(agent_id)
        if breaker and breaker["state"] == "open":
            return False

        agent = asyncio.run(self.registry.get_agent(agent_id))
        return agent and agent.is_available() if agent else False

    async def assign_task_to_agent(self, task: Task, agent: Agent) -> bool:
        """Assign task to agent with capacity and availability checks."""

        # Check circuit breaker
        if not self.is_agent_available(agent.id):
            logger.debug(f"Agent {agent.id} not available (circuit breaker)")
            return False

        # Check agent capacity
        if not agent.has_capacity():
            logger.debug(f"Agent {agent.id} at capacity")
            return False

        # Check capabilities
        if not agent.can_handle_task(task.required_capabilities):
            logger.debug(f"Agent {agent.id} missing required capabilities")
            return False

        # Assign task
        success = agent.assign_task(task.id)
        if success:
            logger.info(f"Assigned task {task.id} to agent {agent.id}")
        else:
            logger.warning(f"Failed to assign task {task.id} to agent {agent.id}")

        return success

    async def find_best_agent_for_task(
        self,
        task: Task,
        preferred_agents: Optional[List[str]] = None
    ) -> Optional[Agent]:
        """Find the best available agent for a task."""

        # Get candidate agents
        candidates = await self.registry.find_agents(
            capabilities=task.required_capabilities,
            agent_ids=preferred_agents,
            available_only=True
        )

        if not candidates:
            logger.warning(f"No available agents for task {task.id}")
            return None

        # Filter out circuit-broken agents
        available_candidates = [
            agent for agent in candidates
            if self.is_agent_available(agent.id)
        ]

        if not available_candidates:
            logger.warning(f"All candidate agents circuit-broken for task {task.id}")
            return None

        # Select best agent based on multiple factors
        best_agent = self._select_best_agent(available_candidates)

        logger.debug(f"Selected agent {best_agent.id} for task {task.id}")
        return best_agent

    def _select_best_agent(self, candidates: List[Agent]) -> Agent:
        """Select the best agent from candidates based on scoring."""

        if len(candidates) == 1:
            return candidates[0]

        # Score agents based on multiple criteria
        scored_agents = []
        for agent in candidates:
            score = self._calculate_agent_score(agent)
            scored_agents.append((agent, score))

        # Return highest scoring agent
        scored_agents.sort(key=lambda x: x[1], reverse=True)
        return scored_agents[0][0]

    def _calculate_agent_score(self, agent: Agent) -> float:
        """Calculate score for agent selection.

        Factors:
        - Success rate (40%)
        - Current load (30%)
        - Recent performance (20%)
        - Cost efficiency (10%)
        """

        # Success rate score (0-40 points)
        success_score = agent.success_rate * 40

        # Load score - prefer less loaded agents (0-30 points)
        load_factor = 1 - (len(agent.active_tasks) / agent.card.max_concurrent_tasks)
        load_score = load_factor * 30

        # Performance score based on execution time (0-20 points)
        # Lower average time = higher score
        if agent.average_execution_time > 0:
            # Normalize: faster agents get higher scores
            perf_score = min(20, 1000 / agent.average_execution_time)
        else:
            perf_score = 10  # Default for new agents

        # Cost score - prefer cheaper agents (0-10 points)
        if agent.card.cost_per_task > 0:
            cost_score = min(10, 1 / agent.card.cost_per_task)
        else:
            cost_score = 10  # Free agents get max score

        total_score = success_score + load_score + perf_score + cost_score

        logger.debug(f"Agent {agent.id} score: {total_score:.2f} "
                    f"(success: {success_score:.1f}, load: {load_score:.1f}, "
                    f"perf: {perf_score:.1f}, cost: {cost_score:.1f})")

        return total_score

    async def complete_agent_task(
        self,
        agent_id: str,
        task_id: str,
        success: bool,
        execution_time: Optional[float] = None
    ) -> None:
        """Mark task as completed for agent and update metrics."""

        agent = await self.registry.get_agent(agent_id)
        if not agent:
            logger.warning(f"Agent {agent_id} not found for task completion")
            return

        # Update agent task completion
        agent.complete_task(task_id, success)

        # Update performance metrics
        if execution_time is not None:
            # Rolling average calculation
            if agent.average_execution_time == 0:
                agent.average_execution_time = execution_time
            else:
                # Weight recent performance more heavily
                agent.average_execution_time = (
                    agent.average_execution_time * 0.8 + execution_time * 0.2
                )

        # Handle circuit breaker
        if success:
            # Reset circuit breaker on success
            if agent_id in self.circuit_breakers:
                self.circuit_breakers[agent_id]["failures"] = 0
        else:
            # Record failure
            self.record_agent_failure(agent_id)

        logger.info(f"Task {task_id} completed by agent {agent_id} "
                   f"(success: {success}, time: {execution_time:.2f}s)")

    def get_agent_stats(self) -> Dict[str, Dict]:
        """Get statistics for all managed agents."""
        stats = {}

        for agent in self.registry.get_registered_agents():
            breaker = self.circuit_breakers.get(agent.id, {"state": "closed", "failures": 0})

            stats[agent.id] = {
                "name": agent.name,
                "health": agent.card.health_status.value,
                "active_tasks": len(agent.active_tasks),
                "total_completed": agent.total_tasks_completed,
                "success_rate": agent.success_rate,
                "average_time": agent.average_execution_time,
                "circuit_breaker": breaker["state"],
                "consecutive_failures": agent.card.consecutive_failures
            }

        return stats
