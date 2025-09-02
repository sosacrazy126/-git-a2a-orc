"""Unit tests for agent management."""

import pytest

from git_a2a.core.agent import Agent, AgentCard, AgentType, AgentCapabilities, AgentHealth
from git_a2a.agents.factory import AgentFactory


class TestAgentCard:
    """Test AgentCard model."""

    def test_agent_card_creation(self):
        """Test basic agent card creation."""
        card = AgentCard(
            id="test-agent",
            name="Test Agent",
            description="A test agent",
            version="1.0.0",
            type=AgentType.CLI,
            capabilities=[AgentCapabilities.GENERATE, AgentCapabilities.TEST],
            endpoints={
                "execute": "cli://test-command",
                "health": "cli://test-command --health"
            }
        )

        assert card.id == "test-agent"
        assert card.name == "Test Agent"
        assert card.type == AgentType.CLI
        assert AgentCapabilities.GENERATE in card.capabilities
        assert card.is_available()  # Should be available initially

    def test_agent_card_health_update(self):
        """Test agent health status updates."""
        card = AgentCard(
            id="test-agent",
            name="Test Agent",
            type=AgentType.CLI,
            capabilities=[AgentCapabilities.GENERATE]
        )

        # Initially healthy
        assert card.health_status == AgentHealth.UNKNOWN
        assert card.consecutive_failures == 0

        # Record success
        card.update_health(True)
        assert card.health_status == AgentHealth.HEALTHY
        assert card.consecutive_failures == 0

        # Record failure
        card.update_health(False)
        assert card.health_status == AgentHealth.DEGRADED
        assert card.consecutive_failures == 1

        # Multiple failures
        for _ in range(2):
            card.update_health(False)
        assert card.health_status == AgentHealth.UNHEALTHY
        assert card.consecutive_failures == 3


class TestAgent:
    """Test Agent model."""

    def test_agent_creation(self):
        """Test agent creation with card."""
        card = AgentCard(
            id="test-agent",
            name="Test Agent",
            type=AgentType.CLI,
            capabilities=[AgentCapabilities.GENERATE]
        )

        agent = Agent(card=card)

        assert agent.id == "test-agent"
        assert agent.name == "Test Agent"
        assert len(agent.active_tasks) == 0
        assert agent.success_rate == 1.0  # Initial success rate

    def test_agent_capability_checking(self):
        """Test agent capability checking."""
        card = AgentCard(
            id="test-agent",
            name="Test Agent",
            type=AgentType.CLI,
            capabilities=[AgentCapabilities.GENERATE, AgentCapabilities.TEST]
        )

        agent = Agent(card=card)

        # Should support required capabilities
        assert agent.can_handle_task(["generate"])
        assert agent.can_handle_task(["generate", "test"])
        assert not agent.can_handle_task(["review"])  # Not supported

    def test_agent_capacity_management(self):
        """Test agent capacity management."""
        card = AgentCard(
            id="test-agent",
            name="Test Agent",
            type=AgentType.CLI,
            capabilities=[AgentCapabilities.GENERATE],
            max_concurrent_tasks=2
        )

        agent = Agent(card=card)

        # Initially has capacity
        assert agent.has_capacity()

        # Assign tasks
        assert agent.assign_task("task1")
        assert agent.assign_task("task2")
        assert len(agent.active_tasks) == 2

        # At capacity
        assert not agent.has_capacity()
        assert not agent.assign_task("task3")

        # Complete tasks
        agent.complete_task("task1", True)
        assert len(agent.active_tasks) == 1
        assert agent.has_capacity()

    def test_agent_performance_tracking(self):
        """Test agent performance tracking."""
        card = AgentCard(
            id="test-agent",
            name="Test Agent",
            type=AgentType.CLI,
            capabilities=[AgentCapabilities.GENERATE]
        )

        agent = Agent(card=card)

        # Initial state
        assert agent.total_tasks_completed == 0
        assert agent.success_rate == 1.0

        # Complete tasks
        agent.complete_task("task1", True)
        assert agent.total_tasks_completed == 1
        assert agent.success_rate == 1.0

        agent.complete_task("task2", False)
        assert agent.total_tasks_completed == 2
        assert agent.success_rate == 0.5

        agent.complete_task("task3", True)
        assert agent.total_tasks_completed == 3
        assert agent.success_rate == 2/3


class TestAgentFactory:
    """Test AgentFactory for creating different agent types."""

    def test_create_cli_agent(self):
        """Test CLI agent creation."""
        agent = AgentFactory.create_cli_agent(
            id="cli-agent",
            name="CLI Agent",
            command="test-command",
            capabilities=["generate", "test"],
            description="Test CLI agent"
        )

        assert agent.id == "cli-agent"
        assert agent.card.type == AgentType.CLI
        assert agent.card.endpoints["execute"] == "cli://test-command"
        assert AgentCapabilities.GENERATE in agent.card.capabilities

    def test_create_api_agent(self):
        """Test API agent creation."""
        agent = AgentFactory.create_api_agent(
            id="api-agent",
            name="API Agent",
            api_endpoint="https://api.example.com",
            capabilities=["generate"],
            auth_token="test-token"
        )

        assert agent.id == "api-agent"
        assert agent.card.type == AgentType.API
        assert agent.card.endpoints["execute"] == "https://api.example.com"
        assert agent.config["auth_token"] == "test-token"

    def test_create_container_agent(self):
        """Test container agent creation."""
        agent = AgentFactory.create_container_agent(
            id="container-agent",
            name="Container Agent",
            image="test-image:latest",
            capabilities=["test"],
            ports={"8080": 8080},
            volumes={"/data": "/app/data"}
        )

        assert agent.id == "container-agent"
        assert agent.card.type == AgentType.CONTAINER
        assert agent.config["image"] == "test-image:latest"
        assert agent.config["ports"]["8080"] == 8080

    def test_qodo_agent_creation(self):
        """Test creation of known agents."""
        qodo_agent = AgentFactory.create_qodo_agent()
        assert qodo_agent.id == "qodo-cli"
        assert qodo_agent.card.type == AgentType.CLI
        assert AgentCapabilities.TEST in qodo_agent.card.capabilities

    def test_claude_code_agent_creation(self):
        """Test Claude Code agent creation."""
        claude_agent = AgentFactory.create_claude_code_agent("test-api-key")
        assert claude_agent.id == "claude-code"
        assert claude_agent.card.type == AgentType.API
        assert claude_agent.config["auth_token"] == "test-api-key"
