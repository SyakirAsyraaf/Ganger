// src/pages/Generation.jsx
import { useState, useEffect } from 'react'
import { useNavigate, useLocation } from 'react-router-dom'
import Topbar from '../components/Topbar'
import Stepper from '../components/Stepper'
import Panel from '../components/Panel'
import StatusPill from '../components/StatusPill'
import * as I from '../components/Icons'
import {
  generateIOSProject,
  fetchGeneratedProjects,
  fetchGeneratedProjectDetails,
  downloadGeneratedIOSProject,
  rerunIOSMigration,
  fetchAllProjects,
} from '../services/migrationService'

const CLEAR_STALE_PROJECT = () => {
  localStorage.removeItem('ganger_repo_data')
  localStorage.removeItem('ganger_analysis_result')
  localStorage.removeItem('ganger_migrated_result')
  localStorage.removeItem('ganger_generated_project')
  localStorage.removeItem('ganger_verification_report')
}

function cleanAppIdentifier(raw) {
  const cleaned = String(raw || 'MigratedIOSApp').replace(/[^a-zA-Z0-9]/g, '')
  if (!cleaned) return 'MigratedIOSApp'
  return cleaned[0].toUpperCase() + cleaned.slice(1)
}

export default function Generation() {
  const nav = useNavigate()
  const location = useLocation()

  let storedRepo = null
  let storedMigration = null
  try {
    const r = localStorage.getItem('ganger_repo_data')
    if (r) storedRepo = JSON.parse(r)
    const m = localStorage.getItem('ganger_migrated_result')
    if (m) storedMigration = JSON.parse(m)
  } catch {
    storedRepo = null
    storedMigration = null
  }

  const [projectCleared, setProjectCleared] = useState(false)

  const activeRepo = projectCleared ? null : storedRepo
  const activeMigration = projectCleared ? null : storedMigration

  const sourceProjectId = projectCleared
    ? null
    : location.state?.projectId || activeRepo?.id || null
  const sourceFiles = projectCleared
    ? []
    : location.state?.files?.length
    ? location.state.files
    : activeRepo?.files || []
  const initialConvertedFiles = projectCleared
    ? []
    : location.state?.convertedFiles?.length
    ? location.state.convertedFiles
    : activeMigration?.converted_files || []

  const hasProject = Boolean(
    sourceProjectId || sourceFiles.length > 0 || initialConvertedFiles.length > 0
  )

  const initialRepoName = hasProject
    ? location.state?.repoName || activeRepo?.repo || 'MigratedIOSApp'
    : ''
  const initialAppName = hasProject ? cleanAppIdentifier(initialRepoName) : ''

  // Build Configuration State (UC-28 & UC-30)
  const [appName, setAppName] = useState(initialAppName)
  const [bundleId, setBundleId] = useState(
    initialAppName ? `com.ganger.${initialAppName.toLowerCase()}` : ''
  )
  const [iosTarget, setIosTarget] = useState('17.0')
  const [scope, setScope] = useState(
    location.state?.scope || activeMigration?.scope || 'all'
  )

  // Generated Project State (UC-31)
  const [generatedProject, setGeneratedProject] = useState(null)
  const [buildHistory, setBuildHistory] = useState([])
  const [selectedFilePath, setSelectedFilePath] = useState('')
  const [groupFilter, setGroupFilter] = useState('ALL')

  const [generating, setGenerating] = useState(false)
  const [rerunning, setRerunning] = useState(false)
  const [downloading, setDownloading] = useState(false)
  const [copiedFile, setCopiedFile] = useState(false)
  const [error, setError] = useState('')
  const [statusMsg, setStatusMsg] = useState('')

  const refreshHistory = async () => {
    try {
      const list = await fetchGeneratedProjects()
      setBuildHistory(list)
    } catch {
      // Non-blocking history load
    }
  }

  const applyGeneratedBuild = (proj, migrationResult = null) => {
    setGeneratedProject(proj)
    setAppName(proj.app_name || appName)
    setBundleId(proj.bundle_id || bundleId)
    setIosTarget(proj.ios_target || iosTarget)
    setScope(proj.scope || scope)

    const projFiles = proj.files || []
    const defaultFile =
      projFiles.find((f) => f.folder_group === 'App Entry') ||
      projFiles.find((f) => f.folder_group === 'Views') ||
      projFiles[0]
    setSelectedFilePath(defaultFile ? defaultFile.relative_path : '')

    localStorage.setItem('ganger_generated_project', JSON.stringify(proj))
    if (migrationResult) {
      localStorage.setItem('ganger_migrated_result', JSON.stringify(migrationResult))
    }
  }

  // UC-28: Generate iOS Project on initial load when an imported project exists
  const runInitialGeneration = async () => {
    if (!hasProject) {
      CLEAR_STALE_PROJECT()
      setGeneratedProject(null)
      setBuildHistory([])
      return
    }

    if (!location.state?.projectId && storedRepo?.id) {
      try {
        const projects = await fetchAllProjects()
        if (!Array.isArray(projects) || !projects.some((p) => p.id === storedRepo.id)) {
          CLEAR_STALE_PROJECT()
          setProjectCleared(true)
          setAppName('')
          setBundleId('')
          setGeneratedProject(null)
          setBuildHistory([])
          return
        }
      } catch {
        // Proceed with cached project if offline
      }
    }

    setGenerating(true)
    setError('')
    try {
      const res = await generateIOSProject({
        source_project_id: sourceProjectId,
        app_name: appName,
        bundle_id: bundleId,
        ios_target: iosTarget,
        scope,
        converted_files: initialConvertedFiles,
        files: sourceFiles,
        revision: 1,
      })
      applyGeneratedBuild(res.data, res.migration_result)
      setStatusMsg(`Generated Xcode & SwiftUI project "${res.data.app_name}" (v${res.data.revision}).`)
      await refreshHistory()
    } catch (err) {
      setError(err.message || 'Failed to generate iOS project.')
    } finally {
      setGenerating(false)
    }
  }

  useEffect(() => {
    runInitialGeneration()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  // UC-30: Re-run Migration & rebuild iOS project
  const handleRerunMigration = async () => {
    if (!hasProject) return
    setRerunning(true)
    setError('')
    setStatusMsg('')
    try {
      if (generatedProject?.id && (sourceFiles.length > 0 || sourceProjectId)) {
        const res = await rerunIOSMigration(generatedProject.id, {
          app_name: appName,
          bundle_id: bundleId,
          ios_target: iosTarget,
          scope,
          source_project_id: sourceProjectId,
          files: sourceFiles,
        })
        applyGeneratedBuild(res.data, res.migration_result)
        setStatusMsg(
          `Migration re-executed successfully — built ${res.data.app_name} (Revision v${res.data.revision}).`
        )
      } else {
        const nextRev = (generatedProject?.revision || 0) + 1
        const res = await generateIOSProject({
          source_project_id: sourceProjectId,
          app_name: appName,
          bundle_id: bundleId,
          ios_target: iosTarget,
          scope,
          converted_files: sourceFiles.length > 0 ? [] : initialConvertedFiles,
          files: sourceFiles,
          revision: nextRev,
        })
        applyGeneratedBuild(res.data, res.migration_result)
        setStatusMsg(
          `Project rebuilt successfully — ${res.data.app_name} (Revision v${res.data.revision}).`
        )
      }
      await refreshHistory()
    } catch (err) {
      setError(err.message || 'Failed to re-run migration.')
    } finally {
      setRerunning(false)
    }
  }

  // UC-29: Download Generated iOS Project (.zip)
  const handleDownloadProjectZip = async () => {
    if (!generatedProject?.id) return
    setDownloading(true)
    setError('')
    try {
      await downloadGeneratedIOSProject(
        generatedProject.id,
        `${generatedProject.app_name}_iOS_v${generatedProject.revision}.zip`
      )
    } catch (err) {
      setError(err.message || 'Failed to download iOS project archive.')
    } finally {
      setDownloading(false)
    }
  }

  // UC-31: Switch to another generated project build in history
  const handleSelectBuild = async (genId) => {
    if (!genId) return
    setGenerating(true)
    setError('')
    try {
      const details = await fetchGeneratedProjectDetails(Number(genId))
      applyGeneratedBuild(details)
      setStatusMsg(`Loaded build ${details.app_name} (v${details.revision}).`)
    } catch (err) {
      setError(err.message || 'Failed to load selected build.')
    } finally {
      setGenerating(false)
    }
  }

  const allFiles = generatedProject?.files || []
  const filteredFiles = allFiles.filter(
    (f) => groupFilter === 'ALL' || f.folder_group === groupFilter
  )
  const activeFile =
    allFiles.find((f) => f.relative_path === selectedFilePath) || allFiles[0] || null

  const handleCopyActiveFile = async () => {
    if (!activeFile?.content) return
    try {
      await navigator.clipboard.writeText(activeFile.content)
      setCopiedFile(true)
      setTimeout(() => setCopiedFile(false), 1800)
    } catch {
      setCopiedFile(false)
    }
  }

  const handleDownloadSingleFile = () => {
    if (!activeFile?.content) return
    const blob = new Blob([activeFile.content], { type: 'text/plain;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = activeFile.file_name
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
  }

  const summary = generatedProject?.summary || {}
  const folderGroups = Array.from(new Set(allFiles.map((f) => f.folder_group)))
  const headerTitle = hasProject
    ? generatedProject?.app_name || appName
    : 'No Project Imported'

  return (
    <>
      <Topbar
        title={`iOS Project Generation: ${headerTitle}`}
        actions={
          <div style={{ display: 'flex', gap: 8 }}>
            <button
              className="btn-sm btn-sm-secondary"
              onClick={handleRerunMigration}
              disabled={!hasProject || generating || rerunning}
            >
              <I.RefreshIcon />
              {rerunning ? 'Re-running Migration...' : 'Re-run Migration (UC-30)'}
            </button>
            <button
              className="btn-sm btn-sm-primary"
              onClick={handleDownloadProjectZip}
              disabled={!hasProject || !generatedProject?.id || downloading || generating}
            >
              {I.DownloadIcon && <I.DownloadIcon />}
              {downloading ? 'Preparing ZIP...' : 'Download iOS Project .ZIP (UC-29)'}
            </button>
          </div>
        }
      />
      <Stepper steps={['Import', 'Analyze', 'Translate', 'Verify']} current={2} />

      <div className="page-wrap">
        {/* Status Banner */}
        <div className="alert-strip" style={{ justifyContent: 'space-between' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <I.CheckIcon />
            <span>
              {!hasProject
                ? 'No project imported. Import and translate an Android project first to generate an iOS project.'
                : generating
                ? 'Packaging Xcode project (.xcodeproj), SwiftPM manifest, and SwiftUI views...'
                : statusMsg ||
                  (generatedProject
                    ? `iOS Project "${generatedProject.app_name}" (v${generatedProject.revision}) is packaged and ready for Xcode.`
                    : 'Configure target iOS build parameters and generate your Xcode project.')}
            </span>
          </div>
          {hasProject && generatedProject && (
            <StatusPill type="success">
              Build v{generatedProject.revision} · {generatedProject.status}
            </StatusPill>
          )}
        </div>

        {error && (
          <div
            style={{
              background: '#FEF2F2',
              border: '1px solid #FECACA',
              color: '#DC2626',
              fontSize: 12.5,
              padding: '10px 14px',
              borderRadius: 8,
              marginBottom: 16,
            }}
          >
            {error}
          </div>
        )}

        {/* Top Split: Build Configuration & Re-run (UC-28 / UC-30) + Generated Project Details (UC-31) */}
        <div className="split-2">
          {/* Left: Build Configuration & Re-run Controls */}
          <Panel
            title="iOS Project Configuration & Re-run (UC-28 / UC-30)"
            actions={
              hasProject &&
              buildHistory.length > 0 && (
                <select
                  className="filter-select"
                  value={generatedProject?.id || ''}
                  onChange={(e) => handleSelectBuild(e.target.value)}
                >
                  {buildHistory.map((b) => (
                    <option key={b.id} value={b.id}>
                      Build #{b.id} · {b.app_name} (v{b.revision})
                    </option>
                  ))}
                </select>
              )
            }
          >
            <div className="split-equal" style={{ gap: 12 }}>
              <div className="form-group" style={{ marginBottom: 10 }}>
                <label>iOS App Name</label>
                <input
                  type="text"
                  className="form-input"
                  value={appName}
                  onChange={(e) => setAppName(e.target.value)}
                  placeholder="No project imported"
                  disabled={!hasProject}
                />
              </div>
              <div className="form-group" style={{ marginBottom: 10 }}>
                <label>Bundle Identifier</label>
                <input
                  type="text"
                  className="form-input"
                  style={{ fontFamily: 'JetBrains Mono, monospace', fontSize: 12 }}
                  value={bundleId}
                  onChange={(e) => setBundleId(e.target.value)}
                  placeholder="com.ganger.app"
                  disabled={!hasProject}
                />
              </div>
            </div>

            <div className="split-equal" style={{ gap: 12 }}>
              <div className="form-group" style={{ marginBottom: 12 }}>
                <label>Minimum iOS Deployment Target</label>
                <select
                  className="form-input"
                  value={iosTarget}
                  onChange={(e) => setIosTarget(e.target.value)}
                  disabled={!hasProject}
                >
                  <option value="17.0">iOS 17.0 (SwiftUI + SwiftData)</option>
                  <option value="16.0">iOS 16.0 (NavigationStack)</option>
                  <option value="15.0">iOS 15.0 (Legacy Compatibility)</option>
                </select>
              </div>
              <div className="form-group" style={{ marginBottom: 12 }}>
                <label>Translation Scope for Re-run</label>
                <select
                  className="form-input"
                  value={scope}
                  onChange={(e) => setScope(e.target.value)}
                  disabled={!hasProject}
                >
                  <option value="all">Full stack (UI + Logic + Data)</option>
                  <option value="frontend">Frontend UI Only (SwiftUI)</option>
                  <option value="logic">Business Logic Only</option>
                  <option value="backend">Backend &amp; Data Layer Only</option>
                </select>
              </div>
            </div>

            <div style={{ display: 'flex', gap: 8, justifyContent: 'flex-end', marginTop: 4 }}>
              <button
                type="button"
                className="btn-sm btn-sm-primary"
                onClick={handleRerunMigration}
                disabled={!hasProject || generating || rerunning}
              >
                <I.RefreshIcon />
                {rerunning
                  ? 'Re-running Pipeline...'
                  : generatedProject
                  ? 'Re-run Migration & Rebuild (UC-30)'
                  : 'Generate iOS Project (UC-28)'}
              </button>
            </div>

            {/* Automated Packaging Pipeline Checklist */}
            <div style={{ marginTop: 16, borderTop: '1px solid #EDEDED', paddingTop: 12 }}>
              <div className="board-item" style={{ padding: '8px 0' }}>
                <div className="board-item-left">
                  <div className={`board-icon ${generatedProject ? 'done' : 'todo'}`}>
                    <I.CheckIcon />
                  </div>
                  <div className="board-txt">
                    <span className="board-ttl">SwiftUI App Entry Point (@main)</span>
                    <span className="board-dsc">
                      Wired root scene to {generatedProject?.entry_view || 'ContentView'}()
                    </span>
                  </div>
                </div>
                <StatusPill type={generatedProject ? 'success' : 'neutral'}>
                  {generatedProject ? 'Generated' : 'Pending'}
                </StatusPill>
              </div>

              <div className="board-item" style={{ padding: '8px 0' }}>
                <div className="board-item-left">
                  <div className={`board-icon ${generatedProject ? 'done' : 'todo'}`}>
                    <I.CheckIcon />
                  </div>
                  <div className="board-txt">
                    <span className="board-ttl">Xcode Project &amp; SwiftPM Manifest</span>
                    <span className="board-dsc">
                      Generated {generatedProject?.app_name || appName || 'App'}.xcodeproj, Package.swift &amp; Info.plist
                    </span>
                  </div>
                </div>
                <StatusPill type={generatedProject ? 'success' : 'neutral'}>
                  {generatedProject ? 'Packaged' : 'Pending'}
                </StatusPill>
              </div>
            </div>
          </Panel>

          {/* Right: UC-31 View Generated Project Details */}
          <Panel
            title="Generated Project Details (UC-31)"
            actions={
              generatedProject && (
                <StatusPill type="info">Revision v{generatedProject.revision}</StatusPill>
              )
            }
            noPad
          >
            <div className="meta-list">
              <div className="meta-item">
                <span className="mi-lbl">Project / App Name</span>
                <span className="mi-val">{generatedProject?.app_name || appName || '—'}</span>
              </div>
              <div className="meta-item">
                <span className="mi-lbl">Bundle Identifier</span>
                <span className="mi-val" style={{ fontFamily: 'JetBrains Mono', fontSize: 11.5 }}>
                  {generatedProject?.bundle_id || bundleId || '—'}
                </span>
              </div>
              <div className="meta-item">
                <span className="mi-lbl">Target SDK &amp; Language</span>
                <span className="mi-val">
                  {hasProject
                    ? `iOS ${generatedProject?.ios_target || iosTarget}+ · Swift 5.9 / SwiftUI`
                    : '—'}
                </span>
              </div>
              <div className="meta-item">
                <span className="mi-lbl">Root SwiftUI Scene</span>
                <span className="mi-val" style={{ color: '#7C3AED' }}>
                  {generatedProject?.entry_view ? `${generatedProject.entry_view}.swift` : '—'}
                </span>
              </div>
              <div className="meta-item">
                <span className="mi-lbl">Total Packaged Files</span>
                <span className="mi-val">{generatedProject?.total_files ?? 0} files</span>
              </div>
              <div className="meta-item">
                <span className="mi-lbl">Total Generated LOC</span>
                <span className="mi-val">
                  {(generatedProject?.total_loc ?? 0).toLocaleString()} lines
                </span>
              </div>
              <div className="meta-item">
                <span className="mi-lbl">Layer Composition</span>
                <span className="mi-val">
                  {summary.views_count ?? 0} Views · {summary.viewmodels_count ?? 0} Logic ·{' '}
                  {summary.services_count ?? 0} Services
                </span>
              </div>
              <div className="meta-item">
                <span className="mi-lbl">Generated Timestamp</span>
                <span className="mi-val">{generatedProject?.created_at || '—'}</span>
              </div>
            </div>
          </Panel>
        </div>

        {/* Bottom Split: Generated Xcode Project Explorer & File Viewer (UC-31) */}
        <div className="split-2" style={{ marginTop: 22 }}>
          <Panel
            title={`Generated iOS Project Structure (${filteredFiles.length} files)`}
            actions={
              <select
                className="filter-select"
                value={groupFilter}
                onChange={(e) => setGroupFilter(e.target.value)}
              >
                <option value="ALL">All Groups ({allFiles.length})</option>
                {folderGroups.map((g) => (
                  <option key={g} value={g}>
                    {g}
                  </option>
                ))}
              </select>
            }
            noPad
          >
            <div className="file-tree-wrap" style={{ maxHeight: 440 }}>
              {filteredFiles.length === 0 ? (
                <div style={{ padding: 24, textAlign: 'center', fontSize: 12, color: '#737373' }}>
                  {!hasProject
                    ? 'No project imported.'
                    : generating
                    ? 'Generating iOS project file tree...'
                    : 'No generated project files available yet.'}
                </div>
              ) : (
                filteredFiles.map((f) => {
                  const isSelected = activeFile?.relative_path === f.relative_path
                  return (
                    <div
                      key={f.relative_path}
                      className="tree-item"
                      style={{
                        background: isSelected ? '#F5F3FF' : undefined,
                        fontWeight: isSelected ? 600 : 400,
                      }}
                      onClick={() => setSelectedFilePath(f.relative_path)}
                    >
                      <I.FileIcon />
                      <span
                        style={{
                          flex: 1,
                          overflow: 'hidden',
                          textOverflow: 'ellipsis',
                          whiteSpace: 'nowrap',
                          color: isSelected ? '#6D28D9' : '#0A0A0A',
                        }}
                        title={f.relative_path}
                      >
                        {f.relative_path}
                      </span>
                      <span style={{ fontSize: 10.5, color: '#737373' }}>{f.loc} LOC</span>
                      <span className="tree-tag tag-swift">{f.file_type}</span>
                    </div>
                  )
                })
              )}
            </div>
          </Panel>

          <Panel
            title={
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <span className="tree-tag tag-swift">
                  {activeFile?.folder_group || 'IOS PROJECT'}
                </span>
                <span style={{ fontFamily: 'JetBrains Mono', fontSize: 12.5 }}>
                  {activeFile?.relative_path || 'No file selected'}
                </span>
              </div>
            }
            actions={
              <div style={{ display: 'flex', gap: 6 }}>
                <button
                  type="button"
                  className="btn-sm btn-sm-secondary"
                  onClick={handleCopyActiveFile}
                  disabled={!activeFile?.content}
                >
                  {copiedFile ? 'Copied!' : 'Copy'}
                </button>
                <button
                  type="button"
                  className="btn-sm btn-sm-secondary"
                  onClick={handleDownloadSingleFile}
                  disabled={!activeFile?.content}
                >
                  Download File
                </button>
              </div>
            }
            noPad
          >
            <div className="code-view" style={{ minHeight: 400, maxHeight: 440 }}>
              <pre>{activeFile?.content || '// Select a generated file on the left to inspect its contents.'}</pre>
            </div>
          </Panel>
        </div>

        {/* Bottom Navigation */}
        <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: 24 }}>
          <button className="btn-sm btn-sm-secondary" onClick={() => nav('/preview')}>
            ← Back to UI Preview
          </button>
          <div style={{ display: 'flex', gap: 8 }}>
            <button
              className="btn-sm btn-sm-secondary"
              onClick={handleDownloadProjectZip}
              disabled={!hasProject || !generatedProject?.id || downloading}
            >
              Download .ZIP Archive (UC-29)
            </button>
            <button
              className="btn-sm btn-sm-primary"
              disabled={!hasProject || !generatedProject?.id}
              onClick={() =>
                nav('/verification', {
                  state: {
                    generatedProjectId: generatedProject?.id,
                    appName: generatedProject?.app_name || appName,
                  },
                })
              }
            >
              Proceed to Code Verification →
            </button>
          </div>
        </div>
      </div>
    </>
  )
}