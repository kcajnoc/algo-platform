import {
  ComposedChart, Area, Line, XAxis, YAxis, CartesianGrid,
  Tooltip, ResponsiveContainer, ReferenceLine,
} from 'recharts'

const CARD_BG = '#161b22'

const S = {
  card:         { background: CARD_BG, border: '1px solid #30363d', borderRadius: 8, padding: 16 },
  title:        { fontSize: 12, fontWeight: 600, color: '#8b949e', textTransform: 'uppercase', letterSpacing: '0.5px', marginBottom: 8 },
  legend:       { display: 'flex', alignItems: 'center', gap: 16, marginBottom: 10, flexWrap: 'wrap' },
  legendItem:   { display: 'flex', alignItems: 'center', gap: 5, fontSize: 11, color: '#8b949e' },
  legendDot:    (color, hollow) => ({
    width: 10, height: 10, borderRadius: '50%',
    background: hollow ? 'transparent' : color,
    border: hollow ? `2px solid ${color}` : 'none',
  }),
  maxDdBadge:   { marginLeft: 'auto', fontSize: 11, fontWeight: 600, color: '#f85149', background: '#f8514911', border: '1px solid #f8514933', borderRadius: 6, padding: '2px 8px' },
  tooltip:      { background: '#21262d', border: '1px solid #30363d', borderRadius: 6, padding: '8px 12px', minWidth: 140 },
  tooltipLabel: { fontSize: 11, color: '#8b949e', marginBottom: 4 },
  tooltipRow:   { fontSize: 12, fontWeight: 600 },
  tooltipDiv:   { borderTop: '1px solid #30363d', marginTop: 6, paddingTop: 6 },
  tooltipTrade: { fontSize: 11, marginTop: 3 },
}

/** Build running peak + drawdown series */
function buildSeries(equity) {
  let peak = -Infinity
  return equity.map(pt => {
    if (pt.value > peak) peak = pt.value
    const dd = peak > 0 ? ((pt.value - peak) / peak) * 100 : 0
    return { ...pt, peak, drawdown: dd, entries: [], exits: [] }
  })
}

function maxDdPoint(series) {
  return series.reduce((w, pt) => (pt.drawdown < w.drawdown ? pt : w), series[0])
}

/** Normalize "2025-12-01T09:30:00" / "2025-12-01 09:30:00" → "2025-12-01 09:30" */
const norm = d => d ? String(d).replace('T', ' ').slice(0, 16) : ''

/** Map trades onto nearest series points; mutates the series entries[]/exits[] arrays */
function attachTrades(series, trades) {
  if (!trades?.length) return

  // date-string → series index lookup (first match wins)
  const lookup = {}
  series.forEach((pt, i) => {
    const k = norm(pt.date)
    if (!(k in lookup)) lookup[k] = i
  })

  trades.forEach(t => {
    const ei = lookup[norm(t.entry_time)]
    if (ei != null) series[ei].entries.push(t)
    const xi = lookup[norm(t.exit_time)]
    if (xi != null) series[xi].exits.push(t)
  })
}

/* ── Custom dot renderer ─────────────────────────────────────────────────── */
function EntryArrow({ cx, cy, direction }) {
  const color = direction === 'Long' ? '#3fb950' : '#f85149'
  // Triangle: Long = pointing up, Short = pointing down
  const path = direction === 'Long'
    ? `M${cx},${cy - 13} L${cx + 5},${cy - 5} L${cx - 5},${cy - 5} Z`
    : `M${cx},${cy + 13} L${cx + 5},${cy + 5} L${cx - 5},${cy + 5} Z`
  return <path d={path} fill={color} stroke={CARD_BG} strokeWidth={1} />
}

function ExitDot({ cx, cy, pnl }) {
  const color = pnl > 0 ? '#3fb950' : '#f85149'
  return <circle cx={cx} cy={cy} r={5} fill={color} stroke={CARD_BG} strokeWidth={1.5} />
}

const TradeDot = (props) => {
  const { cx, cy, payload } = props
  if (!payload) return null
  const entries = payload.entries || []
  const exits   = payload.exits   || []
  if (!entries.length && !exits.length) return null

  return (
    <g>
      {entries.map((t, i) => (
        <EntryArrow key={`en${i}`} cx={cx} cy={cy} direction={t.direction} />
      ))}
      {exits.map((t, i) => (
        <ExitDot key={`ex${i}`} cx={cx} cy={cy} pnl={t.pnl} />
      ))}
    </g>
  )
}

/* ── Tooltip ─────────────────────────────────────────────────────────────── */
const CustomTooltip = ({ active, payload, label }) => {
  if (!active || !payload?.length) return null
  const eq      = payload.find(p => p.dataKey === 'value')
  const dd      = payload.find(p => p.dataKey === 'drawdown')
  const pt      = eq?.payload || {}
  const entries = pt.entries || []
  const exits   = pt.exits   || []
  const hasMarkers = entries.length || exits.length

  return (
    <div style={S.tooltip}>
      <div style={S.tooltipLabel}>{label}</div>
      {eq && (
        <div style={{ ...S.tooltipRow, color: '#58a6ff' }}>
          ${Number(eq.value).toLocaleString()}
        </div>
      )}
      {dd && dd.value < -0.01 && (
        <div style={{ fontSize: 11, color: '#f85149', marginTop: 2 }}>
          DD {dd.value.toFixed(1)}%
        </div>
      )}

      {hasMarkers && <div style={S.tooltipDiv} />}

      {entries.map((t, i) => (
        <div key={`en${i}`} style={{ ...S.tooltipTrade, color: t.direction === 'Long' ? '#3fb950' : '#f85149' }}>
          {t.direction === 'Long' ? '▲' : '▼'} Entry {t.direction} @ {t.entry_price?.toFixed(2)}
        </div>
      ))}
      {exits.map((t, i) => (
        <div key={`ex${i}`} style={{ ...S.tooltipTrade, color: t.pnl > 0 ? '#3fb950' : '#f85149' }}>
          ● Exit {t.direction} {t.pnl >= 0 ? '+' : ''}${t.pnl?.toFixed(2)}
        </div>
      ))}
    </div>
  )
}

