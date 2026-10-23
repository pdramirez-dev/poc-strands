import { useCallback, useReducer, useRef } from 'react'
import { ChatPane } from './components/ChatPane'
import { DataPanel } from './components/DataPanel'
import { streamChat } from './lib/sse'
import { chatReducer, initialState } from './state/chatReducer'
import './App.css'

export default function App() {
  const [state, dispatch] = useReducer(chatReducer, initialState)
  const abortRef = useRef<AbortController | null>(null)
  // Un id nuevo por carga de página: el chat visible y la memoria del servidor siempre coinciden.
  const sessionRef = useRef(crypto.randomUUID())

  const send = useCallback(async (text: string) => {
    const ctrl = new AbortController()
    abortRef.current = ctrl
    dispatch({ type: 'send', text })
    for await (const event of streamChat(sessionRef.current, text, ctrl.signal)) {
      if (ctrl.signal.aborted) break
      dispatch({ type: 'event', event })
    }
    if (!ctrl.signal.aborted) dispatch({ type: 'stop' })
  }, [])

  const stop = useCallback(() => {
    abortRef.current?.abort()
    dispatch({ type: 'stop' })
  }, [])

  const reset = useCallback(() => {
    abortRef.current?.abort()
    sessionRef.current = crypto.randomUUID()
    dispatch({ type: 'reset' })
  }, [])

  return (
    <div className="app">
      <header>
        <h1>Agente de inversiones</h1>
        <span className="muted">Acciones y ETFs de EE.UU.</span>
      </header>
      <main>
        <ChatPane state={state} onSend={send} onStop={stop} onReset={reset} />
        <DataPanel items={state.panel} />
      </main>
    </div>
  )
}
