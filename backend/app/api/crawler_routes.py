import logging
from fastapi import APIRouter, HTTPException
import json
import redis
import uuid
from datetime import datetime

from app.celery_worker import celery_app
from app.config import settings
from app.source_catalog import RESTRICTED_SOURCES, SUPPORTED_SOURCES
from app.tasks.scrapy_tasks import start_crawl, stop_crawl, get_crawler_status
from app.schemas import CrawlerStatusResponse, CrawlerStartRequest, CrawlerStopRequest

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/crawler", tags=["Crawler"])

REDIS_CLIENT = redis.Redis.from_url(settings.REDIS_URL, decode_responses=True)
CRAWLER_KEY = "job_crawler:state"


def normalize_crawler_state():
    payload = REDIS_CLIENT.get(CRAWLER_KEY)
    data = json.loads(payload) if payload else {}
    task_id = data.get("task_id")
    status = data.get("status")

    if not data or not task_id or status not in {"queued", "running", "stopping"}:
        return data

    task_state = celery_app.AsyncResult(task_id).state
    if task_state in {"REVOKED", "FAILURE"} and data.get("stop_requested"):
        data["status"] = "stopped"
        data["continuous"] = False
        data["ended_at"] = data.get("ended_at") or datetime.utcnow().isoformat()
        REDIS_CLIENT.set(CRAWLER_KEY, json.dumps(data))
        return data

    if task_state == "SUCCESS" and status == "queued":
        data["status"] = "completed"
        data["continuous"] = False
        data["ended_at"] = data.get("ended_at") or datetime.utcnow().isoformat()
        REDIS_CLIENT.set(CRAWLER_KEY, json.dumps(data))

    return data


