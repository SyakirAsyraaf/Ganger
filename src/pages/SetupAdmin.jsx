// src/pages/SetupAdmin.jsx
import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { checkSetupStatus, setupInitialAdmin } from '../services/authService'

export default function SetupAdmin() {
  const nav = useNavigate()
  const { login } = useAuth()

  const [checking, setChecking] = useState(true)
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    checkSetupStatus()
      .then((needsSetup) => {
        if (!active) return
        if (!needsSetup) {
          nav('/login', { replace: true })
        } else {
          setChecking(false)
        }
      })
      .catch(() => {
        if (active) setChecking(false)
      })
    return () => {
      active = false
    }
  }, [nav])

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')

    if (password !== confirmPassword) {
      setError('Passwords do not match.')
      return
    }

    setSubmitting(true)
    try {
      const data = await setupInitialAdmin({ name, email, password })
      login(data.user)
      nav(data.redirect_to || '/admin/dashboard', { replace: true })
    } catch (err) {
      if (err.status === 403 || err.locked) {
        nav('/login', { replace: true })
        return
      }
      setError(err.message)
    } finally {
      setSubmitting(false)
    }
  }

  if (checking) {
    return (
      <div style={{ minHeight: '100vh', display: 'grid', placeItems: 'center', color: '#525252' }}>
        Verifying system setup status...
      </div>
    )
  }

  return (
    <div
      style={{
        minHeight: '100vh',
        display: 'grid',
        placeItems: 'center',
        background: '#F9FAFB',
        padding: 16,
      }}
    >
      <div
        style={{
          width: '100%',
          maxWidth: 410,
          background: '#FFFFFF',
          border: '1px solid #E5E7EB',
          borderRadius: 12,
          padding: 28,
        }}
      >
        <div
          style={{
            display: 'inline-block',
            fontSize: 11,
            fontWeight: 600,
            color: '#6D28D9',
            background: '#F5F3FF',
            padding: '3px 8px',
            borderRadius: 999,
            marginBottom: 10,
          }}
        >
          ONE-TIME INITIALIZATION
        </div>
        <h2 style={{ margin: '0 0 6px', fontSize: 20, color: '#0A0A0A' }}>
          Create First Administrator
        </h2>
        <p style={{ margin: '0 0 18px', fontSize: 12.5, color: '#6B7280', lineHeight: 1.45 }}>
          The users table is currently empty. Create the root Administrator account below. This page
          automatically locks permanently after setup.
        </p>

        {error && (
          <div
            style={{
              background: '#FEF2F2',
              border: '1px solid #FECACA',
              color: '#DC2626',
              fontSize: 12.5,
              padding: '9px 12px',
              borderRadius: 8,
              marginBottom: 14,
            }}
          >
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit}>
          <div style={{ marginBottom: 12 }}>
            <label style={{ display: 'block', fontSize: 12, fontWeight: 600, marginBottom: 4 }}>
              Full Name
            </label>
            <input
              type="text"
              className="form-input"
              placeholder="e.g., Nurin Aisha"
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
            />
          </div>

          <div style={{ marginBottom: 12 }}>
            <label style={{ display: 'block', fontSize: 12, fontWeight: 600, marginBottom: 4 }}>
              Administrator Email
            </label>
            <input
              type="email"
              className="form-input"
              placeholder="admin@domain.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
          </div>

          <div style={{ marginBottom: 12 }}>
            <label style={{ display: 'block', fontSize: 12, fontWeight: 600, marginBottom: 4 }}>
              Password (min 8 characters)
            </label>
            <input
              type="password"
              className="form-input"
              placeholder="••••••••"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              minLength={8}
              required
            />
          </div>

          <div style={{ marginBottom: 18 }}>
            <label style={{ display: 'block', fontSize: 12, fontWeight: 600, marginBottom: 4 }}>
              Confirm Password
            </label>
            <input
              type="password"
              className="form-input"
              placeholder="••••••••"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              minLength={8}
              required
            />
          </div>

          <button
            type="submit"
            className="btn-sm btn-sm-primary"
            style={{ width: '100%', padding: '10px 14px', justifyContent: 'center' }}
            disabled={submitting}
          >
            {submitting ? 'Creating Admin & Locking Setup...' : 'Create Admin & Lock Setup'}
          </button>
        </form>
      </div>
    </div>
  )
}