import { createContext, useContext } from 'react'
import type { WebUser } from './api/types'

export interface AuthState {
  user: WebUser | null
  ready: boolean
  login: (username: string, password: string) => Promise<WebUser>
  logout: () => void
  refresh: () => Promise<void>
}

export const AuthContext = createContext<AuthState>({
  user: null,
  ready: false,
  login: async () => {
    throw new Error('not ready')
  },
  logout: () => {},
  refresh: async () => {},
})

export function useAuth() {
  return useContext(AuthContext)
}
