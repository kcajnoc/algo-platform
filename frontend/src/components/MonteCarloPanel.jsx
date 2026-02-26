import {
  ComposedChart, Area, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
} from 'recharts'

const S = {
  card:    { background: '#161b22', border: '1px solid #30363d', borderRadius: 8, padding: 16 },
  title:   { fontSize: 12, fontWeight: 600, color: '#8b949e', textTransform: 'uppercase', letterSpacing: '0.5px' },
  sub:     { fontSize: 11, color: '#484f58', marginLeft: 8 },
  stats:   { display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 8, marginTop: 12 },
  stat:    { background: '#0d1117', borderRadius: 6, padding: '8px 10px' },
  slabel:  { fontSize: 10, color: '#8b949e', marginBottom: 2 },
  svalue:  { fontSize: 14, fontWeight: 700, color: '#e6edf3' },
  tooltip: { background: '#21262d', border: '1px solid #30363d', borderRadius: 6, padding: '8px 12px', fontSize: 12 },
}

function fmt$(v) {
  if (v == null) return '—'
  return `$${Number(v).toLocaleString('en-US', { maximumFractionDigits: 0 })}`
}

const CustomTooltip = ({ active, payload }) => {
  if (!active || !payload?.length) return null
  const d = payload[0]?.payload
  if (!d) return null
  return (
    <div style={S.tooltip}>
      <div style={{ color: '#8b949e', marginBottom: 4 }}>Bar {d.idx}</div>
      <div>P95: <strong style={{ color: '#3b82f6' }}>{fmt$(d.p95)}</strong></div>
      <div>P75: <strong style={{ color: '#3b82f6' }}>{fmt$(d.p75)}</strong></div>
      <div>P50: <strong style={{ color: '#58a6ff' }}>{fmt$(d.p50)}</strong></div>
      <div>P25: <strong style={{ color: '#3b82f6' }}>{fmt$(d.p25)}</strong></div>
      <div>P05: <strong style={{ color: '#3b82f6' }}>{fmt$(d.p5)}</strong></div>
    </div>
  )
}

export default function MonteCarloPanel({ mc }) {
  if (!mc || !mc.percentiles?.length) return null

  const { percentiles, final_equity, max_drawdown, prob_profit, prob_ruin } = mc

  // Sample down chart data to max 100 points for render performance
  const step = Math.max(1, Math.floor(percentiles.length / 100))
  const chartData = percentiles.filter((_, i) => i % step === 0)

  // Y axis domain: zoom to data range with padding
  const allVals = chartData.flatMap(d => [d.p5, d.p95])
  const yMin = Math.floor(Math.min(...allVals) * 0.998)
  const yMax = Math.ceil(Math.max(...allVals)  * 1.002)

  const BG = '#161b22'   // card background color for "erase" fill

  return (
    <div style={S.card}>
      <div style={{ marginBottom: 12 }}>
        <span style={S.title}>Monte Carlo Simulation</span>
        <span style={S.sub}>1,000 simulations · shuffled trade order</span>
      </div>

      <ResponsiveContainer width="100%" height={220}>
        <ComposedChart data={chartData} margin={{ top: 4, right: 8, left: 8, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#21262d" vertical={false} />
          <XAxis dataKey="idx" tick={false} axisLine={false} tickLine={false} />
          <YAxis
            domain={[yMin, yMax]}
            tick={{ fontSize: 10, fill: '#484f58' }}
            tickLine={false} axisLine={false}
            tickFormatter={v => `$${(v / 1000).toFixed(0)}k`}
            width={52}
          />
          <Tooltip content={<CustomTooltip />} />

          {/* Outer band: fill p5→p95 using "erase" trick */}
          <Area type="monotone" dataKey="p95" fill="#3b82f6" fillOpacity={0.12}
                stroke="#3b82f6" strokeOpacity={0.25} strokeWidth={1} dot={false} />
          <Area type="monotone" dataKey="p5"  fill={BG}     fillOpacity={1}
                stroke="#3b82f6" strokeOpacity={0.25} strokeWidth={1} dot={false} />

          {/* Inner band: fill p25→p75 */}
          <Area type="monotone" dataKey="p75" fill="#3b82f6" fillOpacity={0.22}
                stroke="#3b82f6" strokeOpacity={0.45} strokeWidth={1} dot={false} />
          <Area type="monotone" dataKey="p25" fill={BG}     fillOpacity={1}
                stroke="#3b82f6" strokeOpacity={0.45} strokeWidth={1} dot={false} />

          {/* Median line */}
          <Line type="monotone" dataKey="p50" stroke="#58a6ff" strokeWidth={2} dot={false} />
        </ComposedChart>
      </ResponsiveContainer>

      <div style={S.stats}>
        <div style={S.stat}>
          <div style={S.slabel}>P(Profit)</div>
          <div style={{ ...S.svalue, color: prob_profit >= 50 ? '#3fb950' : '#f85149' }}>
            {prob_profit}%
          </div>
        </div>
        <div style={S.stat}>
          <div style={S.slabel}>P(Ruin &lt;50%)</div>
          <div style={{ ...S.svalue, color: prob_ruin <= 5 ? '#3fb950' : '#f85149' }}>
            {prob_ruin}%
          </div>
        </div>
        <div style={S.stat}>
          <div style={S.slabel}>Median Final</div>
          <div style={S.svalue}>{fmt$(final_equity?.p50)}</div>
        </div>
        <div style={S.stat}>
          <div style={S.slabel}>Median Max DD</div>
          <div style={{ ...S.svalue, color: '#f85149' }}>
            {max_drawdown?.p50 != null ? `${max_drawdown.p50.toFixed(1)}%` : '—'}
          </div>
        </div>
      </div>
    </div>
  )
}
