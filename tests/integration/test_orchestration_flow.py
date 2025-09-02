"""Integration tests for end-to-end orchestration workflow."""

import asyncio
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, AsyncMock, patch

import pytest
import git

from git_a2a.core.orchestrator import Orchestrator
from git_a2a.core.task import Task, TaskStatus, TaskResult
from git_a2a.core.agent import Agent, AgentCapabilities
from git_a2a.config.settings import Settings, GitSettings, A2ASettings, AgentSettings
from git_a2a.agents.factory import AgentFactory
from git_a2a.git_integration.manager import GitStateManager


@pytest.fixture
async def temp_git_repo():
    """Create a temporary Git repository for testing."""
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_path = Path(tmpdir)
        repo = git.Repo.init(repo_path)
        
        # Create initial commit
        readme = repo_path / "README.md"
        readme.write_text("# Test Repository\n")
        repo.index.add(["README.md"])
        repo.index.commit("Initial commit")
        
        yield repo_path
        
        # Cleanup
        repo.close()


@pytest.fixture
def test_settings(temp_git_repo):
    """Create test settings with temporary Git repo."""
    return Settings(
        git=GitSettings(
            repo_path=str(temp_git_repo),
            default_branch="main"
        ),
        a2a=A2ASettings(
            registry_url="http://test-registry",
            api_key="test-key",
            jwt_secret="test-secret"
        ),
        agents=AgentSettings(
            discovery_interval=60,
            health_check_interval=30
        ),
        max_parallel_tasks=2
    )


@pytest.fixture
async def orchestrator(test_settings):
    """Create orchestrator instance for testing."""
    orch = Orchestrator(test_settings)
    
    # Mock A2A client to avoid real network calls
    orch.a2a_client.connect = AsyncMock()
    orch.a2a_client.disconnect = AsyncMock()
    orch.a2a_client.execute_task = AsyncMock(return_value=TaskResult(
        success=True,
        output="Test output",
        artifacts={"test.txt": "Test content"},
        execution_time=1.0
    ))
    
    await orch.start()
    yield orch
    await orch.stop()


@pytest.mark.asyncio
async def test_orchestrator_initialization(orchestrator):
    """Test orchestrator initializes correctly."""
    assert orchestrator._running == True
    assert orchestrator.git_manager.repo is not None
    assert orchestrator.task_queue.qsize() == 0
    assert len(orchestrator.active_tasks) == 0


@pytest.mark.asyncio
async def test_git_branch_creation(test_settings):
    """Test Git branch creation for task isolation."""
    git_manager = GitStateManager(test_settings.git)
    await git_manager.initialize()
    
    # Create task branch
    task_id = "test-task-123"
    branch_name = await git_manager.create_task_branch(task_id)
    
    assert branch_name == f"task/{task_id}"
    assert branch_name in [h.name for h in git_manager.repo.heads]
    assert git_manager.repo.active_branch.name == branch_name


@pytest.mark.asyncio
async def test_git_store_and_retrieve_task(test_settings):
    """Test storing and retrieving task data from Git."""
    git_manager = GitStateManager(test_settings.git)
    await git_manager.initialize()
    
    # Store task data
    task_data = {
        "id": "test-task",
        "title": "Test Task",
        "description": "Test description",
        "status": "submitted"
    }
    
    task_sha = await git_manager.store_task(task_data)
    
    assert task_sha is not None
    assert len(task_sha) == 40  # SHA-1 hash length
    
    # Verify we can retrieve the data
    blob = git_manager.repo.odb.stream(task_sha)
    retrieved_data = json.loads(blob.read().decode('utf-8'))
    assert retrieved_data == task_data


@pytest.mark.asyncio
async def test_agent_factory_creation():
    """Test agent creation through factory."""
    # Create CLI agent
    cli_agent = AgentFactory.create_cli_agent(
        id="test-cli",
        name="Test CLI Agent",
        command="echo",
        capabilities=["test"],
        timeout=30
    )
    
    assert cli_agent.id == "test-cli"
    assert cli_agent.name == "Test CLI Agent"
    assert AgentCapabilities.TEST in cli_agent.card.capabilities
    assert cli_agent.card.type.value == "cli"
    
    # Create API agent
    api_agent = AgentFactory.create_api_agent(
        id="test-api",
        name="Test API Agent",
        api_endpoint="http://test-api",
        capabilities=["generate"],
        auth_token="test-token"
    )
    
    assert api_agent.id == "test-api"
    assert api_agent.card.type.value == "api"
    assert AgentCapabilities.GENERATE in api_agent.card.capabilities


