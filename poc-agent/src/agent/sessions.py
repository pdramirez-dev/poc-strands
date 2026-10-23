import asyncio
from collections.abc import Callable
from typing import Any


class SessionStore:
    """Un agente y un lock por session_id, creados de forma perezosa."""

    def __init__(self, agent_factory: Callable[[], Any]):
        self._factory = agent_factory
        self._sessions: dict[str, tuple[Any, asyncio.Lock]] = {}

    def get(self, session_id: str) -> tuple[Any, asyncio.Lock]:
        if session_id not in self._sessions:
            self._sessions[session_id] = (self._factory(), asyncio.Lock())
        return self._sessions[session_id]
