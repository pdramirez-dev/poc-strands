# Agente de inversiones en bolsa Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Chat con streaming SSE sobre acciones de EE.UU. y ETFs: agente Strands + Ollama local, datos de un servidor MCP de yfinance, API FastAPI y frontend React/Vite con panel lateral de datos.

**Architecture:** Un servidor MCP (FastMCP, stdio) expone herramientas de yfinance que devuelven JSON. El backend FastAPI crea un `Agent` de Strands por `session_id` con las herramientas del cliente MCP y traduce `agent.stream_async()` a eventos SSE (`token`, `tool_start`, `tool_result`, `done`, `error`). El frontend consume el SSE con `fetch` y llena el chat y el panel lateral.

**Tech Stack:** Python >=3.13, uv, strands-agents[ollama], mcp (FastMCP), yfinance, FastAPI, pytest/pytest-asyncio; React + Vite + TypeScript, Recharts, Vitest.

**Spec:** `docs/superpowers/specs/2026-10-23-stock-agent-design.md`

## Global Constraints

- Solo acciones de EE.UU. y ETFs; sin cripto ni otros mercados.
- Todo local y sin API keys; LLM vía Ollama, host `OLLAMA_HOST` (default `http://localhost:11434`), modelo `OLLAMA_MODEL` (default `muse-glimmer:30b`, Muse Glimmer de Meta, 30B, Apache 2.0; elegido por el usuario; debe soportar tool-calling vía Ollama, verificarlo en Task 6 Step 5; ~18 GB, pinear siempre el tag).
- Chat solo con streaming SSE: `POST /chat/stream` con `session_id`; también `GET /health`. No existe endpoint request/response.
- Eventos SSE exactos: `token`, `tool_start`, `tool_result`, `done`, `error`.
- El agente nunca dice "compra" ni "vende": explica datos y pros y contras, con aviso de que no es asesoría financiera. Si una herramienta falla, lo dice y no inventa cifras.
- Herramientas MCP exactas: `get_quote`, `get_history`, `get_fundamentals`, `get_news`, `get_etf_info`, `compare_tickers`; devuelven JSON estructurado.
- Código existente: proyecto uv `poc-agent`, `src/agent/` y `src/server/` vacíos, `main.py` con un hello world que se reemplaza. Frontend en `frontend/`, servidor MCP en `src/mcp_server/`.
- CORS habilitado para el dev server de Vite (`http://localhost:5173`).
- Los tests de Python no tocan red: yfinance y Ollama se sustituyen por dobles.

## Review Focus

- Ticker en minúsculas o con espacios (`" aapl "`) se normaliza; uno inexistente o con caracteres raros devuelve error claro, no excepción cruda.
- yfinance devuelve datos vacíos o lanza (límite de peticiones): la herramienta devuelve `{"error": ...}` y el agente lo comunica.
- Ollama caído o modelo no descargado: el stream emite `error` y cierra, el servidor no se cae.
- Cliente se desconecta a mitad del stream: se cancela el agente y se libera el lock de la sesión.
- Dos peticiones simultáneas con el mismo `session_id` no corrompen el historial (se serializan).
- Mensaje vacío o solo espacios: 422, sin invocar al agente.
- Frame SSE partido entre chunks de red y `data` con saltos de línea: el parser del frontend lo reconstruye bien.

---

## File Structure

```
pyproject.toml                    # deps + pytest config (modify)
main.py                           # app = create_app()  (replace)
src/mcp_server/__init__.py
src/mcp_server/market.py          # funciones puras sobre yfinance
src/mcp_server/server.py          # FastMCP: registra las 6 herramientas, entrypoint stdio
src/agent/__init__.py
src/agent/config.py               # Settings desde env
src/agent/prompt.py               # SYSTEM_PROMPT
src/agent/factory.py              # build_agent
src/agent/sessions.py             # SessionStore (Agent + lock por session_id)
src/agent/streaming.py            # ChatEvent, stream_chat, to_sse
src/server/__init__.py
src/server/app.py                 # create_app, rutas, lifespan, CORS
tests/...                         # un archivo por módulo
frontend/                         # Vite + React + TS
  src/lib/sse.ts                  # parseSSE, streamChat
  src/state/chatReducer.ts        # estado de chat y panel
  src/components/{ChatPane,DataPanel,QuoteCard,PriceChart}.tsx
  src/App.tsx
README.md                         # cómo correr todo (modify)
```

---

