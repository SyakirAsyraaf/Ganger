// src/components/CompareView.jsx
import { useState } from 'react'
import { markAndroid, markSwift, countStatus, parseLayout, parseStrings, compareElements, ELEMENT_KINDS } from '../services/compare'

const STYLE = {
    ok: { sign: '+', label: 'Converts', bg: '#DCFCE7', edge: '#16A34A' },
    review: { sign: '~', label: 'Check by hand', bg: '#FEF3C7', edge: '#D97706' },
    blocked: { sign: '×', label: 'Not converted', bg: '#FEE2E2', edge: '#DC2626' },
    none: { sign: '', label: '', bg: 'transparent', edge: 'transparent' },
}

function CodeColumn({ title, lines, problemsOnly }) {
    const rows = lines.map((l, i) => ({ ...l, n: i + 1 }))
        .filter((l) => !problemsOnly || l.status === 'review' || l.status === 'blocked')
    return (
        <div style={{ minWidth: 0, border: '1px solid #E5E5E5', borderRadius: 8, overflow: 'hidden' }}>
            <div style={{ padding: '8px 12px', fontSize: 12, fontWeight: 600, background: '#FAFAFA', borderBottom: '1px solid #E5E5E5' }}>{title}</div>
            <div style={{ maxHeight: 420, overflow: 'auto', fontFamily: 'JetBrains Mono, monospace', fontSize: 11.5, lineHeight: 1.7 }}>
                <div style={{ width: 'max-content', minWidth: '100%' }}>
                    {rows.length === 0 && <div style={{ padding: 12, color: '#737373' }}>No problem lines found.</div>}
                    {rows.map((l) => (
                        <div key={l.n} title={STYLE[l.status].label} style={{ display: 'flex', background: STYLE[l.status].bg, borderLeft: `3px solid ${STYLE[l.status].edge}` }}>
                            <span style={{ width: 34, flexShrink: 0, textAlign: 'right', color: '#A3A3A3', userSelect: 'none' }}>{l.n}</span>
                            <span style={{ width: 22, flexShrink: 0, textAlign: 'center', color: STYLE[l.status].edge, fontWeight: 700 }}>{STYLE[l.status].sign}</span>
                            <span style={{ whiteSpace: 'pre', paddingRight: 12 }}>{l.text}</span>
                        </div>
                    ))}
                </div>
            </div>
        </div>
    )
}

const attr = (el, name) => el.getAttribute(`android:${name}`) || el.getAttribute(`app:${name}`) || ''

function AndroidNode({ el, strings }) {
    const tag = el.tagName.split('.').pop()
    const kind = ELEMENT_KINDS.find(([, re]) => re.test(tag))?.[2]
    const text = (v) => (v.startsWith('@string/') ? strings[v.slice(8)] || v.slice(8) : v)
    const kids = [...el.children].map((c, i) => <AndroidNode key={i} el={c} strings={strings} />)
    const box = { padding: '8px 10px', borderRadius: 4, fontSize: 12 }

    if (kind === 'Text') return <div style={{ fontSize: 12 }}>{text(attr(el, 'text')) || 'Sample Text'}</div>
    if (kind === 'TextField') return <div style={{ ...box, borderRadius: 0, borderBottom: '2px solid #9CA3AF', color: '#6B7280' }}>{text(attr(el, 'hint') || attr(el, 'text')) || 'Enter text'}</div>
    if (kind === 'Button') return <div style={{ ...box, background: '#6200EE', color: '#fff', textAlign: 'center', textTransform: 'uppercase' }}>{text(attr(el, 'text')) || 'Button'}</div>
    if (kind === 'Toggle') return <div style={{ fontSize: 12 }}>{attr(el, 'checked') === 'true' ? '☑' : '☐'} {text(attr(el, 'text'))}</div>
    if (kind === 'Image') return <div style={{ ...box, background: '#E5E7EB', textAlign: 'center' }}>Image</div>
    if (kind === 'List') return <div>{[1, 2, 3].map((n) => <div key={n} style={{ ...box, borderBottom: '1px solid #E5E7EB' }}>List item {n}</div>)}</div>
    if (kind === 'Slider') return <input type="range" disabled />
    if (kind === 'ProgressView') return <div style={{ fontSize: 12 }}>◌ Loading</div>
    if (/Toolbar$/.test(tag)) return <div style={{ ...box, background: '#6200EE', color: '#fff', fontWeight: 600 }}>{text(attr(el, 'title')) || 'Toolbar'}</div>
    if (/^(View|Space)$/.test(tag)) return <div style={{ height: 8 }} />
    if (kids.length || /Layout$|ScrollView$|CardView$|^merge$/.test(tag)) {
        return <div style={{ display: 'flex', flexDirection: attr(el, 'orientation') === 'horizontal' ? 'row' : 'column', gap: 10, flexWrap: 'wrap' }}>{kids}</div>
    }
    return <div style={{ ...box, border: '2px dashed #DC2626', color: '#DC2626' }}>Custom view: {tag}</div>
}

