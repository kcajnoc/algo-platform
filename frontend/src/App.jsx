import { useState } from 'react'
import Header from './components/Header'
import InputPanel from './components/InputPanel'
import ResultsPanel from './components/ResultsPanel'

const RUN_COLORS = ['#3b82f6', '#10b981', '#f59e0b', '#ef4444', '#a855f7']

export default function App() {
  const [results, setResults]       = useState(null)
  const [loading, setLoading]       = useState(false)
  const [error, setError]           = useState(null)
  const [pinnedRuns, setPinnedRuns] = useState([])
  const [optResults, setOptResults] = useState(null)

  function pinRun(res) {
    if (!res) return
    setPinnedRuns(prev => {
      const next = prev.slice(-4)  // keep last 4, then add new = max 5
      const label = `${res.symbol} ${res.date_from}`
      const color = RUN_COLORS[next.length % RUN_COLORS.length]
      return [...next, { ...res, _label: label, _color: color, _id: Date.now() }]
    })
  }

  function removePin(id) {
    setPinnedRuns(prev => prev.filter(r => r._id !== id))
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100vh', background: '#0d1117', color: '#e6edf3', overflow: 'hidden' }}>
      <Header />
      <div style={{ display: 'flex', flex: 1, overflow: 'hidden' }}>
        <InputPanel
          setResults={setResults}
          setLoading={setLoading}
          setError={setError}
          loading={loading}
          setOptResults={setOptResults}
        />
        <ResultsPanel
          results={results}
          loading={loading}
          error={error}
          pinnedRuns={pinnedRuns}
          onPin={pinRun}
          onRemovePin={removePin}
          optResults={optResults}
        />
      </div>
    </div>
  )
}
