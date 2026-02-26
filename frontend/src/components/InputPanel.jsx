import { useState, useMemo } from 'react'
import axios from 'axios'
import CodeInput from './CodeInput'
import StrategyBuilder from './StrategyBuilder'
import BacktestConfig from './BacktestConfig'

const NINJA_SAMPLE = `// Paste your NinjaScript OnBarUpdate strategy here
// Example: SMA crossover
private SMA smaFast;
private SMA smaSlow;

protected override void OnStateChange()
{
    if (State == State.DataLoaded)
    {
        smaFast = SMA(10);
        smaSlow = SMA(50);
    }
}

protected override void OnBarUpdate()
{
    if (BarsInProgress != 0 || CurrentBar < 50)
        return;

    if (CrossAbove(smaFast, smaSlow, 1))
        EnterLong(1, "Long");

    if (CrossBelow(smaFast, smaSlow, 1))
        ExitLong("Long");
}`

const MQL5_SAMPLE = `// Paste your MQL5 Expert Advisor code here
// Example: SMA crossover EA
#include <Trade\\Trade.mqh>
CTrade trade;

input int    FastPeriod = 10;
input int    SlowPeriod = 50;
input double LotSize    = 1.0;

int fastHandle, slowHandle;
double fastBuffer[], slowBuffer[];

int OnInit()
{
    fastHandle = iMA(_Symbol, _Period, FastPeriod, 0, MODE_SMA, PRICE_CLOSE);
    slowHandle = iMA(_Symbol, _Period, SlowPeriod, 0, MODE_SMA, PRICE_CLOSE);
    ArraySetAsSeries(fastBuffer, true);
    ArraySetAsSeries(slowBuffer, true);
    return INIT_SUCCEEDED;
}

void OnTick()
{
    if (CopyBuffer(fastHandle, 0, 0, 3, fastBuffer) < 0) return;
    if (CopyBuffer(slowHandle, 0, 0, 3, slowBuffer) < 0) return;

    double fastMA      = fastBuffer[0];
    double slowMA      = slowBuffer[0];
    double fastMA_prev = fastBuffer[1];
    double slowMA_prev = slowBuffer[1];

    bool crossAbove = fastMA > slowMA && fastMA_prev <= slowMA_prev;
    bool crossBelow = fastMA < slowMA && fastMA_prev >= slowMA_prev;

    if (crossAbove && !PositionSelect(_Symbol))
        trade.Buy(LotSize, _Symbol);

    if (crossBelow && PositionSelect(_Symbol))
        trade.PositionClose(_Symbol);
}`

const SORT_OPTIONS = [
  { key: 'net_pnl',         label: 'Net P&L ($)' },
  { key: 'net_pnl_pct',     label: 'Net P&L %' },
  { key: 'sharpe',          label: 'Sharpe' },
  { key: 'sortino',         label: 'Sortino' },
  { key: 'profit_factor',   label: 'Profit Factor' },
  { key: 'win_rate',        label: 'Win Rate' },
  { key: 'max_drawdown_pct',label: 'Max Drawdown %' },
]

const TABS = [
  { key: 'code',    label: 'NinjaScript' },
  { key: 'mql5',   label: 'MQL5' },
  { key: 'builder', label: 'Builder' },
  { key: 'opt',    label: 'Optimise' },
]

