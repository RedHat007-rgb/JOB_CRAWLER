# ⚡ Quick Start Guide

## 🚀 Get Started in 5 Minutes

### Option 1: Using Docker Compose (Easiest) ✅

```bash
# 1. Navigate to project
cd /Users/basanireddy/Desktop/test

# 2. Start all services
docker-compose up -d

# 3. Wait for services (30-40 seconds)
docker-compose ps

# 4. Open in browser
# Frontend: http://localhost:5173
# API Docs: http://localhost:8000/docs
```

**That's it!** All services will be running with one command.

---

## 📋 Manual Setup (If Not Using Docker)

### Prerequisites

- Python 3.11+
- Node.js 18+
- PostgreSQL 15+
- Redis 7+

### Backend Setup

```bash
# Navigate to backend
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Start PostgreSQL (ensure it's running)
# Mac: brew services start postgresql
# Linux: sudo systemctl start postgresql

# Start Redis (in another terminal)
# Mac: brew services start redis
# Linux: sudo systemctl start redis

# Export database URL
export DATABASE_URL="postgresql+psycopg2://postgres:password@localhost:5432/job_scraper_db"

# Initialize database
python -c "from app.database import init_db; init_db()"

# Start FastAPI server (Terminal 1)
uvicorn app.main:app --reload

# Start Celery worker (Terminal 2)
celery -A app.celery_worker worker --loglevel=info
```

### Frontend Setup

```bash
# Navigate to frontend
cd frontend

# Install dependencies
npm install

# Start dev server
npm run dev

# Open http://localhost:5173
```

---

## 🎯 Using the Application

### Step 1: Scrape Jobs

1. Open http://localhost:5173
2. Click **🤖 Crawler** tab
3. Select job sources:
   - ✅ LinkedIn
   - ✅ Indeed
   - ✅ Company Careers
   - ✅ Generic Job Boards
4. Click **▶️ Start Crawler**
5. Watch status update

### Step 2: Search Jobs

1. Click **🔍 Search** tab
2. Enter search criteria:
   - Job title: "Python Developer"
   - Location: "San Francisco"
   - Experience: "Senior"
   - Salary range: $100k - $200k
3. Click **🔍 Search Jobs**
4. Browse results (20 jobs per page)
5. Click **View Job** to apply

### Step 3: Get AI Recommendations

1. Click **✨ AI Recommendations** tab
2. Create your profile:
   - Skills: "Python, React, AWS"
   - Experience: 5 years
   - Desired roles: "Senior Developer, Tech Lead"
   - Location: "San Francisco"
   - Min salary: $150,000
3. Click **✨ Get AI Recommendations**
4. View personalized matches with % fit scores

### Step 4: Predict Salaries

1. Click **💰 Salary Prediction** tab
2. Enter:
   - Job title: "Senior Python Developer"
   - Location: "San Francisco"
   - Experience level: "Senior"
3. Click **📊 Predict Salary**
4. See estimated range & confidence

---

## 🔌 API Endpoints (For Developers)

### Crawler Control

```bash
# Start crawling
curl -X POST http://localhost:8000/api/crawler/start \
  -H "Content-Type: application/json" \
  -d '{
    "sources": ["linkedin", "indeed"],
    "description": "Manual crawl"
  }'

# Get status
curl http://localhost:8000/api/crawler/status

# Stop crawler
curl -X POST http://localhost:8000/api/crawler/stop
```

### Job Search

```bash
# Search with filters
curl "http://localhost:8000/api/jobs/search?query=python&location=NYC&salary_min=100000&limit=20"

# Get specific job
curl http://localhost:8000/api/jobs/123
```

### AI Features

```bash
# Get recommendations
curl -X POST http://localhost:8000/api/jobs/recommendations \
  -H "Content-Type: application/json" \
  -d '{
    "skills": ["Python", "React"],
    "experience_years": 5,
    "desired_roles": ["Senior Developer"],
    "desired_locations": ["San Francisco"]
  }'

# Predict salary
curl -X POST http://localhost:8000/api/jobs/salary-prediction \
  -H "Content-Type: application/json" \
  -d '{
    "job_title": "Senior Python Developer",
    "location": "San Francisco",
    "experience_level": "Senior"
  }'
```

