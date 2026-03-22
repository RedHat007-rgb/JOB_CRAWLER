import logging
import re
import json
import html
from typing import Generator

from scrapy import Request

from app.scrapy_spiders.base_spider import BaseJobSpider

logger = logging.getLogger(__name__)


class OpenAIJobsSpider(BaseJobSpider):
    """Scrape live jobs from OpenAI's public Ashby board."""

    name = "openai_jobs"
    allowed_domains = ["jobs.ashbyhq.com", "cdn.ashbyprd.com", "app.ashbyhq.com"]
    start_urls = ["https://jobs.ashbyhq.com/openai"]

    def start_requests(self) -> Generator[Request, None, None]:
        yield Request(self.start_urls[0], callback=self.parse)

    def parse(self, response):
        match = re.search(
            r"window\.__appData\s*=\s*(\{.*?\})\s*;\s*fetch\(",
            response.text,
            re.S,
        )

        if not match:
            logger.warning("OpenAI Ashby data blob not found")
            return

        payload = json.loads(match.group(1))
        postings = payload.get("jobBoard", {}).get("jobPostings", [])

        for posting in postings:
            if self.stop_requested():
                break

            location_names = [posting.get("locationName", "")]
            location_names.extend(
                secondary.get("locationName", "")
                for secondary in posting.get("secondaryLocations", [])
            )
            location_text = " | ".join(filter(None, location_names)) or "Remote"
            description = self.clean_text(
                f"{posting.get('departmentName', 'General')} / "
                f"{posting.get('teamName', 'General team')} role at OpenAI. "
                f"Employment type: {posting.get('employmentType', 'FullTime')}. "
                f"Location: {location_text}. "
                f"Compensation: {posting.get('compensationTierSummary') or 'Not listed'}."
            )
            employment_type = posting.get("employmentType", "")
            compensation = posting.get("compensationTierSummary", "")

            if not self.matches_filters(
                title=posting.get("title", ""),
                location=location_text,
                description=description,
                job_type=employment_type,
            ):
                continue

            yield self.make_job_item(
                title=posting.get("title", ""),
                company="OpenAI",
                location=location_text,
                description=description,
                source="openai_ashby",
                source_id=posting.get("id", posting.get("jobId", "")),
                source_url=f"https://jobs.ashbyhq.com/openai?jobId={posting.get('id')}",
                job_type=employment_type,
                posted_at=posting.get("publishedDate"),
                **self.extract_salary(compensation),
            )
            self.job_count += 1


class YCombinatorJobsSpider(BaseJobSpider):
    """Scrape public Work at a Startup jobs embedded on Y Combinator's jobs page."""

    name = "yc_jobs"
    allowed_domains = ["www.ycombinator.com"]
    start_urls = ["https://www.ycombinator.com/jobs"]

    def start_requests(self) -> Generator[Request, None, None]:
        yield Request(self.start_urls[0], callback=self.parse)

    def parse(self, response):
        page = html.unescape(response.text or "")
        marker = '"jobPostings":'
        marker_index = page.find(marker)
        if marker_index == -1:
            logger.warning("Y Combinator job postings blob not found")
            return

        array_start = page.find("[", marker_index)
        if array_start == -1:
            logger.warning("Y Combinator jobs array start not found")
            return

        try:
            postings, _ = json.JSONDecoder().raw_decode(page[array_start:])
        except json.JSONDecodeError:
            logger.warning("Unable to decode Y Combinator jobs payload")
            return

        for posting in postings:
            if self.stop_requested():
                break

            title = posting.get("title", "")
            location = posting.get("location", "Remote")
            job_type = posting.get("type", "")
            company_name = posting.get("companyName", "Y Combinator Startup")
            salary_text = posting.get("salaryRange", "")
            skills = ", ".join(posting.get("skills", []) or [])
            description = self.clean_text(
                f"{posting.get('companyOneLiner', '')} "
                f"Role: {posting.get('prettyRole', '')} / {posting.get('roleSpecificType', '')}. "
                f"Type: {job_type}. "
                f"Experience: {posting.get('minExperience', 'Not listed')}. "
                f"Visa: {posting.get('visa', 'Not listed')}. "
                f"Skills: {skills or 'Not listed'}. "
                f"Salary: {salary_text or 'Not listed'}."
            )

            if not self.matches_filters(
                title=title,
                location=location,
                description=description,
                experience_level=posting.get("minExperience", ""),
                job_type=job_type,
            ):
                continue

            source_path = posting.get("url", "")
            source_url = (
                source_path
                if source_path.startswith("http")
                else f"https://www.ycombinator.com{source_path}"
            )

            yield self.make_job_item(
                title=title,
                company=company_name,
                location=location,
                description=description,
                source="yc_jobs",
                source_id=str(posting.get("id", source_url)),
                source_url=source_url,
                job_type=job_type,
                experience_level=posting.get("minExperience"),
                posted_at=None,
                **self.extract_salary(salary_text),
            )
            self.job_count += 1


