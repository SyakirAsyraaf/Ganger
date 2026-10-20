import { useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import * as I from '../components/Icons'

export default function Login() {
  const { login } = useAuth()
  const navigate = useNavigate()

  const handleLogin = (role) => {
    login(role)
    navigate('/')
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
          <p>Automated code translation, SwiftUI generation, peer verification, and team collaboration — all in one platform built for modern mobile teams.</p>
          <div className="login-features">
            <div className="login-feature"><I.CheckIcon />AI-powered Kotlin and Java to Swift translation</div>
            <div className="login-feature"><I.CheckIcon />Live SwiftUI preview and code generation</div>
            <div className="login-feature"><I.CheckIcon />Static code verification and quality scoring</div>
            <div className="login-feature"><I.CheckIcon />Team collaboration with real-time chat</div>
          </div>
        </div>
        <div className="login-footer-txt">© 2025 Ganger. All rights reserved.</div>
      </div>
      <div className="login-right">
        <div className="login-form-box">
          <h2>Welcome back</h2>
          <div className="subtitle">Sign in to continue to your workspace</div>

          <div className="form-group">
            <label>Email</label>
            <input type="email" className="form-input" placeholder="you@company.com" defaultValue="daniel@team.com" />
          </div>
          <div className="form-group">
            <label>Password</label>
            <input type="password" className="form-input" placeholder="Enter password" defaultValue="password" />
          </div>

          <div className="form-row">
            <label className="checkbox-label"><input type="checkbox" /> Remember me</label>
            <a className="link-text">Forgot password?</a>
          </div>

          <button className="btn-full" onClick={() => handleLogin('user')}>Sign in</button>

          <div className="divider-txt"><span>or</span></div>

          <button className="btn-secondary" onClick={() => handleLogin('admin')}>
            <I.AdminIcon style={{ width: 14, height: 14 }} />
            Sign in as Administrator
          </button>

          <div className="signup-txt">
            Need an account? <a className="link-text">Contact your administrator</a>
          </div>
        </div>
      </div>
    </div>
  )
}