# 🏗️ Job Scraper Architecture & Implementation Guide

## System Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                     USER INTERFACE (React)                      │
│  - Job Search with Filters                                     │
│  - Crawler Control (Start/Stop)                                │
│  - AI Recommendations Dashboard                                │
│  - Salary Prediction Tool                                      │
└─────────────────────────────┬───────────────────────────────────┘
                              │ HTTP/JSON
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│                  FastAPI Backend (Uvicorn)                      │
│  - REST API Endpoints                                           │
│  - Request Validation (Pydantic)                                │
│  - CORS Middleware                                              │
└─────────────────────┬───────────────────────┬───────────────────┘
                      │                       │
                      ↓                       ↓
          ┌──────────────────┐   ┌──────────────────┐
          │  PostgreSQL DB   │   │  Redis Broker    │
          │  - Jobs table    │   │  - Task queue    │
          │  - Companies     │   │  - State store   │
          │  - Locations     │   │  - Caching       │
          │  - CrawlSession  │   └──────────────────┘
          └──────────────────┘           ↑
                      ↑                  │
                      └──────────┬───────┘
                                 │
                        ┌────────▼────────┐
                        │ Celery Workers  │
                        │ (Task Executor) │
                        └────────┬────────┘
                                 │
                    ┌────────────┴────────────┐
                    ↓                         ↓
          ┌──────────────────┐   ┌──────────────────┐
          │ Scrapy Spiders   │   │   Milvus VectorDB│
          │ - LinkedIn       │   │  - Job embeddings│
          │ - Indeed         │   │  - Similarity    │
          │ - Company Pages  │   │    search        │
          │ - Generic Boards │   └──────────────────┘
          └──────────────────┘
                    │
          ┌─────────▼──────────┐
          │ Data Pipelines     │
          │ 1. Validation      │
          │ 2. Cleaning        │
          │ 3. Deduplication   │
          │ 4. DB Insert       │
          │ 5. Embedding Gen   │
          └────────────────────┘
```

---

## 📁 Project Structure

```
test/
├── backend/                          # Python FastAPI backend
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                  # FastAPI app entry point
│   │   ├── config.py                # Configuration settings
│   │   ├── database.py              # SQLAlchemy models + DB setup
│   │   ├── celery_worker.py         # Celery app configuration
│   │   ├── scrapy_pipelines.py      # Data processing pipelines
│   │   │
│   │   ├── api/                     # API endpoints
│   │   │   ├── __init__.py
│   │   │   ├── jobs_routes.py       # Job search, recommendations, salary
│   │   │   └── crawler_routes.py    # Crawler control endpoints
│   │   │
│   │   ├── scrapy_spiders/          # Web scraping
│   │   │   ├── __init__.py
│   │   │   ├── base_spider.py       # Base spider class
│   │   │   └── job_spiders.py       # LinkedIn, Indeed, etc.
│   │   │
│   │   ├── services/                # Business logic
│   │   │   ├── __init__.py
│   │   │   ├── embedding_service.py # SBERT + Milvus
│   │   │   └── job_service.py       # Job processing
│   │   │
│   │   ├── tasks/                   # Celery tasks
│   │   │   ├── __init__.py
│   │   │   └── scrapy_tasks.py      # Crawler orchestration
│   │   │
│   │   ├── models/                  # Database models
│   │   │   └── __init__.py
│   │   │
│   │   └── schemas/                 # Pydantic schemas
│   │       └── __init__.py          # Request/response validation
│   │
│   ├── requirements.txt             # Python dependencies
│   ├── .env.example                 # Environment template
│   └── Dockerfile                   # Backend container
│
├── frontend/                         # React + Vite frontend
│   ├── src/
│   │   ├── api.js                   # API client
│   │   ├── App.jsx                  # Main app component
│   │   ├── main.jsx                 # React entry point
│   │   │
│   │   ├── components/
│   │   │   ├── CrawlerPanel.jsx     # Crawler controls
│   │   │   ├── JobSearch.jsx        # Job search UI
│   │   │   ├── Recommendations.jsx  # AI recommendations
│   │   │   └── SalaryPrediction.jsx # Salary tool
│   │   │
│   │   └── pages/                   # Page components (future)
│   │
│   ├── index.html                   # HTML entry
│   ├── package.json                 # Dependencies
│   ├── vite.config.js              # Build config
│   └── Dockerfile                   # Frontend container
│
├── docker-compose.yml               # Multi-container setup
├── start.sh                        # Quick start script
├── stop.sh                         # Cleanup script
├── README.md                       # Main documentation
├── ARCHITECTURE.md                 # This file
└── .gitignore                      # Git ignore rules
```

---

## 🔄 Data Flow & Processing

### 1️⃣ Crawler Execution Flow

```
User clicks "Start Crawler"
        ↓
