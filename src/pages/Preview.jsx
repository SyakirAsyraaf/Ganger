// src/pages/Preview.jsx
import { useState, useEffect } from 'react'
import { useNavigate, useLocation } from 'react-router-dom'
import Topbar from '../components/Topbar'
import Stepper from '../components/Stepper'
import Panel from '../components/Panel'
import StatusPill from '../components/StatusPill'
import * as I from '../components/Icons'
import { migrateProject } from '../services/migrationService'

function fileId(file, index) {
  return file?.id || file?.path || file?.filename || file?.original_path || file?.original_name || `file-${index}`
}

function normalizeFile(file, index) {
  const name = file.original_name || file.filename || file.path || `file-${index}`
  const type = (file.original_type || file.type || '').toLowerCase()
  const isXml = type.includes('xml') || name.endsWith('.xml')
  return {
    id: fileId(file, index),
    original_name: name,
    original_type: file.original_type || file.type || 'file',
    original_code: file.original_code || file.content || '',
    swift_name: file.swift_name || name.replace(/\.(xml|kt|java|gradle|kts|properties)$/i, '.swift'),
    swift_type: file.swift_type || (isXml ? 'SwiftUI View' : 'Swift'),
    swift_code: file.swift_code || '',
    category: file.category || (isXml ? 'UI Layout' : 'Business Logic'),
    verification: file.verification || 'Pending',
  }
}

