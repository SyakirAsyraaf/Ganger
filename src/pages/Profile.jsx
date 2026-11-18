// src/pages/Profile.jsx
import { useState } from 'react'
import Topbar from '../components/Topbar'
import Panel from '../components/Panel'
import StatusPill from '../components/StatusPill'
import { useAuth } from '../context/AuthContext'
import { updateUserProfile, changeOwnPassword } from '../services/authService'

const AVATAR_COLORS = ['#7C3AED', '#3B82F6', '#10B981', '#F59E0B', '#EC4899', '#EF4444']

export default function Profile() {
  const { user, updateCurrentUser } = useAuth()

  // UC-07: Profile form state
  const [name, setName] = useState(user?.name || '')
  const [email, setEmail] = useState(user?.email || '')
  const [team, setTeam] = useState(user?.team || 'Team Beta')
  const [memberRole, setMemberRole] = useState(user?.memberRole || 'Developer')
  const [avatarColor, setAvatarColor] = useState(user?.avatarColor || '#7C3AED')
  const [bio, setBio] = useState(user?.bio || '')
  const [profileSaving, setProfileSaving] = useState(false)
  const [profileMsg, setProfileMsg] = useState({ type: '', text: '' })

  // UC-06: Change password form state
  const [currentPassword, setCurrentPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [pwdSaving, setPwdSaving] = useState(false)
  const [pwdMsg, setPwdMsg] = useState({ type: '', text: '' })

  const handleSaveProfile = async (e) => {
    e.preventDefault()
    setProfileMsg({ type: '', text: '' })
    setProfileSaving(true)
    try {
      const updated = await updateUserProfile(user.id, {
        name,
        email,
        team,
        memberRole,
        avatarColor,
        bio,
      })
      updateCurrentUser(updated)
      setProfileMsg({ type: 'success', text: 'Profile updated successfully.' })
    } catch (err) {
      setProfileMsg({ type: 'error', text: err.message })
    } finally {
      setProfileSaving(false)
    }
  }

  const handleChangePassword = async (e) => {
    e.preventDefault()
    setPwdMsg({ type: '', text: '' })

    if (newPassword !== confirmPassword) {
      setPwdMsg({ type: 'error', text: 'New passwords do not match.' })
      return
    }

    setPwdSaving(true)
    try {
      await changeOwnPassword(user.id, currentPassword, newPassword)
      setCurrentPassword('')
      setNewPassword('')
      setConfirmPassword('')
      setPwdMsg({ type: 'success', text: 'Password changed successfully.' })
    } catch (err) {
      setPwdMsg({ type: 'error', text: err.message })
    } finally {
      setPwdSaving(false)
    }
  }

  return (
    <>
      <Topbar title="Profile & Account Settings" />

      <div className="page-wrap">
        <div className="split-2">
          {/* UC-07: Edit User Profile */}
          <Panel
            title="Edit User Profile"
            actions={<StatusPill type="success">{user?.status || 'Active'}</StatusPill>}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: 14, marginBottom: 18 }}>
              <div
                className="user-avatar"
                style={{ background: avatarColor, width: 48, height: 48, fontSize: 16 }}
              >
                {user?.initials}
              </div>
              <div>
                <div style={{ fontSize: 15, fontWeight: 600 }}>{user?.name}</div>
                <div style={{ fontSize: 12, color: '#737373' }}>
                  {user?.memberRole} · {user?.team}
                </div>
              </div>
            </div>

            {profileMsg.text && (
              <div
                style={{
                  background: profileMsg.type === 'error' ? '#FEF2F2' : '#ECFDF5',
                  color: profileMsg.type === 'error' ? '#DC2626' : '#059669',
                  fontSize: 12,
                  padding: '8px 12px',
                  borderRadius: 6,
                  marginBottom: 12,
                }}
              >
                {profileMsg.text}
              </div>
            )}

            <form onSubmit={handleSaveProfile}>
              <div className="form-group">
                <label>Full Name</label>
                <input
                  type="text"
                  className="form-input"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  required
                />
              </div>

              <div className="form-group">
                <label>Email Address</label>
                <input
                  type="email"
                  className="form-input"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  required
                />
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
                <div className="form-group">
                  <label>Functional Role</label>
                  <select
                    className="form-input"
                    value={memberRole}
                    onChange={(e) => setMemberRole(e.target.value)}
                  >
                    <option value="Developer">Developer</option>
                    <option value="Verifier">Verifier</option>
                    <option value="Administrator">Administrator</option>
                  </select>
                </div>

                <div className="form-group">
                  <label>Team</label>
                  <input
                    type="text"
                    className="form-input"
                    value={team}
                    onChange={(e) => setTeam(e.target.value)}
                  />
                </div>
              </div>

              <div className="form-group">
                <label>Bio / Focus Area</label>
                <input
                  type="text"
                  className="form-input"
                  placeholder="e.g. SwiftUI & Kotlin migration engineer"
                  value={bio}
                  onChange={(e) => setBio(e.target.value)}
                />
              </div>

              <div className="form-group">
                <label>Avatar Badge Color</label>
                <div style={{ display: 'flex', gap: 8, paddingTop: 4 }}>
                  {AVATAR_COLORS.map((hex) => (
                    <button
                      key={hex}
                      type="button"
                      onClick={() => setAvatarColor(hex)}
                      style={{
                        width: 24,
                        height: 24,
                        borderRadius: '50%',
                        background: hex,
                        border: avatarColor === hex ? '2px solid #0A0A0A' : '2px solid transparent',
                        cursor: 'pointer',
                      }}
                    />
                  ))}
                </div>
              </div>

              <div style={{ display: 'flex', justifyContent: 'flex-end', marginTop: 16 }}>
                <button type="submit" className="btn-sm btn-sm-primary" disabled={profileSaving}>
                  {profileSaving ? 'Saving...' : 'Save Changes'}
                </button>
              </div>
            </form>
          </Panel>

          {/* UC-06: Reset / Change User Password */}
          <div>
            <Panel title="Reset Password">
              <p style={{ fontSize: 12.5, color: '#737373', marginTop: 0, marginBottom: 14 }}>
                Update your account password. Use at least 6 characters.
              </p>

              {pwdMsg.text && (
                <div
                  style={{
                    background: pwdMsg.type === 'error' ? '#FEF2F2' : '#ECFDF5',
                    color: pwdMsg.type === 'error' ? '#DC2626' : '#059669',
                    fontSize: 12,
                    padding: '8px 12px',
                    borderRadius: 6,
                    marginBottom: 12,
                  }}
                >
                  {pwdMsg.text}
                </div>
              )}

              <form onSubmit={handleChangePassword}>
                <div className="form-group">
                  <label>Current Password</label>
                  <input
                    type="password"
                    className="form-input"
                    value={currentPassword}
                    onChange={(e) => setCurrentPassword(e.target.value)}
                    placeholder="Enter current password"
                    required
                  />
                </div>
                <div className="form-group">
                  <label>New Password</label>
                  <input
                    type="password"
                    className="form-input"
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                    placeholder="Enter new password"
                    required
                  />
                </div>
                <div className="form-group">
                  <label>Confirm New Password</label>
                  <input
                    type="password"
                    className="form-input"
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    placeholder="Confirm new password"
                    required
                  />
                </div>

                <div style={{ display: 'flex', justifyContent: 'flex-end', marginTop: 16 }}>
                  <button type="submit" className="btn-sm btn-sm-primary" disabled={pwdSaving}>
                    {pwdSaving ? 'Updating...' : 'Update Password'}
                  </button>
                </div>
              </form>
            </Panel>

            <div style={{ marginTop: 20 }}>
              <Panel title="Account Metadata" noPad>
                <div className="meta-list">
                  <div className="meta-item">
                    <span className="mi-lbl">Account ID</span>
                    <span className="mi-val">#{user?.id}</span>
                  </div>
                  <div className="meta-item">
                    <span className="mi-lbl">System Access Level</span>
                    <span className="mi-val" style={{ textTransform: 'capitalize' }}>
                      {user?.role}
                    </span>
                  </div>
                  <div className="meta-item">
                    <span className="mi-lbl">Member Since</span>
                    <span className="mi-val">{user?.createdAt || 'Active'}</span>
                  </div>
                </div>
              </Panel>
            </div>
          </div>
        </div>
      </div>
    </>
  )
}