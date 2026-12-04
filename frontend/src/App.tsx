import { useCallback, useEffect, useRef, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import {
  ApiError,
  DEVICE_TYPES,
  createDevice,
  getDeviceSummary,
  getDevices,
  updateDeviceStatus,
} from './api'
import { AuthProvider } from './AuthProvider'
import { useAuth } from './authContext'
import AnalyticsPanels from './AnalyticsPanels'
import LoginPage from './LoginPage'
import UserManagement from './UserManagement'
import type {
  CreateDevicePayload,
  Device,
  DeviceFilters,
  DeviceSummary,
  DeviceType,
} from './api'
import type { UserProfile } from './auth'
import './App.css'

type RegistrationForm = Omit<CreateDevicePayload, 'device_type'> & {
  device_type: DeviceType | ''
}

type FormErrors = Partial<Record<keyof RegistrationForm, string>>

const EMPTY_FORM: RegistrationForm = {
  device_id: '',
  name: '',
  device_type: '',
  ip_address: '',
}

const EMPTY_SUMMARY: DeviceSummary = {
  total_devices: 0,
  online_count: 0,
  offline_count: 0,
  device_types: [],
}

async function loadDashboardData(
  filters: DeviceFilters,
  signal: AbortSignal,
): Promise<[Device[], DeviceSummary]> {
  return Promise.all([getDevices(filters, signal), getDeviceSummary(signal)])
}

function isValidIPv4(value: string): boolean {
  const octets = value.trim().split('.')

  return (
    octets.length === 4 &&
    octets.every((octet) => {
      if (!/^(0|[1-9]\d{0,2})$/.test(octet)) {
        return false
      }

      return Number(octet) <= 255
    })
  )
}

function getErrorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 403) {
      return "You don't have permission to perform this action."
    }

    if (error.status === 409) {
      return `${error.message}. Use a different device ID.`
    }

    if (error.status === 422) {
      return `Please check the submitted details. ${error.message}`
    }

    return error.message
  }

  if (error instanceof Error) {
    return error.message
  }

  return 'An unexpected error occurred. Please try again.'
}

function DeviceGlyph() {
  return (
    <svg aria-hidden="true" viewBox="0 0 24 24" fill="none">
      <rect x="4" y="5" width="16" height="14" rx="3" />
      <path d="M8 9h8M8 13h.01M12 13h.01M16 13h.01M9 16h6" />
    </svg>
  )
}

function App() {
  return (
    <AuthProvider>
      <AuthenticatedApp />
    </AuthProvider>
  )
}

function AuthenticatedApp() {
  const { user, login, logout } = useAuth()
  const [showUsers, setShowUsers] = useState(false)

  if (!user) {
    return <LoginPage onLogin={login} />
  }

  function handleLogout() {
    setShowUsers(false)
    logout()
  }

  if (showUsers && user.role === 'admin') {
    return (
      <UserManagement
        user={user}
        onBack={() => setShowUsers(false)}
        onLogout={handleLogout}
      />
    )
  }
  return (
    <Dashboard
      key={user.username}
      user={user}
      onLogout={handleLogout}
      onManageUsers={() => setShowUsers(true)}
    />
  )
}

interface DashboardProps {
  user: UserProfile
  onLogout: () => void
  onManageUsers: () => void
}

