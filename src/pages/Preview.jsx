// src/pages/Preview.jsx
import { useState, useEffect, useRef } from 'react'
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
  const rawType = file.type || file.original_type || ''
  const isXml = rawType.toLowerCase().includes('xml') || name.toLowerCase().endsWith('.xml')
  return {
    id: fileId(file, index),
    // Keep the raw source identifiers so the backend gets a real path/type.
    path: file.path || file.filename || file.original_path || name,
    filename: file.filename || file.path || name,
    type: rawType,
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

  const [activeTab, setActiveTab] = useState('ui')
  const [files, setFiles] = useState([])
  const [selectedId, setSelectedId] = useState(null)
  const [error, setError] = useState('')
  const [fileErrors, setFileErrors] = useState({}) // id -> message
  const [inflight, setInflight] = useState([]) // ids currently being translated
  const [duration, setDuration] = useState(0)

  const inflightRef = useRef(new Set()) // synchronous guard against double requests
  const startedRef = useRef(false) // guards React StrictMode's double effect
  const lastResRef = useRef(null)

  const scope = location.state?.scope || 'all'
  const repoName = location.state?.repoName || 'Project'

  const activeFile = files.find((f) => f.id === selectedId) || files[0] || null
  const activeLoading = !!activeFile && inflight.includes(activeFile.id)
  const activeError = (activeFile && fileErrors[activeFile.id]) || ''

  const translatedFiles = files.filter((f) => f.swift_code && f.swift_code.trim())
  const score = translatedFiles.length
    ? Math.round(
      (translatedFiles.filter((f) => f.verification === 'Verified').length /
        translatedFiles.length) *
      100
    )
    : 0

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

  const setFileError = (id, message) =>
    setFileErrors((prev) => {
      const next = { ...prev }
      if (message) next[id] = message
      else delete next[id]
      return next
    })

  // Translates exactly ONE file. Skips files that already have Swift output
  // unless force is true (Re-run).
  const translateFile = async (file, { force = false } = {}) => {
    if (!file) return
    if (inflightRef.current.has(file.id)) return
    if (!force && file.swift_code && file.swift_code.trim()) return

    if (!file.original_code || !file.original_code.trim()) {
      setFileError(file.id, 'This file has no source content to translate.')
      return
    }

    inflightRef.current.add(file.id)
    setInflight([...inflightRef.current])
    setFileError(file.id, '')
    setError('')
    const started = performance.now()

    try {
      const res = await migrateProject({
        view_name: String(repoName).replace(/[^a-zA-Z0-9]/g, '') + 'View',
        scope,
        files: [
          {
            path: file.path,
            filename: file.filename,
            type: file.type,
            content: file.original_code,
          },
        ],
      })

      console.log('Migration API response:', res)
      lastResRef.current = res

      const rawList = Array.isArray(res.converted_files) ? res.converted_files : []
      if (rawList.length > 1) {
        console.warn(
          `Backend returned ${rawList.length} converted files for 1 requested file. ` +
          'The /api/migrate handler may be ignoring the "files" list.'
        )
      }

      // Pick the entry that belongs to this file; fall back to the first one.
      const names = [file.path, file.filename, file.original_name].filter(Boolean)
      const conv =
        rawList.find((c) =>
          [c.path, c.filename, c.original_name, c.original_path, c.id].some(
            (v) => v && names.includes(v)
          )
        ) ||
        rawList[0] ||
        {}

      const swiftCode = conv.swift_code || res.generated_code || res.swift_code || ''

      if (!swiftCode.trim()) {
        setFileError(
          file.id,
          'Migration finished, but the backend returned no Swift code for this file. Check the response in the browser console.'
        )
        return
      }

      setFiles((prev) =>
        prev.map((f) =>
          f.id === file.id
            ? {
              ...f,
              swift_code: swiftCode,
              swift_name: conv.swift_name || f.swift_name,
              swift_type: conv.swift_type || f.swift_type,
              category: conv.category || f.category,
              verification: conv.verification || 'Pending',
            }
            : f
        )
      )

      setDuration(
        res.metrics?.duration_seconds ||
        Number(((performance.now() - started) / 1000).toFixed(2))
      )
    } catch (err) {
      setFileError(file.id, err.message || 'Migration failed')
    } finally {
      inflightRef.current.delete(file.id)
      setInflight([...inflightRef.current])
    }
  }

  // Select a file and translate only that file (if it has not been translated yet).
  const selectFile = (id) => {
    const file = files.find((f) => f.id === id)
    if (!file) return
    setSelectedId(id)
    setActiveTab(file.category === 'Business Logic' ? 'logic' : 'ui')
    translateFile(file)
  }

  const selectByTab = (tab) => {
    const match = files.find((f) =>
      tab === 'ui' ? f.category === 'UI Layout' : f.category === 'Business Logic'
    )
    if (match) selectFile(match.id)
  }

  // On load: list the incoming files, but translate ONLY the first/selected one.
  useEffect(() => {
    if (startedRef.current) return
    startedRef.current = true

    const incoming = resolveSourceFiles().map(normalizeFile)
    setFiles(incoming)

    if (incoming.length === 0) {
      setError('No selected files were passed from Analysis.')
      return
    }

    const first = incoming[0]
    setSelectedId(first.id)
    setActiveTab(first.category === 'Business Logic' ? 'logic' : 'ui')
    translateFile(first)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  // Keep the result for the next step (Build & Verify): every file translated so far.
  useEffect(() => {
    if (translatedFiles.length === 0) return
    try {
      localStorage.setItem(
        'ganger_migrated_result',
        JSON.stringify({
          ...(lastResRef.current || {}),
          success: true,
          converted_files: translatedFiles,
          generated_code: translatedFiles.map((f) => f.swift_code).join('\n\n'),
        })
      )
    } catch (e) {
      // Storage can be full or unavailable; the preview still works.
    }
  }, [files])

  const shownError = error || activeError
  const leftTitle = activeFile?.original_name || (activeTab === 'ui' ? 'activity_main.xml' : 'MainActivity.kt')
  const rightTitle = activeFile?.swift_name || (activeTab === 'ui' ? 'ViewLayout.swift' : 'ViewModel.swift')
  const leftCode = activeFile?.original_code || '// No source for this file'
  const rightCode = activeFile?.swift_code
    ? activeFile.swift_code
    : activeLoading
      ? `// Translating ${activeFile?.original_name || 'selected file'}...`
      : shownError
        ? `// Migration Error:\n// ${shownError}`
        : '// Not translated yet. Click "Translate this file".'

  return (
    <>
      <Topbar
        title={`Code Transformation Comparison: ${repoName}`}
        actions={
          <button
            className="btn-sm btn-sm-primary"
            onClick={() => translateFile(activeFile, { force: true })}
            disabled={!activeFile || activeLoading}
          >
            <I.RefreshIcon />{' '}
            {activeLoading
              ? 'Processing...'
              : activeFile?.swift_code
                ? 'Re-run this file'
                : 'Translate this file'}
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
                onClick={() => { setActiveTab('ui'); selectByTab('ui') }}
              >
                <I.DeviceIcon style={{ width: 13, height: 13 }} />
                UI Layout Comparison (XML ➔ SwiftUI)
              </div>
              <div
                className={`tab-item ${activeTab === 'logic' ? 'active' : ''}`}
                onClick={() => { setActiveTab('logic'); selectByTab('logic') }}
              >
                <I.CodeIcon style={{ width: 13, height: 13 }} />
                Logic Comparison (Kotlin ➔ Swift)
              </div>
            </div>

            <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 12, color: '#737373' }}>
              File ({files.length})
              <select
                value={activeFile?.id || ''}
                onChange={(e) => selectFile(e.target.value)}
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
                    {file.swift_code ? '✓ ' : ''}
                    {file.original_name} → {file.swift_name}
                  </option>
                ))}
              </select>
            </label>
          </div>

          <div style={{ display: 'flex', gap: 12, alignItems: 'center', fontSize: 12, color: '#737373', whiteSpace: 'nowrap' }}>
            <span>Pipeline Time: <strong>{duration}s</strong></span>
            <span>Assertion Score: <strong style={{ color: '#10B981' }}>{score}%</strong></span>
          </div>
        </div>

        {shownError && (
          <div style={{ color: '#EF4444', fontSize: 12, marginTop: -8, marginBottom: 12 }}>{shownError}</div>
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
                  <td><StatusPill type="success">{activeLoading ? 'Running' : 'Ready'}</StatusPill></td>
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