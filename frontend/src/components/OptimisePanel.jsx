import { useState, useMemo } from 'react'

const METRIC_OPTIONS = [
  { key: 'net_pnl',         label: 'Net P&L ($)' },
  { key: 'net_pnl_pct',     label: 'Net P&L %' },
  { key: 'sharpe',          label: 'Sharpe' },
  { key: 'sortino',         label: 'Sortino' },
  { key: 'calmar',          label: 'Calmar' },
  { key: 'profit_factor',   label: 'Profit Factor' },
  { key: 'win_rate',        label: 'Win Rate %' },
  { key: 'max_drawdown_pct',label: 'Max Drawdown %' },
  { key: 'expected_value',  label: 'Exp. Value ($)' },
]

const FMT = {
  net_pnl:          v => `$${v?.toLocaleString(undefined, { maximumFractionDigits: 0 })}`,
  net_pnl_pct:      v => `${v?.toFixed(2)}%`,
  sharpe:           v => v?.toFixed(2),
  sortino:          v => v?.toFixed(2),
  calmar:           v => v?.toFixed(2),
  profit_factor:    v => v?.toFixed(2),
  win_rate:         v => `${v?.toFixed(1)}%`,
  max_drawdown_pct: v => `${v?.toFixed(2)}%`,
  expected_value:   v => `$${v?.toFixed(2)}`,
}