### Task 1: Dependencias y configuración

**Files:**
- Modify: `pyproject.toml`
- Create: `src/agent/__init__.py`, `src/mcp_server/__init__.py`, `src/server/__init__.py`, `tests/__init__.py`, `src/agent/config.py`, `tests/test_config.py`

**Interfaces:**
- Produces: `Settings(ollama_host: str, ollama_model: str, allowed_origin: str)` dataclass frozen; `load_settings(env: Mapping[str, str] | None = None) -> Settings`.

- [ ] **Step 1:** En `pyproject.toml` añadir dependencias `strands-agents[ollama]`, `mcp[cli]`, `yfinance`; grupo dev `pytest`, `pytest-asyncio`, `httpx`; `[tool.pytest.ini_options]` con `asyncio_mode = "auto"` y `pythonpath = ["."]`. Ejecutar `uv sync` y verificar que `uv run python -c "import strands, mcp, yfinance"` no falla.
- [ ] **Step 2: Write the failing test** `tests/test_config.py`: `test_defaults` (`load_settings({})` da `ollama_host == "http://localhost:11434"`, `ollama_model == "muse-glimmer:30b"`, `allowed_origin == "http://localhost:5173"`) y `test_env_overrides` (`OLLAMA_MODEL=llama3.1` se refleja).
- [ ] **Step 3:** Run `uv run pytest tests/test_config.py -v` → FAIL (módulo no existe).
- [ ] **Step 4:** Implementar `load_settings` en `src/agent/config.py` leyendo `OLLAMA_HOST`, `OLLAMA_MODEL`, `ALLOWED_ORIGIN`.
- [ ] **Step 5:** Run `uv run pytest tests/test_config.py -v` → PASS.
- [ ] **Step 6: Commit** `feat: dependencias y configuración`.

---

### Task 2: Funciones de mercado (yfinance)

**Files:**
- Create: `src/mcp_server/market.py`
- Test: `tests/test_market.py`

**Interfaces:**
- Produces (todas devuelven `dict` JSON-serializable; lanzan `MarketDataError(ValueError)` ante ticker inválido o datos vacíos):
  - `normalize_ticker(symbol: str) -> str` (strip + upper; regex `^[A-Z][A-Z0-9.\-]{0,9}$`)
  - `get_quote(symbol: str) -> dict` → `{symbol, name, price, change, change_pct, currency, market_cap}`
  - `get_history(symbol: str, period: str = "1y", interval: str = "1d") -> dict` → `{symbol, period, points: [{date: "YYYY-MM-DD", close: float}]}`
  - `get_fundamentals(symbol: str) -> dict` → `{symbol, name, pe_ratio, forward_pe, eps, dividend_yield, market_cap, profit_margin, sector}`
  - `get_news(symbol: str, limit: int = 5) -> dict` → `{symbol, items: [{title, publisher, link, published}]}`
  - `get_etf_info(symbol: str) -> dict` → `{symbol, name, expense_ratio, total_assets, category, top_holdings: [{symbol, name, weight}]}`
  - `compare_tickers(symbols: list[str], period: str = "1y") -> dict` → `{period, quotes: [get_quote...], series: {SYM: [{date, close}]}}` (2 a 5 símbolos)
- Los accesos a yfinance pasan por `_ticker(symbol: str) -> yfinance.Ticker`, único punto que los tests parchean.

- [ ] **Step 1: Write failing tests** con un `FakeTicker` (atributos `info`, `fast_info`, `history()` devolviendo un `DataFrame` pandas, `news`, `funds_data`) parcheando `_ticker`: `test_normalize_ticker_cleans_case_and_spaces` (`" aapl "` → `"AAPL"`), `test_normalize_ticker_rejects_garbage` (`"../x"`, `""`, `"A"*11` lanzan `MarketDataError`), `test_get_quote_shape_and_change_pct`, `test_get_history_points_are_dates_and_floats`, `test_get_history_empty_raises` (DataFrame vacío → `MarketDataError`), `test_get_news_respects_limit`, `test_get_etf_info_top_holdings`, `test_compare_tickers_requires_2_to_5` y `test_compare_tickers_builds_series`.
- [ ] **Step 2:** Run `uv run pytest tests/test_market.py -v` → FAIL.
- [ ] **Step 3:** Implementar cada función con los campos listados; `get_history` convierte el índice a `YYYY-MM-DD`; cualquier excepción de yfinance se envuelve en `MarketDataError` con mensaje legible.
- [ ] **Step 4:** Run → PASS.
- [ ] **Step 5: Commit** `feat: funciones de mercado sobre yfinance`.

