"""Configuration settings for the Git+A2A orchestration platform."""

import os
from pathlib import Path
from typing import Dict, List, Optional, Any
from pydantic import BaseModel, Field, validator


class GitSettings(BaseModel):
    """Git integration configuration."""

    repo_path: Optional[str] = None
    default_branch: str = "main"
    remote_url: Optional[str] = None
    ssh_key_path: Optional[str] = None
    commit_signing_key: Optional[str] = None
    lfs_enabled: bool = False
    lfs_threshold_mb: int = 10

    @validator('repo_path', pre=True, always=True)
    def set_default_repo_path(cls, v):
        return v or os.getcwd()


class A2ASettings(BaseModel):
    """A2A protocol configuration."""

    registry_url: str = "https://registry.a2a.dev"
    api_key: str = Field(..., env="A2A_API_KEY")
    jwt_secret: str = Field(..., env="A2A_JWT_SECRET")
    enable_websocket: bool = True
    connection_timeout: int = 30
    max_retries: int = 3
    retry_delay: float = 1.0


class AgentConfig(BaseModel):
    """Individual agent configuration."""

    id: str
    name: str
    description: str = ""
    version: str = "1.0.0"
    type: str = "cli"  # cli, api, container, webhook
    capabilities: List[str] = Field(default_factory=list)
    endpoints: Dict[str, str] = Field(default_factory=dict)

    # Operational limits
    max_concurrent_tasks: int = 1
    timeout_seconds: int = 3600
    cost_per_task: float = 0.0

    # Type-specific configuration
    command: Optional[str] = None  # For CLI agents
    api_endpoint: Optional[str] = None  # For API agents
    image: Optional[str] = None  # For container agents
    working_dir: Optional[str] = None
    env_vars: Dict[str, str] = Field(default_factory=dict)
    auth_token: Optional[str] = None

    # Runtime settings
    enabled: bool = True
    priority: int = 1
    tags: List[str] = Field(default_factory=list)


class AgentSettings(BaseModel):
    """Agent registry configuration."""

    registry: List[AgentConfig] = Field(default_factory=list)
    discovery_enabled: bool = True
    health_check_interval: int = 60
    auto_register: bool = False


class OrchestrationSettings(BaseModel):
    """Task orchestration configuration."""

    max_parallel_tasks: int = 10
    task_timeout: int = 3600
    default_strategy: str = "first_valid"
    consensus_threshold: int = 2

    # Circuit breaker settings
    circuit_breaker_enabled: bool = True
    failure_threshold: int = 3
    recovery_timeout: int = 300

    # Resource limits
    max_memory_mb: int = 1024
    max_cpu_percent: float = 80.0

    # Cost management
    budget_per_task: float = 10.00
    monthly_budget: float = 1000.00

    # Strategies configuration
    strategies: Dict[str, Dict[str, Any]] = Field(default_factory=lambda: {
        "first_valid": {
            "description": "First passing solution wins",
            "git_strategy": "ours"
        },
        "combine_all": {
            "description": "Merge all solutions",
            "git_strategy": "octopus"
        },
        "quality_weighted": {
            "description": "Merge based on test scores",
            "git_strategy": "recursive -X theirs"
        }
    })


class LoggingSettings(BaseModel):
    """Logging configuration."""

    level: str = "INFO"
    format: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    file_path: Optional[str] = None
    max_file_size_mb: int = 10
    backup_count: int = 5

    # Structured logging
    structured: bool = True
    log_correlation_id: bool = True


class MonitoringSettings(BaseModel):
    """Monitoring and observability configuration."""

    enabled: bool = True
    metrics_port: int = 9090
    health_check_port: int = 8080

    # Tracing
    tracing_enabled: bool = False
    jaeger_endpoint: Optional[str] = None

    # Metrics
    prometheus_enabled: bool = True
    custom_metrics: Dict[str, str] = Field(default_factory=dict)


class SecuritySettings(BaseModel):
    """Security configuration."""

    # Authentication
    require_auth: bool = True
    jwt_algorithm: str = "HS256"
    jwt_expiration_hours: int = 24

    # Encryption
    encrypt_secrets: bool = True
    secret_key: Optional[str] = Field(None, env="SECRET_KEY")

    # Sandboxing
    sandbox_enabled: bool = True
    allowed_commands: List[str] = Field(default_factory=list)
    blocked_commands: List[str] = Field(default_factory=list)

    # Network security
    allowed_hosts: List[str] = Field(default_factory=lambda: ["*"])
    proxy_url: Optional[str] = None


