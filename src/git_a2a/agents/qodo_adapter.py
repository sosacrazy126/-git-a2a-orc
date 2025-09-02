"""Qodo CLI agent adapter for Git+A2A orchestration."""

import json
import logging
import subprocess
from typing import Dict, Any, Optional
from pathlib import Path

from ..core.task import Task, TaskResult
from ..core.agent import Agent, AgentCapabilities

logger = logging.getLogger(__name__)


class QodoAdapter:
    """Adapter for Qodo CLI agent integration.

    Handles Qodo-specific command line arguments and output parsing.
    """

    def __init__(self, working_dir: Optional[str] = None):
        self.working_dir = working_dir or "."
        self.base_command = ["qodo", "--ci", "--silent"]

    async def execute_task(self, task: Task, agent: Agent) -> TaskResult:
        """Execute a task using Qodo CLI.

        Args:
            task: The task to execute
            agent: The agent configuration

        Returns:
            TaskResult with execution outcome
        """
        try:
            # Build Qodo command based on task requirements
            cmd = self._build_qodo_command(task)

            logger.info(f"Executing Qodo command: {' '.join(cmd)}")

            # Execute the command
            result = subprocess.run(
                cmd,
                cwd=self.working_dir,
                capture_output=True,
                text=True,
                timeout=task.metadata.get('timeout', 1800)
            )

            # Parse and return result
            return self._parse_qodo_output(result, task)

        except subprocess.TimeoutExpired:
            logger.error(f"Qodo execution timed out for task {task.id}")
            return TaskResult(
                success=False,
                output=None,
                error_message="Execution timeout",
                agent_id=agent.id
            )

        except Exception as e:
            logger.error(f"Qodo execution failed: {e}")
            return TaskResult(
                success=False,
                output=None,
                error_message=str(e),
                agent_id=agent.id
            )

    def _build_qodo_command(self, task: Task) -> list[str]:
        """Build Qodo command based on task requirements."""
        cmd = self.base_command.copy()

        # Add capability-specific flags
        if AgentCapabilities.TEST in task.required_capabilities:
            cmd.extend(["--test-generation"])
        elif AgentCapabilities.REVIEW in task.required_capabilities:
            cmd.extend(["--code-review"])

        # Add task-specific options
        if task.metadata.get("use_planning"):
            cmd.append("--plan")

        if task.metadata.get("focus_files"):
            # Qodo supports file-specific analysis
            cmd.extend(["--files", ",".join(task.metadata["focus_files"])])

        if task.metadata.get("language"):
            cmd.extend(["--language", task.metadata["language"]])

        # Add the task description/prompt
        cmd.append(task.description)

        return cmd

    def _parse_qodo_output(self, result: subprocess.CompletedProcess, task: Task) -> TaskResult:
        """Parse Qodo CLI output into TaskResult."""
        success = result.returncode == 0

        # Extract artifacts from output
        artifacts = {}
        generated_code = []
        test_files = []

        # Parse stdout for generated content
        lines = result.stdout.split('\n')
        current_file = None
        current_content = []

        for line in lines:
            line = line.strip()

            if line.startswith('File: ') or line.startswith('=== ') and '===' in line:
                # Save previous file if exists
                if current_file and current_content:
                    content = '\n'.join(current_content)
                    artifacts[current_file] = content

                    # Categorize files
                    if any(ext in current_file.lower() for ext in ['.py', '.js', '.ts', '.java', '.cpp']):
                        generated_code.append({current_file: content})
                    elif any(ext in current_file.lower() for ext in ['test_', '_test.', 'spec.']):
                        test_files.append({current_file: content})

                # Start new file
                current_file = line.replace('File: ', '').replace('=== ', '').replace(' ===', '').strip()
                current_content = []

            elif current_file:
                current_content.append(line)

        # Save final file
        if current_file and current_content:
            content = '\n'.join(current_content)
            artifacts[current_file] = content

        # Determine result based on Qodo's output patterns
        output = result.stdout
        error_message = result.stderr if result.stderr else None

        # Qodo-specific success indicators
        if "Successfully generated" in result.stdout or "Tests created" in result.stdout:
            success = True

        # Extract metrics if available
        metrics = {}
        if "Coverage:" in result.stdout:
            # Parse test coverage metrics
            pass

        return TaskResult(
            success=success,
            output=output,
            artifacts=artifacts,
            error_message=error_message,
            metrics=metrics,
            agent_id="qodo-cli"
        )

    def health_check(self) -> Dict[str, Any]:
        """Perform health check on Qodo CLI."""
        try:
            result = subprocess.run(
                ["qodo", "--version"],
                capture_output=True,
                text=True,
                timeout=10
            )

            return {
                "status": "healthy" if result.returncode == 0 else "unhealthy",
                "version": result.stdout.strip() if result.returncode == 0 else None,
                "error": result.stderr if result.returncode != 0 else None
            }

        except Exception as e:
            return {
                "status": "unhealthy",
                "error": str(e)
            }

    def get_capabilities(self) -> list[str]:
        """Get Qodo's supported capabilities."""
        return ["test", "review", "generate"]

    def validate_task(self, task: Task) -> bool:
        """Validate if task can be handled by Qodo."""
        # Qodo works well with:
        # - Test generation tasks
        # - Code review tasks
        # - General code generation
        supported_caps = {AgentCapabilities.TEST, AgentCapabilities.REVIEW, AgentCapabilities.GENERATE}
        task_caps = set(task.required_capabilities)

        return bool(supported_caps & task_caps)

