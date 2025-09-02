# Git+A2A Multi-Agent CLI Orchestration Platform

[![CI](https://github.com/your-org/git-a2a-orchestrator/actions/workflows/ci.yml/badge.svg)](https://github.com/your-org/git-a2a-orchestrator/actions/workflows/ci.yml)
[![Coverage](https://codecov.io/gh/your-org/git-a2a-orchestrator/branch/main/graph/badge.svg)](https://codecov.io/gh/your-org/git-a2a-orchestrator)
[![PyPI](https://img.shields.io/pypi/v/git-a2a-orchestrator)](https://pypi.org/project/git-a2a-orchestrator/)
[![License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python Version](https://img.shields.io/badge/python-3.9+-blue.svg)](pyproject.toml)

A distributed orchestration platform that enables CLI-based AI agents to collaborate using Git as the state store and A2A as the communication protocol.

## 🚀 Features

- **Git-Native State Management**: Uses Git commits, branches, and merges for distributed task orchestration
- **A2A Protocol Integration**: Agent-to-Agent communication with JWT authentication and health monitoring
- **Multi-Agent Coordination**: Parallel task execution with configurable merge strategies
- **CLI-First Design**: Simple command-line interface for task orchestration
- **Extensible Agent Framework**: Support for CLI, API, and container-based agents
- **Production Ready**: Circuit breakers, health monitoring, and comprehensive logging

## 📋 Table of Contents

- [Quick Start](#quick-start)
- [Installation](#installation)
- [Configuration](#configuration)
- [Usage](#usage)
- [Architecture](#architecture)
- [Supported Agents](#supported-agents)
- [Development](#development)
- [API Reference](#api-reference)
- [Contributing](#contributing)
- [License](#license)

## 🚀 Quick Start

### 1. Initialize Project

```bash
# Install the platform
pip install git-a2a-orchestrator

# Initialize a new project
git-a2a init

# This creates:
# - orchestrator.yaml (configuration)
# - agents/ (agent card directory)
# - workflows/ (workflow definitions)
```

### 2. Configure Agents

Edit `orchestrator.yaml`:

```yaml
git:
  repo_path: "."
  default_branch: main

a2a:
  registry_url: "https://registry.a2a.dev"
  api_key: "your-api-key"
  jwt_secret: "your-jwt-secret"

agents:
  registry:
    - id: claude-code
      name: "Claude Code"
      type: api
      capabilities: ["generate", "architecture"]
      api_endpoint: "https://api.anthropic.com/v1/messages"
      auth_token: "your-anthropic-key"

    - id: qodo-cli
      name: "Qodo CLI"
      type: cli
      capabilities: ["test", "review"]
      command: "qodo"

orchestration:
  max_parallel_tasks: 5
  default_strategy: first_valid
  task_timeout: 1800
```

### 3. Run Your First Task

```bash
# Orchestrate a task
git-a2a orchestrate "Build a REST API for user management with JWT authentication"

# Check status
git-a2a status

# List available agents
git-a2a agents
```

## 📦 Installation

### From PyPI

```bash
pip install git-a2a-orchestrator
```

### From Source

```bash
git clone https://github.com/your-org/git-a2a-orchestrator.git
cd git-a2a-orchestrator

# Using uv (recommended)
uv install
uv pip install -e .[dev]

# Or using pip
pip install -e .[dev]
```

### Docker

```bash
docker run -v $(pwd):/workspace \
  -e GITA2A_A2A_API_KEY=your-key \
  git-a2a-orchestrator orchestrate "your task"
```

## ⚙️ Configuration

### Environment Variables

```bash
export GITA2A_A2A_API_KEY="your-api-key"
export GITA2A_A2A_JWT_SECRET="your-jwt-secret"
export GITA2A_LOGGING_LEVEL="INFO"
```

### Configuration File

The `orchestrator.yaml` file supports:

- **Git Settings**: Repository path, branch configuration, SSH keys
- **A2A Settings**: Registry URL, authentication, timeouts
- **Agent Registry**: Agent definitions with capabilities and endpoints
- **Orchestration**: Parallelism, strategies, timeouts, budgets

See [configuration schema](docs/configuration.md) for complete reference.

## 🎯 Usage

### Basic Commands

```bash
# Initialize project
git-a2a init

# Orchestrate tasks
git-a2a orchestrate "Implement user authentication system"
git-a2a orchestrate "Write comprehensive tests" --agents qodo-cli
git-a2a orchestrate "Design database schema" --strategy quality_weighted

# Monitor tasks
git-a2a status                    # List all tasks
git-a2a status task-abc-123       # Specific task status
git-a2a status --all             # Include completed tasks

# Manage agents
git-a2a agents                    # List registered agents
git-a2a agents --json            # JSON output
git-a2a run-agent qodo-cli "run tests"  # Direct agent execution

# Task management
git-a2a cancel task-abc-123      # Cancel running task
git-a2a config                   # Show configuration
```

### Advanced Usage

#### Async Execution
```bash
# Run task asynchronously
git-a2a orchestrate "Complex refactoring" --async

# Check completion later
git-a2a status
```

#### Custom Strategies
```bash
# Use different merge strategies
git-a2a orchestrate "API design" --strategy combine_all
git-a2a orchestrate "Code review" --strategy quality_weighted
```

#### Agent Selection
```bash
# Specify exact agents
git-a2a orchestrate "Feature implementation" --agents claude-code qodo-cli

# Let system choose based on capabilities
git-a2a orchestrate "Security audit"  # Uses security-capable agents
```

## 🏗️ Architecture

### Core Components

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Orchestrator  │────│   Agent Layer   │────│   A2A Client    │
│                 │    │                 │    │                 │
│ • Task Queue    │    │ • Agent Registry│    │ • Protocol v0.2 │
│ • State Mgmt    │    │ • Health Monitor│    │ • JWT Auth      │
│ • Merge Logic   │    │ • Load Balance │    │ • WebSocket     │
└─────────────────┘    └─────────────────┘    └─────────────────┘
         │                       │                       │
         └───────────────────────┼───────────────────────┘
                                 │
                    ┌─────────────────┐
                    │  Git State     │
                    │  Management    │
                    │                │
                    │ • Commits      │
                    │ • Branches     │
                    │ • Merges       │
                    │ • Audit Trail  │
                    └─────────────────┘
```

### Data Flow

1. **Task Submission**: User submits task via CLI
2. **Agent Discovery**: Find capable agents via A2A registry
3. **Task Branching**: Create Git branch for task isolation
4. **Parallel Execution**: Distribute work across agents
5. **Result Merging**: Apply merge strategy and commit results
6. **Branch Merge**: Merge completed work to main branch

## 🤖 Supported Agents

### Official Agents

| Agent | Type | Capabilities | Status |
|-------|------|-------------|---------|
| Claude Code | API | generate, architecture | ✅ Ready |
| Qodo CLI | CLI | test, review | ✅ Ready |
| Auggie | CLI | security, review | 🚧 Planned |
| Gemini CLI | API | architecture, generate | 🚧 Planned |

### Custom Agents

Create your own agents by implementing the AgentCard interface:

```python
from git_a2a.core.agent import AgentCard, AgentType, AgentCapabilities

custom_agent = AgentCard(
    id="my-custom-agent",
    name="My Custom Agent",
    type=AgentType.CLI,
    capabilities=[AgentCapabilities.GENERATE],
    endpoints={
        "execute": "cli://my-command",
        "health": "cli://my-command --health"
    }
)
```

## 🛠️ Development

### Setup Development Environment

```bash
# Clone repository
git clone https://github.com/your-org/git-a2a-orchestrator.git
cd git-a2a-orchestrator

# Using uv (recommended)
uv install
uv pip install -e .[dev]
uv run pre-commit install

# Or using pip
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -e .[dev]
pre-commit install

# Run tests
uv run pytest  # or: pytest
```

### Repository Structure

```
├── src/git_a2a/           # Main package
│   ├── core/             # Core orchestration logic
│   ├── agents/           # Agent implementations
│   ├── git_integration/  # Git state management
│   ├── a2a/             # A2A protocol client
│   ├── config/          # Configuration management
│   └── cli/             # Command-line interface
├── tests/               # Test suite
├── examples/            # Example configurations
├── docs/               # Documentation
├── scripts/            # Utility scripts
└── TODO.md             # Development roadmap
```

### Project Structure

```
src/git_a2a/
├── core/              # Core orchestration logic
│   ├── task.py       # Task model and lifecycle
│   ├── agent.py      # Agent model and capabilities
│   └── orchestrator.py # Main orchestrator
├── git_integration/   # Git state management
│   ├── manager.py    # GitStateManager & GitOps
│   └── __init__.py
├── a2a/              # A2A protocol client
│   ├── client.py     # A2A communication
│   ├── protocol.py   # Message definitions
│   └── __init__.py
├── agents/           # Agent management
│   ├── registry.py   # Agent discovery & registration
│   ├── factory.py    # Agent creation utilities
│   └── manager.py    # Agent lifecycle & health
├── config/           # Configuration management
│   └── settings.py   # Pydantic settings models
└── cli/              # Command-line interface
    └── main.py       # CLI commands

tests/
├── unit/             # Unit tests
├── integration/      # Integration tests
└── e2e/             # End-to-end tests

docs/                 # Documentation
examples/            # Example configurations
scripts/             # Utility scripts
```

### Running Tests

```bash
# Run all tests
pytest

# Run specific test categories
pytest tests/unit/ -v
pytest tests/integration/ -v --cov=src/git_a2a

# Run with coverage
pytest --cov=src/git_a2a --cov-report=html

# Run type checking
mypy src/git_a2a
```

### Adding New Agents

1. **Define Agent Card**: Create JSON agent card in `agents/` directory
2. **Implement Protocol**: Add agent-specific protocol handling
3. **Add Factory Method**: Extend `AgentFactory` with creation method
4. **Update Configuration**: Add agent to default configuration
5. **Add Tests**: Create unit and integration tests

## 📚 API Reference

### Python API

```python
from git_a2a import Orchestrator
from git_a2a.config import Settings

# Initialize
settings = Settings.from_env()
orchestrator = Orchestrator(settings)

# Start orchestrator
await orchestrator.start()

# Orchestrate task
task_id = await orchestrator.orchestrate_task(
    title="API Development",
    description="Build REST API with authentication",
    agent_ids=["claude-code", "qodo-cli"],
    capabilities=["generate", "test"],
    strategy="parallel"
)

# Monitor progress
task = await orchestrator.get_task_status(task_id)

# Cleanup
await orchestrator.stop()
```

### REST API

The platform also exposes a REST API for integration:

```bash
# Start API server
git-a2a api --port 8080

# Orchestrate via REST
curl -X POST http://localhost:8080/orchestrate \
  -H "Content-Type: application/json" \
  -d '{
    "task": "Implement user registration",
    "agents": ["claude-code"],
    "strategy": "first_valid"
  }'
```

## 🤝 Contributing

We welcome contributions! Please see our [Contributing Guide](CONTRIBUTING.md) for details.

### Development Workflow

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/your-feature`
3. Make your changes with tests
4. Run the test suite: `pytest`
5. Submit a pull request

### Code Standards

- **Black**: Code formatting
- **isort**: Import sorting
- **flake8**: Linting
- **mypy**: Type checking
- **pytest**: Testing with >80% coverage

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🙏 Acknowledgments

- A2A Protocol community for the agent communication standard
- Git community for the distributed version control foundation
- All contributors and early adopters

## 📞 Support

- **Issues**: [GitHub Issues](https://github.com/your-org/git-a2a-orchestrator/issues)
- **Discussions**: [GitHub Discussions](https://github.com/your-org/git-a2a-orchestrator/discussions)
- **Documentation**: [Full Docs](https://git-a2a-orchestrator.dev)

---

## 📋 Project Status & Roadmap

### Current Status
- ✅ **Scaffold Complete**: Full architecture implemented
- 🚧 **MVP Development**: Agent execution protocols in progress
- 📋 **Roadmap**: See [TODO.md](TODO.md) for detailed development plan

### Development Phases

**Phase 1 (Current): Core Functionality**
- 🔄 Agent Execution Protocols (CLI, API, Container)
- 🔄 REST API Endpoints
- 🔄 End-to-End Test Suite

**Phase 2: Production Infrastructure**
- ⏳ Docker & Deployment
- ⏳ Security Implementation
- ⏳ Monitoring & Observability

**Phase 3: Ecosystem & Examples**
- ⏳ Documentation Site
- ⏳ Performance Optimization
- ⏳ Community Examples

### Quick Start Checklist
- [ ] Clone repository
- [ ] Run `uv install && uv pip install -e .[dev]`
- [ ] Test basic setup: `python test_basic.py`
- [ ] Configure agents in `orchestrator.yaml`
- [ ] Run first orchestration: `git-a2a orchestrate "your task"`

---

**Ready to revolutionize AI agent collaboration?** 🚀

Start with `git-a2a init` and join the future of distributed AI orchestration!
#   - g i t - a 2 a - o r c  
 # -git-a2a-orc
