# README: 🚀 AI-Powered Job Scraper

A production-grade, distributed job scraper with AI-powered semantic job matching, intelligent deduplication, and salary predictions.

## 🎯 Features

- **🤖 Distributed Scraping:** Multi-source job aggregation from LinkedIn, Indeed, company career pages, and more
- **🧠 AI Job Matching:** SBERT embeddings for intelligent job recommendations based on user skills
- **💰 Salary Prediction:** Real-time salary range estimation based on ML analysis
- **🔍 Smart Search:** Full-text search with advanced filtering (location, salary, experience, job type)
- **♻️ Smart Deduplication:** MD5 hash + semantic similarity detection to eliminate duplicates
- **⚡ Real-time Updates:** Start/stop crawler controls, live status monitoring
- **📊 Advanced Filtering:** Browse jobs by salary range, experience level, location, and more
- **🏢 Multi-source Aggregation:** Combine jobs from 4+ sources into unified database

## 🛠️ Tech Stack

### Backend

- **FastAPI** - Modern Python web framework
- **Celery** - Distributed task queue for async scraping
- **Scrapy** - Web scraping framework
- **SQLAlchemy** - ORM for database operations
- **PostgreSQL** - Primary data store
- **Redis** - Message broker + caching
- **Milvus** - Vector database for embeddings
- **Sentence Transformers (SBERT)** - Semantic embeddings for job matching

### Frontend

- **React 18** - Modern UI library
- **Vite** - Lightning-fast build tool
- **Axios** - HTTP client
- **CSS-in-JS** - Scoped styling

### Infrastructure

- **Docker & Docker Compose** - Containerization
- **PostgreSQL 15** - Database
- **Redis 7** - Message broker
- **Milvus 2.4** - Vector database

## 🚀 Quick Start

### Prerequisites

- Docker & Docker Compose installed
- 4GB RAM minimum (6GB+ recommended)
- macOS/Linux/Windows with WSL2

### Option 1: Docker Compose (Recommended)

```bash
# Clone/navigate to project
cd /path/to/job_scraper

# Start all services
docker-compose up -d

# Wait for services to be healthy (30-40 seconds)
docker-compose ps

# Access services
- Frontend: http://localhost:5173
- Backend API: http://localhost:8000
- API Docs: http://localhost:8000/docs
```

### Option 2: Manual Setup

#### Backend Setup

```bash
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Create environment file
cp .env.example .env

# Initialize database (make sure PostgreSQL is running)
python -c "from app.database import init_db; init_db()"

# Start FastAPI server
uvicorn app.main:app --reload

# In another terminal, start Celery worker
celery -A app.celery_worker worker --loglevel=info
```

#### Frontend Setup

```bash
cd frontend

# Install dependencies
npm install

# Start development server
npm run dev
```

## 📖 API Endpoints

### Crawler Control

- **POST** `/api/crawler/start` - Start scraping
- **POST** `/api/crawler/stop` - Stop scraper
- **GET** `/api/crawler/status` - Get crawler status

### Job Search

- **GET** `/api/jobs/search` - Search jobs with filters
- **GET** `/api/jobs/{job_id}` - Get job details

### AI Features

- **POST** `/api/jobs/recommendations` - Get AI job recommendations
- **POST** `/api/jobs/salary-prediction` - Predict salary for position

### Health

- **GET** `/health` - API health check
- **GET** `/` - API info

## 💡 Usage Guide

### 1. Start the Crawler

1. Open http://localhost:5173
2. Go to **🤖 Crawler** tab
3. Select desired sources (LinkedIn, Indeed, etc.)
4. Click **▶️ Start Crawler**
5. Monitor progress in status box

### 2. Search Jobs

1. Go to **🔍 Search** tab
2. Enter keywords (job title, skills)
3. Filter by location, salary, experience
4. Click **🔍 Search Jobs**
5. Browse results and click **View Job** to apply

### 3. Get AI Recommendations

1. Go to **✨ AI Recommendations** tab
2. Enter your skills (comma-separated)
3. Add desired roles and experience
4. Click **✨ Get AI Recommendations**
5. Review matches with similarity scores

### 4. Predict Salaries

1. Go to **💰 Salary Prediction** tab
2. Enter job title and location
3. (Optional) Add experience level
4. Click **📊 Predict Salary**
5. View predicted range and confidence

## 🗄️ Database Schema

### Jobs Table

