import { useEffect, useState } from 'react'
import { ApiError, DEVICE_TYPES, getDeviceAnalytics } from './api'
import type { DeviceAnalytics } from './api'
import './AnalyticsPanels.css'

function alertDateTime(timestamp: string): string {
  return /(?:Z|[+-]\d{2}:\d{2})$/i.test(timestamp) ? timestamp : `${timestamp}Z`
}

function AnalyticsPanels() {
  const [analytics, setAnalytics] = useState<DeviceAnalytics | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [retryVersion, setRetryVersion] = useState(0)

  useEffect(() => {
    let active = true
    const controller = new AbortController()
    void getDeviceAnalytics(controller.signal)
      .then((data) => {
        if (active) setAnalytics(data)
      })
      .catch((cause: unknown) => {
        if (active && !controller.signal.aborted) {
          setError(
            cause instanceof ApiError && cause.status === 403
              ? "You don't have permission to view analytics."
              : cause instanceof Error
                ? cause.message
                : 'Unable to load analytics. Please retry.',
          )
        }
      })
      .finally(() => {
        if (active) setIsLoading(false)
      })
    return () => {
      active = false
      controller.abort()
    }
  }, [retryVersion])

  function retry() {
    setIsLoading(true)
    setError(null)
    setRetryVersion((version) => version + 1)
  }

  if (isLoading) {
    return (
      <section className="analytics-panel analytics-section" aria-label="Device and alert analytics">
        <div className="inventory-message" role="status">
          <span className="spinner" aria-hidden="true" />
          Loading analytics…
        </div>
      </section>
    )
  }

  if (error || !analytics) {
    return (
      <section className="analytics-panel analytics-section" aria-label="Device and alert analytics">
        <div className="analytics-heading">
          <h2>Device and alert analytics</h2>
        </div>
        <div className="feedback feedback-error analytics-error" role="alert">
          <span>{error ?? 'No analytics response received. Please retry.'}</span>
          <button className="button button-subtle" onClick={retry}>Retry analytics</button>
        </div>
      </section>
    )
  }

  const maxDevices = Math.max(1, ...Object.values(analytics.devices_by_type))

  return (
    <div className="analytics-section">
      <section className="analytics-panel" aria-labelledby="device-analytics-title">
        <div className="analytics-heading">
          <div>
            <h2 id="device-analytics-title">Device analytics</h2>
            <p className="section-description">Online and offline devices by type across your full inventory.</p>
          </div>
          <div className="analytics-legend" aria-label="Chart legend">
            <span><i className="legend-online" aria-hidden="true" />Online</span>
            <span><i className="legend-offline" aria-hidden="true" />Offline</span>
          </div>
        </div>
        {analytics.total_devices === 0 ? (
          <p className="analytics-empty">No device data yet. Register a device to see its analytics.</p>
        ) : (
          <div className="device-chart">
            {DEVICE_TYPES.map((type) => {
              const online = analytics.devices_by_type_and_status.find(
                (group) => group.device_type === type && group.status === 'online',
              )?.count ?? 0
              const offline = analytics.devices_by_type_and_status.find(
                (group) => group.device_type === type && group.status === 'offline',
              )?.count ?? 0
              return (
                <div className="chart-row" key={type}>
                  <div className="chart-row-label">
                    <span className="chart-device-type">{type}</span>
                    <span>{analytics.devices_by_type[type]} total</span>
                  </div>
                  <div
                    className="chart-track"
                    role="img"
                    aria-label={`${type}: ${online} online, ${offline} offline`}
                  >
                    <span className="chart-online" style={{ width: `${online / maxDevices * 100}%` }} />
                    <span className="chart-offline" style={{ width: `${offline / maxDevices * 100}%` }} />
                  </div>
                  <div className="chart-row-counts">
                    <span>{online} online</span>
                    <span>{offline} offline</span>
                  </div>
                </div>
              )
            })}
          </div>
        )}
      </section>

      <section className="analytics-panel alert-analytics" aria-labelledby="alert-analytics-title">
        <div className="analytics-heading">
          <div>
            <h2 id="alert-analytics-title">Alert analytics</h2>
            <p className="section-description">Alert history and devices with recurring alerts.</p>
          </div>
        </div>
        <dl className="alert-metrics">
          <div>
            <dt>Total alerts</dt>
            <dd>{analytics.total_alerts}</dd>
          </div>
          <div>
            <dt>Repeated-alert devices</dt>
            <dd>{analytics.repeated_alert_devices.length}</dd>
          </div>
        </dl>

        <div className="alert-details">
          <section aria-labelledby="repeated-alerts-title">
            <h3 id="repeated-alerts-title">Repeated alerts</h3>
            <p className="section-description">Devices with two or more alerts.</p>
            {analytics.repeated_alert_devices.length === 0 ? (
              <p className="analytics-empty">No repeated-alert devices.</p>
            ) : (
              <div className="repeated-alerts-table">
                <table aria-labelledby="repeated-alerts-title">
                  <thead>
                    <tr><th scope="col">Device</th><th scope="col">Alerts</th></tr>
                  </thead>
                  <tbody>
                    {analytics.repeated_alert_devices.map((device) => (
                      <tr key={device.device_id}>
                        <th scope="row">
                          <strong>{device.name}</strong>
                          <span>{device.device_id}</span>
                        </th>
                        <td>{device.alert_count}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
          <section aria-labelledby="latest-alerts-title">
            <h3 id="latest-alerts-title">Latest alerts</h3>
            <p className="section-description">The most recent alert for each device with alerts.</p>
            {analytics.latest_alerts.length === 0 ? (
              <p className="analytics-empty">No latest alerts to display.</p>
            ) : (
              <div className="latest-alert-list">
                {analytics.latest_alerts.map((alert) => (
                  <article className="latest-alert-card" key={alert.id}>
                    <h4>{alert.device_id}</h4>
                    <p>{alert.message}</p>
                    <time dateTime={alertDateTime(alert.timestamp)} title={alert.timestamp}>
                      {new Date(alertDateTime(alert.timestamp)).toLocaleString(undefined, {
                        year: 'numeric',
                        month: 'short',
                        day: 'numeric',
                        hour: '2-digit',
                        minute: '2-digit',
                        second: '2-digit',
                        timeZoneName: 'short',
                      })}
                    </time>
                  </article>
                ))}
              </div>
            )}
          </section>
        </div>
      </section>
    </div>
  )
}

export default AnalyticsPanels
