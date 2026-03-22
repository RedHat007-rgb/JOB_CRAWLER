import hashlib
import json
import logging
import re
from datetime import datetime
from typing import Any, Dict, Optional

import redis
import scrapy

from app.config import settings

logger = logging.getLogger(__name__)

CRAWLER_KEY = "job_crawler:state"


class BaseJobSpider(scrapy.Spider):
    """Base spider for live job scraping with shared filtering helpers."""

    name = "base_job_spider"
    allowed_domains = []
    start_urls = []

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.job_count = 0
        self.error_count = 0
        self.crawler_session_id = kwargs.get("session_id", "manual")
        self.job_keywords = [
            value.strip().lower()
            for value in kwargs.get("job_keywords", []) or []
            if value and value.strip()
        ]
        self.locations = [
            value.strip().lower()
            for value in kwargs.get("locations", []) or []
            if value and value.strip()
        ]
        self.experience_level = (kwargs.get("experience_level") or "").strip().lower()
        self.job_types = [
            value.strip().lower()
            for value in kwargs.get("job_types", []) or []
            if value and value.strip()
        ]
        self.redis_client = redis.Redis.from_url(
            settings.REDIS_URL,
            decode_responses=True,
        )

    def generate_source_hash(self, source: str, source_id: str) -> str:
        combined = f"{source}:{source_id}"
        return hashlib.md5(combined.encode()).hexdigest()

    def clean_text(self, text: Optional[str]) -> str:
        if not text:
            return ""

        text = (
            text.replace("&nbsp;", " ")
            .replace("&#39;", "'")
            .replace("&quot;", '"')
            .replace("\u2013", "-")
            .replace("\u2014", "-")
        )
        return " ".join(text.split()).strip()

    def normalize_token(self, text: Optional[str]) -> str:
        return re.sub(r"[^a-z0-9]", "", self.clean_text(text).lower())

    def extract_salary(self, salary_text: Optional[str]) -> Dict[str, Any]:
        if not salary_text:
            return {"salary_min": None, "salary_max": None, "salary_currency": "USD"}

        normalized = self.clean_text(salary_text).lower().replace("usd", "").replace(",", "")
        normalized = normalized.replace("\u2013", "-").replace("\u2014", "-")

        match = re.search(
            r"\$?\s*(\d+(?:\.\d+)?)\s*(k)?\s*-\s*\$?\s*(\d+(?:\.\d+)?)\s*(k)?",
            normalized,
        )

        if not match:
            return {"salary_min": None, "salary_max": None, "salary_currency": "USD"}

        salary_min = float(match.group(1))
        salary_max = float(match.group(3))

        if match.group(2):
            salary_min *= 1000
        if match.group(4):
            salary_max *= 1000

        return {
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": "USD",
        }

    def normalize_datetime(self, value: Optional[str]):
        if not value:
            return None

        try:
            if isinstance(value, (int, float)):
                timestamp = float(value)
                if timestamp > 10_000_000_000:
                    timestamp /= 1000.0
                return datetime.utcfromtimestamp(timestamp)

            if isinstance(value, str) and value.isdigit():
                timestamp = float(value)
                if timestamp > 10_000_000_000:
                    timestamp /= 1000.0
                return datetime.utcfromtimestamp(timestamp)

            normalized = value.replace("Z", "+00:00")
            if len(normalized) == 10:
                return datetime.fromisoformat(f"{normalized}T00:00:00")
            return datetime.fromisoformat(normalized)
        except ValueError:
            return None

    def matches_filters(
        self,
        *,
        title: str,
        location: str,
        description: str = "",
        experience_level: str = "",
        job_type: str = "",
    ) -> bool:
        haystack = " ".join(
            [
                self.clean_text(title).lower(),
                self.clean_text(description).lower(),
                self.clean_text(experience_level).lower(),
                self.clean_text(job_type).lower(),
            ],
        )
        normalized_location = self.clean_text(location).lower()

        keyword_match = (
            not self.job_keywords or any(keyword in haystack for keyword in self.job_keywords)
        )
        location_match = (
            not self.locations
            or any(target in normalized_location for target in self.locations)
            or (
                "remote" in self.locations
                and "remote" in normalized_location
            )
        )
        experience_match = (
            not self.experience_level
            or self.experience_level in self.clean_text(experience_level).lower()
            or self.experience_level in haystack
        )
        job_type_match = (
            not self.job_types
            or not job_type
            or any(
                self.normalize_token(job_type_value) in self.normalize_token(job_type)
                for job_type_value in self.job_types
            )
        )

        return keyword_match and location_match and experience_match and job_type_match

    def stop_requested(self) -> bool:
        try:
            payload = self.redis_client.get(CRAWLER_KEY)
            if not payload:
                return False

            data = json.loads(payload)
            return data.get("status") == "stopped"
        except Exception:
            return False

    def make_job_item(
        self,
        *,
        title: str,
        company: str,
        location: str,
        description: str,
        source: str,
        source_id: str,
        source_url: str,
        **kwargs,
    ) -> Dict[str, Any]:
        title = self.clean_text(title)
        company = self.clean_text(company)
        location = self.clean_text(location)
        description = self.clean_text(description)

        return {
            "title": title,
            "company_name": company,
            "location": location,
            "description": description,
            "requirements": self.clean_text(kwargs.get("requirements")),
            "source": source,
            "source_id": source_id,
            "source_url": source_url,
            "source_hash": self.generate_source_hash(source, source_id),
            "salary_min": kwargs.get("salary_min"),
            "salary_max": kwargs.get("salary_max"),
            "salary_currency": kwargs.get("salary_currency", "USD"),
            "job_type": kwargs.get("job_type"),
            "experience_level": kwargs.get("experience_level"),
            "posted_at": self.normalize_datetime(kwargs.get("posted_at")),
            "crawled_at": datetime.utcnow().isoformat(),
            "session_id": self.crawler_session_id,
        }

    def closed(self, reason):
        self.logger.info("Spider %s finished with reason=%s", self.name, reason)
        self.logger.info("Jobs scraped=%s errors=%s", self.job_count, self.error_count)