@router.post("/start")
def start_crawler(request: CrawlerStartRequest):
    """
    Start the job scraping crawler
    
    Example:
    POST /api/crawler/start
    {
        "sources": ["linkedin", "indeed", "company_careers", "generic_board"],
        "job_keywords": ["Python Developer", "React Engineer"],
        "locations": ["San Francisco", "Remote"],
        "experience_level": "mid",
        "job_types": ["full-time", "remote"],
        "description": "Manual crawl"
    }
    """
    try:
        existing_state = normalize_crawler_state()
        if existing_state.get("status") in {"running", "stopping"}:
            raise HTTPException(
                status_code=409,
                detail="A crawl is already running. Stop it first or wait for the current batch to end.",
            )

        session_id = str(uuid.uuid4())

        logger.info(f"🚀 Starting crawler with sources: {request.sources}")
        logger.info(f"Keywords: {request.job_keywords}, Locations: {request.locations}")
        default_sources = [source["id"] for source in SUPPORTED_SOURCES]
        selected_sources = request.sources or default_sources

        REDIS_CLIENT.set(
            CRAWLER_KEY,
            json.dumps(
                {
                    "status": "queued",
                    "session_id": session_id,
                    "task_id": None,
                    "started_at": None,
                    "jobs_scraped": 0,
                    "jobs_deduplicated": 0,
                    "job_keywords": request.job_keywords or [],
                    "locations": request.locations or [],
                    "experience_level": request.experience_level,
                    "job_types": request.job_types or [],
                    "description": request.description,
                    "sources": selected_sources,
                    "continuous": request.continuous,
                    "stop_requested": False,
                    "batch_number": 0,
                },
            ),
        )

        task = start_crawl.delay(
            session_id=session_id,
            sources=request.sources,
            job_keywords=request.job_keywords,
            locations=request.locations,
            experience_level=request.experience_level,
            job_types=request.job_types,
            description=request.description,
            continuous=request.continuous,
            batch_number=1,
        )

        queued_state = json.loads(REDIS_CLIENT.get(CRAWLER_KEY) or "{}")
        queued_state["task_id"] = task.id
        REDIS_CLIENT.set(CRAWLER_KEY, json.dumps(queued_state))

        return {
            "status": "queued",
            "session_id": session_id,
            "task_id": task.id,
            "message": "Crawler started. It will keep crawling supported sources until you stop it.",
            "sources": selected_sources,
            "job_keywords": request.job_keywords,
            "locations": request.locations,
            "continuous": request.continuous,
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error starting crawler: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/stop")
def stop_crawler(request: CrawlerStopRequest):
    """
    Stop the running crawler
    
    Example:
    POST /api/crawler/stop
    {
        "description": "User requested stop"
    }
    """
    try:
        logger.info("⏹️  Stopping crawler...")

        state = normalize_crawler_state()
        active_task_id = state.get("task_id")
        if state.get("status") == "stopped":
            return {
                "status": "stopped",
                "task_id": active_task_id,
                "message": "Crawler is already stopped.",
            }

        if state.get("status") == "stopping":
            return {
                "status": "stop_requested",
                "task_id": active_task_id,
                "message": "Stop is already in progress. Waiting for the current crawl batch to end.",
            }

        if state.get("status") not in {"running", "queued", "stopping"}:
            raise HTTPException(status_code=409, detail="There is no active crawl to stop.")

        state["status"] = "stopped"
        state["continuous"] = False
        state["stop_requested"] = True
        state["stop_requested_at"] = state.get("stop_requested_at") or datetime.utcnow().isoformat()
        state["ended_at"] = datetime.utcnow().isoformat()
        REDIS_CLIENT.set(CRAWLER_KEY, json.dumps(state))

        if active_task_id:
            logger.info("Stop requested for active task %s", active_task_id)
            celery_app.control.revoke(active_task_id, terminate=True, signal="SIGTERM")

        return {
            "status": "stopped",
            "task_id": active_task_id,
            "message": "Crawler stopped."
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error stopping crawler: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/status", response_model=CrawlerStatusResponse)
def get_status():
    """
    Get current crawler status
    
    Returns:
    {
        "status": "running" | "idle" | "failed",
        "session_id": "uuid...",
        "jobs_scraped": 125,
        "jobs_deduplicated": 15,
        "started_at": "2024-01-15T10:30:00"
    }
    """
    try:
        # Get status from Redis
        data = normalize_crawler_state()

        if data:
            return CrawlerStatusResponse(
                status=data.get("status", "unknown"),
                session_id=data.get("session_id"),
                jobs_scraped=data.get("jobs_scraped", 0),
                jobs_deduplicated=data.get("jobs_deduplicated", 0),
                started_at=data.get("started_at"),
                error_message=data.get("error"),
                continuous=data.get("continuous", False),
                stop_requested=data.get("stop_requested", False),
                batch_number=data.get("batch_number", 0),
            )
        else:
            return CrawlerStatusResponse(
                status="idle",
                session_id=None,
                jobs_scraped=0,
                jobs_deduplicated=0,
                continuous=False,
                stop_requested=False,
                batch_number=0,
            )
    
    except Exception as e:
        logger.error(f"Error getting crawler status: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/health")
def crawler_health():
    """Health check for crawler system"""
    try:
        return {
            "status": "healthy",
            "message": "Crawler system operational"
        }
    except Exception as e:
        return {
            "status": "unhealthy",
            "message": str(e)
        }


@router.get("/sources")
def crawler_sources():
    return {
        "supported_sources": SUPPORTED_SOURCES,
        "restricted_sources": RESTRICTED_SOURCES,
    }


@router.get("/connectors")
def crawler_connectors():
    return {
        "partner_connectors": [
            {
                "id": "linkedin",
                "configured": bool(settings.LINKEDIN_API_TOKEN),
                "status": "ready" if settings.LINKEDIN_API_TOKEN else "credentials_required",
            },
            {
                "id": "indeed",
                "configured": bool(settings.INDEED_API_TOKEN),
                "status": "ready" if settings.INDEED_API_TOKEN else "credentials_required",
            },
            {
                "id": "google_jobs",
                "configured": bool(settings.GOOGLE_JOBS_API_KEY),
                "status": "ready" if settings.GOOGLE_JOBS_API_KEY else "credentials_required",
            },
        ],
    }
