import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError, createUser, deleteUser, getUsers, updateUserRole } from './api'
import type { CreatedUser, ManagedUser, UserProfile, UserRole } from './auth'
import './UserManagement.css'

interface UserManagementProps {
  user: UserProfile
  onBack: () => void
  onLogout: () => void
}

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 403) return "You don't have permission to manage users."
    if (error.status === 422) return 'Check the username and role, then try again.'
    return error.message
  }
  return 'The request could not be completed. Please try again.'
}

function UserManagement({ user, onBack, onLogout }: UserManagementProps) {
  const [users, setUsers] = useState<ManagedUser[]>([])
  const [username, setUsername] = useState('')
  const [role, setRole] = useState<UserRole>('viewer')
  const [created, setCreated] = useState<CreatedUser | null>(null)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [message, setMessage] = useState<string | null>(null)
  const [reloadVersion, setReloadVersion] = useState(0)
  const writes = useRef(new Set<AbortController>())

  useEffect(() => {
    const controller = new AbortController()
    void getUsers(controller.signal)
      .then((result) => {
        if (!controller.signal.aborted) setUsers(result)
      })
      .catch((cause: unknown) => {
        if (!controller.signal.aborted) setError(errorMessage(cause))
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false)
      })
    return () => controller.abort()
  }, [reloadVersion])

  useEffect(() => () => {
    for (const controller of writes.current) controller.abort()
    writes.current.clear()
  }, [])

  async function handleCreate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy || created || !username.trim()) return
    const controller = new AbortController()
    writes.current.add(controller)
    setBusy(true)
    setError(null)
    setMessage(null)
    try {
      const result = await createUser(username.trim(), role, controller.signal)
      if (controller.signal.aborted) return
      setCreated(result)
      setUsername('')
      setRole('viewer')
      setUsers((current) => [...current, result.user].sort((a, b) => a.username.localeCompare(b.username)))
    } catch (cause) {
      if (!controller.signal.aborted) setError(errorMessage(cause))
    } finally {
      writes.current.delete(controller)
      if (!controller.signal.aborted) setBusy(false)
    }
  }

  async function handleRoleChange(target: ManagedUser, nextRole: UserRole) {
    if (busy || target.role === nextRole) return
    const controller = new AbortController()
    writes.current.add(controller)
    setBusy(true)
    setError(null)
    setMessage(null)
    try {
      const updated = await updateUserRole(target.id, nextRole, controller.signal)
      if (controller.signal.aborted) return
      setUsers((current) => current.map((item) => item.id === updated.id ? updated : item))
      setMessage(`${updated.username}'s role is now ${updated.role}.`)
    } catch (cause) {
      if (!controller.signal.aborted) setError(errorMessage(cause))
    } finally {
      writes.current.delete(controller)
      if (!controller.signal.aborted) setBusy(false)
    }
  }

  async function handleDelete(target: ManagedUser) {
    if (
      busy ||
      target.username === user.username ||
      !window.confirm(`Permanently delete ${target.username}? This cannot be undone.`)
    ) return
    const controller = new AbortController()
    writes.current.add(controller)
    setBusy(true)
    setError(null)
    setMessage(null)
    try {
      await deleteUser(target.id, controller.signal)
      if (controller.signal.aborted) return
      setUsers((current) => current.filter((item) => item.id !== target.id))
      setCreated((current) => current?.user.id === target.id ? null : current)
      setMessage(`${target.username} was deleted.`)
    } catch (cause) {
      if (!controller.signal.aborted) setError(errorMessage(cause))
    } finally {
      writes.current.delete(controller)
      if (!controller.signal.aborted) setBusy(false)
    }
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <span className="brand"><span className="brand-name">NetPulse</span></span>
        <div className="topbar-actions">
          <div className="profile-identity">
            <strong title={user.username}>{user.username}</strong>
            <span className="role-badge role-badge-admin">admin</span>
          </div>
          <button className="logout-button" onClick={onLogout}>Log out</button>
        </div>
      </header>
      <main className="dashboard users-page">
        <button className="button button-subtle users-back" onClick={onBack}>
          ← Back to dashboard
        </button>
        <div className="page-heading">
          <div>
            <p className="eyebrow">ADMIN CONTROLS</p>
            <h1>User management</h1>
            <p className="page-description">Create accounts and manage access to NetPulse.</p>
          </div>
        </div>

        {error && <div className="feedback feedback-error" role="alert">{error}</div>}
        {message && <div className="feedback feedback-success" role="status">{message}</div>}

        {created && (
          <section className="users-password" aria-labelledby="created-user-title" role="status">
            <h2 id="created-user-title">Account created</h2>
            <p>
              Share this password securely with <strong>{created.user.username}</strong>.
              It will not be shown again after you dismiss this message or leave this page.
            </p>
            <code className="users-password-value">{created.password}</code>
            <button className="button button-secondary" onClick={() => setCreated(null)}>
              I have saved the password
            </button>
          </section>
        )}

        <section className="users-card" aria-labelledby="create-user-title">
          <h2 id="create-user-title">Create user</h2>
          <p className="section-description">
            A secure initial password will be generated. Viewers can read data; admins can manage devices and users.
          </p>
          <form className="users-create-form" onSubmit={handleCreate}>
            <label className="form-field" htmlFor="new-username">
              <span>Username</span>
              <input
                id="new-username"
                name="username"
                value={username}
                onChange={(event) => setUsername(event.target.value)}
                maxLength={64}
                autoComplete="off"
                required
              />
            </label>
            <label className="form-field" htmlFor="new-user-role">
              <span>Permission</span>
              <select
                id="new-user-role"
                value={role}
                onChange={(event) => {
                  if (event.target.value === 'admin' || event.target.value === 'viewer') {
                    setRole(event.target.value)
                  }
                }}
              >
                <option value="viewer">Viewer — read only</option>
                <option value="admin">Admin — manage devices and users</option>
              </select>
            </label>
            <button className="button button-primary" type="submit" disabled={busy || !!created || !username.trim()}>
              {busy ? 'Working…' : 'Create user'}
            </button>
          </form>
        </section>

        <section className="users-card" aria-labelledby="users-list-title">
          <h2 id="users-list-title">Existing users</h2>
          <p className="section-description">
            Role changes and deletions apply on the user’s next request. You cannot change your own admin role or delete your own account.
          </p>
          {loading ? (
            <div className="users-list-message" role="status">Loading users…</div>
          ) : error && users.length === 0 ? (
            <div className="users-list-message">
              <button
                className="button button-subtle"
                onClick={() => {
                  setError(null)
                  setLoading(true)
                  setReloadVersion((version) => version + 1)
                }}
              >
                Retry
              </button>
            </div>
          ) : (
            <div className="users-table-wrap">
              <table className="users-table">
                <thead>
                  <tr><th scope="col">Username</th><th scope="col">Account</th><th scope="col">Permission</th><th scope="col">Action</th></tr>
                </thead>
                <tbody>
                  {users.map((item) => (
                    <tr key={item.id}>
                      <th scope="row">{item.username}{item.username === user.username && ' (you)'}</th>
                      <td>{item.is_active ? 'Active' : 'Inactive'}</td>
                      <td>
                        <select
                          aria-label={`Permission for ${item.username}`}
                          value={item.role}
                          disabled={busy || item.username === user.username}
                          onChange={(event) => {
                            const value = event.target.value
                            if (value === 'admin' || value === 'viewer') {
                              void handleRoleChange(item, value)
                            }
                          }}
                        >
                          <option value="viewer">Viewer</option>
                          <option value="admin">Admin</option>
                        </select>
                      </td>
                      <td>
                        <button
                          className="button users-delete-button"
                          type="button"
                          aria-label={`Delete ${item.username}`}
                          disabled={busy || item.username === user.username}
                          onClick={() => void handleDelete(item)}
                        >
                          Delete
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </main>
    </div>
  )
}

export default UserManagement
