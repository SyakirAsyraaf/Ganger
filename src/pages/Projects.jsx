// src/pages/Projects.jsx
import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import Topbar from '../components/Topbar'
import Panel from '../components/Panel'
import StatusPill from '../components/StatusPill'
import * as I from '../components/Icons'
import {
  fetchAllProjects,
  fetchProjectDetails,
  deleteImportedProject,
} from '../services/migrationService'

export default function Projects() {
  const nav = useNavigate()
  const [projects, setProjects] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [selectedProject, setSelectedProject] = useState(null)
  const [detailLoading, setDetailLoading] = useState(false)

  const loadProjects = async () => {
    setLoading(true)
    setError('')
    try {
      const list = await fetchAllProjects()
      setProjects(list)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadProjects()
  }, [])

  // UC-11: View Imported Project Details
  const handleInspectProject = async (projectId) => {
    setDetailLoading(true)
    try {
      const fullProject = await fetchProjectDetails(projectId)
      setSelectedProject(fullProject)
    } catch (err) {
      setError(err.message)
    } finally {
      setDetailLoading(false)
    }
  }

  // UC-12: Delete Imported Project
  const handleDelete = async (e, project) => {
    e.stopPropagation()
    const confirmed = window.confirm(
      `Delete imported project "${project.name}" and all its source files?`
    )
    if (!confirmed) return

    try {
      await deleteImportedProject(project.id)
      setProjects((prev) => prev.filter((p) => p.id !== project.id))
      if (selectedProject?.id === project.id) {
        setSelectedProject(null)
      }
    } catch (err) {
      setError(err.message)
    }
  }

  const handleOpenInAnalysis = async (project) => {
    try {
      const full = project.files ? project : await fetchProjectDetails(project.id)
      const chosenFiles = (full.files || []).filter((f) => f.selected !== false)
      localStorage.setItem('ganger_repo_data', JSON.stringify({ ...full, files: chosenFiles }))
      nav('/analysis', {
        state: {
          projectId: full.id,
          repoName: full.name,
          files: chosenFiles,
          totalFiles: chosenFiles.length,
          totalLoc: full.total_loc,
          structure: full.structure,
        },
      })
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <>
      <Topbar
        title="Imported Projects"
        actions={
          <button className="btn-sm btn-sm-primary" onClick={() => nav('/import')}>
            <I.PlusIcon />
            New project
          </button>
        }
      />

      <div className="page-wrap">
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

        {loading ? (
          <div style={{ padding: 32, textAlign: 'center', color: '#737373' }}>
            Loading imported projects...
          </div>
        ) : projects.length === 0 ? (
          <Panel title="No Imported Projects Yet">
            <div style={{ padding: '24px 12px', textAlign: 'center' }}>
              <div style={{ fontSize: 14, fontWeight: 600, marginBottom: 6 }}>
                Start your first Android-to-iOS migration
              </div>
              <div style={{ fontSize: 12.5, color: '#737373', marginBottom: 16 }}>
                Import a public GitHub repository or upload a local Android Studio .ZIP archive.
              </div>
              <button className="btn-sm btn-sm-primary" onClick={() => nav('/import')}>
                <I.PlusIcon />
                Import Android Project
              </button>
            </div>
          </Panel>
        ) : (
          <div className="project-grid">
            {projects.map((p) => (
              <div
                className="project-card"
                key={p.id}
                onClick={() => handleInspectProject(p.id)}
              >
                <div className="pc-head">
                  <div style={{ minWidth: 0, paddingRight: 8 }}>
                    <div className="pc-title">{p.name}</div>
                    <div
                      className="pc-git"
                      style={{
                        overflow: 'hidden',
                        textOverflow: 'ellipsis',
                        whiteSpace: 'nowrap',
                      }}
                    >
                      {p.source_ref}
                    </div>
                  </div>
                  <StatusPill type="success">{p.status}</StatusPill>
                </div>

                <div className="pc-tags">
                  {p.tags?.includes('kt') && <span className="tree-tag tag-kt">Kotlin/Java</span>}
                  {p.tags?.includes('xml') && <span className="tree-tag tag-xml">XML</span>}
                  <span className="tree-tag tag-swift">
                    {p.structure?.architecture || 'Android'}
                  </span>
                </div>

                <div className="pc-meta">
                  <span>
                    {p.total_files} files · {(p.total_loc || 0).toLocaleString()} LOC
                  </span>
                  <span>{p.created_at}</span>
                </div>

                <div
                  style={{
                    display: 'flex',
                    justifyContent: 'space-between',
                    gap: 8,
                    marginTop: 12,
                    paddingTop: 10,
                    borderTop: '1px solid #F5F5F5',
                  }}
                >
                  <button
                    type="button"
                    className="btn-sm btn-sm-secondary"
                    onClick={(e) => {
                      e.stopPropagation()
                      handleInspectProject(p.id)
                    }}
                  >
                    {detailLoading ? 'Loading...' : 'View Details'}
                  </button>
                  <div style={{ display: 'flex', gap: 6 }}>
                    <button
                      type="button"
                      className="btn-sm btn-sm-primary"
                      onClick={(e) => {
                        e.stopPropagation()
                        handleOpenInAnalysis(p)
                      }}
                    >
                      Analyze →
                    </button>
                    <button
                      type="button"
                      className="btn-sm"
                      style={{ background: '#FEE2E2', color: '#991B1B', borderColor: '#FECACA' }}
                      onClick={(e) => handleDelete(e, p)}
                    >
                      Delete
                    </button>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* UC-11 & UC-13: Imported Project Details Modal */}
      {selectedProject && (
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
          onClick={() => setSelectedProject(null)}
        >
          <div
            style={{
              background: '#fff',
              borderRadius: 12,
              width: '100%',
              maxWidth: 720,
              maxHeight: '85vh',
              overflowY: 'auto',
              padding: 24,
              border: '1px solid #E5E5E5',
            }}
            onClick={(e) => e.stopPropagation()}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
              <div>
                <h3 style={{ margin: 0, fontSize: 18, fontWeight: 700 }}>{selectedProject.name}</h3>
                <div style={{ fontSize: 12, color: '#737373', fontFamily: 'JetBrains Mono' }}>
                  {selectedProject.source_ref}
                </div>
              </div>
              <StatusPill type="success">{selectedProject.status}</StatusPill>
            </div>

            <div className="split-equal" style={{ marginBottom: 16 }}>
              <Panel title="Project Metadata" noPad>
                <div className="meta-list">
                  <div className="meta-item">
                    <span className="mi-lbl">Source Type</span>
                    <span className="mi-val" style={{ textTransform: 'uppercase' }}>
                      {selectedProject.source_type}
                    </span>
                  </div>
                  <div className="meta-item">
                    <span className="mi-lbl">Package Name</span>
                    <span className="mi-val">{selectedProject.structure?.package_name || '—'}</span>
                  </div>
                  <div className="meta-item">
                    <span className="mi-lbl">Architecture</span>
                    <span className="mi-val" style={{ color: '#7C3AED' }}>
                      {selectedProject.structure?.architecture || 'Standard'}
                    </span>
                  </div>
                  <div className="meta-item">
                    <span className="mi-lbl">Build System</span>
                    <span className="mi-val">{selectedProject.structure?.build_system || 'Gradle'}</span>
                  </div>
                </div>
              </Panel>

              <Panel title="Source Composition" noPad>
                <div className="meta-list">
                  <div className="meta-item">
                    <span className="mi-lbl">UI Layouts (XML)</span>
                    <span className="mi-val">{selectedProject.structure?.ui_layout_count ?? 0}</span>
                  </div>
                  <div className="meta-item">
                    <span className="mi-lbl">Logic Files (KT/Java)</span>
                    <span className="mi-val">{selectedProject.structure?.logic_file_count ?? 0}</span>
                  </div>
                  <div className="meta-item">
                    <span className="mi-lbl">Total Files</span>
                    <span className="mi-val">{selectedProject.total_files}</span>
                  </div>
                  <div className="meta-item">
                    <span className="mi-lbl">Total LOC</span>
                    <span className="mi-val">{(selectedProject.total_loc || 0).toLocaleString()}</span>
                  </div>
                </div>
              </Panel>
            </div>

            <Panel title={`Imported Files (${selectedProject.files?.length || 0})`} noPad>
              <div className="file-tree-wrap" style={{ maxHeight: 220 }}>
                {(selectedProject.files || []).map((f) => (
                  <div className="tree-item" key={f.path}>
                    <I.FileIcon />
                    <span style={{ flex: 1 }}>{f.filename}</span>
                    <span style={{ fontSize: 11, color: '#737373' }}>{f.loc} LOC</span>
                    <span className={`tree-tag tag-${f.type}`}>{f.type}</span>
                  </div>
                ))}
              </div>
            </Panel>

            <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: 18 }}>
              <button
                type="button"
                className="btn-sm"
                style={{ background: '#FEE2E2', color: '#991B1B', borderColor: '#FECACA' }}
                onClick={(e) => handleDelete(e, selectedProject)}
              >
                Delete Imported Project
              </button>
              <div style={{ display: 'flex', gap: 8 }}>
                <button
                  type="button"
                  className="btn-sm btn-sm-secondary"
                  onClick={() => setSelectedProject(null)}
                >
                  Close
                </button>
                <button
                  type="button"
                  className="btn-sm btn-sm-primary"
                  onClick={() => handleOpenInAnalysis(selectedProject)}
                >
                  Proceed to Analysis →
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </>
  )
}