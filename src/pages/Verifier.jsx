import Topbar from '../components/Topbar'
import Panel from '../components/Panel'
import StatusPill from '../components/StatusPill'
import * as I from '../components/Icons'

export default function Verifier() {
  return (
    <>
      <Topbar title="Code Verifier" />

      <div className="page-wrap">
        <div className="split-2">
          <Panel title="Verification checklist · Fitness Tracker Pro">
            <div style={{ margin: -16 }}>
              {[
                [true, 'Syntax conformance', 'All translated files parse without errors'],
                [true, 'Layout constraints', 'ConstraintLayout to SwiftUI structures wrap correctly'],
                [false, 'Platform-safe controllers', 'All platform-specific components safely wrapped']
              ].map(([checked, title, desc]) => (
                <div className="check-row" key={title}>
                  <input type="checkbox" defaultChecked={checked} style={{ accentColor: '#10B981' }} />
                  <div className="ck-txt">
                    <div style={{ fontWeight: 600, color: '#0A0A0A' }}>{title}</div>
                    <div style={{ fontSize: 11.5, color: '#737373' }}>{desc}</div>
                  </div>
                </div>
              ))}
              <div className="upload-box">
                <I.UploadFileIcon />
                <div className="txt">Upload Xcode Simulator screenshot</div>
                <div className="hnt">Drag & drop PNG, JPG, or PDF</div>
              </div>
              <div style={{ padding: 16, display: 'flex', justifyContent: 'flex-end', gap: 8, borderTop: '1px solid #EDEDED' }}>
                <button className="btn-sm btn-sm-secondary">Save draft</button>
                <button className="btn-sm" style={{ background: '#EF4444', color: 'white', borderColor: '#EF4444' }}>Flag as failed</button>
                <button className="btn-sm" style={{ background: '#10B981', color: 'white', borderColor: '#10B981' }}>Approve & verify</button>
              </div>
            </div>
          </Panel>

          <Panel title="Verification queue" actions={<StatusPill type="info">2 items</StatusPill>} noPad>
            <table className="data-table">
              <thead>
                <tr><th>Project</th><th>Status</th></tr>
              </thead>
              <tbody>
                <tr>
                  <td>
                    <div className="cell-strong">Fitness Tracker Pro</div>
                    <div style={{ fontSize: 11.5, color: '#737373' }}>All scopes · Daniel</div>
                  </td>
                  <td><StatusPill type="warn">Reviewing</StatusPill></td>
                </tr>
                <tr>
                  <td>
                    <div className="cell-strong">QuickNotes</div>
                    <div style={{ fontSize: 11.5, color: '#737373' }}>Frontend UI · Sara</div>
                  </td>
                  <td><StatusPill type="neutral">Queued</StatusPill></td>
                </tr>
              </tbody>
            </table>
          </Panel>
        </div>
      </div>
    </>
  )
}