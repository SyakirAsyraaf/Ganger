// src/pages/AdminGroups.jsx
import { useState, useEffect } from 'react'
import { useAuth } from '../context/AuthContext'
import Topbar from '../components/Topbar'
import Panel from '../components/Panel'
import StatusPill from '../components/StatusPill'
import {
  fetchCollaborationGroups,
  createCollaborationGroup,
  updateCollaborationGroup,
  deleteCollaborationGroup,
  assignUserToGroup,
  removeUserFromGroup,
} from '../services/migrationService'

const API_BASE = 'http://127.0.0.1:8000/api'

export default function AdminGroups() {
  const { user } = useAuth()

  const [groups, setGroups] = useState([])
  const [selectedGroupId, setSelectedGroupId] = useState(null)
  const [allUsers, setAllUsers] = useState([])
  const [allProjects, setAllProjects] = useState([])

  // UC-46: Create Group State
  const [newName, setNewName] = useState('')
  const [newDescription, setNewDescription] = useState('')
  const [newProjectId, setNewProjectId] = useState('')
  const [initialMembers, setInitialMembers] = useState([])

  // UC-47: Assign User State
  const [assignUserId, setAssignUserId] = useState('')
  const [assignGroupRole, setAssignGroupRole] = useState('Developer')

  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [successMsg, setSuccessMsg] = useState('')

  const loadWorkspaceData = async (preferredGroupId = selectedGroupId) => {
    setLoading(true)
    setError('')
    try {
      const [groupList, usersRes, projRes] = await Promise.all([
        fetchCollaborationGroups({ userId: user?.id, role: user?.role || 'admin' }),
        fetch(`${API_BASE}/users`).then((r) => r.json()),
        fetch(`${API_BASE}/projects`).then((r) => r.json()),
      ])

      setGroups(groupList)
      if (usersRes?.success) setAllUsers(usersRes.users || [])
      if (projRes?.success) setAllProjects(projRes.projects || [])

      if (preferredGroupId && groupList.some((g) => g.id === preferredGroupId)) {
        setSelectedGroupId(preferredGroupId)
      } else {
        setSelectedGroupId(groupList[0]?.id || null)
      }
    } catch (err) {
      setError(err.message || 'Failed to load collaboration groups.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadWorkspaceData()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const selectedGroup = groups.find((g) => g.id === selectedGroupId) || null
  const assignedIds = new Set((selectedGroup?.members || []).map((m) => m.user_id))
  const availableUsersToAssign = allUsers.filter((u) => !assignedIds.has(u.id))

  const toggleInitialMember = (uid) => {
    setInitialMembers((prev) =>
      prev.includes(uid) ? prev.filter((id) => id !== uid) : [...prev, uid]
    )
  }

  // UC-46: Create Collaboration Group
  const handleCreateGroup = async (e) => {
    e.preventDefault()
    if (!newName.trim()) return
    setBusy(true)
    setError('')
    setSuccessMsg('')
    try {
      const created = await createCollaborationGroup({
        name: newName.trim(),
        description: newDescription.trim(),
        project_id: newProjectId ? Number(newProjectId) : null,
        member_ids: initialMembers,
        created_by: user?.name || 'Admin',
        actor_role: user?.role || 'admin',
      })
      setNewName('')
      setNewDescription('')
      setNewProjectId('')
      setInitialMembers([])
      setSuccessMsg(`Created collaboration group "${created.name}".`)
      await loadWorkspaceData(created.id)
    } catch (err) {
      setError(err.message || 'Unable to create group.')
    } finally {
      setBusy(false)
    }
  }

  // UC-47: Assign User to Group
  const handleAssignUser = async (e) => {
    e.preventDefault()
    if (!selectedGroup || !assignUserId) return
    setBusy(true)
    setError('')
    setSuccessMsg('')
    try {
      const updated = await assignUserToGroup(selectedGroup.id, {
        user_id: Number(assignUserId),
        group_role: assignGroupRole,
        actor_role: user?.role || 'admin',
      })
      setAssignUserId('')
      setSuccessMsg(`Assigned user to "${updated.name}".`)
      await loadWorkspaceData(updated.id)
    } catch (err) {
      setError(err.message || 'Failed to assign user.')
    } finally {
      setBusy(false)
    }
  }

  // UC-48: Remove User from Group
  const handleRemoveUser = async (targetUserId, targetName) => {
    if (!selectedGroup) return
    setBusy(true)
    setError('')
    setSuccessMsg('')
    try {
      const updated = await removeUserFromGroup(
        selectedGroup.id,
        targetUserId,
        user?.role || 'admin'
      )
      setSuccessMsg(`Removed ${targetName} from "${updated.name}".`)
      await loadWorkspaceData(updated.id)
    } catch (err) {
      setError(err.message || 'Failed to remove user from group.')
    } finally {
      setBusy(false)
    }
  }

  // Link/Switch Android Project for Group Progress Tracking (UC-50)
  const handleProjectBindingChange = async (nextProjId) => {
    if (!selectedGroup) return
    setBusy(true)
    setError('')
    try {
      const updated = await updateCollaborationGroup(selectedGroup.id, {
        project_id: nextProjId ? Number(nextProjId) : 0,
        project_name: nextProjId ? '' : '',
        actor_role: user?.role || 'admin',
      })
      setSuccessMsg(`Updated linked migration project for "${updated.name}".`)
      await loadWorkspaceData(updated.id)
    } catch (err) {
      setError(err.message || 'Failed to update linked project.')
    } finally {
      setBusy(false)
    }
  }

  const handleDeleteGroup = async () => {
    if (!selectedGroup) return
    setBusy(true)
    setError('')
    setSuccessMsg('')
    try {
      const deletedName = selectedGroup.name
      await deleteCollaborationGroup(selectedGroup.id, user?.role || 'admin')
      setSuccessMsg(`Deleted collaboration group "${deletedName}".`)
      await loadWorkspaceData(null)
    } catch (err) {
      setError(err.message || 'Failed to delete group.')
    } finally {
      setBusy(false)
    }
  }

  const progress = selectedGroup?.progress || {}

  return (
    <>
      <Topbar
        title="Collaboration & Group Management (Admin)"
        actions={
          <StatusPill type="info">
            {groups.length} Active Group{groups.length === 1 ? '' : 's'}
          </StatusPill>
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

        {successMsg && (
          <div
            style={{
              background: '#ECFDF5',
              border: '1px solid #A7F3D0',
              color: '#065F46',
              fontSize: 12.5,
              padding: '10px 14px',
              borderRadius: 8,
              marginBottom: 16,
            }}
          >
            {successMsg}
          </div>
        )}

        {/* Top Split: UC-46 Create Collaboration Group + Existing Groups Directory */}
        <div className="split-2">
          {/* UC-46: Create Collaboration Group */}
          <Panel title="Create Collaboration Group (UC-46)">
            <form onSubmit={handleCreateGroup}>
              <div style={{ marginBottom: 10 }}>
                <label style={{ display: 'block', fontSize: 11.5, fontWeight: 600, marginBottom: 4 }}>
                  Group Name *
                </label>
                <input
                  type="text"
                  className="form-input"
                  style={{ fontSize: 12.5, padding: '7px 10px' }}
                  placeholder="e.g., Payments SwiftUI Pod"
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  required
                />
              </div>

              <div style={{ marginBottom: 10 }}>
                <label style={{ display: 'block', fontSize: 11.5, fontWeight: 600, marginBottom: 4 }}>
                  Description
                </label>
                <input
                  type="text"
                  className="form-input"
                  style={{ fontSize: 12.5, padding: '7px 10px' }}
                  placeholder="Responsibilities, target modules, or sprint goal..."
                  value={newDescription}
                  onChange={(e) => setNewDescription(e.target.value)}
                />
              </div>

              <div style={{ marginBottom: 10 }}>
                <label style={{ display: 'block', fontSize: 11.5, fontWeight: 600, marginBottom: 4 }}>
                  Linked Android Migration Project (Optional)
                </label>
                <select
                  className="form-input"
                  style={{ fontSize: 12.5, padding: '7px 10px' }}
                  value={newProjectId}
                  onChange={(e) => setNewProjectId(e.target.value)}
                >
                  <option value="">-- Select Imported Project --</option>
                  {allProjects.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name} ({p.total_files} files)
                    </option>
                  ))}
                </select>
              </div>

              {allUsers.length > 0 && (
                <div style={{ marginBottom: 12 }}>
                  <label style={{ display: 'block', fontSize: 11.5, fontWeight: 600, marginBottom: 4 }}>
                    Initial Members ({initialMembers.length} selected)
                  </label>
                  <div
                    style={{
                      maxHeight: 115,
                      overflowY: 'auto',
                      border: '1px solid #E5E7EB',
                      borderRadius: 6,
                      padding: '6px 10px',
                      background: '#FAFAFA',
                    }}
                  >
                    {allUsers.map((u) => (
                      <label
                        key={u.id}
                        style={{
                          display: 'flex',
                          alignItems: 'center',
                          gap: 8,
                          fontSize: 12,
                          padding: '3px 0',
                          cursor: 'pointer',
                        }}
                      >
                        <input
                          type="checkbox"
                          checked={initialMembers.includes(u.id)}
                          onChange={() => toggleInitialMember(u.id)}
                        />
                        <span>{u.name}</span>
                        <span style={{ color: '#737373', fontSize: 11 }}>({u.role})</span>
                      </label>
                    ))}
                  </div>
                </div>
              )}

              <button type="submit" className="btn-sm btn-sm-primary" disabled={busy}>
                + Create Collaboration Group
              </button>
            </form>
          </Panel>

          {/* Groups Directory */}
          <Panel
            title={`Collaboration Groups (${groups.length})`}
            actions={<StatusPill type="info">Select group to manage</StatusPill>}
            noPad
          >
            <table className="data-table">
              <thead>
                <tr>
                  <th>Group Name</th>
                  <th>Assigned Project</th>
                  <th>Members</th>
                  <th>Progress</th>
                </tr>
              </thead>
              <tbody>
                {groups.length === 0 ? (
                  <tr>
                    <td colSpan={4} style={{ textAlign: 'center', padding: 24, color: '#737373' }}>
                      {loading ? 'Loading groups...' : 'No collaboration groups created yet.'}
                    </td>
                  </tr>
                ) : (
                  groups.map((g) => {
                    const isSelected = g.id === selectedGroupId
                    return (
                      <tr
                        key={g.id}
                        onClick={() => setSelectedGroupId(g.id)}
                        style={{
                          cursor: 'pointer',
                          background: isSelected ? '#F5F3FF' : undefined,
                        }}
                      >
                        <td className="cell-strong">{g.name}</td>
                        <td style={{ fontFamily: 'JetBrains Mono', fontSize: 11.5 }}>
                          {g.progress?.project_name || g.project_name || 'Unassigned'}
                        </td>
                        <td>{g.member_count ?? 0}</td>
                        <td>
                          <StatusPill
                            type={(g.progress?.progress_percent ?? 0) >= 80 ? 'success' : 'info'}
                          >
                            {g.progress?.progress_percent ?? 0}%
                          </StatusPill>
                        </td>
                      </tr>
                    )
                  })
                )}
              </tbody>
            </table>
          </Panel>
        </div>

        {/* Bottom Split: Selected Group Member Roster (UC-47, UC-48, UC-49) & Group Project Progress (UC-50) */}
        {selectedGroup && (
          <div className="split-2" style={{ marginTop: 22 }}>
            {/* UC-47, UC-48 & UC-49: Manage Group Members */}
            <Panel
              title={`Group Members · ${selectedGroup.name} (UC-47 / UC-48 / UC-49)`}
              actions={
                <button
                  type="button"
                  className="btn-sm btn-sm-secondary"
                  style={{ color: '#DC2626' }}
                  onClick={handleDeleteGroup}
                  disabled={busy}
                >
                  Delete Group
                </button>
              }
            >
              {/* UC-47: Assign User Form */}
              <form
                onSubmit={handleAssignUser}
                style={{
                  display: 'grid',
                  gridTemplateColumns: '1fr 140px auto',
                  gap: 8,
                  marginBottom: 14,
                }}
              >
                <select
                  className="form-input"
                  style={{ fontSize: 12, padding: '6px 10px' }}
                  value={assignUserId}
                  onChange={(e) => setAssignUserId(e.target.value)}
                >
                  <option value="">-- Select User to Assign (UC-47) --</option>
                  {availableUsersToAssign.map((u) => (
                    <option key={u.id} value={u.id}>
                      {u.name} ({u.email} · {u.role})
                    </option>
                  ))}
                </select>

                <select
                  className="form-input"
                  style={{ fontSize: 12, padding: '6px 10px' }}
                  value={assignGroupRole}
                  onChange={(e) => setAssignGroupRole(e.target.value)}
                >
                  <option value="Lead">Lead</option>
                  <option value="Developer">Developer</option>
                  <option value="Verifier">Verifier</option>
                  <option value="Member">Member</option>
                </select>

                <button
                  type="submit"
                  className="btn-sm btn-sm-primary"
                  disabled={busy || !assignUserId}
                >
                  Assign User
                </button>
              </form>

              {/* UC-49: Member Roster Table + UC-48 Remove Button */}
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Member</th>
                    <th>System Role</th>
                    <th>Group Role</th>
                    <th>Action (UC-48)</th>
                  </tr>
                </thead>
                <tbody>
                  {(selectedGroup.members || []).length === 0 ? (
                    <tr>
                      <td colSpan={4} style={{ textAlign: 'center', padding: 18, color: '#737373' }}>
                        No users assigned to this group yet.
                      </td>
                    </tr>
                  ) : (
                    selectedGroup.members.map((m) => (
                      <tr key={m.user_id}>
                        <td>
                          <div className="cell-strong">{m.name}</div>
                          <div style={{ fontSize: 11, color: '#737373' }}>{m.email}</div>
                        </td>
                        <td style={{ textTransform: 'capitalize', fontSize: 12 }}>{m.system_role}</td>
                        <td>
                          <StatusPill type={m.group_role === 'Lead' ? 'info' : 'success'}>
                            {m.group_role}
                          </StatusPill>
                        </td>
                        <td>
                          <button
                            type="button"
                            className="btn-sm btn-sm-secondary"
                            style={{ color: '#DC2626', fontSize: 11.5 }}
                            onClick={() => handleRemoveUser(m.user_id, m.name)}
                            disabled={busy}
                          >
                            Remove
                          </button>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </Panel>

            {/* UC-50: Group Project Progress */}
            <Panel
              title={`Group Project Progress · ${progress.project_name || 'Workspace'} (UC-50)`}
              actions={
                <StatusPill type={(progress.progress_percent ?? 0) >= 80 ? 'success' : 'warn'}>
                  {progress.progress_percent ?? 0}% Complete
                </StatusPill>
              }
            >
              <div style={{ marginBottom: 12 }}>
                <label style={{ display: 'block', fontSize: 11, color: '#525252', marginBottom: 4 }}>
                  Assigned Migration Project
                </label>
                <select
                  className="form-input"
                  style={{ fontSize: 12, padding: '6px 10px' }}
                  value={selectedGroup.project_id || ''}
                  onChange={(e) => handleProjectBindingChange(e.target.value)}
                  disabled={busy}
                >
                  <option value="">-- Auto-match by Group Name --</option>
                  {allProjects.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name} ({p.total_files} files)
                    </option>
                  ))}
                </select>
              </div>

              {/* Overall Progress Bar */}
              <div style={{ marginBottom: 14 }}>
                <div
                  style={{
                    display: 'flex',
                    justifyContent: 'space-between',
                    fontSize: 12,
                    marginBottom: 5,
                  }}
                >
                  <span>
                    Milestones Completed:{' '}
                    <strong>
                      {progress.completed_stages ?? 0} / {progress.total_stages ?? 5}
                    </strong>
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
                      background: '#7C3AED',
                      borderRadius: 999,
                      transition: 'width 0.3s ease',
                    }}
                  />
                </div>
              </div>

              {/* 5-Stage Lifecycle Checklist */}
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
                      background: st.completed ? '#F9FAFB' : '#FFFFFF',
                    }}
                  >
                    <div>
                      <div style={{ fontSize: 12, fontWeight: 600, color: '#171717' }}>
                        {st.label}
                      </div>
                      <div style={{ fontSize: 11, color: '#737373', marginTop: 2 }}>
                        {st.detail}
                      </div>
                    </div>
                    <StatusPill type={st.completed ? 'success' : 'warn'}>
                      {st.completed ? 'Done' : 'Pending'}
                    </StatusPill>
                  </div>
                ))}
              </div>
            </Panel>
          </div>
        )}
      </div>
    </>
  )
}