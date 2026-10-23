import asyncio
from collections import OrderedDict
from collections.abc import Callable
from typing import Any


class SessionStore:
    """Un agente y un lock por session_id, creados de forma perezosa.

    Guarda como máximo `max_sessions`: al pasarse expulsa la menos reciente que no esté
    en uso (lock tomado), para que la memoria no crezca sin límite.
    """

    def __init__(self, agent_factory: Callable[[], Any], max_sessions: int = 100):
        self._factory = agent_factory
        self._max = max_sessions
        self._sessions: OrderedDict[str, tuple[Any, asyncio.Lock]] = OrderedDict()

    def get(self, session_id: str) -> tuple[Any, asyncio.Lock]:
        if session_id in self._sessions:
            self._sessions.move_to_end(session_id)
        else:
            self._sessions[session_id] = (self._factory(), asyncio.Lock())
            self._evict()
        return self._sessions[session_id]

    def _evict(self) -> None:
        for sid in list(self._sessions):
            if len(self._sessions) <= self._max:
                return
            if not self._sessions[sid][1].locked() and sid != next(reversed(self._sessions)):
                del self._sessions[sid]
