import Topbar from '../components/Topbar'
import Panel from '../components/Panel'
import StatusPill from '../components/StatusPill'

export default function Chat() {
  return (
    <>
      <Topbar
        title="Team Beta — Group Chat"
        actions={<StatusPill type="success">3 online</StatusPill>}
      />

      <div className="page-wrap">
        <div className="split-2">
          <Panel>
            <div className="chat-wrap">
              <div className="chat-msgs">
                <div className="msg-wrap in">
                  <div className="msg-av" style={{ background: '#3B82F6' }}>RT</div>
                  <div className="msg-box">
                    <span className="msg-nm">Raj Tan</span>
                    <div className="msg-bubble">Hey team, I've reviewed the Fitness Tracker Pro build. One optional unwrapping warning on line 42.</div>
                    <span className="msg-time">10:42 AM</span>
                  </div>
                </div>
                <div className="msg-wrap out">
                  <div className="msg-av" style={{ background: '#7C3AED' }}>DA</div>
                  <div className="msg-box">
                    <span className="msg-nm">Daniel Azizi</span>
                    <div className="msg-bubble">On it. I'll fix the optional binding and re-run verification.</div>
                    <span className="msg-time">10:45 AM</span>
                  </div>
                </div>
                <div className="msg-wrap in">
                  <div className="msg-av" style={{ background: '#10B981' }}>SK</div>
                  <div className="msg-box">
                    <span className="msg-nm">Sara Kim</span>
                    <div className="msg-bubble">Let me know when it's ready. I'll test it in Xcode Simulator on my Mac.</div>
                    <span className="msg-time">10:48 AM</span>
                  </div>
                </div>
              </div>
              <form className="chat-input" onSubmit={(e) => e.preventDefault()}>
                <input type="text" className="chat-field" placeholder="Message your team..." />
                <button type="submit" className="btn-sm btn-sm-primary">Send</button>
              </form>
            </div>
          </Panel>

          <div>
            <Panel title="Sprint progress">
              <div style={{ fontSize: 13, fontWeight: 600, marginBottom: 4 }}>Migration Beta</div>
              <div style={{ fontSize: 12, color: '#737373', marginBottom: 12 }}>Translating Android fragments to SwiftUI</div>
              <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 5 }}>
                <span style={{ fontSize: 12, color: '#737373' }}>Progress</span>
                <span style={{ fontSize: 12, fontWeight: 600 }}>75%</span>
              </div>
              <div className="pbar"><div className="pbar-fill" style={{ width: '75%' }}></div></div>
            </Panel>

            <div style={{ marginTop: 20 }}>
              <Panel title="Members" noPad>
                {[
                  ['DA', 'Daniel Azizi', 'You · Developer', '#7C3AED'],
                  ['RT', 'Raj Tan', 'Verifier', '#3B82F6'],
                  ['SK', 'Sara Kim', 'Developer', '#10B981']
                ].map(([initials, name, role, color]) => (
                  <div className="meta-item" key={initials} style={{ padding: '12px 16px' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                      <div className="user-avatar" style={{ background: color, width: 28, height: 28 }}>{initials}</div>
                      <div>
                        <div style={{ fontSize: 13, fontWeight: 600 }}>{name}</div>
                        <div style={{ fontSize: 11.5, color: '#737373' }}>{role}</div>
                      </div>
                    </div>
                    <StatusPill type="success" dot>{''}</StatusPill>
                  </div>
                ))}
              </Panel>
            </div>
          </div>
        </div>
      </div>
    </>
  )
}