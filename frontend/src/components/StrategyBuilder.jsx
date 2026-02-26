import { useState, useEffect } from 'react'

const INDICATORS = ['SMA', 'EMA', 'ATR', 'RSI', 'Close', 'Open', 'High', 'Low']
const OPERATORS  = ['crosses_above', 'crosses_below', '>', '<', '>=', '<=']
const STOP_TYPES = ['Points', 'ATR Multiple', 'Percent']
const TP_TYPES   = ['Points', 'ATR Multiple', 'R Multiple']

const defaultCondition = () => ({
  id: Date.now() + Math.random(),
  indA: 'SMA', periodA: 10,
  operator: 'crosses_above',
  indB: 'SMA', periodB: 50,
  value: '',
})

const S = {
  card: { background: '#0d1117', border: '1px solid #30363d', borderRadius: 8, padding: 12, display: 'flex', flexDirection: 'column', gap: 10 },
  label: { fontSize: 11, fontWeight: 600, color: '#8b949e', textTransform: 'uppercase', letterSpacing: '0.5px' },
  row: { display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' },
  select: { background: '#161b22', border: '1px solid #30363d', borderRadius: 5, color: '#e6edf3', padding: '4px 6px', fontSize: 12, outline: 'none' },
  numInput: { background: '#161b22', border: '1px solid #30363d', borderRadius: 5, color: '#e6edf3', padding: '4px 6px', fontSize: 12, width: 56, outline: 'none' },
  addBtn: { background: '#21262d', border: '1px solid #30363d', borderRadius: 5, color: '#8b949e', padding: '4px 10px', fontSize: 12, cursor: 'pointer' },
  removeBtn: { background: 'none', border: 'none', color: '#f85149', fontSize: 14, cursor: 'pointer', lineHeight: 1, padding: '0 4px' },
  sectionTitle: { fontSize: 12, fontWeight: 600, color: '#e6edf3', marginBottom: 2 },
  grid2: { display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 6 },
  field: { display: 'flex', flexDirection: 'column', gap: 3 },
  fieldLabel: { fontSize: 11, color: '#8b949e' },
  divider: { borderTop: '1px solid #30363d', margin: '2px 0' },
}

function ConditionRow({ cond, onChange, onRemove }) {
  const useValue = ['>', '<', '>=', '<='].includes(cond.operator)
  return (
    <div style={S.row}>
      <select style={S.select} value={cond.indA} onChange={e => onChange({ ...cond, indA: e.target.value })}>
        {INDICATORS.map(i => <option key={i}>{i}</option>)}
      </select>
      {!['Close','Open','High','Low'].includes(cond.indA) &&
        <input style={S.numInput} type="number" value={cond.periodA}
          onChange={e => onChange({ ...cond, periodA: Number(e.target.value) })} />}
      <select style={S.select} value={cond.operator} onChange={e => onChange({ ...cond, operator: e.target.value })}>
        {OPERATORS.map(o => <option key={o}>{o}</option>)}
      </select>
      {useValue ? (
        <input style={S.numInput} type="number" value={cond.value}
          placeholder="val"
          onChange={e => onChange({ ...cond, value: e.target.value })} />
      ) : (
        <>
          <select style={S.select} value={cond.indB} onChange={e => onChange({ ...cond, indB: e.target.value })}>
            {INDICATORS.map(i => <option key={i}>{i}</option>)}
          </select>
          {!['Close','Open','High','Low'].includes(cond.indB) &&
            <input style={S.numInput} type="number" value={cond.periodB}
              onChange={e => onChange({ ...cond, periodB: Number(e.target.value) })} />}
        </>
      )}
      <button style={S.removeBtn} onClick={onRemove}>✕</button>
    </div>
  )
}

export default function StrategyBuilder({ setConfig }) {
  const [longConds,  setLongConds]  = useState([defaultCondition()])
  const [shortConds, setShortConds] = useState([defaultCondition()])
  const [exits, setExits] = useState({
    stop_type: 'Points', stop_value: 100,
    tp_type: 'R Multiple', tp_value: 1.5,
    eod_exit: true, eod_time: '15:45',
  })

  // Push config up whenever anything changes
  useEffect(() => {
    setConfig({ long_conditions: longConds, short_conditions: shortConds, exits })
  }, [longConds, shortConds, exits])

  const addCond = (setter) => setter(c => [...c, defaultCondition()])
  const updateCond = (setter, id, val) => setter(c => c.map(x => x.id === id ? val : x))
  const removeCond = (setter, id) => setter(c => c.filter(x => x.id !== id))
  const setExit = (k, v) => setExits(e => ({ ...e, [k]: v }))

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>

      {/* Long Entry */}
      <div style={S.card}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <span style={{ ...S.sectionTitle, color: '#3fb950' }}>Long Entry Conditions</span>
          <button style={S.addBtn} onClick={() => addCond(setLongConds)}>+ Add</button>
        </div>
        {longConds.map(c => (
          <ConditionRow key={c.id} cond={c}
            onChange={v => updateCond(setLongConds, c.id, v)}
            onRemove={() => removeCond(setLongConds, c.id)} />
        ))}
      </div>

      {/* Short Entry */}
      <div style={S.card}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <span style={{ ...S.sectionTitle, color: '#f85149' }}>Short Entry Conditions</span>
          <button style={S.addBtn} onClick={() => addCond(setShortConds)}>+ Add</button>
        </div>
        {shortConds.map(c => (
          <ConditionRow key={c.id} cond={c}
            onChange={v => updateCond(setShortConds, c.id, v)}
            onRemove={() => removeCond(setShortConds, c.id)} />
        ))}
      </div>

      {/* Exit Rules */}
      <div style={S.card}>
        <span style={S.sectionTitle}>Exit Rules</span>
        <div style={S.grid2}>
          <div style={S.field}>
            <span style={S.fieldLabel}>Stop Loss Type</span>
            <select style={S.select} value={exits.stop_type} onChange={e => setExit('stop_type', e.target.value)}>
              {STOP_TYPES.map(t => <option key={t}>{t}</option>)}
            </select>
          </div>
          <div style={S.field}>
            <span style={S.fieldLabel}>Stop Value</span>
            <input style={{ ...S.numInput, width: '100%' }} type="number" value={exits.stop_value}
              onChange={e => setExit('stop_value', Number(e.target.value))} />
          </div>
          <div style={S.field}>
            <span style={S.fieldLabel}>Take Profit Type</span>
            <select style={S.select} value={exits.tp_type} onChange={e => setExit('tp_type', e.target.value)}>
              {TP_TYPES.map(t => <option key={t}>{t}</option>)}
            </select>
          </div>
          <div style={S.field}>
            <span style={S.fieldLabel}>TP Value</span>
            <input style={{ ...S.numInput, width: '100%' }} type="number" value={exits.tp_value}
              onChange={e => setExit('tp_value', Number(e.target.value))} />
          </div>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginTop: 4 }}>
          <input type="checkbox" id="eod" checked={exits.eod_exit}
            onChange={e => setExit('eod_exit', e.target.checked)} />
          <label htmlFor="eod" style={{ fontSize: 12, color: '#8b949e', cursor: 'pointer' }}>
            End-of-day exit at
          </label>
          <input style={{ ...S.numInput, width: 68 }} type="time" value={exits.eod_time}
            onChange={e => setExit('eod_time', e.target.value)} />
        </div>
      </div>
    </div>
  )
}