class GreenhouseJobsSpider(BaseJobSpider):
    """Base spider for curated Greenhouse boards."""

    board_token = ""
    company_name = ""
    source_name = ""

    @property
    def board_url(self) -> str:
        return f"https://boards-api.greenhouse.io/v1/boards/{self.board_token}/jobs?content=true"

    def start_requests(self) -> Generator[Request, None, None]:
        yield Request(self.board_url, callback=self.parse)

    def parse(self, response):
        payload = json.loads(response.text or "{}")
        postings = payload.get("jobs", [])

        if not postings:
            logger.warning("Greenhouse jobs payload not found for %s", self.board_token)
            return

        for posting in postings:
            if self.stop_requested():
                break

            title = posting.get("title", "")
            location = (posting.get("location") or {}).get("name", "Remote")
            departments = posting.get("departments", []) or []
            department_path = " / ".join(
                department.get("name", "")
                for department in departments
                if department.get("name")
            ).strip(" /")
            metadata = posting.get("metadata", []) or []
            metadata_bits = [
                f"{meta.get('name')}: {meta.get('value')}"
                for meta in metadata
                if meta.get("name") and meta.get("value")
            ]
            description_html = html.unescape(posting.get("content", ""))
            description_text = re.sub(r"<[^>]+>", " ", description_html)
            description = self.clean_text(
                f"{description_text} "
                f"Live opening from {self.company_name}'s public Greenhouse board. "
                f"Department: {department_path or 'General'}. "
                f"Location: {location}. "
                f"Metadata: {' | '.join(metadata_bits) or 'Not listed'}. "
                f"Published at: {posting.get('updated_at', 'recently')}."
            )

            if not self.matches_filters(
                title=title,
                location=location,
                description=description,
            ):
                continue

            yield self.make_job_item(
                title=title,
                company=self.company_name,
                location=location,
                description=description,
                source=self.source_name,
                source_id=str(posting.get("id")),
                source_url=posting.get("absolute_url", self.board_url),
                posted_at=posting.get("updated_at"),
            )
            self.job_count += 1


class LeverJobsSpider(BaseJobSpider):
    """Base spider for curated Lever public feeds."""

    company_handle = ""
    company_name = ""
    source_name = ""

    @property
    def postings_url(self) -> str:
        return f"https://api.lever.co/v0/postings/{self.company_handle}?mode=json"

    def start_requests(self) -> Generator[Request, None, None]:
        yield Request(self.postings_url, callback=self.parse)

    def parse(self, response):
        postings = json.loads(response.text or "[]")
        if not isinstance(postings, list) or not postings:
            logger.warning("Lever jobs payload not found for %s", self.company_handle)
            return

        for posting in postings:
            if self.stop_requested():
                break

            title = posting.get("text", "")
            categories = posting.get("categories", {}) or {}
            location = categories.get("location", "Remote")
            team = categories.get("team", "")
            commitment = categories.get("commitment", "")
            description = self.clean_text(
                f"{re.sub(r'<[^>]+>', ' ', posting.get('descriptionPlain', '') or '')} "
                f"Live opening from {self.company_name}'s public Lever feed. "
                f"Team: {team or 'General'}. "
                f"Location: {location}. "
                f"Commitment: {commitment or 'Not listed'}."
            )

            if not self.matches_filters(
                title=title,
                location=location,
                description=description,
                job_type=commitment,
            ):
                continue

            yield self.make_job_item(
                title=title,
                company=self.company_name,
                location=location,
                description=description,
                source=self.source_name,
                source_id=str(posting.get("id")),
                source_url=posting.get("hostedUrl", self.postings_url),
                job_type=commitment,
                posted_at=posting.get("createdAt"),
            )
            self.job_count += 1


