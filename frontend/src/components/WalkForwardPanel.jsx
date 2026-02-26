const S = {
  card:     { background: '#161b22', border: '1px solid #30363d', borderRadius: 8, padding: 16 },
  title:    { fontSize: 12, fontWeight: 600, color: '#8b949e', textTransform: 'uppercase', letterSpacing: '0.5px' },
  placeholder: { color: '#484f58', fontSize: 13, marginTop: 12 },
  badge:    {
    display: 'inline-block', padding: '3px 10px', borderRadius: 99,
    fontSize: 12, fontWeight: 700, marginLeft: 10,
  },
  table:    { width: '100%', borderCollapse: 'collapse', marginTop: 12, fontSize: 13 },
  th:       { padding: '6px 10px', textAlign: 'right', color: '#8b949e', fontSize: 11, fontWeight: 500, borderBottom: '1px solid #30363d' },
  thLeft:   { padding: '6px 10px', textAlign: 'left',  color: '#8b949e', fontSize: 11, fontWeight: 500, borderBottom: '1px solid #30363d' },
  td:       { padding: '6px 10px', textAlign: 'right', borderBottom: '1px solid #21262d' },
  tdLeft:   { padding: '6px 10px', textAlign: 'left',  borderBottom: '1px solid #21262d', color: '#8b949e', fontSize: 12 },
  dateRow:  { display: 'flex', gap: 24, marginTop: 10, fontSize: 11, color: '#484f58' },
}

const ROWS = [
  { label: 'Net P&L',      isKey: 'net_pnl',       oosKey: 'net_pnl',       fmt: v => `$${Number(v).toLocaleString()}` },
  { label: 'Net P&L %',    isKey: 'net_pnl_pct',    oosKey: 'net_pnl_pct',    fmt: v => `${v >= 0 ? '+' : ''}${v?.toFixed(2)}%` },
  { label: 'Win Rate',     isKey: 'win_rate',       oosKey: 'win_rate',       fmt: v => `${v?.toFixed(1)}%` },
  { label: 'Profit Factor',isKey: 'profit_factor',  oosKey: 'profit_factor',  fmt: v => v?.toFixed(2) },
  { label: 'Sharpe',       isKey: 'sharpe',         oosKey: 'sharpe',         fmt: v => v?.toFixed(2) },
  { label: 'Max Drawdown', isKey: 'max_drawdown',   oosKey: 'max_drawdown',   fmt: v => `${v?.toFixed(2)}%` },
  { label: 'Trades',       isKey: 'total_trades',   oosKey: 'total_trades',   fmt: v => v },
]

function oosColor(oosVal, isVal, rowLabel) {
  if (oosVal == null || isVal == null || isVal === 0) return '#e6edf3'
  // For drawdown: lower OOS is better
  if (rowLabel === 'Max Drawdown') {
    return oosVal <= isVal * 1.4 ? '#3fb950' : '#f85149'
  }
  const ratio = oosVal / isVal
  return ratio >= 0.6 ? '#3fb950' : '#f85149'
}

export default function WalkForwardPanel({ wf }) {
  if (!wf) {
    return (
      <div style={S.card}>
        <span style={S.title}>Walk-Forward Analysis</span>
        <div style={S.placeholder}>
          Enable Walk-Forward in backtest settings to see IS vs OOS comparison.
        </div>
      </div>
    )
  }

  if (wf.error) {
    return (
      <div style={S.card}>
        <span style={S.title}>Walk-Forward Analysis</span>
        <div style={{ color: '#f85149', fontSize: 13, marginTop: 10 }}>Error: {wf.error}</div>
      </div>
    )
  }

  const { is_metrics: IS, oos_metrics: OOS, wf_efficiency, is_date_range, oos_date_range } = wf
  const effColor = wf_efficiency >= 60 ? '#3fb950' : wf_efficiency >= 0 ? '#d29922' : '#f85149'

  return (
    <div style={S.card}>
      <div style={{ display: 'flex', alignItems: 'center' }}>
        <span style={S.title}>Walk-Forward Analysis</span>
        <span style={{ ...S.badge, background: `${effColor}22`, color: effColor }}>
          WF Efficiency: {wf_efficiency}%
        </span>
      </div>

      <table style={S.table}>
        <thead>
          <tr>
            <th style={S.thLeft}>Metric</th>
            <th style={S.th}>In-Sample (IS)</th>
            <th style={S.th}>Out-of-Sample (OOS)</th>
          </tr>
        </thead>
        <tbody>
          {ROWS.map(row => {
            const isVal  = IS?.[row.isKey]
            const oosVal = OOS?.[row.oosKey]
            const color  = oosColor(oosVal, isVal, row.label)
            return (
              <tr key={row.label}>
                <td style={S.tdLeft}>{row.label}</td>
                <td style={{ ...S.td, color: '#e6edf3' }}>{row.fmt(isVal)}</td>
                <td style={{ ...S.td, color, fontWeight: 600 }}>{row.fmt(oosVal)}</td>
              </tr>
            )
          })}
        </tbody>
      </table>

      <div style={S.dateRow}>
        <span>IS:  <strong style={{ color: '#e6edf3' }}>{is_date_range}</strong></span>
        <span>OOS: <strong style={{ color: '#e6edf3' }}>{oos_date_range}</strong></span>
      </div>
    </div>
  )
}