POST /api/crawler/start → FastAPI handler
        ↓
Celery task: start_crawl.delay(sources=[...])
        ↓
Task queued to Redis broker
        ↓
Celery worker picks up task
        ↓
Scrapy CrawlerProcess starts
        ↓
Multiple spiders run:
  - LinkedInJobsSpider (LinkedIn jobs from demo)
  - IndeedJobsSpider (Indeed jobs)
  - TechCareersSpider (Company career pages)
  - GenericJobBoardSpider (Stack Overflow, etc.)
        ↓
Each spider yields job items:
  - title, description, company, location
  - salary_min/max, job_type, source_url
  - source, source_id, source_hash (MD5)
        ↓
Items flow through processing pipeline:
  1. DataCleaningPipeline
     - Normalize text (remove extra spaces, HTML entities)
  2. ValidationPipeline
     - Check required fields exist
     - Validate salary ranges
  3. DeduplicationPipeline
     - Check if source_hash exists in DB (PostgreSQL)
     - Skip if duplicate
  4. DatabasePipeline
     - Get/create Company record
     - Get/create Location record
     - Insert Job record into PostgreSQL
     - Generate SBERT embedding
     - Store embedding in Milvus vector DB
        ↓
Jobs now searchable via:
  - Full-text search (PostgreSQL GIN index)
  - Semantic similarity (Milvus vector search)
  - Metadata filters (job_type, salary, location, etc.)
```

### 2️⃣ Job Search Flow

```
User enters search params:
  - query: "Python Developer"
  - location: "San Francisco"
  - salary_min: 100000
        ↓
GET /api/jobs/search?query=...&location=...&salary_min=...
        ↓
FastAPI handler:
  1. Build SQLAlchemy query
  2. Apply filters:
     - Full-text search on title + description
     - Location matching (city/country)
     - Salary range filter
  3. Order by posted_at DESC
  4. Paginate (skip, limit)
        ↓
Execute query on PostgreSQL
        ↓
Fetch results with relationships:
  - job.company (joined)
  - job.location (joined)
        ↓
Serialize to JSON + return 200 OK
        ↓
Frontend renders job cards
  - Shows title, company, location
  - Salary range, job type
  - Description snippet
  - "View Job" button links to source_url
```

### 3️⃣ AI Recommendations Flow

```
User creates profile:
  - skills: ["Python", "React", "AWS"]
  - experience_years: 5
  - desired_roles: ["Senior Developer"]
  - desired_locations: ["San Francisco"]
  - salary_min: 150000
        ↓
POST /api/jobs/recommendations
        ↓
FastAPI handler:
  1. Create user profile embedding via SBERT
     - Concatenate: "Skills: Python, React, AWS..."
     - Pass to sentence-transformers model
     - Get 768-dim vector
  2. Query Milvus for similar job embeddings
     - search(user_embedding, top_k=20, metric=COSINE)
     - Returns: [(job_id, similarity_score), ...]
  3. Fetch job details from PostgreSQL
  4. Filter by constraints:
     - salary_min <= job.salary_max
     - employment_type matches
     - location matches
  5. Return top-10 with match scores
        ↓
