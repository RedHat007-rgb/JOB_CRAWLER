#!/bin/bash

# 🚀 Job Scraper Quick Start Script

echo "🚀 Starting AI-Powered Job Scraper..."
echo ""

# Check if Docker is installed
if ! command -v docker &> /dev/null; then
    echo "❌ Docker is not installed. Please install Docker first."
    exit 1
fi

# Check if Docker Compose is installed
if ! command -v docker-compose &> /dev/null; then
    echo "❌ Docker Compose is not installed. Please install Docker Compose first."
    exit 1
fi

echo "✅ Docker and Docker Compose found"
echo ""

# Navigate to project root
cd "$(dirname "$0")"

echo "📦 Building Docker images..."
docker-compose build

echo ""
echo "🚀 Starting services..."
docker-compose up -d

echo ""
echo "⏳ Waiting for services to be healthy (30-40 seconds)..."
echo ""

# Wait for services to be ready
for i in {1..40}; do
    if docker-compose exec -T postgres pg_isready -U job_user -d job_scraper_db > /dev/null 2>&1; then
        echo "✅ PostgreSQL ready"
        break
    fi
    if [ $i -eq 40 ]; then
        echo "❌ PostgreSQL failed to start"
        exit 1
    fi
    echo -n "."
    sleep 1
done

sleep 5  # Extra wait for other services

echo ""
echo "✨ All services are running!"
echo ""
echo "📍 Access points:"
echo "   🌐 Frontend:     http://localhost:5173"
echo "   🔌 Backend API:  http://localhost:8000"
echo "   📚 API Docs:     http://localhost:8000/docs"
echo "   🗄️  Database:    localhost:5432"
echo "   🔴 Redis:       localhost:6379"
echo "   🧠 Milvus:      localhost:19530"
echo ""
echo "🎯 Next steps:"
echo "   1. Open http://localhost:5173 in your browser"
echo "   2. Go to the 🤖 Crawler tab"
echo "   3. Select job sources and click ▶️ Start Crawler"
echo "   4. Switch to 🔍 Search tab to see jobs"
echo ""
echo "📋 Useful commands:"
echo "   View logs:        docker-compose logs -f backend"
echo "   Stop services:    docker-compose down"
echo "   Clean everything: docker-compose down -v"
echo ""
echo "✨ Happy job hunting!"
