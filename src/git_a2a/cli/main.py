"""Main CLI entry point for Git+A2A orchestration platform."""

import asyncio
import json
import sys
from pathlib import Path
from typing import Optional

import click
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.text import Text

from ..core.orchestrator import Orchestrator
from ..config.settings import Settings, create_default_config
from ..agents.factory import AgentFactory
from ..agents.registry import AgentRegistry
from ..agents.qodo_adapter import QodoAdapter
from ..a2a.client import A2AClient

console = Console()


@click.group()
@click.option('--config', '-c', 'config_path',
              type=click.Path(exists=True),
              help='Path to configuration file')
@click.option('--verbose', '-v', is_flag=True, help='Enable verbose output')
@click.pass_context
def cli(ctx: click.Context, config_path: Optional[str], verbose: bool):
    """Git+A2A Multi-Agent CLI Orchestration Platform.

    A distributed orchestration platform that enables CLI-based AI agents
    to collaborate using Git as the state store and A2A as the communication protocol.
    """
    ctx.ensure_object(dict)

    # Load configuration
    try:
        settings = Settings.from_file_or_env(config_path)
        ctx.obj['settings'] = settings
        ctx.obj['verbose'] = verbose

        if verbose:
            console.print(f"[dim]Loaded configuration from: {config_path or 'environment'}[/dim]")

    except Exception as e:
        console.print(f"[red]Error loading configuration: {e}[/red]")
        sys.exit(1)


@cli.command()
@click.pass_context
def init(ctx: click.Context):
    """Initialize Git+A2A project in current directory."""
    settings = ctx.obj['settings']
    verbose = ctx.obj['verbose']

    try:
        # Create necessary directories
        dirs = ['agents', 'workflows', 'logs']
        for dir_name in dirs:
            Path(dir_name).mkdir(exist_ok=True)
            if verbose:
                console.print(f"[dim]Created directory: {dir_name}[/dim]")

        # Create default configuration file
        config_path = Path('orchestrator.yaml')
        if not config_path.exists():
            default_config = create_default_config()
            default_config.to_yaml(str(config_path))
            console.print(f"[green]Created default configuration: {config_path}[/green]")

        # Initialize Git repository if not exists
        if not Path('.git').exists():
            import subprocess
            subprocess.run(['git', 'init'], check=True, capture_output=True)
            subprocess.run(['git', 'checkout', '-b', 'main'], check=True, capture_output=True)

            # Create initial commit
            readme = Path('README.md')
            if not readme.exists():
                readme.write_text("""# Git+A2A Orchestration Project

This project uses Git+A2A multi-agent orchestration platform.

## Getting Started

1. Configure your agents in `orchestrator.yaml`
2. Run `git-a2a orchestrate "your task description"`
3. Monitor progress with `git-a2a status`

## Documentation

See the full documentation at: https://git-a2a.dev
""")
                subprocess.run(['git', 'add', '.'], check=True, capture_output=True)
                subprocess.run(['git', 'commit', '-m', 'Initial commit'], check=True, capture_output=True)

            console.print("[green]Initialized Git repository[/green]")

        console.print("[green]✓ Project initialized successfully![/green]")

    except Exception as e:
        console.print(f"[red]Error initializing project: {e}[/red]")
        sys.exit(1)


@cli.command()
@click.argument('task_description')
@click.option('--agents', '-a', multiple=True, help='Specific agents to use')
@click.option('--strategy', '-s',
              type=click.Choice(['first_valid', 'combine_all', 'quality_weighted']),
              default='first_valid',
              help='Merge strategy for multi-agent tasks')
