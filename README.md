# NetPulse

NetPulse is a Hands-on 7 application with a FastAPI/SQLite backend and a React
dashboard. The backend is in [`fastapiCapstone-`](./fastapiCapstone-/README.md);
the frontend is in [`frontend`](./frontend/).

## Backend

```bash
cd fastapiCapstone-
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

The API is available at <http://127.0.0.1:8000>, with interactive documentation
at <http://127.0.0.1:8000/docs>. SQLite creates `netpulse.db` in the backend
directory and persists devices and alerts.

Run the backend tests from `fastapiCapstone-`:

```bash
python -m pytest -q
```

## Frontend

```bash
cd frontend
npm install
npm run dev
```

The production build and TypeScript check run together with:

```bash
npm run build
```

## Authentication

The backend issues 30-minute HS256 bearer tokens. Data routes require an active
user; viewers can read and admins can register devices or change device status.
No users are seeded or created automatically, and the React application is
unchanged. A strong random local signing key is written to the ignored backend
`.env` file when one is not configured.
See [`fastapiCapstone-/SECURITY_ASSESSMENT.md`](./fastapiCapstone-/SECURITY_ASSESSMENT.md)
for the scoped security review.