---

### Task 3: Servidor MCP

**Files:**
- Create: `src/mcp_server/server.py`
- Test: `tests/test_mcp_server.py`

**Interfaces:**
- Consumes: funciones de `src/mcp_server/market.py`.
- Produces: `mcp: FastMCP` con nombre `"yfinance"` y las 6 herramientas registradas con docstrings en español que expliquen parámetros (el LLM los lee); `python -m src.mcp_server.server` arranca stdio. Cada herramienta captura `MarketDataError` y devuelve `{"error": str(e)}`.

- [ ] **Step 1: Write failing tests:** `test_registers_six_tools` (nombres exactos vía `await mcp.list_tools()`), `test_tool_returns_error_dict_on_market_error` (parchear `market.get_quote` para lanzar `MarketDataError("sin datos")` → llamar la herramienta con `await mcp.call_tool("get_quote", {"symbol": "ZZZZ"})` devuelve contenido con `"error"`).
- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Implementar `server.py`; el `if __name__ == "__main__": mcp.run()` usa stdio.
- [ ] **Step 4:** Run → PASS. Verificación manual: `uv run mcp dev src/mcp_server/server.py` lista las 6 herramientas (opcional).
- [ ] **Step 5: Commit** `feat: servidor MCP de yfinance`.

---

### Task 4: Agente y sesiones

**Files:**
- Create: `src/agent/prompt.py`, `src/agent/factory.py`, `src/agent/sessions.py`
- Test: `tests/test_sessions.py`, `tests/test_prompt.py`

**Interfaces:**
- Consumes: `Settings` (Task 1).
- Produces:
  - `SYSTEM_PROMPT: str` — en español; especializa en acciones de EE.UU. y ETFs; obliga a usar herramientas para cifras; prohíbe decir comprar/vender; incluye aviso de no asesoría; instruye informar si una herramienta devuelve `error`.
  - `build_agent(settings: Settings, tools: list) -> strands.Agent` — `OllamaModel(host=..., model_id=...)`, `system_prompt=SYSTEM_PROMPT`, `callback_handler=None`.
  - `class SessionStore: __init__(self, agent_factory: Callable[[], Agent])`; `get(self, session_id: str) -> tuple[Agent, asyncio.Lock]` crea perezosamente y reutiliza el mismo par por `session_id`.

- [ ] **Step 1: Write failing tests:** `test_same_session_returns_same_agent_and_lock`, `test_different_sessions_are_isolated`, `test_prompt_forbids_buy_sell_and_mentions_disclaimer` (el prompt contiene "asesoría financiera" y una instrucción contra recomendar comprar/vender).
- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Implementar los tres módulos.
- [ ] **Step 4:** Run → PASS.
- [ ] **Step 5: Commit** `feat: agente Strands y almacén de sesiones`.

---

### Task 5: Traducción del stream a eventos SSE

**Files:**
- Create: `src/agent/streaming.py`
- Test: `tests/test_streaming.py`

**Interfaces:**
- Produces:
  - `@dataclass ChatEvent(type: Literal["token","tool_start","tool_result","done","error"], data: dict)`
  - `async def stream_chat(agent: Agent, lock: asyncio.Lock, message: str) -> AsyncIterator[ChatEvent]`
  - `to_sse(event: ChatEvent) -> str` → `"event: <type>\ndata: <json>\n\n"`
- Contenido de `data`: `token` → `{"text": str}`; `tool_start` → `{"id": str, "name": str}` (una vez por toolUseId); `tool_result` → `{"id": str, "name": str, "result": <JSON parseado o {"text": ...}>}`; `done` → `{}`; `error` → `{"message": str}`.

