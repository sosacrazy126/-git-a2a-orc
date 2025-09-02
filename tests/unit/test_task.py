"""Unit tests for task management."""

import pytest
from datetime import datetime

from git_a2a.core.task import Task, TaskStatus, TaskResult


class TestTask:
    """Test Task model and lifecycle."""

    def test_task_creation(self):
        """Test basic task creation."""
        task = Task(
            title="Test Task",
            description="A test task",
            required_capabilities=["test", "generate"]
        )

        assert task.title == "Test Task"
        assert task.description == "A test task"
        assert task.status == TaskStatus.SUBMITTED
        assert task.required_capabilities == ["test", "generate"]
        assert task.id is not None
        assert task.created_at is not None

    def test_task_status_update(self):
        """Test task status transitions."""
        task = Task(title="Test Task", description="Test")

        # Initial state
        assert task.status == TaskStatus.SUBMITTED
        assert not task.can_start()

        # Update to working
        task.update_status(TaskStatus.WORKING)
        assert task.status == TaskStatus.WORKING
        assert task.started_at is not None
        assert task.updated_at >= task.created_at

        # Update to completed
        task.update_status(TaskStatus.COMPLETED)
        assert task.status == TaskStatus.COMPLETED
        assert task.completed_at is not None

    def test_task_result_handling(self):
        """Test task result handling."""
        task = Task(title="Test Task", description="Test")

        # Create successful result
        result = TaskResult(
            success=True,
            output="Test output",
            execution_time=5.0
        )

        task.add_result(result)

        assert task.status == TaskStatus.COMPLETED
        assert task.result == result
        assert task.get_execution_time() == 5.0

        # Test failed result
        task2 = Task(title="Failed Task", description="Test")
        failed_result = TaskResult(
            success=False,
            error_message="Task failed"
        )

        task2.add_result(failed_result)
        assert task2.status == TaskStatus.FAILED

    def test_task_assignment(self):
        """Test agent assignment to tasks."""
        task = Task(title="Test Task", description="Test")

        # Initially no agents assigned
        assert not task.can_start()

        # Assign agents
        task.assigned_agents = ["agent1", "agent2"]
        assert task.can_start()

    def test_task_serialization(self):
        """Test task serialization and deserialization."""
        original_task = Task(
            title="Test Task",
            description="A test task",
            required_capabilities=["test"],
            metadata={"key": "value"}
        )

        # Serialize
        task_dict = original_task.dict()

        # Deserialize
        restored_task = Task(**task_dict)

        assert restored_task.title == original_task.title
        assert restored_task.description == original_task.description
        assert restored_task.required_capabilities == original_task.required_capabilities
        assert restored_task.metadata == original_task.metadata

    def test_task_execution_time_calculation(self):
        """Test execution time calculation."""
        task = Task(title="Test Task", description="Test")

        # No timing data
        assert task.get_execution_time() is None

        # Set start time
        task.started_at = datetime.utcnow()
        assert task.get_execution_time() is None

        # Set completion time
        task.completed_at = task.started_at
        assert task.get_execution_time() == 0.0


class TestTaskResult:
    """Test TaskResult model."""

    def test_successful_result(self):
        """Test successful task result."""
        result = TaskResult(
            success=True,
            output="Generated code",
            artifacts={"file.py": "code content"},
            execution_time=10.5
        )

        assert result.success is True
        assert result.output == "Generated code"
        assert result.artifacts["file.py"] == "code content"
        assert result.execution_time == 10.5

    def test_failed_result(self):
        """Test failed task result."""
        result = TaskResult(
            success=False,
            error_message="Command failed",
            execution_time=2.0
        )

        assert result.success is False
        assert result.error_message == "Command failed"
        assert result.execution_time == 2.0

    def test_result_with_metrics(self):
        """Test result with performance metrics."""
        result = TaskResult(
            success=True,
            output="Result",
            metrics={
                "quality_score": 0.95,
                "lines_of_code": 150,
                "test_coverage": 0.87
            }
        )

        assert result.metrics["quality_score"] == 0.95
        assert result.metrics["lines_of_code"] == 150
