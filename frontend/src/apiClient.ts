const configuredApiUrl = new URL(
  import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000',
)

if (configuredApiUrl.username || configuredApiUrl.password) {
  throw new Error('VITE_API_BASE_URL must not contain credentials.')
}

const API_ORIGIN = configuredApiUrl.origin
const API_BASE_PATH = configuredApiUrl.pathname.replace(/\/+$/, '')
const API_BASE_URL = `${API_ORIGIN}${API_BASE_PATH}`

export class ApiError extends Error {
  readonly status: number

  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

interface RequestOptions {
  authenticated?: boolean
  signal?: AbortSignal
}

function resolveEndpoint(path: string): URL {
  const endpoint = new URL(path.replace(/^\/+/, ''), `${API_BASE_URL}/`)
  const expectedPathPrefix = API_BASE_PATH ? `${API_BASE_PATH}/` : '/'

  if (
    endpoint.origin !== API_ORIGIN ||
    !endpoint.pathname.startsWith(expectedPathPrefix)
  ) {
    throw new Error('API requests must target the configured backend.')
  }

  return endpoint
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

class ApiClient {
  private accessToken: string | null = null
  private readonly activeRequests = new Set<AbortController>()
  private unauthorizedHandler: (() => void) | null = null

  setAccessToken(token: string): void {
    this.accessToken = token
  }

  setUnauthorizedHandler(handler: (() => void) | null): void {
    this.unauthorizedHandler = handler
  }

  clearSession(): void {
    this.accessToken = null
    for (const controller of this.activeRequests) {
      controller.abort()
    }
    this.activeRequests.clear()
  }

  async request<T>(
    path: string,
    init: RequestInit = {},
    options: RequestOptions = {},
  ): Promise<T> {
    const endpoint = resolveEndpoint(path)
    const controller = new AbortController()
    const externalSignal = options.signal ?? init.signal
    const abortFromExternalSignal = () => controller.abort()

    if (externalSignal?.aborted) {
      controller.abort()
    } else {
      externalSignal?.addEventListener('abort', abortFromExternalSignal, { once: true })
    }

    this.activeRequests.add(controller)
    const headers = new Headers(init.headers)
    const authenticated = options.authenticated ?? true
    if (
      authenticated &&
      this.accessToken &&
      endpoint.origin === API_ORIGIN
    ) {
      headers.set('Authorization', `Bearer ${this.accessToken}`)
    }

    try {
      let response: Response
      try {
        response = await fetch(endpoint, {
          ...init,
          headers,
          signal: controller.signal,
        })
      } catch (error) {
        if (error instanceof TypeError && !controller.signal.aborted) {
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
        }

        const apiError = new ApiError(
          describeError(payload, response.status),
          response.status,
        )
        if (response.status === 401 && authenticated) {
          this.unauthorizedHandler?.()
        }
        throw apiError
      }

      return response.json() as Promise<T>
    } finally {
      externalSignal?.removeEventListener('abort', abortFromExternalSignal)
      this.activeRequests.delete(controller)
    }
  }
}

export const apiClient = new ApiClient()
