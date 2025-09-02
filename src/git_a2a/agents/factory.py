"""Agent factory for creating different types of agents."""

import logging
from typing import Dict, Any, Optional, List

from ..core.agent import Agent, AgentCard, AgentType, AgentCapabilities
from ..config.settings import AgentConfig

logger = logging.getLogger(__name__)


class AgentFactory:
    """Factory for creating agents from configuration."""

    @staticmethod
    def create_agent_from_config(config: AgentConfig) -> Agent:
        """Create agent from configuration."""

        # Create agent card
        agent_card = AgentCard(
            id=config.id,
            name=config.name,
            description=config.description,
            version=config.version,
            type=config.type,
            capabilities=config.capabilities,
            endpoints=config.endpoints,
            max_concurrent_tasks=config.max_concurrent_tasks,
            timeout_seconds=config.timeout_seconds,
            cost_per_task=config.cost_per_task
        )

        # Create agent instance
        agent = Agent(card=agent_card, config=config.dict())

        logger.info(f"Created agent: {agent.id} ({agent.name})")
        return agent

    @staticmethod
    def create_cli_agent(
        id: str,
        name: str,
        command: str,
        capabilities: List[str],
        description: str = "",
        version: str = "1.0.0",
        working_dir: Optional[str] = None,
        env_vars: Optional[Dict[str, str]] = None,
        timeout: int = 3600,
        max_concurrent: int = 1
    ) -> Agent:
        """Create a CLI-based agent."""

        # Convert string capabilities to enum
        agent_capabilities = []
        for cap in capabilities:
            try:
                agent_capabilities.append(AgentCapabilities(cap))
            except ValueError:
                logger.warning(f"Unknown capability: {cap}")

        agent_card = AgentCard(
            id=id,
            name=name,
            description=description or f"CLI agent: {name}",
            version=version,
            type=AgentType.CLI,
            capabilities=agent_capabilities,
            endpoints={
                "execute": f"cli://{command}",
                "health": f"cli://{command} --health"
            },
            max_concurrent_tasks=max_concurrent,
            timeout_seconds=timeout
        )

        config = {
            "command": command,
            "working_dir": working_dir,
            "env_vars": env_vars or {},
            "cli_flags": ["--ci", "--silent"]  # Common CI flags
        }

        agent = Agent(card=agent_card, config=config)
        logger.info(f"Created CLI agent: {id}")
        return agent

    @staticmethod
    def create_api_agent(
        id: str,
        name: str,
        api_endpoint: str,
        capabilities: List[str],
        description: str = "",
        version: str = "1.0.0",
        auth_token: Optional[str] = None,
        timeout: int = 3600,
        max_concurrent: int = 1,
        cost_per_task: float = 0.0
    ) -> Agent:
        """Create an API-based agent."""

        # Convert string capabilities to enum
        agent_capabilities = []
        for cap in capabilities:
            try:
                agent_capabilities.append(AgentCapabilities(cap))
            except ValueError:
                logger.warning(f"Unknown capability: {cap}")

        agent_card = AgentCard(
            id=id,
            name=name,
            description=description or f"API agent: {name}",
            version=version,
            type=AgentType.API,
            capabilities=agent_capabilities,
            endpoints={
                "execute": api_endpoint,
                "health": f"{api_endpoint}/health"
            },
            max_concurrent_tasks=max_concurrent,
            timeout_seconds=timeout,
            cost_per_task=cost_per_task
        )

        config = {
            "api_endpoint": api_endpoint,
            "auth_token": auth_token,
            "headers": {
                "Authorization": f"Bearer {auth_token}" if auth_token else "",
                "Content-Type": "application/json"
            }
        }

        agent = Agent(card=agent_card, config=config)
        logger.info(f"Created API agent: {id}")
        return agent

    @staticmethod
    def create_container_agent(
        id: str,
        name: str,
        image: str,
        capabilities: List[str],
        description: str = "",
        version: str = "1.0.0",
        ports: Optional[Dict[str, int]] = None,
        volumes: Optional[Dict[str, str]] = None,
        timeout: int = 3600,
        max_concurrent: int = 1
    ) -> Agent:
        """Create a container-based agent."""

        # Convert string capabilities to enum
        agent_capabilities = []
        for cap in capabilities:
            try:
                agent_capabilities.append(AgentCapabilities(cap))
            except ValueError:
                logger.warning(f"Unknown capability: {cap}")

        agent_card = AgentCard(
            id=id,
            name=name,
            description=description or f"Container agent: {name}",
            version=version,
            type=AgentType.CONTAINER,
            capabilities=agent_capabilities,
            endpoints={
                "execute": f"docker://{image}",
                "health": f"docker://{image}/health"
            },
            max_concurrent_tasks=max_concurrent,
            timeout_seconds=timeout
        )

        config = {
            "image": image,
            "ports": ports or {},
            "volumes": volumes or {},
            "container_name": f"git-a2a-{id}",
            "auto_remove": True
        }

        agent = Agent(card=agent_card, config=config)
        logger.info(f"Created container agent: {id}")
        return agent

    @staticmethod
    def create_qodo_agent(
        working_dir: Optional[str] = None,
        timeout: int = 1800
    ) -> Agent:
        """Create Qodo CLI agent with standard configuration."""
        return AgentFactory.create_cli_agent(
            id="qodo-cli",
            name="Qodo CLI",
            command="qodo",
            capabilities=["test", "review"],
            description="Qodo CLI for testing and code review",
            working_dir=working_dir,
            timeout=timeout
        )

    @staticmethod
    def create_claude_code_agent(
        api_key: str,
        timeout: int = 1800
    ) -> Agent:
        """Create Claude Code API agent."""
        return AgentFactory.create_api_agent(
            id="claude-code",
            name="Claude Code",
            api_endpoint="https://api.anthropic.com/v1/messages",
            capabilities=["generate", "architecture"],
            description="Claude Code for code generation and architecture",
            auth_token=api_key,
            timeout=timeout,
            cost_per_task=0.01  # Approximate cost per task
        )

    @staticmethod
    def create_augie_agent(
        working_dir: Optional[str] = None,
        timeout: int = 1800
    ) -> Agent:
        """Create Auggie security review agent."""
        return AgentFactory.create_cli_agent(
            id="auggie-cli",
            name="Auggie",
            command="auggie",
            capabilities=["security", "review"],
            description="Auggie for security analysis and review",
            working_dir=working_dir,
            timeout=timeout
        )

    @staticmethod
    def create_gemini_agent(
        api_key: str,
        timeout: int = 1800
    ) -> Agent:
        """Create Gemini architecture planning agent."""
        return AgentFactory.create_api_agent(
            id="gemini-cli",
            name="Gemini CLI",
            api_endpoint="https://generativelanguage.googleapis.com/v1beta/models/gemini-pro:generateContent",
            capabilities=["architecture", "generate"],
            description="Gemini for architecture planning and code generation",
            auth_token=api_key,
            timeout=timeout,
            cost_per_task=0.005  # Approximate cost per task
        )
