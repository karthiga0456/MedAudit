"""
MedAudit AI – FastAPI Application Entry Point
"""
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config.settings import settings
from app.database.session import init_db
from app.api.routes import auth, bills, analysis, users, admin


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield


app = FastAPI(
    title="MedAudit AI",
    description="AI-powered medical bill fraud detection system for Indian healthcare",
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router,     prefix="/api/auth",     tags=["Auth"])
app.include_router(bills.router,    prefix="/api/bills",    tags=["Bills"])
app.include_router(analysis.router, prefix="/api/analysis", tags=["Analysis"])
app.include_router(users.router,    prefix="/api/users",    tags=["Users"])
app.include_router(admin.router,    prefix="/api/admin",    tags=["Admin"])


@app.get("/api/health")
async def health():
    return {"status": "ok", "service": "MedAudit AI"}
