// Top navigation header (kept as Sidebar so existing imports still work)
import { useState } from 'react'
import { NavLink, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'

const USER_LINKS = [
  ['/', 'Overview'], ['/projects', 'Projects'], ['/import', 'New migration'], ['/analysis', 'Analysis'],
  ['/preview', 'Preview'], ['/generation', 'Build'], ['/verification', 'Verification'],
  ['/team', 'Team'], ['/chat', 'Chat'], ['/reports', 'Reports'],
]
const ADMIN_LINKS = [['/admin/dashboard', 'Dashboard'], ['/admin/users', 'Users'], ['/admin/groups', 'Groups']]

export default function Sidebar() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const [openOn, setOpenOn] = useState(null) // the menu closes by itself after navigating
  const open = openOn === pathname
  const links = user?.role === 'admin' ? ADMIN_LINKS : USER_LINKS

  const signOut = async () => {
    await logout()
    navigate('/login')
  }

  return (
    <header className="masthead">
      <div className="masthead-row">
        <div className="masthead-brand">ganger<span>Android → iOS</span></div>
        <div className="account" onKeyDown={(e) => e.key === 'Escape' && setOpenOn(null)}>
          <button className="account-button" aria-expanded={open} onClick={() => setOpenOn(open ? null : pathname)}>
            <span className="user-avatar">{user?.initials}</span>
            {user?.name} ▾
          </button>
          {open && (
            <div className="account-menu">
              <div className="account-team">{user?.team}</div>
              <button onClick={() => navigate('/profile')}>Profile and password</button>
              <button onClick={signOut}>Sign out</button>
            </div>
          )}
        </div>
      </div>
      <nav className="masthead-nav">
        {links.map(([to, label]) => (
          <NavLink key={to} to={to} end={to === '/'}>{label}</NavLink>
        ))}
      </nav>
    </header>
  )
}