@pytest.mark.asyncio
async def test_single_agent_orchestration(orchestrator):
    """Test orchestrating a task with a single agent."""
    # Register a test agent
    test_agent = AgentFactory.create_cli_agent(
        id="test-agent",
        name="Test Agent",
        command="echo",
        capabilities=["test"]
    )
    
    await orchestrator.agent_registry.register_agent(test_agent)
    
    # Orchestrate task
    task_id = await orchestrator.orchestrate_task(
        title="Test Task",
        description="Run a test",
        agent_ids=["test-agent"],
        capabilities=["test"],
        strategy="single"
    )
    
    assert task_id is not None
    assert task_id in orchestrator.active_tasks
    
    # Verify task was queued
    assert orchestrator.task_queue.qsize() == 1
    
    # Get task status
    task = await orchestrator.get_task_status(task_id)
    assert task is not None
    assert task.title == "Test Task"
    assert task.status == TaskStatus.SUBMITTED


@pytest.mark.asyncio
async def test_multi_agent_parallel_orchestration(orchestrator):
    """Test orchestrating a task with multiple agents in parallel."""
    # Register multiple test agents
    agent1 = AgentFactory.create_cli_agent(
        id="agent-1",
        name="Agent 1",
        command="echo",
        capabilities=["test"]
    )
    agent2 = AgentFactory.create_cli_agent(
        id="agent-2",
        name="Agent 2",
        command="echo",
        capabilities=["test"]
    )
    
    await orchestrator.agent_registry.register_agent(agent1)
    await orchestrator.agent_registry.register_agent(agent2)
    
    # Orchestrate task with multiple agents
    task_id = await orchestrator.orchestrate_task(
        title="Multi-Agent Task",
        description="Run with multiple agents",
        agent_ids=["agent-1", "agent-2"],
        capabilities=["test"],
        strategy="parallel"
    )
    
    task = await orchestrator.get_task_status(task_id)
    assert len(task.assigned_agents) == 2
    assert "agent-1" in task.assigned_agents
    assert "agent-2" in task.assigned_agents


@pytest.mark.asyncio
async def test_task_execution_flow(orchestrator):
    """Test complete task execution flow."""
    # Register agent
    test_agent = AgentFactory.create_cli_agent(
        id="executor",
        name="Executor Agent",
        command="echo",
        capabilities=["test"]
    )
    await orchestrator.agent_registry.register_agent(test_agent)
    
    # Mock the task execution
    orchestrator.a2a_client.execute_task = AsyncMock(return_value=TaskResult(
        success=True,
        output="Execution complete",
        artifacts={"result.txt": "Test passed"},
        execution_time=0.5,
        agent_id="executor"
    ))
    
    # Orchestrate and execute
    task_id = await orchestrator.orchestrate_task(
        title="Execution Test",
        description="Test execution flow",
        agent_ids=["executor"],
        capabilities=["test"]
    )
    
    # Wait for queue processing
    await asyncio.sleep(0.1)
    
    # Process the task
    task = orchestrator.active_tasks[task_id]
    await orchestrator._execute_task(task)
    
    # Verify execution
    assert orchestrator.a2a_client.execute_task.called
    assert task.status == TaskStatus.WORKING


