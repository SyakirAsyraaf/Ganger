// src/pages/Import.jsx
import { useState, useEffect, useRef } from 'react'
import { useNavigate } from 'react-router-dom'
import Topbar from '../components/Topbar'
import Stepper from '../components/Stepper'
import Panel from '../components/Panel'
import StatusPill from '../components/StatusPill'
import * as I from '../components/Icons'
import {
  fetchGitHubRepo,
  uploadAndroidZip,
  uploadAndroidFolder,
  fetchAllProjects,
  saveProjectFileSelection,
  deleteImportedProject,
} from '../services/migrationService'

const ALLOWED_LOCAL_EXTS = ['.xml', '.kt', '.java', '.gradle', '.kts', '.properties']
const SKIP_FOLDER_SEGMENTS = ['build', '.gradle', '.git', '.idea', 'node_modules', 'test', 'androidtest']

const CLEAR_DOWNSTREAM_KEYS = () => {
  localStorage.removeItem('ganger_analysis_result')
  localStorage.removeItem('ganger_migrated_result')
  localStorage.removeItem('ganger_generated_project')
  localStorage.removeItem('ganger_verification_report')
}

export default function Import() {
  const nav = useNavigate()
  const zipInputRef = useRef(null)
  const folderInputRef = useRef(null)

  // Import source mode: 'github' (UC-09) or 'upload' (UC-08)
  const [importMode, setImportMode] = useState('github')
  const [repoUrl, setRepoUrl] = useState('https://github.com/MindorksOpenSource/android-mvvm-architecture')
  const [customProjectName, setCustomProjectName] = useState('')
  const [dragActive, setDragActive] = useState(false)

  const [loading, setLoading] = useState(false)
  const [importedProject, setImportedProject] = useState(null)
  const [error, setError] = useState('')

  // UC-10: File selection, filtering & source preview state
  const [selectedPaths, setSelectedPaths] = useState([])
  const [fileSearch, setFileSearch] = useState('')
  const [categoryFilter, setCategoryFilter] = useState('ALL')
  const [previewFile, setPreviewFile] = useState(null)

  useEffect(() => {
    let cancelled = false
    const syncProjectState = async () => {
      try {
        const projects = await fetchAllProjects()
        if (cancelled) return
        if (!Array.isArray(projects) || projects.length === 0) {
          localStorage.removeItem('ganger_repo_data')
          CLEAR_DOWNSTREAM_KEYS()
          setImportedProject(null)
          setSelectedPaths([])
          return
        }
        const raw = localStorage.getItem('ganger_repo_data')
        if (raw) {
          const parsed = JSON.parse(raw)
          if (parsed?.id && !projects.some((p) => p.id === parsed.id)) {
            localStorage.removeItem('ganger_repo_data')
            CLEAR_DOWNSTREAM_KEYS()
            setImportedProject(null)
            setSelectedPaths([])
          }
        }
      } catch {
        // Non-blocking sync check
      }
    }
    syncProjectState()
    return () => {
      cancelled = true
    }
  }, [])

  const hydrateImportedProject = (raw) => {
    const rawFiles = raw.files || []
    const files = rawFiles.map((file) => {
      const path = file.path || file.filename || 'unnamed_file'
      return {
        ...file,
        filename: path,
        path,
        type: file.type || (path.includes('.') ? path.split('.').pop() : 'file'),
        category: file.category || 'LOGIC',
        loc: file.loc || (file.content ? file.content.split('\n').length : 0),
      }
    })

    const normalized = {
      id: raw.id,
      repo: raw.name || raw.repo || 'AndroidProject',
      source_type: raw.source_type || 'github',
      source_ref: raw.source_ref || repoUrl,
      branch: raw.branch || 'main',
      status: raw.status || 'Imported',
      total_files: raw.total_files || files.length,
      total_loc: raw.total_loc || files.reduce((sum, f) => sum + f.loc, 0),
      structure: raw.structure || {},
      created_at: raw.created_at || 'Just now',
      files,
    }

    const initialSelected = files
      .filter((f) => f.selected !== false)
      .map((f) => f.path)

    CLEAR_DOWNSTREAM_KEYS()
    setImportedProject(normalized)
    setSelectedPaths(initialSelected)
    localStorage.setItem(
      'ganger_repo_data',
      JSON.stringify({
        ...normalized,
        files: files.filter((f) => initialSelected.includes(f.path)),
      })
    )
  }

  // UC-09: Submit GitHub Repository Link
  const handleFetchRepo = async () => {
    setLoading(true)
    setError('')
    try {
      const data = await fetchGitHubRepo(repoUrl)
      hydrateImportedProject(data)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  // UC-08: Upload Android Project (.zip archive)
  const handleZipFile = async (file) => {
    if (!file) return
    setLoading(true)
    setError('')
    try {
      const data = await uploadAndroidZip(file, customProjectName)
      hydrateImportedProject(data)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  // UC-08: Upload Local Folder via webkitdirectory
  const handleFolderSelect = async (e) => {
    const fileList = Array.from(e.target.files || [])
    if (fileList.length === 0) return

    setLoading(true)
    setError('')
    try {
      const firstRel = fileList[0].webkitRelativePath || fileList[0].name
      const rootFolderName = customProjectName.trim() || firstRel.split('/')[0] || 'LocalAndroidApp'

      const validEntries = fileList.filter((f) => {
        const rel = (f.webkitRelativePath || f.name).toLowerCase()
        const segments = rel.split('/')
        if (segments.slice(0, -1).some((s) => SKIP_FOLDER_SEGMENTS.includes(s))) return false
        return ALLOWED_LOCAL_EXTS.some((ext) => rel.endsWith(ext))
      })

      const parsedFiles = await Promise.all(
        validEntries.map(
          (f) =>
            new Promise((resolve) => {
              const reader = new FileReader()
              reader.onload = () =>
                resolve({
                  path: f.webkitRelativePath || f.name,
                  filename: f.webkitRelativePath || f.name,
                  content: typeof reader.result === 'string' ? reader.result : '',
                })
              reader.onerror = () => resolve(null)
              reader.readAsText(f)
            })
        )
      )

      const cleanFiles = parsedFiles.filter(Boolean)
      const data = await uploadAndroidFolder(rootFolderName, cleanFiles)
      hydrateImportedProject(data)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
      e.target.value = ''
    }
  }

  const handleDrop = (e) => {
    e.preventDefault()
    setDragActive(false)
    const dropped = e.dataTransfer?.files?.[0]
    if (dropped) {
      handleZipFile(dropped)
    }
  }

  // UC-10: File selection handlers
  const toggleFile = (path) => {
    setSelectedPaths((prev) =>
      prev.includes(path) ? prev.filter((p) => p !== path) : [...prev, path]
    )
  }

  const filteredFiles = (importedProject?.files || []).filter((f) => {
    const matchesSearch = f.filename.toLowerCase().includes(fileSearch.toLowerCase())
    const matchesCategory = categoryFilter === 'ALL' || f.category === categoryFilter
    return matchesSearch && matchesCategory
  })

  const handleSelectVisible = () => {
    const visiblePaths = filteredFiles.map((f) => f.path)
    setSelectedPaths((prev) => Array.from(new Set([...prev, ...visiblePaths])))
  }

  const handleDeselectVisible = () => {
    const visibleSet = new Set(filteredFiles.map((f) => f.path))
    setSelectedPaths((prev) => prev.filter((p) => !visibleSet.has(p)))
  }

  // UC-12: Delete Imported Project
  const handleDeleteCurrentProject = async () => {
    if (!importedProject?.id) return
    const ok = window.confirm(
      `Delete imported project "${importedProject.repo}"? This removes all stored source files.`
    )
    if (!ok) return

    try {
      await deleteImportedProject(importedProject.id)
      setImportedProject(null)
      setSelectedPaths([])
      localStorage.removeItem('ganger_repo_data')
      CLEAR_DOWNSTREAM_KEYS()
    } catch (err) {
      setError(err.message)
    }
  }

  // Proceed to Module 3 (Analysis) with only selected files
  const handleProceedToAnalysis = async () => {
    if (!importedProject || selectedPaths.length === 0) return

    const chosenFiles = importedProject.files.filter((f) => selectedPaths.includes(f.path))
    const chosenLoc = chosenFiles.reduce((acc, f) => acc + (f.loc || 0), 0)

    if (importedProject.id) {
      try {
        await saveProjectFileSelection(importedProject.id, selectedPaths)
      } catch {
        // Non-blocking sync
      }
    }

    const payload = {
      ...importedProject,
      total_files: chosenFiles.length,
      total_loc: chosenLoc,
      files: chosenFiles,
    }

    localStorage.setItem('ganger_repo_data', JSON.stringify(payload))
    nav('/analysis', {
      state: {
        projectId: importedProject.id,
        repoName: importedProject.repo,
        files: chosenFiles,
        totalFiles: chosenFiles.length,
        totalLoc: chosenLoc,
        structure: importedProject.structure,
      },
    })
  }

  const structure = importedProject?.structure || {}

  return (
    <>
      <Topbar
        title="New Migration · Project Import"
        actions={
          <div style={{ display: 'flex', gap: 8 }}>
            <button className="btn-sm btn-sm-secondary" onClick={() => nav('/projects')}>
              Saved Projects
            </button>
            <button className="btn-sm btn-sm-secondary" onClick={() => nav('/')}>
              Cancel
            </button>
          </div>
        }
      />
      <Stepper steps={['Import', 'Analyze', 'Translate', 'Verify']} current={0} />

      <div className="page-wrap">
        {/* Source Selector: UC-09 GitHub Link vs UC-08 Upload Project */}
        <div className="section-block">
          <Panel
            title="Import Android Source Project"
            actions={
              <div className="tab-group">
                <div
                  className={`tab-item ${importMode === 'github' ? 'active' : ''}`}
                  onClick={() => {
                    setImportMode('github')
                    setError('')
                  }}
                >
                  <I.CodeIcon style={{ width: 13, height: 13 }} />
                  GitHub Repository
                </div>
                <div
                  className={`tab-item ${importMode === 'upload' ? 'active' : ''}`}
                  onClick={() => {
                    setImportMode('upload')
                    setError('')
                  }}
                >
                  <I.UploadIcon style={{ width: 13, height: 13 }} />
                  Upload Project (.ZIP / Folder)
                </div>
              </div>
            }
          >
            {importMode === 'github' ? (
              <div>
                <div style={{ fontSize: 12, color: '#737373', marginBottom: 8 }}>
                  Enter a public GitHub Android repository URL to clone and analyze its source tree.
                </div>
                <div className="url-field">
                  <input
                    type="text"
                    className="url-input"
                    value={repoUrl}
                    onChange={(e) => setRepoUrl(e.target.value)}
                    placeholder="https://github.com/username/repository"
                  />
                  <button
                    className="btn-sm btn-sm-primary"
                    onClick={handleFetchRepo}
                    disabled={loading || !repoUrl.trim()}
                  >
                    <I.SearchIcon />
                    {loading ? 'Importing Repo...' : 'Fetch & Analyze'}
                  </button>
                </div>
              </div>
            ) : (
              <div>
                <div style={{ display: 'flex', gap: 12, marginBottom: 12, alignItems: 'center' }}>
                  <input
                    type="text"
                    className="form-input"
                    style={{ maxWidth: 320 }}
                    placeholder="Optional project display name..."
                    value={customProjectName}
                    onChange={(e) => setCustomProjectName(e.target.value)}
                  />
                  <button
                    type="button"
                    className="btn-sm btn-sm-secondary"
                    disabled={loading}
                    onClick={() => folderInputRef.current?.click()}
                  >
                    <I.FolderIcon />
                    Select Local Folder
                  </button>
                  <input
                    ref={folderInputRef}
                    type="file"
                    webkitdirectory=""
                    directory=""
                    multiple
                    style={{ display: 'none' }}
                    onChange={handleFolderSelect}
                  />
                  <input
                    ref={zipInputRef}
                    type="file"
                    accept=".zip"
                    style={{ display: 'none' }}
                    onChange={(e) => handleZipFile(e.target.files?.[0])}
                  />
                </div>

                <div
                  className="upload-box"
                  style={{
                    margin: 0,
                    borderColor: dragActive ? '#7C3AED' : '#E5E5E5',
                    background: dragActive ? '#FAF5FF' : 'white',
                  }}
                  onDragOver={(e) => {
                    e.preventDefault()
                    setDragActive(true)
                  }}
                  onDragLeave={() => setDragActive(false)}
                  onDrop={handleDrop}
                  onClick={() => zipInputRef.current?.click()}
                >
                  <I.UploadFileIcon />
                  <div className="txt">
                    {loading
                      ? 'Extracting & analyzing Android project...'
                      : 'Click to upload Android Project (.ZIP) or drag & drop here'}
                  </div>
                  <div className="hnt">
                    Automatically parses .kt, .java, .xml layouts, AndroidManifest.xml, and Gradle configs
                  </div>
                </div>
              </div>
            )}

            {error && (
              <div
                style={{
                  background: '#FEF2F2',
                  border: '1px solid #FECACA',
                  color: '#DC2626',
                  fontSize: 12,
                  padding: '8px 12px',
                  borderRadius: 6,
                  marginTop: 12,
                }}
              >
                {error}
              </div>
            )}
          </Panel>
        </div>

        {/* UC-13 Structure Analysis Banner + UC-10 File Browser + UC-11 Project Details */}
        {importedProject && (
          <>
            <div className="alert-strip" style={{ justifyContent: 'space-between' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                <I.CheckIcon />
                <span>
                  Project <strong>{importedProject.repo}</strong> imported & analyzed — detected{' '}
                  <strong>{structure.architecture || 'Android Project'}</strong> (
                  {structure.build_system || 'Gradle'}), {structure.ui_layout_count || 0} UI layouts,{' '}
                  {structure.logic_file_count || 0} logic files.
                </span>
              </div>
              <button
                type="button"
                className="btn-sm"
                style={{ background: '#FEE2E2', color: '#991B1B', borderColor: '#FECACA' }}
                onClick={handleDeleteCurrentProject}
              >
                Delete Project
              </button>
            </div>

            <div className="split-2">
              {/* UC-10: Browse and Select Files */}
              <Panel
                title={`Browse & Select Source Files (${selectedPaths.length} / ${importedProject.files.length} selected)`}
                actions={
                  <div style={{ display: 'flex', gap: 6 }}>
                    <button type="button" className="btn-sm btn-sm-secondary" onClick={handleSelectVisible}>
                      Select All
                    </button>
                    <button type="button" className="btn-sm btn-sm-secondary" onClick={handleDeselectVisible}>
                      Clear
                    </button>
                  </div>
                }
                noPad
              >
                <div
                  style={{
                    display: 'flex',
                    gap: 8,
                    padding: '10px 12px',
                    borderBottom: '1px solid #EDEDED',
                    background: '#FAFAFA',
                  }}
                >
                  <input
                    type="text"
                    className="form-input"
                    style={{ padding: '6px 10px', fontSize: 12 }}
                    placeholder="Filter file path..."
                    value={fileSearch}
                    onChange={(e) => setFileSearch(e.target.value)}
                  />
                  <select
                    className="filter-select"
                    value={categoryFilter}
                    onChange={(e) => setCategoryFilter(e.target.value)}
                  >
                    <option value="ALL">All Types ({importedProject.files.length})</option>
                    <option value="LOGIC">Logic (.kt / .java)</option>
                    <option value="UI">UI Layouts (.xml)</option>
                    <option value="RESOURCE">XML Resources</option>
                    <option value="CONFIG">Build / Manifest</option>
                  </select>
                </div>

                <div className="file-tree-wrap">
                  {filteredFiles.length === 0 ? (
                    <div style={{ padding: 20, textAlign: 'center', fontSize: 12, color: '#737373' }}>
                      No files match the current filter.
                    </div>
                  ) : (
                    filteredFiles.map((file) => {
                      const checked = selectedPaths.includes(file.path)
                      return (
                        <div className="tree-item" key={file.path}>
                          <input
                            type="checkbox"
                            checked={checked}
                            onChange={() => toggleFile(file.path)}
                          />
                          <I.FileIcon />
                          <span
                            style={{
                              flex: 1,
                              overflow: 'hidden',
                              textOverflow: 'ellipsis',
                              whiteSpace: 'nowrap',
                              color: checked ? '#0A0A0A' : '#A3A3A3',
                            }}
                            title={file.filename}
                            onClick={() => setPreviewFile(file)}
                          >
                            {file.filename}
                          </span>
                          <span style={{ fontSize: 10.5, color: '#737373' }}>{file.loc} LOC</span>
                          <span className={`tree-tag tag-${file.type}`}>{file.type}</span>
                          <button
                            type="button"
                            className="btn-sm btn-sm-secondary"
                            style={{ padding: '2px 7px', fontSize: 11 }}
                            onClick={() => setPreviewFile(file)}
                          >
                            View
                          </button>
                        </div>
                      )
                    })
                  )}
                </div>
              </Panel>

              {/* UC-11: View Imported Project Details & UC-13 Structure Summary */}
              <div>
                <Panel
                  title="Imported Project Details"
                  actions={<StatusPill type="success">{importedProject.status}</StatusPill>}
                  noPad
                >
                  <div className="meta-list">
                    <div className="meta-item">
                      <span className="mi-lbl">Project Name</span>
                      <span className="mi-val">{importedProject.repo}</span>
                    </div>
                    <div className="meta-item">
                      <span className="mi-lbl">Import Source</span>
                      <span className="mi-val" style={{ textTransform: 'uppercase' }}>
                        {importedProject.source_type} ({importedProject.branch})
                      </span>
                    </div>
                    <div className="meta-item">
                      <span className="mi-lbl">Package ID</span>
                      <span className="mi-val" style={{ fontFamily: 'JetBrains Mono', fontSize: 11.5 }}>
                        {structure.package_name || 'com.example.app'}
                      </span>
                    </div>
                    <div className="meta-item">
                      <span className="mi-lbl">Detected Architecture</span>
                      <span className="mi-val" style={{ color: '#7C3AED' }}>
                        {structure.architecture || 'Standard'}
                      </span>
                    </div>
                    <div className="meta-item">
                      <span className="mi-lbl">Build System</span>
                      <span className="mi-val">{structure.build_system || 'Gradle'}</span>
                    </div>
                    <div className="meta-item">
                      <span className="mi-lbl">Selected / Total Files</span>
                      <span className="mi-val">
                        {selectedPaths.length} / {importedProject.total_files} files
                      </span>
                    </div>
                    <div className="meta-item">
                      <span className="mi-lbl">Total Lines of Code</span>
                      <span className="mi-val">{importedProject.total_loc.toLocaleString()} lines</span>
                    </div>
                  </div>
                </Panel>

                <div style={{ marginTop: 16 }}>
                  <Panel title="Structure Breakdown (UC-13)" noPad>
                    <div className="meta-list">
                      <div className="meta-item">
                        <span className="mi-lbl">UI Layouts (XML)</span>
                        <span className="mi-val">{structure.ui_layout_count ?? 0}</span>
                      </div>
                      <div className="meta-item">
                        <span className="mi-lbl">Business Logic (Kotlin / Java)</span>
                        <span className="mi-val">{structure.logic_file_count ?? 0}</span>
                      </div>
                      <div className="meta-item">
                        <span className="mi-lbl">XML Resources & Values</span>
                        <span className="mi-val">{structure.xml_resource_count ?? 0}</span>
                      </div>
                      <div className="meta-item">
                        <span className="mi-lbl">Build & Manifest Configs</span>
                        <span className="mi-val">{structure.build_file_count ?? 0}</span>
                      </div>
                      <div className="meta-item">
                        <span className="mi-lbl">Directories Scanned</span>
                        <span className="mi-val">{structure.directory_count ?? 0}</span>
                      </div>
                    </div>
                  </Panel>
                </div>
              </div>
            </div>
          </>
        )}

        <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: 20 }}>
          <button className="btn-sm btn-sm-secondary" onClick={() => nav('/')}>
            ← Back
          </button>
          <button
            className="btn-sm btn-sm-primary"
            onClick={handleProceedToAnalysis}
            disabled={!importedProject || selectedPaths.length === 0}
          >
            Continue to analysis ({selectedPaths.length} files) →
          </button>
        </div>
      </div>

      {/* UC-10: Source File Code Inspection Modal */}
      {previewFile && (
        <div
          style={{
            position: 'fixed',
            inset: 0,
            background: 'rgba(10, 10, 10, 0.5)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            zIndex: 1000,
            padding: 20,
          }}
          onClick={() => setPreviewFile(null)}
        >
          <div
            style={{
              background: '#fff',
              borderRadius: 10,
              width: '100%',
              maxWidth: 760,
              overflow: 'hidden',
              border: '1px solid #E5E5E5',
            }}
            onClick={(e) => e.stopPropagation()}
          >
            <div className="panel-head">
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <span className={`tree-tag tag-${previewFile.type}`}>{previewFile.type}</span>
                <h3 style={{ fontFamily: 'JetBrains Mono', fontSize: 12.5 }}>{previewFile.filename}</h3>
              </div>
              <button className="btn-sm btn-sm-secondary" onClick={() => setPreviewFile(null)}>
                Close
              </button>
            </div>
            <div className="code-view" style={{ maxHeight: 440 }}>
              <pre>{previewFile.content || '// Empty file'}</pre>
            </div>
          </div>
        </div>
      )}
    </>
  )
}