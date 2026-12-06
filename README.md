# AI PropertyOps Automation Platform

**Project Reference:** Freelancer Project ID 40845917  
**Project Type:** End-to-End AI-Powered Property Management & Workflow Automation Platform

## Quick Start (Local Development on Windows)

```powershell
cd "C:\Users\Khushi\OneDrive\Desktop\AI Property Manager"

# 1. Generate synthetic datasets & sample documents
.\.venv\Scripts\python.exe scripts\generate_data.py

# 2. Apply database migrations & seed initial data
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe scripts\seed_database.py

# 3. Start FastAPI Backend (Terminal 1)
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 0.0.0.0 --port 8000

# 4. Start Streamlit Dashboard (Terminal 2)
.\.venv\Scripts\python.exe -m streamlit run dashboard/app.py --server.port 8501

# 5. (Optional) Start Python Scheduler Fallback if n8n is not running (Terminal 3)
.\.venv\Scripts\python.exe scripts\run_scheduler.py
```

## Service URLs
- **Streamlit Dashboard:** http://localhost:8501
- **FastAPI Backend:** http://localhost:8000
- **Interactive OpenAPI Docs (Swagger):** http://localhost:8000/docs
- **Health Check:** http://localhost:8000/health

## Demo Accounts
| Role | Email | Password |
| :--- | :--- | :--- |
| `ADMIN` | `admin@propertyops.com` | `Admin@123` |
| `PROPERTY_MANAGER` | `manager@propertyops.local` | `Manager@123` |
| `MAINTENANCE_STAFF` | `staff@propertyops.local` | `Staff@123` |
| `VIEWER` | `viewer@propertyops.local` | `Viewer@123` |
| `TENANT` | `tenant@propertyops.local` | `Tenant@123` |

## Running Automated Tests
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

## Docker Compose Deployment (PostgreSQL + Backend + Dashboard + n8n)
```powershell
docker compose up -d --build
```
