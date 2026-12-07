import { describe, expect, it } from 'vitest'
import { parseSSE, type ChatEvent } from './sse'

function streamOf(...chunks: string[]): ReadableStream<Uint8Array> {
  const enc = new TextEncoder()
  return new ReadableStream({
    start(c) {
      chunks.forEach((x) => c.enqueue(enc.encode(x)))
      c.close()
    },
  })
}

async function collect(body: ReadableStream<Uint8Array>): Promise<ChatEvent[]> {
  const out: ChatEvent[] = []
  for await (const e of parseSSE(body)) out.push(e)
  return out
}

describe('parseSSE', () => {
  it('reconstruye un frame partido en dos chunks', async () => {
    const events = await collect(streamOf('event: token\ndata: {"te', 'xt": "Hola"}\n\n'))
    expect(events).toEqual([{ type: 'token', text: 'Hola' }])
  })

  it('parsea varios frames en un chunk', async () => {
    const events = await collect(
      streamOf(
        'event: tool_start\ndata: {"id": "t1", "name": "get_quote"}\n\n' +
          'event: tool_result\ndata: {"id": "t1", "name": "get_quote", "result": {"price": 1.5}}\n\n' +
          'event: done\ndata: {}\n\n',
      ),
    )
    expect(events).toEqual([
      { type: 'tool_start', id: 't1', name: 'get_quote' },
      { type: 'tool_result', id: 't1', name: 'get_quote', result: { price: 1.5 } },
      { type: 'done' },
    ])
  })

  it('ignora frames con event desconocido o JSON roto', async () => {
    const events = await collect(
      streamOf('event: raro\ndata: {}\n\n', 'event: token\ndata: {roto\n\n', 'event: done\ndata: {}\n\n'),
    )
    expect(events).toEqual([{ type: 'done' }])
  })

  it('conserva saltos de línea y unicode dentro del JSON y tolera CRLF', async () => {
    const events = await collect(streamOf('event: token\r\ndata: {"text": "l\\nñ"}\r\n\r\n'))
    expect(events).toEqual([{ type: 'token', text: 'l\nñ' }])
  })

  it('decodifica un carácter multibyte partido entre chunks', async () => {
    const bytes = new TextEncoder().encode('event: token\ndata: {"text": "ñ"}\n\n')
    const cut = bytes.indexOf(0xc3) + 1
    const body = new ReadableStream<Uint8Array>({
      start(c) {
        c.enqueue(bytes.slice(0, cut))
        c.enqueue(bytes.slice(cut))
        c.close()
      },
    })
    expect(await collect(body)).toEqual([{ type: 'token', text: 'ñ' }])
  })

  it('reconoce CRLF incluso si cada byte llega por separado', async () => {
    const events = await collect(streamOf(...'event: done\r\ndata: {}\r\n\r\n'))
    expect(events).toEqual([{ type: 'done' }])
  })

  it('mapea error', async () => {
    const events = await collect(streamOf('event: error\ndata: {"message": "boom"}\n\n'))
    expect(events).toEqual([{ type: 'error', message: 'boom' }])
  })
})
