# Agente de inversiones en bolsa

Chat con streaming sobre **acciones y ETFs de EE.UU.**, con datos de mercado actuales.

- **Agente:** [Strands Agents](https://strandsagents.com/docs/user-guide/sdk/quickstart/python/) con un LLM local en Ollama.
- **Datos:** servidor MCP propio (`src/mcp_server`) sobre `yfinance`.
- **API:** FastAPI con Server-Sent Events (SSE).
- **Frontend:** React + Vite, con chat y un panel lateral con los datos consultados.

> Información de mercado, **no es asesoría financiera**. El agente explica datos y pros y contras; no dice "compra" ni "vende".

## Requisitos

- Python 3.13+ y [uv](https://docs.astral.sh/uv/)
- Node 20+
- [Ollama](https://ollama.com) corriendo, con un modelo que soporte herramientas:

```bash
ollama pull muse-glimmer:30b   # ~18 GB; si el tag cambió, usa el de la página del modelo
```

## Variables de entorno

| Variable | Por defecto | Descripción |
|---|---|---|
| `OLLAMA_HOST` | `http://localhost:11434` | Servidor de Ollama |
| `OLLAMA_MODEL` | `muse-glimmer:30b` | Modelo (debe soportar tool-calling) |
| `OLLAMA_TIMEOUT` | `300` | Segundos máximos de espera a Ollama |
| `ALLOWED_ORIGIN` | `http://localhost:5173` | Origen permitido por CORS |
| `VITE_API_URL` | `http://localhost:8000` | URL del backend (frontend) |

## Ejecutar

```bash
# Backend (arranca también el servidor MCP por stdio)
uv sync
uv run fastapi dev main.py

# Frontend
cd frontend && npm install && npm run dev   # http://localhost:5173
```

Con otro modelo: `OLLAMA_MODEL=llama3.1 uv run fastapi dev main.py`.

## API

- `GET /health` → `{"status": "ok"}`
- `POST /chat/stream` con `{"session_id": "...", "message": "..."}` → `text/event-stream`.
  El historial se guarda por `session_id` (en memoria).

Eventos SSE:

| Evento | `data` |
|---|---|
| `token` | `{"text": "..."}` fragmento de la respuesta |
| `tool_start` | `{"id", "name"}` el agente llamó una herramienta |
| `tool_result` | `{"id", "name", "result"}` datos devueltos (alimentan el panel) |
| `done` | `{}` fin normal |
| `error` | `{"message": "..."}` fallo del modelo o de una herramienta |

```bash
curl -N -X POST localhost:8000/chat/stream -H 'content-type: application/json' \
  -d '{"session_id":"demo","message":"¿Cuánto cuesta AAPL?"}'
```

## Herramientas MCP

`get_quote`, `get_history`, `get_fundamentals`, `get_news`, `get_etf_info`, `compare_tickers`.
Devuelven JSON, o `{"error": "..."}` si el ticker es inválido o yfinance falla.
Para probarlas aparte: `uv run mcp dev src/mcp_server/server.py`.

## Tests

```bash
uv run pytest                    # backend (sin red ni Ollama)
cd frontend && npm test          # frontend
```

## Limitaciones

- `yfinance` no es una API oficial: puede fallar o limitar peticiones.
- Las sesiones viven en memoria (máximo 100; se expulsa la menos reciente) y se pierden al reiniciar el servidor.
- Cada carga de la página empieza una conversación nueva; el botón «Nueva conversación» también la reinicia.
- Mensajes de hasta 4000 caracteres.
- Los modelos grandes pueden tardar en "pensar" antes de responder.
