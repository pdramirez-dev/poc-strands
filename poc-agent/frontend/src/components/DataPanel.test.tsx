import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { DataPanel } from './DataPanel'

const quote = {
  symbol: 'AAPL', name: 'Apple Inc.', price: 347.73, change: -0.5, change_pct: -0.14,
  currency: 'USD', market_cap: 5e12,
}
const points = [{ date: '2026-01-01', close: 1 }, { date: '2026-01-02', close: 2 }]

describe('DataPanel', () => {
  it('muestra un estado vacío sin elementos', () => {
    render(<DataPanel items={[]} />)
    expect(screen.getByText(/aún no se han consultado datos/i)).toBeInTheDocument()
  })

  it('renderiza una tarjeta de cotización para get_quote', () => {
    render(<DataPanel items={[{ id: '1', name: 'get_quote', result: quote }]} />)
    expect(screen.getByText('AAPL')).toBeInTheDocument()
    expect(screen.getByText(/347[.,]73/)).toBeInTheDocument()
    expect(screen.getByText(/-0[.,]14\s?%/)).toBeInTheDocument()
  })

  it('renderiza un gráfico para get_history', () => {
    render(<DataPanel items={[{ id: '2', name: 'get_history', result: { symbol: 'NVDA', period: '1y', points } }]} />)
    expect(screen.getByTestId('price-chart')).toBeInTheDocument()
    expect(screen.getByText(/NVDA/)).toBeInTheDocument()
  })

  it('renderiza un gráfico y las cotizaciones para compare_tickers', () => {
    const result = {
      period: '6mo',
      quotes: [quote, { ...quote, symbol: 'MSFT' }],
      series: { AAPL: points, MSFT: points },
    }
    render(<DataPanel items={[{ id: '3', name: 'compare_tickers', result }]} />)
    expect(screen.getByTestId('price-chart')).toBeInTheDocument()
    expect(screen.getByText('MSFT')).toBeInTheDocument()
  })

  it('muestra un mensaje de error cuando la herramienta devuelve error', () => {
    render(<DataPanel items={[{ id: '4', name: 'get_quote', result: { error: 'Ticker inválido' } }]} />)
    expect(screen.getByText(/Ticker inválido/)).toBeInTheDocument()
  })

  it('lista noticias con enlace', () => {
    const result = { symbol: 'AAPL', items: [{ title: 'Titular', publisher: 'P', link: 'http://x', published: '2026-01-01' }] }
    render(<DataPanel items={[{ id: '5', name: 'get_news', result }]} />)
    expect(screen.getByRole('link', { name: 'Titular' })).toHaveAttribute('href', 'http://x')
  })

  it('no rompe con noticias vacías ni con una herramienta desconocida', () => {
    render(
      <DataPanel items={[
        { id: '6', name: 'get_news', result: { symbol: 'AAPL', items: [] } },
        { id: '7', name: 'otra', result: { a: 1 } },
      ]} />,
    )
    expect(screen.getByText(/sin noticias/i)).toBeInTheDocument()
  })

  it('muestra la comisión del ETF sin redondearla a 2 decimales', () => {
    const result = { symbol: 'SPY', expense_ratio: 0.0945, total_assets: 8e11, category: 'Large Blend', top_holdings: [] }
    render(<DataPanel items={[{ id: '8', name: 'get_etf_info', result }]} />)
    expect(screen.getByText('0,0945%')).toBeInTheDocument()
  })

  it('oculta la capitalización cuando no existe (ETFs)', () => {
    render(<DataPanel items={[{ id: '9', name: 'get_quote', result: { ...quote, market_cap: null } }]} />)
    expect(screen.queryByText(/cap\. de mercado/i)).not.toBeInTheDocument()
  })
})

describe('DataPanel con resultados malformados', () => {
  it.each(['get_news', 'get_history', 'compare_tickers', 'get_etf_info', 'get_fundamentals', 'get_quote'])(
    '%s con {text} no rompe la app y cae al JSON crudo',
    (name) => {
      render(<DataPanel items={[{ id: 'x', name, result: { text: 'Tool execution failed: boom' } }]} />)
      expect(screen.getByText(/Tool execution failed: boom/)).toBeInTheDocument()
    },
  )

  it('una tarjeta rota no afecta a las demás', () => {
    render(
      <DataPanel
        items={[
          { id: 'a', name: 'get_news', result: { text: 'roto' } },
          { id: 'b', name: 'get_quote', result: quote },
        ]}
      />,
    )
    expect(screen.getByText('AAPL')).toBeInTheDocument()
  })
})
