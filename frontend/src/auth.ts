export type UserRole = 'admin' | 'viewer'

export interface LoginRequest {
  username: string
  password: string
}

export interface UserProfile {
  username: string
  role: UserRole
  is_active: boolean
  created_at: string
}

export interface TokenResponse {
  access_token: string
  token_type: 'bearer'
}

export interface ManagedUser extends UserProfile {
  id: number
}

export interface CreatedUser {
  user: ManagedUser
  password: string
}
