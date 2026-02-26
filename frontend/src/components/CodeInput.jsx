import Editor from '@monaco-editor/react'

const S = {
  wrapper: { display: 'flex', flexDirection: 'column', gap: 6 },
  label: {
    fontSize: 11, fontWeight: 600, color: '#8b949e',
    textTransform: 'uppercase', letterSpacing: '0.5px',
  },
  editorBox: {
    border: '1px solid #30363d', borderRadius: 8, overflow: 'hidden', flex: 1,
  },
}

export default function CodeInput({ code, setCode }) {
  return (
    <div style={S.wrapper}>
      <span style={S.label}>NinjaScript Strategy</span>
      <div style={S.editorBox}>
        <Editor
          height="420px"
          defaultLanguage="csharp"
          theme="vs-dark"
          value={code}
          onChange={v => setCode(v || '')}
          options={{
            fontSize: 12,
            minimap: { enabled: false },
            lineNumbers: 'on',
            scrollBeyondLastLine: false,
            wordWrap: 'on',
            padding: { top: 8 },
            smoothScrolling: true,
            cursorBlinking: 'smooth',
          }}
        />
      </div>
    </div>
  )
}