function Screen({ title, children }) {
    return (
        <div style={{ width: 260 }}>
            <div style={{ fontSize: 12, fontWeight: 600, textAlign: 'center', marginBottom: 6 }}>{title}</div>
            <div style={{ background: '#0A0A0A', padding: 8, borderRadius: 26 }}>
                <div style={{ background: '#fff', borderRadius: 20, height: 420, overflow: 'auto', padding: '22px 12px 12px', color: '#0A0A0A' }}>{children}</div>
            </div>
        </div>
    )
}

export default function CompareView({ source = '', swift, sourceName, swiftName, allFiles = [], iosTree, iosScreen }) {
    const [problemsOnly, setProblemsOnly] = useState(false)
    const android = markAndroid(source, swift)
    const counts = countStatus(android)
    const total = counts.ok + counts.review + counts.blocked
    const root = parseLayout(source)
    const elements = root && iosTree ? compareElements(root, iosTree) : []

    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
            <div style={{ display: 'flex', gap: 14, flexWrap: 'wrap', alignItems: 'center', fontSize: 12.5 }}>
                {['ok', 'review', 'blocked'].map((s) => (
                    <span key={s} style={{ background: STYLE[s].bg, borderLeft: `3px solid ${STYLE[s].edge}`, padding: '3px 10px' }}>
                        {STYLE[s].sign} {STYLE[s].label}: <strong>{counts[s]}</strong> of {total} Android lines
                    </span>
                ))}
                <label style={{ marginLeft: 'auto' }}>
                    <input type="checkbox" checked={problemsOnly} onChange={(e) => setProblemsOnly(e.target.checked)} /> Show only problem lines
                </label>
            </div>

            {root && iosTree && (
                <div style={{ display: 'flex', gap: 24, flexWrap: 'wrap', justifyContent: 'center', alignItems: 'flex-start' }}>
                    <Screen title="Android (drawn from your XML)"><AndroidNode el={root} strings={parseStrings(allFiles)} /></Screen>
                    <Screen title="iOS (drawn from the SwiftUI result)">{iosScreen}</Screen>
                    <table className="data-table" style={{ width: 'auto', minWidth: 260 }}>
                        <thead><tr><th>Element</th><th>Android</th><th>iOS</th><th>Match</th></tr></thead>
                        <tbody>
                            {elements.map((r) => (
                                <tr key={r.label} style={{ background: r.android === r.ios ? STYLE.ok.bg : STYLE.blocked.bg }}>
                                    <td>{r.label}</td><td>{r.android}</td><td>{r.ios}</td><td>{r.android === r.ios ? 'Same' : 'Different'}</td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
            )}

            <div style={{ display: 'grid', gridTemplateColumns: swift ? 'repeat(auto-fit, minmax(340px, 1fr))' : '1fr', gap: 12 }}>
                <CodeColumn title={`Android: ${sourceName}`} lines={android} problemsOnly={problemsOnly} />
                {swift && <CodeColumn title={`iOS: ${swiftName}`} lines={markSwift(swift, source)} problemsOnly={problemsOnly} />}
            </div>

            <div style={{ fontSize: 11.5, color: '#737373' }}>
                Colours come from pattern checks, and the screens are browser drawings. Build in Xcode to confirm the app works.
            </div>
        </div>
    )
}