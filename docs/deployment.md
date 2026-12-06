# Deployment & Operations Guide

## 1. Local Development
1. Copy `.env.example` to `.env` if customizing settings.
2. Run `alembic upgrade head` and `python scripts/seed_database.py`.
3. Start FastAPI (`uvicorn backend.main:app --port 8000`) and Streamlit (`streamlit run dashboard/app.py --server.port 8501`).

## 2. Production Docker Deployment
1. Set strong `SECRET_KEY`, `POSTGRES_PASSWORD`, and live API credentials (`OPENAI_API_KEY`, `SMTP_USER`, `SMTP_PASSWORD`, `SLACK_BOT_TOKEN`) in `.env`.
2. Set `*_SIMULATION_MODE=false` for each configured live integration.
3. Run `docker compose up -d --build`.
4. Import `automation/*.json` into n8n (`http://localhost:5678`) and configure `PROPERTYOPS_API_TOKEN`.

## 3. Database Backup
- **PostgreSQL**: `pg_dump -U propertyops propertyops_db > backup.sql`
- **SQLite**: Copy `data/propertyops.db` while backend is idle or use `.backup` command.
