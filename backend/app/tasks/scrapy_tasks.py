import json
import logging
import uuid
from datetime import datetime
from typing import List, Optional

import redis
from celery import Task
from scrapy.crawler import CrawlerProcess

from app.celery_worker import celery_app
from app.config import settings
from app.database import CrawlSession, SessionLocal
from app.scrapy_spiders.job_spiders import (
    AchieversJobsSpider,
    AffirmJobsSpider,
    AirbnbJobsSpider,
    BrexJobsSpider,
    CloudflareJobsSpider,
    CoinbaseJobsSpider,
    DatadogJobsSpider,
    DiscordJobsSpider,
    DropboxJobsSpider,
    FaireJobsSpider,
    FigmaJobsSpider,
    HelloFreshJobsSpider,
    HubSpotJobsSpider,
    LyftJobsSpider,
    OpenAIJobsSpider,
    PalantirJobsSpider,
    PagerDutyJobsSpider,
    PointClickCareJobsSpider,
    RedditJobsSpider,
    RobinhoodJobsSpider,
    StripeJobsSpider,
    VercelJobsSpider,
    VisaJobsSpider,
    WiseJobsSpider,
    YCombinatorJobsSpider,
)
from app.source_catalog import SUPPORTED_SOURCES

logger = logging.getLogger(__name__)

REDIS_CLIENT = redis.Redis.from_url(settings.REDIS_URL, decode_responses=True)
CRAWLER_KEY = "job_crawler:state"


class CrawlerTask(Task):
    def on_success(self, retval, task_id, args, kwargs):
        logger.info("Task %s succeeded", task_id)

    def on_failure(self, exc, task_id, args, kwargs, einfo):
        logger.error("Task %s failed: %s", task_id, exc)


def set_crawler_state(payload):
    REDIS_CLIENT.set(CRAWLER_KEY, json.dumps(payload))


def get_crawler_state():
    payload = REDIS_CLIENT.get(CRAWLER_KEY)
    return json.loads(payload) if payload else {}


