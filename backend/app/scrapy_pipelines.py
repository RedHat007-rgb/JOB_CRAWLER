import json
import logging
from typing import Any, Dict

import redis
from itemadapter import ItemAdapter
from scrapy.exceptions import DropItem

from app.config import settings
from app.database import Company, Job, Location, SessionLocal
from app.services.job_service import DataValidationService, DeduplicationService

logger = logging.getLogger(__name__)

CRAWLER_KEY = "job_crawler:state"

try:
    from app.services.embedding_service import get_embedding_service

    EMBEDDING_PIPELINE_AVAILABLE = True
except Exception as exc:
    logger.warning("Embedding pipeline disabled: %s", exc)
    get_embedding_service = None
    EMBEDDING_PIPELINE_AVAILABLE = False


def update_crawler_metric(metric_name: str, increment: int = 1) -> None:
    try:
        client = redis.Redis.from_url(settings.REDIS_URL, decode_responses=True)
        payload = client.get(CRAWLER_KEY)
        if not payload:
            return

        data = json.loads(payload)
        data[metric_name] = int(data.get(metric_name, 0)) + increment
        client.set(CRAWLER_KEY, json.dumps(data))
    except Exception as exc:
        logger.debug("Unable to update crawler metric %s: %s", metric_name, exc)


class ValidationPipeline:
    def process_item(self, item: Dict[str, Any], spider):
        adapter = ItemAdapter(item)
        is_valid, error_msg = DataValidationService.validate_job_data(dict(adapter))
        if not is_valid:
            logger.warning("Invalid job data: %s", error_msg)
            raise DropItem(f"Invalid data: {error_msg}")
        return item


class DeduplicationPipeline:
    def __init__(self):
        self.db = SessionLocal()
        self.duplicates_count = 0

    def process_item(self, item: Dict[str, Any], spider):
        adapter = ItemAdapter(item)
        source_hash = adapter.get("source_hash")
        if DeduplicationService.is_duplicate(self.db, source_hash):
            self.duplicates_count += 1
            update_crawler_metric("jobs_deduplicated")
            raise DropItem(f"Duplicate job: {source_hash}")
        return item

    def close_spider(self, spider):
        logger.info("Duplicates filtered: %s", self.duplicates_count)
        self.db.close()


class DatabasePipeline:
    def __init__(self):
        self.db = SessionLocal()
        self.jobs_inserted = 0
        self.errors = 0
        self.embedding_service = (
            get_embedding_service() if EMBEDDING_PIPELINE_AVAILABLE and get_embedding_service else None
        )

    def process_item(self, item: Dict[str, Any], spider):
        adapter = ItemAdapter(item)

        try:
            company_name = adapter.get("company_name", "Unknown")
            company = self.db.query(Company).filter(Company.name == company_name).first()
            if not company:
                company = Company(name=company_name)
                self.db.add(company)
                self.db.flush()

            location = self._get_or_create_location(adapter.get("location", "Remote"))

            job = Job(
                title=adapter.get("title"),
                description=adapter.get("description"),
                requirements=adapter.get("requirements"),
                company_id=company.id,
                location_id=location.id,
                salary_min=adapter.get("salary_min"),
                salary_max=adapter.get("salary_max"),
                salary_currency=adapter.get("salary_currency", "USD"),
                job_type=adapter.get("job_type"),
                experience_level=adapter.get("experience_level"),
                source=adapter.get("source"),
                source_id=adapter.get("source_id"),
                source_url=adapter.get("source_url"),
                source_hash=adapter.get("source_hash"),
                posted_at=adapter.get("posted_at"),
                is_duplicate=False,
                duplicate_of_id=None,
            )

            self.db.add(job)
            self.db.flush()

            if self.embedding_service:
                try:
                    embedding_id, embedding = self.embedding_service.embed_job(
                        job_id=job.id,
                        title=job.title,
                        description=job.description,
                        company=company.name,
                        location=adapter.get("location", "Remote"),
                        source=job.source,
                    )
                    job.embedding_id = str(embedding_id)
                    self.embedding_service.store_job_embedding(
                        job_id=job.id,
                        embedding_id=embedding_id,
                        embedding=embedding,
                        title=job.title,
                        company=company.name,
                        location=adapter.get("location", "Remote"),
                        source=job.source,
                    )
                except Exception as exc:
                    logger.warning("Embedding creation skipped for job %s: %s", job.id, exc)

            self.db.commit()
            self.jobs_inserted += 1
            update_crawler_metric("jobs_scraped")
            return item

        except Exception as exc:
            self.db.rollback()
            self.errors += 1
            logger.error("Error inserting job: %s", exc)
            raise DropItem(f"Database error: {exc}")

    def _get_or_create_location(self, location_str: str) -> Location:
        parts = [part.strip() for part in (location_str or "Remote").split(",") if part.strip()]

        if not parts:
            city = None
            country = "Remote"
        elif len(parts) == 1:
            city = None if parts[0].lower() == "remote" else None
            country = parts[0]
        else:
            city = parts[0]
            country = parts[-1]

        existing = self.db.query(Location).filter(
            Location.city == city,
            Location.country == country,
        ).first()
        if existing:
            return existing

        location = Location(
            city=city,
            state=None,
            country=country,
            country_code=None,
        )
        self.db.add(location)
        self.db.flush()
        return location

    def close_spider(self, spider):
        logger.info("Database pipeline closed. jobs_inserted=%s errors=%s", self.jobs_inserted, self.errors)
        self.db.close()


class DataCleaningPipeline:
    def process_item(self, item: Dict[str, Any], spider):
        adapter = ItemAdapter(item)
        for field in ["title", "description", "company_name", "location", "requirements"]:
            if field in adapter:
                adapter[field] = DataValidationService.clean_text(adapter.get(field, ""))
        return item
