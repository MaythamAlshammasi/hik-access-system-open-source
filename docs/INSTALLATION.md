# Installation Guide

## Prerequisites

- **Python 3.11+** (3.12 recommended) — [Download](https://www.python.org/downloads/)
- **PostgreSQL 16** (or Docker) — [Download](https://www.postgresql.org/download/)
- **Docker & Docker Compose** (recommended) — [Download](https://docs.docker.com/get-docker/)
- **Git** — [Download](https://git-scm.com/downloads)

### Quick Reference Links

| Tool | Download | Documentation |
|------|----------|---------------|
| Python 3.12 | [python.org/downloads](https://www.python.org/downloads/) | [docs.python.org](https://docs.python.org/3/) |
| PostgreSQL 16 | [postgresql.org/download](https://www.postgresql.org/download/) | [postgresql.org/docs/16](https://www.postgresql.org/docs/16/index.html) |
| Docker Desktop | [docs.docker.com/get-docker](https://docs.docker.com/get-docker/) | [docs.docker.com](https://docs.docker.com/) |
| Git | [git-scm.com/downloads](https://git-scm.com/downloads) | [git-scm.com/doc](https://git-scm.com/doc) |
| OpenSSL | [slproweb.com/products/Win32OpenSSL](https://slproweb.com/products/Win32OpenSSL.html) (Win) | [openssl.org/docs](https://www.openssl.org/docs/) |
| Uvicorn (ASGI) | Installed via `requirements.txt` | [uvicorn.org](https://www.uvicorn.org/) |
| Alembic (Migrations) | Installed via `requirements.txt` | [alembic.sqlalchemy.org](https://alembic.sqlalchemy.org/) |

## Quick Start with Docker (Recommended)

### 1. Clone the Repository

```bash
git clone https://github.com/your-org/hik-access-system.git
cd hik-access-system
```

> **No GitHub repo yet?** [Fork the project](https://github.com/your-org/hik-access-system/fork) or [download the source ZIP](https://github.com/your-org/hik-access-system/archive/refs/heads/main.zip).

### 2. Configure Environment

```bash
cp .env.example .env
```

Edit `.env` with your settings. At minimum, set:

```ini
SECRET_KEY=your-random-64-char-hex-secret
```

Generate a secure key:

```bash
# Linux/macOS
openssl rand -hex 32

# Windows (PowerShell)
[System.Convert]::ToHexString([System.Security.Cryptography.RandomNumberGenerator]::GetBytes(32)).ToLower()
```

> **OpenSSL**: [Download for Windows](https://slproweb.com/products/Win32OpenSSL.html) | Built-in on Linux/macOS

### 3. Start with Docker Compose

```bash
docker compose up --build
```

This starts:
- **PostgreSQL 16** on port `5432`
- **Hik Access System API + Dashboard** on port `8000`

### 4. Access the Application

- **Dashboard**: http://localhost:8000/dashboard
- **API root**: http://localhost:8000/
- **API docs**: http://localhost:8000/docs ([Swagger UI](https://swagger.io/tools/swagger-ui/))
- **ReDoc**: http://localhost:8000/redoc ([ReDoc](https://github.com/Redocly/redoc))

### 5. First-Run Admin Credentials

| Field | Default Value |
|-------|--------------|
| Username | `admin` |
| Password | Value of `BOOTSTRAP_ADMIN_PASSWORD` in `.env` (default: `admin`) |

**Change the password immediately after first login.**

---

## Manual Setup (Without Docker)

### 1. Clone and Configure

```bash
git clone https://github.com/your-org/hik-access-system.git
cd hik-access-system
cp .env.example .env
```

### 2. Set Up PostgreSQL

> **Download & install PostgreSQL 16**: [https://www.postgresql.org/download/](https://www.postgresql.org/download/)

Create the database:

```bash
createdb hikaccess
```

Or via psql:

```sql
CREATE DATABASE hikaccess;
CREATE USER hikaccess WITH PASSWORD 'hikaccess';
GRANT ALL PRIVILEGES ON DATABASE hikaccess TO hikaccess;
```

Update `DATABASE_URL` in `.env`:

```ini
DATABASE_URL=postgresql+asyncpg://hikaccess:hikaccess@localhost:5432/hikaccess
```

### 3. Set Up Python Virtual Environment

> **Download Python 3.11+**: [https://www.python.org/downloads/](https://www.python.org/downloads/)

```bash
python -m venv .venv

# Windows
.venv\Scripts\activate

# Linux/macOS
source .venv/bin/activate

pip install -r requirements.txt
```

### 4. Run Database Migrations

```bash
alembic upgrade head
```

### 5. Start the Application

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

> **Uvicorn**: ASGI server ([docs](https://www.uvicorn.org/)) — installed via `requirements.txt`

---

## Configuration

See the [Configuration Reference](CONFIGURATION.md) for all available environment variables.

## Hikvision Device Setup

See the [Hikvision Device Setup](HIKVISION_SETUP.md) guide to connect your door controller.

## AI Assistant Setup

See the [AI Setup](AI_SETUP.md) guide to configure the multi-provider AI assistant.

## Teams Bot Setup

See the [Teams Setup](TEAMS_SETUP.md) guide to enable Microsoft Teams integration.

## Troubleshooting

| Problem | Likely Cause | Solution |
|---------|-------------|----------|
| `Connection refused` on port 5432 | PostgreSQL not running | Start PostgreSQL or check `docker ps` |
| `Secret key is still the default` warning | `SECRET_KEY` not changed | Generate and set a random `SECRET_KEY` |
| Dashboard returns 404 | Static files not mounted | Run from project root directory |
| `asyncpg` connection errors | `DATABASE_URL` format is wrong | Check the connection string syntax |
| Tables not created | Alembic migration not run | Run `alembic upgrade head` |

## Related Documentation

| Guide | Link |
|-------|------|
| Full environment variable reference | [CONFIGURATION.md](CONFIGURATION.md) |
| Hikvision device setup | [HIKVISION_SETUP.md](HIKVISION_SETUP.md) |
| AI assistant configuration | [AI_SETUP.md](AI_SETUP.md) |
| Microsoft Teams bot setup | [TEAMS_SETUP.md](TEAMS_SETUP.md) |
| Security best practices | [SECURITY.md](SECURITY.md) |
| Upgrading from previous versions | [MIGRATION_GUIDE.md](MIGRATION_GUIDE.md) |

## Quick Reference

| Resource | URL |
|----------|-----|
| [FastAPI Documentation](https://fastapi.tiangolo.com/) | Framework documentation |
| [SQLAlchemy Async](https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html) | Async ORM docs |
| [Alembic](https://alembic.sqlalchemy.org/) | Database migration tool |
| [PostgreSQL 16](https://www.postgresql.org/docs/16/index.html) | Database documentation |
| [Docker Compose](https://docs.docker.com/compose/) | Container orchestration docs |
| [Bootstrap 5](https://getbootstrap.com/docs/5.3/) | UI framework (dashboard) |
| [Chart.js](https://www.chartjs.org/docs/) | Charts (attendance dashboard) |
| [Jinja2](https://jinja.palletsprojects.com/) | Template engine |
| [httpx](https://www.python-httpx.org/) | HTTP client (device adapter) |
| [openpyxl](https://openpyxl.readthedocs.io/) | Excel export library |