/* ── Main component ──────────────────────────────────────────────────────── */
export default function EquityChart({ equity = [], trades = [] }) {
  if (!equity.length) return null

  const series = buildSeries(equity)
  attachTrades(series, trades)

  const startVal  = equity[0].value
  const endVal    = equity[equity.length - 1].value
  const lineColor = endVal >= startVal ? '#3fb950' : '#f85149'
  const worstPt   = maxDdPoint(series)
  const hasDD     = worstPt.drawdown < -0.01

  const values  = equity.map(e => e.value)
  const yMin    = Math.min(...values)
  const yMax    = Math.max(...values)
  const pad     = (yMax - yMin) * 0.08 || 2000
  const yBottom = yMin - pad

  const hasMarkers = trades.length > 0

  return (
    <div style={S.card}>
      <div style={S.title}>Equity Curve</div>

      <div style={S.legend}>
        <div style={S.legendItem}>
          <div style={S.legendDot(lineColor, false)} />
          Equity
        </div>
        {hasDD && (
          <div style={S.legendItem}>
            <div style={{ width: 10, height: 10, borderRadius: 2, background: '#f8514944' }} />
            Drawdown
          </div>
        )}
        {hasMarkers && (
          <>
            <div style={S.legendItem}>
              <svg width="10" height="10" style={{ overflow: 'visible' }}>
                <path d="M5,0 L10,9 L0,9 Z" fill="#3fb950" />
              </svg>
              Long entry
            </div>
            <div style={S.legendItem}>
              <svg width="10" height="10" style={{ overflow: 'visible' }}>
                <path d="M5,10 L10,1 L0,1 Z" fill="#f85149" />
              </svg>
              Short entry
            </div>
            <div style={S.legendItem}>
              <div style={S.legendDot('#3fb950', false)} />
              Exit (win)
            </div>
            <div style={S.legendItem}>
              <div style={S.legendDot('#f85149', false)} />
              Exit (loss)
            </div>
          </>
        )}
        {hasDD && (
          <div style={S.maxDdBadge}>Max DD {worstPt.drawdown.toFixed(1)}%</div>
        )}
      </div>

      <ResponsiveContainer width="100%" height={260}>
        <ComposedChart data={series} margin={{ top: 16, right: 8, left: 8, bottom: 0 }}>
          <defs>
            <linearGradient id="ddFill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#f85149" stopOpacity={0.4} />
              <stop offset="100%" stopColor="#f85149" stopOpacity={0.05} />
            </linearGradient>
          </defs>

          <CartesianGrid strokeDasharray="3 3" stroke="#21262d" vertical={false} />
          <XAxis
            dataKey="date" tick={{ fontSize: 10, fill: '#484f58' }}
            tickLine={false} axisLine={false} interval="preserveStartEnd"
          />
          <YAxis
            yAxisId="eq"
            tick={{ fontSize: 10, fill: '#484f58' }} tickLine={false} axisLine={false}
            tickFormatter={v => `$${(v / 1000).toFixed(0)}k`} width={52}
            domain={[yBottom, yMax + pad]}
          />
          <YAxis yAxisId="dd" hide domain={[-100, 0]} />

          <Tooltip content={<CustomTooltip />} />

          <ReferenceLine yAxisId="eq" y={startVal} stroke="#30363d" strokeDasharray="4 4" />

          {hasDD && (
            <ReferenceLine
              yAxisId="eq" x={worstPt.date}
              stroke="#f8514955" strokeDasharray="3 3"
              label={{ value: `${worstPt.drawdown.toFixed(1)}%`, position: 'insideTopRight', fontSize: 9, fill: '#f85149' }}
            />
          )}

          {/* Erase-fill drawdown shading */}
          <Area yAxisId="eq" type="monotone" dataKey="peak"
            stroke="none" fill="url(#ddFill)" fillOpacity={1}
            dot={false} activeDot={false} baseValue={yBottom} legendType="none" />
          <Area yAxisId="eq" type="monotone" dataKey="value"
            stroke="none" fill={CARD_BG} fillOpacity={1}
            dot={false} activeDot={false} baseValue={yBottom} legendType="none" />

          {/* Drawdown % hidden series for tooltip */}
          <Line yAxisId="dd" type="monotone" dataKey="drawdown"
            stroke="none" dot={false} activeDot={false} legendType="none" />

          {/* Equity line with trade marker dots */}
          <Line
            yAxisId="eq" type="monotone" dataKey="value" stroke={lineColor}
            strokeWidth={2}
            dot={<TradeDot />}
            activeDot={{ r: 4, fill: lineColor }}
          />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  )
}
