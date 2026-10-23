import { fmtCompact, fmtNum, fmtPct } from '../lib/format'

export type Quote = {
  symbol: string
  name?: string | null
  price: number
  change?: number | null
  change_pct?: number | null
  currency?: string | null
  market_cap?: number | null
}

export function QuoteCard({ quote }: { quote: Quote }) {
  const dir = (quote.change ?? 0) >= 0 ? 'up' : 'down'
  return (
    <div className="quote">
      <div className="quote-head">
        <strong className="quote-symbol">{quote.symbol}</strong>
        <span className="muted">{quote.name}</span>
      </div>
      <div className="quote-price">
        {fmtNum(quote.price)} <small>{quote.currency}</small>
      </div>
      <div className={`quote-change ${dir}`}>
        {fmtNum(quote.change)} ({fmtPct(quote.change_pct)})
      </div>
      {quote.market_cap != null && (
        <div className="muted small">Cap. de mercado {fmtCompact(quote.market_cap)}</div>
      )}
    </div>
  )
}