@pytest.mark.asyncio
async def test_qodo_adapter_execution():
    """Test Qodo adapter execution."""
    from git_a2a.agents.qodo_adapter import QodoAdapter
    
    adapter = QodoAdapter(working_dir=".")
    
    # Create test task
    task = Task(
        title="Generate Tests",
        description="Generate unit tests",
        required_capabilities=[AgentCapabilities.TEST]
    )
    
    # Create test agent
    agent = AgentFactory.create_qodo_agent()
    
    # Mock subprocess to avoid actual Qodo execution
    with patch('subprocess.run') as mock_run:
        mock_run.return_value = MagicMock(
            returncode=0,
            stdout="Successfully generated tests",
            stderr=""
        )
        
        result = await adapter.execute_task(task, agent)
        
        assert result.success == True
        assert "Successfully generated" in result.output
        mock_run.assert_called_once()
        
        # Verify command includes CI flags
        cmd_args = mock_run.call_args[0][0]
        assert "qodo" in cmd_args
        assert "--ci" in cmd_args
        assert "--silent" in cmd_args


@pytest.mark.asyncio
async def test_circuit_breaker_pattern():
    """Test circuit breaker implementation in agent manager."""
    from git_a2a.agents.manager import AgentManager
    from git_a2a.agents.registry import AgentRegistry
    
    registry = AgentRegistry(AgentSettings())
    manager = AgentManager(registry)
    
    # Register test agent
    agent = AgentFactory.create_cli_agent(
        id="breaker-test",
        name="Breaker Test",
        command="false",  # Command that always fails
        capabilities=["test"]
    )
    await registry.register_agent(agent)
    
    # Record failures to trigger circuit breaker
    for _ in range(3):
        manager.record_agent_failure("breaker-test")
    
    # Verify circuit breaker is open
    assert not manager.is_agent_available("breaker-test")
    breaker = manager.circuit_breakers["breaker-test"]
    assert breaker["state"] == "open"
    assert breaker["failures"] == 3


@pytest.mark.asyncio
async def test_task_cancellation(orchestrator):
    """Test task cancellation."""
    # Create and queue a task
    task_id = await orchestrator.orchestrate_task(
        title="Cancellable Task",
        description="Task to be cancelled",
        agent_ids=[],
        capabilities=["test"]
    )
    
    # Cancel the task
    success = await orchestrator.cancel_task(task_id)
    assert success == True
    
    # Verify task status
    task = await orchestrator.get_task_status(task_id)
    assert task.status == TaskStatus.CANCELLED


@pytest.mark.asyncio
async def test_merge_strategies():
    """Test different merge strategies for multi-agent results."""
    settings = Settings(
        git=GitSettings(repo_path="."),
        a2a=A2ASettings(
            registry_url="http://test",
            api_key="test"
        ),
        agents=AgentSettings(),
        strategies={"default": "first_valid"}
    )
    
    orchestrator = Orchestrator(settings)
    
    # Create test task
    task = Task(
        title="Merge Test",
        description="Test merge strategies",
        required_capabilities=["test"]
    )
    
    # Create multiple results
    results = [
        TaskResult(success=True, output="Result 1", metrics={"quality": 0.8}),
        TaskResult(success=True, output="Result 2", metrics={"quality": 0.9}),
        TaskResult(success=True, output="Result 3", metrics={"quality": 0.7})
    ]
    
    # Test combine_all strategy
    combined = await orchestrator._combine_results(results)
    assert combined.success == True
    assert len(combined.output) == 3
    assert combined.metrics["combined_from"] == 3


@pytest.mark.asyncio
async def test_error_handling_and_recovery(orchestrator):
    """Test error handling and recovery mechanisms."""
    # Create agent that will fail
    failing_agent = AgentFactory.create_cli_agent(
        id="failing-agent",
        name="Failing Agent",
        command="false",
        capabilities=["test"]
    )
    await orchestrator.agent_registry.register_agent(failing_agent)
    
    # Mock execution to simulate failure
    orchestrator.a2a_client.execute_task = AsyncMock(side_effect=Exception("Simulated failure"))
    
    # Orchestrate task
    task_id = await orchestrator.orchestrate_task(
        title="Error Test",
        description="Test error handling",
        agent_ids=["failing-agent"],
        capabilities=["test"]
    )
    
    task = orchestrator.active_tasks[task_id]
    
    # Execute and handle error
    await orchestrator._execute_task(task)
    
    # Verify error was handled
    assert task.status == TaskStatus.FAILED
    assert task.result is not None
    assert task.result.success == False
    assert "Simulated failure" in task.result.error_message


if __name__ == "__main__":
    # Run tests
    pytest.main([__file__, "-v"])