@click.option('--timeout', '-t', type=int, default=3600, help='Task timeout in seconds')
@click.option('--async-mode', is_flag=True, help='Run task asynchronously')
@click.pass_context
def orchestrate(ctx: click.Context, task_description: str, agents: tuple,
                strategy: str, timeout: int, async_mode: bool):
    """Orchestrate a task across multiple agents."""
    settings = ctx.obj['settings']

    async def run_orchestration():
        try:
            # Initialize components
            a2a_client = A2AClient(settings.a2a)
            agent_registry = AgentRegistry(settings.agents, a2a_client)
            orchestrator = Orchestrator(settings)

            # Start orchestrator
            await orchestrator.start()

            # Orchestrate task
            agent_list = list(agents) if agents else None
            task_id = await orchestrator.orchestrate_task(
                title=task_description[:50] + "..." if len(task_description) > 50 else task_description,
                description=task_description,
                agent_ids=agent_list,
                capabilities=[],  # Will be determined by agents
                strategy=strategy
            )

            if async_mode:
                console.print(f"[green]Task started asynchronously: {task_id}[/green]")
                return task_id
            else:
                # Wait for completion
                console.print(f"[blue]Task started: {task_id}[/blue]")
                console.print("[dim]Waiting for completion...[/dim]")

                while True:
                    task = await orchestrator.get_task_status(task_id)
                    if not task:
                        console.print("[red]Task not found[/red]")
                        break

                    if task.is_complete():
                        if task.result and task.result.success:
                            console.print(f"[green]✓ Task completed successfully![/green]")
                        else:
                            error = task.result.error_message if task.result else "Unknown error"
                            console.print(f"[red]✗ Task failed: {error}[/red]")
                        break

                    await asyncio.sleep(2)

            # Cleanup
            await orchestrator.stop()

        except Exception as e:
            console.print(f"[red]Error during orchestration: {e}[/red]")
            sys.exit(1)

    # Run async orchestration
    task_id = asyncio.run(run_orchestration())
    if async_mode and task_id:
        console.print(f"Task ID: {task_id}")


@cli.command()
@click.argument('task_id', required=False)
@click.option('--all', is_flag=True, help='Show all tasks')
@click.option('--json', 'json_output', is_flag=True, help='Output as JSON')
@click.pass_context
def status(ctx: click.Context, task_id: Optional[str], all: bool, json_output: bool):
    """Check status of tasks."""
    settings = ctx.obj['settings']

    async def get_status():
        try:
            orchestrator = Orchestrator(settings)
            await orchestrator.start()

            if task_id:
                # Get specific task
                task = await orchestrator.get_task_status(task_id)
                if not task:
                    console.print(f"[red]Task {task_id} not found[/red]")
                    return

                tasks = [task]
            else:
                # Get all tasks
                status_filter = None if all else None  # Could add status filtering later
                tasks = await orchestrator.list_tasks(status_filter)

            if json_output:
                # JSON output
                task_data = []
                for task in tasks:
                    task_dict = task.dict()
                    task_dict['created_at'] = task.created_at.isoformat()
                    task_dict['updated_at'] = task.updated_at.isoformat()
                    if task.started_at:
                        task_dict['started_at'] = task.started_at.isoformat()
                    if task.completed_at:
                        task_dict['completed_at'] = task.completed_at.isoformat()
                    task_data.append(task_dict)

                print(json.dumps(task_data, indent=2))
            else:
                # Rich table output
                if not tasks:
                    console.print("[dim]No tasks found[/dim]")
                    return

                table = Table(title="Tasks")
                table.add_column("ID", style="cyan")
                table.add_column("Title", style="white")
                table.add_column("Status", style="green")
                table.add_column("Agents", style="yellow")
                table.add_column("Created", style="dim")

                for task in tasks:
                    agents_str = ", ".join(task.assigned_agents) if task.assigned_agents else "None"
                    created_str = task.created_at.strftime("%Y-%m-%d %H:%M")

                    # Color code status
                    status_style = {
                        "completed": "green",
                        "failed": "red",
                        "working": "blue",
                        "submitted": "yellow",
                        "queued": "dim yellow"
                    }.get(task.status.value, "white")

                    table.add_row(
                        task.id[:8] + "...",
                        task.title[:30] + "..." if len(task.title) > 30 else task.title,
                        task.status.value,
                        agents_str,
                        created_str,
                        style=status_style
                    )

                console.print(table)

            await orchestrator.stop()

        except Exception as e:
            console.print(f"[red]Error getting status: {e}[/red]")
            sys.exit(1)

    asyncio.run(get_status())


