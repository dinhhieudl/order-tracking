#!/bin/bash
# ============================================
# Taobao Smart Tracking & Price Watcher
# Deploy script — commit, push, and deploy
# ============================================

set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$PROJECT_DIR"

echo "=========================================="
echo "  Taobao Tracker — Deploy Script"
echo "=========================================="

# 1. Check prerequisites
echo ""
echo "[1/5] Checking prerequisites..."

if ! command -v git &> /dev/null; then
    echo "❌ Git not installed"
    exit 1
fi

if ! command -v docker &> /dev/null; then
    echo "⚠️  Docker not found — will skip container deploy"
    HAS_DOCKER=false
else
    HAS_DOCKER=true
fi

# 2. Validate .env
echo ""
echo "[2/5] Validating configuration..."

if [ ! -f .env ]; then
    echo "⚠️  .env not found — copying from .env.example"
    cp .env.example .env
    echo "📝 Please edit .env with your credentials before running the tracker"
fi

if [ ! -f credentials.json ]; then
    echo "⚠️  credentials.json not found"
    echo "   Download it from Google Cloud Console and place it in the project root"
fi

# 3. Git operations
echo ""
echo "[3/5] Git operations..."

# Initialize repo if needed
if [ ! -d .git ]; then
    git init
    git remote add origin https://github.com/dinhhieudl/order-tracking.git
    echo "✅ Git repo initialized"
fi

# Stage and commit
git add -A
if git diff --cached --quiet; then
    echo "ℹ️  No changes to commit"
else
    TIMESTAMP=$(date "+%Y-%m-%d %H:%M:%S")
    git commit -m "deploy: update at ${TIMESTAMP}"
    echo "✅ Changes committed"
fi

# Push (requires GitHub token)
if [ -f .github_token ]; then
    TOKEN=$(cat .github_token)
    git remote set-url origin "https://${TOKEN}@github.com/dinhhieudl/order-tracking.git"
    git push -u origin main 2>/dev/null || git push origin HEAD
    echo "✅ Pushed to GitHub"
    # Remove token from remote URL for security
    git remote set-url origin "https://github.com/dinhhieudl/order-tracking.git"
else
    echo "⚠️  .github_token not found — skipping push"
    echo "   To push manually:"
    echo "   git remote set-url origin https://YOUR_TOKEN@github.com/dinhhieudl/order-tracking.git"
    echo "   git push -u origin main"
fi

# 4. Docker deploy
echo ""
echo "[4/5] Docker deployment..."

if [ "$HAS_DOCKER" = true ]; then
    echo "Building and starting containers..."
    docker compose down 2>/dev/null || true
    docker compose up -d --build
    echo "✅ Containers started"
    echo ""
    docker compose ps
else
    echo "⏭️  Skipping Docker deploy"
fi

# 5. Summary
echo ""
echo "=========================================="
echo "  ✅ Deploy Complete!"
echo "=========================================="
echo ""
echo "📊 Dashboard: http://localhost:8501"
echo "📦 Scheduler: Running in background (docker compose logs -f tracker)"
echo ""
echo "Next steps:"
echo "  1. Edit .env with your credentials"
echo "  2. Place credentials.json in project root"
echo "  3. Add tracking orders to Google Sheet (Tracking tab)"
echo "  4. Add products to watch in Google Sheet (PriceWatch tab)"
echo "  5. Run: docker compose up -d"
echo ""