- id, title, description, requirements
- company_id, location_id (foreign keys)
- salary_min, salary_max, salary_currency
- job_type, experience_level
- source, source_id, source_url, source_hash
- posted_at, crawled_at, created_at
- is_duplicate, duplicate_of_id
- embedding_id (references Milvus vector)

### Companies Table

- id, name, description, website
- industry, employees_count
- created_at, updated_at

### Locations Table

- id, city, state, country
- country_code, latitude, longitude
- created_at

### CrawlSessions Table

- id, session_id, status
- started_at, ended_at
- jobs_scraped, jobs_deduplicated
- error_message

## 🔄 Data Flow

```
User clicks "Start Crawler"
    ↓
FastAPI receives POST /api/crawler/start
    ↓
Celery task queued to Redis
    ↓
Celery worker picks up task
    ↓
Scrapy spiders run (LinkedIn, Indeed, etc.)
    ↓
Data flows through pipelines:
  - DataCleaningPipeline (normalize text)
  - ValidationPipeline (validate fields)
  - DeduplicationPipeline (check for duplicates)
  - DatabasePipeline (insert to PostgreSQL + Milvus embeddings)
    ↓
Jobs stored in PostgreSQL
    ↓
Embeddings stored in Milvus
    ↓
Frontend fetches /api/jobs/search
    ↓
Results displayed with AI matching scores
```

## 🎓 Key Concepts

### Deduplication

- **Primary:** MD5 hash of (source + source_id) = unique constraint
- **Secondary:** Semantic similarity - if embeddings >90% similar, marked as duplicate

### AI Matching

- User profile → embedding via SBERT
- Milvus searches for similar job embeddings
- Cosine similarity scores (0-1) indicate match quality

### Salary Prediction

- Query jobs with similar title + location + experience
- Calculate mean/median of salary_min and salary_max
- Confidence score based on sample size

## 📊 Performance Optimization Tips

1. **Increase Celery Workers**

   ```bash
   celery -A app.celery_worker worker --concurrency=4
   ```

2. **Enable PostgreSQL Caching**
   - Add Redis caching layer for search queries
   - Implement full-text search indexes

3. **Milvus Tuning**
   - Increase `nlist` in IVF_FLAT index for faster similarity search
   - Use `IVF_SQ8` instead of IVF_FLAT for better memory usage

4. **Batch Processing**
   - Scrapy can handle 10+ concurrent requests with proper throttling

## 🐛 Troubleshooting

### Postgres Connection Error

```bash
# Check if PostgreSQL is running
docker-compose ps
# Restart services
docker-compose restart postgres backend
```

### Milvus Not Responding

```bash
# Milvus needs time to start (60+ seconds)
# Check logs
docker-compose logs milvus
# Restart if needed
docker-compose restart milvus backend
```

### Celery Worker Not Processing Tasks

```bash
# Check Redis connection
redis-cli ping  # Should return PONG
# Verify Celery worker is running
ps aux | grep celery
# Check Celery logs
celery -A app.celery_worker worker --loglevel=debug
```

### Frontend Can't Connect to Backend

```bash
# Ensure backend is running
curl http://localhost:8000/health
# Check CORS settings in backend/app/config.py
# Verify proxy settings in frontend/vite.config.js
```

## 📚 Documentation

- **API Docs:** Visit http://localhost:8000/docs (Swagger UI)
- **Re Docs:** Visit http://localhost:8000/redoc
- **Source Code:** Well-commented in `backend/` and `frontend/`

## 🚀 Deployment

### To AWS/Azure:

1. Build Docker images
2. Push to container registry (ECR, ACR)
3. Deploy to ECS, EKS, or App Service
4. Set up managed databases (RDS, Azure Database for PostgreSQL)
5. Use hosted Milvus (Zilliz Cloud)

### Example docker-compose for production:

```bash
docker-compose -f docker-compose.yml up -d
# Set resource limits in docker-compose.yml
# Use separate networks for security
# Add nginx reverse proxy
```

## 📝 License

MIT License - Use freely for educational purposes

## 🤝 Contributing

Contributions welcome! Areas to improve:

- Add more job sources (AngelList, Levels.fyi, etc.)
- Implement resume-job matching
- Add email notifications for new matches
- Enhance salary prediction with ML models
- Add user authentication for personalized tracking

## 💬 Support

If you encounter issues:

1. Check docker-compose logs: `docker-compose logs backend`
2. Verify all seeds are healthy: `docker-compose ps`
3. Check API docs: http://localhost:8000/docs
4. Review code comments for implementation details

---

**Built with ❤️ for the modern job seeker** 🚀
