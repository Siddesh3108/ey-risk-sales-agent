#!/usr/bin/env bash
set -e

echo "==> Installing Python backend dependencies..."
pip install -r backend/requirements.txt

echo "==> Building React frontend..."
cd frontend
npm install
npm run build
cd ..

echo "==> Starting FastAPI + built frontend on port ${PORT:-8000}..."
cd backend
exec uvicorn main:app --host 0.0.0.0 --port "${PORT:-8000}"
