"""Main orchestrator for coordinating multi-agent workflows."""

import asyncio
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional, Set
from concurrent.futures import ThreadPoolExecutor

from ..config.settings import Settings
from .task import Task, TaskStatus, TaskResult
from .agent import Agent, AgentCapabilities
from ..git_integration.manager import GitStateManager
from ..a2a.client import A2AClient
from ..agents.registry import AgentRegistry

logger = logging.getLogger(__name__)


class Orchestrator:
    """Main orchestrator for Git+A2A multi-agent workflows."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.git_manager = GitStateManager(settings.git)
        self.a2a_client = A2AClient(settings.a2a)
        self.agent_registry = AgentRegistry(settings.agents)

        # Runtime state
        self.active_tasks: Dict[str, Task] = {}
        self.task_queue: asyncio.Queue = asyncio.Queue()
        self.executor = ThreadPoolExecutor(max_workers=settings.max_parallel_tasks)

        # Event loop management
        self._running = False
        self._task_processor_task: Optional[asyncio.Task] = None

    async def start(self) -> None:
        """Start the orchestrator."""
        logger.info("Starting Git+A2A Orchestrator")

        # Initialize components
        await self.git_manager.initialize()
        await self.a2a_client.connect()
        await self.agent_registry.discover_agents()

        # Start task processor
        self._running = True
        self._task_processor_task = asyncio.create_task(self._process_task_queue())

        logger.info("Orchestrator started successfully")

    async def stop(self) -> None:
        """Stop the orchestrator."""
        logger.info("Stopping Git+A2A Orchestrator")

        self._running = False

        if self._task_processor_task:
            self._task_processor_task.cancel()
            try:
                await self._task_processor_task
            except asyncio.CancelledError:
                pass

        await self.a2a_client.disconnect()
        self.executor.shutdown(wait=True)

        logger.info("Orchestrator stopped")

    async def orchestrate_task(
        self,
        title: str,
        description: str,
        agent_ids: List[str],
        capabilities: List[str],
        strategy: str = "parallel",
        **kwargs
    ) -> str:
        """Orchestrate a new task across multiple agents."""

        # Create task
        task = Task(
            title=title,
            description=description,
            required_capabilities=capabilities,
            metadata=kwargs
        )

        # Create task branch
        branch_name = await self.git_manager.create_task_branch(task.id)
        task.branch_name = branch_name

        # Find suitable agents
        available_agents = await self.agent_registry.find_agents(
            capabilities, agent_ids
        )

        if not available_agents:
            raise ValueError(f"No agents available for capabilities: {capabilities}")

        # Assign agents and queue task
        task.assigned_agents = [agent.id for agent in available_agents]
        self.active_tasks[task.id] = task

        await self.task_queue.put(task)

        logger.info(f"Task {task.id} orchestrated with {len(available_agents)} agents")
        return task.id

    async def get_task_status(self, task_id: str) -> Optional[Task]:
        """Get current task status."""
        return self.active_tasks.get(task_id)

    async def cancel_task(self, task_id: str) -> bool:
        """Cancel a running task."""
        task = self.active_tasks.get(task_id)
        if not task:
            return False

        task.update_status(TaskStatus.CANCELLED)
        logger.info(f"Task {task_id} cancelled")
        return True

    async def list_tasks(self, status_filter: Optional[TaskStatus] = None) -> List[Task]:
        """List all tasks, optionally filtered by status."""
        tasks = list(self.active_tasks.values())

        if status_filter:
            tasks = [t for t in tasks if t.status == status_filter]

        return sorted(tasks, key=lambda t: t.created_at, reverse=True)

    async def _process_task_queue(self) -> None:
        """Process tasks from the queue."""
        while self._running:
            try:
                task = await self.task_queue.get()

                # Process task in thread pool to not block event loop
                asyncio.create_task(self._execute_task(task))

                self.task_queue.task_done()

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error processing task queue: {e}")
                await asyncio.sleep(1)

    async def _execute_task(self, task: Task) -> None:
        """Execute a task using assigned agents."""
        try:
            task.update_status(TaskStatus.WORKING)
            logger.info(f"Executing task {task.id} on branch {task.branch_name}")

            # Execute based on strategy
            if len(task.assigned_agents) == 1:
                await self._execute_single_agent(task)
            else:
                await self._execute_multi_agent(task)

        except Exception as e:
            logger.error(f"Task {task.id} execution failed: {e}")
            task.update_status(TaskStatus.FAILED)
            task.result = TaskResult(
                success=False,
                output=None,
                error_message=str(e)
            )

    async def _execute_single_agent(self, task: Task) -> None:
        """Execute task with single agent."""
        agent_id = task.assigned_agents[0]
        agent = await self.agent_registry.get_agent(agent_id)

        if not agent:
            raise ValueError(f"Agent {agent_id} not found")

        # Execute via A2A protocol
        result = await self.a2a_client.execute_task(task, agent)

        # Store result in Git
        commit_sha = await self.git_manager.commit_artifact(
            task.branch_name, result
        )
        task.commit_shas.append(commit_sha)

        # Update task
        task.add_result(result)
        agent.complete_task(task.id, result.success)

        # Merge if successful
        if result.success:
            await self.git_manager.merge_branch(task.branch_name)

    async def _execute_multi_agent(self, task: Task) -> None:
        """Execute task with multiple agents in parallel."""
        # Execute all agents concurrently
        execution_tasks = []
        for agent_id in task.assigned_agents:
            agent = await self.agent_registry.get_agent(agent_id)
            if agent:
                execution_tasks.append(
                    self.a2a_client.execute_task(task, agent)
                )

        # Wait for all executions
        results = await asyncio.gather(*execution_tasks, return_exceptions=True)

        # Process results
        successful_results = []
        for i, result in enumerate(results):
            agent_id = task.assigned_agents[i]

            if isinstance(result, Exception):
                logger.error(f"Agent {agent_id} failed: {result}")
                continue

            # Store each result
            commit_sha = await self.git_manager.commit_artifact(
                task.branch_name, result
            )
            task.commit_shas.append(commit_sha)

            if result.success:
                successful_results.append(result)

        # Apply merge strategy
        if successful_results:
            await self._apply_merge_strategy(task, successful_results)
        else:
            task.update_status(TaskStatus.FAILED)

    async def _apply_merge_strategy(
        self,
        task: Task,
        results: List[TaskResult]
    ) -> None:
        """Apply configured merge strategy to combine results."""
        strategy = self.settings.strategies.default

        if strategy == "first_valid":
            # Use first successful result
            result = next((r for r in results if r.success), None)
            if result:
                await self.git_manager.merge_branch(task.branch_name)
                task.add_result(result)

        elif strategy == "combine_all":
            # Merge all results
            combined_result = await self._combine_results(results)
            await self.git_manager.merge_branch(task.branch_name)
            task.add_result(combined_result)

        elif strategy == "quality_weighted":
            # Use highest quality result
            best_result = max(results, key=lambda r: r.metrics.get("quality", 0))
            await self.git_manager.merge_branch(task.branch_name)
            task.add_result(best_result)

    async def _combine_results(self, results: List[TaskResult]) -> TaskResult:
        """Combine multiple results into single result."""
        # Simple combination - can be made more sophisticated
        combined_output = []
        combined_artifacts = {}

        for result in results:
            if result.output:
                combined_output.append(result.output)
            combined_artifacts.update(result.artifacts)

        return TaskResult(
            success=True,
            output=combined_output,
            artifacts=combined_artifacts,
            metrics={"combined_from": len(results)}
        )
