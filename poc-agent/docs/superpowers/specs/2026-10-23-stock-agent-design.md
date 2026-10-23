# Agente de inversiones en bolsa (Strands + Ollama + FastAPI + React)

## Intención
Un chat con un agente especializado en preguntas y respuestas sobre acciones de EE.UU. y ETFs, que usa datos de mercado actuales y un LLM local (Ollama). Es una POC.

## Objetivos
- Responder preguntas sobre acciones de EE.UU. y ETFs con datos actuales (precio, histórico, fundamentales, noticias, info de ETFs, comparaciones).
- Respuesta en streaming por SSE; nada de request/response.
- LLM local vía Ollama, sin servicios de pago.
- Datos de mercado expuestos por un servidor MCP propio basado en `yfinance`.
- Frontend React + Vite con diseño B: chat a la izquierda y panel lateral de datos consultados (tarjetas de cotización y gráficos) a la derecha.

## No objetivos
- Otros mercados o criptomonedas.
- Autenticación, multiusuario real, persistencia en base de datos, despliegue.
- Ejecutar operaciones o conectarse a un broker.

## Anti-objetivos
- El agente no da órdenes directas de "compra" o "vende". Explica datos y pros y contras, con aviso de que no es asesoría financiera.
- No inventar cifras: si una herramienta falla, lo dice.

## Decisiones del usuario
- Strands Agents SDK (Python), FastAPI, Ollama, servidor MCP para yfinance, SSE, React + Vite, layout B.

## Decisiones del diseñador (supuestos, ajustables)
- Repo existente `poc-agent` (uv, Python >=3.13, ya hay `src/agent` y `src/server` vacíos). Se construye sobre eso; el frontend va en `frontend/` y el servidor MCP en `src/mcp_server/`.
- Servidor MCP con FastMCP (stdio), herramientas: `get_quote`, `get_history`, `get_fundamentals`, `get_news`, `get_etf_info`, `compare_tickers`. Devuelven JSON estructurado.
- Agente Strands con `OllamaModel`, modelo configurable por variable de entorno (por defecto `muse-glimmer:30b`, el modelo abierto de Meta, Apache 2.0, orientado a agentes; decisión del usuario. Meta afirma soporte de tool-calling y Ollama figura como runtime; hay que verificarlo con un smoke test, ver plan Task 6 Step 5), cliente MCP por stdio, prompt de sistema especializado.
- API: `POST /chat/stream` (SSE) con `session_id`; `GET /health`. Contexto por sesión en memoria.
- Eventos SSE: `token`, `tool_start`, `tool_result` (con el payload que alimenta el panel), `done`, `error`.
- Frontend: Recharts para gráficos; el panel se llena con los `tool_result`.
- CORS habilitado para el dev server de Vite.

## Restricciones
- Todo local; sin API keys.
- yfinance es no oficial y puede fallar o limitar peticiones: manejar errores con gracia.

## Queda al constructor
- Estructura interna de módulos, formato exacto de los payloads, estilos, tests (pytest para herramientas con yfinance mockeado y para el stream SSE).
