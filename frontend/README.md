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
