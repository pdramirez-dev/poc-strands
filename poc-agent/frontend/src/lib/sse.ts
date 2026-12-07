export type ChatEvent =
  | { type: 'token'; text: string }
  | { type: 'tool_start'; id: string; name: string }
  | { type: 'tool_result'; id: string; name: string; result: unknown }
  | { type: 'done' }
  | { type: 'error'; message: string }

const API_URL: string = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'

function toEvent(name: string, data: Record<string, unknown>): ChatEvent | null {
  switch (name) {
    case 'token':
      return { type: 'token', text: String(data.text ?? '') }
    case 'tool_start':
      return { type: 'tool_start', id: String(data.id), name: String(data.name) }
    case 'tool_result':
      return { type: 'tool_result', id: String(data.id), name: String(data.name), result: data.result }
    case 'done':
      return { type: 'done' }
    case 'error':
      return { type: 'error', message: String(data.message ?? 'Error desconocido') }
    default:
      return null
  }
}

function parseFrame(frame: string): ChatEvent | null {
  let name = ''
  const data: string[] = []
  for (const line of frame.split('\n')) {
    if (line.startsWith('event:')) name = line.slice(6).trim()
    else if (line.startsWith('data:')) data.push(line.slice(5).trimStart())
  }
  if (!name || data.length === 0) return null
  try {
    return toEvent(name, JSON.parse(data.join('\n')))
  } catch {
    return null
  }
}

export async function* parseSSE(body: ReadableStream<Uint8Array>): AsyncGenerator<ChatEvent> {
  const reader = body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  try {
    for (;;) {
      const { value, done } = await reader.read()
      buffer = (buffer + decoder.decode(value, { stream: !done })).replace(/\r\n/g, '\n')
      let sep: number
      while ((sep = buffer.indexOf('\n\n')) !== -1) {
        const event = parseFrame(buffer.slice(0, sep))
        buffer = buffer.slice(sep + 2)
        if (event) yield event
      }
      if (done) break
    }
  } finally {
    await reader.cancel().catch(() => {})
    reader.releaseLock()
  }
}

export async function* streamChat(
  sessionId: string,
  message: string,
  signal?: AbortSignal,
): AsyncGenerator<ChatEvent> {
  let res: Response
  try {
    res = await fetch(`${API_URL}/chat/stream`, {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ session_id: sessionId, message }),
      signal,
    })
  } catch {
    if (signal?.aborted) return
    yield { type: 'error', message: 'No se pudo conectar con el servidor.' }
    return
  }
  if (!res.ok || !res.body) {
    yield { type: 'error', message: `El servidor respondió ${res.status}.` }
    return
  }
  try {
    for await (const event of parseSSE(res.body)) {
      if (signal?.aborted) return
      yield event
      if (event.type === 'done' || event.type === 'error') return
    }
  } catch {
    // Un error de lectura y un cierre prematuro dejan el mismo turno incompleto.
  }
  if (!signal?.aborted) {
    yield { type: 'error', message: 'Respuesta incompleta. Se interrumpió la conexión con el servidor.' }
  }
}
