import Topbar from '../components/Topbar'
import Panel from '../components/Panel'
import StatusPill from '../components/StatusPill'
import * as I from '../components/Icons'

export default function Reports() {
  return (
    <>
      <Topbar
        title="Reports & Analytics"
        actions={<button className="btn-sm btn-sm-primary"><I.DownloadIcon />Export report</button>}
      />

      <div className="page-wrap">
        <div className="stats-strip" style={{ marginBottom: 24 }}>
          <div className="stat-item"><div className="stat-num">14</div><div className="stat-lbl">Total projects</div></div>
          <div className="stat-item"><div className="stat-num">94.8%</div><div className="stat-lbl">Avg quality</div></div>
          <div className="stat-item"><div className="stat-num">42.4K</div><div className="stat-lbl">Lines converted</div></div>
          <div className="stat-item"><div className="stat-num">92.8%</div><div className="stat-lbl">Success rate</div></div>
        </div>

        <div className="filter-row">
          <div className="filter-field"><label>Scope</label><select className="filter-select"><option>All scopes</option></select></div>
          <div className="filter-field"><label>Status</label><select className="filter-select"><option>All statuses</option></select></div>
          <div className="filter-field"><label>Date</label><select className="filter-select"><option>Last 30 days</option></select></div>
        </div>

        <div className="split-2">
          <div>
            <Panel title="Conversion volume">
              <div className="chart">
                {[35, 55, 40, 85, 70, 95].map((h, i) => (
                  <div className="chart-bar-wrap" key={i}>
                    <div className={`chart-bar ${i === 5 ? 'active' : ''}`} style={{ height: `${h}%` }}></div>
                    <span className="chart-lbl">W{i + 1}</span>
                  </div>
                ))}
              </div>
            </Panel>

            <div style={{ marginTop: 20 }}>
              <Panel title="Migration history" noPad>
                <table className="data-table">
                  <thead>
                    <tr><th>Project</th><th>Scope</th><th>Score</th><th>Status</th><th>Date</th></tr>
                  </thead>
                  <tbody>
                    <tr><td className="cell-strong">Fitness Tracker Pro</td><td>All</td><td>92</td><td><StatusPill type="success">Verified</StatusPill></td><td>Today</td></tr>
                    <tr><td className="cell-strong">WeatherNow</td><td>Full</td><td>98</td><td><StatusPill type="success">Verified</StatusPill></td><td>Jan 12</td></tr>
                    <tr><td className="cell-strong">QuickNotes</td><td>Frontend</td><td>92</td><td><StatusPill type="success">Verified</StatusPill></td><td>Jan 10</td></tr>
                    <tr><td className="cell-strong">Inventory API</td><td>Backend</td><td>74</td><td><StatusPill type="error">Failed</StatusPill></td><td>Jan 05</td></tr>
                  </tbody>
                </table>
              </Panel>
            </div>
          </div>

          <div>
            <Panel title="Quality scores" actions={<StatusPill type="success">Avg 94.8%</StatusPill>}>
              <div className="score-section" style={{ margin: -16 }}>
                {[['UI accuracy', 96], ['Logic translation', 94], ['API conformance', 90], ['Syntax safety', 99]].map(([name, pct]) => (
                  <div className="score-item" key={name}>
                    <div className="score-item-head">
                      <span className="score-item-name">{name}</span>
                      <span className="score-item-val">{pct}%</span>
                    </div>
                    <div className="score-bar"><div className="score-bar-fill" style={{ width: `${pct}%` }}></div></div>
                  </div>
                ))}
              </div>
            </Panel>

            <div style={{ marginTop: 20 }}>
              <Panel title="Export options" noPad>
                <div className="export-row">
                  <button className="export-btn"><I.FileIcon />PDF</button>
                  <button className="export-btn"><I.FolderIcon />CSV</button>
                  <button className="export-btn"><I.CodeIcon />JSON</button>
                </div>
              </Panel>
            </div>
          </div>
        </div>
      </div>
    </>
  )
}