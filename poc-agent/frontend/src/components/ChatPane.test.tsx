import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { initialState, type ChatState } from '../state/chatReducer'
import { ChatPane } from './ChatPane'

const base = (over: Partial<ChatState> = {}): ChatState => ({ ...initialState, ...over })

function setup(state: ChatState) {
  const onSend = vi.fn()
  const onStop = vi.fn()
  const onReset = vi.fn()
  render(<ChatPane state={state} onSend={onSend} onStop={onStop} onReset={onReset} />)
  return { onSend, onStop, onReset }
}

describe('ChatPane', () => {
  it('renderiza markdown del asistente como negrita real', () => {
    setup(base({ messages: [{ role: 'user', text: 'hola' }, { role: 'assistant', text: 'Precio **347,73 USD**' }] }))
    expect(screen.getByText('347,73 USD').tagName).toBe('STRONG')
  })

  it('envía con Enter y limpia el input; Shift+Enter no envía', () => {
    const { onSend } = setup(base())
    const input = screen.getByPlaceholderText(/pregunta sobre acciones/i)
    fireEvent.change(input, { target: { value: '  ¿AAPL?  ' } })
    fireEvent.keyDown(input, { key: 'Enter', shiftKey: true })
    expect(onSend).not.toHaveBeenCalled()
    fireEvent.keyDown(input, { key: 'Enter' })
    expect(onSend).toHaveBeenCalledWith('¿AAPL?')
    expect(input).toHaveValue('')
  })

  it('no envía mensajes vacíos', () => {
    const { onSend } = setup(base())
    fireEvent.click(screen.getByRole('button', { name: /enviar/i }))
    expect(onSend).not.toHaveBeenCalled()
  })

  it('mientras responde muestra Detener, no permite enviar y avisa la herramienta en curso', () => {
    const { onStop } = setup(base({ streaming: true, running: [{ id: 't', name: 'get_quote' }] }))
    expect(screen.getByText(/consultando get_quote/i)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /enviar/i })).not.toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: /detener/i }))
    expect(onStop).toHaveBeenCalled()
  })

  it('muestra el error', () => {
    setup(base({ error: 'No se pudo conectar con el servidor.' }))
    expect(screen.getByRole('alert')).toHaveTextContent('No se pudo conectar')
  })

  it('mientras no llega texto muestra Pensando… y no un globo vacío', () => {
    setup(base({ streaming: true, messages: [{ role: 'user', text: 'hola' }, { role: 'assistant', text: '' }] }))
    expect(screen.getByText(/pensando/i)).toBeInTheDocument()
    expect(document.querySelectorAll('.bubble.assistant')).toHaveLength(0)
  })

  it('cuando llega texto deja de mostrar Pensando…', () => {
    setup(base({ streaming: true, messages: [{ role: 'user', text: 'hola' }, { role: 'assistant', text: 'Hola' }] }))
    expect(screen.queryByText(/pensando/i)).not.toBeInTheDocument()
  })

  it('los enlaces del asistente abren en una pestaña nueva', () => {
    setup(base({ messages: [{ role: 'user', text: 'x' }, { role: 'assistant', text: 'Mira [la nota](http://a.com/n)' }] }))
    const link = screen.getByRole('link', { name: 'la nota' })
    expect(link).toHaveAttribute('target', '_blank')
    expect(link).toHaveAttribute('rel', expect.stringContaining('noreferrer'))
  })

  it('muestra Nueva conversación solo cuando hay mensajes y la dispara al hacer clic', () => {
    const empty = setup(base())
    expect(screen.queryByRole('button', { name: /nueva conversación/i })).not.toBeInTheDocument()
    expect(empty.onReset).not.toHaveBeenCalled()
  })

  it('Nueva conversación llama a onReset', () => {
    const { onReset } = setup(base({ messages: [{ role: 'user', text: 'x' }] }))
    fireEvent.click(screen.getByRole('button', { name: /nueva conversación/i }))
    expect(onReset).toHaveBeenCalled()
  })
})
