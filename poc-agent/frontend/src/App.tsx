import { useCallback, useReducer, useRef } from 'react'
import { ChatPane } from './components/ChatPane'
import { DataPanel } from './components/DataPanel'
import { streamChat } from './lib/sse'
import { chatReducer, initialState } from './state/chatReducer'
import './App.css'

function getSessionId(): string {
  try {
    const saved = sessionStorage.getItem('session_id')
    if (saved) return saved
    const id = crypto.randomUUID()
    sessionStorage.setItem('session_id', id)
    return id
  } catch {
    return crypto.randomUUID()
  }
}

const sessionId = getSessionId()

export default function App() {
  const [state, dispatch] = useReducer(chatReducer, initialState)
  const abortRef = useRef<AbortController | null>(null)

  const send = useCallback(async (text: string) => {
    const ctrl = new AbortController()
    abortRef.current = ctrl
    dispatch({ type: 'send', text })
    for await (const event of streamChat(sessionId, text, ctrl.signal)) {
      dispatch({ type: 'event', event })
    }
    dispatch({ type: 'stop' })
  }, [])

  const stop = useCallback(() => {
    abortRef.current?.abort()
    dispatch({ type: 'stop' })
  }, [])

  return (
    <div className="app">
      <header>
        <h1>Agente de inversiones</h1>
        <span className="muted">Acciones y ETFs de EE.UU.</span>
      </header>
      <main>
        <ChatPane state={state} onSend={send} onStop={stop} />
        <DataPanel items={state.panel} />
      </main>
    </div>
  )
}
