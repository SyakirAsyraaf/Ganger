import Topbar from '../components/Topbar'
import StatusPill from '../components/StatusPill'

const groups = [
  { name: 'Team Alpha', meta: '5 members · 8 projects', lead: 'John Miller', date: 'Jan 2' },
  { name: 'Team Beta', meta: '4 members · 3 projects', lead: 'Daniel Azizi', date: 'Jan 5' },
  { name: 'Team Gamma', meta: '6 members · 12 projects', lead: 'Li Chen', date: 'Dec 20' }
]

export default function AdminGroups() {
  return (
    <>
      <Topbar
        title="Groups"
        actions={<button className="btn-sm btn-sm-primary">+ Create group</button>}
      />
      <div className="page-wrap">
        <div className="project-grid">
          {groups.map(g => (
            <div className="project-card" key={g.name}>
              <div className="pc-head">
                <div>
                  <div className="pc-title">{g.name}</div>
                  <div className="pc-git">{g.meta}</div>
                </div>
                <StatusPill type="success">Active</StatusPill>
              </div>
              <div className="pc-meta">
                <span>Lead: {g.lead}</span>
                <span>Created {g.date}</span>
              </div>
            </div>
          ))}
        </div>
      </div>
    </>
  )
}