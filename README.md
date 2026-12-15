# ANYTIME

**ANYTIME** is a rental-only, peer-to-peer marketplace where one account supports both **Owner** and **Renter** roles, pickup and return preferences are configured independently (with self-pickup and self-return always available and delivery optional), and every confirmed booking receives a unique **Rental ID** and **Rental Pass** backed by OTP handover, return confirmation, condition evidence, reviews, disputes, and an internal Admin Dashboard.

## Monorepo Structure

```text
ANYTIME/
├── apps/
│   ├── web/              # Owner & Renter Next.js application (port 3000)
│   ├── delivery/         # Delivery partner Next.js interface (port 3001)
│   └── admin/            # Internal admin Next.js dashboard (port 3002)
├── backend/              # Python FastAPI + SQLAlchemy + Alembic + PostgreSQL
├── packages/
│   ├── shared-types/     # Canonical TypeScript domain types & API envelopes
│   ├── api-client/       # Shared typed HTTP client
│   └── design-system/    # Shared tokens, Tailwind preset, and UI primitives
├── infrastructure/       # Docker Compose (Postgres, Redis, MinIO) & Dockerfiles
├── docs/                 # Audit, architecture, DB plan, API plan, roadmap, tracker
├── scripts/              # Monorepo setup and verification scripts
├── .env.example
└── package.json
```

## Technology Stack

- **Frontend:** Next.js (App Router), TypeScript, Tailwind CSS (npm workspaces)
- **Backend:** Python FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, PostgreSQL
- **Infrastructure:** Docker Compose (PostgreSQL 16, Redis 7, MinIO S3-compatible object storage)

## Design System Tokens

- Primary: `#172B40`
- Secondary: `#34495E`
- Accent: `#D99A36`
- Background: `#F2F4F5`
- Surface: `#FFFFFF`
- Text: `#252B32`
- Font: `Inter`

## Quick Start

1. Copy environment variables:
   ```bash
   cp .env.example .env
   ```
2. Install workspace and backend dependencies:
   ```bash
   bash scripts/setup.sh
   ```
3. Start local infrastructure (PostgreSQL, Redis, MinIO):
   ```bash
   docker compose -f infrastructure/docker-compose.yml up -d
   ```
4. Run the backend API:
   ```bash
   cd backend && .venv/bin/uvicorn app.main:app --reload --port 8000
   ```
5. Run frontend apps (in separate terminals):
   ```bash
   npm run dev:web       # http://localhost:3000
   npm run dev:delivery  # http://localhost:3001
   npm run dev:admin     # http://localhost:3002
   ```
6. Run verification checks:
   ```bash
   bash scripts/check.sh
   ```

## Documentation

- [Project Audit](docs/PROJECT_AUDIT.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Database Plan](docs/DATABASE_PLAN.md)
- [API Plan](docs/API_PLAN.md)
- [Development Roadmap](docs/DEVELOPMENT_ROADMAP.md)
- [Task Tracker](docs/TASK_TRACKER.md)
