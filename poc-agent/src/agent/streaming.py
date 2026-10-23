"""Traduce agent.stream_async() de Strands a eventos de chat y los formatea como SSE.

Forma de los eventos de Strands (verificada contra el SDK instalado):
- {"data": str}: fragmento de texto del modelo.
- {"current_tool_use": {"toolUseId", "name", "input"}}: se repite mientras llega el input.
- {"message": {...}}: mensaje completo; el de rol "user" con bloques "toolResult"
  trae el resultado de la herramienta (texto, normalmente JSON).
"""

import asyncio
import contextlib
import json
from collections.abc import AsyncIterator
from typing import Any, Literal

from pydantic import BaseModel


class ChatEvent(BaseModel):
    type: Literal["token", "tool_start", "tool_result", "done", "error"]
    data: dict[str, Any]


def to_sse(event: ChatEvent) -> str:
    return f"event: {event.type}\ndata: {json.dumps(event.data, ensure_ascii=False)}\n\n"


def _parse_result(content: list[dict], status: str = "success") -> Any:
    text = "".join(block.get("text", "") for block in content)
    if status == "error":  # la herramienta falló (argumentos inválidos, subproceso caído, timeout)
        return {"error": text}
    try:
        return json.loads(text)
    except ValueError:
        return {"text": text}


async def stream_chat(agent: Any, lock: asyncio.Lock, message: str) -> AsyncIterator[ChatEvent]:
    async with lock:
        names: dict[str, str] = {}
        try:
            async with contextlib.aclosing(agent.stream_async(message)) as stream:
                async for ev in stream:
                    if "data" in ev and isinstance(ev["data"], str):
                        if ev["data"]:  # los pasos de razonamiento llegan como texto vacío
                            yield ChatEvent(type="token", data={"text": ev["data"]})
                        continue

                    use = ev.get("current_tool_use")
                    if use and use.get("toolUseId") and use.get("name") and use["toolUseId"] not in names:
                        names[use["toolUseId"]] = use["name"]
                        yield ChatEvent(type="tool_start", data={"id": use["toolUseId"], "name": use["name"]})

                    msg = ev.get("message")
                    if msg and msg.get("role") == "user":
                        for block in msg.get("content", []):
                            tr = block.get("toolResult")
                            if tr:
                                tid = tr["toolUseId"]
                                yield ChatEvent(
                                    type="tool_result",
                                    data={"id": tid, "name": names.get(tid, ""), "result": _parse_result(tr["content"], tr.get("status", "success"))},
                                )
        except Exception as e:  # el modelo o una herramienta fallaron: se informa al cliente
            yield ChatEvent(type="error", data={"message": str(e) or type(e).__name__})
            return
        yield ChatEvent(type="done", data={})