function Dashboard({ user, onLogout, onManageUsers }: DashboardProps) {
  const [devices, setDevices] = useState<Device[]>([])
  const [summary, setSummary] = useState<DeviceSummary>(EMPTY_SUMMARY)
  const [isLoading, setIsLoading] = useState(true)
  const [filters, setFilters] = useState<DeviceFilters>({})
  const [refreshVersion, setRefreshVersion] = useState(0)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [isFormOpen, setIsFormOpen] = useState(false)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [form, setForm] = useState<RegistrationForm>({ ...EMPTY_FORM })
  const [fieldErrors, setFieldErrors] = useState<FormErrors>({})
  const [submitError, setSubmitError] = useState<string | null>(null)
  const [successMessage, setSuccessMessage] = useState<string | null>(null)
  const [deviceActionError, setDeviceActionError] = useState<string | null>(null)
  const [updatingDeviceId, setUpdatingDeviceId] = useState<string | null>(null)
  const writeControllers = useRef(new Set<AbortController>())
  const canManageDevices = user.role === 'admin'
  const hasFilters = Boolean(filters.search || filters.status || filters.device_type)

  const closeForm = useCallback(() => {
    if (isSubmitting) {
      return
    }
    setIsFormOpen(false)
    setForm({ ...EMPTY_FORM })
    setFieldErrors({})
    setSubmitError(null)
  }, [isSubmitting])

  function refreshDashboard() {
    setIsLoading(true)
    setLoadError(null)
    setRefreshVersion((version) => version + 1)
  }

  function updateFilters(nextFilters: DeviceFilters) {
    setIsLoading(true)
    setLoadError(null)
    setFilters(nextFilters)
  }

  useEffect(() => {
    let active = true
    const controller = new AbortController()
    void loadDashboardData(filters, controller.signal)
      .then(([nextDevices, nextSummary]) => {
        if (active) {
          setDevices(nextDevices)
          setSummary(nextSummary)
        }
      })
      .catch((error: unknown) => {
        if (active) {
          setLoadError(getErrorMessage(error))
        }
      })
      .finally(() => {
        if (active) {
          setIsLoading(false)
        }
      })

    return () => {
      active = false
      controller.abort()
    }
  }, [filters, refreshVersion])

  useEffect(() => () => {
    for (const controller of writeControllers.current) {
      controller.abort()
    }
    writeControllers.current.clear()
  }, [])

  useEffect(() => {
    if (!isFormOpen) {
      return
    }

    function handleEscape(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        closeForm()
      }
    }

    window.addEventListener('keydown', handleEscape)
    return () => window.removeEventListener('keydown', handleEscape)
  }, [closeForm, isFormOpen])

  function openForm() {
    setForm({ ...EMPTY_FORM })
    setFieldErrors({})
    setSubmitError(null)
    setSuccessMessage(null)
    setIsFormOpen(true)
  }

  function updateField<Key extends keyof RegistrationForm>(
    key: Key,
    value: RegistrationForm[Key],
  ) {
    setForm((current) => ({ ...current, [key]: value }))
    setFieldErrors((current) => ({ ...current, [key]: undefined }))
    setSubmitError(null)
  }

  function validateForm(): FormErrors {
    const errors: FormErrors = {}

    if (!form.device_id.trim()) {
      errors.device_id = 'Enter a device ID.'
    }
    if (!form.name.trim()) {
      errors.name = 'Enter a device name.'
    }
    if (!form.device_type) {
      errors.device_type = 'Choose a device type.'
    }
    if (!isValidIPv4(form.ip_address)) {
      errors.ip_address = 'Enter a valid IPv4 address.'
    }

    return errors
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const errors = validateForm()
    setFieldErrors(errors)
    setSubmitError(null)

    if (Object.keys(errors).length > 0 || !form.device_type) {
      return
    }

    const payload: CreateDevicePayload = {
      device_id: form.device_id.trim(),
      name: form.name.trim(),
      device_type: form.device_type,
      ip_address: form.ip_address.trim(),
    }

    setIsSubmitting(true)
    const controller = new AbortController()
    writeControllers.current.add(controller)
    try {
      const registered = await createDevice(payload, controller.signal)
      if (controller.signal.aborted) {
        return
      }
      setSuccessMessage(`${registered.name} was added to your inventory.`)
      setIsFormOpen(false)
      setForm({ ...EMPTY_FORM })
      setFieldErrors({})
      refreshDashboard()
    } catch (error) {
      if (!controller.signal.aborted) {
        setSubmitError(getErrorMessage(error))
      }
    } finally {
      writeControllers.current.delete(controller)
      if (!controller.signal.aborted) {
        setIsSubmitting(false)
      }
    }
  }

  async function handleStatusToggle(device: Device) {
    const status = device.status === 'online' ? 'offline' : 'online'
    const controller = new AbortController()
    writeControllers.current.add(controller)
    setUpdatingDeviceId(device.device_id)
    setDeviceActionError(null)
    setSuccessMessage(null)

    try {
      await updateDeviceStatus(device.device_id, status, controller.signal)
      if (controller.signal.aborted) {
        return
      }
      setSuccessMessage(`${device.name} is now ${status}.`)
      refreshDashboard()
    } catch (error) {
      if (!controller.signal.aborted) {
        setDeviceActionError(getErrorMessage(error))
      }
    } finally {
      writeControllers.current.delete(controller)
      if (!controller.signal.aborted) {
        setUpdatingDeviceId(null)
      }
    }
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <a className="brand" href="/" aria-label="NetPulse dashboard">
          <span className="brand-mark" aria-hidden="true">
            <svg viewBox="0 0 28 28" fill="none">
              <path d="M3 15h5l3-8 5 15 3-7h6" />
            </svg>
          </span>
          <span className="brand-name">NetPulse</span>
        </a>
        <div className="topbar-caption">
          <span className="connection-dot" aria-hidden="true" />
          Device management
        </div>
        <div className="topbar-actions">
          {canManageDevices && (
            <button className="logout-button" onClick={onManageUsers}>
              Manage users
            </button>
          )}
          <div className="profile-identity">
            <strong title={user.username}>{user.username}</strong>
            <span className={`role-badge role-badge-${user.role}`}>{user.role}</span>
          </div>
          <button className="logout-button" onClick={onLogout}>
            Log out
          </button>
        </div>
      </header>

      <main className="dashboard">
        <section className="page-heading">
          <div>
            <p className="eyebrow">NETWORK OVERVIEW</p>
            <h1>Your devices</h1>
            <p className="page-description">
              Keep track of every device connected to your network.
            </p>
          </div>
          {canManageDevices && (
            <button className="button button-primary add-device-button" onClick={openForm}>
              <span aria-hidden="true">+</span>
              Add device
            </button>
          )}
        </section>

        {successMessage && (
          <div className="feedback feedback-success" role="status">
            <span className="feedback-icon" aria-hidden="true">✓</span>
            {successMessage}
            <button
              className="feedback-dismiss"
              onClick={() => setSuccessMessage(null)}
              aria-label="Dismiss success message"
            >
              ×
            </button>
          </div>
        )}

        {loadError && (
          <div className="feedback feedback-error" role="alert">
            <span>{loadError}</span>
            <button
              className="button button-subtle"
              onClick={refreshDashboard}
            >
              Retry
            </button>
          </div>
        )}

        {deviceActionError && (
          <div className="feedback feedback-error" role="alert">
            <span>{deviceActionError}</span>
            <button
              className="feedback-dismiss"
              onClick={() => setDeviceActionError(null)}
              aria-label="Dismiss permission message"
            >
              ×
            </button>
          </div>
        )}

        <section className="summary-grid" aria-label="Device summary">
          <SummaryCard
            label="Total devices"
            value={summary.total_devices}
            tone="total"
            icon={<DeviceGlyph />}
          />
          <SummaryCard
            label="Online"
            value={summary.online_count}
            tone="online"
            icon={<span className="status-icon status-icon-online" />}
          />
          <SummaryCard
            label="Offline"
            value={summary.offline_count}
            tone="offline"
            icon={<span className="status-icon status-icon-offline" />}
          />
        </section>

        <section className="inventory-panel" aria-labelledby="inventory-title">
          <div className="inventory-heading">
            <div>
              <div className="inventory-title-row">
                <h2 id="inventory-title">Device inventory</h2>
                <span className="count-badge">{isLoading || loadError ? '—' : devices.length}</span>
              </div>
              <p className="section-description">
                {hasFilters
                  ? 'Devices matching your search and filters.'
                  : 'All registered devices in your network.'}
              </p>
            </div>
            {isLoading && (
              <span className="refreshing-label" role="status">
                Updating…
              </span>
            )}
          </div>

          <div className="inventory-filters">
            <label className="form-field inventory-search" htmlFor="device-search">
              <span>Search devices</span>
              <input
                id="device-search"
                type="search"
                placeholder="Search by name, device ID, or IP"
                value={filters.search ?? ''}
                onChange={(event) => updateFilters({ ...filters, search: event.target.value })}
              />
            </label>
            <label className="form-field" htmlFor="status-filter">
              <span>Status</span>
              <select
                id="status-filter"
                value={filters.status ?? ''}
                onChange={(event) => {
                  const value = event.target.value
                  if (value === '' || value === 'online' || value === 'offline') {
                    updateFilters({ ...filters, status: value || undefined })
                  }
                }}
              >
                <option value="">All statuses</option>
                <option value="online">Online</option>
                <option value="offline">Offline</option>
              </select>
            </label>
            <label className="form-field" htmlFor="type-filter">
              <span>Device type</span>
              <select
                id="type-filter"
                value={filters.device_type ?? ''}
                onChange={(event) => {
                  const value = event.target.value
                  if (value === '' || value === 'router' || value === 'switch' || value === 'server') {
                    updateFilters({ ...filters, device_type: value || undefined })
                  }
                }}
              >
                <option value="">All types</option>
                <option value="router">Router</option>
                <option value="switch">Switch</option>
                <option value="server">Server</option>
              </select>
            </label>
            <button
              className="button button-subtle"
              onClick={() => updateFilters({})}
              disabled={!hasFilters}
            >
              Clear filters
            </button>
          </div>

          <div
            className={`inventory-column-labels${canManageDevices ? ' inventory-column-labels-admin' : ''}`}
            aria-hidden="true"
          >
            <span>DEVICE</span>
            <span>TYPE</span>
            <span>IP ADDRESS</span>
            <span>STATUS</span>
            {canManageDevices && <span>ACTION</span>}
          </div>

          {isLoading ? (
            <div className="inventory-message" role="status">
              <span className="spinner" aria-hidden="true" />
              Loading your devices…
            </div>
          ) : loadError ? (
            <div className="inventory-message">
              Unable to load inventory. Use Retry above to try again.
            </div>
          ) : devices.length === 0 ? (
            <div className="empty-state">
              <div className="empty-icon">
                <DeviceGlyph />
              </div>
              <h3>{hasFilters ? 'No matching devices' : 'No devices yet'}</h3>
              <p>
                {hasFilters
                  ? 'Try another search or clear your filters to see all devices.'
                  : canManageDevices
                    ? 'Add your first device to start building your inventory.'
                    : 'Ask a NetPulse administrator to add devices to the inventory.'}
              </p>
              {(hasFilters || canManageDevices) && (
                <button
                  className="button button-secondary"
                  onClick={hasFilters ? () => updateFilters({}) : openForm}
                >
                  {hasFilters ? 'Clear filters' : 'Add your first device'}
                </button>
              )}
            </div>
          ) : (
            <div className="device-list">
              {devices.map((device) => (
                <DeviceRow
                  key={device.device_id}
                  device={device}
                  canManage={canManageDevices}
                  isUpdating={updatingDeviceId === device.device_id}
                  isBusy={updatingDeviceId !== null}
                  onStatusToggle={handleStatusToggle}
                />
              ))}
            </div>
          )}
        </section>

        <AnalyticsPanels key={refreshVersion} />

        <footer className="dashboard-footer">
          NetPulse <span aria-hidden="true">·</span> Network device management
        </footer>
      </main>

      {isFormOpen && (
        <div
          className="dialog-backdrop"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) {
              closeForm()
            }
          }}
        >
          <section
            className="registration-dialog"
            role="dialog"
            aria-modal="true"
            aria-labelledby="registration-title"
            aria-describedby="registration-description"
          >
            <div className="dialog-heading">
              <div>
                <p className="eyebrow">DEVICE INVENTORY</p>
                <h2 id="registration-title">Add a device</h2>
                <p id="registration-description">
                  Enter the details for the device you want to monitor.
                </p>
              </div>
              <button
                className="icon-button"
                type="button"
                onClick={closeForm}
                disabled={isSubmitting}
                aria-label="Close registration form"
              >
                ×
              </button>
            </div>

            <form className="registration-form" onSubmit={handleSubmit} noValidate>
              <label className="form-field" htmlFor="device-id">
                <span>Device ID <span className="required-mark">*</span></span>
                <input
                  autoFocus
                  id="device-id"
                  name="device_id"
                  value={form.device_id}
                  onChange={(event) => updateField('device_id', event.target.value)}
                  placeholder="e.g. router-01"
                  autoComplete="off"
                  aria-invalid={Boolean(fieldErrors.device_id)}
                  aria-describedby={fieldErrors.device_id ? 'device-id-error' : undefined}
                  required
                />
                {fieldErrors.device_id && (
                  <span className="field-error" id="device-id-error">
                    {fieldErrors.device_id}
                  </span>
                )}
              </label>

              <label className="form-field" htmlFor="device-name">
                <span>Device name <span className="required-mark">*</span></span>
                <input
                  id="device-name"
                  name="name"
                  value={form.name}
                  onChange={(event) => updateField('name', event.target.value)}
                  placeholder="e.g. Main office router"
                  autoComplete="off"
                  aria-invalid={Boolean(fieldErrors.name)}
                  aria-describedby={fieldErrors.name ? 'device-name-error' : undefined}
                  required
                />
                {fieldErrors.name && (
                  <span className="field-error" id="device-name-error">
                    {fieldErrors.name}
                  </span>
                )}
              </label>

              <label className="form-field" htmlFor="device-type">
                <span>Device type <span className="required-mark">*</span></span>
                <select
                  id="device-type"
                  name="device_type"
                  value={form.device_type}
                  onChange={(event) => {
                    const value = event.target.value
                    if (
                      value === '' ||
                      value === 'router' ||
                      value === 'switch' ||
                      value === 'server'
                    ) {
                      updateField('device_type', value)
                    }
                  }}
                  aria-invalid={Boolean(fieldErrors.device_type)}
                  aria-describedby={fieldErrors.device_type ? 'device-type-error' : undefined}
                  required
                >
                  <option value="">Choose a type</option>
                  {DEVICE_TYPES.map((type) => (
                    <option key={type} value={type}>
                      {type[0].toUpperCase() + type.slice(1)}
                    </option>
                  ))}
                </select>
                {fieldErrors.device_type && (
                  <span className="field-error" id="device-type-error">
                    {fieldErrors.device_type}
                  </span>
                )}
              </label>

              <label className="form-field" htmlFor="device-ip">
                <span>IPv4 address <span className="required-mark">*</span></span>
                <input
                  id="device-ip"
                  name="ip_address"
                  value={form.ip_address}
                  onChange={(event) => updateField('ip_address', event.target.value)}
                  placeholder="e.g. 192.168.1.10"
                  inputMode="decimal"
                  autoComplete="off"
                  aria-invalid={Boolean(fieldErrors.ip_address)}
                  aria-describedby={fieldErrors.ip_address ? 'device-ip-error' : 'device-ip-hint'}
                  required
                />
                {fieldErrors.ip_address ? (
                  <span className="field-error" id="device-ip-error">
                    {fieldErrors.ip_address}
                  </span>
                ) : (
                  <span className="field-hint" id="device-ip-hint">
                    Enter a valid IPv4 address.
                  </span>
                )}
              </label>

              <p className="form-note">
                New devices are registered with an online status.
              </p>

              {submitError && (
                <div className="feedback feedback-error form-feedback" role="alert">
                  {submitError}
                </div>
              )}

              <div className="form-actions">
                <button
                  className="button button-subtle"
                  type="button"
                  onClick={closeForm}
                  disabled={isSubmitting}
                >
                  Cancel
                </button>
                <button
                  className="button button-primary"
                  type="submit"
                  disabled={isSubmitting}
                >
                  {isSubmitting && <span className="button-spinner" aria-hidden="true" />}
                  {isSubmitting ? 'Adding device…' : 'Add device'}
                </button>
              </div>
            </form>
          </section>
        </div>
      )}
    </div>
  )
}

