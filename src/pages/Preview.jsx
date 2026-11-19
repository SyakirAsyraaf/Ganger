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
  const inferredLayer =
    file.layer ||
    (file.category === 'Backend & Data'
      ? 'backend'
      : file.category === 'UI Layout' || isXml
      ? 'frontend'
      : 'logic')

  return {
    id: fileId(file, index),
    original_path: file.original_path || file.path || name,
    original_name: name,
    original_type: file.original_type || file.type || 'file',
    original_code: file.original_code || file.content || '',
    swift_name: file.swift_name || name.replace(/\.(xml|kt|java|gradle|kts|properties)$/i, '.swift'),
    swift_type: file.swift_type || (isXml ? 'SwiftUI View' : 'Swift'),
    swift_code: file.swift_code || '',
    category:
      file.category ||
      (inferredLayer === 'backend'
        ? 'Backend & Data'
        : isXml
        ? 'UI Layout'
        : 'Business Logic'),
    layer: inferredLayer,
    verification: file.verification || 'Pending',
  }
}

export default function Preview() {
  const nav = useNavigate()
  const location = useLocation()

  const [loading, setLoading] = useState(false)
  const [activeTab, setActiveTab] = useState('all') // 'all' | 'ui' | 'logic' | 'backend'
  const [files, setFiles] = useState([])
  const [mappings, setMappings] = useState([])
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
    } catch {
      stored = []
    }

    const base = fromState.length > 0 ? fromState : stored
    return base.map((file) => {
      if (file.content || file.original_code) return file
      const match = stored.find(
        (s) =>
          s.path === file.path ||
          s.filename === file.filename ||
          s.filename === file.path ||
          s.path === file.filename
      )
      return match ? { ...match, ...file, content: match.content } : file
    })
  }

  const selectByTab = (tab, list) => {
    setActiveTab(tab)
    if (tab === 'all') {
      if (list[0]) setSelectedId(list[0].id)
      return
    }
    const match = list.find((f) => {
      if (tab === 'ui') return f.category === 'UI Layout' || f.layer === 'frontend'
      if (tab === 'backend') return f.category === 'Backend & Data' || f.layer === 'backend'
      return f.category === 'Business Logic' || f.layer === 'logic'
    })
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
      setMappings(res.component_mappings || location.state?.analysisResult?.component_mappings || [])

      if (list.length > 0) {
        setSelectedId((current) =>
          list.some((f) => f.id === current) ? current : list[0].id
        )
      }

      const verified = list.filter((f) => f.verification === 'Verified').length
      setMetrics({
        duration:
          res.metrics?.duration_seconds ??
          Number(((performance.now() - started) / 1000).toFixed(2)),
        score:
          res.metrics?.quality_score ??
          (list.length ? Math.round((verified / list.length) * 100) : 0),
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
    if (location.state?.analysisResult?.component_mappings) {
      setMappings(location.state.analysisResult.component_mappings)
    }
    if (incoming[0]) setSelectedId(incoming[0].id)
    runMigration(incoming)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const onPickFile = (id) => {
    setSelectedId(id)
    const file = files.find((f) => f.id === id)
    if (!file) return
    if (file.category === 'Backend & Data' || file.layer === 'backend') {
      setActiveTab('backend')
    } else if (file.category === 'Business Logic' || file.layer === 'logic') {
      setActiveTab('logic')
    } else {
      setActiveTab('ui')
    }
  }

  const fileSpecificMappings = mappings.filter(
    (m) =>
      m.source_path === activeFile?.original_path ||
      m.source_file === activeFile?.original_name
  )
  const displayedMappings = fileSpecificMappings.length > 0 ? fileSpecificMappings : mappings

  const leftTitle = activeFile?.original_name || 'MainActivity.kt'
  const rightTitle = activeFile?.swift_name || 'MainView.swift'
  const leftCode = activeFile?.original_code || '// No source for this file'
  const rightCode =
    loading && !activeFile?.swift_code
      ? '// Translating selected files...'
      : activeFile?.swift_code ||
        (error ? `// Migration Error:\n// ${error}` : '// No Swift output for this file')

  return (
    <>
      <Topbar
        title={`Translation & Mapping: ${repoName} (${scope.toUpperCase()})`}
        actions={
          <button
            className="btn-sm btn-sm-primary"
            onClick={() => runMigration(resolveSourceFiles())}
            disabled={loading}
          >
            <I.RefreshIcon /> {loading ? 'Processing...' : 'Re-run Translation'}
          </button>
        }
      />
      <Stepper steps={['Import', 'Analyze', 'Translate', 'Verify']} current={2} />

      <div className="page-wrap">
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            marginBottom: 16,
            gap: 12,
            flexWrap: 'wrap',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 12, minWidth: 0, flexWrap: 'wrap' }}>
            <div className="tab-group">
              <div
                className={`tab-item ${activeTab === 'all' ? 'active' : ''}`}
                onClick={() => selectByTab('all', files)}
              >
                All ({files.length})
              </div>
              <div
                className={`tab-item ${activeTab === 'ui' ? 'active' : ''}`}
                onClick={() => selectByTab('ui', files)}
              >
                <I.DeviceIcon style={{ width: 13, height: 13 }} />
                UI ➔ SwiftUI (UC-20)
              </div>
              <div
                className={`tab-item ${activeTab === 'logic' ? 'active' : ''}`}
                onClick={() => selectByTab('logic', files)}
              >
                <I.CodeIcon style={{ width: 13, height: 13 }} />
                Logic ➔ Swift (UC-21)
              </div>
              <div
                className={`tab-item ${activeTab === 'backend' ? 'active' : ''}`}
                onClick={() => selectByTab('backend', files)}
              >
                {I.BoxIcon ? (
                  <I.BoxIcon style={{ width: 13, height: 13 }} />
                ) : (
                  <I.FolderIcon style={{ width: 13, height: 13 }} />
                )}
                Backend/Data ➔ Swift (UC-22)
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
                    {file.original_name} → {file.swift_name} ({file.category})
                  </option>
                ))}
              </select>
            </label>
          </div>

          <div
            style={{
              display: 'flex',
              gap: 12,
              alignItems: 'center',
              fontSize: 12,
              color: '#737373',
              whiteSpace: 'nowrap',
            }}
          >
            <span>
              Pipeline Time: <strong>{metrics.duration}s</strong>
            </span>
            <span>
              Assertion Score: <strong style={{ color: '#10B981' }}>{metrics.score}%</strong>
            </span>
          </div>
        </div>

        {error && (
          <div style={{ color: '#EF4444', fontSize: 12, marginTop: -8, marginBottom: 12 }}>
            {error}
          </div>
        )}

        <div className="split-equal">
          <Panel
            title={
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <span
                  className={`tree-tag ${
                    activeFile?.category === 'UI Layout' ? 'tag-xml' : 'tag-kt'
                  }`}
                >
                  {activeFile?.original_type || 'ANDROID SOURCE'}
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

        {/* UC-23: View Component Mapping Result */}
        <div style={{ marginTop: 24 }}>
          <Panel
            title={`Component Mapping Result (UC-23) · ${
              fileSpecificMappings.length > 0 ? activeFile?.original_name : 'All Project Components'
            }`}
            actions={
              <StatusPill type="success">
                {displayedMappings.length} {displayedMappings.length === 1 ? 'mapping' : 'mappings'}
              </StatusPill>
            }
            noPad
          >
            <table className="data-table">
              <thead>
                <tr>
                  <th>Source File</th>
                  <th>Android Source Component</th>
                  <th>Transformation Rule Applied</th>
                  <th>Generated iOS Target</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {displayedMappings.length === 0 ? (
                  <tr>
                    <td className="cell-strong">
                      <code className="map-from">{activeFile?.original_name || '—'}</code>
                    </td>
                    <td>{activeFile?.original_type || '—'}</td>
                    <td>{activeFile?.category || 'Direct File Translation'}</td>
                    <td>
                      <code className="map-to">{activeFile?.swift_name || '—'}</code>
                    </td>
                    <td>
                      <StatusPill type="success">{loading ? 'Running' : 'Translated'}</StatusPill>
                    </td>
                  </tr>
                ) : (
                  displayedMappings.map((m, idx) => (
                    <tr key={`${m.source_path}-${m.source_component}-${idx}`}>
                      <td style={{ fontFamily: 'JetBrains Mono', fontSize: 12 }}>
                        {m.source_file}
                      </td>
                      <td className="cell-strong">
                        <code className="map-from">{m.source_component}</code>
                      </td>
                      <td>{m.rule_applied}</td>
                      <td>
                        <code className="map-to">{m.ios_target}</code>{' '}
                        <span style={{ fontSize: 11, color: '#737373' }}>({m.ios_framework})</span>
                      </td>
                      <td>
                        <StatusPill type="success">{m.status || 'Mapped'}</StatusPill>
                      </td>
                    </tr>
                  ))
                )}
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