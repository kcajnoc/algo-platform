import { useState, useEffect } from 'react'
import MetricsGrid from './MetricsGrid'
import EquityChart from './EquityChart'
import TradeTable from './TradeTable'
import MonteCarloPanel from './MonteCarloPanel'
import WalkForwardPanel from './WalkForwardPanel'
import ComparePanel from './ComparePanel'
import OptimisePanel from './OptimisePanel'

const S = {
  panel:   { flex: 1, display: 'flex', flexDirection: 'column', overflow: 'hidden', background: '#0d1117' },
  empty:   { flex: 1, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', color: '#484f58', gap: 12 },
  emptyIcon: { fontSize: 40, opacity: 0.4 },
  emptyText: { fontSize: 14, color: '#6e7681' },
  error:   { margin: 16, padding: 12, background: '#f8514922', border: '1px solid #f8514944', borderRadius: 8, color: '#f85149', fontSize: 13 },
  content: { flex: 1, minHeight: 0, overflowY: 'auto', padding: 16, display: 'flex', flexDirection: 'column', gap: 16 },
  loader:  { flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center', flexDirection: 'column', gap: 12, color: '#8b949e' },
  loaderBar: { width: 200, height: 3, background: '#21262d', borderRadius: 99, overflow: 'hidden' },
  infoBar: { padding: '6px 16px', background: '#161b22', borderBottom: '1px solid #30363d', fontSize: 12, color: '#8b949e', display: 'flex', gap: 16, flexShrink: 0, alignItems: 'center' },
  pinBtn:  { marginLeft: 'auto', padding: '3px 10px', borderRadius: 4, border: '1px solid #30363d', background: '#21262d', color: '#8b949e', fontSize: 11, cursor: 'pointer', display: 'flex', alignItems: 'center', gap: 4 },
  tabs:    { display: 'flex', borderBottom: '1px solid #30363d', flexShrink: 0, background: '#161b22' },
  tab:     { padding: '8px 18px', fontSize: 12, fontWeight: 500, cursor: 'pointer', color: '#8b949e', background: 'none', border: 'none', borderBottom: '2px solid transparent', transition: 'all 0.15s' },
  tabActive: { color: '#58a6ff', borderBottom: '2px solid #58a6ff' },
}

const TABS = ['Overview', 'Monte Carlo', 'Walk-Forward', 'Compare', 'Optimise']

export default function ResultsPanel({ results, loading, error, pinnedRuns = [], onPin, onRemovePin, optResults }) {
  const [activeTab, setActiveTab] = useState('Overview')

  // Auto-switch to Optimise tab when opt results arrive (if no backtest results)
  useEffect(() => {
    if (optResults && !results) setActiveTab('Optimise')
    if (optResults && results)  setActiveTab('Optimise')
  }, [optResults])

  if (loading) return (
    <div style={S.panel}>
      <div style={S.loader}>
        <div style={{ fontSize: 13, color: '#8b949e' }}>Running backtest...</div>
        <div style={S.loaderBar}>
          <div style={{ height: '100%', background: '#3b82f6', borderRadius: 99, animation: 'progress 1.5s ease-in-out infinite', width: '40%' }} />
        </div>
        <style>{`@keyframes progress { 0% { transform: translateX(-100%); } 100% { transform: translateX(600%); } }`}</style>
      </div>
    </div>
  )

  if (error) return (
    <div style={S.panel}>
      <div style={S.error}><strong>Backtest Error</strong><br />{error}</div>
    </div>
  )

  if (!results && !optResults) return (
    <div style={S.panel}>
      <div style={S.empty}>
        <div style={S.emptyIcon}>📊</div>
        <div style={S.emptyText}>Configure your strategy and click Run Backtest</div>
      </div>
    </div>
  )


  return (
    <div style={S.panel}>
      {/* Info bar — only shown when backtest results exist */}
      {results && (
        <div style={S.infoBar}>
          <span><span style={{ color: '#58a6ff' }}>{results.symbol}</span></span>
          <span>Data: <span style={{ color: '#e6edf3' }}>{results.date_from} → {results.date_to}</span></span>
          <span>Bars: <span style={{ color: '#e6edf3' }}>{results.bars?.toLocaleString()}</span></span>
          <button style={S.pinBtn} onClick={() => { onPin?.(results); setActiveTab('Compare') }}>
            📌 Pin Run
            {pinnedRuns.length > 0 && (
              <span style={{ background: '#3b82f622', color: '#3b82f6', borderRadius: 4, padding: '0 4px', marginLeft: 2 }}>
                {pinnedRuns.length}
              </span>
            )}
          </button>
        </div>
      )}

      {/* Tab bar */}
      <div style={S.tabs}>
        {TABS.map(t => (
          <button
            key={t}
            style={{ ...S.tab, ...(activeTab === t ? S.tabActive : {}) }}
            onClick={() => setActiveTab(t)}
          >
            {t}
            {t === 'Walk-Forward' && results?.walk_forward && !results.walk_forward.error && (
              <span style={{ marginLeft: 5, fontSize: 10, background: '#3b82f622', color: '#3b82f6', borderRadius: 4, padding: '1px 5px' }}>
                ON
              </span>
            )}
            {t === 'Compare' && pinnedRuns.length > 0 && (
              <span style={{ marginLeft: 5, fontSize: 10, background: '#3b82f622', color: '#3b82f6', borderRadius: 4, padding: '1px 5px' }}>
                {pinnedRuns.length}
              </span>
            )}
            {t === 'Optimise' && optResults && (
              <span style={{ marginLeft: 5, fontSize: 10, background: '#7c3aed22', color: '#a855f7', borderRadius: 4, padding: '1px 5px' }}>
                {optResults.total}
              </span>
            )}
          </button>
        ))}
      </div>

      {/* Tab content */}
      <div style={S.content}>
        {activeTab === 'Overview' && results && (
          <>
            <MetricsGrid metrics={results.metrics} />
            <EquityChart equity={results.equity_curve} trades={results.trades} />
            <TradeTable trades={results.trades} />
          </>
        )}

        {activeTab === 'Monte Carlo' && results && (
          <MonteCarloPanel mc={results.monte_carlo} />
        )}

        {activeTab === 'Walk-Forward' && results && (
          <WalkForwardPanel wf={results.walk_forward} />
        )}

        {activeTab === 'Compare' && (
          <ComparePanel pinnedRuns={pinnedRuns} onRemovePin={onRemovePin} />
        )}

        {activeTab === 'Optimise' && (
          <OptimisePanel optResults={optResults} />
        )}
      </div>
    </div>
  )
}
