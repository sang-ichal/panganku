from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api.v1 import agent, auth, cultivation, dashboard, finances, harvest, market
from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine
from app.integrations.market_prices import get_market_integration_status
from app import models  # noqa: F401
from app.services.demo_seed import seed_demo_data

settings = get_settings()


def _ensure_extra_columns():
    """Safely add newly introduced columns on existing SQLite/Postgres dev databases."""
    alter_statements = [
        "ALTER TABLE delivery_records ADD COLUMN courier_name VARCHAR(120) DEFAULT 'Dedi Kurniawan'",
        "ALTER TABLE delivery_records ADD COLUMN courier_phone VARCHAR(40) DEFAULT '0812-3456-7890'",
        "ALTER TABLE delivery_records ADD COLUMN origin_lat FLOAT DEFAULT -6.5579",
        "ALTER TABLE delivery_records ADD COLUMN origin_lng FLOAT DEFAULT 106.7263",
        "ALTER TABLE delivery_records ADD COLUMN current_lat FLOAT DEFAULT -6.5579",
        "ALTER TABLE delivery_records ADD COLUMN current_lng FLOAT DEFAULT 106.7263",
        "ALTER TABLE delivery_records ADD COLUMN dest_lat FLOAT DEFAULT -6.2718",
        "ALTER TABLE delivery_records ADD COLUMN dest_lng FLOAT DEFAULT 106.8660",
        "ALTER TABLE delivery_records ADD COLUMN progress_pct INTEGER DEFAULT 15",
        "ALTER TABLE delivery_records ADD COLUMN tracking_events JSON",
        "ALTER TABLE delivery_records ADD COLUMN route_distance_km FLOAT",
        "ALTER TABLE delivery_records ADD COLUMN route_source VARCHAR(80)",
        "ALTER TABLE delivery_records ADD COLUMN estimated_arrival_at TIMESTAMP",
        "ALTER TABLE crop_monitoring_records ADD COLUMN resolution_stage VARCHAR(24) DEFAULT 'NOT_REQUIRED'",
        "ALTER TABLE crop_monitoring_records ADD COLUMN resolution_history JSON",
        "ALTER TABLE purchase_orders ADD COLUMN delivery_latitude FLOAT",
        "ALTER TABLE purchase_orders ADD COLUMN delivery_longitude FLOAT",
    ]
    with engine.begin() as conn:
        for stmt in alter_statements:
            try:
                conn.execute(text(stmt))
            except Exception:
                pass


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Ensure all tables exist for local dev / zero-config startup (production uses Alembic)
    Base.metadata.create_all(bind=engine)
    _ensure_extra_columns()
    if settings.SEED_DEMO_ON_STARTUP:
        db = SessionLocal()
        try:
            seed_demo_data(db, force_reset=False)
        finally:
            db.close()
    yield


app = FastAPI(
    title="PANGANKU API",
    description="Platform bisnis pertanian, marketplace, pengiriman, dan analisis berbantuan AI",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

prefix = settings.API_V1_PREFIX
app.include_router(auth.router, prefix=prefix)
app.include_router(dashboard.router, prefix=prefix)
app.include_router(cultivation.router, prefix=prefix)
app.include_router(finances.router, prefix=prefix)
app.include_router(market.router, prefix=prefix)
app.include_router(harvest.router, prefix=prefix)
app.include_router(agent.router, prefix=prefix)


@app.get("/")
def root():
    return {
        "product": "PANGANKU",
        "tagline": "Ekosistem bisnis pertanian untuk semua.",
        "docs": "/docs",
        "api_prefix": prefix,
    }


@app.get(f"{prefix}/health")
def health_check():
    db_ok = True
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception:
        db_ok = False
    return {
        "status": "healthy" if db_ok else "degraded",
        "database_connected": db_ok,
        "integrations": get_market_integration_status(),
    }