JSON response with:
  - job details (title, company, location, salary)
  - match_score (0.0-1.0)
  - match_explanation
        ↓
Frontend displays:
  - Match percentage (100 * score)
  - Color-coded match cards
  - "Apply Now" button
```

### 4️⃣ Salary Prediction Flow

```
User requests prediction:
  - job_title: "Senior Python Developer"
  - location: "San Francisco"
  - experience_level: "Senior"
        ↓
POST /api/jobs/salary-prediction
        ↓
SalaryPredictionService.predict_salary():
  1. Query PostgreSQL for similar jobs:
     - MATCH title ~ job_title
     - JOIN locations WHERE city LIKE location
     - Filter by experience_level
     - LIMIT 100
  2. Extract salary data from matches:
     - salary_min array, salary_max array
  3. Calculate statistics:
     - mean(salary_min) → predicted_min
     - mean(salary_max) → predicted_max
     - confidence = min(0.95, 0.5 + sample_size/200)
        ↓
Return:
  {
    "predicted_salary_min": 200000,
    "predicted_salary_max": 280000,
    "confidence": 0.82,
    "data_points": 45
  }
        ↓
Frontend displays:
  - Min/max sliders
  - Average salary
  - Confidence percentage
```

---

## 🗃️ Database Schema Details

### Jobs Table (Primary)

```sql
CREATE TABLE jobs (
  id BIGSERIAL PRIMARY KEY,

  -- Job Content
  title VARCHAR(500) NOT NULL,
  description TEXT NOT NULL,
  requirements TEXT,

  -- Relationships
  company_id BIGINT REFERENCES companies(id),
  location_id BIGINT REFERENCES locations(id),

  -- Compensation
  salary_min NUMERIC(10,2),
  salary_max NUMERIC(10,2),
  salary_currency VARCHAR(10) DEFAULT 'USD',

  -- Classification
  job_type VARCHAR(50),  -- Full-time, Part-time, etc.
  experience_level VARCHAR(50),  -- Entry, Mid, Senior

  -- Source Tracking
  source VARCHAR(100) NOT NULL,  -- linkedin, indeed, etc.
  source_id VARCHAR(255),  -- External job ID
  source_url VARCHAR(2000) UNIQUE,  -- Link to job
  source_hash VARCHAR(64) UNIQUE,  -- MD5(source:source_id)

  -- Timestamps
  posted_at TIMESTAMP,
  crawled_at TIMESTAMP DEFAULT NOW(),
  created_at TIMESTAMP DEFAULT NOW(),
  updated_at TIMESTAMP DEFAULT NOW(),

  -- Deduplication
  is_duplicate BOOLEAN DEFAULT FALSE,
  duplicate_of_id BIGINT REFERENCES jobs(id),

  -- Milvus Reference
  embedding_id VARCHAR(100),

  -- Indexes
  INDEX idx_source (source, source_id),
  INDEX idx_salary_range (salary_min, salary_max),
  INDEX idx_posted_at (posted_at DESC),
  INDEX idx_job_type (job_type),
  INDEX idx_experience (experience_level),
  FULLTEXT INDEX idx_description (description)
);
```

### Companies Table

```sql
CREATE TABLE companies (
  id INTEGER PRIMARY KEY AUTO_INCREMENT,
  name VARCHAR(255) UNIQUE NOT NULL,
  description TEXT,
  website VARCHAR(500),
  industry VARCHAR(100),
  employees_count VARCHAR(50),
  created_at TIMESTAMP DEFAULT NOW(),
  updated_at TIMESTAMP DEFAULT NOW(),

  INDEX idx_name (name)
);
```

### Locations Table

```sql
CREATE TABLE locations (
  id INTEGER PRIMARY KEY AUTO_INCREMENT,
  city VARCHAR(100),
  state VARCHAR(100),
  country VARCHAR(100) NOT NULL,
  country_code VARCHAR(5),
  latitude FLOAT,
  longitude FLOAT,
  created_at TIMESTAMP DEFAULT NOW(),

  INDEX idx_city_country (city, country)
);
```

### CrawlSessions Table

```sql
CREATE TABLE crawl_sessions (
  id INTEGER PRIMARY KEY AUTO_INCREMENT,
  session_id VARCHAR(100) UNIQUE NOT NULL,
  status VARCHAR(50),  -- running, completed, failed
  started_at TIMESTAMP DEFAULT NOW(),
  ended_at TIMESTAMP,
  jobs_scraped INTEGER DEFAULT 0,
  jobs_deduplicated INTEGER DEFAULT 0,
  error_message TEXT,
  created_at TIMESTAMP DEFAULT NOW(),

  INDEX idx_session_id (session_id)
);
```

---

## 🤖 Embedding & Vector Database (Milvus)

### Job Embedding Process

```
Job: "Senior Python Developer at Google in Mountain View"
     ↓
