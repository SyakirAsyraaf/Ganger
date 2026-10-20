import Topbar from '../components/Topbar'
import Panel from '../components/Panel'
import StatusPill from '../components/StatusPill'
import * as I from '../components/Icons'

export default function Team() {
  return (
    <>
      <Topbar title="Team Progress" />

      <div className="page-wrap">
        <div className="stats-strip" style={{ border: 'none', marginBottom: 24 }}>
          <div className="stat-item"><div className="stat-num">84%</div><div className="stat-lbl">Sprint velocity</div></div>
          <div className="stat-item"><div className="stat-num">12/16</div><div className="stat-lbl">Tasks completed</div></div>
          <div className="stat-item"><div className="stat-num">3 days</div><div className="stat-lbl">Sprint remaining</div></div>
          <div className="stat-item"><div className="stat-num">12.4K</div><div className="stat-lbl">Total LOC</div></div>
        </div>

        <div className="split-2">
          <Panel title="Active sprint milestones" noPad>
            {[
              ['done', 'Source import & analysis', '42 Kotlin files mapped', 'DA', '#7C3AED', 'success', 'Done'],
              ['done', 'Frontend UI conversion', 'XML to SwiftUI complete', 'SK', '#10B981', 'success', 'Done'],
              ['prog', 'Business logic translation', 'ViewModels to Combine', 'DA', '#7C3AED', 'info', '75% in progress'],
              ['todo', 'Xcode build & review', 'Final verification pass', 'RT', '#3B82F6', 'neutral', 'Waiting']
            ].map((item, i) => (
              <div className="board-item" key={i}>
                <div className="board-item-left">
                  <div className={`board-icon ${item[0]}`}>
                    {item[0] === 'done' ? <I.CheckBoldIcon /> : item[0] === 'prog' ? <I.RefreshIcon /> : <svg fill="none" stroke="currentColor" viewBox="0 0 24 24"><circle cx="12" cy="12" r="8" strokeWidth="2"/></svg>}
                  </div>
                  <div className="board-txt">
                    <span className="board-ttl">{item[1]}</span>
                    <span className="board-dsc">{item[2]}</span>
                  </div>
                </div>
                <div className="board-right">
                  <div className="user-avatar" style={{ background: item[4], width: 24, height: 24, fontSize: 10 }}>{item[3]}</div>
                  <StatusPill type={item[5]}>{item[6]}</StatusPill>
                </div>
              </div>
            ))}
          </Panel>

          <Panel title="Contribution log">
            <div className="score-section" style={{ margin: -16 }}>
              {[
                ['Daniel Azizi · 8 files', 80, '#7C3AED'],
                ['Sara Kim · 6 files', 60, '#10B981'],
                ['Raj Tan · 2 files', 20, '#3B82F6']
              ].map(([name, pct, color]) => (
                <div className="score-item" key={name}>
                  <div className="score-item-head">
                    <span className="score-item-name">{name}</span>
                    <span className="score-item-val">{pct}%</span>
                  </div>
                  <div className="score-bar"><div className="score-bar-fill" style={{ width: `${pct}%`, background: color }}></div></div>
                </div>
              ))}
            </div>
          </Panel>
        </div>
      </div>
    </>
  )
}