// src/pages/Preview.jsx
import { useState, useEffect, useRef } from 'react'
import { useNavigate, useLocation } from 'react-router-dom'
import Topbar from '../components/Topbar'
import Stepper from '../components/Stepper'
import Panel from '../components/Panel'
import StatusPill from '../components/StatusPill'
import * as I from '../components/Icons'
import {
  migrateProject,
  generateSwiftUILayout,
  downloadSwiftUIBundle,
  fetchAllProjects,
} from '../services/migrationService'

const CLEAR_STALE_PROJECT = () => {
  localStorage.removeItem('ganger_repo_data')
  localStorage.removeItem('ganger_analysis_result')
  localStorage.removeItem('ganger_migrated_result')
  localStorage.removeItem('ganger_generated_project')
  localStorage.removeItem('ganger_verification_report')
}

function fileId(file, index) {
  return (
    file?.id ||
    file?.path ||
    file?.filename ||
    file?.original_path ||
    file?.original_name ||
    `file-${index}`
  )
}

function normalizeFile(file, index) {
  const name = file.original_name || file.filename || file.path || `file-${index}`
<<<<<<< HEAD
  const rawType = file.type || file.original_type || ''
  const isXml = rawType.toLowerCase().includes('xml') || name.toLowerCase().endsWith('.xml')
  return {
    id: fileId(file, index),
    // Keep the raw source identifiers so the backend gets a real path/type.
    path: file.path || file.filename || file.original_path || name,
    filename: file.filename || file.path || name,
    type: rawType,
=======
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
>>>>>>> main
    original_name: name,
    original_type: file.original_type || file.type || 'file',
    original_code: file.original_code || file.content || '',
    swift_name:
      file.swift_name ||
      name.replace(/\.(xml|kt|java|gradle|kts|properties)$/i, '.swift'),
    swift_type: file.swift_type || (isXml ? 'SwiftUI View' : 'Swift'),
    swift_code: file.swift_code || '',
    ui_tree: file.ui_tree || null,
    widget_count: file.widget_count || 0,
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

// Lightweight SwiftUI syntax highlighter for UC-25 Code Preview
function renderHighlightedSwiftLine(line) {
  const trimmed = line.trim()
  if (trimmed.startsWith('//')) {
    return <span className="cm">{line}</span>
  }

  const parts = line.split(
    /(\b(?:import|struct|var|let|func|private|public|final|class|return|if|else|for|in|some|async|await|try|throw)\b|@\w+|"[^"]*"|\b(?:View|Text|VStack|HStack|ZStack|ScrollView|NavigationStack|Button|TextField|SecureField|Toggle|Slider|ProgressView|Image|List|Label|Divider|Spacer|Color|String|Bool|Double|Int|URL|URLSession|ObservableObject)\b)/g
  )

  return parts.map((part, i) => {
    if (!part) return null
    if (
      /^(import|struct|var|let|func|private|public|final|class|return|if|else|for|in|some|async|await|try|throw)$/.test(
        part
      )
    ) {
      return (
        <span key={i} className="kw">
          {part}
        </span>
      )
    }
    if (part.startsWith('@')) {
      return (
        <span key={i} className="at">
          {part}
        </span>
      )
    }
    if (part.startsWith('"') && part.endsWith('"')) {
      return (
        <span key={i} className="st">
          {part}
        </span>
      )
    }
    if (
      /^(View|Text|VStack|HStack|ZStack|ScrollView|NavigationStack|Button|TextField|SecureField|Toggle|Slider|ProgressView|Image|List|Label|Divider|Spacer|Color|String|Bool|Double|Int|URL|URLSession|ObservableObject)$/.test(
        part
      )
    ) {
      return (
        <span key={i} className="ty">
          {part}
        </span>
      )
    }
    return <span key={i}>{part}</span>
  })
}

export default function Preview() {
  const nav = useNavigate()
  const location = useLocation()

<<<<<<< HEAD
  const [activeTab, setActiveTab] = useState('ui')
=======
  const [loading, setLoading] = useState(false)
  const [activeTab, setActiveTab] = useState('all') // 'all' | 'ui' | 'logic' | 'backend'
>>>>>>> main
  const [files, setFiles] = useState([])
  const [mappings, setMappings] = useState([])
  const [selectedId, setSelectedId] = useState(null)
  const [error, setError] = useState('')
<<<<<<< HEAD
  const [fileErrors, setFileErrors] = useState({}) // id -> message
  const [inflight, setInflight] = useState([]) // ids currently being translated
  const [duration, setDuration] = useState(0)

  const inflightRef = useRef(new Set()) // synchronous guard against double requests
  const startedRef = useRef(false) // guards React StrictMode's double effect
  const lastResRef = useRef(null)
=======
  const [metrics, setMetrics] = useState({ duration: 0, score: 0 })
  const [projectCleared, setProjectCleared] = useState(false)
>>>>>>> main

  // UC-25: Code Preview Controls
  const [showSourceDiff, setShowSourceDiff] = useState(false)
  const [copiedCode, setCopiedCode] = useState(false)
  const [editableXml, setEditableXml] = useState('')
  const [isEditingXml, setIsEditingXml] = useState(false)
  const [generatingLayout, setGeneratingLayout] = useState(false)

  // UC-26: Interactive Generated iOS Interface Preview State
  const [darkMode, setDarkMode] = useState(false)
  const [deviceModel, setDeviceModel] = useState('iphone15') // 'iphone15' | 'iphonese'
  const [simInputs, setSimInputs] = useState({})
  const [simToggles, setSimToggles] = useState({})
  const [simSliders, setSimSliders] = useState({})
  const [simToast, setSimToast] = useState('')

  let storedRepo = null
  try {
    const raw = localStorage.getItem('ganger_repo_data')
    if (raw) storedRepo = JSON.parse(raw)
  } catch {
    storedRepo = null
  }

  const activeRepo = projectCleared ? null : storedRepo
  const scope = location.state?.scope || 'all'
  const hasProject =
    !projectCleared &&
    Boolean(
      location.state?.projectId ||
        location.state?.files?.length ||
        activeRepo?.id ||
        activeRepo?.files?.length
    )
  const repoName = hasProject
    ? location.state?.repoName || activeRepo?.repo || 'Project'
    : 'No Project Imported'

  const activeFile = files.find((f) => f.id === selectedId) || files[0] || null
<<<<<<< HEAD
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
=======
  const isActiveUiLayout =
    activeFile?.category === 'UI Layout' || activeFile?.layer === 'frontend'
>>>>>>> main

  const resolveSourceFiles = () => {
    if (projectCleared) return []
    const fromState = location.state?.files || []
    const stored = activeRepo?.files || []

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

<<<<<<< HEAD
  const setFileError = (id, message) =>
    setFileErrors((prev) => {
      const next = { ...prev }
      if (message) next[id] = message
      else delete next[id]
      return next
    })
=======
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
>>>>>>> main

  // Translates exactly ONE file. Skips files that already have Swift output
  // unless force is true (Re-run).
  const translateFile = async (file, { force = false } = {}) => {
    if (!file) return
    if (inflightRef.current.has(file.id)) return
    if (!force && file.swift_code && file.swift_code.trim()) return

<<<<<<< HEAD
    if (!file.original_code || !file.original_code.trim()) {
      setFileError(file.id, 'This file has no source content to translate.')
=======
    if (payload.length === 0) {
      setFiles([])
      setMappings([])
      setSelectedId(null)
>>>>>>> main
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

<<<<<<< HEAD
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
=======
      const list = (res.converted_files || []).map(normalizeFile)
      setFiles(list)
      setMappings(
        res.component_mappings || location.state?.analysisResult?.component_mappings || []
      )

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
>>>>>>> main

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
<<<<<<< HEAD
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
=======
    let cancelled = false
    const init = async () => {
      if (!hasProject) {
        CLEAR_STALE_PROJECT()
        setFiles([])
        setMappings([])
        setSelectedId(null)
        return
      }

      if (!location.state?.projectId && storedRepo?.id) {
        try {
          const projects = await fetchAllProjects()
          if (cancelled) return
          if (!Array.isArray(projects) || !projects.some((p) => p.id === storedRepo.id)) {
            CLEAR_STALE_PROJECT()
            setProjectCleared(true)
            setFiles([])
            setMappings([])
            setSelectedId(null)
            return
          }
        } catch {
          // Proceed with cached project if offline
        }
      }

      const incoming = resolveSourceFiles().map(normalizeFile)
      setFiles(incoming)
      if (location.state?.analysisResult?.component_mappings) {
        setMappings(location.state.analysisResult.component_mappings)
      }
      if (incoming[0]) setSelectedId(incoming[0].id)
      runMigration(incoming)
    }
    init()
    return () => {
      cancelled = true
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  useEffect(() => {
    if (activeFile) {
      setEditableXml(activeFile.original_code || '')
      setSimToast('')
    }
  }, [activeFile?.id])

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

  // UC-24: Generate / Regenerate SwiftUI Layout from current XML
  const handleRegenerateSwiftUI = async () => {
    if (!activeFile) return
    const xmlSource = isEditingXml ? editableXml : activeFile.original_code
    if (!xmlSource || !xmlSource.trim()) return

    setGeneratingLayout(true)
    setError('')
    try {
      const structBase = activeFile.swift_name.replace(/\.swift$/i, '')
      const result = await generateSwiftUILayout({
        xml_code: xmlSource,
        view_name: structBase,
      })

      setFiles((prev) =>
        prev.map((f) =>
          f.id === activeFile.id
            ? {
                ...f,
                original_code: xmlSource,
                swift_code: result.swift_code,
                ui_tree: result.ui_tree,
                widget_count: result.widget_count,
              }
            : f
        )
      )
      setIsEditingXml(false)
    } catch (err) {
      setError(err.message || 'Failed to generate SwiftUI layout.')
    } finally {
      setGeneratingLayout(false)
    }
  }

  // UC-25: Copy Generated SwiftUI Code
  const handleCopySwiftCode = async () => {
    if (!activeFile?.swift_code) return
    try {
      await navigator.clipboard.writeText(activeFile.swift_code)
      setCopiedCode(true)
      setTimeout(() => setCopiedCode(false), 2000)
    } catch {
      setCopiedCode(false)
    }
  }

  // UC-27: Download Single Generated SwiftUI File (.swift)
  const handleDownloadSingleSwift = () => {
    if (!activeFile?.swift_code) return
    const filename = activeFile.swift_name || 'GeneratedView.swift'
    const blob = new Blob([activeFile.swift_code], { type: 'text/plain;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = filename
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    URL.revokeObjectURL(url)
  }

  // UC-27: Download All Generated SwiftUI Files (.zip)
  const handleDownloadAllSwiftUI = async () => {
    const swiftFiles = files.filter((f) => f.swift_code && f.swift_name.endsWith('.swift'))
    if (swiftFiles.length === 0) return
    try {
      await downloadSwiftUIBundle(
        swiftFiles,
        `${String(repoName).replace(/[^a-zA-Z0-9_-]/g, '') || 'Ganger'}_SwiftUI`
      )
    } catch (err) {
      setError(err.message || 'Failed to download SwiftUI archive.')
    }
  }

  // UC-26: Recursive Renderer for Interactive Generated iOS Interface
  const triggerSimFeedback = (msg) => {
    setSimToast(msg)
    setTimeout(() => setSimToast(''), 2400)
  }

  const renderSimulatedNode = (node, key = 'root') => {
    if (!node) return null

    if (node.type === 'VStack' || node.type === 'Card') {
      const isCard = node.type === 'Card'
      return (
        <div
          key={key}
          style={{
            display: 'flex',
            flexDirection: 'column',
            gap: 10,
            padding: isCard ? 12 : 0,
            borderRadius: isCard ? 12 : 0,
            background: isCard
              ? darkMode
                ? '#1F2937'
                : '#F8FAFC'
              : node.bgColor || 'transparent',
            border: isCard
              ? `1px solid ${darkMode ? '#374151' : '#E5E7EB'}`
              : 'none',
          }}
        >
          {(node.children || []).map((child, idx) =>
            renderSimulatedNode(child, `${key}-${idx}`)
          )}
        </div>
      )
    }

    if (node.type === 'HStack') {
      return (
        <div
          key={key}
          style={{
            display: 'flex',
            flexDirection: 'row',
            alignItems: 'center',
            gap: 8,
            flexWrap: 'wrap',
          }}
        >
          {(node.children || []).map((child, idx) =>
            renderSimulatedNode(child, `${key}-${idx}`)
          )}
        </div>
      )
    }

    if (node.type === 'Toolbar') {
      return (
        <div
          key={key}
          style={{
            fontSize: 14,
            fontWeight: 700,
            paddingBottom: 6,
            borderBottom: `1px solid ${darkMode ? '#374151' : '#F3F4F6'}`,
            color: darkMode ? '#F9FAFB' : '#0A0A0A',
          }}
        >
          {node.text}
        </div>
      )
    }

    if (node.type === 'Text') {
      const isHeading = node.variant === 'heading'
      return (
        <div
          key={key}
          style={{
            fontSize: isHeading ? 15 : 12,
            fontWeight: isHeading ? 700 : 400,
            lineHeight: 1.4,
            color:
              node.color || (darkMode ? (isHeading ? '#FFFFFF' : '#D1D5DB') : '#1F2937'),
          }}
        >
          {node.text}
        </div>
      )
    }

    if (node.type === 'TextField') {
      const val = simInputs[node.id] ?? node.value ?? ''
      return (
        <input
          key={key}
          type={node.secure ? 'password' : 'text'}
          value={val}
          placeholder={node.placeholder || 'Enter value...'}
          onChange={(e) =>
            setSimInputs((prev) => ({ ...prev, [node.id]: e.target.value }))
          }
          style={{
            width: '100%',
            padding: '8px 10px',
            borderRadius: 8,
            border: `1px solid ${darkMode ? '#374151' : '#E5E7EB'}`,
            background: darkMode ? '#1F2937' : '#F9FAFB',
            color: darkMode ? '#F9FAFB' : '#0A0A0A',
            fontSize: 12,
            outline: 'none',
          }}
        />
      )
    }

    if (node.type === 'Button') {
      return (
        <button
          key={key}
          type="button"
          onClick={() => triggerSimFeedback(`SwiftUI Action: ${node.text} tapped`)}
          style={{
            width: '100%',
            padding: '9px 12px',
            borderRadius: 9,
            border: 'none',
            background: node.bgColor || '#7C3AED',
            color: '#FFFFFF',
            fontSize: 12,
            fontWeight: 600,
            cursor: 'pointer',
          }}
        >
          {node.text}
        </button>
      )
    }

    if (node.type === 'Toggle') {
      const isOn = simToggles[node.id] ?? Boolean(node.checked)
      return (
        <div
          key={key}
          onClick={() =>
            setSimToggles((prev) => ({ ...prev, [node.id]: !isOn }))
          }
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            padding: '6px 2px',
            cursor: 'pointer',
            fontSize: 12,
            color: darkMode ? '#E5E7EB' : '#1F2937',
          }}
        >
          <span>{node.text}</span>
          <div
            style={{
              width: 36,
              height: 20,
              borderRadius: 999,
              background: isOn ? '#7C3AED' : darkMode ? '#4B5563' : '#D1D5DB',
              padding: 2,
              transition: 'all 0.15s',
              display: 'flex',
              alignItems: 'center',
              justifyContent: isOn ? 'flex-end' : 'flex-start',
            }}
          >
            <div
              style={{
                width: 16,
                height: 16,
                borderRadius: '50%',
                background: '#FFFFFF',
              }}
            />
          </div>
        </div>
      )
    }

    if (node.type === 'Slider') {
      const sliderVal = simSliders[node.id] ?? 50
      return (
        <input
          key={key}
          type="range"
          min={0}
          max={100}
          value={sliderVal}
          onChange={(e) =>
            setSimSliders((prev) => ({ ...prev, [node.id]: Number(e.target.value) }))
          }
          style={{ width: '100%', accentColor: '#7C3AED' }}
        />
      )
    }

    if (node.type === 'ProgressView') {
      return (
        <div
          key={key}
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: 8,
            fontSize: 11,
            color: '#7C3AED',
            padding: '4px 0',
          }}
        >
          <span
            style={{
              width: 14,
              height: 14,
              borderRadius: '50%',
              border: '2px solid #7C3AED',
              borderTopColor: 'transparent',
              display: 'inline-block',
            }}
          />
          <span>SwiftUI ProgressView()</span>
        </div>
      )
    }

    if (node.type === 'Image') {
      return (
        <div
          key={key}
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: 8,
            padding: '8px 10px',
            borderRadius: 10,
            background: darkMode ? '#1F2937' : '#F5F3FF',
            color: '#7C3AED',
            fontSize: 11,
            fontWeight: 600,
          }}
        >
          <span>SF Symbol: {node.symbol}</span>
        </div>
      )
    }

    if (node.type === 'List') {
      return (
        <div key={key} style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
          {(node.items || []).map((itemText, idx) => (
            <div
              key={idx}
              className="ios-card"
              style={{
                margin: 0,
                background: darkMode ? '#1F2937' : '#FAFAFA',
                color: darkMode ? '#F3F4F6' : '#0A0A0A',
              }}
            >
              <div className="ios-name" style={{ color: darkMode ? '#F9FAFB' : '#0A0A0A' }}>
                {itemText}
              </div>
              <div className="ios-sub">Converted SwiftUI List Row</div>
            </div>
          ))}
        </div>
      )
    }

    if (node.type === 'Divider') {
      return (
        <hr
          key={key}
          style={{
            border: 'none',
            borderTop: `1px solid ${darkMode ? '#374151' : '#E5E7EB'}`,
            margin: '4px 0',
          }}
        />
      )
    }

    return null
  }

  const fileSpecificMappings = mappings.filter(
    (m) =>
      m.source_path === activeFile?.original_path ||
      m.source_file === activeFile?.original_name
  )
  const displayedMappings = fileSpecificMappings.length > 0 ? fileSpecificMappings : mappings

  const leftTitle = activeFile?.original_name || 'No source file'
  const rightTitle = activeFile?.swift_name || 'No Swift file'
  const leftCode = activeFile?.original_code || '// No source for this file'
  const rightCode =
    !hasProject
      ? '// No project imported. Import and analyze an Android project first.'
      : loading && !activeFile?.swift_code
      ? '// Generating SwiftUI layout & Swift code...'
      : activeFile?.swift_code ||
        (error ? `// Migration Error:\n// ${error}` : '// No Swift output for this file')

  const swiftLines = rightCode.split('\n')
  const swiftUiFileCount = files.filter((f) => f.swift_name.endsWith('.swift')).length
>>>>>>> main

  return (
    <>
      <Topbar
        title={`UI Translation & Preview: ${repoName}`}
        actions={
<<<<<<< HEAD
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
=======
          <div style={{ display: 'flex', gap: 8 }}>
            <button
              className="btn-sm btn-sm-secondary"
              onClick={handleDownloadAllSwiftUI}
              disabled={!hasProject || swiftUiFileCount === 0}
            >
              {I.DownloadIcon && <I.DownloadIcon />}
              Download All Swift ({swiftUiFileCount})
            </button>
            <button
              className="btn-sm btn-sm-primary"
              onClick={() => runMigration(resolveSourceFiles())}
              disabled={loading || !hasProject || files.length === 0}
            >
              <I.RefreshIcon /> {loading ? 'Processing...' : 'Re-run Translation'}
            </button>
          </div>
>>>>>>> main
        }
      />
      <Stepper steps={['Import', 'Analyze', 'Translate', 'Verify']} current={2} />

      <div className="page-wrap">
        {!hasProject && (
          <div className="alert-strip" style={{ justifyContent: 'space-between' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
              <I.CheckIcon />
              <span>
                No project imported. Import and analyze an Android project first to translate source files.
              </span>
            </div>
          </div>
        )}

        {/* Top Toolbar: Layer Tabs + File Picker + Pipeline Metrics */}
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
<<<<<<< HEAD
                onClick={() => { setActiveTab('ui'); selectByTab('ui') }}
=======
                onClick={() => selectByTab('ui', files)}
>>>>>>> main
              >
                <I.DeviceIcon style={{ width: 13, height: 13 }} />
                UI ➔ SwiftUI (UC-24)
              </div>
              <div
                className={`tab-item ${activeTab === 'logic' ? 'active' : ''}`}
<<<<<<< HEAD
                onClick={() => { setActiveTab('logic'); selectByTab('logic') }}
=======
                onClick={() => selectByTab('logic', files)}
>>>>>>> main
              >
                <I.CodeIcon style={{ width: 13, height: 13 }} />
                Logic ➔ Swift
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
                Backend/Data ➔ Swift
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
                  fontFamily: 'JetBrains Mono, monospace',
                  padding: '6px 10px',
                  borderRadius: 6,
                  border: '1px solid #E5E5E5',
                  background: '#fff',
                  maxWidth: 340,
                }}
              >
<<<<<<< HEAD
                {files.map((file) => (
                  <option key={file.id} value={file.id}>
                    {file.swift_code ? '✓ ' : ''}
                    {file.original_name} → {file.swift_name}
                  </option>
                ))}
=======
                {files.length === 0 ? (
                  <option value="">No project files</option>
                ) : (
                  files.map((file) => (
                    <option key={file.id} value={file.id}>
                      {file.original_name} → {file.swift_name} ({file.category})
                    </option>
                  ))
                )}
>>>>>>> main
              </select>
            </label>
          </div>

<<<<<<< HEAD
          <div style={{ display: 'flex', gap: 12, alignItems: 'center', fontSize: 12, color: '#737373', whiteSpace: 'nowrap' }}>
            <span>Pipeline Time: <strong>{duration}s</strong></span>
            <span>Assertion Score: <strong style={{ color: '#10B981' }}>{score}%</strong></span>
          </div>
        </div>

        {shownError && (
          <div style={{ color: '#EF4444', fontSize: 12, marginTop: -8, marginBottom: 12 }}>{shownError}</div>
=======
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
          <div
            style={{
              background: '#FEF2F2',
              border: '1px solid #FECACA',
              color: '#DC2626',
              fontSize: 12,
              padding: '8px 12px',
              borderRadius: 6,
              marginBottom: 14,
            }}
          >
            {error}
          </div>
>>>>>>> main
        )}

        {/* Main Workspace: UC-25 SwiftUI Code Preview (Left) + UC-26 Interactive iOS Interface Preview (Right) */}
        <div className="split-2">
          {/* LEFT PANEL: UC-24 & UC-25 Generated SwiftUI Code Preview + Optional Source XML Diff */}
          <Panel
            title={
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <span className="tree-tag tag-swift">SWIFTUI</span>
                <span style={{ fontSize: 13, fontWeight: 600, color: '#0A0A0A' }}>
                  {rightTitle} (UC-25)
                </span>
              </div>
            }
            actions={
              <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                <button
                  type="button"
                  className="btn-sm btn-sm-secondary"
                  onClick={() => setShowSourceDiff((v) => !v)}
                  disabled={!activeFile}
                >
                  {showSourceDiff ? 'Hide Source XML' : 'Compare Source'}
                </button>
                {isActiveUiLayout && (
                  <button
                    type="button"
                    className="btn-sm btn-sm-secondary"
                    onClick={handleRegenerateSwiftUI}
                    disabled={generatingLayout}
                  >
                    {generatingLayout ? 'Generating...' : 'Regenerate UI'}
                  </button>
                )}
                <button
                  type="button"
                  className="btn-sm btn-sm-secondary"
                  onClick={handleCopySwiftCode}
                  disabled={!activeFile?.swift_code}
                >
                  {copiedCode ? 'Copied!' : 'Copy Code'}
                </button>
                <button
                  type="button"
                  className="btn-sm btn-sm-primary"
                  onClick={handleDownloadSingleSwift}
                  disabled={!activeFile?.swift_code}
                >
                  Download .swift (UC-27)
                </button>
              </div>
            }
            noPad
          >
            {showSourceDiff && activeFile && (
              <div style={{ borderBottom: '1px solid #27272A' }}>
                <div
                  style={{
                    padding: '8px 14px',
                    background: '#18181B',
                    color: '#A1A1AA',
                    fontSize: 11.5,
                    display: 'flex',
                    justifyContent: 'space-between',
                    alignItems: 'center',
                  }}
                >
                  <span>
                    Original Android Source: <strong>{leftTitle}</strong>
                  </span>
                  {isActiveUiLayout && (
                    <div style={{ display: 'flex', gap: 8 }}>
                      <button
                        type="button"
                        className="btn-sm btn-sm-secondary"
                        style={{ padding: '3px 8px', fontSize: 11 }}
                        onClick={() => setIsEditingXml((v) => !v)}
                      >
                        {isEditingXml ? 'Cancel Edit' : 'Edit XML & Re-generate'}
                      </button>
                      {isEditingXml && (
                        <button
                          type="button"
                          className="btn-sm btn-sm-primary"
                          style={{ padding: '3px 8px', fontSize: 11 }}
                          onClick={handleRegenerateSwiftUI}
                          disabled={generatingLayout}
                        >
                          Apply XML → SwiftUI
                        </button>
                      )}
                    </div>
                  )}
                </div>

                {isEditingXml ? (
                  <textarea
                    value={editableXml}
                    onChange={(e) => setEditableXml(e.target.value)}
                    style={{
                      width: '100%',
                      minHeight: 180,
                      background: '#09090B',
                      color: '#E4E4E7',
                      fontFamily: 'JetBrains Mono, monospace',
                      fontSize: 12,
                      padding: 14,
                      border: 'none',
                      outline: 'none',
                      resize: 'vertical',
                    }}
                  />
                ) : (
                  <div className="code-view" style={{ maxHeight: 200 }}>
                    <pre>{leftCode}</pre>
                  </div>
                )}
              </div>
            )}

            <div className="code-view" style={{ minHeight: 500, maxHeight: 560 }}>
              {swiftLines.map((line, idx) => (
                <div className="line" key={idx}>
                  <span className="ln">{idx + 1}</span>
                  <span style={{ whiteSpace: 'pre' }}>{renderHighlightedSwiftLine(line)}</span>
                </div>
              ))}
            </div>
          </Panel>

          {/* RIGHT PANEL: UC-26 Preview Generated Interface (Interactive iOS Device Simulator) */}
          <Panel
            title="Generated iOS Interface Preview (UC-26)"
            actions={
              <div style={{ display: 'flex', gap: 6 }}>
                <button
                  type="button"
                  className="btn-sm btn-sm-secondary"
                  onClick={() =>
                    setDeviceModel((m) => (m === 'iphone15' ? 'iphonese' : 'iphone15'))
                  }
                >
                  {deviceModel === 'iphone15' ? 'iPhone 15' : 'iPhone SE'}
                </button>
                <button
                  type="button"
                  className="btn-sm btn-sm-secondary"
                  onClick={() => setDarkMode((d) => !d)}
                >
                  {darkMode ? 'Light' : 'Dark'}
                </button>
              </div>
            }
          >
            <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
              <div
                className="phone"
                style={{
                  width: deviceModel === 'iphone15' ? 286 : 258,
                  borderRadius: deviceModel === 'iphone15' ? 34 : 24,
                  transition: 'all 0.2s',
                }}
              >
                <div
                  className="phone-screen"
                  style={{
                    background: darkMode ? '#111827' : '#FFFFFF',
                    color: darkMode ? '#F9FAFB' : '#0A0A0A',
                    minHeight: deviceModel === 'iphone15' ? 500 : 440,
                    display: 'flex',
                    flexDirection: 'column',
                    justifyContent: 'space-between',
                  }}
                >
                  <div>
                    {/* iOS Status Bar */}
                    <div
                      className="ios-status"
                      style={{ color: darkMode ? '#F9FAFB' : '#0A0A0A' }}
                    >
                      <span>9:41</span>
                      <span>5G · 100%</span>
                    </div>

                    {/* iOS Navigation Bar */}
                    <div
                      className="ios-nav-title"
                      style={{
                        color: darkMode ? '#F9FAFB' : '#0A0A0A',
                        borderBottom: `1px solid ${darkMode ? '#1F2937' : '#F3F4F6'}`,
                        fontSize: 14,
                      }}
                    >
                      {activeFile ? rightTitle.replace(/\.swift$/i, '') : 'Preview'}
                    </div>

                    {/* Interactive SwiftUI Canvas */}
                    <div
                      style={{
                        padding: 14,
                        maxHeight: 375,
                        overflowY: 'auto',
                      }}
                    >
                      {!hasProject || !activeFile ? (
                        <div style={{ fontSize: 12, color: '#737373', textAlign: 'center', paddingTop: 40 }}>
                          No project imported.
                        </div>
                      ) : activeFile?.ui_tree ? (
                        renderSimulatedNode(activeFile.ui_tree)
                      ) : isActiveUiLayout ? (
                        <div style={{ fontSize: 12, color: '#737373', textAlign: 'center', paddingTop: 40 }}>
                          Click <strong>Regenerate UI</strong> to render interactive iOS controls.
                        </div>
                      ) : (
                        <div
                          className="ios-card"
                          style={{
                            margin: 0,
                            background: darkMode ? '#1F2937' : '#F5F3FF',
                          }}
                        >
                          <div
                            className="ios-name"
                            style={{ color: darkMode ? '#F9FAFB' : '#0A0A0A', marginBottom: 4 }}
                          >
                            Non-UI Swift Module
                          </div>
                          <div className="ios-sub" style={{ color: darkMode ? '#D1D5DB' : '#525252' }}>
                            <strong>{rightTitle}</strong> is a {activeFile?.category || 'Swift'} file.
                            Select an XML layout file (e.g. <code>activity_main.xml</code>) to interact
                            with its live SwiftUI screen preview.
                          </div>
                        </div>
                      )}
                    </div>
                  </div>

                  {/* Simulated iOS Action Toast + Home Indicator */}
                  <div>
                    {simToast && (
                      <div
                        style={{
                          margin: '0 14px 8px',
                          padding: '6px 10px',
                          borderRadius: 8,
                          background: '#7C3AED',
                          color: '#FFFFFF',
                          fontSize: 10.5,
                          fontWeight: 600,
                          textAlign: 'center',
                        }}
                      >
                        {simToast}
                      </div>
                    )}
                    <div
                      style={{
                        padding: '8px 0 10px',
                        display: 'flex',
                        justifyContent: 'center',
                      }}
                    >
                      <div
                        style={{
                          width: 96,
                          height: 4,
                          borderRadius: 999,
                          background: darkMode ? '#4B5563' : '#D1D5DB',
                        }}
                      />
                    </div>
                  </div>
                </div>
              </div>

              <div
                style={{
                  marginTop: 12,
                  fontSize: 11.5,
                  color: '#737373',
                  textAlign: 'center',
                }}
              >
                {activeFile?.ui_tree
                  ? `Interactive preview · ${activeFile.widget_count || 0} SwiftUI controls rendered`
                  : 'Select a UI Layout (.xml) to interact with simulated iOS controls'}
              </div>
            </div>
          </Panel>
        </div>

        {/* UC-23: Component Mapping Result Table */}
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
<<<<<<< HEAD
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
=======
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
                      <StatusPill type={hasProject ? 'success' : 'neutral'}>
                        {!hasProject ? 'No Project' : loading ? 'Running' : 'Translated'}
                      </StatusPill>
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
>>>>>>> main
              </tbody>
            </table>
          </Panel>
        </div>

        <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: 24 }}>
          <button className="btn-sm btn-sm-secondary" onClick={() => nav('/analysis')}>
            ← Back to Analysis
          </button>
          <button
            className="btn-sm btn-sm-primary"
            disabled={!hasProject || files.length === 0}
            onClick={() =>
              nav('/generation', {
                state: {
                  projectId: location.state?.projectId || activeRepo?.id || null,
                  repoName,
                  scope,
                  files: resolveSourceFiles(),
                  convertedFiles: files,
                },
              })
            }
          >
            Continue to iOS Project Generation →
          </button>
        </div>
      </div>
    </>
  )
}