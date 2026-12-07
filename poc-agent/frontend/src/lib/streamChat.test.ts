import { afterEach, describe, expect, it, vi } from 'vitest'
import { streamChat, type ChatEvent } from './sse'

async function collect(gen: AsyncGenerator<ChatEvent>) {
  const out: ChatEvent[] = []
  for await (const e of gen) out.push(e)
  return out
}

function sseBody(text: string) {
  return new ReadableStream<Uint8Array>({
    start(c) {
      c.enqueue(new TextEncoder().encode(text))
      c.close()
    },
  })
}

afterEach(() => vi.unstubAllGlobals())

describe('streamChat', () => {
  it('hace POST con session_id y message y entrega los eventos', async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(sseBody('event: done\ndata: {}\n\n'), { status: 200 }))
    vi.stubGlobal('fetch', fetchMock)
    const events = await collect(streamChat('s1', 'hola'))
    expect(events).toEqual([{ type: 'done' }])
    const [url, init] = fetchMock.mock.calls[0]
    expect(String(url)).toMatch(/\/chat\/stream$/)
    expect(init.method).toBe('POST')
    expect(JSON.parse(init.body)).toEqual({ session_id: 's1', message: 'hola' })
  })

  it('un error HTTP se convierte en evento error', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('x', { status: 422 })))
    expect(await collect(streamChat('s1', 'hola'))).toEqual([{ type: 'error', message: 'El servidor respondió 422.' }])
  })

  it('conserva el fragmento y avisa si el cuerpo termina antes de done', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(sseBody('event: token\ndata: {"text":"parcial"}\n\n'))))
    expect(await collect(streamChat('s1', 'hola'))).toEqual([
      { type: 'token', text: 'parcial' },
      { type: 'error', message: expect.stringContaining('Respuesta incompleta') },
    ])
  })

  it('un error del servidor termina el turno una sola vez', async () => {
    const body = sseBody('event: error\ndata: {"message":"Error del modelo"}\n\nevent: done\ndata: {}\n\n')
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(body)))
    expect(await collect(streamChat('s1', 'hola'))).toEqual([{ type: 'error', message: 'Error del modelo' }])
  })

  it('detener después del primer fragmento no marca la respuesta como error', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(sseBody('event: token\ndata: {"text":"hola"}\n\n'))))
    const ctrl = new AbortController()
    const events = streamChat('s1', 'hola', ctrl.signal)
    expect((await events.next()).value).toEqual({ type: 'token', text: 'hola' })
    ctrl.abort()
    expect(await collect(events)).toEqual([])
  })

  it('si el servidor no responde se convierte en evento error', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
    const events = await collect(streamChat('s1', 'hola'))
    expect(events).toEqual([{ type: 'error', message: 'No se pudo conectar con el servidor.' }])
  })

  it('si el usuario aborta no emite error', async () => {
    const ctrl = new AbortController()
    ctrl.abort()
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new DOMException('aborted', 'AbortError')))
    expect(await collect(streamChat('s1', 'hola', ctrl.signal))).toEqual([])
  })
})
