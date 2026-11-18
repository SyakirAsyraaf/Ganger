// src/pages/Login.jsx
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { resetPasswordByEmail } from '../services/authService'
import * as I from '../components/Icons'

export default function Login() {
  const { login } = useAuth()
  const navigate = useNavigate()

  const [email, setEmail] = useState('daniel@team.com')
  const [password, setPassword] = useState('password')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  // UC-06: Forgot Password Modal State
  const [showResetModal, setShowResetModal] = useState(false)
  const [resetEmail, setResetEmail] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [resetLoading, setResetLoading] = useState(false)
  const [resetError, setResetError] = useState('')
  const [resetSuccess, setResetSuccess] = useState('')

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      await login(email, password)
      navigate('/')
    } catch (err) {
      setError(err.message || 'Unable to sign in.')
    } finally {
      setLoading(false)
    }
  }

  const handleAdminQuickLogin = async () => {
    setError('')
    setLoading(true)
    try {
      await login('admin@ganger.io', 'password')
      navigate('/')
    } catch (err) {
      setError(err.message || 'Unable to sign in as administrator.')
    } finally {
      setLoading(false)
    }
  }

  const openForgotModal = () => {
    setResetEmail(email || '')
    setNewPassword('')
    setConfirmPassword('')
    setResetError('')
    setResetSuccess('')
    setShowResetModal(true)
  }

  const handleResetPassword = async (e) => {
    e.preventDefault()
    setResetError('')
    setResetSuccess('')

    if (newPassword !== confirmPassword) {
      setResetError('Passwords do not match.')
      return
    }

    setResetLoading(true)
    try {
      await resetPasswordByEmail(resetEmail, newPassword)
      setResetSuccess('Password reset successfully. You can now sign in with your new password.')
      setEmail(resetEmail)
      setPassword(newPassword)
      setTimeout(() => {
        setShowResetModal(false)
      }, 1200)
    } catch (err) {
      setResetError(err.message || 'Failed to reset password.')
    } finally {
      setResetLoading(false)
    }
  }

  return (
    <div className="login-page">
      <div className="login-left">
        <div className="login-brand">
          <div className="brand-icon">G</div>
          ganger
        </div>
        <div className="login-hero">
          <h1>Migrate Android projects to iOS in minutes.</h1>
          <p>
            Automated code translation, SwiftUI generation, peer verification, and team
            collaboration — all in one platform built for modern mobile teams.
          </p>
          <div className="login-features">
            <div className="login-feature"><I.CheckIcon />AI-powered Kotlin and Java to Swift translation</div>
            <div className="login-feature"><I.CheckIcon />Live SwiftUI preview and code generation</div>
            <div className="login-feature"><I.CheckIcon />Static code verification and quality scoring</div>
            <div className="login-feature"><I.CheckIcon />Team collaboration with real-time chat</div>
          </div>
        </div>
        <div className="login-footer-txt">© 2026 Ganger. All rights reserved.</div>
      </div>

      <div className="login-right">
        <form className="login-form-box" onSubmit={handleSubmit}>
          <h2>Welcome back</h2>
          <div className="subtitle">Sign in to continue to your workspace</div>

          {error && (
            <div
              style={{
                background: '#FEF2F2',
                border: '1px solid #FECACA',
                color: '#DC2626',
                fontSize: 12.5,
                padding: '10px 12px',
                borderRadius: 8,
                marginBottom: 14,
              }}
            >
              {error}
            </div>
          )}

          <div className="form-group">
            <label>Email</label>
            <input
              type="email"
              className="form-input"
              placeholder="you@company.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
          </div>
          <div className="form-group">
            <label>Password</label>
            <input
              type="password"
              className="form-input"
              placeholder="Enter password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </div>

          <div className="form-row">
            <label className="checkbox-label">
              <input type="checkbox" defaultChecked /> Remember me
            </label>
            <a className="link-text" style={{ cursor: 'pointer' }} onClick={openForgotModal}>
              Forgot password?
            </a>
          </div>

          <button type="submit" className="btn-full" disabled={loading}>
            {loading ? 'Signing in...' : 'Sign in'}
          </button>

          <div className="divider-txt"><span>or</span></div>

          <button
            type="button"
            className="btn-secondary"
            onClick={handleAdminQuickLogin}
            disabled={loading}
          >
            <I.AdminIcon style={{ width: 14, height: 14 }} />
            Sign in as Administrator
          </button>

          <div className="signup-txt">
            Need an account? <span style={{ color: '#737373' }}>Contact your administrator</span>
          </div>
        </form>
      </div>

      {/* UC-06: Self-Service Reset Password Modal */}
      {showResetModal && (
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
          onClick={() => setShowResetModal(false)}
        >
          <div
            style={{
              background: '#fff',
              borderRadius: 12,
              width: '100%',
              maxWidth: 420,
              padding: 24,
              border: '1px solid #E5E5E5',
              boxShadow: '0 20px 25px -5px rgba(0,0,0,0.1)',
            }}
            onClick={(e) => e.stopPropagation()}
          >
            <h3 style={{ margin: 0, fontSize: 17, fontWeight: 600 }}>Reset User Password</h3>
            <p style={{ margin: '6px 0 16px', fontSize: 12.5, color: '#737373' }}>
              Enter your registered account email and choose a new password.
            </p>

            {resetError && (
              <div style={{ background: '#FEF2F2', color: '#DC2626', fontSize: 12, padding: '8px 12px', borderRadius: 6, marginBottom: 12 }}>
                {resetError}
              </div>
            )}
            {resetSuccess && (
              <div style={{ background: '#ECFDF5', color: '#059669', fontSize: 12, padding: '8px 12px', borderRadius: 6, marginBottom: 12 }}>
                {resetSuccess}
              </div>
            )}

            <form onSubmit={handleResetPassword}>
              <div className="form-group">
                <label>Account Email</label>
                <input
                  type="email"
                  className="form-input"
                  value={resetEmail}
                  onChange={(e) => setResetEmail(e.target.value)}
                  placeholder="daniel@team.com"
                  required
                />
              </div>
              <div className="form-group">
                <label>New Password (min 6 characters)</label>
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
                  placeholder="Re-enter new password"
                  required
                />
              </div>

              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8, marginTop: 18 }}>
                <button
                  type="button"
                  className="btn-sm btn-sm-secondary"
                  onClick={() => setShowResetModal(false)}
                >
                  Cancel
                </button>
                <button type="submit" className="btn-sm btn-sm-primary" disabled={resetLoading}>
                  {resetLoading ? 'Resetting...' : 'Reset Password'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}