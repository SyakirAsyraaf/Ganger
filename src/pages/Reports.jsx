// src/pages/Reports.jsx
import { useState, useEffect } from 'react'
import { useAuth } from '../context/AuthContext'
import Topbar from '../components/Topbar'
import Panel from '../components/Panel'
import StatusPill from '../components/StatusPill'
import * as I from '../components/Icons'
import {
  fetchMigrationReports,
  fetchMigrationHistory,
  exportMigrationReport,
} from '../services/migrationService'

function pillType(status) {
  const s = (status || '').toLowerCase()
  if (s.includes('approv') || s === 'passed' || s === 'completed' || s === 'verified') return 'success'
  if (s.includes('reject') || s === 'failed') return 'error'
  if (s.includes('pending') || s.includes('warn') || s.includes('cond')) return 'warn'
  return 'info'
}

export default function Reports() {
  const { user } = useAuth()

  const [activeTab, setActiveTab] = useState('reports') // 'reports' | 'history'
  const [reports, setReports] = useState([])
  const [summary, setSummary] = useState({})
  const [history, setHistory] = useState([])
  const [selectedReport, setSelectedReport] = useState(null)

  // UC-41: Filter Controls
  const [filters, setFilters] = useState({
    search: '',
    status: 'ALL',
    scope: 'ALL',
    min_score: '',
    date_from: '',
    date_to: '',
  })

  const [loading, setLoading] = useState(true)
  const [exporting, setExporting] = useState(false)
  const [error, setError] = useState('')

  const loadReportsAndSummary = async (activeFilters = filters) => {
    setLoading(true)
    setError('')
    try {
      const [repData, histData] = await Promise.all([
        fetchMigrationReports(activeFilters),
        fetchMigrationHistory(40),
      ])
      setReports(repData.reports)
      setSummary(repData.summary)
      setHistory(histData)
      setSelectedReport((prev) => {
        if (prev && repData.reports.some((r) => r.id === prev.id)) {
          return repData.reports.find((r) => r.id === prev.id)
        }
        return repData.reports[0] || null
      })
    } catch (err) {
      setError(err.message || 'Failed to load migration reports.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadReportsAndSummary(filters)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const handleApplyFilters = (e) => {
    e.preventDefault()
    loadReportsAndSummary(filters)
  }

  const handleResetFilters = () => {
    const cleared = {
      search: '',
      status: 'ALL',
      scope: 'ALL',
      min_score: '',
      date_from: '',
      date_to: '',
    }
    setFilters(cleared)
    loadReportsAndSummary(cleared)
  }

  // UC-42: Export Filtered Reports or Single Selected Report
  const handleExport = async (format, singleReportId = null) => {
    setExporting(true)
    setError('')
    try {
      await exportMigrationReport({
        format,
        report_id: singleReportId,
        filters,
      })
    } catch (err) {
      setError(err.message || `Failed to export ${format.toUpperCase()} report.`)
    } finally {
      setExporting(false)
    }
  }

  const evalScores = summary.evaluation_scores || {}
  const layers = summary.layer_breakdown || {}

  return (
    <>
      <Topbar
        title={`Migration Reports & Analytics (${user?.role === 'admin' ? 'Admin' : 'User'})`}
        actions={
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            <button
              className="btn-sm btn-sm-secondary"
              onClick={() => handleExport('csv')}
              disabled={exporting}
            >
              {I.DownloadIcon && <I.DownloadIcon />}
              Export CSV (UC-42)
            </button>
            <button
              className="btn-sm btn-sm-secondary"
              onClick={() => handleExport('json')}
              disabled={exporting}
            >
              Export JSON
            </button>
            <button
              className="btn-sm btn-sm-primary"
              onClick={() => handleExport('html')}
              disabled={exporting}
            >
              Export Printable Report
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

        {/* UC-44 & UC-45: Filtered Migration Summary & Evaluation Score Strip */}
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(185px, 1fr))',
            gap: 14,
            marginBottom: 20,
          }}
        >
          <Panel>
            <div style={{ fontSize: 11, color: '#737373', fontWeight: 600 }}>
              MIGRATION SUMMARY (UC-45)
            </div>
            <div style={{ fontSize: 24, fontWeight: 700, color: '#0A0A0A', marginTop: 4 }}>
              {summary.total_migrations ?? 0} Runs
            </div>
            <div style={{ fontSize: 11.5, color: '#737373', marginTop: 4 }}>
              {summary.total_files_converted ?? 0} files ·{' '}
              {(summary.total_swift_loc ?? 0).toLocaleString()} Swift LOC
            </div>
          </Panel>

          <Panel>
            <div style={{ fontSize: 11, color: '#6D28D9', fontWeight: 600 }}>
              EVALUATION SCORE (UC-44)
            </div>
            <div style={{ fontSize: 24, fontWeight: 700, color: '#4C1D95', marginTop: 4 }}>
              {evalScores.overall_average ?? 0}%
            </div>
            <div style={{ fontSize: 11.5, color: '#6D28D9', marginTop: 4 }}>
              Syntax {evalScores.syntax_average ?? 0}% · Static {evalScores.static_average ?? 0}%
            </div>
          </Panel>

          <Panel>
            <div style={{ fontSize: 11, color: '#737373', fontWeight: 600 }}>LAYER DISTRIBUTION</div>
            <div style={{ fontSize: 20, fontWeight: 700, color: '#0A0A0A', marginTop: 6 }}>
              {layers.ui_layouts ?? 0} UI · {layers.business_logic ?? 0} Logic ·{' '}
              {layers.backend_data ?? 0} Data
            </div>
            <div style={{ fontSize: 11.5, color: '#737373', marginTop: 4 }}>
              Mapping coverage: {evalScores.mapping_coverage_average ?? 0}%
            </div>
          </Panel>

          <Panel>
            <div style={{ fontSize: 11, color: '#737373', fontWeight: 600 }}>VERIFICATION OUTCOME</div>
            <div style={{ fontSize: 24, fontWeight: 700, color: '#10B981', marginTop: 4 }}>
              {summary.verification_breakdown?.approved ?? 0} Approved
            </div>
            <div style={{ fontSize: 11.5, color: '#737373', marginTop: 4 }}>
              {summary.total_errors ?? 0} errors · {summary.total_warnings ?? 0} warnings
            </div>
          </Panel>
        </div>

        {/* UC-41: Filter Migration Report Bar */}
        <Panel title="Filter Migration Reports (UC-41)" style={{ marginBottom: 20 }}>
          <form
            onSubmit={handleApplyFilters}
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))',
              gap: 10,
              alignItems: 'end',
            }}
          >
            <div>
              <label style={{ display: 'block', fontSize: 11, color: '#525252', marginBottom: 4 }}>
                Project / Actor Search
              </label>
              <input
                type="text"
                className="form-input"
                style={{ fontSize: 12, padding: '6px 10px' }}
                placeholder="Search project..."
                value={filters.search}
                onChange={(e) => setFilters((f) => ({ ...f, search: e.target.value }))}
              />
            </div>

            <div>
              <label style={{ display: 'block', fontSize: 11, color: '#525252', marginBottom: 4 }}>
                Status / Sign-Off
              </label>
              <select
                className="form-input"
                style={{ fontSize: 12, padding: '6px 10px' }}
                value={filters.status}
                onChange={(e) => setFilters((f) => ({ ...f, status: e.target.value }))}
              >
                <option value="ALL">All Statuses</option>
                <option value="Approved">Approved</option>
                <option value="Passed">Passed</option>
                <option value="Completed">Completed</option>
                <option value="Pending Review">Pending Review</option>
                <option value="Failed">Failed</option>
              </select>
            </div>

            <div>
              <label style={{ display: 'block', fontSize: 11, color: '#525252', marginBottom: 4 }}>
                Translation Scope
              </label>
              <select
                className="form-input"
                style={{ fontSize: 12, padding: '6px 10px' }}
                value={filters.scope}
                onChange={(e) => setFilters((f) => ({ ...f, scope: e.target.value }))}
              >
                <option value="ALL">All Scopes</option>
                <option value="all">Full Stack</option>
                <option value="frontend">Frontend UI</option>
                <option value="logic">Business Logic</option>
                <option value="backend">Backend &amp; Data</option>
              </select>
            </div>

            <div>
              <label style={{ display: 'block', fontSize: 11, color: '#525252', marginBottom: 4 }}>
                Min Eval Score (%)
              </label>
              <select
                className="form-input"
                style={{ fontSize: 12, padding: '6px 10px' }}
                value={filters.min_score}
                onChange={(e) => setFilters((f) => ({ ...f, min_score: e.target.value }))}
              >
                <option value="">Any Score</option>
                <option value="95">95% and above</option>
                <option value="85">85% and above</option>
                <option value="70">70% and above</option>
              </select>
            </div>

            <div>
              <label style={{ display: 'block', fontSize: 11, color: '#525252', marginBottom: 4 }}>
                From Date
              </label>
              <input
                type="date"
                className="form-input"
                style={{ fontSize: 12, padding: '6px 10px' }}
                value={filters.date_from}
                onChange={(e) => setFilters((f) => ({ ...f, date_from: e.target.value }))}
              />
            </div>

            <div>
              <label style={{ display: 'block', fontSize: 11, color: '#525252', marginBottom: 4 }}>
                To Date
              </label>
              <input
                type="date"
                className="form-input"
                style={{ fontSize: 12, padding: '6px 10px' }}
                value={filters.date_to}
                onChange={(e) => setFilters((f) => ({ ...f, date_to: e.target.value }))}
              />
            </div>

            <div style={{ display: 'flex', gap: 6 }}>
              <button type="submit" className="btn-sm btn-sm-primary" disabled={loading}>
                Apply Filters
              </button>
              <button type="button" className="btn-sm btn-sm-secondary" onClick={handleResetFilters}>
                Reset
              </button>
            </div>
          </form>
        </Panel>

        {/* Tab Navigation: Migration Reports (UC-40) vs Migration History (UC-43) */}
        <div style={{ marginBottom: 14, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <div className="tab-group">
            <div
              className={`tab-item ${activeTab === 'reports' ? 'active' : ''}`}
              onClick={() => setActiveTab('reports')}
            >
              Migration Reports ({reports.length})
            </div>
            <div
              className={`tab-item ${activeTab === 'history' ? 'active' : ''}`}
              onClick={() => setActiveTab('history')}
            >
              Migration History Timeline ({history.length})
            </div>
          </div>
        </div>

        {activeTab === 'reports' ? (
          <div className="split-2" style={{ marginTop: 14 }}>
            {/* Left: UC-40 Migration Report List */}
            <Panel
              title={`Migration Reports (${reports.length})`}
              actions={<StatusPill type="info">Click row to inspect</StatusPill>}
              noPad
            >
              <table className="data-table">
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>Project</th>
                    <th>Scope</th>
                    <th>Files</th>
                    <th>Eval Score</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {reports.length === 0 ? (
                    <tr>
                      <td colSpan={6} style={{ textAlign: 'center', padding: 24, color: '#737373' }}>
                        {loading
                          ? 'Loading migration reports...'
                          : 'No migration reports match the active filter criteria.'}
                      </td>
                    </tr>
                  ) : (
                    reports.map((r) => {
                      const isSelected = selectedReport?.id === r.id
                      return (
                        <tr
                          key={r.id}
                          onClick={() => setSelectedReport(r)}
                          style={{
                            cursor: 'pointer',
                            background: isSelected ? '#F5F3FF' : undefined,
                          }}
                        >
                          <td>#{r.id}</td>
                          <td className="cell-strong">{r.project_name}</td>
                          <td style={{ textTransform: 'uppercase', fontSize: 11 }}>{r.scope}</td>
                          <td>{r.total_files}</td>
                          <td>
                            <strong style={{ color: '#4C1D95' }}>{r.evaluation_score}%</strong>
                          </td>
                          <td>
                            <StatusPill
                              type={pillType(
                                r.verifier_status !== 'Pending Review'
                                  ? r.verifier_status
                                  : r.status
                              )}
                            >
                              {r.verifier_status !== 'Pending Review'
                                ? r.verifier_status
                                : r.status}
                            </StatusPill>
                          </td>
                        </tr>
                      )
                    })
                  )}
                </tbody>
              </table>
            </Panel>

            {/* Right: UC-40, UC-42, UC-44 & UC-45 Selected Report Inspector */}
            <Panel
              title={
                selectedReport
                  ? `Report #${selectedReport.id} · ${selectedReport.project_name}`
                  : 'Detailed Migration Report'
              }
              actions={
                selectedReport && (
                  <div style={{ display: 'flex', gap: 6 }}>
                    <button
                      type="button"
                      className="btn-sm btn-sm-secondary"
                      onClick={() => handleExport('csv', selectedReport.id)}
                    >
                      CSV
                    </button>
                    <button
                      type="button"
                      className="btn-sm btn-sm-primary"
                      onClick={() => handleExport('html', selectedReport.id)}
                    >
                      Export Report
                    </button>
                  </div>
                )
              }
              noPad
            >
              {!selectedReport ? (
                <div style={{ padding: 28, textAlign: 'center', fontSize: 12.5, color: '#737373' }}>
                  Select a migration report on the left to inspect its evaluation score and layer summary.
                </div>
              ) : (
                <div className="meta-list">
                  <div className="meta-item">
                    <span className="mi-lbl">Overall Evaluation Score (UC-44)</span>
                    <span className="mi-val" style={{ color: '#4C1D95', fontSize: 15 }}>
                      {selectedReport.evaluation_score}%
                    </span>
                  </div>
                  <div className="meta-item">
                    <span className="mi-lbl">Score Sub-Metrics</span>
                    <span className="mi-val">
                      Syntax {selectedReport.syntax_score}% · Static {selectedReport.static_score}% ·
                      Mapping {selectedReport.mapping_coverage}%
                    </span>
                  </div>
                  <div className="meta-item">
                    <span className="mi-lbl">Translation Scope</span>
                    <span className="mi-val" style={{ textTransform: 'uppercase' }}>
                      {selectedReport.scope}
                    </span>
                  </div>
                  <div className="meta-item">
                    <span className="mi-lbl">Layer Summary (UC-45)</span>
                    <span className="mi-val">
                      {selectedReport.xml_count} UI · {selectedReport.kotlin_count} Logic ·{' '}
                      {selectedReport.backend_count} Backend/Data ({selectedReport.total_files} total)
                    </span>
                  </div>
                  <div className="meta-item">
                    <span className="mi-lbl">Generated Swift Volume</span>
                    <span className="mi-val">
                      {(selectedReport.total_loc ?? 0).toLocaleString()} lines of Swift code
                    </span>
                  </div>
                  <div className="meta-item">
                    <span className="mi-lbl">Diagnostics Summary</span>
                    <span className="mi-val">
                      {selectedReport.error_count ?? 0} errors · {selectedReport.warning_count ?? 0}{' '}
                      warnings
                    </span>
                  </div>
                  <div className="meta-item">
                    <span className="mi-lbl">Pipeline &amp; Verifier Status</span>
                    <span className="mi-val">
                      {selectedReport.status} · {selectedReport.verifier_status}
                    </span>
                  </div>
                  <div className="meta-item">
                    <span className="mi-lbl">Generated Timestamp</span>
                    <span className="mi-val">{selectedReport.created_at}</span>
                  </div>
                </div>
              )}
            </Panel>
          </div>
        ) : (
          /* UC-43: Chronological Migration History View */
          <Panel title={`Chronological Migration History (${history.length} events)`} noPad>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Event Type</th>
                  <th>Project / Build</th>
                  <th>Scope / Target</th>
                  <th>Files</th>
                  <th>Eval Score</th>
                  <th>Status</th>
                  <th>Actor</th>
                  <th>Timestamp</th>
                </tr>
              </thead>
              <tbody>
                {history.length === 0 ? (
                  <tr>
                    <td colSpan={8} style={{ textAlign: 'center', padding: 24, color: '#737373' }}>
                      No migration history entries available yet.
                    </td>
                  </tr>
                ) : (
                  history.map((h) => (
                    <tr key={h.event_id}>
                      <td className="cell-strong">{h.event_type}</td>
                      <td style={{ fontFamily: 'JetBrains Mono', fontSize: 12 }}>{h.project_name}</td>
                      <td style={{ textTransform: 'uppercase', fontSize: 11.5 }}>{h.scope}</td>
                      <td>{h.files_count ?? '—'}</td>
                      <td>
                        {h.evaluation_score !== null && h.evaluation_score !== undefined
                          ? `${h.evaluation_score}%`
                          : '—'}
                      </td>
                      <td>
                        <StatusPill type={pillType(h.status)}>{h.status}</StatusPill>
                      </td>
                      <td>{h.actor}</td>
                      <td style={{ fontSize: 11.5, color: '#737373' }}>{h.timestamp}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </Panel>
        )}
      </div>
    </>
  )
}