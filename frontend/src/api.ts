import { apiClient } from './apiClient'
import type {
  CreatedUser,
  LoginRequest,
  ManagedUser,
  TokenResponse,
  UserProfile,
  UserRole,
} from './auth'

export type DeviceType = 'router' | 'switch' | 'server'
export type DeviceStatus = 'online' | 'offline'

export const DEVICE_TYPES: DeviceType[] = ['router', 'switch', 'server']

export interface Device {
  device_id: string
  name: string
  device_type: DeviceType
  ip_address: string
  status: DeviceStatus
}

export interface DeviceSummary {
  total_devices: number
  online_count: number
  offline_count: number
  device_types: DeviceType[]
}

export interface DeviceGroupCount {
  device_type: DeviceType
  status: DeviceStatus
  count: number
}

export interface DeviceAlertCount {
  device_id: string
  name: string
  alert_count: number
}

export interface AnalyticsAlert {
  id: number
  device_id: string
  message: string
  timestamp: string
}

export interface DeviceAnalytics {
  total_devices: number
  online_count: number
  offline_count: number
  devices_by_type: Record<DeviceType, number>
  devices_by_type_and_status: DeviceGroupCount[]
  total_alerts: number
  alert_counts_per_device: DeviceAlertCount[]
  repeated_alert_devices: DeviceAlertCount[]
  latest_alerts: AnalyticsAlert[]
}

export interface CreateDevicePayload {
  device_id: string
  name: string
  device_type: DeviceType
  ip_address: string
}

export interface DeviceFilters {
  search?: string
  status?: DeviceStatus
  device_type?: DeviceType
}

export function loginRequest(credentials: LoginRequest): Promise<TokenResponse> {
  return apiClient.request<TokenResponse>(
    '/auth/login',
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(credentials),
    },
    { authenticated: false },
  )
}

export function getCurrentUser(): Promise<UserProfile> {
  return apiClient.request<UserProfile>('/auth/me')
}

export function getUsers(signal?: AbortSignal): Promise<ManagedUser[]> {
  return apiClient.request<ManagedUser[]>('/users', {}, { signal })
}

export function createUser(
  username: string,
  role: UserRole,
  signal?: AbortSignal,
): Promise<CreatedUser> {
  return apiClient.request<CreatedUser>(
    '/users',
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, role }),
    },
    { signal },
  )
}

export function updateUserRole(
  userId: number,
  role: UserRole,
  signal?: AbortSignal,
): Promise<ManagedUser> {
  return apiClient.request<ManagedUser>(
    `/users/${userId}/role`,
    {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ role }),
    },
    { signal },
  )
}

export function deleteUser(
  userId: number,
  signal?: AbortSignal,
): Promise<{ detail: string }> {
  return apiClient.request<{ detail: string }>(
    `/users/${userId}`,
    { method: 'DELETE' },
    { signal },
  )
}

export function getDevices(
  filters: DeviceFilters = {},
  signal?: AbortSignal,
): Promise<Device[]> {
  const params = new URLSearchParams()
  if (filters.search) params.set('search', filters.search)
  if (filters.status) params.set('status', filters.status)
  if (filters.device_type) params.set('device_type', filters.device_type)
  const query = params.toString()
  return apiClient.request<Device[]>(
    `/devices${query ? `?${query}` : ''}`,
    {},
    { signal },
  )
}

export function getDeviceSummary(signal?: AbortSignal): Promise<DeviceSummary> {
  return apiClient.request<DeviceSummary>('/devices/summary', {}, { signal })
}

export function getDeviceAnalytics(signal?: AbortSignal): Promise<DeviceAnalytics> {
  return apiClient.request<DeviceAnalytics>('/analytics/devices', {}, { signal })
}

export function createDevice(
  payload: CreateDevicePayload,
  signal?: AbortSignal,
): Promise<Device> {
  return apiClient.request<Device>(
    '/devices',
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    },
    { signal },
  )
}

export function updateDeviceStatus(
  deviceId: string,
  status: DeviceStatus,
  signal?: AbortSignal,
): Promise<Device> {
  return apiClient.request<Device>(
    `/devices/${encodeURIComponent(deviceId)}/status`,
    {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ status }),
    },
    { signal },
  )
}

export { ApiError } from './apiClient'
