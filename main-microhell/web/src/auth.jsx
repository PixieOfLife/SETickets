import { createContext, useCallback, useContext, useMemo, useState } from 'react'
import {
  clearAuth as clearStoredAuth,
  getToken as readToken,
  getUser as readUser,
  setAuth as writeAuth,
} from './api'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => readUser())
  const [token, setToken] = useState(() => readToken())

  const setAuth = useCallback((nextToken, nextUser) => {
    writeAuth(nextToken, nextUser)
    setToken(nextToken)
    setUser(nextUser)
  }, [])

  const clearAuth = useCallback(() => {
    clearStoredAuth()
    setToken(null)
    setUser(null)
  }, [])

  const value = useMemo(
    () => ({ user, token, setAuth, clearAuth, isAuthenticated: !!token }),
    [user, token, setAuth, clearAuth],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used within AuthProvider')
  return ctx
}
