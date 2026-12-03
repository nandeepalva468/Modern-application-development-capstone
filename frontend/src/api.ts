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

const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'
).replace(/\/+$/, '')

export class ApiError extends Error {
  readonly status: number

  constructor(
    message: string,
    status: number,
  ) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

function describeError(payload: unknown, status: number): string {
  if (typeof payload === 'object' && payload !== null && 'detail' in payload) {
    const detail = payload.detail
    if (typeof detail === 'string') {
      return detail
    }

    if (Array.isArray(detail)) {
      const messages = detail.flatMap((entry: unknown) => {
        if (
          typeof entry !== 'object' ||
          entry === null ||
          !('msg' in entry) ||
          typeof entry.msg !== 'string'
        ) {
          return []
        }

        const location =
          'loc' in entry && Array.isArray(entry.loc)
            ? entry.loc.slice(1).map(String).join(' → ')
            : ''
        return [location ? `${location}: ${entry.msg}` : entry.msg]
      })

      if (messages.length > 0) {
        return messages.join('; ')
      }
    }
  }

  return `The API request failed (HTTP ${status}). Please try again.`
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(`${API_BASE_URL}${path}`, init)
  } catch (error) {
    if (error instanceof TypeError) {
      throw new ApiError(
        `Could not connect to NetPulse at ${API_BASE_URL}. Check that the backend is running.`,
        0,
      )
    }
    throw error
  }

  if (!response.ok) {
    let payload: unknown
    try {
      payload = await response.json()
    } catch (error) {
      if (!(error instanceof SyntaxError)) {
        throw error
      }
      throw new ApiError(
        `The API returned an error (HTTP ${response.status}). Please try again.`,
        response.status,
      )
    }
    throw new ApiError(describeError(payload, response.status), response.status)
  }

  return response.json() as Promise<T>
}

export function getDevices(filters: DeviceFilters = {}): Promise<Device[]> {
  const params = new URLSearchParams()
  if (filters.search) params.set('search', filters.search)
  if (filters.status) params.set('status', filters.status)
  if (filters.device_type) params.set('device_type', filters.device_type)
  const query = params.toString()
  return request<Device[]>(`/devices${query ? `?${query}` : ''}`)
}

export function getDeviceSummary(): Promise<DeviceSummary> {
  return request<DeviceSummary>('/devices/summary')
}

export function getDeviceAnalytics(): Promise<DeviceAnalytics> {
  return request<DeviceAnalytics>('/analytics/devices')
}

export function createDevice(payload: CreateDevicePayload): Promise<Device> {
  return request<Device>('/devices', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
}