- [ ] **Step 1: Verificación previa del SDK (no asumir).** Con el SDK instalado, escribir un script en el scratchpad que corra un `Agent` con un modelo falso o Ollama y una herramienta trivial e imprima las claves de cada evento de `stream_async`. Anotar en un comentario de `streaming.py` de dónde sale el resultado de la herramienta (se espera: eventos `message` con role `user` y bloques `toolResult`; el nombre de la herramienta se recupera por `toolUseId` desde `current_tool_use`).
- [ ] **Step 2: Write failing tests** con un `FakeAgent` cuyo `stream_async` reproduce secuencias grabadas en Step 1: `test_tokens_become_token_events`, `test_tool_use_emits_single_tool_start_even_if_input_streams`, `test_tool_result_json_is_parsed`, `test_ends_with_done`, `test_exception_becomes_error_event_not_raise` (modelo caído), `test_lock_released_after_error`, `test_lock_released_when_consumer_cancels` (cerrar el generador a mitad), `test_to_sse_format` (incluye `\n\n` final y JSON en una sola línea de `data`).
- [ ] **Step 3:** Run → FAIL.
- [ ] **Step 4:** Implementar `stream_chat` tomando el lock con `async with`; `to_sse` serializa con `json.dumps(..., ensure_ascii=False)`.
- [ ] **Step 5:** Run → PASS.
- [ ] **Step 6: Commit** `feat: traducción del stream de Strands a eventos SSE`.

---

### Task 6: API FastAPI

**Files:**
- Create: `src/server/app.py`
- Modify: `main.py` (reemplazar el hello world por `app = create_app()`)
- Test: `tests/test_app.py`

**Interfaces:**
- Consumes: `SessionStore`, `stream_chat`, `to_sse`, `load_settings`, `build_agent`.
- Produces: `create_app(store: SessionStore | None = None) -> FastAPI`. Con `store=None`, el `lifespan` arranca `MCPClient(lambda: stdio_client(StdioServerParameters(command=sys.executable, args=["-m","src.mcp_server.server"])))`, obtiene `list_tools_sync()` y crea el `SessionStore` real; cierra el cliente al apagar. Rutas: `GET /health` → `{"status":"ok"}`; `POST /chat/stream` con body `{session_id: str (1-64), message: str (min 1 tras strip)}` → `StreamingResponse` `text/event-stream` con `Cache-Control: no-cache`. CORS con `allowed_origin`.

- [ ] **Step 1: Write failing tests** (`httpx.AsyncClient` + `ASGITransport`, store con `FakeAgent`): `test_health`, `test_stream_emits_events_in_order` (token…, done), `test_empty_message_is_422`, `test_whitespace_message_is_422`, `test_blank_session_id_is_422`, `test_error_event_when_agent_raises` (status 200, último evento `error`), `test_cors_allows_vite_origin`, `test_same_session_keeps_history` (el `FakeAgent` registra los mensajes recibidos).
- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Implementar la app; validación con un modelo Pydantic con `field_validator` que haga strip.
- [ ] **Step 4:** Run `uv run pytest -v` → todo PASS.
- [ ] **Step 5: Smoke manual** (requiere Ollama con `muse-glimmer:30b` descargado). Es también la verificación de que el modelo hace tool-calling a través de Ollama y Strands; si no emite `tool_start`, probar otro tag de Muse Glimmer o fijar `OLLAMA_MODEL=llama3.1` y reportarlo: `uv run fastapi dev main.py` y `curl -N -X POST localhost:8000/chat/stream -H 'content-type: application/json' -d '{"session_id":"t1","message":"¿Cuánto cuesta AAPL?"}'` muestra `tool_start`, `tool_result`, `token`… y `done`.
- [ ] **Step 6: Commit** `feat: API de chat con streaming SSE`.

---

### Task 7: Frontend — cliente SSE y estado

**Files:**
- Create: `frontend/` con `npm create vite@latest frontend -- --template react-ts`; añadir `recharts`, `vitest`, `@testing-library/react`, `jsdom`.
- Create: `frontend/src/lib/sse.ts`, `frontend/src/state/chatReducer.ts`
- Test: `frontend/src/lib/sse.test.ts`, `frontend/src/state/chatReducer.test.ts`

**Interfaces:**
- Produces:
  - `type ChatEvent = {type:"token",text:string} | {type:"tool_start",id:string,name:string} | {type:"tool_result",id:string,name:string,result:unknown} | {type:"done"} | {type:"error",message:string}`
  - `async function* parseSSE(body: ReadableStream<Uint8Array>): AsyncGenerator<ChatEvent>`
  - `async function* streamChat(sessionId: string, message: string, signal?: AbortSignal): AsyncGenerator<ChatEvent>` (POST con `fetch` a `VITE_API_URL ?? "http://localhost:8000"` + `/chat/stream`; error HTTP → evento `error`)
  - `type ChatState = {messages: {role:"user"|"assistant", text:string}[]; panel: {id:string,name:string,result:unknown}[]; streaming:boolean; error?:string}`; `chatReducer(state, action)` con acciones `send(text)`, `event(ChatEvent)`, `reset`.

