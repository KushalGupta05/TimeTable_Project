# NEP Timetable Alpha Backend

This folder now includes a local FastAPI backend around `nep_timetable_generator.py`.

## Run Locally

Install dependencies:

```powershell
& 'C:\Users\HP\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -m pip install -r requirements.txt
```

Start the API:

```powershell
& 'C:\Users\HP\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -m uvicorn nep_timetable_api.app:app --host 127.0.0.1 --port 8000
```

The app seeds demo data on startup. Local demo credentials:

- Email: `admin@demo.local`
- Password: `demo-admin`

Override these with `NEP_DEMO_ADMIN_EMAIL`, `NEP_DEMO_ADMIN_PASSWORD`, and `NEP_JWT_SECRET` for anything beyond a local demo.

## Main Flow

1. `POST /api/v1/auth/login`
2. Use the returned bearer token for CRUD and job endpoints.
3. `POST /api/v1/jobs` to enqueue generation from the persisted SQLite data.
4. Poll `GET /api/v1/jobs/{job_id}`.
5. Fetch JSON from `GET /api/v1/jobs/{job_id}/timetable`.
6. Fetch analytics from `GET /api/v1/jobs/{job_id}/analytics`.
7. Download Excel from `GET /api/v1/jobs/{job_id}/export`.

Generated files are stored under `outputs/jobs/{job_id}/`.

## Test

```powershell
& 'C:\Users\HP\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -m unittest discover -s tests -v
```
