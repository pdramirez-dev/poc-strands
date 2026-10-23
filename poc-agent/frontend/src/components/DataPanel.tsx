import { Component, type ReactNode } from 'react'
import { fmtCompact, fmtNum, fmtPrecise } from '../lib/format'
import type { PanelItem } from '../state/chatReducer'
import { PriceChart, type Point } from './PriceChart'
import { QuoteCard, type Quote } from './QuoteCard'

type Obj = Record<string, any> // eslint-disable-line @typescript-eslint/no-explicit-any

const EXPECTED_KEYS: Record<string, string> = {
  get_quote: 'price',
  get_history: 'points',
  compare_tickers: 'quotes',
  get_fundamentals: 'symbol',
  get_news: 'items',
  get_etf_info: 'top_holdings',
}

/** Un resultado sin la clave principal de su herramienta no se pinta como tarjeta. */
const shapeOk = (name: string, result: Obj) => !(name in EXPECTED_KEYS) || EXPECTED_KEYS[name] in result

function Body({ name, result }: { name: string; result: Obj }) {
  switch (name) {
    case 'get_quote':
      return <QuoteCard quote={result as Quote} />
    case 'get_history':
      return (
        <>
          <h3>{result.symbol} · {result.period}</h3>
          <PriceChart series={{ [result.symbol]: result.points as Point[] }} />
        </>
      )
    case 'compare_tickers':
      return (
        <>
          <h3>Comparación · {result.period}</h3>
          <div className="quotes">
            {(result.quotes as Quote[]).map((q) => <QuoteCard key={q.symbol} quote={q} />)}
          </div>
          <PriceChart series={result.series as Record<string, Point[]>} />
        </>
      )
    case 'get_fundamentals':
      return (
        <>
          <h3>Fundamentales · {result.symbol}</h3>
          <dl>
            <dt>P/E</dt><dd>{fmtNum(result.pe_ratio)}</dd>
            <dt>P/E esperado</dt><dd>{fmtNum(result.forward_pe)}</dd>
            <dt>EPS</dt><dd>{fmtNum(result.eps)}</dd>
            <dt>Dividendo</dt><dd>{result.dividend_yield == null ? '—' : `${fmtNum(result.dividend_yield)}%`}</dd>
            <dt>Margen</dt><dd>{result.profit_margin == null ? '—' : `${fmtNum(result.profit_margin * 100)}%`}</dd>
            <dt>Cap. de mercado</dt><dd>{fmtCompact(result.market_cap)}</dd>
            <dt>Sector</dt><dd>{result.sector ?? '—'}</dd>
          </dl>
        </>
      )
    case 'get_news':
      return (
        <>
          <h3>Noticias · {result.symbol}</h3>
          {result.items.length === 0 ? (
            <p className="muted">Sin noticias recientes.</p>
          ) : (
            <ul className="news">
              {result.items.map((n: Obj, i: number) => (
                <li key={i}>
                  {n.link ? <a href={n.link} target="_blank" rel="noreferrer">{n.title}</a> : n.title}
                  <span className="muted small"> {n.publisher}</span>
                </li>
              ))}
            </ul>
          )}
        </>
      )
    case 'get_etf_info':
      return (
        <>
          <h3>ETF · {result.symbol}</h3>
          <dl>
            <dt>Comisión</dt><dd>{result.expense_ratio == null ? '—' : `${fmtPrecise(result.expense_ratio)}%`}</dd>
            <dt>Activos</dt><dd>{fmtCompact(result.total_assets)}</dd>
            <dt>Categoría</dt><dd>{result.category ?? '—'}</dd>
          </dl>
          <table>
            <tbody>
              {(result.top_holdings as Obj[]).map((h) => (
                <tr key={h.symbol}>
                  <td>{h.symbol}</td><td className="muted">{h.name}</td>
                  <td className="num">{h.weight == null ? '—' : `${fmtNum(h.weight * 100)}%`}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )
    default:
      return <pre>{JSON.stringify(result, null, 2)}</pre>
  }
}

/** Si una tarjeta no puede pintar un resultado inesperado, cae al JSON crudo sin tumbar la app. */
class CardBoundary extends Component<{ raw: unknown; children: ReactNode }, { failed: boolean }> {
  state = { failed: false }
  static getDerivedStateFromError() {
    return { failed: true }
  }
  render() {
    return this.state.failed ? <pre>{JSON.stringify(this.props.raw, null, 2)}</pre> : this.props.children
  }
}

export function DataPanel({ items }: { items: PanelItem[] }) {
  return (
    <aside className="panel" aria-label="Datos consultados">
      <div className="label">Datos consultados</div>
      {items.length === 0 && <p className="muted">Aún no se han consultado datos.</p>}
      {items.map((it) => {
        const result = (it.result ?? {}) as Obj
        return (
          <section className="card" key={it.id}>
            {result.error ? (
              <p className="error-text">No se pudo consultar {it.name}: {String(result.error)}</p>
            ) : (
              <CardBoundary raw={it.result}>
                {shapeOk(it.name, result) ? <Body name={it.name} result={result} /> : <pre>{JSON.stringify(it.result, null, 2)}</pre>}
              </CardBoundary>
            )}
          </section>
        )
      })}
    </aside>
  )
}
