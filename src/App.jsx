// src/App.jsx
import { Routes, Route, Navigate } from 'react-router-dom'
import { useAuth } from './context/AuthContext'
import AppLayout from './layouts/AppLayout'

import Login from './pages/Login'
import SetupAdmin from './pages/SetupAdmin'
import Dashboard from './pages/Dashboard'
import Import from './pages/Import'
import Analysis from './pages/Analysis'
import Preview from './pages/Preview'
import Generation from './pages/Generation'
import Projects from './pages/Projects'
import Chat from './pages/Chat'
import Team from './pages/Team'
import Verification from './pages/Verification'
import Reports from './pages/Reports'
import Profile from './pages/Profile'
import AdminDashboard from './pages/AdminDashboard'
import AdminUsers from './pages/AdminUsers'
import AdminGroups from './pages/AdminGroups'

function ProtectedRoute({ children }) {
  const { user } = useAuth()
  if (!user) return <Navigate to="/login" replace />
  return children
}

function AdminRoute({ children }) {
  const { user } = useAuth()
  if (!user) return <Navigate to="/login" replace />
  if (user.role !== 'admin') return <Navigate to="/" replace />
  return children
}

export default function App() {
  const { user } = useAuth()
  const homePath = user?.role === 'admin' ? '/admin/dashboard' : '/'

  return (
    <Routes>
      <Route path="/setup" element={user ? <Navigate to={homePath} replace /> : <SetupAdmin />} />
      <Route path="/login" element={user ? <Navigate to={homePath} replace /> : <Login />} />

      <Route element={<ProtectedRoute><AppLayout /></ProtectedRoute>}>
        <Route path="/" element={user?.role === 'admin' ? <Navigate to="/admin/dashboard" replace /> : <Dashboard />} />
        <Route path="/import" element={<Import />} />
        <Route path="/analysis" element={<Analysis />} />
        <Route path="/preview" element={<Preview />} />
        <Route path="/generation" element={<Generation />} />
        <Route path="/projects" element={<Projects />} />
        <Route path="/chat" element={<Chat />} />
        <Route path="/team" element={<Team />} />
        <Route path="/verification" element={<Verification />} />
        <Route path="/reports" element={<Reports />} />
        <Route path="/profile" element={<Profile />} />
        <Route path="/admin/dashboard" element={<AdminRoute><AdminDashboard /></AdminRoute>} />
        <Route path="/admin/users" element={<AdminRoute><AdminUsers /></AdminRoute>} />
        <Route path="/admin/groups" element={<AdminRoute><AdminGroups /></AdminRoute>} />
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}