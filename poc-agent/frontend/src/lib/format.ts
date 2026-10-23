const nf2 = new Intl.NumberFormat('es-ES', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
const nf4 = new Intl.NumberFormat('es-ES', { minimumFractionDigits: 2, maximumFractionDigits: 4 })
const compact = new Intl.NumberFormat('es-ES', { notation: 'compact', maximumFractionDigits: 2 })

export const fmtNum = (n: number | null | undefined) => (n == null ? '—' : nf2.format(n))
export const fmtCompact = (n: number | null | undefined) => (n == null ? '—' : compact.format(n))
export const fmtPct = (n: number | null | undefined) =>
  n == null ? '—' : `${n > 0 ? '+' : ''}${n.toFixed(2).replace('.', ',')}%`
export const fmtPrecise = (n: number | null | undefined) => (n == null ? '—' : nf4.format(n))
