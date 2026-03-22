import logging
import sys
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from datetime import datetime

from app.config import settings
from app.database import init_db
from app.api import jobs_routes, crawler_routes

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
    ]
)

logger = logging.getLogger(__name__)

# Create FastAPI app
app = FastAPI(
    title="🚀 Job Scraper AI",
    description="Distributed AI-powered job scraper with semantic job matching",
    version="1.0.0",
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Global exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "detail": "Internal server error",
            "timestamp": datetime.utcnow().isoformat(),
        }
    )


# Health check
@app.get("/health")
def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "Job Scraper API",
        "timestamp": datetime.utcnow().isoformat(),
    }


# Root endpoint
@app.get("/")
def root():
    """API root endpoint"""
    return {
        "name": "🚀 Job Scraper AI",
        "description": "Distributed AI-powered job scraper with semantic job matching",
        "version": "1.0.0",
        "docs": "/docs",
        "endpoints": {
            "search_jobs": "GET /api/jobs/search",
            "job_detail": "GET /api/jobs/{job_id}",
            "recommendations": "POST /api/jobs/recommendations",
            "salary_prediction": "POST /api/jobs/salary-prediction",
            "start_crawler": "POST /api/crawler/start",
            "stop_crawler": "POST /api/crawler/stop",
            "crawler_status": "GET /api/crawler/status",
        }
    }


# Include routers
app.include_router(jobs_routes.router)
app.include_router(crawler_routes.router)


# Startup events
@app.on_event("startup")
async def startup_event():
    """Initialize database on startup"""
    logger.info("🔥 Starting Job Scraper API...")
    
    try:
        init_db()
        logger.info("✅ Database initialized")
    except Exception as e:
        logger.warning(f"⚠️  Database initialization issue: {e}")
    
    logger.info("✨ API ready!")


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        app,
        host=settings.API_HOST,
        port=settings.API_PORT,
        log_level="info",
    )
