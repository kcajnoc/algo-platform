const S = {
  section:  { display: 'flex', flexDirection: 'column', gap: 6 },
  heading:  {
    fontSize: 10, fontWeight: 700, color: '#484f58', textTransform: 'uppercase',
    letterSpacing: '0.8px', marginBottom: 2,
  },
  grid:     { display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 8 },
  card:     {
    background: '#161b22', border: '1px solid #30363d', borderRadius: 8,
    padding: '10px 12px', display: 'flex', flexDirection: 'column', gap: 3,
  },
  label:    { fontSize: 10, color: '#8b949e', fontWeight: 500 },
  value:    { fontSize: 17, fontWeight: 700, letterSpacing: '-0.4px', lineHeight: 1.2 },
  sub:      { fontSize: 10, color: '#8b949e' },
}

function fmt(v, type) {
  if (v == null || (typeof v === 'number' && isNaN(v))) return '—'
  if (type === 'dollar') {
    const sign = v >= 0 ? '+' : ''
    return `${sign}$${Math.abs(v).toLocaleString('en-US', { maximumFractionDigits: 0 })}`
  }
  if (type === 'pct')   return `${v >= 0 ? '+' : ''}${Number(v).toFixed(2)}%`
  if (type === 'ratio') return Number(v).toFixed(2)
  if (type === 'int')   return Math.round(v).toLocaleString()
  if (type === 'min')   return v > 60 ? `${(v / 60).toFixed(1)}h` : `${Math.round(v)}m`
  return v
}

function color(v, invert = false) {
  if (v == null || (typeof v === 'number' && isNaN(v))) return '#e6edf3'
  const pos = invert ? v < 0 : v > 0
  const neg = invert ? v > 0 : v < 0
  return pos ? '#3fb950' : neg ? '#f85149' : '#e6edf3'
}

function Card({ label, value, type, sub, colorVal, invert = false }) {
  const cv = colorVal !== undefined ? colorVal : value
  return (
    <div style={S.card}>
      <span style={S.label}>{label}</span>
      <span style={{ ...S.value, color: color(cv, invert) }}>{fmt(value, type)}</span>
      {sub != null && <span style={S.sub}>{sub}</span>}
    </div>
  )
}

function Section({ title, children }) {
  return (
    <div style={S.section}>
      <div style={S.heading}>{title}</div>
      <div style={S.grid}>{children}</div>
    </div>
  )
}

export default function MetricsGrid({ metrics: m = {} }) {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>

      <Section title="Returns">
        <Card label="Net P&L"         value={m.net_pnl}         type="dollar" sub={fmt(m.net_pnl_pct, 'pct')} />
        <Card label="CAGR"            value={m.cagr}            type="pct"    sub="Annualised" />
        <Card label="Recovery Factor" value={m.recovery_factor} type="ratio"  sub="Net PnL / Max DD $" />
        <Card label="Gross Profit"    value={m.gross_profit}    type="dollar" sub={`Gross Loss: $${Math.abs(m.gross_loss ?? 0).toLocaleString()}`} />
      </Section>

      <Section title="Risk">
        <Card label="Max Drawdown" value={m.max_drawdown != null ? -Math.abs(m.max_drawdown) : null}
              type="pct" sub={m.max_drawdown_dollar != null ? `$${Math.round(m.max_drawdown_dollar).toLocaleString()}` : ''} invert />
        <Card label="Sharpe"       value={m.sharpe}   type="ratio" sub="Annualised" />
        <Card label="Sortino"      value={m.sortino}  type="ratio" sub="Downside std" />
        <Card label="Calmar"       value={m.calmar}   type="ratio" sub="CAGR / Max DD" />
        <Card label="VaR 95%"      value={m.var_95}   type="dollar" sub="Worst 5% trade" invert />
        <Card label="CVaR 95%"     value={m.cvar_95}  type="dollar" sub="Avg below VaR" invert />
      </Section>

      <Section title="Trade Stats">
        <Card label="Total Trades"  value={m.total_trades}    type="int"   sub={`${m.trading_days ?? 0} days`} colorVal={0} />
        <Card label="Win Rate"      value={m.win_rate}        type="pct"   sub={`${m.won ?? 0}W / ${m.lost ?? 0}L`} />
        <Card label="Profit Factor" value={m.profit_factor}   type="ratio" sub="Gross W / Gross L" />
        <Card label="Payoff Ratio"  value={m.payoff_ratio}    type="ratio" sub="Avg win / Avg loss" />
        <Card label="Exp. Value"    value={m.expected_value}  type="dollar" sub="Per trade" />
        <Card label="Avg Win"       value={m.avg_win}         type="dollar" sub="Per trade" />
        <Card label="Avg Loss"      value={m.avg_loss}        type="dollar" sub="Per trade" />
        <Card label="Max Consec W"  value={m.max_consec_wins} type="int"   sub={`Max Consec L: ${m.max_consec_losses ?? 0}`} colorVal={0} />
      </Section>

    </div>
  )
}