const S = {
  panel: {
    width: 460, minWidth: 420, display: 'flex', flexDirection: 'column',
    background: '#161b22', borderRight: '1px solid #30363d', overflow: 'hidden',
  },
  tabs: {
    display: 'flex', borderBottom: '1px solid #30363d', flexShrink: 0,
  },
  tab: {
    flex: 1, padding: '10px 0', textAlign: 'center', fontSize: 12, fontWeight: 500,
    cursor: 'pointer', color: '#8b949e', background: 'none', border: 'none',
    borderBottom: '2px solid transparent', transition: 'all 0.15s',
  },
  tabActive: {
    color: '#58a6ff', borderBottom: '2px solid #58a6ff',
  },
  body: { flex: 1, minHeight: 0, overflowY: 'auto', padding: 16, display: 'flex', flexDirection: 'column', gap: 12 },
  runBtn: {
    margin: '0 16px 16px', padding: '11px 0', borderRadius: 6, border: 'none',
    background: 'linear-gradient(135deg, #3b82f6, #2563eb)', color: '#fff',
    fontSize: 14, fontWeight: 600, cursor: 'pointer', flexShrink: 0,
    display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 8,
    transition: 'opacity 0.15s',
  },
  runBtnDisabled: { opacity: 0.5, cursor: 'not-allowed' },
  optBtn: {
    background: 'linear-gradient(135deg, #7c3aed, #6d28d9)',
  },
  // Optimise tab styles
  card:     { background: '#0d1117', border: '1px solid #30363d', borderRadius: 8, padding: 12 },
  label:    { fontSize: 11, fontWeight: 600, color: '#8b949e', textTransform: 'uppercase', letterSpacing: '0.5px', marginBottom: 6, display: 'block' },
  select:   { background: '#161b22', border: '1px solid #30363d', borderRadius: 6, color: '#e6edf3', padding: '6px 8px', fontSize: 13, width: '100%', outline: 'none' },
  input:    { background: '#161b22', border: '1px solid #30363d', borderRadius: 6, color: '#e6edf3', padding: '5px 8px', fontSize: 12, width: '100%', outline: 'none' },
  detectBtn: { padding: '7px 14px', borderRadius: 6, border: '1px solid #30363d', background: '#21262d', color: '#e6edf3', fontSize: 12, cursor: 'pointer' },
  paramRow: { display: 'grid', gridTemplateColumns: '1fr 70px 70px 60px 20px', gap: 6, alignItems: 'center', marginBottom: 6 },
  paramName: { fontSize: 12, color: '#58a6ff', fontWeight: 500, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' },
  rmBtn:    { background: 'none', border: 'none', color: '#f85149', cursor: 'pointer', padding: 0, fontSize: 14 },
  badge:    { fontSize: 11, color: '#8b949e', background: '#21262d', border: '1px solid #30363d', borderRadius: 4, padding: '2px 8px', alignSelf: 'flex-start' },
  colHdr:   { fontSize: 10, color: '#484f58', textTransform: 'uppercase', letterSpacing: '0.4px' },
}

export default function InputPanel({ setResults, setLoading, setError, loading, setOptResults }) {
  const [tab, setTab]               = useState('code')
  const [ninjaCode, setNinjaCode]   = useState(NINJA_SAMPLE)
  const [mql5Code,  setMql5Code]    = useState(MQL5_SAMPLE)
  const [builderConfig, setBuilderConfig] = useState(null)
  const [config, setConfig] = useState({
    symbol: 'YM', interval: '5m', start: '2025-12-01', end: '2026-02-25',
    capital: 100000, commission: 0, slippage: 0, csv_data: null,
    fill_on_open: false, spread_ticks: 0, walk_forward: false, wf_split: 0.70,
  })

  // ── Optimise state ──────────────────────────────────────────────────────────
  const [optMode,   setOptMode]   = useState('code')       // which code to optimize
  const [optParams, setOptParams] = useState([])           // [{name, default, min, max, step, enabled}]
  const [sortBy,    setSortBy]    = useState('net_pnl')
  const [detecting, setDetecting] = useState(false)
  const [optLoading, setOptLoading] = useState(false)

  // Combo count preview
  const totalCombos = useMemo(() => {
    const enabled = optParams.filter(p => p.enabled)
    if (!enabled.length) return 0
    return enabled.reduce((acc, p) => {
      const step  = Number(p.step)  || 1
      const min   = Number(p.min)
      const max   = Number(p.max)
      const count = step > 0 && max >= min ? Math.floor((max - min) / step) + 1 : 1
      return acc * count
    }, 1)
  }, [optParams])

  function getOptCode() {
    return optMode === 'mql5' ? mql5Code : ninjaCode
  }

  async function detectParams() {
    const code = getOptCode()
    if (!code.trim()) return
    setDetecting(true)
    try {
      const { data } = await axios.post('/api/parse_params', { mode: optMode, code })
      const detected = (data.params || []).map(p => ({
        name:    p.name,
        default: p.default,
        min:     p.is_int ? Math.max(1, Math.floor(p.default / 2)) : +(p.default * 0.5).toFixed(4),
        max:     p.is_int ? Math.max(2, Math.floor(p.default * 2)) : +(p.default * 2).toFixed(4),
        step:    p.is_int ? Math.max(1, Math.floor(p.default / 5)) : +(p.default * 0.1).toFixed(4),
        enabled: true,
        is_int:  p.is_int,
      }))
      setOptParams(detected)
    } catch (e) {
      console.error('detect params failed', e)
    } finally {
      setDetecting(false)
    }
  }

  function updateParam(name, field, value) {
    setOptParams(ps => ps.map(p => p.name === name ? { ...p, [field]: value } : p))
  }

  function buildParamValues(p) {
    const step  = Number(p.step) || 1
    const min   = Number(p.min)
    const max   = Number(p.max)
    const vals  = []
    for (let v = min; v <= max + 1e-9; v += step) {
      vals.push(p.is_int ? Math.round(v) : +v.toFixed(6))
    }
    return vals
  }

  // ── Run backtest ────────────────────────────────────────────────────────────

  async function runBacktest() {
    setLoading(true)
    setError(null)
    setResults(null)
    try {
      let payload
      if (tab === 'code') {
        payload = { mode: 'code', code: ninjaCode, ...config }
      } else if (tab === 'mql5') {
        payload = { mode: 'mql5', code: mql5Code, ...config }
      } else {
        payload = { mode: 'builder', strategy: builderConfig, ...config }
      }

      const { data } = await axios.post('/api/backtest', payload)
      if (data.error) { setError(data.error); setResults(null) }
      else setResults(data)
    } catch (e) {
      setError(e.response?.data?.detail || e.message || 'Request failed')
    } finally {
      setLoading(false)
    }
  }

  // ── Run optimisation ────────────────────────────────────────────────────────

  async function runOptimise() {
    const enabled = optParams.filter(p => p.enabled)
    if (!enabled.length) { setError('No parameters enabled for optimisation.'); return }
    if (totalCombos > 500) { setError(`Too many combinations (${totalCombos}). Max 500.`); return }

    setOptLoading(true)
    setError(null)
    setResults(null)
    try {
      const opt_params = enabled.map(p => ({
        name:   p.name,
        values: buildParamValues(p),
      }))
      const payload = {
        mode: optMode,
        code: getOptCode(),
        ...config,
        opt_params,
        sort_by: sortBy,
      }
      const { data } = await axios.post('/api/optimize', payload)
      setOptResults?.(data)
    } catch (e) {
      setError(e.response?.data?.detail || e.message || 'Optimisation failed')
    } finally {
      setOptLoading(false)
    }
  }

  const isRunning = loading || optLoading

  return (
    <div style={S.panel}>
      <div style={S.tabs}>
        {TABS.map(t => (
          <button
            key={t.key}
            style={{ ...S.tab, ...(tab === t.key ? S.tabActive : {}) }}
            onClick={() => setTab(t.key)}
          >
            {t.label}
          </button>
        ))}
      </div>

      <div style={S.body}>
        <BacktestConfig config={config} setConfig={setConfig} />

        {tab === 'code'    && <CodeInput code={ninjaCode} setCode={setNinjaCode} />}
        {tab === 'mql5'    && <CodeInput code={mql5Code}  setCode={setMql5Code}  language="mql5" />}
        {tab === 'builder' && <StrategyBuilder config={builderConfig} setConfig={setBuilderConfig} />}

        {tab === 'opt' && (
          <OptimiseConfig
            optMode={optMode} setOptMode={setOptMode}
            optParams={optParams}
            updateParam={updateParam}
            detecting={detecting}
            detectParams={detectParams}
            sortBy={sortBy} setSortBy={setSortBy}
            totalCombos={totalCombos}
            S={S}
          />
        )}
      </div>

      {tab !== 'opt' ? (
        <button
          style={{ ...S.runBtn, ...(isRunning ? S.runBtnDisabled : {}) }}
          onClick={runBacktest}
          disabled={isRunning}
        >
          {loading ? <><Spinner />Running backtest...</> : 'Run Backtest'}
        </button>
      ) : (
        <button
          style={{ ...S.runBtn, ...S.optBtn, ...(isRunning ? S.runBtnDisabled : {}) }}
          onClick={runOptimise}
          disabled={isRunning}
        >
          {optLoading
            ? <><Spinner />Optimising ({totalCombos} combos)...</>
            : `Run Optimisation${totalCombos ? ` (${totalCombos} combos)` : ''}`
          }
        </button>
      )}
    </div>
  )
}

// ── Optimise config sub-panel ─────────────────────────────────────────────────

function OptimiseConfig({ optMode, setOptMode, optParams, updateParam, detecting, detectParams, sortBy, setSortBy, totalCombos, S }) {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      {/* Code source */}
      <div style={S.card}>
        <span style={S.label}>Code Source</span>
        <select style={S.select} value={optMode} onChange={e => setOptMode(e.target.value)}>
          <option value="code">NinjaScript</option>
          <option value="mql5">MQL5</option>
        </select>
      </div>

      {/* Detect params */}
      <div style={S.card}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
          <span style={S.label}>Parameters</span>
          <button style={S.detectBtn} onClick={detectParams} disabled={detecting}>
            {detecting ? 'Detecting…' : '⟳ Detect from code'}
          </button>
        </div>

        {optParams.length === 0 ? (
          <div style={{ fontSize: 12, color: '#484f58', textAlign: 'center', padding: '12px 0' }}>
            Click "Detect" to find numeric parameters in your code.
          </div>
        ) : (
          <>
            {/* Column headers */}
            <div style={{ ...S.paramRow, marginBottom: 2 }}>
              <span style={S.colHdr}>Parameter</span>
              <span style={{ ...S.colHdr, textAlign: 'center' }}>Min</span>
              <span style={{ ...S.colHdr, textAlign: 'center' }}>Max</span>
              <span style={{ ...S.colHdr, textAlign: 'center' }}>Step</span>
              <span />
            </div>

            {optParams.map(p => (
              <div key={p.name} style={{ ...S.paramRow, opacity: p.enabled ? 1 : 0.4 }}>
                <label style={{ display: 'flex', alignItems: 'center', gap: 5, cursor: 'pointer' }}>
                  <input
                    type="checkbox"
                    checked={p.enabled}
                    onChange={e => updateParam(p.name, 'enabled', e.target.checked)}
                  />
                  <span style={S.paramName} title={p.name}>{p.name}</span>
                </label>
                <input style={S.input} type="number" value={p.min}
                  onChange={e => updateParam(p.name, 'min', e.target.value)} />
                <input style={S.input} type="number" value={p.max}
                  onChange={e => updateParam(p.name, 'max', e.target.value)} />
                <input style={S.input} type="number" value={p.step} min={0.0001}
                  onChange={e => updateParam(p.name, 'step', e.target.value)} />
                <button style={S.rmBtn}
                  onClick={() => updateParam(p.name, 'enabled', false)}
                  title="Disable">×</button>
              </div>
            ))}

            {totalCombos > 0 && (
              <div style={{ marginTop: 8, fontSize: 11, color: totalCombos > 500 ? '#f85149' : '#8b949e' }}>
                {totalCombos.toLocaleString()} total combinations
                {totalCombos > 500 && ' — reduce ranges (max 500)'}
              </div>
            )}
          </>
        )}
      </div>

      {/* Sort metric */}
      <div style={S.card}>
        <span style={S.label}>Optimise for</span>
        <select style={S.select} value={sortBy} onChange={e => setSortBy(e.target.value)}>
          {[
            { key: 'net_pnl',         label: 'Net P&L ($)' },
            { key: 'net_pnl_pct',     label: 'Net P&L %' },
            { key: 'sharpe',          label: 'Sharpe Ratio' },
            { key: 'sortino',         label: 'Sortino Ratio' },
            { key: 'profit_factor',   label: 'Profit Factor' },
            { key: 'win_rate',        label: 'Win Rate %' },
            { key: 'max_drawdown_pct',label: 'Min Drawdown %' },
          ].map(o => <option key={o.key} value={o.key}>{o.label}</option>)}
        </select>
      </div>
    </div>
  )
}

function Spinner() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" style={{ animation: 'spin 1s linear infinite' }}>
      <style>{`@keyframes spin { to { transform: rotate(360deg); } }`}</style>
      <circle cx="12" cy="12" r="10" stroke="#ffffff44" strokeWidth="3" />
      <path d="M12 2a10 10 0 0 1 10 10" stroke="#fff" strokeWidth="3" strokeLinecap="round" />
    </svg>
  )
}
