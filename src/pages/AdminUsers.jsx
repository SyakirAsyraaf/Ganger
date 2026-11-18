// src/pages/AdminUsers.jsx
import { useState, useEffect } from 'react'
import Topbar from '../components/Topbar'
import Panel from '../components/Panel'
import StatusPill from '../components/StatusPill'
import { useAuth } from '../context/AuthContext'
import {
  fetchAllUsers,
  createUserAccount,
  setUserAccountStatus,
  deleteUserAccount,
  adminResetUserPassword,
} from '../services/authService'

const AVATAR_COLORS = ['#7C3AED', '#3B82F6', '#10B981', '#F59E0B', '#EC4899', '#6366F1']

export default function AdminUsers() {
  const { user: currentUser } = useAuth()
  const [users, setUsers] = useState([])
  const [loading, setLoading] = useState(true)
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('ALL')
  const [banner, setBanner] = useState({ type: '', text: '' })

  // UC-03: Create User Modal
  const [showCreateModal, setShowCreateModal] = useState(false)
  const [createForm, setCreateForm] = useState({
    name: '',
    email: '',
    password: '',
    role: 'user',
    memberRole: 'Developer',
    team: 'Team Beta',
    avatarColor: '#7C3AED',
  })
  const [submittingCreate, setSubmittingCreate] = useState(false)

  // Manage User Modal (UC-04 Deactivate, UC-05 Delete, UC-06 Reset Password)
  const [selectedUser, setSelectedUser] = useState(null)
  const [resetPwdValue, setResetPwdValue] = useState('')
  const [manageBusy, setManageBusy] = useState(false)
  const [modalError, setModalError] = useState('')

  const loadUsers = async () => {
    setLoading(true)
    try {
      const list = await fetchAllUsers()
      setUsers(list)
    } catch (err) {
      setBanner({ type: 'error', text: err.message })
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadUsers()
  }, [])

  const showToast = (type, text) => {
    setBanner({ type, text })
    setTimeout(() => setBanner({ type: '', text: '' }), 4000)
  }

  // UC-03: Create User Account
  const handleCreateUser = async (e) => {
    e.preventDefault()
    setModalError('')
    setSubmittingCreate(true)
    try {
      const created = await createUserAccount(createForm)
      setUsers((prev) => [...prev, created])
      setShowCreateModal(false)
      setCreateForm({
        name: '',
        email: '',
        password: '',
        role: 'user',
        memberRole: 'Developer',
        team: 'Team Beta',
        avatarColor: '#7C3AED',
      })
      showToast('success', `Account created for ${created.name} (${created.email}).`)
    } catch (err) {
      setModalError(err.message)
    } finally {
      setSubmittingCreate(false)
    }
  }

  // UC-04: Toggle Active / Deactivated Status
  const handleToggleStatus = async (targetUser) => {
    if (targetUser.id === currentUser?.id) {
      setModalError('You cannot deactivate your own active administrator account.')
      return
    }
    setModalError('')
    setManageBusy(true)
    const nextStatus = targetUser.status === 'Active' ? 'Deactivated' : 'Active'
    try {
      const updated = await setUserAccountStatus(targetUser.id, nextStatus)
      setUsers((prev) => prev.map((u) => (u.id === updated.id ? updated : u)))
      setSelectedUser(updated)
      showToast(
        'success',
        `${updated.name}'s account is now ${updated.status}.`
      )
    } catch (err) {
      setModalError(err.message)
    } finally {
      setManageBusy(false)
    }
  }

  // UC-06: Admin Reset User Password
  const handleAdminResetPassword = async (e) => {
    e.preventDefault()
    if (!selectedUser) return
    setModalError('')
    setManageBusy(true)
    try {
      await adminResetUserPassword(selectedUser.id, resetPwdValue)
      setResetPwdValue('')
      showToast('success', `Password reset successfully for ${selectedUser.name}.`)
    } catch (err) {
      setModalError(err.message)
    } finally {
      setManageBusy(false)
    }
  }

  // UC-05: Delete User Account
  const handleDeleteUser = async (targetUser) => {
    if (targetUser.id === currentUser?.id) {
      setModalError('You cannot delete your own active administrator account.')
      return
    }
    const confirmed = window.confirm(
      `Are you sure you want to permanently delete ${targetUser.name} (${targetUser.email})? This action cannot be undone.`
    )
    if (!confirmed) return

    setModalError('')
    setManageBusy(true)
    try {
      await deleteUserAccount(targetUser.id)
      setUsers((prev) => prev.filter((u) => u.id !== targetUser.id))
      setSelectedUser(null)
      showToast('success', `Deleted user account: ${targetUser.name}.`)
    } catch (err) {
      setModalError(err.message)
    } finally {
      setManageBusy(false)
    }
  }

  const filteredUsers = users.filter((u) => {
    const matchesSearch =
      u.name.toLowerCase().includes(search.toLowerCase()) ||
      u.email.toLowerCase().includes(search.toLowerCase()) ||
      u.team.toLowerCase().includes(search.toLowerCase())
    const matchesStatus = statusFilter === 'ALL' || u.status === statusFilter
    return matchesSearch && matchesStatus
  })

  return (
    <>
      <Topbar
        title="Users"
        actions={
          <button
            className="btn-sm btn-sm-primary"
            onClick={() => {
              setModalError('')
              setShowCreateModal(true)
            }}
          >
            + Add user
          </button>
        }
      />

      <div className="page-wrap">
        {banner.text && (
          <div
            style={{
              background: banner.type === 'error' ? '#FEF2F2' : '#ECFDF5',
              border: `1px solid ${banner.type === 'error' ? '#FECACA' : '#A7F3D0'}`,
              color: banner.type === 'error' ? '#DC2626' : '#059669',
              fontSize: 12.5,
              padding: '10px 14px',
              borderRadius: 8,
              marginBottom: 16,
            }}
          >
            {banner.text}
          </div>
        )}

        {/* Filter Bar */}
        <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12, marginBottom: 16 }}>
          <input
            type="text"
            className="form-input"
            style={{ maxWidth: 320, margin: 0 }}
            placeholder="Search by name, email, or team..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <select
            className="filter-select"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
          >
            <option value="ALL">All statuses ({users.length})</option>
            <option value="Active">Active</option>
            <option value="Deactivated">Deactivated</option>
          </select>
        </div>

        <Panel noPad>
          <table className="data-table">
            <thead>
              <tr>
                <th>User</th>
                <th>Role</th>
                <th>Team</th>
                <th>Status</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr>
                  <td colSpan={5} style={{ textAlign: 'center', padding: 24, color: '#737373' }}>
                    Loading user accounts...
                  </td>
                </tr>
              ) : filteredUsers.length === 0 ? (
                <tr>
                  <td colSpan={5} style={{ textAlign: 'center', padding: 24, color: '#737373' }}>
                    No matching user accounts found.
                  </td>
                </tr>
              ) : (
                filteredUsers.map((u) => (
                  <tr key={u.id}>
                    <td>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                        <div
                          className="user-avatar"
                          style={{ background: u.avatarColor || '#7C3AED', width: 28, height: 28 }}
                        >
                          {u.initials}
                        </div>
                        <div>
                          <div className="cell-strong">
                            {u.name}{' '}
                            {u.id === currentUser?.id && (
                              <span style={{ fontSize: 11, color: '#737373', fontWeight: 400 }}>(You)</span>
                            )}
                          </div>
                          <div style={{ fontSize: 11.5, color: '#737373' }}>{u.email}</div>
                        </div>
                      </div>
                    </td>
                    <td>
                      <div>{u.memberRole}</div>
                      <div style={{ fontSize: 11, color: '#737373', textTransform: 'capitalize' }}>
                        {u.role} access
                      </div>
                    </td>
                    <td>{u.team}</td>
                    <td>
                      <StatusPill type={u.status === 'Active' ? 'success' : 'error'}>
                        {u.status}
                      </StatusPill>
                    </td>
                    <td>
                      <button
                        className="btn-sm btn-sm-secondary"
                        onClick={() => {
                          setModalError('')
                          setResetPwdValue('')
                          setSelectedUser(u)
                        }}
                      >
                        Manage
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </Panel>
      </div>

      {/* UC-03: Create User Account Modal */}
      {showCreateModal && (
        <div
          style={{
            position: 'fixed',
            inset: 0,
            background: 'rgba(10, 10, 10, 0.45)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            zIndex: 1000,
            padding: 16,
          }}
          onClick={() => setShowCreateModal(false)}
        >
          <div
            style={{
              background: '#fff',
              borderRadius: 12,
              width: '100%',
              maxWidth: 460,
              padding: 24,
              border: '1px solid #E5E5E5',
            }}
            onClick={(e) => e.stopPropagation()}
          >
            <h3 style={{ margin: 0, fontSize: 17, fontWeight: 600 }}>Create User Account</h3>
            <p style={{ margin: '6px 0 16px', fontSize: 12.5, color: '#737373' }}>
              Provision a new developer, verifier, or administrator account.
            </p>

            {modalError && (
              <div style={{ background: '#FEF2F2', color: '#DC2626', fontSize: 12, padding: '8px 12px', borderRadius: 6, marginBottom: 12 }}>
                {modalError}
              </div>
            )}

            <form onSubmit={handleCreateUser}>
              <div className="form-group">
                <label>Full Name</label>
                <input
                  type="text"
                  className="form-input"
                  placeholder="e.g. Aisha Rahman"
                  value={createForm.name}
                  onChange={(e) => setCreateForm({ ...createForm, name: e.target.value })}
                  required
                />
              </div>
              <div className="form-group">
                <label>Email Address</label>
                <input
                  type="email"
                  className="form-input"
                  placeholder="aisha@team.com"
                  value={createForm.email}
                  onChange={(e) => setCreateForm({ ...createForm, email: e.target.value })}
                  required
                />
              </div>
              <div className="form-group">
                <label>Initial Password (min 6 characters)</label>
                <input
                  type="password"
                  className="form-input"
                  placeholder="Set initial login password"
                  value={createForm.password}
                  onChange={(e) => setCreateForm({ ...createForm, password: e.target.value })}
                  required
                />
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
                <div className="form-group">
                  <label>System Access</label>
                  <select
                    className="form-input"
                    value={createForm.role}
                    onChange={(e) => {
                      const role = e.target.value
                      setCreateForm({
                        ...createForm,
                        role,
                        memberRole: role === 'admin' ? 'Administrator' : 'Developer',
                      })
                    }}
                  >
                    <option value="user">Standard User</option>
                    <option value="admin">Administrator</option>
                  </select>
                </div>

                <div className="form-group">
                  <label>Functional Role</label>
                  <select
                    className="form-input"
                    value={createForm.memberRole}
                    onChange={(e) => setCreateForm({ ...createForm, memberRole: e.target.value })}
                  >
                    <option value="Developer">Developer</option>
                    <option value="Verifier">Verifier</option>
                    <option value="Administrator">Administrator</option>
                  </select>
                </div>
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
                <div className="form-group">
                  <label>Assigned Team</label>
                  <select
                    className="form-input"
                    value={createForm.team}
                    onChange={(e) => setCreateForm({ ...createForm, team: e.target.value })}
                  >
                    <option value="Team Alpha">Team Alpha</option>
                    <option value="Team Beta">Team Beta</option>
                    <option value="Team Gamma">Team Gamma</option>
                    <option value="Platform Administration">Platform Administration</option>
                  </select>
                </div>

                <div className="form-group">
                  <label>Avatar Color</label>
                  <div style={{ display: 'flex', gap: 8, paddingTop: 6 }}>
                    {AVATAR_COLORS.map((hex) => (
                      <button
                        key={hex}
                        type="button"
                        onClick={() => setCreateForm({ ...createForm, avatarColor: hex })}
                        style={{
                          width: 22,
                          height: 22,
                          borderRadius: '50%',
                          background: hex,
                          border: createForm.avatarColor === hex ? '2px solid #0A0A0A' : '2px solid transparent',
                          cursor: 'pointer',
                        }}
                      />
                    ))}
                  </div>
                </div>
              </div>

              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8, marginTop: 18 }}>
                <button
                  type="button"
                  className="btn-sm btn-sm-secondary"
                  onClick={() => setShowCreateModal(false)}
                >
                  Cancel
                </button>
                <button type="submit" className="btn-sm btn-sm-primary" disabled={submittingCreate}>
                  {submittingCreate ? 'Creating...' : 'Create Account'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Manage User Modal: UC-04 Deactivate, UC-05 Delete, UC-06 Admin Reset Password */}
      {selectedUser && (
        <div
          style={{
            position: 'fixed',
            inset: 0,
            background: 'rgba(10, 10, 10, 0.45)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            zIndex: 1000,
            padding: 16,
          }}
          onClick={() => setSelectedUser(null)}
        >
          <div
            style={{
              background: '#fff',
              borderRadius: 12,
              width: '100%',
              maxWidth: 460,
              padding: 24,
              border: '1px solid #E5E5E5',
            }}
            onClick={(e) => e.stopPropagation()}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 14 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                <div
                  className="user-avatar"
                  style={{ background: selectedUser.avatarColor || '#7C3AED', width: 34, height: 34 }}
                >
                  {selectedUser.initials}
                </div>
                <div>
                  <div style={{ fontSize: 15, fontWeight: 600 }}>{selectedUser.name}</div>
                  <div style={{ fontSize: 12, color: '#737373' }}>{selectedUser.email}</div>
                </div>
              </div>
              <StatusPill type={selectedUser.status === 'Active' ? 'success' : 'error'}>
                {selectedUser.status}
              </StatusPill>
            </div>

            {modalError && (
              <div style={{ background: '#FEF2F2', color: '#DC2626', fontSize: 12, padding: '8px 12px', borderRadius: 6, marginBottom: 12 }}>
                {modalError}
              </div>
            )}

            {/* UC-06: Admin Reset User Password */}
            <form
              onSubmit={handleAdminResetPassword}
              style={{ borderTop: '1px solid #EDEDED', paddingTop: 14, marginTop: 12 }}
            >
              <div style={{ fontSize: 13, fontWeight: 600, marginBottom: 6 }}>Reset User Password</div>
              <div style={{ display: 'flex', gap: 8 }}>
                <input
                  type="password"
                  className="form-input"
                  style={{ margin: 0 }}
                  placeholder="Enter new password (min 6 chars)"
                  value={resetPwdValue}
                  onChange={(e) => setResetPwdValue(e.target.value)}
                  required
                />
                <button type="submit" className="btn-sm btn-sm-primary" disabled={manageBusy}>
                  Reset
                </button>
              </div>
            </form>

            {/* UC-04: Deactivate / Reactivate Account */}
            <div
              style={{
                borderTop: '1px solid #EDEDED',
                paddingTop: 14,
                marginTop: 16,
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
              }}
            >
              <div>
                <div style={{ fontSize: 13, fontWeight: 600 }}>Account Access</div>
                <div style={{ fontSize: 11.5, color: '#737373' }}>
                  {selectedUser.status === 'Active'
                    ? 'Deactivating blocks sign-in while preserving history.'
                    : 'Reactivate this user to restore platform login.'}
                </div>
              </div>
              <button
                type="button"
                className="btn-sm btn-sm-secondary"
                disabled={manageBusy || selectedUser.id === currentUser?.id}
                onClick={() => handleToggleStatus(selectedUser)}
              >
                {selectedUser.status === 'Active' ? 'Deactivate' : 'Activate'}
              </button>
            </div>

            {/* UC-05: Delete User Account */}
            <div
              style={{
                borderTop: '1px solid #EDEDED',
                paddingTop: 14,
                marginTop: 16,
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
              }}
            >
              <div>
                <div style={{ fontSize: 13, fontWeight: 600, color: '#DC2626' }}>Delete Account</div>
                <div style={{ fontSize: 11.5, color: '#737373' }}>
                  Permanently remove user credentials and profile.
                </div>
              </div>
              <button
                type="button"
                className="btn-sm"
                style={{ background: '#EF4444', color: '#fff', borderColor: '#EF4444' }}
                disabled={manageBusy || selectedUser.id === currentUser?.id}
                onClick={() => handleDeleteUser(selectedUser)}
              >
                Delete User
              </button>
            </div>

            <div style={{ display: 'flex', justifyContent: 'flex-end', marginTop: 18 }}>
              <button
                type="button"
                className="btn-sm btn-sm-secondary"
                onClick={() => setSelectedUser(null)}
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  )
}