import Topbar from '../components/Topbar'
import Panel from '../components/Panel'
import StatusPill from '../components/StatusPill'

const users = [
  ['DA', 'Daniel Azizi', 'daniel@team.com', 'Developer', 'Team Beta', '#7C3AED'],
  ['RT', 'Raj Tan', 'raj@team.com', 'Verifier', 'Team Beta', '#3B82F6'],
  ['SK', 'Sara Kim', 'sara@team.com', 'Developer', 'Team Beta', '#10B981']
]

export default function AdminUsers() {
  return (
    <>
      <Topbar
        title="Users"
        actions={<button className="btn-sm btn-sm-primary">+ Add user</button>}
      />
      <div className="page-wrap">
        <Panel noPad>
          <table className="data-table">
            <thead>
              <tr><th>User</th><th>Role</th><th>Team</th><th>Status</th><th>Actions</th></tr>
            </thead>
            <tbody>
              {users.map(([initials, name, email, role, team, color]) => (
                <tr key={email}>
                  <td>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                      <div className="user-avatar" style={{ background: color, width: 28, height: 28 }}>{initials}</div>
                      <div>
                        <div className="cell-strong">{name}</div>
                        <div style={{ fontSize: 11.5, color: '#737373' }}>{email}</div>
                      </div>
                    </div>
                  </td>
                  <td>{role}</td>
                  <td>{team}</td>
                  <td><StatusPill type="success">Active</StatusPill></td>
                  <td><button className="btn-sm btn-sm-secondary">Manage</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </Panel>
      </div>
    </>
  )
}