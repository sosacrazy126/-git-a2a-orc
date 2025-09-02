"""Git-based state management for task orchestration."""

import json
import logging
import uuid
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

import git
from git import Repo, GitCommandError

from ..config.settings import GitSettings

logger = logging.getLogger(__name__)


class GitStateManager:
    """Manages task state using Git as the single source of truth.

    Implements the Git integration requirements from the PRD:
    - Branch-per-task isolation
    - Commit-as-message pattern
    - Immutable task/result storage
    """

    def __init__(self, settings: GitSettings):
        self.settings = settings
        self.repo: Optional[Repo] = None
        self.working_dir: Optional[Path] = None

    async def initialize(self) -> None:
        """Initialize Git repository and working directory."""
        try:
            repo_path = Path(self.settings.repo_path or ".")

            if repo_path.exists() and (repo_path / ".git").exists():
                # Existing repository
                self.repo = Repo(repo_path)
                logger.info(f"Using existing Git repository at {repo_path}")
            else:
                # Initialize new repository
                self.repo = Repo.init(repo_path)
                # Create initial commit if empty
                if not self.repo.heads:
                    initial_file = repo_path / "README.md"
                    initial_file.write_text("# Git+A2A Orchestration Repository\n")
                    self.repo.index.add(["README.md"])
                    self.repo.index.commit("Initial commit")
                logger.info(f"Initialized new Git repository at {repo_path}")

            self.working_dir = repo_path

            # Ensure we're on the default branch
            if self.settings.default_branch not in [h.name for h in self.repo.heads]:
                self.repo.create_head(self.settings.default_branch)
            self.repo.heads[self.settings.default_branch].checkout()

        except Exception as e:
            logger.error(f"Failed to initialize Git repository: {e}")
            raise

    async def create_task_branch(self, task_id: str) -> str:
        """Create a new branch for task isolation.

        Returns the branch name.
        """
        branch_name = f"task/{task_id}"

        try:
            # Create branch from current HEAD
            new_branch = self.repo.create_head(branch_name)
            new_branch.checkout()

            logger.info(f"Created task branch: {branch_name}")
            return branch_name

        except GitCommandError as e:
            logger.error(f"Failed to create task branch {branch_name}: {e}")
            raise

    async def claim_task(self, task_sha: str, agent_id: str) -> bool:
        """Atomically claim a task by creating exclusive work branch.

        Returns True if claim successful, False if already claimed.
        """
        # Validate inputs
        if not task_sha or len(task_sha) < 7:
            raise ValueError(f"Invalid task SHA: {task_sha}")
        if not agent_id or '/' in agent_id or '..' in agent_id:
            raise ValueError(f"Invalid agent ID: {agent_id}")
        
        # Create branch name based on task SHA only for exclusivity
        # The branch name determines if a task is claimed
        work_branch = f"work/task-{task_sha[:8]}"

        try:
            # Try to create branch atomically - will fail if exists
            self.repo.create_head(work_branch)
            
            # Store agent info in branch description or commit message
            logger.info(f"Agent {agent_id} claimed task {task_sha} on branch {work_branch}")
            
            # Optionally, create a file recording which agent claimed it
            agent_file = self.working_dir / f".claim-{task_sha[:8]}"
            agent_file.write_text(agent_id)
            self.repo.index.add([str(agent_file.relative_to(self.working_dir))])
            self.repo.index.commit(f"Task {task_sha[:8]} claimed by {agent_id}")
            
            return True
            
        except (GitCommandError, OSError) as e:
            error_msg = str(e)
            if "already exist" in error_msg or "branch already exists" in error_msg.lower():
                logger.debug(f"Task {task_sha} already claimed (branch exists)")
                return False
            # Re-raise other errors
            logger.error(f"Failed to claim task {task_sha}: {e}")
            raise

    async def store_task(self, task_data: Dict[str, Any]) -> str:
        """Store task data as Git blob and return SHA.

        Uses Git's native blob storage for immutable task storage.
        """
        try:
            # Serialize task data
            task_json = json.dumps(task_data, indent=2, default=str)
            
            # Use git hash-object to create blob via subprocess for reliability
            result = subprocess.run(
                ['git', 'hash-object', '-w', '--stdin'],
                input=task_json.encode('utf-8'),
                capture_output=True,
                cwd=self.repo.working_dir
            )
            if result.returncode != 0:
                raise Exception(f"Failed to create blob: {result.stderr.decode()}")
            task_sha = result.stdout.decode().strip()
            
            # Optionally store reference for later retrieval
            # This creates a lightweight tag pointing to the blob
            task_id = task_data.get('id', task_sha[:8])
            try:
                self.repo.create_tag(f"task-blob/{task_id}", ref=task_sha)
            except GitCommandError:
                # Tag might already exist, which is fine
                pass

            logger.debug(f"Stored task as blob: {task_sha}")
            return task_sha

        except Exception as e:
            logger.error(f"Failed to store task: {e}")
            raise

    async def retrieve_task(self, task_sha: str) -> Dict[str, Any]:
        """Retrieve task data from Git blob by SHA.
        
        Args:
            task_sha: The SHA-1 hash of the task blob
            
        Returns:
            The task data dictionary
            
        Raises:
            KeyError: If the blob doesn't exist
        """
        try:
            # Use git cat-file to read the blob
            task_json = self.repo.git.cat_file('-p', task_sha)
            return json.loads(task_json)
            
        except GitCommandError as e:
            if "Not a valid object name" in str(e) or "bad file" in str(e).lower():
                raise KeyError(f"Task blob {task_sha} not found")
            logger.error(f"Failed to retrieve task {task_sha}: {e}")
            raise

    async def retrieve_task_by_id(self, task_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve task data by task ID using tag reference.
        
        Args:
            task_id: The task ID
            
        Returns:
            The task data dictionary or None if not found
        """
        try:
            # Try to find the tag
            tag_name = f"task-blob/{task_id}"
            task_sha = self.repo.git.rev_parse(tag_name)
            return await self.retrieve_task(task_sha)
        except (GitCommandError, KeyError):
            logger.debug(f"Task {task_id} not found")
            return None

    async def commit_artifact(
        self,
        branch_name: str,
        artifact: Any,
        message: Optional[str] = None
    ) -> str:
        """Commit artifact to specified branch.

        Returns commit SHA.
        """
        try:
            # Switch to branch
            branch = self.repo.heads[branch_name]
            branch.checkout()

            # Create artifact file
            artifact_path = f"artifacts/{uuid.uuid4()}.json"

            # Ensure artifacts directory exists
            artifact_file = self.working_dir / artifact_path
            artifact_file.parent.mkdir(parents=True, exist_ok=True)

            # Write artifact
            with open(artifact_file, 'w') as f:
                if isinstance(artifact, dict):
                    json.dump(artifact, f, indent=2, default=str)
                else:
                    f.write(str(artifact))

            # Stage and commit
            self.repo.index.add([artifact_path])

            commit_message = message or f"Artifact: {artifact_path}"
            commit = self.repo.index.commit(commit_message)

            logger.info(f"Committed artifact to {branch_name}: {commit.hexsha}")
            return commit.hexsha

        except Exception as e:
            logger.error(f"Failed to commit artifact to {branch_name}: {e}")
            raise

    async def merge_branches(
        self,
        source_branches: List[str],
        target_branch: str = None
    ) -> str:
        """Merge multiple branches using configured strategy.

        Returns merge commit SHA.
        """
        target = target_branch or self.settings.default_branch

        try:
            # Switch to target branch
            self.repo.heads[target].checkout()

            # Perform merge
            if len(source_branches) == 1:
                # Single branch merge
                merge_commit = self.repo.merge(source_branches[0])
            else:
                # Octopus merge for multiple branches
                merge_commit = self.repo.merge(source_branches)

            logger.info(f"Merged {len(source_branches)} branches into {target}")
            return merge_commit.hexsha

        except GitCommandError as e:
            logger.error(f"Merge failed: {e}")
            raise

    async def merge_branch(
        self,
        source_branch: str,
        target_branch: str = None,
        strategy: str = "recursive"
    ) -> str:
        """Merge single branch with configurable strategy."""
        target = target_branch or self.settings.default_branch

        try:
            # Switch to target
            self.repo.heads[target].checkout()

            # Configure merge strategy
            if strategy == "ours":
                # Keep current branch changes
                merge_result = self.repo.git.merge(source_branch, strategy="ours")
            elif strategy == "theirs":
                # Take source branch changes
                merge_result = self.repo.git.merge(source_branch, strategy="recursive", X="theirs")
            else:
                # Standard recursive merge
                merge_result = self.repo.merge(source_branch)

            logger.info(f"Merged {source_branch} into {target} using {strategy} strategy")
            return self.repo.head.commit.hexsha

        except GitCommandError as e:
            logger.error(f"Merge failed with strategy {strategy}: {e}")
            raise

    async def get_execution_graph(self) -> Dict[str, Any]:
        """Get execution graph from Git history."""
        try:
            # Get all branches
            branches = [head.name for head in self.repo.heads]

            # Get commit graph
            commits = []
            for branch_name in branches:
                branch = self.repo.heads[branch_name]
                for commit in self.repo.iter_commits(branch):
                    commits.append({
                        "sha": commit.hexsha,
                        "message": commit.message,
                        "author": commit.author.name,
                        "date": commit.date,
                        "branch": branch_name
                    })

            return {
                "branches": branches,
                "commits": commits,
                "head": self.repo.head.commit.hexsha
            }

        except Exception as e:
            logger.error(f"Failed to get execution graph: {e}")
            return {}

    async def cleanup_task_branch(self, task_id: str) -> None:
        """Clean up task branch after completion."""
        branch_name = f"task/{task_id}"

        try:
            if branch_name in [h.name for h in self.repo.heads]:
                # Delete branch
                self.repo.delete_head(branch_name, force=True)
                logger.info(f"Cleaned up task branch: {branch_name}")

        except GitCommandError as e:
            logger.warning(f"Failed to cleanup branch {branch_name}: {e}")

    def get_repo_status(self) -> Dict[str, Any]:
        """Get current repository status."""
        if not self.repo:
            return {"status": "not_initialized"}

        return {
            "status": "ready",
            "current_branch": self.repo.active_branch.name,
            "is_dirty": self.repo.is_dirty(),
            "untracked_files": len(self.repo.untracked_files),
            "ahead_behind": self.repo.git.rev_list("--count", "--left-right", "HEAD...origin/main").split()
            if "origin" in [r.name for r in self.repo.remotes] else None
        }


class GitOps:
    """High-level Git operations for the orchestration platform."""

    def __init__(self, git_manager: GitStateManager):
        self.git_manager = git_manager

    async def create_task_branch(self, task_id: str) -> str:
        """Create isolated branch for task."""
        return await self.git_manager.create_task_branch(task_id)

    async def commit_result(self, branch: str, result: Any, task_id: str) -> str:
        """Commit task result to branch."""
        message = f"Task {task_id} result"
        return await self.git_manager.commit_artifact(branch, result, message)

    async def merge_to_main(self, task_branch: str, strategy: str = "recursive") -> str:
        """Merge task branch to main branch."""
        return await self.git_manager.merge_branch(task_branch, strategy=strategy)

    async def get_task_history(self, task_id: str) -> List[Dict[str, Any]]:
        """Get commit history for a task."""
        graph = await self.git_manager.get_execution_graph()
        task_commits = []

        for commit in graph.get("commits", []):
            if f"task/{task_id}" in commit.get("branch", ""):
                task_commits.append(commit)

        return task_commits
