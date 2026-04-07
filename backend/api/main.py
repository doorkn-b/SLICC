"""
Main FastAPI application for the Narrative Ledger.
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import structlog

from backend.config import get_settings
from backend.api.routes import analyze, evidence, bundles

# Configure structured logging
structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.JSONRenderer()
    ],
    wrapper_class=structlog.stdlib.BoundLogger,
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
)

logger = structlog.get_logger()
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown events."""
    logger.info("Starting Narrative Ledger API", version=settings.api_version)
    yield
    logger.info("Shutting down Narrative Ledger API")


app = FastAPI(
    title=settings.app_name,
    description="Multi-perspective political fact-checking with transparent evidence chains",
    version=settings.api_version,
    lifespan=lifespan,
)

# CORS middleware for frontend access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(analyze.router, prefix="/api", tags=["Analysis"])
app.include_router(evidence.router, prefix="/api", tags=["Evidence"])
app.include_router(bundles.router, prefix="/api", tags=["Bundles"])


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "app": settings.app_name,
        "version": settings.api_version
    }


@app.get("/")
async def root():
    """Root endpoint with API information."""
    return {
        "name": settings.app_name,
        "description": "Multi-perspective political fact-checking API",
        "version": settings.api_version,
        "docs_url": "/docs",
        "endpoints": {
            "analyze": "/api/analyze",
            "evidence": "/api/evidence/{evidence_id}",
            "bundles": "/api/bundle/{bundle_id}",
            "health": "/health"
        }
    }
