import { createContext, useContext, useState } from 'react'

const AuthContext = createContext()

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)

  const login = (role) => {
    if (role === 'admin') {
      setUser({ name: 'Admin User', role: 'admin', initials: 'AD', team: 'Platform Administrator' })
    } else {
      setUser({ name: 'Daniel Azizi', role: 'user', initials: 'DA', team: 'Team Beta · Dev' })
    }
  }

  const logout = () => setUser(null)

  return (
    <AuthContext.Provider value={{ user, login, logout }}>
      {children}
    </AuthContext.Provider>
  )
}

export const useAuth = () => useContext(AuthContext)