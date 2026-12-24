// src/pages/Verification.jsx
import { useState, useEffect, useRef } from 'react'
import { useNavigate, useLocation } from 'react-router-dom'
import Topbar from '../components/Topbar'
import Stepper from '../components/Stepper'
import Panel from '../components/Panel'
import StatusPill from '../components/StatusPill'
import * as I from '../components/Icons'
import {
  runCodeVerification,
  fetchVerificationReports,
  fetchVerificationReportDetails,
  submitVerifierReview,
  uploadVerificationProof,
  downloadVerificationProof,
  fetchAllProjects,
} from '../services/migrationService'

const CLEAR_STALE_PROJECT = () => {
  localStorage.removeItem('ganger_repo_data')
  localStorage.removeItem('ganger_analysis_result')
  localStorage.removeItem('ganger_migrated_result')
  localStorage.removeItem('ganger_generated_project')
  localStorage.removeItem('ganger_verification_report')
}

function getCurrentUser() {
  try {
    const raw =
      localStorage.getItem('ganger_auth_user') ||
      localStorage.getItem('ganger_user') ||
      localStorage.getItem('ganger_current_user') ||
      localStorage.getItem('user')
    if (raw) return JSON.parse(raw)
  } catch {
    // ignore storage parse error
  }
  return { name: 'Aisha Nurin', email: 'verifier@ganger.io', role: 'Verifier' }
}

function statusPillType(status) {
  const s = (status || '').toLowerCase()
  if (s.includes('approved') || s === 'passed' || s === 'verified') return 'success'
  if (s.includes('reject') || s === 'failed') return 'error'
  if (s.includes('warning') || s.includes('conditional') || s.includes('pending')) return 'warn'
  return 'info'
}

