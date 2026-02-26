import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip,
  Legend, ResponsiveContainer,
} from 'recharts'

const COMPARE_METRICS = [
  { key: 'net_pnl',        label: 'Net P&L ($)',      fmt: v => `$${v?.toLocaleString(undefined, { maximumFractionDigits: 0 })}` },
  { key: 'net_pnl_pct',    label: 'Net P&L %',        fmt: v => `${v?.toFixed(2)}%` },
  { key: 'cagr_pct',       label: 'CAGR %',           fmt: v => v != null ? `${v?.toFixed(2)}%` : '—' },
  { key: 'max_drawdown_pct',label: 'Max Drawdown %',  fmt: v => `${v?.toFixed(2)}%` },
  { key: 'sharpe',         label: 'Sharpe',           fmt: v => v?.toFixed(2) },
  { key: 'sortino',        label: 'Sortino',          fmt: v => v != null ? v?.toFixed(2) : '—' },
  { key: 'calmar',         label: 'Calmar',           fmt: v => v != null ? v?.toFixed(2) : '—' },
  { key: 'win_rate',       label: 'Win Rate',         fmt: v => `${v?.toFixed(1)}%` },
  { key: 'profit_factor',  label: 'Profit Factor',    fmt: v => v?.toFixed(2) },
  { key: 'total_trades',   label: 'Total Trades',     fmt: v => v?.toLocaleString() },
  { key: 'expected_value', label: 'Exp. Value ($)',   fmt: v => v != null ? `$${v?.toFixed(2)}` : '—' },
]

const S = {
  wrap:    { display: 'flex', flexDirection: 'column', gap: 16 },
  empty:   { padding: '40px 0', textAlign: 'center', color: '#484f58', fontSize: 14 },
  chart:   { background: '#161b22', border: '1px solid #30363d', borderRadius: 8, padding: '12px 4px 4px' },
  title:   { fontSize: 12, fontWeight: 600, color: '#8b949e', textTransform: 'uppercase', letterSpacing: '0.5px', marginBottom: 10, paddingLeft: 12 },
  table:   { width: '100%', borderCollapse: 'collapse', fontSize: 12 },
  th:      { padding: '6px 10px', textAlign: 'left', color: '#8b949e', borderBottom: '1px solid #30363d', fontWeight: 600, fontSize: 11 },
  thColor: { display: 'inline-block', width: 8, height: 8, borderRadius: '50%', marginRight: 6 },
  td:      { padding: '5px 10px', borderBottom: '1px solid #21262d', color: '#e6edf3' },
  tdLabel: { padding: '5px 10px', borderBottom: '1px solid #21262d', color: '#8b949e', fontSize: 11 },
  card:    { background: '#161b22', border: '1px solid #30363d', borderRadius: 8, overflow: 'hidden' },
  pinRow:  { display: 'flex', flexWrap: 'wrap', gap: 6, marginBottom: 8 },
  pin:     { display: 'flex', alignItems: 'center', gap: 6, padding: '3px 8px', borderRadius: 4, border: '1px solid #30363d', fontSize: 11 },
  rmBtn:   { background: 'none', border: 'none', color: '#f85149', cursor: 'pointer', padding: '0 2px', fontSize: 13, lineHeight: 1 },
}

function buildOverlayData(runs) {
  // Normalize each run's equity curve to 0-100% of bar count
  const POINTS = 150
  return Array.from({ length: POINTS }, (_, i) => {
    const pt = { _i: i }
    runs.forEach(run => {
      const curve = run.equity_curve || []
      if (!curve.length) return
      const idx = Math.min(Math.floor((i / (POINTS - 1)) * (curve.length - 1)), curve.length - 1)
      pt[run._id] = curve[idx]?.value ?? null
    })
    return pt
  })
}

const CustomTooltip = ({ active, payload, runs }) => {
  if (!active || !payload?.length) return null
  return (
    <div style={{ background: '#161b22', border: '1px solid #30363d', borderRadius: 6, padding: '8px 12px', fontSize: 12 }}>
      {payload.map(p => {
        const run = runs.find(r => String(r._id) === String(p.dataKey))
        return (
          <div key={p.dataKey} style={{ color: p.color, marginBottom: 2 }}>
            {run?._label ?? p.dataKey}: ${p.value?.toLocaleString(undefined, { maximumFractionDigits: 0 })}
          </div>
        )
      })}
    </div>
  )
}

export default function ComparePanel({ pinnedRuns, onRemovePin }) {
  if (!pinnedRuns?.length) {
    return (
      <div style={S.empty}>
        No pinned runs yet.<br />
        Run a backtest and click <strong style={{ color: '#58a6ff' }}>Pin Run</strong> to compare strategies.
      </div>
    )
  }

  const overlayData = buildOverlayData(pinnedRuns)

  // Best value highlight: for drawdown lower is better; for others higher is better
  const lowerBetter = new Set(['max_drawdown_pct'])

  function isBest(runs, metricKey, idx) {
    const vals = runs.map(r => r.metrics?.[metricKey])
    const valid = vals.filter(v => v != null && isFinite(v))
    if (!valid.length) return false
    const best = lowerBetter.has(metricKey) ? Math.min(...valid) : Math.max(...valid)
    return vals[idx] === best
  }

  return (
    <div style={S.wrap}>
      {/* Pinned run chips */}
      <div style={S.pinRow}>
        {pinnedRuns.map(run => (
          <div key={run._id} style={S.pin}>
            <span style={{ ...S.thColor, background: run._color }} />
            <span style={{ color: '#e6edf3' }}>{run._label}</span>
            <button style={S.rmBtn} onClick={() => onRemovePin(run._id)} title="Remove">×</button>
          </div>
        ))}
      </div>

      {/* Overlaid equity curves */}
      <div style={S.chart}>
        <div style={S.title}>Equity Curves (normalized to bar %)</div>
        <ResponsiveContainer width="100%" height={220}>
          <LineChart data={overlayData} margin={{ top: 4, right: 16, bottom: 4, left: 0 }}>
            <CartesianGrid stroke="#21262d" vertical={false} />
            <XAxis dataKey="_i" hide />
            <YAxis
              tickFormatter={v => `$${(v / 1000).toFixed(0)}k`}
              width={54}
              tick={{ fill: '#8b949e', fontSize: 11 }}
              axisLine={false}
              tickLine={false}
            />
            <Tooltip content={<CustomTooltip runs={pinnedRuns} />} />
            {pinnedRuns.map(run => (
              <Line
                key={run._id}
                type="monotone"
                dataKey={run._id}
                stroke={run._color}
                strokeWidth={2}
                dot={false}
                name={run._label}
              />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </div>

      {/* Side-by-side metrics table */}
      <div style={S.card}>
        <div style={{ padding: '10px 12px 6px', ...S.title }}>Metrics Comparison</div>
        <table style={S.table}>
          <thead>
            <tr>
              <th style={{ ...S.th, width: 120 }}>Metric</th>
              {pinnedRuns.map(run => (
                <th key={run._id} style={S.th}>
                  <span style={{ ...S.thColor, background: run._color }} />
                  {run._label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {COMPARE_METRICS.map(({ key, label, fmt }) => (
              <tr key={key}>
                <td style={S.tdLabel}>{label}</td>
                {pinnedRuns.map((run, idx) => {
                  const val  = run.metrics?.[key]
                  const best = isBest(pinnedRuns, key, idx)
                  return (
                    <td key={run._id} style={{
                      ...S.td,
                      color: best ? '#10b981' : '#e6edf3',
                      fontWeight: best ? 600 : 400,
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
