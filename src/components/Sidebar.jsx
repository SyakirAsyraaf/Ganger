// src/components/Sidebar.jsx
import { NavLink, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import * as I from './Icons'

export default function Sidebar() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()

  const handleLogout = async (e) => {
    e.stopPropagation()
    await logout()
    navigate('/login')
  }

  return (
    <aside className="sidebar">
      <div className="sidebar-top">
        <div className="sidebar-brand">
          <div className="brand-icon sm">G</div>
          ganger
        </div>
      </div>

      <nav className="sidebar-nav">
        {user?.role === 'user' && (
          <>
            <div className="sidebar-section">
              <div className="sidebar-section-title">Project</div>
              <NavLink to="/" end className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
                <div className="nav-link-inner"><I.HomeIcon />Overview</div>
              </NavLink>
              <NavLink to="/import" className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
                <div className="nav-link-inner"><I.UploadIcon />New Migration</div>
              </NavLink>
              <NavLink to="/projects" className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
                <div className="nav-link-inner"><I.FolderIcon />Projects</div>
                <span className="nav-badge">3</span>
              </NavLink>
              <NavLink to="/analysis" className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
                <div className="nav-link-inner"><I.CodeIcon />Code Analysis</div>
              </NavLink>
              <NavLink to="/preview" className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
                <div className="nav-link-inner"><I.DeviceIcon />SwiftUI Preview</div>
              </NavLink>
              <NavLink to="/generation" className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
                <div className="nav-link-inner"><I.BoxIcon />Build & Verify</div>
              </NavLink>
            </div>

            <div className="sidebar-section">
              <div className="sidebar-section-title">Collaboration</div>
              <NavLink to="/chat" className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
                <div className="nav-link-inner"><I.ChatIcon />Group Chat</div>
                <span className="nav-badge">2</span>
              </NavLink>
              <NavLink to="/team" className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
                <div className="nav-link-inner"><I.TeamIcon />Team Progress</div>
              </NavLink>
              <NavLink to="/verification" className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
                <div className="nav-link-inner"><I.VerifyIcon />Code Verification</div>
              </NavLink>
            </div>

            <div className="sidebar-section">
              <div className="sidebar-section-title">Insights & Account</div>
              <NavLink to="/reports" className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
                <div className="nav-link-inner"><I.ReportIcon />Reports</div>
              </NavLink>
              <NavLink to="/profile" className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
                <div className="nav-link-inner"><I.UserIcon />My Profile</div>
              </NavLink>
            </div>
          </>
        )}

        {user?.role === 'admin' && (
          <div className="sidebar-section">
            <div className="sidebar-section-title">Administration</div>
            <NavLink to="/admin/dashboard" className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
              <div className="nav-link-inner"><I.AdminIcon />Dashboard</div>
            </NavLink>
            <NavLink to="/admin/users" className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
              <div className="nav-link-inner"><I.UserIcon />Users</div>
            </NavLink>
            <NavLink to="/admin/groups" className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
              <div className="nav-link-inner"><I.TeamIcon />Groups</div>
            </NavLink>
            <NavLink to="/profile" className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
              <div className="nav-link-inner"><I.VerifyIcon />My Profile</div>
            </NavLink>
          </div>
        )}
      </nav>

      <div className="sidebar-footer">
        <div
          className="user-card"
          style={{ cursor: 'pointer' }}
          title="Edit profile & password"
          onClick={() => navigate('/profile')}
        >
          <div
            className="user-avatar"
            style={
              user?.avatarColor
                ? { background: user.avatarColor }
                : user?.role === 'admin'
                ? { background: 'linear-gradient(135deg, #EF4444, #F97316)' }
                : {}
            }
          >
            {user?.initials}
          </div>
          <div className="user-info">
            <div className="name">{user?.name}</div>
            <div className="team">{user?.team}</div>
          </div>
          <I.LogoutIcon
            title="Sign out"
            style={{ width: 14, height: 14, color: '#737373', cursor: 'pointer' }}
            onClick={handleLogout}
          />
        </div>
      </div>
    </aside>
  )
}