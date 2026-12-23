// src/pages/AdminDashboard.jsx
import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import Topbar from '../components/Topbar'
import Panel from '../components/Panel'
import StatusPill from '../components/StatusPill'
import * as I from '../components/Icons'
import { fetchDashboardData, exportMigrationReport } from '../services/migrationService'

function pillType(status) {
  const s = (status || '').toLowerCase()
  if (s.includes('approv') || s === 'passed' || s === 'completed' || s === 'verified') return 'success'
  if (s.includes('reject') || s === 'failed') return 'error'
  if (s.includes('pending') || s.includes('warn') || s.includes('cond')) return 'warn'
  return 'info'
}

export default function AdminDashboard() {
  const nav = useNavigate()
  const { user } = useAuth()

  const [dashboard, setDashboard] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    setLoading(true)
    fetchDashboardData('admin')
      .then((data) => {
        if (active) setDashboard(data)
      })
      .catch((err) => {
        if (active) setError(err.message || 'Failed to load admin conversion dashboard.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [])

  const kpis = dashboard?.kpis || {}
  const adminStats = dashboard?.admin_stats || {}
  const summary = dashboard?.summary || {}
  const evalScores = summary.evaluation_scores || {}
  const layers = summary.layer_breakdown || {}
  const verBreak = summary.verification_breakdown || {}
  const history = dashboard?.history || []

  return (
    <>
      <Topbar
        title={`Admin Conversion Dashboard · ${user?.name || 'System Administrator'}`}
        actions={
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            <button
              className="btn-sm btn-sm-secondary"
              onClick={() => exportMigrationReport({ format: 'html' })}
            >
              {I.DownloadIcon && <I.DownloadIcon />}
              Export Executive Report (UC-42)
            </button>
            <button className="btn-sm btn-sm-secondary" onClick={() => nav('/admin/users')}>
              Manage Users
            </button>
            <button className="btn-sm btn-sm-primary" onClick={() => nav('/reports')}>
              All Migration Reports
            </button>
          </div>
        }
      />

      <div className="page-wrap">
        {error && (
          <div
            style={{
              background: '#FEF2F2',
              border: '1px solid #FECACA',
              color: '#DC2626',
              fontSize: 12.5,
              padding: '10px 14px',
              borderRadius: 8,
              marginBottom: 16,
            }}
          >
            {error}
          </div>
        )}

        {/* UC-39: Platform-Wide Admin KPI Cards */}
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(190px, 1fr))',
            gap: 14,
            marginBottom: 20,
          }}
        >
          <Panel>
            <div style={{ fontSize: 11, color: '#737373', fontWeight: 600 }}>ACTIVE PLATFORM USERS</div>
            <div style={{ fontSize: 26, fontWeight: 700, color: '#0A0A0A', marginTop: 4 }}>
              {loading ? '—' : `${adminStats.active_users ?? 0} / ${adminStats.total_users ?? 0}`}
            </div>
            <div style={{ fontSize: 11.5, color: '#737373', marginTop: 4 }}>
              {adminStats.verifiers_count ?? 0} assigned Verifiers
            </div>
          </Panel>

          <Panel>
            <div style={{ fontSize: 11, color: '#737373', fontWeight: 600 }}>TOTAL MIGRATIONS</div>
            <div style={{ fontSize: 26, fontWeight: 700, color: '#0A0A0A', marginTop: 4 }}>
              {loading ? '—' : kpis.completed_migrations ?? 0}
            </div>
            <div style={{ fontSize: 11.5, color: '#737373', marginTop: 4 }}>
              {kpis.imported_projects ?? 0} Android projects imported
            </div>
          </Panel>

          <Panel>
            <div style={{ fontSize: 11, color: '#6D28D9', fontWeight: 600 }}>
              SYSTEM EVALUATION SCORE (UC-44)
            </div>
            <div style={{ fontSize: 26, fontWeight: 700, color: '#4C1D95', marginTop: 4 }}>
              {loading ? '—' : `${kpis.average_evaluation_score ?? 0}%`}
            </div>
            <div style={{ fontSize: 11.5, color: '#6D28D9', marginTop: 4 }}>
              Cross-project translation quality
            </div>
          </Panel>

          <Panel>
            <div style={{ fontSize: 11, color: '#737373', fontWeight: 600 }}>PENDING VERIFIER REVIEWS</div>
            <div style={{ fontSize: 26, fontWeight: 700, color: '#D97706', marginTop: 4 }}>
              {loading ? '—' : adminStats.pending_reviews ?? 0}
            </div>
            <div style={{ fontSize: 11.5, color: '#737373', marginTop: 4 }}>
              {kpis.verification_runs ?? 0} automated checks run
            </div>
          </Panel>
        </div>

        {/* Middle Split: UC-45 Platform Migration Summary + UC-44 Quality & Evaluation Metrics */}
        <div className="split-2">
          <Panel
            title="Platform Migration Summary (UC-45)"
            actions={<StatusPill type="info">{kpis.total_files_converted ?? 0} files converted</StatusPill>}
            noPad
          >
            <div className="meta-list">
              <div className="meta-item">
                <span className="mi-lbl">Total Swift Lines of Code Generated</span>
                <span className="mi-val">{(kpis.total_swift_loc ?? 0).toLocaleString()} LOC</span>
              </div>
              <div className="meta-item">
                <span className="mi-lbl">UI Views Translated (XML → SwiftUI)</span>
                <span className="mi-val">{layers.ui_layouts ?? 0} views</span>
              </div>
              <div className="meta-item">
                <span className="mi-lbl">Business Logic Modules Translated</span>
                <span className="mi-val">{layers.business_logic ?? 0} files</span>
              </div>
              <div className="meta-item">
                <span className="mi-lbl">Backend &amp; Data Layer Services Translated</span>
                <span className="mi-val">{layers.backend_data ?? 0} files</span>
              </div>
              <div className="meta-item">
                <span className="mi-lbl">Verifier Sign-Offs (Approved / Rejected)</span>
                <span className="mi-val">
                  <span style={{ color: '#10B981' }}>{verBreak.approved ?? 0} Approved</span> ·{' '}
                  <span style={{ color: '#DC2626' }}>{verBreak.rejected_or_failed ?? 0} Failed/Rejected</span>
                </span>
              </div>
            </div>
          </Panel>

          <Panel
            title="Evaluation Score Benchmarks (UC-44)"
            actions={<StatusPill type="success">Avg {evalScores.overall_average ?? 0}%</StatusPill>}
            noPad
          >
            <div className="meta-list">
              <div className="meta-item">
                <span className="mi-lbl">Weighted Overall Evaluation Score</span>
                <span className="mi-val" style={{ color: '#6D28D9' }}>
                  {evalScores.overall_average ?? 0}%
                </span>
              </div>
              <div className="meta-item">
                <span className="mi-lbl">Swift Syntax Validation Average</span>
                <span className="mi-val">{evalScores.syntax_average ?? 0}%</span>
              </div>
              <div className="meta-item">
                <span className="mi-lbl">Static Analysis Compliance Average</span>
                <span className="mi-val">{evalScores.static_average ?? 0}%</span>
              </div>
              <div className="meta-item">
                <span className="mi-lbl">Android → iOS Component Mapping Coverage</span>
                <span className="mi-val">{evalScores.mapping_coverage_average ?? 0}%</span>
              </div>
              <div className="meta-item">
                <span className="mi-lbl">Cumulative Diagnostics Across Builds</span>
                <span className="mi-val">
                  {summary.total_errors ?? 0} errors · {summary.total_warnings ?? 0} warnings
                </span>
              </div>
            </div>
          </Panel>
        </div>

        {/* Bottom Table: UC-43 System-wide Migration History */}
        <div style={{ marginTop: 22 }}>
          <Panel
            title="System-Wide Migration History & Audit Trail (UC-43)"
            actions={
              <div style={{ display: 'flex', gap: 8 }}>
                <button className="btn-sm btn-sm-secondary" onClick={() => nav('/admin/groups')}>
                  Collaboration Groups
                </button>
                <button className="btn-sm btn-sm-primary" onClick={() => nav('/reports')}>
                  Open Report Explorer →
                </button>
              </div>
            }
            noPad
          >
            <table className="data-table">
              <thead>
                <tr>
                  <th>Event</th>
                  <th>Project</th>
                  <th>Scope</th>
                  <th>Eval Score</th>
                  <th>Status</th>
                  <th>Performed By</th>
                  <th>Timestamp</th>
                </tr>
              </thead>
              <tbody>
                {history.length === 0 ? (
                  <tr>
                    <td colSpan={7} style={{ textAlign: 'center', padding: 24, color: '#737373' }}>
                      {loading ? 'Loading audit trail...' : 'No migration events logged yet.'}
                    </td>
                  </tr>
                ) : (
                  history.map((ev) => (
                    <tr key={ev.event_id}>
                      <td className="cell-strong">{ev.event_type}</td>
                      <td style={{ fontFamily: 'JetBrains Mono', fontSize: 12 }}>{ev.project_name}</td>
                      <td style={{ textTransform: 'uppercase', fontSize: 11.5 }}>{ev.scope}</td>
                      <td>
                        {ev.evaluation_score !== null && ev.evaluation_score !== undefined
                          ? `${ev.evaluation_score}%`
                          : '—'}
                      </td>
                      <td>
                        <StatusPill type={pillType(ev.status)}>{ev.status}</StatusPill>
                      </td>
                      <td>{ev.actor}</td>
                      <td style={{ fontSize: 11.5, color: '#737373' }}>{ev.timestamp}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </Panel>
        </div>
      </div>
    </>
  )
}