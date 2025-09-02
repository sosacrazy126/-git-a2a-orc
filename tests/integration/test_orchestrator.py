"""Integration tests for orchestrator functionality."""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock

from git_a2a.core.orchestrator import Orchestrator
from git_a2a.core.task import Task, TaskStatus
from git_a2a.config.settings import Settings, create_default_config


@pytest.mark.integration
class TestOrchestratorIntegration:
    """Integration tests for orchestrator with mocked components."""

    @pytest.fixture
    def settings(self):
        """Create test settings."""
        return create_default_config()

    @pytest.fixture
    def mock_git_manager(self):
        """Mock GitStateManager."""
        mock = AsyncMock()
        mock.create_task_branch.return_value = "task/test-task-123"
        mock.commit_artifact.return_value = "abc123commit"
        mock.merge_branch.return_value = "def456merge"
        return mock

    @pytest.fixture
    def mock_a2a_client(self):
        """Mock A2AClient."""
        mock = AsyncMock()
        mock.execute_task.return_value = Mock(
            success=True,
            output="Test result",
            execution_time=5.0
        )
        return mock

    @pytest.fixture
    def mock_agent_registry(self):
        """Mock AgentRegistry."""
        mock = AsyncMock()
        mock.find_agents.return_value = [Mock(id="test-agent", can_handle_task=Mock(return_value=True))]
        mock.get_agent.return_value = Mock(id="test-agent", assign_task=Mock(return_value=True))
        return mock

    @pytest.fixture
    def orchestrator(self, settings, mock_git_manager, mock_a2a_client, mock_agent_registry):
        """Create orchestrator with mocked dependencies."""
        orchestrator = Orchestrator(settings)
        orchestrator.git_manager = mock_git_manager
        orchestrator.a2a_client = mock_a2a_client
        orchestrator.agent_registry = mock_agent_registry
        return orchestrator

    @pytest.mark.asyncio
    async def test_orchestrate_simple_task(self, orchestrator, mock_git_manager, mock_a2a_client):
        """Test orchestrating a simple task."""
        # Orchestrate task
        task_id = await orchestrator.orchestrate_task(
            title="Test Task",
            description="A simple test task",
            agent_ids=["test-agent"],
            capabilities=["generate"]
        )

        # Verify task was created
        assert task_id is not None
        assert task_id in orchestrator.active_tasks

        task = orchestrator.active_tasks[task_id]
        assert task.title == "Test Task"
        assert task.assigned_agents == ["test-agent"]

        # Verify Git operations were called
        mock_git_manager.create_task_branch.assert_called_once()

    @pytest.mark.asyncio
    async def test_task_execution_flow(self, orchestrator, mock_git_manager, mock_a2a_client, mock_agent_registry):
        """Test complete task execution flow."""
        # Start orchestrator
        await orchestrator.start()

        # Create and execute task
        task_id = await orchestrator.orchestrate_task(
            title="Integration Test",
            description="Test task execution",
            agent_ids=["test-agent"],
            capabilities=["generate"]
        )

        # Wait a bit for task processing
        await asyncio.sleep(0.1)

        # Check task status
        task = await orchestrator.get_task_status(task_id)
        assert task is not None

        # Stop orchestrator
        await orchestrator.stop()

        # Verify task completed
        assert task.status in [TaskStatus.COMPLETED, TaskStatus.WORKING]

    @pytest.mark.asyncio
    async def test_multi_agent_task(self, orchestrator):
        """Test task with multiple agents."""
        # Mock multiple agents
        agents = [
            Mock(id="agent1", can_handle_task=Mock(return_value=True)),
            Mock(id="agent2", can_handle_task=Mock(return_value=True))
        ]
        orchestrator.agent_registry.find_agents.return_value = agents

        # Orchestrate task
        task_id = await orchestrator.orchestrate_task(
            title="Multi-Agent Task",
            description="Test with multiple agents",
            agent_ids=["agent1", "agent2"],
            capabilities=["generate"]
        )

        task = orchestrator.active_tasks[task_id]
        assert len(task.assigned_agents) == 2

    @pytest.mark.asyncio
    async def test_task_cancellation(self, orchestrator):
        """Test task cancellation."""
        # Create task
        task_id = await orchestrator.orchestrate_task(
            title="Cancellable Task",
            description="Task to cancel",
            agent_ids=["test-agent"],
            capabilities=["generate"]
        )

        # Cancel task
        success = await orchestrator.cancel_task(task_id)

        assert success
        task = orchestrator.active_tasks[task_id]
        assert task.status == TaskStatus.CANCELLED

    @pytest.mark.asyncio
    async def test_task_status_tracking(self, orchestrator):
        """Test task status tracking."""
        # Create task
        task_id = await orchestrator.orchestrate_task(
            title="Status Test",
            description="Test status tracking",
            agent_ids=["test-agent"],
            capabilities=["generate"]
        )

        # Check initial status
        task = await orchestrator.get_task_status(task_id)
        assert task.status == TaskStatus.SUBMITTED

        # List tasks
        tasks = await orchestrator.list_tasks()
        assert len(tasks) > 0
        assert any(t.id == task_id for t in tasks)

    def test_orchestrator_initialization(self, settings):
        """Test orchestrator initialization."""
        orchestrator = Orchestrator(settings)

        assert orchestrator.settings == settings
        assert orchestrator.active_tasks == {}
        assert not orchestrator._running
