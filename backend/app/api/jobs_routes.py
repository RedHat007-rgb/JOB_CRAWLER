import logging
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, or_, and_
from typing import Optional, List
from datetime import datetime, timedelta

from app.database import get_db, Job, Company, Location
from app.schemas import (
    JobSearchRequest, JobSearchResponse, JobResponse, JobDetailResponse,
    UserProfileRequest, RecommendationResponse, RecommendationsListResponse,
    SalaryPredictionRequest, SalaryPredictionResponse
)
from app.services.job_service import SalaryPredictionService, DataValidationService

# Try to import embedding service, but it's optional
try:
    from app.services.embedding_service import get_embedding_service
    EMBEDDING_SERVICE_AVAILABLE = True
except (ImportError, ModuleNotFoundError) as e:
    logger = logging.getLogger(__name__)
    logger.warning(f"Embedding service not available: {e}. Recommendations will be disabled.")
    EMBEDDING_SERVICE_AVAILABLE = False
    get_embedding_service = None

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/jobs", tags=["Jobs"])


@router.get("/search", response_model=JobSearchResponse)
def search_jobs(
    query: Optional[str] = Query(None, description="Search query (job title, skills, etc.)"),
    location: Optional[str] = Query(None, description="Location filter"),
    job_type: Optional[str] = Query(None, description="Job type (Full-time, Part-time, etc.)"),
    experience_level: Optional[str] = Query(None, description="Experience level"),
    salary_min: Optional[float] = Query(None, ge=0, description="Minimum salary"),
    salary_max: Optional[float] = Query(None, ge=0, description="Maximum salary"),
    company_id: Optional[int] = Query(None, description="Filter by company ID"),
    posted_after: Optional[datetime] = Query(None, description="Jobs posted after this date"),
    skip: int = Query(0, ge=0, description="Pagination offset"),
    limit: int = Query(20, ge=1, le=100, description="Results per page"),
    sort_by: str = Query("posted_at", description="Sort by: posted_at, relevance, salary_max"),
    db: Session = Depends(get_db),
):
    """
    Search for jobs with multiple filters
    
    Example:
    /api/jobs/search?query=python&location=San%20Francisco&salary_min=100000&limit=20
    """
    try:
        # Base query
        query_obj = db.query(Job).filter(Job.is_duplicate == False)
        
        # Full-text search
        if query:
            search_term = f"%{query}%"
            query_obj = query_obj.filter(
                or_(
                    Job.title.ilike(search_term),
                    Job.description.ilike(search_term),
                    Company.name.ilike(search_term),
                )
            )
            query_obj = query_obj.join(Company)
        else:
            query_obj = query_obj.outerjoin(Company)
        
        # Location filter
        if location:
            location_term = f"%{location}%"
            query_obj = query_obj.join(Location).filter(
                or_(
                    Location.city.ilike(location_term),
                    Location.country.ilike(location_term)
                )
            )
        
        # Job type filter
        if job_type:
            query_obj = query_obj.filter(Job.job_type.ilike(f"%{job_type}%"))
        
        # Experience level filter
        if experience_level:
            query_obj = query_obj.filter(Job.experience_level.ilike(f"%{experience_level}%"))
        
        # Salary range filter
        if salary_min is not None:
            query_obj = query_obj.filter(Job.salary_max >= salary_min)
        
        if salary_max is not None:
            query_obj = query_obj.filter(Job.salary_min <= salary_max)
        
        # Company filter
        if company_id:
            query_obj = query_obj.filter(Job.company_id == company_id)
        
        # Posted date filter
        if posted_after:
            query_obj = query_obj.filter(Job.posted_at >= posted_after)
        
        # Get total count before pagination
        total = query_obj.count()
        
        # Sorting
        if sort_by == "salary_max":
            query_obj = query_obj.order_by(Job.salary_max.desc())
        elif sort_by == "relevance":
            # For relevance, prioritize by match in title
            if query:
                query_obj = query_obj.order_by(Job.title.asc())
            else:
                query_obj = query_obj.order_by(Job.posted_at.desc())
        else:  # posted_at (default)
            query_obj = query_obj.order_by(Job.posted_at.desc())
        
        # Pagination
        jobs = query_obj.offset(skip).limit(limit).all()
        
        # Serialize with relationships
        job_responses = []
        for job in jobs:
            job_dict = {
                "id": job.id,
                "title": job.title,
                "description": job.description,
                "requirements": job.requirements,
                "company_id": job.company_id,
                "location_id": job.location_id,
                "salary_min": float(job.salary_min) if job.salary_min else None,
                "salary_max": float(job.salary_max) if job.salary_max else None,
                "salary_currency": job.salary_currency,
                "job_type": job.job_type,
                "experience_level": job.experience_level,
                "source": job.source,
                "source_id": job.source_id,
                "source_url": job.source_url,
                "posted_at": job.posted_at,
                "crawled_at": job.crawled_at,
                "created_at": job.created_at,
                "is_duplicate": job.is_duplicate,
                "duplicate_of_id": job.duplicate_of_id,
                "company": {
                    "id": job.company.id,
                    "name": job.company.name,
                    "description": job.company.description,
                    "website": job.company.website,
                    "industry": job.company.industry,
                    "created_at": job.company.created_at,
                } if job.company else None,
                "location": {
                    "id": job.location.id,
                    "city": job.location.city,
                    "state": job.location.state,
                    "country": job.location.country,
                    "country_code": job.location.country_code,
                    "latitude": job.location.latitude,
                    "longitude": job.location.longitude,
                } if job.location else None,
                "match_score": None,
            }
            job_responses.append(job_dict)
        
        return JobSearchResponse(
            total=total,
            jobs=job_responses,
            page=skip // limit + 1,
            per_page=limit,
        )
    
    except Exception as e:
        logger.error(f"Error searching jobs: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{job_id}", response_model=JobDetailResponse)
