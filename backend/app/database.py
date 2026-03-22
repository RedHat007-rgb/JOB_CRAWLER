from sqlalchemy import create_engine, Column, Integer, String, Text, Float, DateTime, Index, ForeignKey, Numeric, Boolean
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from datetime import datetime
import os

from app.config import settings

# Database setup
engine = create_engine(
    settings.DATABASE_URL,
    echo=False,
    pool_size=20,
    max_overflow=40,
    connect_args={"connect_timeout": 10}
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class Company(Base):
    """Company information (normalized)"""
    __tablename__ = "companies"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), unique=True, nullable=False, index=True)
    description = Column(Text, nullable=True)
    website = Column(String(500), nullable=True)
    industry = Column(String(100), nullable=True)
    employees_count = Column(String(50), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    jobs = relationship("Job", back_populates="company")
    
    __table_args__ = (
        Index("idx_company_name", "name"),
    )


class Location(Base):
    """Location information (normalized)"""
    __tablename__ = "locations"
    
    id = Column(Integer, primary_key=True, index=True)
    city = Column(String(100), nullable=True, index=True)
    state = Column(String(100), nullable=True, index=True)
    country = Column(String(100), nullable=False, index=True)
    country_code = Column(String(5), nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    jobs = relationship("Job", back_populates="location")
    
    __table_args__ = (
        Index("idx_location_city_country", "city", "country"),
    )


class Job(Base):
    """Job postings (core table)"""
    __tablename__ = "jobs"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Job details
    title = Column(String(500), nullable=False, index=True)
    description = Column(Text, nullable=False)
    requirements = Column(Text, nullable=True)
    
    # Company reference
    company_id = Column(Integer, ForeignKey("companies.id"), index=True)
    company = relationship("Company", back_populates="jobs")
    
    # Location reference
    location_id = Column(Integer, ForeignKey("locations.id"), index=True)
    location = relationship("Location", back_populates="jobs")
    
    # Salary information
    salary_min = Column(Numeric(10, 2), nullable=True)
    salary_max = Column(Numeric(10, 2), nullable=True)
    salary_currency = Column(String(10), default="USD")
    
    # Job metadata
    job_type = Column(String(50), nullable=True, index=True)  # Full-time, Part-time, Contract, etc.
    experience_level = Column(String(50), nullable=True)  # Entry, Mid, Senior, Executive
    
    # Source tracking
    source = Column(String(100), nullable=False, index=True)  # linkedin, indeed, company_site, etc.
    source_id = Column(String(255), nullable=True)  # External ID from source
    source_url = Column(String(2000), nullable=True, unique=True)
    source_hash = Column(String(64), unique=True, nullable=False, index=True)  # MD5 for dedup
    
    # Timestamps
    posted_at = Column(DateTime, nullable=True, index=True)
    crawled_at = Column(DateTime, default=datetime.utcnow, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Deduplication
    is_duplicate = Column(Boolean, default=False)
    duplicate_of_id = Column(Integer, ForeignKey("jobs.id"), nullable=True)
    
    # Embedding reference (stored in Milvus, referenced by job_id)
    embedding_id = Column(String(100), nullable=True)
    
    __table_args__ = (
        Index("idx_source_external", "source", "source_id"),
        Index("idx_salary_range", "salary_min", "salary_max"),
        Index("idx_job_type", "job_type"),
        Index("idx_posted_at", "posted_at"),
        Index("idx_experience_level", "experience_level"),
    )


class CrawlSession(Base):
    """Track scraping sessions"""
    __tablename__ = "crawl_sessions"
    
    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String(100), unique=True, index=True)
    status = Column(String(50), default="running")  # running, completed, failed, stopped
    started_at = Column(DateTime, default=datetime.utcnow)
    ended_at = Column(DateTime, nullable=True)
    jobs_scraped = Column(Integer, default=0)
    jobs_deduplicated = Column(Integer, default=0)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


def init_db():
    """Initialize database with all tables"""
    Base.metadata.create_all(bind=engine)
    print("✅ Database tables created successfully")


def get_db():
    """Dependency for getting DB session"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
