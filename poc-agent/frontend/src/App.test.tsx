import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const ids: string[] = []
vi.mock('./lib/sse', () => ({
  streamChat: async function* (sessionId: string) {
    ids.push(sessionId)
    yield { type: 'token', text: 'ok' }
    yield { type: 'done' }
  },
}))

import App from './App'

async function ask(text: string) {
  fireEvent.change(screen.getByPlaceholderText(/pregunta sobre acciones/i), { target: { value: text } })
  fireEvent.click(screen.getByRole('button', { name: /enviar/i }))
  await waitFor(() => expect(screen.getByRole('button', { name: /enviar/i })).toBeInTheDocument())
}

describe('App', () => {
  beforeEach(() => {
    ids.length = 0
    sessionStorage.clear()
  })

  it('Nueva conversación vacía el chat y rota el session_id', async () => {
    render(<App />)
    await ask('hola')
    await ask('otra')
    expect(ids[0]).toBe(ids[1])
    fireEvent.click(screen.getByRole('button', { name: /nueva conversación/i }))
    expect(screen.queryByText('hola')).not.toBeInTheDocument()
    await ask('de nuevo')
    expect(ids[2]).not.toBe(ids[0])
  })

  it('cada carga de la página empieza con un session_id nuevo (el chat visible y el servidor coinciden)', async () => {
    const first = render(<App />)
    await ask('hola')
    first.unmount()
    render(<App />)
    await ask('hola')
    expect(ids[1]).not.toBe(ids[0])
  })
})