class SmartRecruitersJobsSpider(BaseJobSpider):
    """Base spider for curated SmartRecruiters public feeds."""

    company_handle = ""
    company_name = ""
    source_name = ""
    page_limit = 100

    def start_requests(self) -> Generator[Request, None, None]:
        yield Request(self.page_url(0), callback=self.parse)

    def page_url(self, offset: int) -> str:
        return (
            "https://api.smartrecruiters.com/v1/companies/"
            f"{self.company_handle}/postings?offset={offset}&limit={self.page_limit}"
        )

    def parse(self, response):
        payload = json.loads(response.text or "{}")
        postings = payload.get("content", []) or []
        total_found = int(payload.get("totalFound", 0) or 0)
        offset = int(payload.get("offset", 0) or 0)
        limit = int(payload.get("limit", self.page_limit) or self.page_limit)

        if not postings and offset == 0:
            logger.warning("SmartRecruiters jobs payload not found for %s", self.company_handle)
            return

        for posting in postings:
            if self.stop_requested():
                break

            title = posting.get("name", "")
            location = posting.get("location", {}).get("city") or posting.get("location", {}).get("region") or posting.get("location", {}).get("country", "Remote")
            department = posting.get("department", {}).get("label", "")
            job_type = posting.get("typeOfEmployment", {}).get("label", "")
            experience_level = posting.get("experienceLevel", {}).get("label", "")
            released_date = posting.get("releasedDate")
            full_location = ", ".join(
                value
                for value in [
                    posting.get("location", {}).get("city"),
                    posting.get("location", {}).get("region"),
                    posting.get("location", {}).get("country"),
                ]
                if value
            ) or location
            description = self.clean_text(
                f"Live opening from {self.company_name}'s public SmartRecruiters feed. "
                f"Department: {department or 'General'}. "
                f"Location: {full_location}. "
                f"Employment: {job_type or 'Not listed'}. "
                f"Experience: {experience_level or 'Not listed'}."
            )

            if not self.matches_filters(
                title=title,
                location=full_location,
                description=description,
                experience_level=experience_level,
                job_type=job_type,
            ):
                continue

            yield self.make_job_item(
                title=title,
                company=self.company_name,
                location=full_location,
                description=description,
                source=self.source_name,
                source_id=str(posting.get("id")),
                source_url=posting.get("ref", self.page_url(offset)),
                job_type=job_type,
                experience_level=experience_level,
                posted_at=released_date,
            )
            self.job_count += 1

        next_offset = offset + limit
        if next_offset < total_found and not self.stop_requested():
            yield Request(self.page_url(next_offset), callback=self.parse)


class RedditJobsSpider(GreenhouseJobsSpider):
    name = "reddit_jobs"
    allowed_domains = ["boards-api.greenhouse.io"]
    board_token = "reddit"
    company_name = "Reddit"
    source_name = "reddit_greenhouse"


class DatadogJobsSpider(GreenhouseJobsSpider):
    name = "datadog_jobs"
    allowed_domains = ["boards-api.greenhouse.io"]
    board_token = "datadog"
    company_name = "Datadog"
    source_name = "datadog_greenhouse"


class FigmaJobsSpider(GreenhouseJobsSpider):
    name = "figma_jobs"
    allowed_domains = ["boards-api.greenhouse.io"]
    board_token = "figma"
    company_name = "Figma"
    source_name = "figma_greenhouse"


class AirbnbJobsSpider(GreenhouseJobsSpider):
    name = "airbnb_jobs"
    allowed_domains = ["boards-api.greenhouse.io"]
    board_token = "airbnb"
    company_name = "Airbnb"
    source_name = "airbnb_greenhouse"


class CoinbaseJobsSpider(GreenhouseJobsSpider):
    name = "coinbase_jobs"
    allowed_domains = ["boards-api.greenhouse.io"]
    board_token = "coinbase"
    company_name = "Coinbase"
    source_name = "coinbase_greenhouse"


class HubSpotJobsSpider(GreenhouseJobsSpider):
    name = "hubspot_jobs"
    allowed_domains = ["boards-api.greenhouse.io"]
    board_token = "hubspot"
    company_name = "HubSpot"
    source_name = "hubspot_greenhouse"


