import { describe, expect, it } from 'vitest'
import type { ChatEvent } from '../lib/sse'
import { chatReducer, initialState, type ChatState } from './chatReducer'

const send = (s: ChatState, text: string) => chatReducer(s, { type: 'send', text })
const ev = (s: ChatState, event: ChatEvent) => chatReducer(s, { type: 'event', event })

describe('chatReducer', () => {
  it('send agrega user y assistant vacío y enciende streaming', () => {
    const s = send(initialState, 'hola')
    expect(s.messages).toEqual([
      { role: 'user', text: 'hola' },
      { role: 'assistant', text: '' },
    ])
    expect(s.streaming).toBe(true)
    expect(s.error).toBeUndefined()
  })

  it('token acumula en el último mensaje assistant', () => {
    let s = send(initialState, 'hola')
    s = ev(s, { type: 'token', text: 'Ho' })
    s = ev(s, { type: 'token', text: 'la' })
    expect(s.messages[1].text).toBe('Hola')
  })

  it('tool_start registra la herramienta en curso y tool_result la quita', () => {
    let s = send(initialState, 'x')
    s = ev(s, { type: 'tool_start', id: 't1', name: 'get_quote' })
    expect(s.running).toEqual([{ id: 't1', name: 'get_quote' }])
    s = ev(s, { type: 'tool_result', id: 't1', name: 'get_quote', result: { price: 1 } })
    expect(s.running).toEqual([])
  })

  it('tool_result agrega al panel y reemplaza el existente con el mismo id', () => {
    let s = send(initialState, 'x')
    s = ev(s, { type: 'tool_result', id: 't1', name: 'get_quote', result: { price: 1 } })
    s = ev(s, { type: 'tool_result', id: 't2', name: 'get_news', result: { items: [] } })
    s = ev(s, { type: 'tool_result', id: 't1', name: 'get_quote', result: { price: 2 } })
    expect(s.panel).toEqual([
      { id: 't1', name: 'get_quote', result: { price: 2 } },
      { id: 't2', name: 'get_news', result: { items: [] } },
    ])
  })

  it('done apaga streaming', () => {
    const s = ev(send(initialState, 'x'), { type: 'done' })
    expect(s.streaming).toBe(false)
  })

  it('error guarda el mensaje, apaga streaming y limpia herramientas en curso', () => {
    let s = ev(send(initialState, 'x'), { type: 'tool_start', id: 't1', name: 'get_quote' })
    s = ev(s, { type: 'error', message: 'boom' })
    expect(s.error).toBe('boom')
    expect(s.streaming).toBe(false)
    expect(s.running).toEqual([])
  })

  it('stop apaga streaming sin marcar error', () => {
    const s = chatReducer(send(initialState, 'x'), { type: 'stop' })
    expect(s.streaming).toBe(false)
    expect(s.error).toBeUndefined()
  })

  it('el aviso de una respuesta parcial permanece junto al texto al enviar otra pregunta', () => {
    let s = ev(send(initialState, 'hola'), { type: 'token', text: 'parcial' })
    s = ev(s, { type: 'error', message: 'Respuesta incompleta' })
    expect(send(s, 'otra').messages[1]).toEqual({ role: 'assistant', text: 'parcial', error: 'Respuesta incompleta' })
  })

  it('reset vuelve al estado inicial', () => {
    expect(chatReducer(send(initialState, 'x'), { type: 'reset' })).toEqual(initialState)
  })
})