Combine text fields:
  "Job Title: Senior Python Developer
   Company: Google
   Location: Mountain View
   Description: Build scalable systems..."
     ↓
Pass to SBERT model (all-mpnet-base-v2):
  sentence-transformers.encode(combined_text)
     ↓
768-dimensional vector (FloatVector)
  [0.123, -0.456, 0.789, ..., 0.234]
     ↓
Store in Milvus collection:
  {
    "id": embedding_id,
    "job_id": 12345,
    "embedding": [0.123, -0.456, ...],
    "title": "Senior Python Developer",
    "company": "Google",
    "location": "Mountain View",
    "source": "linkedin",
    "timestamp": 1705330800
  }
     ↓
Index on "embedding" field (IVF_FLAT):
  - Metric: COSINE
  - nlist: 1024 (partition clusters)
```

### Similarity Search Process

```
User profile embedding:
  Skills: Python, React, AWS
  Experience: 5 years
  Title: Senior Developer
     ↓
SBERT encode user profile text
     ↓
768-dim vector: [0.111, 0.222, ...]
     ↓
Milvus search:
  collection.search(
    data=[user_vector],
    anns_field="embedding",
    metric_type="COSINE",
    param={"nprobe": 10},
    limit=20
  )
     ↓
Results: [(job_id, distance), ...]
  - distance = COSINE distance (0-2)
  - similarity = 1 - distance (0-1)
     ↓
Sort by similarity DESC
     ↓
