import { useCallback, useEffect, useState } from 'react'
import type { PropsWithChildren } from 'react'
import { apiClient } from './apiClient'
import { getCurrentUser, loginRequest } from './api'
import { AuthContext } from './authContext'
import type { LoginRequest, UserProfile } from './auth'

export function AuthProvider({ children }: PropsWithChildren) {
  const [user, setUser] = useState<UserProfile | null>(null)

  const logout = useCallback(() => {
    apiClient.clearSession()
    setUser(null)
  }, [])

  useEffect(() => {
    apiClient.setUnauthorizedHandler(logout)
    return () => apiClient.setUnauthorizedHandler(null)
  }, [logout])

  const login = useCallback(async (credentials: LoginRequest) => {
    apiClient.clearSession()
    setUser(null)

    const token = await loginRequest(credentials)
    apiClient.setAccessToken(token.access_token)

    try {
      const profile = await getCurrentUser()
      setUser(profile)
    } catch (error) {
      apiClient.clearSession()
      setUser(null)
      throw error
    }
  }, [])

  return (
    <AuthContext.Provider value={{ user, login, logout }}>
      {children}
    </AuthContext.Provider>
  )
}
