"""Integration tests for Git+A2A complete workflow."""

import asyncio
import tempfile
import json
from pathlib import Path
from unittest.mock import MagicMock, AsyncMock, patch

import pytest
import git
from gitdb import IStream
import io

from git_a2a.core.orchestrator import Orchestrator
from git_a2a.core.task import Task, TaskStatus, TaskResult
from git_a2a.core.agent import Agent, AgentCapabilities, AgentCard, AgentType
from git_a2a.config.settings import Settings, GitSettings, A2ASettings, AgentSettings
from git_a2a.git_integration.manager import GitStateManager
from git_a2a.a2a.client import A2AClient
from git_a2a.a2a.protocol import create_task_request, create_task_response, MessageType
from git_a2a.agents.registry import AgentRegistry
from git_a2a.agents.manager import AgentManager
from git_a2a.agents.factory import AgentFactory


class TestGitA2AIntegration:
    """Test suite for Git+A2A integration."""
    
    @pytest.fixture
    def test_repo(self):
        """Create temporary Git repository."""
        with tempfile.TemporaryDirectory() as tmpdir:
            repo = git.Repo.init(tmpdir)
            
            # Initial commit
            readme = Path(tmpdir) / "README.md"
            readme.write_text("# Git+A2A Test Repo\n")
            repo.index.add(["README.md"])
            repo.index.commit("Initial commit")
            
            yield repo
            repo.close()
    
    @pytest.mark.asyncio
    async def test_git_state_manager_workflow(self, test_repo):
        """Test complete Git state management workflow."""
        settings = GitSettings(repo_path=test_repo.working_dir)
        manager = GitStateManager(settings)
        await manager.initialize()
        
        # Test 1: Store task as blob
        task_data = {
            "id": "task-001",
            "title": "JWT Authentication",
            "description": "Implement JWT auth module",
            "capabilities": ["generate", "test"]
        }
        task_sha = await manager.store_task(task_data)
        assert len(task_sha) == 40
        
        # Test 2: Create task branch
        branch_name = await manager.create_task_branch("task-001")
        assert branch_name == "task/task-001"
        assert manager.repo.active_branch.name == branch_name
        
        # Test 3: Claim task atomically
        claimed = await manager.claim_task(task_sha, "agent-001")
        assert claimed == True
        
        # Verify second claim fails
        claimed_again = await manager.claim_task(task_sha, "agent-002")
        assert claimed_again == False
        
        # Test 4: Commit artifact
        artifact = {
            "code": "def authenticate(): pass",
            "tests": ["test_auth.py"]
        }
        commit_sha = await manager.commit_artifact(branch_name, artifact, "Generated auth module")
        assert len(commit_sha) == 40
        
        # Test 5: Merge branch
        merge_sha = await manager.merge_branch(branch_name, "main")
        assert len(merge_sha) == 40
        assert manager.repo.active_branch.name == "main"
    
    @pytest.mark.asyncio
    async def test_a2a_client_communication(self):
        """Test A2A client protocol implementation."""
        settings = A2ASettings(
            registry_url="http://localhost:8080",
            api_key="test-key",
            jwt_secret="test-secret"
        )
        client = A2AClient(settings)
        
        # Mock HTTP client
        client.http_client.get = AsyncMock(return_value=MagicMock(
            status_code=200,
            json=lambda: {"status": "healthy"}
        ))
        client.http_client.post = AsyncMock(return_value=MagicMock(
            status_code=200,
            json=lambda: {"agents": [
                {"id": "agent-1", "capabilities": ["test"]},
                {"id": "agent-2", "capabilities": ["generate"]}
            ]}
        ))
        
        # Test discovery
        agents = await client.discover_agents(capabilities=["test"])
        assert len(agents) == 2
        assert "agent-1" in client.known_agents
        
        # Test task execution
        task = Task(
            title="Test Task",
            description="Test",
            required_capabilities=["test"]
        )
        agent = Agent(
            card=AgentCard(
                id="test-agent",
                name="Test",
                type=AgentType.API,
                capabilities=[AgentCapabilities.TEST],
                endpoints={"execute": "/execute"},
                timeout_seconds=30
            )
        )
        
        # Mock task execution response
        client.http_client.post = AsyncMock(return_value=MagicMock(
            status_code=200,
            json=lambda: {
                "success": True,
                "result": "Task completed",
                "artifacts": {"output.txt": "Result"}
            }
        ))
        
        result = await client.execute_task(task, agent)
        assert result.success == True
        assert result.output == "Task completed"
        assert "output.txt" in result.artifacts
    
    @pytest.mark.asyncio
    async def test_agent_registry_lifecycle(self):
        """Test agent registry and lifecycle management."""
        settings = AgentSettings(
            discovery_interval=60,
            health_check_interval=30
        )
        registry = AgentRegistry(settings)
        
        # Register agents
        agent1 = AgentFactory.create_cli_agent(
            id="cli-agent",
            name="CLI Agent",
            command="echo",
            capabilities=["test"]
        )
        agent2 = AgentFactory.create_api_agent(
            id="api-agent",
            name="API Agent",
            api_endpoint="http://api",
            capabilities=["generate"]
        )
        
        await registry.register_agent(agent1)
        await registry.register_agent(agent2)
        
        # Test discovery by capabilities
        test_agents = await registry.find_agents(capabilities=["test"])
        assert len(test_agents) == 1
        assert test_agents[0].id == "cli-agent"
        
        # Test getting specific agent
        agent = await registry.get_agent("api-agent")
        assert agent is not None
        assert agent.name == "API Agent"
        
        # Test unregistering
        success = await registry.unregister_agent("cli-agent")
        assert success == True
        assert len(registry.get_registered_agents()) == 1
    
    @pytest.mark.asyncio
    async def test_agent_manager_circuit_breaker(self):
        """Test agent manager with circuit breaker pattern."""
        registry = AgentRegistry(AgentSettings())
        manager = AgentManager(registry)
        
        # Create and register agent
        agent = AgentFactory.create_cli_agent(
            id="test-agent",
            name="Test",
            command="test",
            capabilities=["test"]
        )
        await registry.register_agent(agent)
        
        # Test circuit breaker
        assert manager.is_agent_available("test-agent") == True
        
        # Record failures
        for _ in range(3):
            manager.record_agent_failure("test-agent")
        
        # Circuit should be open
        assert manager.is_agent_available("test-agent") == False
        assert manager.circuit_breakers["test-agent"]["state"] == "open"
        
        # Test task assignment with circuit breaker
        task = Task(
            title="Test",
            description="Test",
            required_capabilities=["test"]
        )
        assigned = await manager.assign_task_to_agent(task, agent)
        assert assigned == False  # Should fail due to circuit breaker
    
    @pytest.mark.asyncio
    async def test_complete_jwt_workflow(self, test_repo):
        """Test complete JWT authentication feature workflow."""
        # Setup
        settings = Settings(
            git=GitSettings(repo_path=test_repo.working_dir),
            a2a=A2ASettings(
                registry_url="http://localhost:8080",
                api_key="test-key"
            ),
            agents=AgentSettings(),
            max_parallel_tasks=3
        )
        
        orchestrator = Orchestrator(settings)
        
        # Mock A2A client
        orchestrator.a2a_client.connect = AsyncMock()
        orchestrator.a2a_client.disconnect = AsyncMock()
        
        await orchestrator.start()
        
        # Register agents for JWT workflow
        gemini = AgentFactory.create_api_agent(
            id="gemini",
            name="Gemini",
            api_endpoint="http://gemini",
            capabilities=["architecture"]
        )
        claude = AgentFactory.create_api_agent(
            id="claude",
            name="Claude",
            api_endpoint="http://claude",
            capabilities=["generate"]
        )
        qodo = AgentFactory.create_cli_agent(
            id="qodo",
            name="Qodo",
            command="qodo",
            capabilities=["test"]
        )
        
        await orchestrator.agent_registry.register_agent(gemini)
        await orchestrator.agent_registry.register_agent(claude)
        await orchestrator.agent_registry.register_agent(qodo)
        
        # Mock agent executions
        async def mock_gemini_execution(task, agent):
            if agent.id == "gemini":
                return TaskResult(
                    success=True,
                    output="SPARC architecture plan",
                    artifacts={"sparc.json": json.dumps({
                        "specification": "JWT auth module",
                        "pseudocode": "validate_token()",
                        "architecture": "middleware pattern"
                    })},
                    execution_time=1.0
                )
            return None
        
        async def mock_claude_execution(task, agent):
            if agent.id == "claude":
                return TaskResult(
                    success=True,
                    output="Generated auth.py",
                    artifacts={"auth.py": """
import jwt

def authenticate(token):
    return jwt.decode(token, key='secret')
"""},
                    execution_time=2.0
                )
            return None
        
        async def mock_qodo_execution(task, agent):
            if agent.id == "qodo":
                return TaskResult(
                    success=True,
                    output="Generated tests",
                    artifacts={"test_auth.py": """
def test_authenticate():
    assert authenticate('token') is not None
"""},
                    execution_time=1.5
                )
            return None
        
        # Setup execution mocks
        orchestrator.a2a_client.execute_task = AsyncMock(side_effect=[
            mock_gemini_execution(None, gemini),
            mock_claude_execution(None, claude),
            mock_qodo_execution(None, qodo)
        ])
        
        # Execute JWT workflow
        task_id = await orchestrator.orchestrate_task(
            title="JWT Authentication Module",
            description="Implement complete JWT auth with tests",
            agent_ids=["gemini", "claude", "qodo"],
            capabilities=["architecture", "generate", "test"],
            strategy="sequential"
        )
        
        assert task_id is not None
        
        # Wait for processing
        await asyncio.sleep(0.1)
        
        # Process task
        task = orchestrator.active_tasks[task_id]
        await orchestrator._execute_task(task)
        
        # Verify complete workflow
        assert task.status == TaskStatus.WORKING
        assert task.branch_name == f"task/{task_id}"
        
        # Check Git state
        assert task.branch_name in [h.name for h in orchestrator.git_manager.repo.heads]
        
        await orchestrator.stop()
    
    @pytest.mark.asyncio
    async def test_parallel_agent_execution(self):
        """Test parallel execution of multiple agents."""
        settings = Settings(
            git=GitSettings(repo_path="."),
            a2a=A2ASettings(
                registry_url="http://test",
                api_key="test"
            ),
            agents=AgentSettings(),
            max_parallel_tasks=5
        )
        
        orchestrator = Orchestrator(settings)
        orchestrator.a2a_client.connect = AsyncMock()
        
        # Create multiple agents
        agents = []
        for i in range(3):
            agent = AgentFactory.create_cli_agent(
                id=f"agent-{i}",
                name=f"Agent {i}",
                command="echo",
                capabilities=["test"]
            )
            agents.append(agent)
            await orchestrator.agent_registry.register_agent(agent)
        
        # Mock parallel execution
        execution_times = []
        
        async def track_execution(task, agent):
            start = asyncio.get_event_loop().time()
            await asyncio.sleep(0.1)  # Simulate work
            execution_times.append(asyncio.get_event_loop().time() - start)
            return TaskResult(
                success=True,
                output=f"Result from {agent.id}",
                execution_time=0.1
            )
        
        orchestrator.a2a_client.execute_task = track_execution
        
        # Execute task with all agents
        task = Task(
            title="Parallel Test",
            description="Test parallel execution",
            required_capabilities=["test"],
            assigned_agents=[a.id for a in agents]
        )
        
        await orchestrator._execute_multi_agent(task)
        
        # Verify parallel execution (times should be similar, not sequential)
        assert len(execution_times) == 3
        max_time = max(execution_times)
        assert max_time < 0.3  # Should be ~0.1s if parallel, would be ~0.3s if sequential
    
    @pytest.mark.asyncio  
    async def test_merge_conflict_resolution(self, test_repo):
        """Test handling of merge conflicts."""
        settings = GitSettings(repo_path=test_repo.working_dir)
        manager = GitStateManager(settings)
        await manager.initialize()
        
        # Create two branches with conflicting changes
        branch1 = await manager.create_task_branch("task-1")
        
        # Make change in branch1
        test_file = Path(test_repo.working_dir) / "test.txt"
        test_file.write_text("Branch 1 content\n")
        test_repo.index.add(["test.txt"])
        test_repo.index.commit("Branch 1 commit")
        
        # Switch to main and create branch2
        test_repo.heads.main.checkout()
        branch2 = await manager.create_task_branch("task-2")
        
        # Make conflicting change in branch2
        test_file.write_text("Branch 2 content\n")
        test_repo.index.add(["test.txt"])
        test_repo.index.commit("Branch 2 commit")
        
        # Attempt merge (should handle conflict)
        test_repo.heads.main.checkout()
        
        # Test merge with strategy
        with pytest.raises(git.GitCommandError):
            # This should raise an error for conflict
            await manager.merge_branch(branch1, "main")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])