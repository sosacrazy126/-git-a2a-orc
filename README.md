# Git+A2A Orchestrator

A powerful multi-agent orchestration platform that coordinates AI agents to work together on complex tasks.

## What It Does

This platform allows multiple AI agents to collaborate on your projects. Think of it as a conductor for an orchestra of AI assistants - each with their own specialties, working together to complete your tasks.

## Key Benefits

- **Smart Task Distribution**: Automatically assigns work to the right AI agents based on their capabilities
- **Parallel Processing**: Multiple agents can work on different parts of your task simultaneously
- **Version Control Built-In**: Every action is tracked through Git, providing complete history and rollback capabilities
- **Simple Commands**: Just describe what you want done - the system handles the complexity

## Getting Started

### Installation

```bash
# Install the platform
pip install git-a2a-orchestrator

# Or install from source
git clone https://github.com/sosacrazy126/-git-a2a-orc.git
cd -git-a2a-orc
pip install -e .
```

### Basic Usage

```bash
# Initialize your project
git-a2a init

# Ask agents to complete a task
git-a2a orchestrate "Build a user authentication system"

# Check progress
git-a2a status

# See available agents
git-a2a agents
```

## Example Tasks You Can Run

- "Create a REST API with authentication"
- "Write comprehensive tests for this codebase"
- "Refactor this code for better performance"
- "Design a database schema for an e-commerce site"
- "Review code for security vulnerabilities"

## How It Works

1. **You describe a task** in plain language
2. **The platform finds the right agents** for the job
3. **Agents work in parallel** on different aspects
4. **Results are merged** intelligently
5. **You get the final output** with full history

## Available Agents

| Agent | What It Does |
|-------|-------------|
| Claude Code | Generates code and system architecture |
| Qodo CLI | Creates tests and reviews code quality |
| More agents | Coming soon... |

## Configuration

Create an `orchestrator.yaml` file to customize settings:

```yaml
agents:
  registry:
    - id: claude-code
      name: "Claude Code"
      capabilities: ["generate", "architecture"]
    
    - id: qodo-cli
      name: "Qodo CLI"
      capabilities: ["test", "review"]

orchestration:
  max_parallel_tasks: 5
  task_timeout: 1800
```

## Common Commands

```bash
# Run a task
git-a2a orchestrate "Your task description"

# Run with specific agents
git-a2a orchestrate "Write tests" --agents qodo-cli

# Check task status
git-a2a status

# Cancel a running task
git-a2a cancel task-id

# View configuration
git-a2a config
```

## Requirements

- Python 3.9 or higher
- Git installed on your system
- API keys for any agents you want to use (optional)

## Support

- **Issues**: [GitHub Issues](https://github.com/sosacrazy126/-git-a2a-orc/issues)
- **Documentation**: Full documentation coming soon

## License

MIT License - feel free to use this in your projects!

---

**Ready to orchestrate AI agents?** Start with `git-a2a init` and describe what you want to build!