- [ ] **Step 1: Write failing tests:** `parseSSE` — `frame partido en dos chunks se reconstruye`, `varios frames en un chunk`, `ignora frames con event desconocido`; reducer — `token acumula en el último mensaje assistant`, `tool_result agrega al panel y reemplaza el existente con el mismo id`, `done apaga streaming`, `error guarda el mensaje y apaga streaming`, `send agrega user y assistant vacío y enciende streaming`.
- [ ] **Step 2:** Run `npm test` en `frontend/` → FAIL.
- [ ] **Step 3:** Implementar ambos módulos (decodificar con `TextDecoder` en modo streaming y cortar frames por `\n\n`).
- [ ] **Step 4:** Run → PASS.
- [ ] **Step 5: Commit** `feat: cliente SSE y reducer del chat`.

---

### Task 8: Frontend — UI (diseño B)

**Files:**
- Create: `frontend/src/components/ChatPane.tsx`, `DataPanel.tsx`, `QuoteCard.tsx`, `PriceChart.tsx`
- Modify: `frontend/src/App.tsx`, `frontend/src/index.css`
- Test: `frontend/src/components/DataPanel.test.tsx`

**Interfaces:**
- Consumes: `streamChat`, `chatReducer`, `ChatState`.
- Produces: `App` con el layout B: columna de chat a la izquierda (mensajes con burbuja usuario/asistente, línea discreta "🔧 consultando <tool>…" mientras corre una herramienta, input + botón enviar, botón detener que aborta con `AbortController`) y panel "Datos consultados" a la derecha. `DataPanel({items})` elige por `name`: `get_quote` → `QuoteCard` (símbolo, precio, variación con color); `get_history` y `compare_tickers` → `PriceChart` (Recharts `LineChart`, una línea por símbolo); otros (`get_news`, `get_fundamentals`, `get_etf_info`) → lista/tabla simple; resultado con `error` → tarjeta de error. `session_id` = `crypto.randomUUID()` guardado en `sessionStorage`. En pantallas estrechas el panel pasa debajo del chat.

- [ ] **Step 1: Write failing test** `DataPanel.test.tsx`: renderiza `QuoteCard` para `get_quote`, un gráfico para `get_history`, y un mensaje de error para `{error:"sin datos"}`.
- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Implementar componentes y estilos; el scroll del chat sigue al último token.
- [ ] **Step 4:** Run `npm test` → PASS; `npm run build` sin errores de tipos.
- [ ] **Step 5: Verificación visual:** con backend y Ollama corriendo, `npm run dev`, preguntar "Compara AAPL y MSFT este año" y comprobar que los tokens llegan progresivamente y el panel se llena. Revisar a ancho de móvil.
- [ ] **Step 6: Commit** `feat: interfaz de chat con panel de datos`.

---

### Task 9: README y cierre

**Files:**
- Modify: `README.md`, `.gitignore` (ya incluye `.superpowers/`; añadir `frontend/node_modules`, `frontend/dist`)

- [ ] **Step 1:** Documentar en `README.md`: requisitos (Ollama + `ollama pull muse-glimmer:30b`, ~18 GB; si el tag cambió, usar el de la página del modelo en Ollama), variables de entorno, comandos (`uv sync`, `uv run fastapi dev main.py`, `cd frontend && npm i && npm run dev`), lista de eventos SSE y aviso de que no es asesoría financiera.
- [ ] **Step 2:** Correr `uv run pytest -v` y `cd frontend && npm test && npm run build`; todo debe pasar.
- [ ] **Step 3: Commit** `docs: README de uso`.

---

## Self-review

- **Cobertura del spec:** MCP con 6 herramientas (T2–T3), agente Ollama + prompt sin comprar/vender (T4), SSE con los 5 eventos (T5–T6), `session_id` y contexto (T4, T6), CORS (T6), React/Vite layout B con Recharts (T7–T8), manejo de fallos de yfinance (T2–T3), README (T9).
- **Riesgo conocido:** la forma exacta de los eventos de resultado de herramienta en `stream_async` no está documentada; T5 Step 1 la verifica contra el SDK instalado antes de escribir los tests.
- **Consistencia de nombres:** `ChatEvent`, `stream_chat`, `to_sse`, `SessionStore.get`, `create_app`, `load_settings` y `Settings` son iguales en todas las tareas.
