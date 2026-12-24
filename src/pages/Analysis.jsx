// src/pages/Analysis.jsx
import { useState, useEffect } from 'react'
import { useNavigate, useLocation } from 'react-router-dom'
import Topbar from '../components/Topbar'
import Stepper from '../components/Stepper'
import Panel from '../components/Panel'
import CompareView from '../components/CompareView'
import StatusPill from '../components/StatusPill'
import * as I from '../components/Icons'
import { analyzeProjectCode, fetchAllProjects } from '../services/migrationService'

const SCOPES = [
  {
    id: 'all',
    title: 'Full stack',
    desc: 'Translate UI layouts, business logic, and backend/data layers together.',
  },
  {
    id: 'frontend',
    title: 'Frontend UI',
    desc: 'Convert Android XML layouts directly to SwiftUI views (UC-20).',
  },
  {
    id: 'logic',
    title: 'Business logic',
    desc: 'Translate ViewModels, Activities, and domain logic to Swift (UC-21).',
  },
  {
    id: 'backend',
    title: 'Backend & data layer',
    desc: 'Translate Retrofit APIs, Room DB, Repositories, and DTOs to Swift (UC-22).',
  },
]

const CLEAR_STALE_PROJECT = () => {
  localStorage.removeItem('ganger_repo_data')
  localStorage.removeItem('ganger_analysis_result')
  localStorage.removeItem('ganger_migrated_result')
  localStorage.removeItem('ganger_generated_project')
  localStorage.removeItem('ganger_verification_report')
}

