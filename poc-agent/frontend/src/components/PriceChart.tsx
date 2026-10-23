import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

export type Point = { date: string; close: number }

const COLORS = ['#2563eb', '#d97706', '#059669', '#9333ea', '#dc2626']

/** Una serie se muestra en precio; varias, como % de variación desde el inicio para poder compararlas. */
export function PriceChart({ series }: { series: Record<string, Point[]> }) {
  const names = Object.keys(series)
  const normalize = names.length > 1
  const byDate = new Map<string, Record<string, number | string>>()
  for (const name of names) {
    const base = series[name][0]?.close
    for (const p of series[name]) {
      const row = byDate.get(p.date) ?? { date: p.date }
      row[name] = normalize && base ? Number(((p.close / base - 1) * 100).toFixed(2)) : p.close
      byDate.set(p.date, row)
    }
  }
  const data = [...byDate.values()].sort((a, b) => String(a.date).localeCompare(String(b.date)))

  return (
    <div className="chart" data-testid="price-chart">
      <ResponsiveContainer width="100%" height={220}>
        <LineChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
          <XAxis dataKey="date" tick={{ fontSize: 11 }} minTickGap={32} />
          <YAxis
            tick={{ fontSize: 11 }}
            domain={['auto', 'auto']}
            width={48}
            unit={normalize ? '%' : undefined}
          />
          <Tooltip />
          {normalize && <Legend />}
          {names.map((n, i) => (
            <Line key={n} dataKey={n} dot={false} strokeWidth={2} stroke={COLORS[i % COLORS.length]} />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </div>
  )
}
