# AGRONOVA V2 — Backend API

FastAPI + SQLAlchemy 2.0 + PostgreSQL (dengan fallback SQLite lokal untuk pengujian instan) + Dual-Mode AI Agent Orchestrator (Gemini Native Function Calling / Deterministic Local Engine).

## Menjalankan Secara Lokal

```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8000
```

Buka dokumentasi interaktif OpenAPI di: `http://localhost:8000/docs`

## Migrasi Database (Alembic)

```bash
alembic upgrade head
```

## Menjalankan Pengujian

```bash
pytest -v
```
