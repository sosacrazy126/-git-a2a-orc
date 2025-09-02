"""Agent registry for managing agent discovery and lifecycle."""

import json
import logging
import os
from pathlib import Path
from typing import Dict, List, Optional, Set

from ..core.agent import Agent, AgentCard, AgentCapabilities, AgentHealth
from ..config.settings import AgentSettings, A2ASettings
from ..a2a.client import A2AClient

logger = logging.getLogger(__name__)


class AgentRegistry:
    """Registry for managing agent discovery, registration, and health.

    Implements the agent requirements from the PRD:
    - Agent Card registration
    - Capability-based discovery
    - Health monitoring
    - Registry integration
    """

    def __init__(self, settings: AgentSettings, a2a_client: Optional[A2AClient] = None):
        self.settings = settings
        self.a2a_client = a2a_client

        # Agent storage
        self.agents: Dict[str, Agent] = {}
        self.agent_cards_dir = Path("agents")  # Local agent cards directory

        # Health monitoring
        self.health_checks_enabled = True

    async def discover_agents(self) -> None:
        """Discover agents from multiple sources."""
        logger.info("Starting agent discovery...")

        # Discover from local agent cards
        await self._discover_local_agents()

        # Discover from A2A registry if available
        if self.a2a_client:
            await self._discover_a2a_agents()

        logger.info(f"Agent discovery complete. Found {len(self.agents)} agents")

    async def _discover_local_agents(self) -> None:
        """Discover agents from local agent cards directory."""
        if not self.agent_cards_dir.exists():
            logger.debug("No local agents directory found")
            return

        for card_file in self.agent_cards_dir.glob("*.json"):
            try:
                with open(card_file, 'r') as f:
                    card_data = json.load(f)

                # Create agent card
                agent_card = AgentCard(**card_data)

                # Create agent instance
                agent = Agent(card=agent_card)

                # Register agent
                self.agents[agent.id] = agent

                logger.debug(f"Loaded local agent: {agent.id} ({agent.name})")

            except Exception as e:
                logger.error(f"Failed to load agent card {card_file}: {e}")

    async def _discover_a2a_agents(self) -> None:
        """Discover agents from A2A registry."""
        try:
            # Get all agents from registry
            agents_data = await self.a2a_client.discover_agents()

            for agent_data in agents_data:
                try:
                    # Create agent card from registry data
                    agent_card = AgentCard(**agent_data)

                    # Skip if we already have this agent locally
                    if agent_card.id in self.agents:
                        continue

                    # Create agent instance
                    agent = Agent(card=agent_card)

                    # Register agent
                    self.agents[agent.id] = agent

                    logger.debug(f"Discovered A2A agent: {agent.id} ({agent.name})")

                except Exception as e:
                    logger.error(f"Failed to process A2A agent data: {e}")

        except Exception as e:
            logger.error(f"A2A agent discovery failed: {e}")

    async def find_agents(
        self,
        capabilities: List[str],
        agent_ids: Optional[List[str]] = None,
        available_only: bool = True
    ) -> List[Agent]:
        """Find agents matching specified criteria."""

        candidates = list(self.agents.values())

        # Filter by agent IDs if specified
        if agent_ids:
            candidates = [a for a in candidates if a.id in agent_ids]

        # Filter by capabilities
        if capabilities:
            candidates = [
                a for a in candidates
                if a.can_handle_task(capabilities)
            ]

        # Filter by availability
        if available_only:
            candidates = [
                a for a in candidates
                if a.is_available() and a.has_capacity()
            ]

        # Sort by success rate (highest first)
        candidates.sort(key=lambda a: a.success_rate, reverse=True)

        logger.debug(f"Found {len(candidates)} matching agents")
        return candidates

    async def get_agent(self, agent_id: str) -> Optional[Agent]:
        """Get agent by ID."""
        return self.agents.get(agent_id)

    async def register_agent(self, agent: Agent) -> bool:
        """Register new agent with the registry."""
        try:
            # Add to local registry
            self.agents[agent.id] = agent

            # Register with A2A if available
            if self.a2a_client:
                success = await self.a2a_client.register_agent_card(
                    agent.card.dict()
                )
                if not success:
                    logger.warning(f"Failed to register agent {agent.id} with A2A registry")

            # Save agent card locally
            await self._save_agent_card(agent.card)

            logger.info(f"Agent registered: {agent.id}")
            return True

        except Exception as e:
            logger.error(f"Agent registration failed: {e}")
            return False

    async def unregister_agent(self, agent_id: str) -> bool:
        """Unregister agent from the registry."""
        try:
            agent = self.agents.get(agent_id)
            if not agent:
                return False

            # Unregister from A2A if available
            if self.a2a_client:
                await self.a2a_client.unregister_agent(agent_id)

            # Remove from local registry
            del self.agents[agent_id]

            # Remove local agent card
            await self._remove_agent_card(agent_id)

            logger.info(f"Agent unregistered: {agent_id}")
            return True

        except Exception as e:
            logger.error(f"Agent unregistration failed: {e}")
            return False

    async def update_agent_health(self, agent_id: str) -> None:
        """Update health status for specific agent."""
        agent = self.agents.get(agent_id)
        if not agent:
            return

        try:
            if self.a2a_client:
                health_data = await self.a2a_client.health_check_agent(agent_id)

                # Update agent health based on response
                status = health_data.get("status", "unknown")
                if status == "healthy":
                    agent.card.health_status = AgentHealth.HEALTHY
                elif status == "degraded":
                    agent.card.health_status = AgentHealth.DEGRADED
                else:
                    agent.card.health_status = AgentHealth.UNHEALTHY

                agent.card.last_health_check = agent.card.last_health_check

        except Exception as e:
            logger.error(f"Health check failed for agent {agent_id}: {e}")
            agent.card.health_status = AgentHealth.UNHEALTHY
            agent.card.consecutive_failures += 1

    async def update_all_health_statuses(self) -> None:
        """Update health status for all agents."""
        if not self.health_checks_enabled:
            return

        for agent_id in list(self.agents.keys()):
            await self.update_agent_health(agent_id)

    async def _save_agent_card(self, agent_card: AgentCard) -> None:
        """Save agent card to local directory."""
        try:
            # Ensure directory exists
            self.agent_cards_dir.mkdir(exist_ok=True)

            # Save card as JSON
            card_file = self.agent_cards_dir / f"{agent_card.id}.json"
            with open(card_file, 'w') as f:
                json.dump(agent_card.dict(), f, indent=2)

        except Exception as e:
            logger.error(f"Failed to save agent card {agent_card.id}: {e}")

    async def _remove_agent_card(self, agent_id: str) -> None:
        """Remove agent card from local directory."""
        try:
            card_file = self.agent_cards_dir / f"{agent_id}.json"
            if card_file.exists():
                card_file.unlink()

        except Exception as e:
            logger.error(f"Failed to remove agent card {agent_id}: {e}")

    def get_registered_agents(self) -> List[Agent]:
        """Get all registered agents."""
        return list(self.agents.values())

    def get_agent_summary(self) -> Dict[str, any]:
        """Get summary of registered agents."""
        total_agents = len(self.agents)
        healthy_agents = sum(
            1 for a in self.agents.values()
            if a.card.health_status == AgentHealth.HEALTHY
        )
        active_tasks = sum(
            len(a.active_tasks) for a in self.agents.values()
        )

        # Count by capability
        capability_counts = {}
        for agent in self.agents.values():
            for cap in agent.card.capabilities:
                capability_counts[cap.value] = capability_counts.get(cap.value, 0) + 1

        return {
            "total_agents": total_agents,
            "healthy_agents": healthy_agents,
            "active_tasks": active_tasks,
            "capability_distribution": capability_counts
        }