class Settings(BaseModel):
    """Main application settings."""

    # Core components
    git: GitSettings = Field(default_factory=GitSettings)
    a2a: A2ASettings
    agents: AgentSettings = Field(default_factory=AgentSettings)
    orchestration: OrchestrationSettings = Field(default_factory=OrchestrationSettings)

    # Infrastructure
    logging: LoggingSettings = Field(default_factory=LoggingSettings)
    monitoring: MonitoringSettings = Field(default_factory=MonitoringSettings)
    security: SecuritySettings = Field(default_factory=SecuritySettings)

    class Config:
        env_prefix = "GITA2A_"
        case_sensitive = False

    @classmethod
    def from_yaml(cls, path: str) -> "Settings":
        """Load settings from YAML file."""
        import yaml

        with open(path, 'r') as f:
            data = yaml.safe_load(f)

        return cls(**data)

    @classmethod
    def from_env(cls) -> "Settings":
        """Load settings from environment variables."""
        return cls()

    @classmethod
    def from_file_or_env(cls, config_path: Optional[str] = None) -> "Settings":
        """Load settings from file or environment, with file taking precedence."""

        # Try to load from file first
        if config_path and Path(config_path).exists():
            try:
                return cls.from_yaml(config_path)
            except Exception as e:
                print(f"Warning: Failed to load config from {config_path}: {e}")

        # Fall back to environment variables
        return cls.from_env()

    def to_yaml(self, path: str) -> None:
        """Save settings to YAML file."""
        import yaml

        with open(path, 'w') as f:
            yaml.dump(self.dict(), f, default_flow_style=False, indent=2)

    def validate_configuration(self) -> List[str]:
        """Validate configuration and return list of issues."""
        issues = []

        # Check required settings
        if not self.a2a.api_key:
            issues.append("A2A API key is required")

        if not self.a2a.jwt_secret:
            issues.append("A2A JWT secret is required")

        # Check agent configurations
        for agent in self.agents.registry:
            if not agent.capabilities:
                issues.append(f"Agent {agent.id} has no capabilities defined")

            if agent.type == "cli" and not agent.command:
                issues.append(f"CLI agent {agent.id} missing command")

            if agent.type == "api" and not agent.api_endpoint:
                issues.append(f"API agent {agent.id} missing endpoint")

        # Check strategy configurations
        for strategy_name, strategy_config in self.orchestration.strategies.items():
            if "git_strategy" not in strategy_config:
                issues.append(f"Strategy {strategy_name} missing git_strategy")

        return issues


# Default configuration factory
def create_default_config() -> Settings:
    """Create default configuration with common agents."""

    # Note: User wants to check which CLI agents we can use
    # For now, creating placeholders that can be customized

    agent_configs = [
        # Claude Code agent (user mentioned we have this)
        AgentConfig(
            id="claude-code",
            name="Claude Code",
            description="Claude Code for code generation",
            type="api",
            capabilities=["generate", "architecture"],
            api_endpoint="https://api.anthropic.com/v1/messages",
            timeout_seconds=1800,
            cost_per_task=0.01,
            enabled=True
        ),

        # Qodo CLI agent (user mentioned this can run with help)
        AgentConfig(
            id="qodo-cli",
            name="Qodo CLI",
            description="Qodo CLI for testing and review",
            type="cli",
            capabilities=["test", "review"],
            command="qodo",
            timeout_seconds=1800,
            enabled=True
        ),

        # Placeholder for other agents - can be enabled/disabled
        AgentConfig(
            id="example-agent",
            name="Example Agent",
            description="Example agent template",
            type="cli",
            capabilities=["generate"],
            command="echo",
            enabled=False  # Disabled by default
        )
    ]

    return Settings(
        agents=AgentSettings(registry=agent_configs),
        orchestration=OrchestrationSettings(
            max_parallel_tasks=5,  # Conservative default
            task_timeout=1800,     # 30 minutes
            budget_per_task=5.00   # Conservative budget
        )
    )
