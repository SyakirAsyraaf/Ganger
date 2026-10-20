import Topbar from '../components/Topbar'
import Stepper from '../components/Stepper'
import Panel from '../components/Panel'
import StatusPill from '../components/StatusPill'
import * as I from '../components/Icons'

export default function Generation() {
  const actions = (
    <>
      <button className="btn-sm btn-sm-secondary">Re-run migration</button>
      <button className="btn-sm btn-sm-primary">Download Xcode project</button>
    </>
  )

  return (
    <>
      <Topbar title="iOS Build & Verification" actions={actions} />
      <Stepper steps={['Import', 'Analyze', 'Translate', 'Verify']} current={3} />

      <div className="page-wrap">
        <div className="split-2">
          <div>
            <Panel title="Generated iOS project" actions={<StatusPill type="success">Build ready</StatusPill>}>
              <div className="meta-list" style={{ margin: -16 }}>
                <div className="meta-item"><span className="mi-lbl">Project name</span><span className="mi-val">FitnessTrackerPro.xcodeproj</span></div>
                <div className="meta-item"><span className="mi-lbl">Bundle ID</span><span className="mi-val" style={{ fontFamily: 'JetBrains Mono', fontSize: 11.5 }}>com.ganger.fitness-tracker</span></div>
                <div className="meta-item"><span className="mi-lbl">Deployment target</span><span className="mi-val">iOS 16.0</span></div>
                <div className="meta-item"><span className="mi-lbl">Swift version</span><span className="mi-val">Swift 5.9</span></div>
                <div className="meta-item"><span className="mi-lbl">UI framework</span><span className="mi-val" style={{ color: '#7C3AED' }}>SwiftUI</span></div>
                <div className="meta-item"><span className="mi-lbl">Total files</span><span className="mi-val">24 (4,180 LOC)</span></div>
              </div>
            </Panel>

            <div style={{ marginTop: 20 }}>
              <Panel title="Conversion warnings" headStyle={{ background: '#FFFBEB' }} actions={<StatusPill type="warn">3 warnings</StatusPill>} noPad>
                <div className="diag-row">
                  <I.WarnIcon className="svg-warn" />
                  <div className="diag-info">
                    <div className="diag-ttl">Implicitly unwrapped optional</div>
                    <div className="diag-dsc">Variable 'userProfile' may be nil at runtime.</div>
                    <div className="diag-map">DashboardViewModel.swift:42</div>
                  </div>
                </div>
                <div className="diag-row">
                  <I.WarnIcon className="svg-warn" />
                  <div className="diag-info">
                    <div className="diag-ttl">Deprecated: NavigationView</div>
                    <div className="diag-dsc">Consider using NavigationStack in iOS 16+.</div>
                    <div className="diag-map">DashboardView.swift:11</div>
                  </div>
                </div>
              </Panel>
            </div>
          </div>

          <div>
            <Panel title="Verification score" actions={<StatusPill type="success">Auto-complete</StatusPill>}>
              <div className="score-wrap">
                <div className="score-ring">
                  <div className="score-ring-inner">
                    <div className="n">92</div>
                    <div className="l">Score</div>
                  </div>
                </div>
              </div>
              <div style={{ margin: -16 }}>
                {[
                  ['Static code analysis', 'Passed', 'pass'],
                  ['Swift syntax validation', 'Passed', 'pass'],
                  ['Import resolution', 'Passed', 'pass'],
                  ['Optional safety', '1 warning', 'warn'],
                  ['API deprecation', '2 warnings', 'warn']
                ].map(([text, result, type]) => (
                  <div className="check-row" key={text}>
                    {type === 'pass' ? <I.CheckBoldIcon className="svg-pass" /> : <I.WarnIcon className="svg-warn" />}
                    <span className="ck-txt">{text}</span>
                    <span className={`ck-res svg-${type}`}>{result}</span>
                  </div>
                ))}
              </div>
            </Panel>

            <div style={{ marginTop: 20 }}>
              <Panel title="Peer verification" actions={<StatusPill type="warn">Pending</StatusPill>}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 10 }}>
                  <div className="user-avatar" style={{ background: '#3B82F6', width: 32, height: 32 }}>RT</div>
                  <div>
                    <div style={{ fontSize: 13, fontWeight: 600 }}>Raj Tan</div>
                    <div style={{ fontSize: 11.5, color: '#737373' }}>Assigned verifier</div>
                  </div>
                </div>
                <div style={{ fontSize: 12, color: '#737373', lineHeight: 1.5 }}>
                  Raj will download the Xcode project, test in iOS Simulator, and submit results with screenshot proof.
                </div>
                <div className="upload-box" style={{ marginTop: 16, marginLeft: 0, marginRight: 0 }}>
                  <I.UploadFileIcon />
                  <div className="txt">Upload verification proof</div>
                  <div className="hnt">Drag & drop PNG, JPG, or PDF</div>
                </div>
              </Panel>
            </div>
          </div>
        </div>
      </div>
    </>
  )
}