export default function Verification() {
  const nav = useNavigate()
  const location = useLocation()
  const proofInputRef = useRef(null)

  const currentUser = getCurrentUser()
  const userRole = currentUser?.role || 'User'
  const canVerify =
    userRole.toLowerCase() === 'verifier' || userRole.toLowerCase() === 'admin'

  let storedGenerated = null
  let storedRepo = null
  try {
    const rawGen = localStorage.getItem('ganger_generated_project')
    if (rawGen) storedGenerated = JSON.parse(rawGen)
    const rawRepo = localStorage.getItem('ganger_repo_data')
    if (rawRepo) storedRepo = JSON.parse(rawRepo)
  } catch {
    storedGenerated = null
    storedRepo = null
  }

  const [projectCleared, setProjectCleared] = useState(false)

  const activeGenerated = projectCleared ? null : storedGenerated
  const activeRepo = projectCleared ? null : storedRepo

  const targetGenProjectId = projectCleared
    ? null
    : location.state?.generatedProjectId || activeGenerated?.id || null
  const hasProject = Boolean(
    targetGenProjectId || activeRepo?.id || activeRepo?.files?.length
  )
  const initialAppName = hasProject
    ? location.state?.appName ||
    activeGenerated?.app_name ||
    activeRepo?.repo ||
    'MigratedIOSApp'
    : 'No Project Imported'

  const [report, setReport] = useState(null)
  const [reportHistory, setReportHistory] = useState([])
  const [running, setRunning] = useState(false)
  const [error, setError] = useState('')
  const [bannerMsg, setBannerMsg] = useState('')

  // UC-35: Issue Filters
  const [severityFilter, setSeverityFilter] = useState('ALL') // 'ALL' | 'Error' | 'Warning'
  const [categoryFilter, setCategoryFilter] = useState('ALL') // 'ALL' | 'Syntax' | 'Static Analysis'

  // UC-36: Verifier Review Form State
  const [decision, setDecision] = useState('Approved')
  const [verifierNotes, setVerifierNotes] = useState('')
  const [submittingReview, setSubmittingReview] = useState(false)

  // UC-37: Proof Upload State
  const [proofFile, setProofFile] = useState(null)
  const [proofNotes, setProofNotes] = useState('')
  const [uploadingProof, setUploadingProof] = useState(false)

  const syncReportState = (rep) => {
    setReport(rep)
    if (rep?.verifier_status && rep.verifier_status !== 'Pending Review') {
      setDecision(rep.verifier_status)
    }
    if (rep?.verifier_notes) {
      setVerifierNotes(rep.verifier_notes)
    }
    localStorage.setItem('ganger_verification_report', JSON.stringify(rep))
  }

  const loadHistory = async () => {
    try {
      const list = await fetchVerificationReports()
      setReportHistory(list)
    } catch {
      // non-blocking
    }
  }

  // UC-32 & UC-33: Run Static Code Analysis & Syntax Validation
  const handleRunVerification = async (genProjectId = targetGenProjectId) => {
    if (!genProjectId) return
    setRunning(true)
    setError('')
    setBannerMsg('')
    try {
      const createdReport = await runCodeVerification(genProjectId)
      syncReportState(createdReport)
      setBannerMsg(
        `Automated verification completed for ${createdReport.app_name} (v${createdReport.revision}) — Overall Score: ${createdReport.overall_score}%.`
      )
      await loadHistory()
    } catch (err) {
      setError(err.message || 'Failed to execute code verification.')
    } finally {
      setRunning(false)
    }
  }

  useEffect(() => {
    let cancelled = false
    const init = async () => {
      if (!hasProject) {
        CLEAR_STALE_PROJECT()
        setReport(null)
        setReportHistory([])
        return
      }

      if (!location.state?.generatedProjectId && storedRepo?.id) {
        try {
          const projects = await fetchAllProjects()
          if (cancelled) return
          if (!Array.isArray(projects) || !projects.some((p) => p.id === storedRepo.id)) {
            CLEAR_STALE_PROJECT()
            setProjectCleared(true)
            setReport(null)
            setReportHistory([])
            return
          }
        } catch {
          // Proceed with cached project if offline
        }
      }

      if (targetGenProjectId) {
        // Reopen the saved report for this build instead of creating a duplicate on every visit
        try {
          const list = await fetchVerificationReports()
          if (cancelled) return
          const existing = list.find((r) => r.generated_project_id === Number(targetGenProjectId))
          if (existing) {
            const details = await fetchVerificationReportDetails(existing.id)
            if (cancelled) return
            setReportHistory(list)
            syncReportState(details)
            return
          }
        } catch {
          // fall through and run a fresh verification
        }
        handleRunVerification(targetGenProjectId)
      }
    }
    init()
    return () => {
      cancelled = true
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const handleSelectReport = async (repId) => {
    if (!repId) return
    setRunning(true)
    setError('')
    try {
      const details = await fetchVerificationReportDetails(Number(repId))
      syncReportState(details)
      setBannerMsg(`Loaded verification report #${details.id} (${details.app_name} v${details.revision}).`)
    } catch (err) {
      setError(err.message || 'Failed to load verification report.')
    } finally {
      setRunning(false)
    }
  }

  // UC-36: Verifier Reviews and Submits Result
  const handleSubmitReview = async (e) => {
    e.preventDefault()
    if (!report?.id) return
    setSubmittingReview(true)
    setError('')
    setBannerMsg('')
    try {
      const updated = await submitVerifierReview(report.id, {
        decision,
        verifier_name: currentUser?.name || currentUser?.email || 'Verifier',
        verifier_role: userRole,
        verifier_notes: verifierNotes,
      })
      syncReportState(updated)
      setBannerMsg(`Verification status updated to "${updated.verifier_status}" by ${updated.verifier_name}.`)
      await loadHistory()
    } catch (err) {
      setError(err.message || 'Failed to submit verifier review.')
    } finally {
      setSubmittingReview(false)
    }
  }

  // UC-37: Upload Verification Proof
  const handleUploadProof = async (e) => {
    e.preventDefault()
    if (!report?.id || !proofFile) return
    setUploadingProof(true)
    setError('')
    setBannerMsg('')
    try {
      const updated = await uploadVerificationProof(report.id, {
        file: proofFile,
        uploaded_by: currentUser?.name || currentUser?.email || 'Verifier',
        verifier_role: userRole,
        notes: proofNotes,
      })
      syncReportState(updated)
      setProofFile(null)
      setProofNotes('')
      if (proofInputRef.current) proofInputRef.current.value = ''
      setBannerMsg('Verification proof artifact uploaded and linked to this report.')
    } catch (err) {
      setError(err.message || 'Failed to upload verification proof.')
    } finally {
      setUploadingProof(false)
    }
  }

  const allIssues = report?.issues || []
  const filteredIssues = allIssues.filter((iss) => {
    const matchSeverity = severityFilter === 'ALL' || iss.severity === severityFilter
    const matchCategory = categoryFilter === 'ALL' || iss.category === categoryFilter
    return matchSeverity && matchCategory
  })

  const proofs = report?.proofs || []
  const canRunVerification = Boolean(report?.generated_project_id || targetGenProjectId)

  return (
    <>
      <Topbar
        title={`Code Verification & Validation: ${report?.app_name || initialAppName}`}
        actions={
          <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
            {hasProject && reportHistory.length > 0 && (
              <select
                className="filter-select"
                value={report?.id || ''}
                onChange={(e) => handleSelectReport(e.target.value)}
              >
                {reportHistory.map((r) => (
                  <option key={r.id} value={r.id}>
                    Report #{r.id} · {r.app_name} v{r.revision} ({r.overall_score}%)
                  </option>
                ))}
              </select>
            )}
            <button
              className="btn-sm btn-sm-primary"
              onClick={() => handleRunVerification(report?.generated_project_id || targetGenProjectId)}
              disabled={running || !canRunVerification}
            >
              <I.RefreshIcon />
              {running ? 'Verifying Swift Code...' : 'Re-run Verification (UC-32/33)'}
            </button>
          </div>
        }
      />
      <Stepper steps={['Import', 'Analyze', 'Translate', 'Verify']} current={3} />

      <div className="page-wrap">
        {/* UC-38: Combined Automated & Verifier Status Strip */}
        <div className="alert-strip" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 10 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <I.CheckIcon />
            <span>
              {!hasProject
                ? 'No project imported. Import, translate, and generate an iOS project first to run verification.'
                : !canRunVerification
                  ? 'No generated iOS project available yet. Complete translation and iOS project generation first.'
                  : running
                    ? 'Running Swift syntax validation (UC-33) and static code analysis (UC-32)...'
                    : bannerMsg ||
                    (report
                      ? `Checked ${report.files_checked} generated files — ${report.error_count} errors, ${report.warning_count} warnings.`
                      : 'Run verification to inspect generated Swift syntax and static quality.')}
            </span>
          </div>
          {report && (
            <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
              <StatusPill type={statusPillType(report.automated_status)}>
                Automated: {report.automated_status}
              </StatusPill>
              <StatusPill type={statusPillType(report.verifier_status)}>
                Verifier: {report.verifier_status}
              </StatusPill>
            </div>
          )}
        </div>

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

        {/* Top Split: UC-34 Verification Report & Score + UC-36/37/38 Verifier Review & Proof */}
        <div className="split-2">
          {/* LEFT PANEL: UC-32, UC-33 & UC-34 Verification Score & Report */}
          <Panel
            title="Verification Report & Quality Score (UC-32 / UC-33 / UC-34)"
            actions={
              report && (
                <StatusPill type={statusPillType(report.automated_status)}>
                  Score: {report.overall_score}%
                </StatusPill>
              )
            }
            noPad
          >
            <div style={{ padding: '18px 18px 14px', borderBottom: '1px solid #EDEDED' }}>
              <div className="split-equal" style={{ gap: 12 }}>
                <div
                  style={{
                    padding: 14,
                    borderRadius: 10,
                    background: '#F5F3FF',
                    border: '1px solid #DDD6FE',
                  }}
                >
                  <div style={{ fontSize: 11, color: '#6D28D9', fontWeight: 600 }}>
                    OVERALL VERIFICATION SCORE
                  </div>
                  <div style={{ fontSize: 28, fontWeight: 700, color: '#4C1D95', marginTop: 2 }}>
                    {report?.overall_score ?? 0}%
                  </div>
                  <div style={{ fontSize: 11, color: '#6D28D9', marginTop: 2 }}>
                    Weighted Syntax + Static Health
                  </div>
                </div>

                <div style={{ display: 'flex', flexDirection: 'column', gap: 8, justifyContent: 'center' }}>
                  <div
                    style={{
                      padding: '8px 12px',
                      borderRadius: 8,
                      background: '#FAFAFA',
                      border: '1px solid #E5E5E5',
                      display: 'flex',
                      justifyContent: 'space-between',
                      fontSize: 12,
                    }}
                  >
                    <span>Syntax Validation (UC-33)</span>
                    <strong style={{ color: '#0A0A0A' }}>{report?.syntax_score ?? 0}%</strong>
                  </div>
                  <div
                    style={{
                      padding: '8px 12px',
                      borderRadius: 8,
                      background: '#FAFAFA',
                      border: '1px solid #E5E5E5',
                      display: 'flex',
                      justifyContent: 'space-between',
                      fontSize: 12,
                    }}
                  >
                    <span>Static Code Analysis (UC-32)</span>
                    <strong style={{ color: '#0A0A0A' }}>{report?.static_score ?? 0}%</strong>
                  </div>
                </div>
              </div>
            </div>

            <div className="meta-list">
              <div className="meta-item">
                <span className="mi-lbl">Target iOS Build</span>
                <span className="mi-val">
                  {hasProject
                    ? `${report?.app_name || initialAppName} (Revision v${report?.revision ?? 1})`
                    : '—'}
                </span>
              </div>
              <div className="meta-item">
                <span className="mi-lbl">Swift &amp; Plist Files Validated</span>
                <span className="mi-val">{report?.files_checked ?? 0} files</span>
              </div>
              <div className="meta-item">
                <span className="mi-lbl">Conversion Errors Flagged</span>
                <span
                  className="mi-val"
                  style={{ color: (report?.error_count || 0) > 0 ? '#DC2626' : '#10B981' }}
                >
                  {report?.error_count ?? 0} errors
                </span>
              </div>
              <div className="meta-item">
                <span className="mi-lbl">Static Analysis Warnings</span>
                <span
                  className="mi-val"
                  style={{ color: (report?.warning_count || 0) > 0 ? '#D97706' : '#10B981' }}
                >
                  {report?.warning_count ?? 0} warnings
                </span>
              </div>
              <div className="meta-item">
                <span className="mi-lbl">Verification Timestamp</span>
                <span className="mi-val">{report?.created_at || '—'}</span>
              </div>
            </div>
          </Panel>

          {/* RIGHT PANEL: UC-36 Verifier Review, UC-37 Proof Upload & UC-38 Status */}
          <Panel
            title="Verifier Sign-Off & Proof Artifacts (UC-36 / UC-37 / UC-38)"
            actions={<StatusPill type="info">Role: {userRole}</StatusPill>}
          >
            {/* Current Verification Status Summary (UC-38) */}
            <div
              style={{
                padding: 12,
                borderRadius: 8,
                background: '#FAFAFA',
                border: '1px solid #E5E5E5',
                marginBottom: 14,
                fontSize: 12,
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <span style={{ fontWeight: 600, color: '#0A0A0A' }}>Current Sign-Off Status:</span>
                <StatusPill type={statusPillType(report?.verifier_status)}>
                  {report?.verifier_status || 'Pending Review'}
                </StatusPill>
              </div>
              {report?.verifier_name && (
                <div style={{ marginTop: 6, color: '#525252', fontSize: 11.5 }}>
                  Reviewed by <strong>{report.verifier_name}</strong>
                  {report.reviewed_at ? ` on ${report.reviewed_at}` : ''}
                </div>
              )}
              {report?.verifier_notes && (
                <div
                  style={{
                    marginTop: 6,
                    padding: '6px 8px',
                    borderRadius: 6,
                    background: '#FFFFFF',
                    border: '1px solid #EDEDED',
                    color: '#262626',
                    fontSize: 11.5,
                  }}
                >
                  “{report.verifier_notes}”
                </div>
              )}
            </div>

            {canVerify ? (
              <>
                {/* UC-36: Verifier Review Submission Form */}
                <form onSubmit={handleSubmitReview} style={{ marginBottom: 16 }}>
                  <div className="form-group" style={{ marginBottom: 10 }}>
                    <label>Verifier Decision (UC-36)</label>
                    <select
                      className="form-input"
                      value={decision}
                      onChange={(e) => setDecision(e.target.value)}
                      disabled={!report?.id}
                    >
                      <option value="Approved">Approved — Ready for Release</option>
                      <option value="Conditional Approval">
                        Conditional Approval — Minor Warnings Accepted
                      </option>
                      <option value="Rejected">Rejected — Requires Re-migration</option>
                    </select>
                  </div>

                  <div className="form-group" style={{ marginBottom: 10 }}>
                    <label>Verifier Remarks &amp; Xcode Build Notes</label>
                    <textarea
                      className="form-input"
                      rows={2}
                      value={verifierNotes}
                      onChange={(e) => setVerifierNotes(e.target.value)}
                      placeholder="Confirm Xcode compilation, simulator smoke test results, or required fixes..."
                      disabled={!report?.id}
                    />
                  </div>

                  <button
                    type="submit"
                    className="btn-sm btn-sm-primary"
                    disabled={!report?.id || submittingReview}
                  >
                    {submittingReview ? 'Submitting Result...' : 'Submit Verification Result (UC-36)'}
                  </button>
                </form>

                {/* UC-37: Upload Verification Proof */}
                <form
                  onSubmit={handleUploadProof}
                  style={{
                    borderTop: '1px solid #EDEDED',
                    paddingTop: 12,
                  }}
                >
                  <div style={{ fontSize: 12, fontWeight: 600, marginBottom: 8, color: '#0A0A0A' }}>
                    Upload Verification Proof (UC-37)
                  </div>
                  <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginBottom: 8 }}>
                    <input
                      ref={proofInputRef}
                      type="file"
                      accept=".png,.jpg,.jpeg,.pdf,.log,.txt,.md,.zip"
                      onChange={(e) => setProofFile(e.target.files?.[0] || null)}
                      disabled={!report?.id}
                      style={{ fontSize: 11.5, flex: 1 }}
                    />
                  </div>
                  <div style={{ display: 'flex', gap: 8 }}>
                    <input
                      type="text"
                      className="form-input"
                      style={{ fontSize: 12, padding: '6px 10px' }}
                      value={proofNotes}
                      onChange={(e) => setProofNotes(e.target.value)}
                      placeholder="Caption (e.g., iPhone 15 Simulator Screenshot / xcodebuild.log)"
                      disabled={!report?.id}
                    />
                    <button
                      type="submit"
                      className="btn-sm btn-sm-secondary"
                      disabled={!report?.id || !proofFile || uploadingProof}
                      style={{ whiteSpace: 'nowrap' }}
                    >
                      {uploadingProof ? 'Uploading...' : 'Attach Proof'}
                    </button>
                  </div>
                </form>
              </>
            ) : (
              <div
                style={{
                  padding: 12,
                  borderRadius: 8,
                  background: '#FFFBEB',
                  border: '1px solid #FDE68A',
                  color: '#92400E',
                  fontSize: 12,
                  marginBottom: 12,
                }}
              >
                Logged in as <strong>{userRole}</strong>. Sign-off decisions (UC-36) and proof uploads
                (UC-37) are restricted to users with the <strong>Verifier</strong> or{' '}
                <strong>Admin</strong> role.
              </div>
            )}

            {/* Attached Proofs List (UC-37 / UC-38) */}
            {proofs.length > 0 && (
              <div style={{ marginTop: 14, borderTop: '1px solid #EDEDED', paddingTop: 10 }}>
                <div style={{ fontSize: 11.5, fontWeight: 600, color: '#525252', marginBottom: 6 }}>
                  Attached Verification Proofs ({proofs.length})
                </div>
                {proofs.map((p) => (
                  <div
                    key={p.id}
                    style={{
                      display: 'flex',
                      justifyContent: 'space-between',
                      alignItems: 'center',
                      padding: '6px 8px',
                      borderRadius: 6,
                      background: '#F9FAFB',
                      border: '1px solid #E5E7EB',
                      marginBottom: 6,
                      fontSize: 11.5,
                    }}
                  >
                    <div style={{ minWidth: 0 }}>
                      <div style={{ fontWeight: 600, color: '#0A0A0A' }}>
                        {p.file_name}{' '}
                        <span style={{ color: '#737373', fontWeight: 400 }}>
                          ({p.file_type} · {Math.max(1, Math.round((p.file_size || 0) / 1024))} KB)
                        </span>
                      </div>
                      {p.notes && <div style={{ color: '#525252', fontSize: 11 }}>{p.notes}</div>}
                    </div>
                    <button
                      type="button"
                      className="btn-sm btn-sm-secondary"
                      style={{ padding: '4px 8px', fontSize: 11 }}
                      onClick={() => downloadVerificationProof(p.id, p.file_name)}
                    >
                      Download
                    </button>
                  </div>
                ))}
              </div>
            )}
          </Panel>
        </div>

        {/* Bottom Panel: UC-35 View Conversion Errors and Warnings */}
        <div style={{ marginTop: 22 }}>
          <Panel
            title={`Conversion Errors & Warnings (UC-35) · ${filteredIssues.length} items`}
            actions={
              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                <select
                  className="filter-select"
                  value={categoryFilter}
                  onChange={(e) => setCategoryFilter(e.target.value)}
                >
                  <option value="ALL">All Checks ({allIssues.length})</option>
                  <option value="Syntax">Syntax Validation (UC-33)</option>
                  <option value="Static Analysis">Static Analysis (UC-32)</option>
                </select>
                <select
                  className="filter-select"
                  value={severityFilter}
                  onChange={(e) => setSeverityFilter(e.target.value)}
                >
                  <option value="ALL">All Severities</option>
                  <option value="Error">Errors Only ({report?.error_count ?? 0})</option>
                  <option value="Warning">Warnings Only ({report?.warning_count ?? 0})</option>
                </select>
              </div>
            }
            noPad
          >
            {filteredIssues.length === 0 ? (
              <div style={{ padding: 28, textAlign: 'center', fontSize: 12.5, color: '#525252' }}>
                {!hasProject
                  ? 'No project imported.'
                  : !report
                    ? 'No verification report generated yet.'
                    : running
                      ? 'Inspecting generated Swift files for syntax and static analysis issues...'
                      : 'Zero conversion errors or warnings match the active filter. Generated Swift code is clean.'}
              </div>
            ) : (
              filteredIssues.map((item, idx) => (
                <div className="diag-row" key={`${item.rule_code}-${item.file_path}-${idx}`}>
                  <I.WarnIcon className={item.severity === 'Error' ? 'svg-fail' : 'svg-warn'} />
                  <div className="diag-info">
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                      <span className="diag-ttl">
                        [{item.rule_code}] {item.message}
                      </span>
                      <StatusPill type={item.severity === 'Error' ? 'error' : 'warn'}>
                        {item.severity}
                      </StatusPill>
                      <StatusPill type="info">{item.category}</StatusPill>
                    </div>
                    <div className="diag-dsc">
                      Location: <code>{item.file_path}</code> (Line {item.line_number})
                    </div>
                    {item.suggestion && (
                      <div className="diag-map">
                        Recommended Fix: <strong>{item.suggestion}</strong>
                      </div>
                    )}
                  </div>
                </div>
              ))
            )}
          </Panel>
        </div>

        {/* Bottom Navigation */}
        <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: 24 }}>
          <button className="btn-sm btn-sm-secondary" onClick={() => nav('/generation')}>
            ← Back to iOS Generation
          </button>
          <button className="btn-sm btn-sm-primary" onClick={() => nav('/reports')}>
            Continue to Reports &amp; Dashboard →
          </button>
        </div>
      </div>
    </>
  )
}