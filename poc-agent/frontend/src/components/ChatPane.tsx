import { useEffect, useRef, useState } from 'react'
import Markdown from 'react-markdown'
import type { ChatState } from '../state/chatReducer'

const markdownComponents = {
  a: (props: React.ComponentProps<'a'>) => <a {...props} target="_blank" rel="noreferrer noopener" />,
}

type Props = { state: ChatState; onSend: (text: string) => void; onStop: () => void; onReset: () => void }

export function ChatPane({ state, onSend, onStop, onReset }: Props) {
  const [draft, setDraft] = useState('')
  const endRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    endRef.current?.scrollIntoView?.({ block: 'end' })
  }, [state.messages, state.running])

  const last = state.messages[state.messages.length - 1]
  const thinking = state.streaming && state.running.length === 0 && last?.role === 'assistant' && !last.text

  const submit = () => {
    const text = draft.trim()
    if (!text || state.streaming) return
    onSend(text)
    setDraft('')
  }

  return (
    <section className="chat">
      {state.messages.length > 0 && (
        <div className="chat-toolbar">
          <button className="link" onClick={onReset}>Nueva conversación</button>
        </div>
      )}
      <div className="messages" aria-live="polite">
        {state.messages.length === 0 && (
          <p className="muted empty">Pregunta por acciones o ETFs de EE.UU., por ejemplo: «Compara AAPL y MSFT este año».</p>
        )}
        {state.messages.map((m, i) =>
          m.role === 'assistant' && !m.text ? null : (
            <div key={i} className={`bubble ${m.role}`}>
              {m.role === 'assistant' ? <Markdown components={markdownComponents}>{m.text}</Markdown> : m.text}
              {m.error && <div role="alert" className="error">{m.error}</div>}
            </div>
          ),
        )}
        {thinking && <div className="tool-line">Pensando…</div>}
        {state.running.map((t) => (
          <div key={t.id} className="tool-line">🔧 consultando {t.name}…</div>
        ))}
        {state.error && <div role="alert" className="error">{state.error}</div>}
        <div ref={endRef} />
      </div>
      <div className="composer">
        <textarea
          rows={1}
          value={draft}
          placeholder="Pregunta sobre acciones o ETFs…"
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
              e.preventDefault()
              submit()
            }
          }}
        />
        {state.streaming ? (
          <button className="stop" onClick={onStop}>Detener</button>
        ) : (
          <button onClick={submit}>Enviar</button>
        )}
      </div>
      <p className="disclaimer">Información de mercado, no es asesoría financiera.</p>
    </section>
  )
}
