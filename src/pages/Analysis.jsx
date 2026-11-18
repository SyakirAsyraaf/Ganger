// src/pages/Analysis.jsx
import { useState } from 'react'
import { useNavigate, useLocation } from 'react-router-dom'
import Topbar from '../components/Topbar'
import Stepper from '../components/Stepper'
import Panel from '../components/Panel'
import * as I from '../components/Icons'

const scopes = [
  { id: 'all', title: 'Full stack', desc: 'Run complete translation across UI layouts and Kotlin logic.' },
  { id: 'frontend', title: 'Frontend UI', desc: 'Convert XML layouts directly to SwiftUI components.' },
  { id: 'logic', title: 'Business logic', desc: 'Translate Kotlin ViewModels and controllers to Swift.' },
]

export default function Analysis() {
  const nav = useNavigate()
  const location = useLocation()
  const [selectedScope, setSelectedScope] = useState('all')

  let storedRepo = null
  try {
    const raw = localStorage.getItem('ganger_repo_data')
    if (raw) storedRepo = JSON.parse(raw)
  } catch {
    storedRepo = null
  }

  const files = location.state?.files?.length ? location.state.files : storedRepo?.files || []
  const repoName = location.state?.repoName || storedRepo?.repo || 'ImportedProject'
  const structure = location.state?.structure || storedRepo?.structure || {}

  const handleStartTranslation = () => {
    nav('/preview', {
      state: {
        repoName,
        files,
        scope: selectedScope,
      },
    })
  }

  return (
    <>
      <Topbar title={`Analysis: ${repoName}`} />
      <Stepper steps={['Import', 'Analyze', 'Translate', 'Verify']} current={1} />

      <div className="page-wrap">
        <div className="alert-strip">
          <I.CheckIcon />
          Analyzed {files.length} selected files ({structure.architecture || 'Android Project'} ·{' '}
          {structure.build_system || 'Gradle'}). Ready for scope selection and translation.
        </div>

        <div className="split-2">
          <Panel title="Select Translation Scope">
            <div className="scope-grid">
              {scopes.map((s) => (
                <div
                  key={s.id}
                  className={`scope-box ${selectedScope === s.id ? 'selected' : ''}`}
                  onClick={() => setSelectedScope(s.id)}
                >
                  <div className="scope-box-top">
                    <div className="scope-box-title">{s.title}</div>
                    <input type="radio" className="scope-box-radio" checked={selectedScope === s.id} readOnly />
                  </div>
                  <div className="scope-box-desc">{s.desc}</div>
                </div>
              ))}
            </div>
          </Panel>

          <Panel title={`Selected Components (${files.length})`} noPad>
            <div className="file-tree-wrap" style={{ maxHeight: 320 }}>
              {files.length === 0 ? (
                <div style={{ padding: 20, textAlign: 'center', fontSize: 12, color: '#737373' }}>
                  No project files loaded. Return to Import to select a repository or ZIP archive.
                </div>
              ) : (
                files.map((f, i) => (
                  <div className="meta-item" key={f.path || i}>
                    <span className="mi-lbl" style={{ fontFamily: 'JetBrains Mono', fontSize: 12 }}>
                      {f.filename}
                    </span>
                    <span className={`tree-tag tag-${f.type}`}>{f.type}</span>
                  </div>
                ))
              )}
            </div>
          </Panel>
        </div>

        <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: 20 }}>
          <button className="btn-sm btn-sm-secondary" onClick={() => nav('/import')}>
            ← Back
          </button>
          <button
            className="btn-sm btn-sm-primary"
            onClick={handleStartTranslation}
            disabled={files.length === 0}
          >
            Start translation →
          </button>
        </div>
      </div>
    </>
  )
}