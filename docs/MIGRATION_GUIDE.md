# Migration Guide

This guide covers upgrading the Hik Access System between versions.

## General Upgrade Steps

1. **Backup your database** before any migration.
2. **Review release notes** for breaking changes.
3. **Update environment variables** if new configuration options are added.
4. **Pull the latest code** and rebuild.
5. **Run database migrations**.
6. **Verify the application** starts correctly.

### Backup Command

```bash
pg_dump -U hikaccess -h localhost hikaccess > hikaccess_backup_$(date +%Y%m%d).sql
```

---

## Upgrading to v1.0.0

### From any pre-release version

#### Breaking Changes

- **Database schema**: The initial migration (`0001_initial_schema.py`) creates all tables. If you have an existing database without Alembic migrations, you may need to start fresh.
- **Environment variables**: `.env.example` has been restructured. Compare your existing `.env` with the new `.env.example` and add any missing variables.

#### Migration Steps

1. **Backup your database:**
   ```bash
   pg_dump -U hikaccess -h localhost hikaccess > pre_1.0.0_backup.sql
   ```

2. **Update environment variables:**
   - New variables added: `AI_BACKUP_PROVIDER`, `AI_BACKUP_MODEL`, `AI_RATE_LIMIT_PER_MINUTE`, `AI_MAX_TOKENS_PER_CONVERSATION`
   - Renamed: None
   - Removed: None
   - Copy any missing variables from `.env.example` to your `.env`.

3. **Pull latest code and rebuild:**
   ```bash
   git pull origin main
   docker compose up --build -d
   ```

4. **Run migrations:**
   ```bash
   # If running manually (not Docker):
   alembic upgrade head
   
   # For Docker, migrations run automatically on startup.
   ```

5. **Verify:**
   - Check the startup logs for `Hik Access System starting` with no errors.
   - Verify the API responds at `http://localhost:8000/`.
   - Test a few key endpoints.

#### Rollback

If something goes wrong:

```bash
# Restore database
psql -U hikaccess -h localhost hikaccess < pre_1.0.0_backup.sql

# Revert code
git checkout <previous-tag>

# Rebuild and restart
docker compose up --build -d
```

---

## Upgrading to v0.9.0 (Beta)

### From v0.8.x

#### New Features

- AI assistant with multi-provider support
- Teams bot integration
- MCP tools for AI
- Dashboard enhancements

#### Breaking Changes

- **Alembic migrations**: Two new migration files were added:
  - `0002_ai_settings.py` — AI settings table
  - `0003_conversations.py` — Conversation history table
- **New required variables**: None (all new variables are optional)
- **New optional variables**: See `.env.example` for `AI_*`, `BOT_*`, and `OS_MODE_ENABLED`

#### Migration Steps

1. **Backup** your database.
2. **Pull** the latest code.
3. **Review** `.env.example` and add any new variables to your `.env`.
4. **Rebuild** and restart:
   ```bash
   docker compose up --build -d
   ```
5. **Run new migrations:**
   ```bash
   alembic upgrade head
   ```

---

## Database Migration Reference

### Migration Files

| File | Description |
|------|-------------|
| `0001_initial_schema.py` | Initial schema — all core tables |
| `0002_ai_settings.py` | AI settings storage table |
| `0003_conversations.py` | Conversation history and context |

### Checking Migration Status

```bash
alembic current
```

Expected output should show the latest migration head.

### Rolling Back a Migration

```bash
# Roll back one migration
alembic downgrade -1

# Roll back to a specific version
alembic downgrade 0001_initial_schema
```

---

## Docker Migration

When upgrading with Docker Compose:

```bash
# Pull latest code
git pull origin main

# Rebuild and start
docker compose up --build -d

# Check logs
docker compose logs -f app
```

Docker Compose automatically:
- Rebuilds the application image
- Creates new tables via SQLAlchemy `create_all` on startup
- Applies Alembic migrations

---

## Post-Migration Verification Checklist

- [ ] Application starts without errors
- [ ] Dashboard accessible at `/dashboard`
- [ ] API root returns `{"message":"Hik Access System API","version":"1.0.0"}`
- [ ] JWT login works (`POST /api/v1/auth/login`)
- [ ] Employee list returns data (`GET /api/v1/employees`)
- [ ] Attendance records are queryable (`GET /api/v1/attendance`)
- [ ] Device health endpoint responds (`GET /api/v1/device/health`)
- [ ] AI assistant responds (if enabled)
- [ ] Teams bot endpoint is reachable (if enabled)
- [ ] Audit logs are being written
- [ ] No security warnings in startup logs (except expected defaults before configuration)

---

## Environment Variable Compatibility

| Variable | v0.8.x | v0.9.x | v1.0.0 |
|----------|--------|--------|--------|
| `DATABASE_URL` | ✓ | ✓ | ✓ |
| `SECRET_KEY` | ✓ | ✓ | ✓ |
| `LATE_THRESHOLD_HOUR` | ✓ | ✓ | ✓ |
| `DEVICE_HOST` | ✓ | ✓ | ✓ |
| `BOOTSTRAP_ADMIN_PASSWORD` | ✓ | ✓ | ✓ |
| `BOT_ENABLED` | — | ✓ | ✓ |
| `AI_ENABLED` | — | ✓ | ✓ |
| `AI_BACKUP_PROVIDER` | — | — | ✓ |
| `OS_MODE_ENABLED` | — | ✓ | ✓ |

✓ = Supported, — = Not available

## Related Resources

| Resource | Link |
|----------|------|
| Alembic Migration Documentation | [https://alembic.sqlalchemy.org/en/latest/tutorial.html](https://alembic.sqlalchemy.org/en/latest/tutorial.html) |
| PostgreSQL Backup & Restore | [https://www.postgresql.org/docs/16/backup.html](https://www.postgresql.org/docs/16/backup.html) |
| Docker Compose Upgrade Guide | [https://docs.docker.com/compose/production/](https://docs.docker.com/compose/production/) |
| Git Branching & Merging | [https://git-scm.com/book/en/v2/Git-Branching-Basic-Branching-and-Merging](https://git-scm.com/book/en/v2/Git-Branching-Basic-Branching-and-Merging) |
| Semantic Versioning | [https://semver.org/](https://semver.org/) |
