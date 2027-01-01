"""Base agent protocol for OlyvPress simulations."""

from typing import Protocol

from olyvpress.sim.types import AgentAction, AgentView


class Agent(Protocol):
    """Protocol implemented by all simulation trading agents."""

    @property
    def agent_id(self) -> str: ...

    def on_wake(self, view: AgentView) -> tuple[AgentAction, ...]: ...
