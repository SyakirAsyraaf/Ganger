import Topbar from '../components/Topbar'
import Panel from '../components/Panel'
import StatusPill from '../components/StatusPill'

export default function AdminDashboard() {
  return (
    <>
      <Topbar title="Admin Dashboard" />

      <div className="page-wrap">
        <div className="admin-stats">
          <div className="admin-stat"><div className="lbl">Total migrations</div><div className="num">1,284</div><div className="chg">↑ 12.5% from last month</div></div>
          <div className="admin-stat"><div className="lbl">Success rate</div><div className="num">94.2%</div><div className="chg">↑ 2.1% from last month</div></div>
          <div className="admin-stat"><div className="lbl">Active users</div><div className="num">342</div><div className="chg">↑ 8 new this week</div></div>
          <div className="admin-stat"><div className="lbl">Pending verifications</div><div className="num">23</div><div className="chg" style={{ color: '#EF4444' }}>↓ 5 from yesterday</div></div>
        </div>

        <div className="content-grid">
          <Panel title="Recent migrations across platform" actions={<a className="section-link">View all</a>} noPad>
            <table className="data-table">
              <thead>
                <tr><th>Project</th><th>User</th><th>Status</th><th>Date</th></tr>
              </thead>
              <tbody>
                <tr><td className="cell-strong">E-Commerce App</td><td>John Miller</td><td><StatusPill type="success">Verified</StatusPill></td><td>Jan 15</td></tr>
                <tr><td className="cell-strong">Fitness Tracker</td><td>Sara Kim</td><td><StatusPill type="info">In progress</StatusPill></td><td>Jan 15</td></tr>
                <tr><td className="cell-strong">Social Media App</td><td>Raj Tan</td><td><StatusPill type="error">Failed</StatusPill></td><td>Jan 14</td></tr>
                <tr><td className="cell-strong">Weather App</td><td>Li Chen</td><td><StatusPill type="success">Verified</StatusPill></td><td>Jan 14</td></tr>
              </tbody>
            </table>
          </Panel>

          <Panel title="System activity" noPad>
            {[
              ['E-Commerce App migration completed', '2 hours ago'],
              ['Weather App verified by Raj Tan', '4 hours ago'],
              ['New user: Li Chen registered', '6 hours ago']
            ].map(([text, time]) => (
              <div className="meta-item" key={text} style={{ flexDirection: 'column', alignItems: 'flex-start', gap: 4, padding: '14px 16px' }}>
                <div style={{ fontSize: 13, color: '#0A0A0A', fontWeight: 500 }}>{text}</div>
                <div style={{ fontSize: 11, color: '#737373' }}>{time}</div>
              </div>
            ))}
          </Panel>
        </div>
      </div>
    </>
  )
}