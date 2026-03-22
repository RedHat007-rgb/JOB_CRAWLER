#!/bin/bash

# Stop and remove all containers
echo "🛑 Stopping services..."
docker-compose down -v

echo "✅ All services stopped and cleaned"
