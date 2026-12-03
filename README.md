# TimeTable Project (NEP Compliant)

This project is a comprehensive **NEP (National Education Policy) Timetable Management System**. It features an intelligent timetable generator utilizing Large Language Models (LLMs) and advanced constraint satisfaction to automatically allocate classes, labs, and tutorials for university departments.

## Features

- **Automated Timetable Generation:** Uses LLM-based logic and constraint solvers to generate conflict-free timetables.
- **NEP Compliant Workload:** Automatically handles credit constraints, varying lecture/tutorial/lab requirements under the NEP system.
- **Admin Dashboard:** Upload Excel templates containing workload distribution, rooms, and faculty data, and generate timetables in bulk.
- **Teacher Portal:** Teachers can log in, view their individualized schedules, check their workloads, and track their analytics.
- **Conflict Management:** Prevents double-booking of rooms and faculty members.
- **Export to Excel:** Generated timetables can be exported back to Excel formats for offline sharing.

## Technology Stack

- **Backend:** Python, FastAPI, Uvicorn, SQLite
- **Frontend:** React, TypeScript, Vite, TailwindCSS (or similar custom CSS)
- **AI/LLM Integration:** Built-in scripts and logic for LLM-assisted timetable validation and generation.

---

## 🚀 Getting Started

Follow these steps to run the project locally on your machine.

### Prerequisites

Ensure you have the following installed:
1. **Python 3.10+**
2. **Node.js (v16+ recommended)**
3. **Git**

### 1. Clone the Repository

```bash
git clone https://github.com/KushalGupta05/TimeTable_Project.git
cd TimeTable_Project
```

### 2. Set Up the Backend

The backend is built with FastAPI and requires Python packages.

```bash
# Optional: Create a virtual environment
python -m venv venv

# Activate the virtual environment
# On Windows:
venv\Scripts\activate
# On macOS/Linux:
source venv/bin/activate

# Install the Python dependencies
pip install -r requirements.txt
```

### 3. Set Up the Frontend

The frontend is a React application built with Vite.

```bash
cd frontend

# Install Node.js dependencies
npm install
```

---

## ⚙️ Running the Application (Development Mode)

To run the application with live-reloading, you will need two separate terminal windows.

### Terminal 1: Run the Backend

```bash
# In a fresh demo, seed the database once from the project root:
python -m nep_timetable_api.seed

# Start the API with your virtual environment active
uvicorn nep_timetable_api.app:app --host 127.0.0.1 --port 8000 --reload
```

- API Docs available at: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- Health check available at: [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)

### Terminal 2: Run the Frontend

```bash
cd frontend
npm run dev
```

- Frontend available at: [http://127.0.0.1:5173](http://127.0.0.1:5173)

*Note: The Vite development server automatically proxies API requests to the backend on port 8000.*

---

## 🔒 Demo Credentials

Once the application is running, you can log in using the default demo accounts:

### Admin Access
- **Email:** `admin@demo.local`
- **Password:** `demo-admin`

### Teacher Access
- **Email:** `teacher@demo.local`
- **Password:** `demo-teacher`

Run `python -m nep_timetable_api.seed` once in a fresh local demo before signing in. Set `NEP_JWT_SECRET` and your own account passwords for deployments. On upgrade, faculty logins with exposed or shared legacy passwords require a new password in Faculty Management.

---

## 📦 Building for Production

If you want to run the application in a production-like environment (serving the frontend through FastAPI):

1. Build the frontend:
   ```bash
   cd frontend
   npm run build
   ```
   This will create a `dist` folder inside `frontend/`.

2. Run the backend:
   ```bash
   uvicorn nep_timetable_api.app:app --host 0.0.0.1 --port 8000
   ```
   FastAPI is configured to serve the static files from the `frontend/dist` directory when running without Vite.

---

## 🧠 LLM Integration (Local Ollama Setup)

The timetable generation relies on LLM prompt schemas and evaluation scripts to analyze constraints and validate the generated schedules. For privacy and local execution, this project uses **Ollama** instead of external cloud APIs.

To enable the AI features, you must install and run Ollama on your local machine:

1. **Install Ollama**: Download it from [ollama.com](https://ollama.com/) and install it on your computer.
2. **Download the Model**: Open a terminal and run the following command to download the required model:
   ```bash
   ollama pull phi3.5:latest
   ```
3. **Run the Application**: As long as the Ollama service is running in the background (typically indicated by the icon in your system tray), the backend will automatically connect to it on `http://localhost:11434`.

*Note: If Ollama is not installed or the model is not found, the backend will gracefully handle the error and generate the timetable using standard algorithmic constraints without crashing.*

---

## Contributing

Contributions are welcome! Please ensure you test changes thoroughly, especially concerning constraint resolution and LLM interaction.

## License

This project is part of the SIH Demo. All rights reserved.
