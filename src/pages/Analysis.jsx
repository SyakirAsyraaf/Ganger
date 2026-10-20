// src/pages/Analysis.jsx
import { useState } from 'react'
import { useNavigate, useLocation } from 'react-router-dom'
import Topbar from '../components/Topbar'
import Stepper from '../components/Stepper'
import Panel from '../components/Panel'
import StatusPill from '../components/StatusPill'
import * as I from '../components/Icons'

const scopes = [
  { id: 'all', title: 'Full stack', desc: 'Run complete translation across UI layouts and Kotlin logic.' },
  { id: 'frontend', title: 'Frontend UI', desc: 'Convert XML layouts directly to SwiftUI components.' },
  { id: 'logic', title: 'Business logic', desc: 'Translate Kotlin ViewModels and controllers to Swift.' }
]

export default function Analysis() {
  const nav = useNavigate()
  const location = useLocation()
  const [selectedScope, setSelectedScope] = useState('all')

  const files = location.state?.files || []
  const repoName = location.state?.repoName || 'DiceRoller'

  const handleStartTranslation = () => {
    nav('/preview', {
      state: {
        repoName: repoName,
        files: files,
        scope: selectedScope
      }
    })
  }

  return (
    <>
      <Topbar title={`Analysis: ${repoName}`} />
      <Stepper steps={['Import', 'Analyze', 'Translate', 'Verify']} current={1} />

      <div className="page-wrap">
        <div className="alert-strip">
          <I.CheckIcon />
          Analyzed {files.length || 2} extracted files. Ready for scope selection and translation.
        </div>

        <div className="split-2">
          <Panel title="Select Translation Scope">
            <div className="scope-grid">
              {scopes.map(s => (
                <div key={s.id} className={`scope-box ${selectedScope === s.id ? 'selected' : ''}`} onClick={() => setSelectedScope(s.id)}>
                  <div className="scope-box-top">
                    <div className="scope-box-title">{s.title}</div>
                    <input type="radio" className="scope-box-radio" checked={selectedScope === s.id} readOnly />
                  </div>
                  <div className="scope-box-desc">{s.desc}</div>
                </div>
              ))}
            </div>
          </Panel>

          <Panel title="Extracted Components">
            <div className="meta-list">
              {files.map((f, i) => (
                <div className="meta-item" key={i}>
                  <span className="mi-lbl">{f.filename}</span>
                  <span className={`tree-tag tag-${f.type}`}>{f.type}</span>
                </div>
              ))}
            </div>
          </Panel>
        </div>

        <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: 20 }}>
          <button className="btn-sm btn-sm-secondary" onClick={() => nav('/import')}>← Back</button>
          <button className="btn-sm btn-sm-primary" onClick={handleStartTranslation}>
            Start translation →
          </button>
        </div>
      </div>
    </>
  )
}