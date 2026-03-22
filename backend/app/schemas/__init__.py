from pydantic import BaseModel, HttpUrl
from datetime import datetime
from typing import Optional, List


# Company Schemas
class CompanyBase(BaseModel):
    name: str
    description: Optional[str] = None
    website: Optional[str] = None
    industry: Optional[str] = None


class CompanyCreate(CompanyBase):
    pass


class CompanyResponse(CompanyBase):
    id: int
    created_at: datetime
    
    class Config:
        from_attributes = True


# Location Schemas
class LocationBase(BaseModel):
    city: Optional[str] = None
    state: Optional[str] = None
    country: str
    country_code: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None


class LocationCreate(LocationBase):
    pass


class LocationResponse(LocationBase):
    id: int
    
    class Config:
        from_attributes = True


# Job Schemas
class JobBase(BaseModel):
    title: str
    description: str
    requirements: Optional[str] = None
    salary_min: Optional[float] = None
    salary_max: Optional[float] = None
    salary_currency: str = "USD"
    job_type: Optional[str] = None
    experience_level: Optional[str] = None


class JobCreate(JobBase):
    company_id: int
    location_id: int
    source: str
    source_id: Optional[str] = None
    source_url: Optional[str] = None
    source_hash: str
    posted_at: Optional[datetime] = None


class JobUpdate(BaseModel):
    salary_min: Optional[float] = None
    salary_max: Optional[float] = None
    is_duplicate: Optional[bool] = None
    duplicate_of_id: Optional[int] = None


class JobResponse(JobBase):
    id: int
    company_id: int
    location_id: int
    source: str
    source_id: Optional[str] = None
    source_url: Optional[str] = None
    posted_at: Optional[datetime] = None
    crawled_at: datetime
    created_at: datetime
    is_duplicate: bool
    duplicate_of_id: Optional[int] = None
    company: Optional[CompanyResponse] = None
    location: Optional[LocationResponse] = None
    match_score: Optional[float] = None  # For recommendation responses
    
    class Config:
        from_attributes = True


class JobDetailResponse(JobResponse):
    """Extended job response with full details"""
    pass


class JobSearchRequest(BaseModel):
    query: Optional[str] = None
    location: Optional[str] = None
    job_type: Optional[str] = None
    experience_level: Optional[str] = None
    salary_min: Optional[float] = None
    salary_max: Optional[float] = None
    company_id: Optional[int] = None
    posted_after: Optional[datetime] = None
    skip: int = 0
    limit: int = 20
    sort_by: str = "posted_at"  # posted_at, relevance, salary_max


class JobSearchResponse(BaseModel):
    total: int
    jobs: List[JobResponse]
    page: int
    per_page: int


# Crawler Schemas
class CrawlerStatusResponse(BaseModel):
    status: str  # running, idle, stopped
    session_id: Optional[str] = None
    jobs_scraped: int = 0
    jobs_deduplicated: int = 0
    started_at: Optional[datetime] = None
    error_message: Optional[str] = None
    continuous: bool = False
    stop_requested: bool = False
    batch_number: int = 0


class CrawlerStartRequest(BaseModel):
    sources: Optional[List[str]] = None  # ["linkedin", "indeed", "company_sites", "generic_board"]
    job_keywords: Optional[List[str]] = None  # e.g., ["Python Developer", "React Engineer"]
    locations: Optional[List[str]] = None  # e.g., ["San Francisco", "New York", "Remote"]
    experience_level: Optional[str] = None  # entry, mid, senior, lead
    job_types: Optional[List[str]] = None  # full-time, part-time, contract, remote
    description: Optional[str] = None  # User description of the crawl
    continuous: bool = True


class CrawlerStopRequest(BaseModel):
    description: Optional[str] = None


# User Profile & Recommendation Schemas
class UserProfileRequest(BaseModel):
    """User profile for job matching"""
    skills: List[str]  # e.g., ["Python", "React", "AWS"]
    experience_years: int
    desired_roles: List[str]  # e.g., ["Senior Developer", "Tech Lead"]
    desired_locations: Optional[List[str]] = None
    salary_min: Optional[float] = None
    employment_type: Optional[List[str]] = None  # Full-time, Remote, etc.


class RecommendationResponse(BaseModel):
    """Job recommendation with match score"""
    job: JobResponse
    match_score: float  # 0.0 to 1.0
    match_explanation: Optional[str] = None


class RecommendationsListResponse(BaseModel):
    total: int
    recommendations: List[RecommendationResponse]
    profile_summary: Optional[str] = None


# Salary Prediction Schema
class SalaryPredictionRequest(BaseModel):
    job_title: str
    location: str
    experience_level: Optional[str] = None
    company_id: Optional[int] = None


class SalaryPredictionResponse(BaseModel):
    predicted_salary_min: float
    predicted_salary_max: float
    currency: str = "USD"
    confidence: float  # 0.0 to 1.0
    data_points: int  # Number of similar jobs analyzed


# Error Schema
class ErrorResponse(BaseModel):
    detail: str
    error_code: Optional[str] = None
    timestamp: datetime = None
    
    class Config:
        populate_by_name = True
