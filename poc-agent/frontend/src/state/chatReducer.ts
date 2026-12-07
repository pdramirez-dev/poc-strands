import type { ChatEvent } from '../lib/sse'

export type Message = { role: 'user' | 'assistant'; text: string; error?: string }
export type PanelItem = { id: string; name: string; result: unknown }
export type RunningTool = { id: string; name: string }

export type ChatState = {
  messages: Message[]
  panel: PanelItem[]
  running: RunningTool[]
  streaming: boolean
  error?: string
}

export type ChatAction =
  | { type: 'send'; text: string }
  | { type: 'event'; event: ChatEvent }
  | { type: 'stop' }
  | { type: 'reset' }

export const initialState: ChatState = { messages: [], panel: [], running: [], streaming: false }

function appendToken(messages: Message[], text: string): Message[] {
  const last = messages[messages.length - 1]
  if (!last || last.role !== 'assistant') return messages
  return [...messages.slice(0, -1), { ...last, text: last.text + text }]
}

export function chatReducer(state: ChatState, action: ChatAction): ChatState {
  switch (action.type) {
    case 'send':
      return {
        ...state,
        messages: [...state.messages, { role: 'user', text: action.text }, { role: 'assistant', text: '' }],
        running: [],
        streaming: true,
        error: undefined,
      }
    case 'stop':
      return { ...state, streaming: false, running: [] }
    case 'reset':
      return initialState
    case 'event': {
      const e = action.event
      switch (e.type) {
        case 'token':
          return { ...state, messages: appendToken(state.messages, e.text) }
        case 'tool_start':
          return { ...state, running: [...state.running, { id: e.id, name: e.name }] }
        case 'tool_result': {
          const item = { id: e.id, name: e.name, result: e.result }
          const exists = state.panel.some((p) => p.id === e.id)
          return {
            ...state,
            running: state.running.filter((r) => r.id !== e.id),
            panel: exists ? state.panel.map((p) => (p.id === e.id ? item : p)) : [...state.panel, item],
          }
        }
        case 'done':
          return { ...state, streaming: false, running: [] }
        case 'error': {
          const last = state.messages.at(-1)
          if (last?.role === 'assistant' && last.text) {
            return {
              ...state,
              messages: [...state.messages.slice(0, -1), { ...last, error: e.message }],
              streaming: false,
              running: [],
            }
          }
          return { ...state, streaming: false, running: [], error: e.message }
        }
      }
    }
  }
}
