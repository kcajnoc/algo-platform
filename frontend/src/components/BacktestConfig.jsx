import { useRef } from 'react'

const SYMBOL_GROUPS = [
  { label: 'Futures — Equity', symbols: ['YM', 'ES', 'NQ', 'RTY'] },
  { label: 'Futures — Metals', symbols: ['GC', 'SI', 'HG'] },
  { label: 'Futures — Energy', symbols: ['CL', 'NG', 'BZ'] },
  { label: 'Futures — Grains', symbols: ['ZC', 'ZS', 'ZW'] },
  { label: 'Forex', symbols: ['EURUSD', 'GBPUSD', 'USDJPY', 'AUDUSD', 'USDCHF', 'USDCAD', 'NZDUSD', 'EURGBP', 'EURJPY', 'GBPJPY'] },
  { label: 'Crypto', symbols: ['BTCUSD', 'ETHUSD', 'SOLUSD', 'XRPUSD'] },
]
const INTERVALS = ['1m', '2m', '5m', '15m', '30m', '1h', '1d']

const INTERVAL_LIMIT = {
  '1m': '7 days', '2m': '60 days', '5m': '60 days',
  '15m': '60 days', '30m': '60 days', '1h': '2 years', '1d': 'unlimited',
}

const S = {
  card:     { background: '#0d1117', border: '1px solid #30363d', borderRadius: 8, padding: 12 },
  label:    { fontSize: 11, fontWeight: 600, color: '#8b949e', textTransform: 'uppercase', letterSpacing: '0.5px', marginBottom: 8, display: 'block' },
  grid:     { display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 },
  field:    { display: 'flex', flexDirection: 'column', gap: 4 },
  select:   { background: '#161b22', border: '1px solid #30363d', borderRadius: 6, color: '#e6edf3', padding: '6px 8px', fontSize: 13, width: '100%', outline: 'none' },
  input:    { background: '#161b22', border: '1px solid #30363d', borderRadius: 6, color: '#e6edf3', padding: '6px 8px', fontSize: 13, width: '100%', outline: 'none' },
  inputDis: { background: '#161b22', border: '1px solid #30363d', borderRadius: 6, color: '#484f58', padding: '6px 8px', fontSize: 13, width: '100%', outline: 'none' },
  fieldLabel: { fontSize: 11, color: '#8b949e' },
  csvRow:   { display: 'flex', alignItems: 'center', gap: 8, marginTop: 2 },
  csvBtn:   { background: '#21262d', border: '1px solid #30363d', borderRadius: 6, color: '#8b949e', padding: '5px 10px', fontSize: 12, cursor: 'pointer', whiteSpace: 'nowrap' },
  csvName:  { fontSize: 12, color: '#58a6ff', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' },
  clearBtn: { background: 'none', border: 'none', color: '#f85149', fontSize: 12, cursor: 'pointer', padding: '0 4px', flexShrink: 0 },
  divider:  { gridColumn: '1 / -1', borderTop: '1px solid #21262d', margin: '4px 0' },
  checkRow: { display: 'flex', alignItems: 'center', gap: 6 },
  checkLabel: { fontSize: 12, color: '#8b949e' },
}

export default function BacktestConfig({ config, setConfig }) {
  const set = (k, v) => setConfig(c => ({ ...c, [k]: v }))
  const fileRef = useRef(null)
  const hasCsv = !!config.csv_data

  function handleFile(e) {
    const file = e.target.files?.[0]
    if (!file) return
    const reader = new FileReader()
    reader.onload = ev => { set('csv_data', ev.target.result); set('_csv_filename', file.name) }
    reader.readAsText(file)
  }

  function clearCsv() {
    set('csv_data', null); set('_csv_filename', null)
    if (fileRef.current) fileRef.current.value = ''
  }

  return (
    <div style={S.card}>
      <span style={S.label}>Backtest Settings</span>
      <div style={S.grid}>
        <div style={S.field}>
          <span style={S.fieldLabel}>Symbol</span>
          <select style={S.select} value={config.symbol} onChange={e => set('symbol', e.target.value)}>
            {SYMBOL_GROUPS.map(g => (
              <optgroup key={g.label} label={g.label}>
                {g.symbols.map(s => <option key={s} value={s}>{s}</option>)}
              </optgroup>
            ))}
          </select>
        </div>
        <div style={S.field}>
          <span style={S.fieldLabel}>
            Interval
            <span style={{ marginLeft: 6, color: '#58a6ff', fontWeight: 400, textTransform: 'none', letterSpacing: 0 }}>
              — max {INTERVAL_LIMIT[config.interval] ?? '60 days'}
            </span>
          </span>
          <select style={S.select} value={config.interval} onChange={e => set('interval', e.target.value)}>
            {INTERVALS.map(i => <option key={i}>{i}</option>)}
          </select>
        </div>
        <div style={S.field}>
          <span style={S.fieldLabel}>Start Date</span>
          <input style={hasCsv ? S.inputDis : S.input} type="date" value={config.start}
            onChange={e => set('start', e.target.value)} disabled={hasCsv} />
        </div>
        <div style={S.field}>
          <span style={S.fieldLabel}>End Date</span>
          <input style={hasCsv ? S.inputDis : S.input} type="date" value={config.end}
            onChange={e => set('end', e.target.value)} disabled={hasCsv} />
        </div>

        {/* CSV upload */}
        <div style={{ ...S.field, gridColumn: '1 / -1' }}>
          <span style={S.fieldLabel}>
            CSV Data
            <span style={{ marginLeft: 6, color: '#8b949e', fontWeight: 400, textTransform: 'none', letterSpacing: 0 }}>
              — upload to override date limits
            </span>
          </span>
          <div style={S.csvRow}>
            <button style={S.csvBtn} onClick={() => fileRef.current?.click()}>Choose file</button>
            <input ref={fileRef} type="file" accept=".csv" style={{ display: 'none' }} onChange={handleFile} />
            {hasCsv
              ? <><span style={S.csvName}>{config._csv_filename ?? 'data.csv'}</span>
                  <button style={S.clearBtn} onClick={clearCsv} title="Remove CSV">× Clear</button></>
              : <span style={{ fontSize: 12, color: '#484f58' }}>No file chosen</span>
            }
          </div>
        </div>

        <div style={S.field}>
          <span style={S.fieldLabel}>Commission ($/side)</span>
          <input style={S.input} type="number" value={config.commission}
            onChange={e => set('commission', Number(e.target.value))} step={0.5} min={0} />
        </div>
        <div style={S.field}>
          <span style={S.fieldLabel}>Slippage (ticks/side)</span>
          <input style={S.input} type="number" value={config.slippage}
            onChange={e => set('slippage', Number(e.target.value))} step={1} min={0} />
        </div>

        <div style={{ ...S.field, gridColumn: '1 / -1' }}>
          <span style={S.fieldLabel}>Starting Capital ($)</span>
          <input style={S.input} type="number" value={config.capital}
            onChange={e => set('capital', Number(e.target.value))} step={1000} />
        </div>

        {/* Divider */}
        <div style={S.divider} />

        {/* Fill on Open */}
        <div style={{ ...S.field, gridColumn: '1 / -1' }}>
          <label style={S.checkRow}>
            <input type="checkbox" checked={!!config.fill_on_open}
              onChange={e => set('fill_on_open', e.target.checked)} />
            <span style={S.checkLabel}>Fill on Open — next bar open fills (realistic)</span>
          </label>
        </div>

        {/* Spread */}
        <div style={S.field}>
          <span style={S.fieldLabel}>Spread (ticks/side)</span>
          <input style={S.input} type="number" value={config.spread_ticks ?? 0}
            onChange={e => set('spread_ticks', Number(e.target.value))} step={1} min={0} />
        </div>

        {/* Walk-Forward */}
        <div style={S.field}>
          <label style={{ ...S.checkRow, marginTop: 16 }}>
            <input type="checkbox" checked={!!config.walk_forward}
              onChange={e => set('walk_forward', e.target.checked)} />
            <span style={S.checkLabel}>Walk-Forward Analysis</span>
          </label>
        </div>

        {config.walk_forward && (
          <div style={{ ...S.field, gridColumn: '1 / -1' }}>
            <span style={S.fieldLabel}>IS Split % (In-Sample fraction)</span>
            <input style={S.input} type="number"
              value={Math.round((config.wf_split ?? 0.7) * 100)}
              onChange={e => set('wf_split', Number(e.target.value) / 100)}
              step={5} min={10} max={90} />
          </div>
        )}
      </div>
    </div>
  )
}
