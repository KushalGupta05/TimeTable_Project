# NEP Timetable Workspace

This project is a local NEP timetable system with:

- a FastAPI backend
- a React + Vite frontend
- admin and teacher logins
- academic session management
- Excel-based bulk imports
- timetable generation
- analytics and Excel export

Workspace root:

`D:\SIH-DEMO\Demo\output_quick`

## Main URLs

- Website in dev mode: [http://127.0.0.1:5173](http://127.0.0.1:5173)
- Website in production-style local mode: [http://127.0.0.1:8000](http://127.0.0.1:8000)
- API docs: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- Health check: [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)

## Demo Login

### Admin

- Email: `admin@demo.local`
- Password: `demo-admin`

### Teacher

- Email: `teacher@demo.local`
- Password: `demo-teacher`

---

## Recommended Way To Run

If you want to work on the website and see changes live, use:

1. backend on `8000`
2. frontend Vite dev server on `5173`

That is the easiest day-to-day setup.

If you only want to run the finished app without Vite, build the frontend once and let FastAPI serve it on `8000`.

---

## Before You Start

Make sure you have:

1. PowerShell
2. Node/npm available
3. access to this project folder:
   `D:\SIH-DEMO\Demo\output_quick`

This project already uses the local Python runtime here:

`C:\Users\HP\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe`

---

## First-Time Setup

Do this once before running the app.

### Step 1: Open PowerShell

Open a PowerShell window.

### Step 2: Go to the project root

```powershell
cd D:\SIH-DEMO\Demo\output_quick
```

### Step 3: Install Python dependencies

Run:

```powershell
& 'C:\Users\HP\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -m pip install -r requirements.txt
```

What this installs:

- `fastapi`
- `uvicorn`
- `PyJWT`
- `httpx`
- any other backend requirements already listed

### Step 4: Install frontend dependencies

Move into the frontend folder:

```powershell
cd D:\SIH-DEMO\Demo\output_quick\frontend
```

Then run:

```powershell
npm.cmd install
```

This installs the React/Vite frontend packages.

---

## Option A: Run In Development Mode

Use this if you want live frontend updates while developing.

You will use **2 PowerShell windows**.

### Window 1: Start the backend

Open PowerShell and run:

```powershell
cd D:\SIH-DEMO\Demo\output_quick
& 'C:\Users\HP\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -m uvicorn nep_timetable_api.app:app --host 127.0.0.1 --port 8000
```

What you should see:

- startup logs from Uvicorn
- a line similar to:
  `Application startup complete.`

You can verify the backend by opening:

- [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)

Expected response:

```json
{"status":"ok"}
```

### Window 2: Start the frontend dev server

Open a second PowerShell window and run:

```powershell
cd D:\SIH-DEMO\Demo\output_quick\frontend
npm.cmd run dev
```

What you should see:

- Vite startup output
- a local URL, usually:
  `http://127.0.0.1:5173/`

### Step 3: Open the website

Open:

- [http://127.0.0.1:5173](http://127.0.0.1:5173)

Important:

- the frontend runs on `5173`
- the backend runs on `8000`
- Vite forwards `/api` requests to the backend automatically

### Step 4: Log in

Use either:

- admin credentials to manage sessions/imports/generation
- teacher credentials to view timetable/workload

---

## Option B: Run In Production-Style Local Mode

Use this if you just want the app running locally without the Vite dev server.

### Step 1: Build the frontend

Open PowerShell and run:

```powershell
cd D:\SIH-DEMO\Demo\output_quick\frontend
npm.cmd run build
```

This creates the built frontend inside:

`frontend/dist`

### Step 2: Start the backend

Run:

```powershell
cd D:\SIH-DEMO\Demo\output_quick
& 'C:\Users\HP\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -m uvicorn nep_timetable_api.app:app --host 127.0.0.1 --port 8000
```

### Step 3: Open the website

Open:

- [http://127.0.0.1:8000](http://127.0.0.1:8000)

In this mode:

- FastAPI serves the built frontend
- you do not need `npm.cmd run dev`

---

## Step-by-Step: First Use Inside The Website

This is the clean admin flow after login.

### Step 1: Log in as admin

Use:

- Email: `admin@demo.local`
- Password: `demo-admin`

### Step 2: Open Sessions

Go to:

- `Admin / Sessions`

### Step 3: Create or activate a session

Example:

- `Even Semester 2026`

Why this matters:

- subjects
- faculty
- rooms
- groups
- backlog students
- generation jobs

all stay tied to the active session.

### Step 4: Download the Excel templates

Open the matching data pages and use the template download buttons, or use the direct URLs below.

### Step 5: Fill the Excel templates

Use the downloaded files and keep:

- column names unchanged
- one type of data per workbook
- consistent names across sheets and imports

### Step 6: Import data page by page

Import in this order for the cleanest workflow:

1. Subjects
2. Faculty
3. Rooms
4. Student Groups
5. Backlog Students

### Step 7: Open Generate

Go to:

- `Admin / Generate`

Review:

- validation messages
- timeout
- comfort weights

### Step 8: Start timetable generation

Click:

- `Generate Timetable`

### Step 9: Watch progress

You will be taken to the progress page automatically.

### Step 10: Review results

After completion, open:

- Section Timetable
- Faculty Timetables
- Room Utilization
- Lab Verification
- Backlog Support

### Step 11: Download Excel output

Use the `Download Excel` button on the results screen.

---

## Step-by-Step: Teacher Use

### Step 1: Log in as teacher

Use:

- Email: `teacher@demo.local`
- Password: `demo-teacher`

### Step 2: Open teacher pages

Available pages:

- `Teacher / Dashboard`
- `Teacher / Timetable`
- `Teacher / Workload`

### Step 3: Make sure a job has already been generated

Teacher views depend on the latest completed timetable for the active session.

If the teacher pages look empty, log in as admin first and generate a timetable.

---

## Excel Templates

Use these template URLs after the backend is running:

- [http://127.0.0.1:8000/templates/subjects-template.xlsx](http://127.0.0.1:8000/templates/subjects-template.xlsx)
- [http://127.0.0.1:8000/templates/faculty-template.xlsx](http://127.0.0.1:8000/templates/faculty-template.xlsx)
- [http://127.0.0.1:8000/templates/rooms-template.xlsx](http://127.0.0.1:8000/templates/rooms-template.xlsx)
- [http://127.0.0.1:8000/templates/student-groups-template.xlsx](http://127.0.0.1:8000/templates/student-groups-template.xlsx)
- [http://127.0.0.1:8000/templates/backlog-students-template.xlsx](http://127.0.0.1:8000/templates/backlog-students-template.xlsx)

---

## Useful Commands

### Run backend tests

```powershell
cd D:\SIH-DEMO\Demo\output_quick
& 'C:\Users\HP\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -m unittest discover -s tests -v
```

### Build frontend

```powershell
cd D:\SIH-DEMO\Demo\output_quick\frontend
npm.cmd run build
```

### Run the standalone timetable generator

```powershell
cd D:\SIH-DEMO\Demo\output_quick
& 'C:\Users\HP\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' nep_timetable_generator.py
```

---

## How To Stop The Servers

### Stop backend started in a PowerShell window

Press:

`Ctrl + C`

inside the backend terminal window.

### Stop frontend Vite server

Press:

`Ctrl + C`

inside the frontend terminal window.

### Stop backend started in the background using `api_server.pid`

From the root:

```powershell
cd D:\SIH-DEMO\Demo\output_quick
Stop-Process -Id (Get-Content api_server.pid)
```

---

## Troubleshooting

## 1. Frontend says `ECONNREFUSED 127.0.0.1:8000`

Meaning:

- Vite is running
- backend is not running

Fix:

1. open a PowerShell window
2. go to the project root
3. start the backend

```powershell
cd D:\SIH-DEMO\Demo\output_quick
& 'C:\Users\HP\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -m uvicorn nep_timetable_api.app:app --host 127.0.0.1 --port 8000
```

## 2. Backend says `WinError 10048`

Meaning:

- port `8000` is already being used

Fix:

First try stopping the old backend:

```powershell
cd D:\SIH-DEMO\Demo\output_quick
Stop-Process -Id (Get-Content api_server.pid)
```

Then start it again.

If needed, run on another port:

```powershell
cd D:\SIH-DEMO\Demo\output_quick
& 'C:\Users\HP\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -m uvicorn nep_timetable_api.app:app --host 127.0.0.1 --port 8001
```

Note:

- if you use `8001`, the Vite proxy still points to `8000`
- for dev mode, either keep backend on `8000` or update `frontend/vite.config.ts`

## 3. `http://127.0.0.1:8000/` shows `{"detail":"Not Found"}`

Meaning:

Usually one of these:

1. you are trying to open the backend root while using dev mode
2. the frontend has not been built yet for production-style mode

Fix:

If using dev mode:

- open [http://127.0.0.1:5173](http://127.0.0.1:5173)

If using production-style mode:

1. build frontend
2. start backend again

```powershell
cd D:\SIH-DEMO\Demo\output_quick\frontend
npm.cmd run build
```

## 4. Templates are not downloading

Check that the backend is running, then open one template URL directly in the browser.

Example:

- [http://127.0.0.1:8000/templates/subjects-template.xlsx](http://127.0.0.1:8000/templates/subjects-template.xlsx)

## 5. Teacher dashboard is empty

Meaning:

- no completed timetable exists yet for the active session

Fix:

1. log in as admin
2. import session data
3. generate timetable
4. refresh teacher pages

---

## Additional Notes

- Backend-specific notes are also available in [README_ALPHA_API.md](/D:/SIH-DEMO/Demo/output_quick/README_ALPHA_API.md).
- Generated job outputs are stored in `outputs/jobs/<job_id>/`.
- Session switching changes which data and jobs you are viewing.
