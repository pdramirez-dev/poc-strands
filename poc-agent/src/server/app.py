import sys
from collections.abc import AsyncIterator
from contextlib import aclosing, asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from mcp import StdioServerParameters, stdio_client
from pydantic import BaseModel, Field, field_validator
from strands.tools.mcp import MCPClient

from src.agent.config import load_settings
from src.agent.factory import build_agent
from src.agent.sessions import SessionStore
from src.agent.streaming import ChatEvent, stream_chat, to_sse


class ChatRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=64)
    message: str = Field(min_length=1, max_length=4000)

    @field_validator("session_id", "message", mode="after")
    @classmethod
    def _strip_not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("no puede estar vacío")
        return v


def _mcp_client() -> MCPClient:
    params = StdioServerParameters(command=sys.executable, args=["-m", "src.mcp_server.server"])
    return MCPClient(lambda: stdio_client(params))


def create_app(store: SessionStore | None = None) -> FastAPI:
    settings = load_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if store is not None:
            yield
            return
        with _mcp_client() as client:
            tools = client.list_tools_sync()
            app.state.store = SessionStore(lambda: build_agent(settings, tools))
            yield

    app = FastAPI(title="Agente de inversiones", lifespan=lifespan)
    if store is not None:
        app.state.store = store
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.allowed_origin],
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
    )

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    async def chat_events(req: ChatRequest) -> AsyncIterator[AsyncIterator[ChatEvent]]:
        with app.state.store.reserve(req.session_id) as session:
            async with aclosing(stream_chat(session.agent, session.lock, req.message)) as events:
                yield events

    @app.post("/chat/stream")
    async def chat_stream(
        events: Annotated[AsyncIterator[ChatEvent], Depends(chat_events, scope="request")],
    ) -> StreamingResponse:
        return StreamingResponse(
            (to_sse(event) async for event in events),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    return app
