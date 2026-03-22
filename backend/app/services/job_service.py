import logging
from typing import Tuple, Optional
from sqlalchemy.orm import Session
from sqlalchemy import func
from decimal import Decimal

from app.database import Job

logger = logging.getLogger(__name__)


class SalaryPredictionService:
    """Predict salary based on job title, location, and experience"""
    
    @staticmethod
    def predict_salary(db: Session, job_title: str, location: str, 
                      experience_level: Optional[str] = None,
                      company_id: Optional[int] = None) -> Tuple[float, float, float]:
        """
        Predict salary range for a job
        
        Returns:
            Tuple of (salary_min, salary_max, confidence)
        """
        try:
            # Query for similar jobs
            query = db.query(Job).filter(
                (Job.title.ilike(f"%{job_title}%")) |
                (Job.title.ilike(f"%{job_title.split()[0]}%")),  # Match first word
                Job.salary_min.isnot(None),
                Job.salary_max.isnot(None),
            )
            
            # Apply location filter if provided
            if location:
                from app.database import Location
                query = query.join(Location).filter(
                    (Location.city.ilike(f"%{location}%")) |
                    (Location.country.ilike(f"%{location}%"))
                )
            
            # Apply experience filter if provided
            if experience_level:
                query = query.filter(Job.experience_level.ilike(f"%{experience_level}%"))
            
            # Get matching jobs
            similar_jobs = query.limit(100).all()
            
            if not similar_jobs:
                # Fallback: return broad average
                avg_job = db.query(
                    func.avg(Job.salary_min),
                    func.avg(Job.salary_max)
                ).filter(
                    Job.salary_min.isnot(None),
                    Job.salary_max.isnot(None)
                ).first()
                
                if avg_job[0]:
                    base_min = float(avg_job[0])
                    base_max = float(avg_job[1])
                    confidence = 0.3  # Low confidence
                else:
                    # Default fallback
                    base_min, base_max = 60000, 120000
                    confidence = 0.1
                
                return base_min, base_max, confidence
            
            # Calculate statistics from similar jobs
            salaries_min = [float(job.salary_min) for job in similar_jobs]
            salaries_max = [float(job.salary_max) for job in similar_jobs]
            
            predicted_min = sum(salaries_min) / len(salaries_min)
            predicted_max = sum(salaries_max) / len(salaries_max)
            
            # Confidence based on number of data points
            data_points = len(similar_jobs)
            confidence = min(0.95, 0.5 + (data_points / 200))  # Max 0.95 confidence
            
            logger.debug(f"Predicted salary for {job_title}: ${predicted_min:.0f} - ${predicted_max:.0f}")
            
            return predicted_min, predicted_max, confidence
        
        except Exception as e:
            logger.error(f"Error predicting salary: {e}")
            return 60000.0, 120000.0, 0.2


class DeduplicationService:
    """Detect and manage duplicate jobs"""
    
    @staticmethod
    def generate_hash(source: str, source_id: str) -> str:
        """Generate MD5 hash for job deduplication"""
        import hashlib
        combined = f"{source}:{source_id}"
        return hashlib.md5(combined.encode()).hexdigest()
    
    @staticmethod
    def is_duplicate(db: Session, source_hash: str) -> bool:
        """Check if job with same hash already exists"""
        existing = db.query(Job).filter(Job.source_hash == source_hash).first()
        return existing is not None
    
    @staticmethod
    def find_semantic_duplicates(embedding_service, embedding: any, 
                                 threshold: float = 0.90) -> list:
        """Find semantically similar jobs using embeddings"""
        try:
            matches = embedding_service.search_similar_jobs(embedding, top_k=5)
            duplicates = [job_id for job_id, score in matches if score >= threshold]
            return duplicates
        except Exception as e:
            logger.error(f"Error finding semantic duplicates: {e}")
            return []


class DataValidationService:
    """Validate job data before insertion"""
    
    @staticmethod
    def validate_job_data(job_data: dict) -> Tuple[bool, Optional[str]]:
        """
        Validate job posting data
        
        Returns:
            Tuple of (is_valid, error_message)
        """
        required_fields = ["title", "description", "company_name", "source", "source_hash"]
        
        # Check required fields
        for field in required_fields:
            if field not in job_data or not job_data[field]:
                return False, f"Missing required field: {field}"
        
        # Validate title
        if len(job_data["title"]) < 3 or len(job_data["title"]) > 500:
            return False, "Title must be between 3 and 500 characters"
        
        # Validate description
        if len(job_data["description"]) < 50:
            return False, "Description must be at least 50 characters"
        
        # Validate salary if provided
        if "salary_min" in job_data and "salary_max" in job_data:
            if job_data["salary_min"] and job_data["salary_max"]:
                if job_data["salary_min"] > job_data["salary_max"]:
                    return False, "Salary min cannot be greater than max"
                
                # Sanity check
                if job_data["salary_min"] < 10000 or job_data["salary_max"] > 10000000:
                    return False, "Salary outside reasonable range"
        
        return True, None
    
    @staticmethod
    def clean_text(text: str) -> str:
        """Clean and normalize text"""
        if not text:
            return ""
        
        # Remove extra whitespace
        text = " ".join(text.split())
        
        # Remove common HTML artifacts
        text = text.replace("&nbsp;", " ").replace("&#39;", "'").replace("&quot;", '"')
        
        return text.strip()


logger = logging.getLogger(__name__)
