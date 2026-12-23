// src/pages/Team.jsx
import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import Topbar from '../components/Topbar'
import Panel from '../components/Panel'
import StatusPill from '../components/StatusPill'
import { fetchCollaborationGroups } from '../services/migrationService'

export default function Team() {
  const nav = useNavigate()
  const { user } = useAuth()

  const [groups, setGroups] = useState([])
  const [selectedGroupId, setSelectedGroupId] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    setLoading(true)
    fetchCollaborationGroups({ userId: user?.id, role: user?.role || 'user' })
      .then((list) => {
        if (!active) return
        setGroups(list)
        setSelectedGroupId((prev) =>
          prev && list.some((g) => g.id === prev) ? prev : list[0]?.id || null
        )
      })
      .catch((err) => {
        if (active) setError(err.message || 'Failed to load team collaboration groups.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => {
      active = false
    }
  }, [user?.id, user?.role])

  const selectedGroup = groups.find((g) => g.id === selectedGroupId) || null
  const members = selectedGroup?.members || []
  const progress = selectedGroup?.progress || {}
  const metrics = progress.metrics || {}

  return (
    <>
      <Topbar
        title="Team Collaboration & Project Progress"
        actions={
          <div style={{ display: 'flex', gap: 8 }}>
            {user?.role === 'admin' && (
              <button
                className="btn-sm btn-sm-secondary"
                onClick={() => nav('/admin/groups')}
              >
                Manage Groups (Admin)
              </button>
            )}
            <button
              className="btn-sm btn-sm-primary"
              onClick={() => nav('/chat')}
              disabled={!selectedGroup}
            >
              Open Group Chat (UC-51 / UC-52) →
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

        {/* Group Switcher Tabs */}
        {groups.length > 0 && (
          <div style={{ marginBottom: 18, display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
            <div className="tab-group">
              {groups.map((g) => (
                <div
                  key={g.id}
                  className={`tab-item ${g.id === selectedGroupId ? 'active' : ''}`}
                  onClick={() => setSelectedGroupId(g.id)}
                >
                  {g.name} ({g.member_count ?? 0})
                </div>
              ))}
            </div>
          </div>
        )}

        {!selectedGroup ? (
          <Panel title="Assigned Collaboration Groups">
            <div style={{ padding: 24, textAlign: 'center', color: '#737373', fontSize: 13 }}>
              {loading
                ? 'Loading your collaboration groups...'
                : 'You are not assigned to any collaboration group yet. Contact an Administrator to be added to a project group.'}
            </div>
          </Panel>
        ) : (
          <>
            {/* Group Header Overview */}
            <Panel
              title={selectedGroup.name}
              actions={
                <StatusPill type="info">
                  Project: {progress.project_name || selectedGroup.project_name || 'Workspace'}
                </StatusPill>
              }
              style={{ marginBottom: 20 }}
            >
              <p style={{ fontSize: 13, color: '#525252', margin: 0 }}>
                {selectedGroup.description ||
                  'Collaborative workspace for Android-to-iOS migration, SwiftUI code review, and verification.'}
              </p>
            </Panel>

            <div className="split-2">
              {/* Left: UC-49 View Group Members */}
              <Panel
                title={`Group Members (${members.length}) · UC-49`}
                actions={<StatusPill type="success">{members.length} Active</StatusPill>}
                noPad
              >
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Member</th>
                      <th>System Role</th>
                      <th>Group Role</th>
                      <th>Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {members.length === 0 ? (
                      <tr>
                        <td colSpan={4} style={{ textAlign: 'center', padding: 24, color: '#737373' }}>
                          No members assigned to this group.
                        </td>
                      </tr>
                    ) : (
                      members.map((m) => (
                        <tr key={m.user_id}>
                          <td>
                            <div className="cell-strong">
                              {m.name} {m.user_id === user?.id ? '(You)' : ''}
                            </div>
                            <div style={{ fontSize: 11, color: '#737373' }}>{m.email}</div>
                          </td>
                          <td style={{ textTransform: 'capitalize', fontSize: 12 }}>
                            {m.system_role}
                          </td>
                          <td>
                            <StatusPill
                              type={
                                m.group_role === 'Lead'
                                  ? 'info'
                                  : m.group_role === 'Verifier'
                                  ? 'warn'
                                  : 'success'
                              }
                            >
                              {m.group_role}
                            </StatusPill>
                          </td>
                          <td>
                            <StatusPill
                              type={(m.account_status || '').toLowerCase() === 'active' ? 'success' : 'error'}
                            >
                              {m.account_status || 'Active'}
                            </StatusPill>
                          </td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </Panel>

              {/* Right: UC-50 View Group Project Progress */}
              <Panel
                title={`Group Project Progress (${progress.progress_percent ?? 0}%) · UC-50`}
                actions={
                  <StatusPill type={(progress.progress_percent ?? 0) >= 80 ? 'success' : 'info'}>
                    {progress.completed_stages ?? 0}/{progress.total_stages ?? 5} Milestones
                  </StatusPill>
                }
              >
                {/* Progress Bar */}
                <div style={{ marginBottom: 14 }}>
                  <div
                    style={{
                      display: 'flex',
                      justifyContent: 'space-between',
                      fontSize: 12,
                      marginBottom: 5,
                    }}
                  >
                    <span style={{ fontWeight: 600 }}>
                      {progress.project_name || 'Migration Pipeline'}
                    </span>
                    <strong>{progress.progress_percent ?? 0}%</strong>
                  </div>
                  <div
                    style={{
                      height: 9,
                      borderRadius: 999,
                      background: '#F3F4F6',
                      overflow: 'hidden',
                    }}
                  >
                    <div
                      style={{
                        width: `${progress.progress_percent ?? 0}%`,
                        height: '100%',
                        background: '#10B981',
                        borderRadius: 999,
                        transition: 'width 0.3s ease',
                      }}
                    />
                  </div>
                </div>

                {/* Key Telemetry Strip */}
                <div
                  style={{
                    display: 'grid',
                    gridTemplateColumns: 'repeat(3, 1fr)',
                    gap: 8,
                    marginBottom: 14,
                    padding: '10px 12px',
                    background: '#F9FAFB',
                    borderRadius: 8,
                    border: '1px solid #EDEDED',
                  }}
                >
                  <div>
                    <div style={{ fontSize: 10.5, color: '#737373' }}>CONVERTED FILES</div>
                    <div style={{ fontSize: 16, fontWeight: 700 }}>{metrics.converted_files ?? 0}</div>
                  </div>
                  <div>
                    <div style={{ fontSize: 10.5, color: '#737373' }}>SWIFT LOC</div>
                    <div style={{ fontSize: 16, fontWeight: 700 }}>
                      {(metrics.swift_loc ?? 0).toLocaleString()}
                    </div>
                  </div>
                  <div>
                    <div style={{ fontSize: 10.5, color: '#737373' }}>EVAL SCORE</div>
                    <div style={{ fontSize: 16, fontWeight: 700, color: '#4C1D95' }}>
                      {metrics.evaluation_score ?? 0}%
                    </div>
                  </div>
                </div>

                {/* Stage Breakdown */}
                <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                  {(progress.stages || []).map((st) => (
                    <div
                      key={st.key}
                      style={{
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'center',
                        padding: '8px 10px',
                        borderRadius: 6,
                        border: '1px solid #EDEDED',
                      }}
                    >
                      <div>
                        <div style={{ fontSize: 12, fontWeight: 600 }}>{st.label}</div>
                        <div style={{ fontSize: 11, color: '#737373' }}>{st.detail}</div>
                      </div>
                      <StatusPill type={st.completed ? 'success' : 'warn'}>
                        {st.completed ? 'Completed' : 'In Queue'}
                      </StatusPill>
                    </div>
                  ))}
                </div>
              </Panel>
            </div>
          </>
        )}
      </div>
    </>
  )
}