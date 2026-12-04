import { useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError } from './apiClient'
import type { LoginRequest } from './auth'
import './LoginPage.css'

interface LoginPageProps {
  onLogin: (credentials: LoginRequest) => Promise<void>
}

function loginErrorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 0) {
      return 'Unable to connect to NetPulse. Check that the service is running and try again.'
    }
    if (error.status === 401) {
      return 'We could not verify those credentials. Check your username and password and try again.'
    }
    if (error.status === 422) {
      return 'Enter a valid username and password and try again.'
    }
  }

  return 'Sign-in could not be completed. Please try again.'
}

function LoginPage({ onLogin }: LoginPageProps) {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [isPasswordVisible, setIsPasswordVisible] = useState(false)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError(null)
    setIsSubmitting(true)

    try {
      await onLogin({ username: username.trim(), password })
    } catch (cause) {
      setError(loginErrorMessage(cause))
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <main className="login-page">
      <div className="login-glow login-glow-one" aria-hidden="true" />
      <div className="login-glow login-glow-two" aria-hidden="true" />
      <section className="login-shell" aria-labelledby="login-title">
        <div className="login-brand">
          <span className="login-brand-mark" aria-hidden="true">
            <svg viewBox="0 0 28 28" fill="none">
              <path d="M3 15h5l3-8 5 15 3-7h6" />
            </svg>
          </span>
          <span>NetPulse</span>
        </div>

        <div className="login-card">
          <div className="login-card-heading">
            <p className="login-eyebrow">NETWORK OPERATIONS</p>
            <h1 id="login-title">Welcome back</h1>
            <p>Sign in to securely manage your device inventory.</p>
          </div>

          <form className="login-form" onSubmit={handleSubmit}>
            <label className="login-field" htmlFor="login-username">
              <span>Username</span>
              <input
                autoFocus
                autoComplete="username"
                id="login-username"
                name="username"
                value={username}
                onChange={(event) => setUsername(event.target.value)}
                maxLength={64}
                required
              />
            </label>

            <label className="login-field" htmlFor="login-password">
              <span>Password</span>
              <span className="login-password-input">
                <input
                  autoComplete="current-password"
                  id="login-password"
                  name="password"
                  type={isPasswordVisible ? 'text' : 'password'}
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  maxLength={1024}
                  required
                />
                <button
                  className="password-visibility-button"
                  type="button"
                  onClick={() => setIsPasswordVisible((visible) => !visible)}
                  aria-label={isPasswordVisible ? 'Hide password' : 'Show password'}
                  aria-pressed={isPasswordVisible}
                >
                  {isPasswordVisible ? 'Hide' : 'Show'}
                </button>
              </span>
            </label>

            {error && (
              <div className="login-error" role="alert">
                {error}
              </div>
            )}

            <button
              className="login-submit"
              type="submit"
              disabled={isSubmitting || !username.trim() || !password}
            >
              {isSubmitting && <span className="login-spinner" aria-hidden="true" />}
              {isSubmitting ? 'Signing in…' : 'Sign in'}
            </button>
          </form>

          <p className="login-access-note">
            Access is available to accounts provisioned by your NetPulse administrator.
          </p>
        </div>
        <p className="login-footer">Secure access to your network, at a glance.</p>
      </section>
    </main>
  )
}

export default LoginPage