interface SummaryCardProps {
  label: string
  value: number
  tone: 'total' | 'online' | 'offline'
  icon: ReactNode
}

function SummaryCard({ label, value, tone, icon }: SummaryCardProps) {
  return (
    <article className={`summary-card summary-card-${tone}`}>
      <div className="summary-card-top">
        <span className="summary-icon">{icon}</span>
        {tone === 'total' && <span className="summary-caption">Tracked</span>}
      </div>
      <p className="summary-value">{value}</p>
      <p className="summary-label">{label}</p>
    </article>
  )
}

interface DeviceRowProps {
  device: Device
  canManage: boolean
  isUpdating: boolean
  isBusy: boolean
  onStatusToggle: (device: Device) => void
}

function DeviceRow({
  device,
  canManage,
  isUpdating,
  isBusy,
  onStatusToggle,
}: DeviceRowProps) {
  return (
    <article className={`device-row${canManage ? ' device-row-admin' : ''}`}>
      <div className="device-name-cell">
        <span className="device-row-icon">
          <DeviceGlyph />
        </span>
        <span className="device-name-content">
          <strong>{device.name}</strong>
          <span className="device-id">{device.device_id}</span>
        </span>
      </div>
      <span className="device-type-cell">
        <span className={`type-dot type-dot-${device.device_type}`} />
        {device.device_type}
      </span>
      <span className="device-ip-cell">{device.ip_address}</span>
      <span className={`device-status status-${device.status}`}>
        <span className="status-dot" />
        {device.status}
      </span>
      {canManage && (
        <button
          className="button button-subtle status-action"
          type="button"
          onClick={() => onStatusToggle(device)}
          disabled={isBusy}
          aria-label={`${device.status === 'online' ? 'Set offline' : 'Set online'} ${device.name}`}
        >
          {isUpdating ? 'Updating…' : device.status === 'online' ? 'Set offline' : 'Set online'}
        </button>
      )}
    </article>
  )
}

export default App