class DropboxJobsSpider(GreenhouseJobsSpider):
    name = "dropbox_jobs"
    allowed_domains = ["boards-api.greenhouse.io"]
    board_token = "dropbox"
    company_name = "Dropbox"
    source_name = "dropbox_greenhouse"


class AffirmJobsSpider(GreenhouseJobsSpider):
    name = "affirm_jobs"
    allowed_domains = ["boards-api.greenhouse.io"]
    board_token = "affirm"
    company_name = "Affirm"
    source_name = "affirm_greenhouse"


class LyftJobsSpider(GreenhouseJobsSpider):
    name = "lyft_jobs"
    allowed_domains = ["boards-api.greenhouse.io"]
    board_token = "lyft"
    company_name = "Lyft"
    source_name = "lyft_greenhouse"


class FaireJobsSpider(GreenhouseJobsSpider):
    name = "faire_jobs"
    allowed_domains = ["boards-api.greenhouse.io"]
    board_token = "faire"
    company_name = "Faire"
    source_name = "faire_greenhouse"


class VercelJobsSpider(GreenhouseJobsSpider):
    name = "vercel_jobs"
    allowed_domains = ["boards-api.greenhouse.io"]
    board_token = "vercel"
    company_name = "Vercel"
    source_name = "vercel_greenhouse"


class StripeJobsSpider(GreenhouseJobsSpider):
    name = "stripe_jobs"
    allowed_domains = ["boards-api.greenhouse.io"]
    board_token = "stripe"
    company_name = "Stripe"
    source_name = "stripe_greenhouse"


class RobinhoodJobsSpider(GreenhouseJobsSpider):
    name = "robinhood_jobs"
    allowed_domains = ["boards-api.greenhouse.io"]
    board_token = "robinhood"
    company_name = "Robinhood"
    source_name = "robinhood_greenhouse"


class DiscordJobsSpider(GreenhouseJobsSpider):
    name = "discord_jobs"
    allowed_domains = ["boards-api.greenhouse.io"]
    board_token = "discord"
    company_name = "Discord"
    source_name = "discord_greenhouse"


class CloudflareJobsSpider(GreenhouseJobsSpider):
    name = "cloudflare_jobs"
    allowed_domains = ["boards-api.greenhouse.io"]
    board_token = "cloudflare"
    company_name = "Cloudflare"
    source_name = "cloudflare_greenhouse"


class BrexJobsSpider(GreenhouseJobsSpider):
    name = "brex_jobs"
    allowed_domains = ["boards-api.greenhouse.io"]
    board_token = "brex"
    company_name = "Brex"
    source_name = "brex_greenhouse"


class PalantirJobsSpider(LeverJobsSpider):
    name = "palantir_jobs"
    allowed_domains = ["api.lever.co"]
    company_handle = "palantir"
    company_name = "Palantir"
    source_name = "palantir_lever"


class AchieversJobsSpider(LeverJobsSpider):
    name = "achievers_jobs"
    allowed_domains = ["api.lever.co"]
    company_handle = "achievers"
    company_name = "Achievers"
    source_name = "achievers_lever"


class PointClickCareJobsSpider(LeverJobsSpider):
    name = "pointclickcare_jobs"
    allowed_domains = ["api.lever.co"]
    company_handle = "pointclickcare"
    company_name = "PointClickCare"
    source_name = "pointclickcare_lever"


class WiseJobsSpider(SmartRecruitersJobsSpider):
    name = "wise_jobs"
    allowed_domains = ["api.smartrecruiters.com"]
    company_handle = "Wise"
    company_name = "Wise"
    source_name = "wise_smartrecruiters"


class VisaJobsSpider(SmartRecruitersJobsSpider):
    name = "visa_jobs"
    allowed_domains = ["api.smartrecruiters.com"]
    company_handle = "Visa"
    company_name = "Visa"
    source_name = "visa_smartrecruiters"


class PagerDutyJobsSpider(SmartRecruitersJobsSpider):
    name = "pagerduty_jobs"
    allowed_domains = ["api.smartrecruiters.com"]
    company_handle = "PagerDuty"
    company_name = "PagerDuty"
    source_name = "pagerduty_smartrecruiters"


class HelloFreshJobsSpider(SmartRecruitersJobsSpider):
    name = "hellofresh_jobs"
    allowed_domains = ["api.smartrecruiters.com"]
    company_handle = "HelloFresh"
    company_name = "HelloFresh"
    source_name = "hellofresh_smartrecruiters"
