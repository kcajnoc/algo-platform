const S = {
  header: {
    display: 'flex', alignItems: 'center', justifyContent: 'space-between',
    padding: '0 24px', height: 52, background: '#161b22',
    borderBottom: '1px solid #30363d', flexShrink: 0,
  },
  logo: { display: 'flex', alignItems: 'center', gap: 10 },
  logoIcon: {
    width: 28, height: 28, background: 'linear-gradient(135deg, #3b82f6, #8b5cf6)',
    borderRadius: 6, display: 'flex', alignItems: 'center', justifyContent: 'center',
    fontSize: 14, fontWeight: 700, color: '#fff',
  },
  logoText: { fontSize: 16, fontWeight: 700, color: '#e6edf3', letterSpacing: '-0.3px' },
  logoSub: { fontSize: 11, color: '#8b949e', marginLeft: 2 },
  badge: {
    background: '#1f6feb22', color: '#58a6ff', border: '1px solid #1f6feb44',
    padding: '2px 8px', borderRadius: 99, fontSize: 11, fontWeight: 600,
  },
}

export default function Header() {
  return (
    <header style={S.header}>
      <div style={S.logo}>
        <div style={S.logoIcon}>A</div>
        <div>
          <span style={S.logoText}>AlphaTest</span>
          <span style={S.logoSub}> · Backtester</span>
        </div>
      </div>
      <div style={S.badge}>Beta</div>
    </header>
  )
}