@celery_app.task(
    bind=True,
    base=CrawlerTask,
    name="app.tasks.scrapy_tasks.start_crawl",
    time_limit=3600,
    soft_time_limit=3300,
)
def start_crawl(
    self,
    session_id: Optional[str] = None,
    sources: Optional[List[str]] = None,
    job_keywords: Optional[List[str]] = None,
    locations: Optional[List[str]] = None,
    experience_level: Optional[str] = None,
    job_types: Optional[List[str]] = None,
    description: Optional[str] = None,
    continuous: bool = True,
    batch_number: int = 1,
):
    db = None

    try:
        db = SessionLocal()
        session_id = session_id or str(uuid.uuid4())
        crawl_session = db.query(CrawlSession).filter(CrawlSession.session_id == session_id).first()
        if not crawl_session:
            crawl_session = CrawlSession(
                session_id=session_id,
                status="running",
                jobs_scraped=0,
                jobs_deduplicated=0,
            )
            db.add(crawl_session)
            db.commit()

        existing_state = get_crawler_state()
        if existing_state.get("stop_requested"):
            set_crawler_state(
                {
                    **existing_state,
                    "status": "stopped",
                    "task_id": self.request.id,
                    "ended_at": datetime.utcnow().isoformat(),
                },
            )
            crawl_session.status = "stopped"
            crawl_session.ended_at = datetime.utcnow()
            db.commit()
            return {
                "status": "stopped",
                "session_id": session_id,
                "message": "Crawl was stopped before the next batch began.",
            }

        state_data = {
            "status": "running",
            "session_id": session_id,
            "task_id": self.request.id,
            "started_at": existing_state.get("started_at") or datetime.utcnow().isoformat(),
            "jobs_scraped": existing_state.get("jobs_scraped", 0),
            "jobs_deduplicated": existing_state.get("jobs_deduplicated", 0),
            "job_keywords": job_keywords or [],
            "locations": locations or [],
            "experience_level": experience_level,
            "job_types": job_types or [],
            "description": description,
            "sources": sources or existing_state.get("sources", []),
            "continuous": continuous,
            "stop_requested": False,
            "batch_number": batch_number,
            "last_batch_started_at": datetime.utcnow().isoformat(),
        }
        set_crawler_state(state_data)

        source_map = {
            "openai_ashby": OpenAIJobsSpider,
            "reddit_greenhouse": RedditJobsSpider,
            "datadog_greenhouse": DatadogJobsSpider,
            "figma_greenhouse": FigmaJobsSpider,
            "airbnb_greenhouse": AirbnbJobsSpider,
            "coinbase_greenhouse": CoinbaseJobsSpider,
            "hubspot_greenhouse": HubSpotJobsSpider,
            "dropbox_greenhouse": DropboxJobsSpider,
            "affirm_greenhouse": AffirmJobsSpider,
            "lyft_greenhouse": LyftJobsSpider,
            "faire_greenhouse": FaireJobsSpider,
            "vercel_greenhouse": VercelJobsSpider,
            "stripe_greenhouse": StripeJobsSpider,
            "robinhood_greenhouse": RobinhoodJobsSpider,
            "discord_greenhouse": DiscordJobsSpider,
            "cloudflare_greenhouse": CloudflareJobsSpider,
            "brex_greenhouse": BrexJobsSpider,
            "yc_jobs": YCombinatorJobsSpider,
            "palantir_lever": PalantirJobsSpider,
            "achievers_lever": AchieversJobsSpider,
            "pointclickcare_lever": PointClickCareJobsSpider,
            "wise_smartrecruiters": WiseJobsSpider,
            "visa_smartrecruiters": VisaJobsSpider,
            "pagerduty_smartrecruiters": PagerDutyJobsSpider,
            "hellofresh_smartrecruiters": HelloFreshJobsSpider,
        }
        default_sources = [source["id"] for source in SUPPORTED_SOURCES]
        selected_sources = sources or default_sources
        spiders_to_run = [source_map[source] for source in selected_sources if source in source_map]
        if not spiders_to_run:
            raise ValueError("No supported crawl sources were selected.")

        process = CrawlerProcess(
            {
                "ROBOTSTXT_OBEY": False,
                "USER_AGENT": "Mozilla/5.0 (compatible; JobScraperAI/2.0; +https://localhost)",
                "CONCURRENT_REQUESTS": 4,
                "CONCURRENT_REQUESTS_PER_DOMAIN": 2,
                "DOWNLOAD_DELAY": 1.25,
                "COOKIES_ENABLED": False,
                "TELNETCONSOLE_ENABLED": False,
                "ITEM_PIPELINES": {
                    "app.scrapy_pipelines.DataCleaningPipeline": 100,
                    "app.scrapy_pipelines.ValidationPipeline": 200,
                    "app.scrapy_pipelines.DeduplicationPipeline": 300,
                    "app.scrapy_pipelines.DatabasePipeline": 400,
                },
                "LOG_LEVEL": "INFO",
            },
        )

        spider_kwargs = {
            "session_id": session_id,
            "job_keywords": job_keywords or ["software engineer"],
            "locations": locations or ["remote"],
            "experience_level": experience_level,
            "job_types": job_types or ["full-time"],
        }

        for spider_class in spiders_to_run:
            process.crawl(spider_class, **spider_kwargs)

        process.start()

        current_state = get_crawler_state()
        should_stop = current_state.get("stop_requested") or not current_state.get("continuous", continuous)
        jobs_scraped = current_state.get("jobs_scraped", 0)
        jobs_deduplicated = current_state.get("jobs_deduplicated", 0)

        if should_stop:
            final_status = "stopped" if current_state.get("stop_requested") else "completed"
            if crawl_session:
                crawl_session.status = final_status
                crawl_session.ended_at = datetime.utcnow()
                crawl_session.jobs_scraped = jobs_scraped
                crawl_session.jobs_deduplicated = jobs_deduplicated
                db.commit()

            current_state["status"] = final_status
            current_state["continuous"] = False
            current_state["ended_at"] = datetime.utcnow().isoformat()
            current_state["last_batch_ended_at"] = datetime.utcnow().isoformat()
            set_crawler_state(current_state)

            return {
                "status": final_status,
                "session_id": session_id,
                "message": f"Crawling {final_status}",
            }

        if crawl_session:
            crawl_session.status = "running"
            crawl_session.jobs_scraped = jobs_scraped
            crawl_session.jobs_deduplicated = jobs_deduplicated
            db.commit()

        next_batch_number = batch_number + 1
        next_task = start_crawl.apply_async(
            kwargs={
                "session_id": session_id,
                "sources": sources,
                "job_keywords": job_keywords,
                "locations": locations,
                "experience_level": experience_level,
                "job_types": job_types,
                "description": description,
                "continuous": continuous,
                "batch_number": next_batch_number,
            },
            countdown=10,
        )

        current_state["status"] = "running"
        current_state["task_id"] = next_task.id
        current_state["batch_number"] = next_batch_number
        current_state["last_batch_ended_at"] = datetime.utcnow().isoformat()
        set_crawler_state(current_state)

        return {
            "status": "running",
            "session_id": session_id,
            "message": f"Batch {batch_number} completed. Queued batch {next_batch_number}.",
        }

    except Exception as exc:
        logger.error("Crawl failed: %s", exc, exc_info=True)
        current_state = get_crawler_state()
        jobs_scraped = current_state.get("jobs_scraped", 0)
        jobs_deduplicated = current_state.get("jobs_deduplicated", 0)
        if db:
            session = db.query(CrawlSession).filter(CrawlSession.session_id == session_id).first()
            if session:
                session.status = "failed"
                session.error_message = repr(exc)
                session.ended_at = datetime.utcnow()
                session.jobs_scraped = jobs_scraped
                session.jobs_deduplicated = jobs_deduplicated
                db.commit()

        set_crawler_state(
            {
                **current_state,
                "status": "failed",
                "session_id": session_id,
                "task_id": self.request.id,
                "error": repr(exc),
                "ended_at": datetime.utcnow().isoformat(),
            },
        )
        return {"status": "error", "session_id": session_id, "error": repr(exc)}
    finally:
        if db:
            db.close()


@celery_app.task(bind=True, base=CrawlerTask, name="app.tasks.scrapy_tasks.stop_crawl")
def stop_crawl(self):
    try:
        payload = json.loads(REDIS_CLIENT.get(CRAWLER_KEY) or "{}")
        if payload.get("status") in {"stopped", "completed", "failed", "idle"}:
            return {"status": "success", "message": "Crawler is already stopped"}

        payload["status"] = "stopping"
        payload["continuous"] = False
        payload["stop_requested"] = True
        payload["stopped_at"] = datetime.utcnow().isoformat()
        set_crawler_state(payload)
        return {"status": "success", "message": "Crawler stop requested"}
    except Exception as exc:
        logger.error("Error stopping crawler: %s", exc)
        return {"status": "error", "error": str(exc)}


@celery_app.task(name="app.tasks.scrapy_tasks.get_crawler_status")
def get_crawler_status():
    try:
        payload = REDIS_CLIENT.get(CRAWLER_KEY)
        if payload:
            return json.loads(payload)
        return {
            "status": "idle",
            "session_id": None,
            "jobs_scraped": 0,
            "jobs_deduplicated": 0,
        }
    except Exception as exc:
        logger.error("Error getting crawler status: %s", exc)
        return {"status": "error", "error": str(exc)}