Fetch job details from PostgreSQL
```

---

## 🔧 Configuration & Deployment

### Environment Variables (backend/.env)

```
DATABASE_URL=postgresql://user:pass@localhost:5432/job_scraper_db
REDIS_URL=redis://localhost:6379/0
MILVUS_HOST=localhost
MILVUS_PORT=19530
CELERY_BROKER=redis://localhost:6379/0
CELERY_BACKEND=redis://localhost:6379/1
API_HOST=0.0.0.0
API_PORT=8000
LOG_LEVEL=INFO
EMBEDDING_MODEL=all-mpnet-base-v2
EMBEDDING_DIMENSION=768
```

### Docker Services

| Service    | Port  | Purpose          |
| ---------- | ----- | ---------------- |
| Frontend   | 5173  | React dev server |
| Backend    | 8000  | FastAPI Uvicorn  |
| PostgreSQL | 5432  | Primary database |
| Redis      | 6379  | Message broker   |
| Milvus     | 19530 | Vector database  |

---

## 🎯 Key Design Decisions

### 1. Why PostgreSQL over NoSQL?

- **Relational data:** Jobs → Companies, Locations
- **Complex queries:** JOINs, full-text search, range queries
- **ACID compliance:** Data integrity for financial/job data
- **Full-text search:** Native GIN indexes

### 2. Why Milvus for Embeddings?

- **Fast vector similarity:** 1M vectors in <200ms
- **Scalable:** Handles billion-scale vectors
- **Open-source:** No vendor lock-in
- **Easy to integrate:** Python SDK

### 3. Why Celery for Task Queue?

- **Distributed:** Multiple workers can run in parallel
- **Retry logic:** Auto-retry failed scrapes
- **Scheduling:** Can add cron jobs later
- **Monitoring:** Easy task state tracking

### 4. Why SBERT for Embeddings?

- **Semantic understanding:** Captures job meaning, not just keywords
- **Pre-trained:** Domain knowledge from millions of sentence pairs
- **Fast:** Inference in ~5ms per job
- **768-dim:** Good balance of speed vs. accuracy

### 5. Deduplication Strategy

- **Primary (Fast):** MD5 hash of (source + source_id)
  - Detects exact duplicates instantly
  - ~O(1) lookup via unique index
- **Secondary (Semantic):** SBERT similarity >90%
  - Catches similar jobs from different sources
  - ~O(k) where k = number of results

---

## 🔐 Security Considerations

### Current (Testing)

- ❌ No authentication (open API)
- ❌ No rate limiting
- ✅ Data validation via Pydantic
- ✅ CORS enabled for localhost

### Production Recommendations

- ✅ Add JWT authentication
- ✅ Implement rate limiting (Redis counter)
- ✅ Use HTTPS/TLS
- ✅ Database connection SSL
- ✅ Secret management (AWS Secrets Manager)
- ✅ API key rotation
- ✅ Request signing for spiders

---

## 📊 Performance Metrics

### Expected Performance

- **Search query:** <200ms for 1M jobs
- **Job recommendation:** <500ms (includes embedding)
- **Salary prediction:** <100ms
- **Crawler throughput:** 10-50 jobs/second (with 3 workers)
- **Deduplication:** <5ms per job (MD5 index lookup)

### Scaling Strategies

- **More Celery workers:** Add more containers
- **PostgreSQL sharding:** Partition by date/source
- **Milvus clustering:** Horizontal scaling built-in
- **Redis persistence:** Replicatable for HA
- **Frontend CDN:** Cache static assets

---

## 🚀 Future Enhancements

1. **Real-time Updates**
   - WebSocket for live crawler status
   - Push notifications for new matches

2. **Advanced ML**
   - Cross-encoder reranking for top-10
   - Resume matching (PDF parsing)
   - Salary negotiation simulator

3. **More Sources**
   - AngelList, Levels.fyi, Blind
   - GitHub Jobs, Dev.to
   - Company Glassdoor reviews

4. **User Features**
   - Save favorite jobs
   - Email alerts for new matches
   - Resume upload & auto-matching
   - Interview Q&A preparation

5. **Analytics**
   - Market trends (salary by location/role)
   - Hiring velocity (jobs added/week)
   - Company hiring patterns

---

## 🐛 Known Limitations

1. **Demo Spider Data:** Current spiders yield mock data (no actual scraping)
   - To enable: Integrate Zyte API or Playwright for JS-heavy sites
   - Respect robots.txt and terms of service

2. **Embedding Generation:** Runs synchronously during insertion
   - Optimize: Move to background Celery task

3. **Salary Prediction:** Simple mean calculation
   - Enhance: Add location-weighted algorithm, experience curve

4. **No Real-time Sync:** Changes to external sites not reflected
   - Solution: Implement incremental crawls + delta sync

---

## 📚 References & Resources

- **FastAPI:** https://fastapi.tiangolo.com/
- **Celery:** https://docs.celeryproject.io/
- **Scrapy:** https://docs.scrapy.org/
- **SBERT:** https://www.sbert.net/
- **Milvus:** https://milvus.io/docs/
- **PostgreSQL:** https://www.postgresql.org/docs/

---

**Built with 🚀 Silicon Valley Engineering Principles**
