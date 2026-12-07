import asyncio
from collections import OrderedDict
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Session:
    agent: Any
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    reservations: int = 0


class SessionStore:
    """Las sesiones reservadas, incluso en espera del lock, conservan su agente."""

    def __init__(self, agent_factory: Callable[[], Any], max_sessions: int = 100):
        self._factory = agent_factory
        self._max = max_sessions
        self._sessions: OrderedDict[str, Session] = OrderedDict()

    @contextmanager
    def reserve(self, session_id: str) -> Iterator[Session]:
        if session_id not in self._sessions:
            self._sessions[session_id] = Session(self._factory())
        session = self._sessions[session_id]
        self._sessions.move_to_end(session_id)
        session.reservations += 1
        try:
            self._evict()
            yield session
        finally:
            session.reservations -= 1
            self._evict()

    def _evict(self) -> None:
        if len(self._sessions) <= self._max:
            return
        for sid, session in list(self._sessions.items()):
            if len(self._sessions) <= self._max:
                return
            if session.reservations == 0:
                del self._sessions[sid]
