import { useNavigate } from 'react-router-dom'
import Topbar from '../components/Topbar'
import StatusPill from '../components/StatusPill'
import * as I from '../components/Icons'

const projects = [
  { name: 'Fitness Tracker Pro', git: 'github.com/user/fit-tracker', tags: ['kt', 'swift'], status: 'info', statusLabel: 'In progress', meta: '24 files · 4,180 LOC', date: '2 hours ago' },
  { name: 'WeatherNow App', git: 'github.com/user/weathernow', tags: ['kt', 'swift', 'xml'], status: 'success', statusLabel: 'Verified', meta: '18 files · 2,920 LOC', date: 'Jan 12, 2025' },
  { name: 'QuickNotes', git: 'manual_upload.zip', tags: ['kt'], status: 'warn', statusLabel: 'Review', meta: '12 files · 1,840 LOC', date: 'Jan 10, 2025' }
]

export default function Projects() {
  const nav = useNavigate()

  return (
    <>
      <Topbar
        title="Projects"
        actions={<button className="btn-sm btn-sm-primary" onClick={() => nav('/import')}><I.PlusIcon />New project</button>}
      />

      <div className="page-wrap">
        <div className="project-grid">
          {projects.map(p => (
            <div className="project-card" key={p.name} onClick={() => nav('/generation')}>
              <div className="pc-head">
                <div>
                  <div className="pc-title">{p.name}</div>
                  <div className="pc-git">{p.git}</div>
                </div>
                <StatusPill type={p.status}>{p.statusLabel}</StatusPill>
              </div>
              <div className="pc-tags">
                {p.tags.includes('kt') && <span className="tree-tag tag-kt">Kotlin</span>}
                {p.tags.includes('swift') && <span className="tree-tag tag-swift">Swift</span>}
                {p.tags.includes('xml') && <span className="tree-tag tag-xml">XML</span>}
              </div>
              <div className="pc-meta">
                <span>{p.meta}</span>
                <span>{p.date}</span>
              </div>
            </div>
          ))}
        </div>
      </div>
    </>
  )
}