const S = {
  wrap:     { display: 'flex', flexDirection: 'column', gap: 12 },
  row:      { display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' },
  badge:    { fontSize: 11, color: '#8b949e', background: '#21262d', border: '1px solid #30363d', borderRadius: 4, padding: '2px 8px' },
  table:    { width: '100%', borderCollapse: 'collapse', fontSize: 12 },
  th:       { padding: '6px 10px', textAlign: 'left', color: '#8b949e', borderBottom: '1px solid #30363d', fontWeight: 600, fontSize: 11, cursor: 'pointer', userSelect: 'none' },
  td:       { padding: '5px 10px', borderBottom: '1px solid #21262d' },
  card:     { background: '#161b22', border: '1px solid #30363d', borderRadius: 8, overflow: 'hidden' },
  heatWrap: { overflow: 'auto' },
  heatLabel: { fontSize: 10, color: '#8b949e', textAlign: 'center', padding: '2px 4px' },
}

// ── Heatmap (2-param case) ─────────────────────────────────────────────────────

function Heatmap({ results, paramNames, metric, lowerBetter }) {
  if (paramNames.length !== 2) return null
  const [px, py] = paramNames
  const xVals = [...new Set(results.map(r => r.params[px]))].sort((a, b) => a - b)
  const yVals = [...new Set(results.map(r => r.params[py]))].sort((a, b) => a - b)

  const lookup = {}
  results.forEach(r => {
    const key = `${r.params[px]}_${r.params[py]}`
    lookup[key] = r.metrics?.[metric]
  })

  const allVals = Object.values(lookup).filter(v => v != null && isFinite(v))
  const minV = Math.min(...allVals)
  const maxV = Math.max(...allVals)
  const range = maxV - minV || 1

  function cellColor(val) {
    if (val == null) return '#21262d'
    const t = (val - minV) / range  // 0..1, higher = better (or reverse if lowerBetter)
    const intensity = lowerBetter ? 1 - t : t
    // green (good) ↔ red (bad)
    const r = Math.round(255 * (1 - intensity * 0.6))
    const g = Math.round(80 + 120 * intensity)
    const b = Math.round(80 * (1 - intensity))
    return `rgb(${r},${g},${b})`
  }

  return (
    <div style={S.card}>
      <div style={{ padding: '10px 12px 6px', fontSize: 12, fontWeight: 600, color: '#8b949e', textTransform: 'uppercase', letterSpacing: '0.5px' }}>
        Heatmap — {px} vs {py}
      </div>
      <div style={{ ...S.heatWrap, padding: '0 12px 12px' }}>
        <table style={{ borderCollapse: 'collapse', fontSize: 11 }}>
          <thead>
            <tr>
              <th style={S.heatLabel}>{py} ↓ / {px} →</th>
              {xVals.map(x => <th key={x} style={S.heatLabel}>{x}</th>)}
            </tr>
          </thead>
          <tbody>
            {yVals.map(y => (
              <tr key={y}>
                <td style={S.heatLabel}>{y}</td>
                {xVals.map(x => {
                  const val = lookup[`${x}_${y}`]
                  const fmt = FMT[metric] || (v => v?.toFixed(2))
                  return (
                    <td key={x} style={{
                      background: cellColor(val),
                      padding: '4px 8px',
                      textAlign: 'center',
                      color: '#fff',
                      fontSize: 10,
                      minWidth: 52,
                      border: '1px solid #0d1117',
                    }}>
                      {val != null ? fmt(val) : '—'}
                    </td>
                  )
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

// ── Results table ──────────────────────────────────────────────────────────────

export default function OptimisePanel({ optResults }) {
  const [sortKey, setSortKey] = useState(null)
  const [sortAsc, setSortAsc] = useState(false)

  if (!optResults) return (
    <div style={{ padding: '40px 0', textAlign: 'center', color: '#484f58', fontSize: 14 }}>
      Configure parameters and click <strong style={{ color: '#58a6ff' }}>Run Optimisation</strong> in the left panel.
    </div>
  )

  const { results = [], param_names = [], sort_by, total } = optResults
  const lowerBetter = sort_by === 'max_drawdown_pct'

  const COLS = [
    ...param_names.map(n => ({ key: `p_${n}`, label: n, numeric: true,
      val: r => r.params[n] })),
    { key: 'net_pnl',         label: 'Net P&L',     numeric: true, val: r => r.metrics?.net_pnl,         fmt: FMT.net_pnl },
    { key: 'net_pnl_pct',     label: 'P&L %',       numeric: true, val: r => r.metrics?.net_pnl_pct,     fmt: FMT.net_pnl_pct },
    { key: 'sharpe',          label: 'Sharpe',       numeric: true, val: r => r.metrics?.sharpe,          fmt: FMT.sharpe },
    { key: 'max_drawdown_pct',label: 'Max DD %',     numeric: true, val: r => r.metrics?.max_drawdown_pct,fmt: FMT.max_drawdown_pct },
    { key: 'win_rate',        label: 'Win Rate',     numeric: true, val: r => r.metrics?.win_rate,        fmt: FMT.win_rate },
    { key: 'profit_factor',   label: 'Prof. Factor', numeric: true, val: r => r.metrics?.profit_factor,   fmt: FMT.profit_factor },
    { key: 'trade_count',     label: 'Trades',       numeric: true, val: r => r.trade_count,              fmt: v => v?.toLocaleString() },
  ]

  function handleSort(key) {
    if (sortKey === key) setSortAsc(a => !a)
    else { setSortKey(key); setSortAsc(false) }
  }

  const sorted = useMemo(() => {
    if (!sortKey) return results
    const col = COLS.find(c => c.key === sortKey)
    return [...results].sort((a, b) => {
      const av = col.val(a) ?? (sortAsc ? Infinity : -Infinity)
      const bv = col.val(b) ?? (sortAsc ? Infinity : -Infinity)
      return sortAsc ? av - bv : bv - av
    })
  }, [results, sortKey, sortAsc])

  const icon = k => k === sortKey ? (sortAsc ? ' ▲' : ' ▼') : ' ⇅'

  const validResults = results.filter(r => !r.error && r.metrics)

  return (
    <div style={S.wrap}>
      <div style={S.row}>
        <span style={S.badge}>{total} combinations</span>
        <span style={S.badge}>{validResults.length} valid</span>
        <span style={S.badge}>Sorted by: {METRIC_OPTIONS.find(m => m.key === sort_by)?.label ?? sort_by}</span>
      </div>

      {/* Heatmap if exactly 2 params */}
      {param_names.length === 2 && validResults.length > 0 && (
        <Heatmap
          results={validResults}
          paramNames={param_names}
          metric={sort_by}
          lowerBetter={lowerBetter}
        />
      )}

      {/* Results table */}
      <div style={S.card}>
        <div style={{ overflowX: 'auto' }}>
          <table style={S.table}>
            <thead>
              <tr>
                <th style={S.th}>#</th>
                {COLS.map(c => (
                  <th key={c.key} style={S.th} onClick={() => handleSort(c.key)}>
                    {c.label}{icon(c.key)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {sorted.map((row, i) => (
                <tr key={i} style={{ background: i === 0 && !sortKey ? '#1c2128' : 'transparent' }}>
                  <td style={{ ...S.td, color: '#484f58' }}>{i + 1}</td>
                  {COLS.map(c => {
                    const val = c.val(row)
                    const text = val == null ? '—' : (c.fmt ? c.fmt(val) : val)
                    const isParam = c.key.startsWith('p_')
                    return (
                      <td key={c.key} style={{
                        ...S.td,
                        color: isParam ? '#58a6ff' : (val == null ? '#484f58' : '#e6edf3'),
                        fontWeight: isParam ? 500 : 400,
                      }}>
                        {row.error && !isParam ? <span style={{ color: '#f85149' }}>error</span> : text}
                      </td>
                    )
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
