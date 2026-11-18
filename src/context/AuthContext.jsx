// src/context/AuthContext.jsx
import { createContext, useContext, useState } from 'react'
import { loginUser, logoutUser } from '../services/authService'

const AuthContext = createContext()
const STORAGE_KEY = 'ganger_auth_user'

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    try {
      const saved = localStorage.getItem(STORAGE_KEY)
      return saved ? JSON.parse(saved) : null
    } catch {
      return null
    }
  })

  // UC-01: Login with real email & password
  const login = async (email, password) => {
    const authenticatedUser = await loginUser(email, password)
    setUser(authenticatedUser)
    localStorage.setItem(STORAGE_KEY, JSON.stringify(authenticatedUser))
    return authenticatedUser
  }

  // UC-02: Logout
  const logout = async () => {
    await logoutUser()
    setUser(null)
    localStorage.removeItem(STORAGE_KEY)
  }

  // Sync updated profile details (UC-07) into active session
  const updateCurrentUser = (updatedUser) => {
    setUser(updatedUser)
    localStorage.setItem(STORAGE_KEY, JSON.stringify(updatedUser))
  }

  return (
    <AuthContext.Provider value={{ user, login, logout, updateCurrentUser }}>
      {children}
    </AuthContext.Provider>
  )
}

export const useAuth = () => useContext(AuthContext)