"""A2A protocol client for agent communication and task delegation."""

import asyncio
import json
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional, Set, Callable
from concurrent.futures import ThreadPoolExecutor

import httpx
import websockets
from websockets.exceptions import ConnectionClosedError

from .protocol import (
    A2AMessage,
    MessageType,
    TaskRequest,
    TaskResponse,
    AgentDiscovery,
    AgentAnnounce,
    HealthCheck,
    create_task_request,
    create_task_response,
    create_agent_discovery
)
from ..config.settings import A2ASettings
from ..core.task import Task, TaskResult
from ..core.agent import Agent

logger = logging.getLogger(__name__)


class A2AClient:
    """A2A Protocol v0.2 client for agent communication.

    Handles:
    - Agent discovery via Agent Cards
    - Task delegation via JSON-RPC
    - Real-time updates via SSE/WebSocket
    - JWT authentication
    """

    def __init__(self, settings: A2ASettings):
        self.settings = settings

        # HTTP client for REST API calls
        self.http_client = httpx.AsyncClient(
            base_url=settings.registry_url,
            headers={
                "Authorization": f"Bearer {settings.api_key}",
                "Content-Type": "application/json"
            },
            timeout=30.0
        )

        # WebSocket connection for real-time updates
        self.ws_connection: Optional[websockets.WebSocketServerProtocol] = None
        self.ws_url = f"ws{settings.registry_url.replace('http', '')}/stream"

        # Message handling
        self.message_handlers: Dict[MessageType, Callable] = {}
        self.pending_requests: Dict[str, asyncio.Future] = {}

        # Runtime state
        self.connected = False
        self.known_agents: Set[str] = set()
        self._running = False
        self._message_processor_task: Optional[asyncio.Task] = None

    async def connect(self) -> None:
        """Establish connection to A2A registry."""
        try:
            logger.info("Connecting to A2A registry...")

            # Test HTTP connection
            response = await self.http_client.get("/health")
            response.raise_for_status()

            # Connect WebSocket for real-time updates
            try:
                self.ws_connection = await websockets.connect(self.ws_url)
                logger.info("WebSocket connection established")
            except Exception as e:
                logger.warning(f"WebSocket connection failed: {e}")

            self.connected = True
            self._running = True

            # Start message processor
            self._message_processor_task = asyncio.create_task(self._process_messages())

            logger.info("A2A client connected successfully")

        except Exception as e:
            logger.error(f"Failed to connect to A2A registry: {e}")
            raise

    async def disconnect(self) -> None:
        """Disconnect from A2A registry."""
        logger.info("Disconnecting from A2A registry...")

        self._running = False

        if self._message_processor_task:
            self._message_processor_task.cancel()
            try:
                await self._message_processor_task
            except asyncio.CancelledError:
                pass

        if self.ws_connection:
            await self.ws_connection.close()

        await self.http_client.aclose()
        self.connected = False

        logger.info("A2A client disconnected")

    async def discover_agents(
        self,
        capabilities: Optional[List[str]] = None,
        agent_types: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """Discover available agents via A2A protocol.

        Returns list of agent cards.
        """
        try:
            # Create discovery message
            discovery_msg = create_agent_discovery(
                from_agent="orchestrator",
                capabilities=capabilities,
                agent_types=agent_types
            )

            # Send discovery request
            response = await self.http_client.post(
                "/agents/discover",
                json=json.loads(discovery_msg.to_json())
            )
            response.raise_for_status()

            agents_data = response.json()
            agents = agents_data.get("agents", [])

            # Update known agents
            for agent in agents:
                self.known_agents.add(agent["id"])

            logger.info(f"Discovered {len(agents)} agents")
            return agents

        except Exception as e:
            logger.error(f"Agent discovery failed: {e}")
            return []

    async def execute_task(self, task: Task, agent: Agent) -> TaskResult:
        """Execute task via A2A protocol.

        Returns TaskResult with execution outcome.
        """
        start_time = datetime.utcnow()

        try:
            # Create task request
            task_request = create_task_request(
                from_agent="orchestrator",
                task_id=task.id,
                task_data=task.to_dict(),
                capabilities=[cap.value for cap in agent.card.capabilities],
                timeout=agent.card.timeout_seconds,
                correlation_id=f"task-{task.id}"
            )

            # Send task to agent
            result = await self._send_task_to_agent(agent, task_request)

            # Calculate execution time
            execution_time = (datetime.utcnow() - start_time).total_seconds()

            if result:
                result.execution_time = execution_time
                return result
            else:
                return TaskResult(
                    success=False,
                    output=None,
                    error_message="Task execution failed - no response",
                    execution_time=execution_time
                )

        except Exception as e:
            execution_time = (datetime.utcnow() - start_time).total_seconds()
            logger.error(f"Task execution failed: {e}")

            return TaskResult(
                success=False,
                output=None,
                error_message=str(e),
                execution_time=execution_time
            )

    async def _send_task_to_agent(
        self,
        agent: Agent,
        task_request: TaskRequest
    ) -> Optional[TaskResult]:
        """Send task to specific agent and handle response."""

        # Get agent endpoint
        execute_endpoint = agent.card.endpoints.get("execute")
        if not execute_endpoint:
            raise ValueError(f"No execute endpoint for agent {agent.id}")

        try:
            # Send task request
            response = await self.http_client.post(
                execute_endpoint,
                json=json.loads(task_request.to_json()),
                timeout=agent.card.timeout_seconds
            )
            response.raise_for_status()

            # Parse response
            response_data = response.json()
            task_response = TaskResponse(**response_data)

            # Convert to TaskResult
            return TaskResult(
                success=task_response.success,
                output=task_response.result,
                artifacts=task_response.artifacts,
                error_message=task_response.error_message,
                execution_time=task_response.execution_time,
                agent_id=agent.id
            )

        except httpx.TimeoutException:
            logger.error(f"Task execution timed out for agent {agent.id}")
            return TaskResult(
                success=False,
                output=None,
                error_message=f"Execution timeout after {agent.card.timeout_seconds}s",
                agent_id=agent.id
            )

        except Exception as e:
            logger.error(f"Task execution failed for agent {agent.id}: {e}")
            return TaskResult(
                success=False,
                output=None,
                error_message=str(e),
                agent_id=agent.id
            )

    async def health_check_agent(self, agent_id: str) -> Dict[str, Any]:
        """Perform health check on specific agent."""
        try:
            response = await self.http_client.get(f"/agents/{agent_id}/health")
            response.raise_for_status()

            health_data = response.json()
            return health_data

        except Exception as e:
            logger.error(f"Health check failed for agent {agent_id}: {e}")
            return {
                "agent_id": agent_id,
                "status": "unhealthy",
                "error": str(e)
            }

    async def register_agent_card(self, agent_card: Dict[str, Any]) -> bool:
        """Register agent card with A2A registry."""
        try:
            response = await self.http_client.post(
                "/agents/register",
                json=agent_card
            )
            response.raise_for_status()

            logger.info(f"Agent card registered: {agent_card['id']}")
            return True

        except Exception as e:
            logger.error(f"Agent card registration failed: {e}")
            return False

    async def unregister_agent(self, agent_id: str) -> bool:
        """Unregister agent from A2A registry."""
        try:
            response = await self.http_client.delete(f"/agents/{agent_id}")
            response.raise_for_status()

            logger.info(f"Agent unregistered: {agent_id}")
            return True

        except Exception as e:
            logger.error(f"Agent unregistration failed: {e}")
            return False

    def register_message_handler(
        self,
        message_type: MessageType,
        handler: Callable[[A2AMessage], None]
    ) -> None:
        """Register handler for specific message type."""
        self.message_handlers[message_type] = handler

    async def _process_messages(self) -> None:
        """Process incoming messages from WebSocket."""
        if not self.ws_connection:
            return

        while self._running:
            try:
                # Receive message
                message_raw = await self.ws_connection.recv()
                message_data = json.loads(message_raw)

                # Parse message
                message = A2AMessage(**message_data)

                # Handle message
                await self._handle_message(message)

            except ConnectionClosedError:
                logger.warning("WebSocket connection closed")
                break
            except Exception as e:
                logger.error(f"Message processing error: {e}")
                await asyncio.sleep(1)

    async def _handle_message(self, message: A2AMessage) -> None:
        """Handle incoming A2A message."""

        # Check for pending request
        if message.correlation_id and message.correlation_id in self.pending_requests:
            future = self.pending_requests.pop(message.correlation_id)
            if not future.done():
                future.set_result(message)

        # Handle by message type
        handler = self.message_handlers.get(message.type)
        if handler:
            try:
                await handler(message)
            except Exception as e:
                logger.error(f"Message handler error for {message.type}: {e}")

        # Default handling
        if message.type == MessageType.AGENT_ANNOUNCE:
            await self._handle_agent_announce(message)
        elif message.type == MessageType.HEALTH_CHECK:
            await self._handle_health_check(message)
        elif message.type == MessageType.ERROR:
            logger.error(f"A2A error message: {message.payload}")

    async def _handle_agent_announce(self, message: A2AMessage) -> None:
        """Handle agent announcement."""
        agent_id = message.payload.get("agent_id")
        if agent_id:
            self.known_agents.add(agent_id)
            logger.debug(f"Agent announced: {agent_id}")

    async def _handle_health_check(self, message: A2AMessage) -> None:
        """Handle health check response."""
        # Could update agent health status here
        pass

    async def broadcast_message(self, message: A2AMessage) -> None:
        """Broadcast message to all connected agents."""
        if not self.ws_connection:
            return

        try:
            await self.ws_connection.send(message.to_json())
        except Exception as e:
            logger.error(f"Failed to broadcast message: {e}")

    def get_known_agents(self) -> Set[str]:
        """Get set of known agent IDs."""
        return self.known_agents.copy()

    def is_agent_known(self, agent_id: str) -> bool:
        """Check if agent is known to the system."""
        return agent_id in self.known_agents