---

## 🐛 Troubleshooting

### "Connection refused" errors

**PostgreSQL not running?**

```bash
# Mac
brew services start postgresql
createdb job_scraper_db -U postgres

# Linux
sudo systemctl start postgresql
sudo -u postgres createdb job_scraper_db

# Docker
docker-compose restart postgres
```

**Redis not running?**

```bash
# Mac
brew services start redis

# Linux
sudo systemctl start redis-server

# Docker
docker-compose restart redis
```

**Milvus not ready?**

- Milvus takes 60+ seconds to start
- Wait longer and retry
- Check logs: `docker-compose logs milvus`

### Frontend can't connect to backend

```bash
# Check backend is running
curl http://localhost:8000/health

# Check CORS settings in backend/app/config.py
CORS_ORIGINS: ["http://localhost:5173", "*"]

# Check frontend proxy in frontend/vite.config.js
proxy: {
  '/api': {
    target: 'http://localhost:8000',
    changeOrigin: true,
  }
}
```

### Scrapy/Celery errors

```bash
# Check Celery worker is running
ps aux | grep celery

# View logs
docker-compose logs celery_worker

# Restart worker
docker-compose restart celery_worker
```

---

## 📊 Database Access

### Via Docker

```bash
# Access PostgreSQL
docker-compose exec postgres psql -U job_user -d job_scraper_db

# Useful queries
SELECT COUNT(*) FROM jobs;
SELECT * FROM jobs LIMIT 5;
SELECT source, COUNT(*) FROM jobs GROUP BY source;
```

### Direct Connection

```bash
psql -U job_user -h localhost -d job_scraper_db -c "SELECT COUNT(*) FROM jobs;"
```

---

## 🛑 Stopping Services

### Using Docker

```bash
# Stop all services (keep data)
docker-compose stop

# Stop and remove containers
docker-compose down

# Stop and delete all data
docker-compose down -v
```

### Manual Processes

```bash
# Kill FastAPI
pkill -f "uvicorn app.main"

# Kill Celery
pkill -f "celery.*worker"

# Stop PostgreSQL (Mac)
brew services stop postgresql

# Stop Redis (Mac)
brew services stop redis
```

---

## 📈 Next Steps

1. **Customize Job Sources**
   - Edit `backend/app/scrapy_spiders/job_spiders.py`
   - Add real LinkedIn/Indeed scraping with Zyte API
   - Add company-specific career page scrapers

2. **Enable Real Scraping**
   - Sign up for Zyte API (ethical scraping)
   - Replace demo job data with actual HTML parsing
   - Implement browser automation with Playwright

3. **Production Deployment**
   - Deploy to AWS/Azure with Docker
   - Set up CI/CD with GitHub Actions
   - Add monitoring & alerting
   - Scale Celery workers as needed

4. **Enhance AI Features**
   - Train custom job embedding model
   - Add resume upload & parsing
   - Implement cross-encoder reranking
   - Add salary negotiation prediction

---

## 💡 Pro Tips

- **Check API Docs:** http://localhost:8000/docs (interactive Swagger UI)
- **Monitor Database:** Use pgAdmin or DBeaver for visual exploration
- **Redis CLI:** `redis-cli` to inspect cache/queue status
- **Celery Flower:** `pip install flower` then `celery -A app.celery_worker flower`
- **Real-time Logs:** `docker-compose logs -f backend` (follow logs)

---

## 🎓 Learning Resources

- **FastAPI Tutorial:** https://fastapi.tiangolo.com/learn/
- **Celery Guide:** https://docs.celeryproject.io/en/stable/getting-started/
- **Scrapy Tutorial:** https://docs.scrapy.org/en/latest/intro/tutorial.html
- **React Hooks:** https://react.dev/reference/react
- **PostgreSQL Docs:** https://www.postgresql.org/docs/15/

---

**You're all set! Start scraping and matching jobs with AI! 🚀**
