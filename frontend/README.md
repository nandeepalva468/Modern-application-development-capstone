# NetPulse dashboard

React dashboard for the NetPulse FastAPI service.

## Run locally

```bash
npm install
npm run dev
```

The Vite server runs at `http://localhost:5173`. The dashboard uses the API at
`http://127.0.0.1:8000` by default. To use another API URL, set
`VITE_API_BASE_URL` in a local `.env` file.

The dashboard loads `GET /devices` and `GET /devices/summary`. Device
registration submits `device_id`, `name`, `device_type`, and `ip_address` to
`POST /devices`; the API defaults new devices to `online`.

Inventory search and the Status / Device Type selectors send optional `search`,
`status`, and `device_type` query parameters to `GET /devices`. Filtering happens
on the backend; search supports case-insensitive partial matches on name, device
ID, and IPv4 address (including the backend's SQL LIKE wildcard behavior).
Clear filters restores the full list. Summary cards always use the unfiltered
`GET /devices/summary` response. Registration refreshes the current filtered
inventory and the full summary without clearing the selected filters.

## Validation

```bash
npm run build
npm run lint
```

With the backend running:

1. Search for a known name, device ID, or part of an IP address.
2. Select Online/Offline and Router/Switch/Server, individually and together.
3. Confirm inventory rows change while the summary cards retain full totals.
4. Search for a nonexistent value and confirm the no-matches message appears.
5. Use Clear filters to restore all devices.
6. Check the controls and Add Device form at a mobile viewport.
7. With the API unavailable, confirm an error appears; restore it and use Retry.

## Device and alert analytics

The analytics panels fetch the typed `GET /analytics/devices` response separately
from inventory. Existing search, filters, registration, and summary cards keep
their original behavior. Changing inventory filters does not filter analytics.
Successful registration refreshes both the existing dashboard data and analytics.
An analytics error has its own Retry analytics action and does not hide inventory.

- `devices_by_type_and_status` supplies the online/offline segments for each
  Router/Switch/Server bar. Missing status groups represent zero devices.
  `devices_by_type` supplies totals and the shared chart scale.
- `total_alerts` supplies the alert total.
- `repeated_alert_devices.length` supplies the repeated-device count; its
  `name`, `device_id`, and `alert_count` values populate the repeated-alert table.
- `latest_alerts` supplies the cards in backend order, displaying device ID,
  message, and timestamp. Timestamps are shown in local time with a timezone label;
  naive legacy timestamps are interpreted as UTC, matching backend semantics.
- Loading, no-device, no-repeated-alert, no-latest-alert, and error states use
  actual request state and response values. No chart library is required.

For manual validation, compare bar counts and alert metrics with
`http://127.0.0.1:8000/analytics/devices`, check latest-alert cards and the repeated
table (or its empty state), and confirm inventory filters leave analytics unchanged.
Check both panels at desktop and mobile widths. Use isolated mocked responses to
exercise empty/error states or successful-registration refresh without writing
to the existing SQLite database.
