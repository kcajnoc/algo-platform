import { useState, useMemo } from 'react'

const S = {
  card: { background: '#161b22', border: '1px solid #30363d', borderRadius: 8, overflow: 'hidden' },
  toolbar: {
    padding: '8px 14px', borderBottom: '1px solid #30363d',
    display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap',
  },
  title: { fontSize: 12, fontWeight: 600, color: '#8b949e', textTransform: 'uppercase', letterSpacing: '0.5px', flex: 1 },
  filterBtn: (active) => ({
    padding: '3px 10px', borderRadius: 99, fontSize: 11, fontWeight: 500, cursor: 'pointer', border: '1px solid',
    background: active ? '#58a6ff22' : 'transparent',
    color: active ? '#58a6ff' : '#6e7681',
    borderColor: active ? '#58a6ff66' : '#30363d',
  }),
  table: { width: '100%', borderCollapse: 'collapse', fontSize: 12 },
  th: (sorted) => ({
    padding: '8px 14px', textAlign: 'left', fontWeight: 500, borderBottom: '1px solid #21262d',
    whiteSpace: 'nowrap', cursor: 'pointer', userSelect: 'none',
    color: sorted ? '#e6edf3' : '#6e7681',
    background: sorted ? '#0d111744' : 'transparent',
  }),
  td: { padding: '7px 14px', borderBottom: '1px solid #21262d', color: '#e6edf3', whiteSpace: 'nowrap' },
  badge: (dir) => ({
    display: 'inline-block', padding: '1px 7px', borderRadius: 99, fontSize: 11, fontWeight: 600,
    background: dir === 'Long' ? '#3fb95022' : '#f8514922',
    color: dir === 'Long' ? '#3fb950' : '#f85149',
    border: `1px solid ${dir === 'Long' ? '#3fb95044' : '#f8514944'}`,
  }),
  sortArrow: { marginLeft: 4, fontSize: 10, opacity: 0.7 },
}

const COLS = [
  { key: 'entry_time',  label: 'Entry Time',  numeric: false },
  { key: 'exit_time',   label: 'Exit Time',   numeric: false },
  { key: 'direction',   label: 'Direction',   numeric: false },
  { key: 'entry_price', label: 'Entry',       numeric: true  },
  { key: 'exit_price',  label: 'Exit',        numeric: true  },
  { key: 'size',        label: 'Size',        numeric: true  },
  { key: 'pnl',         label: 'P&L',         numeric: true  },
  { key: 'exit_reason', label: 'Exit Reason', numeric: false },
]

const FILTERS = [
  { key: 'all',    label: 'All'   },
  { key: 'wins',   label: 'Wins'  },
  { key: 'losses', label: 'Losses'},
]

export default function TradeTable({ trades = [] }) {
  const [sortKey, setSortKey]   = useState('entry_time')
  const [sortAsc, setSortAsc]   = useState(true)
  const [filter,  setFilter]    = useState('all')

  if (!trades.length) return null

  function handleSort(key) {
    if (sortKey === key) setSortAsc(a => !a)
    else { setSortKey(key); setSortAsc(true) }
  }

  const visible = useMemo(() => {
    let rows = trades
    if (filter === 'wins')   rows = rows.filter(t => t.pnl > 0)
    if (filter === 'losses') rows = rows.filter(t => t.pnl <= 0)

    return [...rows].sort((a, b) => {
      const av = a[sortKey] ?? ''
      const bv = b[sortKey] ?? ''
      const col = COLS.find(c => c.key === sortKey)
      const cmp = col?.numeric
        ? Number(av) - Number(bv)
        : String(av).localeCompare(String(bv))
      return sortAsc ? cmp : -cmp
    })
  }, [trades, filter, sortKey, sortAsc])

  const wins   = trades.filter(t => t.pnl > 0).length
  const losses = trades.filter(t => t.pnl <= 0).length

  return (
    <div style={S.card}>
      <div style={S.toolbar}>
        <span style={S.title}>Trade Log — {trades.length} trades</span>
        {FILTERS.map(f => (
          <button
            key={f.key}
            style={S.filterBtn(filter === f.key)}
            onClick={() => setFilter(f.key)}
          >
            {f.label}
            {f.key === 'wins'   && <span style={{ marginLeft: 5, color: '#3fb950' }}>{wins}</span>}
            {f.key === 'losses' && <span style={{ marginLeft: 5, color: '#f85149' }}>{losses}</span>}
          </button>
        ))}
      </div>

      <div style={{ overflowX: 'auto' }}>
        <table style={S.table}>
          <thead>
            <tr>
              {COLS.map(c => (
                <th key={c.key} style={S.th(sortKey === c.key)} onClick={() => handleSort(c.key)}>
                  {c.label}
                  <span style={S.sortArrow}>
                    {sortKey === c.key ? (sortAsc ? '▲' : '▼') : '⇅'}
                  </span>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {visible.map((t, i) => (
              <tr key={i} style={{ background: i % 2 === 0 ? 'transparent' : '#0d111722' }}>
                <td style={S.td}>{t.entry_time ?? '—'}</td>
                <td style={S.td}>{t.exit_time ?? '—'}</td>
                <td style={S.td}>
                  {t.direction
                    ? <span style={S.badge(t.direction)}>{t.direction}</span>
                    : '—'}
                </td>
                <td style={S.td}>{t.entry_price?.toFixed(2) ?? '—'}</td>
                <td style={S.td}>{t.exit_price?.toFixed(2) ?? '—'}</td>
                <td style={S.td}>{t.size ?? '—'}</td>
                <td style={{
                  ...S.td,
                  color: t.pnl > 0 ? '#3fb950' : t.pnl < 0 ? '#f85149' : '#e6edf3',
                  fontWeight: 600,
                }}>
                  {t.pnl != null ? `${t.pnl >= 0 ? '+' : ''}$${t.pnl.toFixed(2)}` : '—'}
                </td>
                <td style={{ ...S.td, color: '#8b949e' }}>{t.exit_reason ?? '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