export default function Preview() {
  const nav = useNavigate()
  const location = useLocation()

  const [loading, setLoading] = useState(false)
  const [activeTab, setActiveTab] = useState('ui')
  const [files, setFiles] = useState([])
  const [selectedId, setSelectedId] = useState(null)
  const [error, setError] = useState('')
  const [metrics, setMetrics] = useState({ duration: 0, score: 0 })

  const scope = location.state?.scope || 'all'
  const repoName = location.state?.repoName || 'Project'

  const activeFile = files.find((f) => f.id === selectedId) || files[0] || null

  const resolveSourceFiles = () => {
    const fromState = location.state?.files || []
    let stored = []
    try {
      const raw = localStorage.getItem('ganger_repo_data')
      if (raw) stored = JSON.parse(raw).files || []
    } catch (e) {
      stored = []
    }

    const base = fromState.length > 0 ? fromState : stored
    return base.map((file) => {
      if (file.content || file.original_code) return file
      const match = stored.find((s) =>
        s.path === file.path ||
        s.filename === file.filename ||
        s.filename === file.path ||
        s.path === file.filename
      )
      return match ? { ...match, ...file, content: match.content } : file
    })
  }

  const selectByTab = (tab, list) => {
    const match = list.find((f) =>
      tab === 'ui' ? f.category === 'UI Layout' : f.category === 'Business Logic'
    )
    if (match) setSelectedId(match.id)
  }

  const runMigration = async (sourceFiles) => {
    const payload = (sourceFiles || []).map((f) => ({
      path: f.path || f.filename || f.original_path || '',
      filename: f.filename || f.path || f.original_name || '',
      type: f.type || f.original_type || '',
      content: f.content || f.original_code || '',
    }))

    if (payload.length === 0) {
      setError('No selected files were passed from Analysis.')
      return
    }

    setLoading(true)
    setError('')
    const started = performance.now()

    try {
      const res = await migrateProject({
        view_name: String(repoName).replace(/[^a-zA-Z0-9]/g, '') + 'View',
        scope,
        files: payload,
      })

      const list = (res.converted_files || []).map(normalizeFile)
      setFiles(list)
      if (list.length > 0) {
        setSelectedId((current) =>
          list.some((f) => f.id === current) ? current : list[0].id
        )
      }

      const verified = list.filter((f) => f.verification === 'Verified').length
      setMetrics({
        duration: res.metrics?.duration_seconds ?? Number(((performance.now() - started) / 1000).toFixed(2)),
        score: res.metrics?.quality_score ?? (list.length ? Math.round((verified / list.length) * 100) : 0),
      })

      localStorage.setItem('ganger_migrated_result', JSON.stringify(res))
    } catch (err) {
      setError(err.message || 'Migration failed')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    const incoming = resolveSourceFiles().map(normalizeFile)
    setFiles(incoming)
    if (incoming[0]) setSelectedId(incoming[0].id)
    runMigration(incoming)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const onPickFile = (id) => {
    setSelectedId(id)
    const file = files.find((f) => f.id === id)
    if (!file) return
    setActiveTab(file.category === 'Business Logic' ? 'logic' : 'ui')
  }

  const leftTitle = activeFile?.original_name || (activeTab === 'ui' ? 'activity_main.xml' : 'MainActivity.kt')
  const rightTitle = activeFile?.swift_name || (activeTab === 'ui' ? 'ViewLayout.swift' : 'ViewModel.swift')
  const leftCode = activeFile?.original_code || '// No source for this file'
  const rightCode = loading && !activeFile?.swift_code
    ? '// Translating selected files...'
    : (activeFile?.swift_code || (error ? `// Migration Error:\n// ${error}` : '// No Swift output for this file'))

  return (
    <>
      <Topbar
        title={`Code Transformation Comparison: ${repoName}`}
        actions={
          <button className="btn-sm btn-sm-primary" onClick={() => runMigration(files)} disabled={loading}>
            <I.RefreshIcon /> {loading ? 'Processing...' : 'Re-run Comparison'}
          </button>
        }
      />
      <Stepper steps={['Import', 'Analyze', 'Translate', 'Verify']} current={2} />

      <div className="page-wrap">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16, gap: 12 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 12, minWidth: 0 }}>
            <div className="tab-group">
              <div
                className={`tab-item ${activeTab === 'ui' ? 'active' : ''}`}
                onClick={() => { setActiveTab('ui'); selectByTab('ui', files) }}
              >
                <I.DeviceIcon style={{ width: 13, height: 13 }} />
                UI Layout Comparison (XML ➔ SwiftUI)
              </div>
              <div
                className={`tab-item ${activeTab === 'logic' ? 'active' : ''}`}
                onClick={() => { setActiveTab('logic'); selectByTab('logic', files) }}
              >
                <I.CodeIcon style={{ width: 13, height: 13 }} />
                Logic Comparison (Kotlin ➔ Swift)
              </div>
            </div>

            <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 12, color: '#737373' }}>
              File ({files.length})
              <select
                value={activeFile?.id || ''}
                onChange={(e) => onPickFile(e.target.value)}
                disabled={files.length === 0}
                style={{
                  fontSize: 12,
                  fontFamily: 'ui-monospace, SFMono-Regular, Menlo, monospace',
                  padding: '6px 10px',
                  borderRadius: 6,
                  border: '1px solid #E5E5E5',
                  background: '#fff',
                  maxWidth: 360,
                }}
              >
                {files.map((file) => (
                  <option key={file.id} value={file.id}>
                    {file.original_name} → {file.swift_name}
                  </option>
                ))}
              </select>
            </label>
          </div>

          <div style={{ display: 'flex', gap: 12, alignItems: 'center', fontSize: 12, color: '#737373', whiteSpace: 'nowrap' }}>
            <span>Pipeline Time: <strong>{metrics.duration}s</strong></span>
            <span>Assertion Score: <strong style={{ color: '#10B981' }}>{metrics.score}%</strong></span>
          </div>
        </div>

        {error && (
          <div style={{ color: '#EF4444', fontSize: 12, marginTop: -8, marginBottom: 12 }}>{error}</div>
        )}

        <div className="split-equal">
          <Panel
            title={
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <span className={`tree-tag ${activeTab === 'ui' ? 'tag-xml' : 'tag-kt'}`}>
                  {activeFile?.original_type || (activeTab === 'ui' ? 'ANDROID XML' : 'KOTLIN LOGIC')}
                </span>
                <span style={{ fontSize: 13, fontWeight: 600, color: '#0A0A0A' }}>
                  {leftTitle} (Original)
                </span>
              </div>
            }
          >
            <div className="code-view" style={{ minHeight: 460 }}>
              <pre>{leftCode}</pre>
            </div>
          </Panel>

          <Panel
            title={
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <span className="tree-tag tag-swift">IOS SWIFT</span>
                <span style={{ fontSize: 13, fontWeight: 600, color: '#0A0A0A' }}>
                  {rightTitle} (Generated)
                </span>
              </div>
            }
          >
            <div className="code-view" style={{ minHeight: 460 }}>
              <pre>{rightCode}</pre>
            </div>
          </Panel>
        </div>

        <div style={{ marginTop: 24 }}>
          <Panel title="Transformation Summary & Mapping Highlights" actions={<StatusPill type="success">{activeFile?.verification || 'Pending'}</StatusPill>} noPad>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Android Source Component</th>
                  <th>Transformation Rule Applied</th>
                  <th>Generated iOS Target</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td className="cell-strong"><code className="map-from">{activeFile?.original_name || '—'}</code></td>
                  <td>{activeFile?.category || 'Awaiting migration'}</td>
                  <td><code className="map-to">{activeFile?.swift_name || '—'}</code></td>
                  <td>
                    <StatusPill type={activeFile?.verification === 'Verified' ? 'success' : 'warning'}>
                      {activeFile?.verification || 'Pending'}
                    </StatusPill>
                  </td>
                </tr>
                <tr>
                  <td className="cell-strong"><code className="map-from">{activeFile?.original_type || '—'}</code></td>
                  <td>{activeTab === 'ui' ? 'XML layout to SwiftUI' : 'Kotlin/Java logic to Swift'}</td>
                  <td><code className="map-to">{activeFile?.swift_type || '—'}</code></td>
                  <td><StatusPill type="success">{loading ? 'Running' : 'Ready'}</StatusPill></td>
                </tr>
              </tbody>
            </table>
          </Panel>
        </div>

        <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: 24 }}>
          <button className="btn-sm btn-sm-secondary" onClick={() => nav('/analysis')}>
            ← Back to Analysis
          </button>
          <button className="btn-sm btn-sm-primary" onClick={() => nav('/generation')}>
            Continue to Build &amp; Verify →
          </button>
        </div>
      </div>
    </>
  )
}