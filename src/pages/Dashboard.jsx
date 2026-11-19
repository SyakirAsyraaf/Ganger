// src/pages/Dashboard.jsx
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

export default function Dashboard() {
  const nav = useNavigate()
  const { user } = useAuth()

  const [dashboard, setDashboard] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const loadDashboard = async () => {
    setLoading(true)
    setError('')
    try {
      const data = await fetchDashboardData(user?.role || 'user')
      setDashboard(data)
    } catch (err) {
      setError(err.message || 'Unable to load conversion dashboard.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadDashboard()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user?.role])

  const kpis = dashboard?.kpis || {}
  const summary = dashboard?.summary || {}
  const evalScores = summary.evaluation_scores || {}
  const layers = summary.layer_breakdown || {}
  const history = dashboard?.history || []

  const totalLayerFiles = Math.max(
    1,
    (layers.ui_layouts || 0) +
      (layers.business_logic || 0) +
      (layers.backend_data || 0) +
      (layers.config_other || 0)
  )

  return (
    <>
      <Topbar
        title={`Conversion Dashboard · Welcome, ${user?.name || 'Developer'}`}
        actions={
          <div style={{ display: 'flex', gap: 8 }}>
            <button
              className="btn-sm btn-sm-secondary"
              onClick={() => exportMigrationReport({ format: 'csv' })}
            >
              {I.DownloadIcon && <I.DownloadIcon />}
              Export Summary CSV
            </button>
            <button className="btn-sm btn-sm-primary" onClick={() => nav('/import')}>
              + Import Android Project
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

        {/* UC-39: Top KPI Summary Strip */}
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(195px, 1fr))',
            gap: 14,
            marginBottom: 20,
          }}
        >
          <Panel>
            <div style={{ fontSize: 11, color: '#737373', fontWeight: 600 }}>IMPORTED PROJECTS</div>
            <div style={{ fontSize: 26, fontWeight: 700, color: '#0A0A0A', marginTop: 4 }}>
              {loading ? '—' : kpis.imported_projects ?? 0}
            </div>
            <div style={{ fontSize: 11.5, color: '#737373', marginTop: 4 }}>
              Android repositories &amp; archives
            </div>
          </Panel>

          <Panel>
            <div style={{ fontSize: 11, color: '#737373', fontWeight: 600 }}>COMPLETED MIGRATIONS</div>
            <div style={{ fontSize: 26, fontWeight: 700, color: '#0A0A0A', marginTop: 4 }}>
              {loading ? '—' : kpis.completed_migrations ?? 0}
            </div>
            <div style={{ fontSize: 11.5, color: '#737373', marginTop: 4 }}>
              {kpis.generated_ios_builds ?? 0} Xcode builds packaged
            </div>
          </Panel>

          <Panel>
            <div style={{ fontSize: 11, color: '#6D28D9', fontWeight: 600 }}>
              AVG EVALUATION SCORE (UC-44)
            </div>
            <div style={{ fontSize: 26, fontWeight: 700, color: '#4C1D95', marginTop: 4 }}>
              {loading ? '—' : `${kpis.average_evaluation_score ?? 0}%`}
            </div>
            <div style={{ fontSize: 11.5, color: '#6D28D9', marginTop: 4 }}>
              Syntax + Static + Mapping accuracy
            </div>
          </Panel>

          <Panel>
            <div style={{ fontSize: 11, color: '#737373', fontWeight: 600 }}>SWIFT OUTPUT GENERATED</div>
            <div style={{ fontSize: 26, fontWeight: 700, color: '#10B981', marginTop: 4 }}>
              {loading ? '—' : `${(kpis.total_swift_loc ?? 0).toLocaleString()} LOC`}
            </div>
            <div style={{ fontSize: 11.5, color: '#737373', marginTop: 4 }}>
              Across {kpis.total_files_converted ?? 0} converted files
            </div>
          </Panel>
        </div>

        {/* Middle Split: UC-44 Evaluation Score Breakdown + UC-45 Migration Summary */}
        <div className="split-2">
          {/* Left: UC-44 Evaluation Score Breakdown */}
          <Panel
            title="Migration Evaluation Score Breakdown (UC-44)"
            actions={
              <StatusPill type="success">
                Overall: {evalScores.overall_average ?? 0}%
              </StatusPill>
            }
          >
            {[
              {
                label: 'Swift Syntax Validation Score',
                val: evalScores.syntax_average ?? 0,
                color: '#7C3AED',
              },
              {
                label: 'Static Code Analysis Score',
                val: evalScores.static_average ?? 0,
                color: '#2563EB',
              },
              {
                label: 'Component Mapping Coverage',
                val: evalScores.mapping_coverage_average ?? 0,
                color: '#10B981',
              },
            ].map((bar) => (
              <div key={bar.label} style={{ marginBottom: 14 }}>
                <div
                  style={{
                    display: 'flex',
                    justifyContent: 'space-between',
                    fontSize: 12,
                    marginBottom: 5,
                  }}
                >
                  <span style={{ color: '#262626', fontWeight: 500 }}>{bar.label}</span>
                  <strong>{bar.val}%</strong>
                </div>
                <div
                  style={{
                    height: 8,
                    borderRadius: 999,
                    background: '#F3F4F6',
                    overflow: 'hidden',
                  }}
                >
                  <div
                    style={{
                      width: `${Math.min(100, Math.max(0, bar.val))}%`,
                      height: '100%',
                      background: bar.color,
                      borderRadius: 999,
                      transition: 'width 0.3s ease',
                    }}
                  />
                </div>
              </div>
            ))}

            <div
              style={{
                marginTop: 14,
                paddingTop: 12,
                borderTop: '1px solid #EDEDED',
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
                fontSize: 12,
              }}
            >
              <span style={{ color: '#525252' }}>
                Flagged Issues: <strong>{summary.total_errors ?? 0}</strong> errors ·{' '}
                <strong>{summary.total_warnings ?? 0}</strong> warnings
              </span>
              <button
                className="btn-sm btn-sm-secondary"
                onClick={() => nav('/verification')}
              >
                Inspect Verification →
              </button>
            </div>
          </Panel>

          {/* Right: UC-45 View Migration Summary */}
          <Panel
            title="Migration Summary by Layer (UC-45)"
            actions={
              <button
                className="btn-sm btn-sm-secondary"
                onClick={() => nav('/reports')}
              >
                Full Reports →
              </button>
            }
            noPad
          >
            <div className="meta-list">
              <div className="meta-item">
                <span className="mi-lbl">Frontend UI Views (XML → SwiftUI)</span>
                <span className="mi-val">
                  {layers.ui_layouts ?? 0} files (
                  {Math.round(((layers.ui_layouts ?? 0) / totalLayerFiles) * 100)}%)
                </span>
              </div>
              <div className="meta-item">
                <span className="mi-lbl">Business Logic (Kotlin/Java → Swift)</span>
                <span className="mi-val">
                  {layers.business_logic ?? 0} files (
                  {Math.round(((layers.business_logic ?? 0) / totalLayerFiles) * 100)}%)
                </span>
              </div>
              <div className="meta-item">
                <span className="mi-lbl">Backend &amp; Data Layer (API / DB / DTOs)</span>
                <span className="mi-val">
                  {layers.backend_data ?? 0} files (
                  {Math.round(((layers.backend_data ?? 0) / totalLayerFiles) * 100)}%)
                </span>
              </div>
              <div className="meta-item">
                <span className="mi-lbl">Verifier Approved Migrations</span>
                <span className="mi-val" style={{ color: '#10B981' }}>
                  {summary.verification_breakdown?.approved ?? 0} approved
                </span>
              </div>
              <div className="meta-item">
                <span className="mi-lbl">Awaiting Verifier Sign-Off</span>
                <span className="mi-val" style={{ color: '#D97706' }}>
                  {summary.verification_breakdown?.pending_review ?? 0} pending
                </span>
              </div>
            </div>
          </Panel>
        </div>

        {/* Bottom Panel: UC-43 View Migration History */}
        <div style={{ marginTop: 22 }}>
          <Panel
            title="Recent Migration History (UC-43)"
            actions={
              <button className="btn-sm btn-sm-secondary" onClick={() => nav('/reports')}>
                View All Reports &amp; Filter (UC-40 / UC-41)
              </button>
            }
            noPad
          >
            <table className="data-table">
              <thead>
                <tr>
                  <th>Activity</th>
                  <th>Project / Build</th>
                  <th>Scope / Target</th>
                  <th>Eval Score</th>
                  <th>Status</th>
                  <th>Actor</th>
                  <th>Timestamp</th>
                </tr>
              </thead>
              <tbody>
                {history.length === 0 ? (
                  <tr>
                    <td colSpan={7} style={{ textAlign: 'center', padding: 24, color: '#737373' }}>
                      {loading
                        ? 'Loading migration history...'
                        : 'No migration history recorded yet. Import an Android project to begin.'}
                    </td>
                  </tr>
                ) : (
                  history.map((item) => (
                    <tr key={item.event_id}>
                      <td className="cell-strong">{item.event_type}</td>
                      <td style={{ fontFamily: 'JetBrains Mono', fontSize: 12 }}>
                        {item.project_name}
                      </td>
                      <td style={{ textTransform: 'uppercase', fontSize: 11.5 }}>{item.scope}</td>
                      <td>
                        {item.evaluation_score !== null && item.evaluation_score !== undefined ? (
                          <strong>{item.evaluation_score}%</strong>
                        ) : (
                          '—'
                        )}
                      </td>
                      <td>
                        <StatusPill type={pillType(item.status)}>{item.status}</StatusPill>
                      </td>
                      <td>{item.actor}</td>
                      <td style={{ fontSize: 11.5, color: '#737373' }}>{item.timestamp}</td>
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