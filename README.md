# DZ-StageTrack

Internship (stage/PFE) portal for Algerian students and companies.

## Tech Stack

- **Backend**: Django 5.2 + Django REST Framework
- **Database**: PostgreSQL (Neon)
- **Authentication**: JWT (djangorestframework-simplejwt)
- **API Documentation**: drf-spectacular (OpenAPI/Swagger)
- **Password Hashing**: Argon2 (argon2-cffi)
- **Testing**: pytest + pytest-django + factory-boy
- **Code Quality**: black + ruff + pre-commit
- **Deployment**: Render (production)

## Neon Database

- **Project**: `silent-pond-18851013`
- **Organization**: `org-bitter-truth-82032325`
- **Branches**:
  - `production` — Production database (DO NOT USE FOR DEVELOPMENT)
  - `dev` — Development and test database

Connection string is read from `DATABASE_URL` environment variable. Get it from the Neon dashboard: https://console.neon.tech

## Folder Structure

```
DZ-StageTrack/
├── config/                 # Project configuration
│   ├── settings/          # Settings (base, dev, prod, test)
│   ├── urls.py            # Root URL configuration
│   ├── wsgi.py            # WSGI entry point
│   └── asgi.py            # ASGI entry point
├── apps/                   # Django apps
│   ├── core/              # Shared utilities (base models, exceptions, pagination)
│   ├── accounts/          # User authentication & profiles
│   ├── catalog/           # Domain catalogs (University, Specialty, Skill with points)
│   ├── students/          # Student profiles & CVs
│   ├── companies/         # Company profiles (no verification)
│   ├── offers/            # Internship offers
│   ├── applications/      # Student applications
│   ├── matching/          # Matching algorithms & scoring
│   └── integrations/      # External integrations (GitHub)
├── tests/                  # Test suite
│   ├── unit/              # Unit tests
│   └── integration/       # Integration tests
├── manage.py               # Django management script
├── pyproject.toml          # Project configuration (black, ruff, pytest)
├── requirements.txt        # Production dependencies
├── requirements-dev.txt    # Development dependencies
├── .env.example            # Environment variables template
├── .gitignore              # Git ignore rules
├── .pre-commit-config.yaml # Pre-commit hooks
└── README.md               # This file
```

## Layered Architecture

All apps follow a strict layered architecture:

```
Views (thin) → Services (business rules) → Repositories (ORM queries) → Models
```

**Rules:**
- No business logic in views or serializers
- No ORM queries in services
- All database access through repositories
- Services contain pure business logic

## Setup

### Prerequisites

- Python 3.11+
- PostgreSQL (Neon) - connection string from Neon dashboard

### Installation

```bash
# Clone and navigate to project
cd DZ-StageTrack

# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # Linux/Mac
# .venv\Scripts\activate   # Windows

# Install dependencies
pip install -r requirements-dev.txt

# Copy environment template and configure
cp .env.example .env
# Edit .env with your values (especially DATABASE_URL, SECRET_KEY)

# Run initial checks (no migrations yet - custom User model comes in step 2)
python manage.py check

# Run tests
pytest

# Run code quality checks
black --check .
ruff check .

# Start development server
python manage.py runserver
```

## Running Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=apps --cov=config

# Run specific test file
pytest tests/integration/test_health.py
pytest tests/unit/test_exception_handler.py
pytest tests/unit/test_password_hashing.py
```

## Code Quality

```bash
# Format code with black
black .

# Lint with ruff
ruff check . --fix

# Run pre-commit hooks manually
pre-commit run --all-files
```

## API Documentation

- **Swagger UI**: http://localhost:8000/docs/
- **OpenAPI Schema**: http://localhost:8000/schema/

## Health Check

```bash
curl http://localhost:8000/api/v1/health
# Returns: {"status": "ok"}
```

## Auth Endpoints

All endpoints under `/api/v1/auth/`:

| Method | Endpoint | Description | Auth Required |
|--------|----------|-------------|---------------|
| POST | `/auth/register/student` | Register a student account | No |
| POST | `/auth/register/company` | Register a company account | No |
| POST | `/auth/login` | Login and get tokens | No |
| POST | `/auth/refresh` | Refresh access token | No |
| POST | `/auth/logout` | Logout (blacklist refresh token) | Yes |
| GET | `/auth/me` | Get current user info | Yes |

## GitHub Integration Endpoints

Student only, under `/api/v1/students/`:

| Method | Endpoint | Description | Auth Required |
|--------|----------|-------------|---------------|
| GET | `/students/me/github` | Get cached GitHub data (never calls GitHub) | Yes |
| PUT | `/students/me/github` | Set or clear GitHub username (`{"username": "..."}`, empty string clears; changing/clearing deletes the cached snapshot) | Yes |
| POST | `/students/me/github/refresh` | Refresh repositories and languages from GitHub (cache TTL + ETag aware; returns `stale: true` with the old snapshot when GitHub is rate limited or unavailable) | Yes |

The cached GitHub data (or `null`) is also returned as `github` in `GET /api/v1/applications/{id}/candidate`.

## Create Admin User

```bash
python manage.py createsuperuser
# Enter email and password; role is automatically set to ADMIN
```

## Architecture Rules (Enforced in Code Review)

1. **Views** — Thin, only handle HTTP concerns (request/response, status codes)
2. **Services** — Pure business logic, no ORM, no HTTP
3. **Repositories** — All ORM queries, no business logic
4. **Models** — Data structure only, no business logic
5. **Serializers** — Data transformation only, no business logic
6. **Exceptions** — Domain exceptions for business rule violations
7. **Tests** — Unit tests for services, integration tests for views

## Environment Variables

See `.env.example` for all required variables.

| Variable | Description | Required |
|----------|-------------|----------|
| `SECRET_KEY` | Django secret key | Yes |
| `DEBUG` | Debug mode (True/False) | Yes |
| `ALLOWED_HOSTS` | Comma-separated allowed hosts | Yes |
| `DATABASE_URL` | Neon PostgreSQL connection string | Yes |
| `CORS_ALLOWED_ORIGINS` | Comma-separated frontend origins | Yes |
| `JWT_ACCESS_TOKEN_LIFETIME_MINUTES` | Access token lifetime | No (default: 15) |
| `JWT_REFRESH_TOKEN_LIFETIME_DAYS` | Refresh token lifetime | No (default: 7) |
| `JWT_ROTATE_REFRESH_TOKENS` | Rotate refresh tokens on use | No (default: True) |
| `JWT_BLACKLIST_AFTER_ROTATION` | Blacklist old refresh tokens | No (default: True) |
| `THROTTLE_ANON_RATE` | Anonymous user throttle rate | No (default: 100/min) |
| `THROTTLE_USER_RATE` | Authenticated user throttle rate | No (default: 1000/min) |
| `THROTTLE_AUTH_RATE` | Auth endpoints throttle rate | No (default: 10/min) |
| `GITHUB_TOKEN` | GitHub personal access token | No |
| `GITHUB_CACHE_TTL_SECONDS` | GitHub API cache TTL | No (default: 300) |
| `GITHUB_API_TIMEOUT_SECONDS` | GitHub API timeout | No (default: 10) |

## License

MIT