def get_job_detail(job_id: int, db: Session = Depends(get_db)):
    """Get detailed information about a specific job"""
    try:
        job = db.query(Job).filter(Job.id == job_id).first()
        
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        
        return JobDetailResponse(
            id=job.id,
            title=job.title,
            description=job.description,
            requirements=job.requirements,
            company_id=job.company_id,
            location_id=job.location_id,
            salary_min=float(job.salary_min) if job.salary_min else None,
            salary_max=float(job.salary_max) if job.salary_max else None,
            salary_currency=job.salary_currency,
            job_type=job.job_type,
            experience_level=job.experience_level,
            source=job.source,
            source_id=job.source_id,
            source_url=job.source_url,
            posted_at=job.posted_at,
            crawled_at=job.crawled_at,
            created_at=job.created_at,
            is_duplicate=job.is_duplicate,
            duplicate_of_id=job.duplicate_of_id,
            company=job.company,
            location=job.location,
        )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting job detail: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/recommendations", response_model=RecommendationsListResponse)
def get_recommendations(
    profile: UserProfileRequest,
    top_k: int = Query(10, ge=1, le=50, description="Number of recommendations"),
    db: Session = Depends(get_db),
):
    """
    Get AI-powered job recommendations based on user profile
    
    Example:
    POST /api/jobs/recommendations
    {
        "skills": ["Python", "React", "AWS"],
        "experience_years": 5,
        "desired_roles": ["Senior Developer", "Tech Lead"],
        "desired_locations": ["San Francisco"],
        "salary_min": 150000
    }
    """
    try:
        # Check if embedding service is available
        if not EMBEDDING_SERVICE_AVAILABLE or get_embedding_service is None:
            # Return a fallback response with basic search
            jobs = db.query(Job).filter(Job.is_duplicate == False).limit(top_k).all()
            recommendations = [
                RecommendationResponse(
                    job=JobResponse(
                        id=job.id,
                        title=job.title,
                        description=job.description,
                        requirements=job.requirements,
                        company_id=job.company_id,
                        location_id=job.location_id,
                        salary_min=float(job.salary_min) if job.salary_min else None,
                        salary_max=float(job.salary_max) if job.salary_max else None,
                        salary_currency=job.salary_currency,
                        job_type=job.job_type,
                        experience_level=job.experience_level,
                        source=job.source,
                        source_id=job.source_id,
                        source_url=job.source_url,
                        posted_at=job.posted_at,
                        crawled_at=job.crawled_at,
                        created_at=job.created_at,
                        is_duplicate=job.is_duplicate,
                        duplicate_of_id=job.duplicate_of_id,
                        company=job.company,
                        location=job.location,
                        match_score=0.7,
                    ),
                    match_score=0.7  # Default score when no AI matching
                )
                for job in jobs
            ]
            
            return RecommendationsListResponse(
                total=len(recommendations),
                recommendations=recommendations,
                profile_summary=f"Profile: {profile.experience_years} years experience, Skills: {', '.join(profile.skills)} [AI matching disabled]"
            )
        
        embedding_service = get_embedding_service()
        
        # Generate user profile embedding
        user_embedding = embedding_service.embed_user_profile(
            skills=profile.skills,
            roles=profile.desired_roles,
            location=profile.desired_locations[0] if profile.desired_locations else "Remote"
        )
        
        # Search for similar jobs
        similar_jobs = embedding_service.search_similar_jobs(
            query_embedding=user_embedding,
            top_k=top_k * 2  # Get more to filter
        )
        
        if not similar_jobs:
            return RecommendationsListResponse(
                total=0,
                recommendations=[],
                profile_summary=f"Profile: {profile.experience_years} years experience, Skills: {', '.join(profile.skills)}"
            )
        
        # Fetch job details and filter
        recommendations = []
        for job_id, match_score in similar_jobs[:top_k]:
            job = db.query(Job).filter(Job.id == job_id, Job.is_duplicate == False).first()
            
            if not job:
                continue
            
            # Apply salary filter
            if profile.salary_min and job.salary_max:
                if float(job.salary_max) < profile.salary_min:
                    continue
            
            # Apply employment type filter
            if profile.employment_type and job.job_type:
                if job.job_type not in profile.employment_type:
                    continue
            
            rec = RecommendationResponse(
                job=JobResponse(
                    id=job.id,
                    title=job.title,
                    description=job.description,
                    requirements=job.requirements,
                    company_id=job.company_id,
                    location_id=job.location_id,
                    salary_min=float(job.salary_min) if job.salary_min else None,
                    salary_max=float(job.salary_max) if job.salary_max else None,
                    salary_currency=job.salary_currency,
                    job_type=job.job_type,
                    experience_level=job.experience_level,
                    source=job.source,
                    source_id=job.source_id,
                    source_url=job.source_url,
                    posted_at=job.posted_at,
                    crawled_at=job.crawled_at,
                    created_at=job.created_at,
                    is_duplicate=job.is_duplicate,
                    duplicate_of_id=job.duplicate_of_id,
                    company=job.company,
                    location=job.location,
                    match_score=match_score,
                ),
                match_score=match_score,
                match_explanation=f"Strong match with your {profile.experience_years}-year experience and skills"
            )
            recommendations.append(rec)
        
        return RecommendationsListResponse(
            total=len(recommendations),
            recommendations=recommendations,
            profile_summary=f"Profile: {profile.experience_years} years experience, Skills: {', '.join(profile.skills)}, Roles: {', '.join(profile.desired_roles)}"
        )
    
    except Exception as e:
        logger.error(f"Error generating recommendations: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/salary-prediction", response_model=SalaryPredictionResponse)
def predict_salary(
    request: SalaryPredictionRequest,
    db: Session = Depends(get_db),
):
    """
    Predict salary range for a job position
    
    Example:
    POST /api/jobs/salary-prediction
    {
        "job_title": "Senior Python Developer",
        "location": "San Francisco",
        "experience_level": "Senior"
    }
    """
    try:
        salary_min, salary_max, confidence = SalaryPredictionService.predict_salary(
            db=db,
            job_title=request.job_title,
            location=request.location,
            experience_level=request.experience_level,
            company_id=request.company_id,
        )
        
        # Count data points used
        data_points = db.query(Job).filter(
            Job.salary_min.isnot(None),
            Job.salary_max.isnot(None),
        ).count()
        
        return SalaryPredictionResponse(
            predicted_salary_min=salary_min,
            predicted_salary_max=salary_max,
            currency="USD",
            confidence=confidence,
            data_points=data_points,
        )
    
    except Exception as e:
        logger.error(f"Error predicting salary: {e}")
        raise HTTPException(status_code=500, detail=str(e))