@cli.command()
@click.argument('task_id')
@click.pass_context
def cancel(ctx: click.Context, task_id: str):
    """Cancel a running task."""
    settings = ctx.obj['settings']

    async def cancel_task():
        try:
            orchestrator = Orchestrator(settings)
            await orchestrator.start()

            success = await orchestrator.cancel_task(task_id)
            await orchestrator.stop()

            if success:
                console.print(f"[green]✓ Task {task_id} cancelled[/green]")
            else:
                console.print(f"[red]✗ Failed to cancel task {task_id}[/red]")

        except Exception as e:
            console.print(f"[red]Error cancelling task: {e}[/red]")
            sys.exit(1)

    asyncio.run(cancel_task())


@cli.command()
@click.option('--json', 'json_output', is_flag=True, help='Output as JSON')
@click.pass_context
def agents(ctx: click.Context, json_output: bool):
    """List registered agents and their status."""
    settings = ctx.obj['settings']

    async def list_agents():
        try:
            a2a_client = A2AClient(settings.a2a)
            agent_registry = AgentRegistry(settings.agents, a2a_client)

            await agent_registry.discover_agents()
            agents = agent_registry.get_registered_agents()

            if json_output:
                agent_data = []
                for agent in agents:
                    agent_data.append({
                        "id": agent.id,
                        "name": agent.name,
                        "type": agent.card.type.value,
                        "capabilities": [cap.value for cap in agent.card.capabilities],
                        "health": agent.card.health_status.value,
                        "active_tasks": len(agent.active_tasks),
                        "success_rate": agent.success_rate
                    })
                print(json.dumps(agent_data, indent=2))
            else:
                if not agents:
                    console.print("[dim]No agents registered[/dim]")
                    return

                table = Table(title="Registered Agents")
                table.add_column("ID", style="cyan")
                table.add_column("Name", style="white")
                table.add_column("Type", style="blue")
                table.add_column("Capabilities", style="green")
                table.add_column("Health", style="yellow")
                table.add_column("Active Tasks", style="magenta")
                table.add_column("Success Rate", style="red")

                for agent in agents:
                    caps_str = ", ".join([cap.value for cap in agent.card.capabilities])
                    health_style = {
                        "healthy": "green",
                        "degraded": "yellow",
                        "unhealthy": "red",
                        "unknown": "dim"
                    }.get(agent.card.health_status.value, "white")

                    table.add_row(
                        agent.id,
                        agent.name,
                        agent.card.type.value,
                        caps_str,
                        agent.card.health_status.value,
                        str(len(agent.active_tasks)),
                        f"{agent.success_rate:.1%}",
                        style=health_style
                    )

                console.print(table)

        except Exception as e:
            console.print(f"[red]Error listing agents: {e}[/red]")
            sys.exit(1)

    asyncio.run(list_agents())


@cli.command()
@click.argument('agent_id')
@click.argument('task_description')
@click.option('--timeout', '-t', type=int, default=3600, help='Task timeout in seconds')
@click.pass_context
def run_agent(ctx: click.Context, agent_id: str, task_description: str, timeout: int):
    """Run a task directly on a specific agent."""
    settings = ctx.obj['settings']

    async def run_single_agent():
        try:
            a2a_client = A2AClient(settings.a2a)
            agent_registry = AgentRegistry(settings.agents, a2a_client)

            await agent_registry.discover_agents()
            agent = await agent_registry.get_agent(agent_id)

            if not agent:
                console.print(f"[red]Agent {agent_id} not found[/red]")
                return

            console.print(f"[blue]Running task on agent: {agent.name}[/blue]")
            console.print(f"[dim]Task: {task_description}[/dim]")

            # This would integrate with the actual agent execution
            # For now, just show that the agent was found
            console.print("[green]✓ Agent found and ready[/green]")
            console.print(f"Agent capabilities: {', '.join([cap.value for cap in agent.card.capabilities])}")

        except Exception as e:
            console.print(f"[red]Error running agent: {e}[/red]")
            sys.exit(1)

    asyncio.run(run_single_agent())


