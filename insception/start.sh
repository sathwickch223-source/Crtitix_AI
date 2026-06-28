#!/usr/bin/env bash
# Insception — Quick Start Script
# Usage: ./start.sh

set -e

echo ""
echo "╔══════════════════════════════════════════╗"
echo "║        Insception Backend — Start        ║"
echo "╚══════════════════════════════════════════╝"
echo ""

cd "$(dirname "$0")/backend"

# Check Python version
python_version=$(python3 -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
echo "► Python $python_version detected"

# Create venv if not present
if [ ! -d ".venv" ]; then
  echo "► Creating virtual environment..."
  python3 -m venv .venv
fi

# Activate
source .venv/bin/activate
echo "► Virtual environment active"

# Install deps
echo "► Installing dependencies..."
pip install -r requirements.txt -q

# Run tests
echo ""
echo "► Running test suite..."
python3 tests/test_insception.py

echo ""
echo "► Starting Insception API server..."
echo "   URL: http://localhost:8000"
echo "   Docs: http://localhost:8000/docs"
echo "   Health: http://localhost:8000/health"
echo ""
echo "   Open frontend/index.html in your browser"
echo "   and enter http://localhost:8000 when prompted."
echo ""

uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