export default function Analysis() {
  const nav = useNavigate()
  const location = useLocation()

  const [selectedScope, setSelectedScope] = useState('all')
  const [activeTab, setActiveTab] = useState('mapping') // 'mapping' | 'components' | 'unsupported' | 'platform'
  const [layerFilter, setLayerFilter] = useState('ALL')
  const [codeIndex, setCodeIndex] = useState(0)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [analysis, setAnalysis] = useState(null)
  const [projectCleared, setProjectCleared] = useState(false)

  let storedRepo = null
  try {
    const raw = localStorage.getItem('ganger_repo_data')
    if (raw) storedRepo = JSON.parse(raw)
  } catch {
    storedRepo = null
  }

  const activeRepo = projectCleared ? null : storedRepo
  const files = projectCleared
    ? []
    : location.state?.files?.length
      ? location.state.files
      : activeRepo?.files || []
  const projectId = projectCleared
    ? null
    : location.state?.projectId || activeRepo?.id || null
  const hasProject = Boolean(projectId || files.length > 0)
  const repoName = hasProject
    ? location.state?.repoName || activeRepo?.repo || 'ImportedProject'
    : 'No Project Imported'

  const runAnalysis = async (targetProjectId = projectId, targetFiles = files) => {
    if (targetFiles.length === 0 && !targetProjectId) {
      CLEAR_STALE_PROJECT()
      setAnalysis(null)
      return
    }
    setLoading(true)
    setError('')
    try {
      const result = await analyzeProjectCode({ project_id: targetProjectId, files: targetFiles })
      setAnalysis(result)
      localStorage.setItem('ganger_analysis_result', JSON.stringify(result))
    } catch (err) {
      setError(err.message || 'Failed to analyze source code.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    let cancelled = false
    const init = async () => {
      if (!hasProject) {
        CLEAR_STALE_PROJECT()
        setAnalysis(null)
        return
      }

      if (!location.state?.projectId && storedRepo?.id) {
        try {
          const projects = await fetchAllProjects()
          if (cancelled) return
          if (!Array.isArray(projects) || !projects.some((p) => p.id === storedRepo.id)) {
            CLEAR_STALE_PROJECT()
            setProjectCleared(true)
            setAnalysis(null)
            return
          }
        } catch {
          // Proceed with cached project if offline
        }
      }

      runAnalysis(projectId, files)
    }
    init()
    return () => {
      cancelled = true
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const metrics = analysis?.metrics || {}
  const mappings = analysis?.component_mappings || []
  const components = analysis?.detected_components || []
  const unsupportedApis = analysis?.unsupported_apis || []
  const platformFeatures = analysis?.platform_features || []

  const scopeCountFor = (scopeId) => {
    if (!hasProject) return 0
    if (!analysis) return files.length
    if (scopeId === 'all') return metrics.total_files ?? files.length
    if (scopeId === 'frontend') return metrics.frontend_files ?? 0
    if (scopeId === 'logic') return metrics.logic_files ?? 0
    if (scopeId === 'backend') return metrics.backend_files ?? 0
    return 0
  }

  const filteredMappings = mappings.filter(
    (m) => layerFilter === 'ALL' || m.layer === layerFilter
  )

  const handleStartTranslation = () => {
    if (!hasProject) return
    nav('/preview', {
      state: {
        projectId,
        repoName,
        files,
        scope: selectedScope,
        analysisResult: analysis,
      },
    })
  }

  return (
    <>
      <Topbar
        title={`Code Analysis: ${repoName}`}
        actions={
          <button
            className="btn-sm btn-sm-secondary"
            onClick={() => runAnalysis()}
            disabled={loading || !hasProject}
          >
            <I.RefreshIcon /> {loading ? 'Analyzing...' : 'Re-run Analysis'}
          </button>
        }
      />
      <Stepper steps={['Import', 'Analyze', 'Translate', 'Verify']} current={1} />

      <div className="page-wrap">
        <div className="alert-strip" style={{ justifyContent: 'space-between' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <I.CheckIcon />
            <span>
              {!hasProject
                ? 'No project imported. Import an Android project first to run code analysis.'
                : loading
                  ? `Analyzing ${files.length} source files for components, APIs, and mappings...`
                  : `Analyzed ${metrics.total_files ?? files.length} files (${metrics.total_classes ?? 0
                  } classes, ${metrics.total_functions ?? 0} functions, ${metrics.total_ui_widgets ?? 0
                  } UI widgets). Select translation scope below.`}
            </span>
          </div>
          {hasProject && analysis && (
            <StatusPill type="success">
              Readiness: {metrics.readiness_score ?? 95}%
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

        {/* Top Split: UC-19 Select Translation Scope + UC-14 Source Code Breakdown */}
        <div className="split-2">
          <Panel title="Select Translation Scope (UC-19)">
            <div className="scope-grid">
              {SCOPES.map((s) => {
                const count = scopeCountFor(s.id)
                return (
                  <div
                    key={s.id}
                    className={`scope-box ${selectedScope === s.id ? 'selected' : ''}`}
                    onClick={() => setSelectedScope(s.id)}
                  >
                    <div className="scope-box-top">
                      <div className="scope-box-title">
                        {s.title}{' '}
                        <span style={{ fontSize: 11, color: '#7C3AED', fontWeight: 600 }}>
                          ({count} {count === 1 ? 'file' : 'files'})
                        </span>
                      </div>
                      <input
                        type="radio"
                        className="scope-box-radio"
                        checked={selectedScope === s.id}
                        readOnly
                      />
                    </div>
                    <div className="scope-box-desc">{s.desc}</div>
                  </div>
                )
              })}
            </div>
          </Panel>

          <Panel noPad title="Source Layer Breakdown (UC-14)">
            <div className="meta-list">
              <div className="meta-item">
                <span className="mi-lbl">Frontend UI Layouts (XML → SwiftUI)</span>
                <span className="mi-val">{metrics.frontend_files ?? 0} files</span>
              </div>
              <div className="meta-item">
                <span className="mi-lbl">Business Logic (ViewModels / Activities)</span>
                <span className="mi-val">{metrics.logic_files ?? 0} files</span>
              </div>
              <div className="meta-item">
                <span className="mi-lbl">Backend &amp; Data Layer (API / DB / DTOs)</span>
                <span className="mi-val">{metrics.backend_files ?? 0} files</span>
              </div>
              <div className="meta-item">
                <span className="mi-lbl">Unsupported APIs Flagged (UC-16)</span>
                <span
                  className="mi-val"
                  style={{ color: unsupportedApis.length > 0 ? '#D97706' : '#10B981' }}
                >
                  {unsupportedApis.length} {unsupportedApis.length === 1 ? 'item' : 'items'}
                </span>
              </div>
              <div className="meta-item">
                <span className="mi-lbl">Platform Features Detected (UC-17)</span>
                <span className="mi-val">{platformFeatures.length} features</span>
              </div>
            </div>
          </Panel>
        </div>

        {/* Bottom Section: UC-15, UC-16, UC-17, UC-18 & UC-23 Inspection Tabs */}
        <div style={{ marginTop: 22 }}>
          <div
            style={{
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              marginBottom: 14,
              flexWrap: 'wrap',
              gap: 10,
            }}
          >
            <div className="tab-group">
              <div
                className={`tab-item ${activeTab === 'mapping' ? 'active' : ''}`}
                onClick={() => setActiveTab('mapping')}
              >
                Component Mapping ({mappings.length})
              </div>
              <div
                className={`tab-item ${activeTab === 'code' ? 'active' : ''}`}
                onClick={() => setActiveTab('code')}
              >
                What can convert
              </div>
              <div
                className={`tab-item ${activeTab === 'components' ? 'active' : ''}`}
                onClick={() => setActiveTab('components')}
              >
                Android Components ({components.length})
              </div>
              <div
                className={`tab-item ${activeTab === 'unsupported' ? 'active' : ''}`}
                onClick={() => setActiveTab('unsupported')}
              >
                Unsupported APIs ({unsupportedApis.length})
              </div>
              <div
                className={`tab-item ${activeTab === 'platform' ? 'active' : ''}`}
                onClick={() => setActiveTab('platform')}
              >
                Platform Features ({platformFeatures.length})
              </div>
            </div>

            {activeTab === 'mapping' && (
              <select
                className="filter-select"
                value={layerFilter}
                onChange={(e) => setLayerFilter(e.target.value)}
              >
                <option value="ALL">All Layers ({mappings.length})</option>
                <option value="Frontend UI">Frontend UI</option>
                <option value="Business Logic">Business Logic</option>
                <option value="Backend & Data">Backend &amp; Data</option>
              </select>
            )}
          </div>

          {activeTab === 'code' && (
            <Panel
              title="Line-by-line conversion check"
              actions={
                <select className="filter-select" value={codeIndex} onChange={(e) => setCodeIndex(Number(e.target.value))}>
                  {files.map((f, i) => (
                    <option key={i} value={i}>{f.filename || f.path}</option>
                  ))}
                </select>
              }
            >
              {files.length === 0 ? (
                <div style={{ fontSize: 12.5, color: '#737373' }}>Import a project to check its code.</div>
              ) : (
                <CompareView
                  source={(files[codeIndex] || files[0]).content || ''}
                  sourceName={(files[codeIndex] || files[0]).filename || (files[codeIndex] || files[0]).path}
                />
              )}
            </Panel>
          )}

          {/* Tab 1: UC-18 & UC-23 Component Mapping Result */}
          {activeTab === 'mapping' && (
            <Panel
              title="Generated Component Mapping Result (UC-18 / UC-23)"
              actions={<StatusPill type="success">{filteredMappings.length} rules mapped</StatusPill>}
              noPad
            >
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Source File</th>
                    <th>Android Component</th>
                    <th>Layer</th>
                    <th>iOS Target</th>
                    <th>Target Framework</th>
                    <th>Confidence</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredMappings.length === 0 ? (
                    <tr>
                      <td colSpan={6} style={{ textAlign: 'center', padding: 24, color: '#737373' }}>
                        {!hasProject
                          ? 'No project imported.'
                          : loading
                            ? 'Generating component mappings...'
                            : 'No component mappings detected for the selected filter.'}
                      </td>
                    </tr>
                  ) : (
                    filteredMappings.map((m, idx) => (
                      <tr key={`${m.source_path}-${m.source_component}-${idx}`}>
                        <td style={{ fontFamily: 'JetBrains Mono', fontSize: 12 }}>
                          {m.source_file}
                        </td>
                        <td className="cell-strong">
                          <code className="map-from">{m.source_component}</code>
                        </td>
                        <td>{m.layer}</td>
                        <td>
                          <code className="map-to">{m.ios_target}</code>
                        </td>
                        <td>{m.ios_framework}</td>
                        <td>
                          <StatusPill type="success">{m.confidence}</StatusPill>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </Panel>
          )}

          {/* Tab 2: UC-15 Detect Android Components */}
          {activeTab === 'components' && (
            <Panel
              title="Detected Android UI & Architectural Components (UC-15)"
              actions={<StatusPill type="info">{components.length} unique types</StatusPill>}
              noPad
            >
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Component</th>
                    <th>Category</th>
                    <th>Layer</th>
                    <th>Occurrences</th>
                    <th>Found In</th>
                  </tr>
                </thead>
                <tbody>
                  {components.length === 0 ? (
                    <tr>
                      <td colSpan={5} style={{ textAlign: 'center', padding: 24, color: '#737373' }}>
                        {!hasProject ? 'No project imported.' : 'No Android components detected yet.'}
                      </td>
                    </tr>
                  ) : (
                    components.map((c, idx) => (
                      <tr key={`${c.component}-${idx}`}>
                        <td className="cell-strong" style={{ fontFamily: 'JetBrains Mono', fontSize: 12 }}>
                          {c.component}
                        </td>
                        <td>{c.category}</td>
                        <td style={{ textTransform: 'capitalize' }}>{c.layer}</td>
                        <td>{c.count}</td>
                        <td style={{ fontSize: 11.5, color: '#737373', fontFamily: 'JetBrains Mono' }}>
                          {c.files.slice(0, 2).join(', ')}
                          {c.files.length > 2 ? ` +${c.files.length - 2} more` : ''}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </Panel>
          )}

          {/* Tab 3: UC-16 Detect Unsupported APIs */}
          {activeTab === 'unsupported' && (
            <Panel
              title="Detected Unsupported or Non-Portable Android APIs (UC-16)"
              actions={
                <StatusPill type={unsupportedApis.length > 0 ? 'warn' : 'success'}>
                  {unsupportedApis.length > 0
                    ? `${unsupportedApis.length} require adaptation`
                    : 'No blocking APIs'}
                </StatusPill>
              }
              noPad
            >
              {unsupportedApis.length === 0 ? (
                <div style={{ padding: 24, textAlign: 'center', fontSize: 12.5, color: '#737373' }}>
                  {!hasProject
                    ? 'No project imported.'
                    : 'No unsupported Android hardware or legacy APIs detected in the selected files.'}
                </div>
              ) : (
                unsupportedApis.map((item, idx) => (
                  <div className="diag-row" key={`${item.file}-${item.line}-${idx}`}>
                    <I.WarnIcon className={item.severity === 'Error' ? 'svg-fail' : 'svg-warn'} />
                    <div className="diag-info">
                      <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                        <span className="diag-ttl">{item.api}</span>
                        <StatusPill type={item.severity === 'Error' ? 'error' : 'warn'}>
                          {item.severity}
                        </StatusPill>
                      </div>
                      <div className="diag-dsc">{item.reason}</div>
                      <div className="diag-map">
                        {item.file}:{item.line} → <strong>iOS Target: {item.ios_alternative}</strong>
                      </div>
                    </div>
                  </div>
                ))
              )}
            </Panel>
          )}

          {/* Tab 4: UC-17 Detect Platform-Specific Features */}
          {activeTab === 'platform' && (
            <Panel
              title="Detected Platform-Specific Android Features & Permissions (UC-17)"
              actions={<StatusPill type="info">{platformFeatures.length} features</StatusPill>}
              noPad
            >
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Platform Feature</th>
                    <th>Category</th>
                    <th>Android Signal</th>
                    <th>Recommended iOS Equivalent</th>
                  </tr>
                </thead>
                <tbody>
                  {platformFeatures.length === 0 ? (
                    <tr>
                      <td colSpan={4} style={{ textAlign: 'center', padding: 24, color: '#737373' }}>
                        {!hasProject
                          ? 'No project imported.'
                          : 'No platform-specific hardware, permission, or intent features detected.'}
                      </td>
                    </tr>
                  ) : (
                    platformFeatures.map((pf, idx) => (
                      <tr key={`${pf.feature}-${idx}`}>
                        <td className="cell-strong">{pf.feature}</td>
                        <td>{pf.category}</td>
                        <td>
                          <code className="map-from">{pf.android_signal}</code>
                        </td>
                        <td>
                          <code className="map-to">{pf.ios_equivalent}</code>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </Panel>
          )}
        </div>

        <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: 20 }}>
          <button className="btn-sm btn-sm-secondary" onClick={() => nav('/import')}>
            ← Back
          </button>
          <button
            className="btn-sm btn-sm-primary"
            onClick={handleStartTranslation}
            disabled={!hasProject || files.length === 0 || scopeCountFor(selectedScope) === 0}
          >
            Start translation ({SCOPES.find((s) => s.id === selectedScope)?.title}) →
          </button>
        </div>
      </div>
    </>
  )
}