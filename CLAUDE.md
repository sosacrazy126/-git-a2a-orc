# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Build & Development Commands

### Core Development Commands
```bash
# Install (use uv for faster dependency resolution)
uv install
uv pip install -e .[dev]

# Or traditional pip
pip install -e .[dev]

# Run tests
pytest                                    # All tests
pytest tests/unit/ -v                    # Unit tests only
pytest tests/integration/ -v             # Integration tests
pytest tests/e2e/ -v                     # End-to-end tests
pytest --cov=src/git_a2a --cov-report=html  # With coverage

# Run specific test file
pytest tests/unit/test_agent.py -v
pytest tests/unit/test_agent.py::TestAgentClass::test_specific_method -v

# Code quality
black src/ tests/                        # Format code
isort src/ tests/                        # Sort imports
flake8 src/git_a2a tests                # Lint
mypy src/git_a2a                        # Type checking

# Quick quality check (run all)
make quality                             # Runs lint, type-check, and test-cov

# Development workflow helpers
make dev-setup                           # Complete dev environment setup
make ci                                  # Simulate CI pipeline locally
make clean                               # Clean build artifacts
```

### CLI Commands
```bash
# Main orchestrator CLI
git-a2a init                             # Initialize new project
git-a2a orchestrate "task description"  # Run orchestration
git-a2a status                          # Check task status
git-a2a agents                          # List available agents
git-a2a config                          # Show configuration
```

## Architecture Overview

### Core Orchestration Flow
The platform uses a layered architecture where Git provides distributed state management and A2A handles agent communication:

```
src/git_a2a/
├── core/                    # Orchestration engine
│   ├── orchestrator.py     # Main coordinator (GitStateManager + A2AClient)
│   ├── task.py            # Task lifecycle (SUBMITTED→WORKING→COMPLETED)
│   └── agent.py           # Agent capabilities and cards
├── git_integration/        # Git as distributed state store
│   └── manager.py         # Branch creation, commits, merges
├── a2a/                   # Agent-to-Agent protocol
│   ├── client.py         # WebSocket/SSE communication
│   └── protocol.py       # Message definitions
├── agents/               # Agent implementations
│   ├── registry.py      # Agent discovery and registration
│   ├── factory.py       # Agent instantiation
│   └── qodo_adapter.py  # Qodo CLI integration example
└── cli/                 # User interface
    └── main.py         # Click-based CLI
```

### Key Architectural Patterns

1. **Git Branches as Task Isolation**: Each task gets a `task/<uuid>` branch for parallel exploration
2. **Commits as Messages**: Agent outputs are stored as signed Git commits
3. **Merge Strategies as Consensus**: Different merge strategies (`first_valid`, `combine_all`, `quality_weighted`) determine final results
4. **A2A for Discovery**: Agent Cards in `agents/` directory define capabilities
5. **Async Task Queue**: Orchestrator uses `asyncio.Queue` for task processing with configurable parallelism

### Agent Integration Points

Agents are integrated through three modes:
- **CLI Mode**: Subprocess execution with `--ci --silent` flags (e.g., Qodo)
- **API Mode**: HTTP/REST with JWT authentication (e.g., Claude Code)
- **Container Mode**: Docker execution with volume mounts

The `AgentFactory` in `src/git_a2a/agents/factory.py` handles instantiation based on agent type.

## Code Style & Conventions

### Python Standards
- **Formatting**: Black with 88-char line length
- **Imports**: isort with black profile
- **Type Hints**: Required for all public functions (mypy strict mode)
- **Docstrings**: Google/NumPy format for all public APIs

### Error Handling Pattern
```python
# Use structured logging with correlation IDs
logger = logging.getLogger(__name__)

try:
    result = await agent.execute_task(task)
except AgentTimeoutError as e:
    logger.error(f"Agent timeout: {e}", extra={"task_id": task.id})
    # Circuit breaker logic
except Exception as e:
    logger.exception(f"Unexpected error", extra={"task_id": task.id})
    # Fallback to next agent
```

### Async/Await Convention
All orchestration operations are async to support parallel agent execution:
```python
async def orchestrate_task(self, task: Task) -> TaskResult:
    # Always use asyncio for I/O operations
    branches = await asyncio.gather(*[
        self.git_manager.create_branch(agent_id) 
        for agent_id in selected_agents
    ])
```

## Testing Philosophy

### Test Structure
- **Unit Tests** (`tests/unit/`): Test individual components with mocked dependencies
- **Integration Tests** (`tests/integration/`): Test component interactions with real Git repos
- **E2E Tests** (`tests/e2e/`): Full workflow validation with actual agents

### Running Tests for Development
```bash
# Quick test during development (specific test)
pytest tests/unit/test_orchestrator.py::test_task_creation -v

# Test with live output
pytest -s tests/integration/

# Test with debugging
pytest --pdb tests/unit/test_agent.py  # Drop into debugger on failure
```

## Current Development Focus

The project is transitioning from scaffold to MVP. Priority areas from TODO.md:

1. **Agent Execution Protocols** (Priority 1): Implementing subprocess management for CLI agents
2. **REST API Endpoints** (Priority 2): FastAPI setup for `/orchestrate`, `/tasks`, `/agents`
3. **E2E Test Suite** (Priority 3): Full pipeline validation

Key files to understand for current work:
- `src/git_a2a/agents/qodo_adapter.py` - Template for CLI agent integration
- `src/git_a2a/core/orchestrator.py` - Main orchestration logic
- `src/git_a2a/git_integration/manager.py` - Git state management

## Configuration

The platform uses Pydantic settings with environment variable support:

```python
# Environment variables (prefix: GITA2A_)
export GITA2A_A2A_API_KEY="your-key"
export GITA2A_A2A_JWT_SECRET="your-secret"
export GITA2A_LOGGING_LEVEL="INFO"

# Or use orchestrator.yaml configuration file
```

Configuration hierarchy: Environment vars > Config file > Defaults

## Security Considerations

- Agent execution happens in subprocess/container isolation
- JWT authentication for API agents
- Git commits should be signed (GPG/SSH)
- Secrets via environment variables, never in code
- Circuit breakers prevent runaway agent costs