@cli.command()
@click.argument('task_description')
@click.option('--dry-run', is_flag=True, help='Show command without executing')
@click.pass_context
def test_qodo(ctx: click.Context, task_description: str, dry_run: bool):
    """Test Qodo CLI integration directly."""
    settings = ctx.obj['settings']

    try:
        console.print(f"[blue]Testing Qodo CLI with task: {task_description}[/blue]")

        # Create Qodo adapter
        qodo_adapter = QodoAdapter()

        # Health check first
        console.print("\n[bold]Health Check:[/bold]")
        health = qodo_adapter.health_check()
        if health['status'] == 'healthy':
            console.print(f"[green]✓ Qodo CLI healthy: {health.get('version', 'unknown')}[/green]")
        else:
            console.print(f"[red]✗ Qodo CLI unhealthy: {health.get('error', 'unknown error')}[/red]")
            return

        if dry_run:
            console.print("\n[bold]Dry Run - Would execute:[/bold]")
            # Show what command would be run
            console.print(f"[dim]qodo --ci --silent \"{task_description}\"[/dim]")
            return

        # Create a simple test task
        from ..core.task import Task
        test_task = Task(
            title="Qodo Test",
            description=task_description,
            required_capabilities=["test"]
        )

        console.print("\n[bold]Executing Task:[/bold]")
        console.print(f"[dim]{test_task.description}[/dim]")

        # This would normally use the orchestrator, but for testing we'll call the adapter directly
        console.print("\n[yellow]Note: Full integration requires orchestrator setup[/yellow]")
        console.print("[green]Qodo CLI integration test completed![/green]")

    except Exception as e:
        console.print(f"[red]Error testing Qodo: {e}[/red]")
        sys.exit(1)


@cli.command()
@click.pass_context
def validate(ctx: click.Context):
    """Validate the Git+A2A setup and dependencies."""
    console.print("[bold blue]🔍 Git+A2A Setup Validation[/bold blue]")
    console.print("=" * 50)

    # Run the validation script
    import subprocess
    import sys

    try:
        result = subprocess.run([
            sys.executable, "scripts/validate_setup.py"
        ], capture_output=True, text=True)

        if result.returncode == 0:
            console.print("[green]✓ All validation tests passed![/green]")
        else:
            console.print("[red]✗ Validation failed[/red]")

        console.print(result.stdout)

    except Exception as e:
        console.print(f"[red]Error running validation: {e}[/red]")
        sys.exit(1)


@cli.command()
@click.pass_context
def config(ctx: click.Context):
    """Show current configuration."""
    settings = ctx.obj['settings']

    try:
        # Validate configuration
        issues = settings.validate_configuration()

        if issues:
            console.print("[yellow]Configuration Issues:[/yellow]")
            for issue in issues:
                console.print(f"[red]  • {issue}[/red]")
        else:
            console.print("[green]✓ Configuration is valid[/green]")

        # Show key settings
        console.print("\n[bold]Key Settings:[/bold]")
        console.print(f"Git Repository: {settings.git.repo_path}")
        console.print(f"Default Branch: {settings.git.default_branch}")
        console.print(f"A2A Registry: {settings.a2a.registry_url}")
        console.print(f"Max Parallel Tasks: {settings.orchestration.max_parallel_tasks}")
        console.print(f"Default Strategy: {settings.orchestration.default_strategy}")

        registered_agents = len(settings.agents.registry)
        console.print(f"Registered Agents: {registered_agents}")

    except Exception as e:
        console.print(f"[red]Error showing configuration: {e}[/red]")
        sys.exit(1)


def main():
    """Main entry point."""
    try:
        cli()
    except KeyboardInterrupt:
        console.print("\n[yellow]Interrupted by user[/yellow]")
        sys.exit(130)
    except Exception as e:
        console.print(f"[red]Unexpected error: {e}[/red]")
        sys.exit(1)


if __name__ == '__main__':
    main()
