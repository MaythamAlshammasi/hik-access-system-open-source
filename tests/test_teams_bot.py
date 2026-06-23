import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.access_event import AccessEvent
from app.models.employee import Employee
from app.teams_bot.bot import (
    handle_command,
    _parse_date,
    _parse_int_opt,
    _lookup_employee,
)
from app.teams_bot.cards import help_card, attachment, error_card


class TestTeamBotHelpers:
    def test_parse_date_none(self):
        assert _parse_date(None) is not None

    def test_parse_date_empty(self):
        assert _parse_date("") is not None

    def test_parse_date_today(self):
        from datetime import date
        assert _parse_date("today") == date.today()

    def test_parse_date_valid(self):
        from datetime import date
        assert _parse_date("2026-06-19") == date(2026, 6, 19)

    def test_parse_date_invalid_returns_today(self):
        from datetime import date
        assert _parse_date("not-a-date") == date.today()

    def test_parse_int_opt_default(self):
        assert _parse_int_opt(None) == 10

    def test_parse_int_opt_with_flag(self):
        assert _parse_int_opt("-n 5") == 5
        assert _parse_int_opt("today -n 20") == 20

    def test_parse_int_opt_no_flag(self):
        assert _parse_int_opt("today") == 10

    def test_lookup_employee_by_number(self, sample_employee):
        result = _lookup_employee([sample_employee], "EMP001")
        assert result is not None
        assert result["full_name"] == "Test User"

    def test_lookup_employee_by_name(self, sample_employee):
        result = _lookup_employee([sample_employee], "Test User")
        assert result is not None

    def test_lookup_employee_partial_name(self, sample_employee):
        result = _lookup_employee([sample_employee], "Test")
        assert result is not None

    def test_lookup_employee_case_insensitive(self, sample_employee):
        result = _lookup_employee([sample_employee], "test user")
        assert result is not None

    def test_lookup_employee_not_found(self, sample_employee):
        result = _lookup_employee([sample_employee], "NONEXISTENT")
        assert result is None

    def test_lookup_employee_empty_list(self):
        result = _lookup_employee([], "anything")
        assert result is None

    def test_help_card_has_schema(self):
        card = help_card()
        assert "$schema" in card
        assert card["version"] == "1.2"


class TestTeamBotCommands:
    async def test_help_command(self):
        result = await handle_command("help")
        assert result["type"] == "message"
        assert "attachments" in result

    async def test_help_question_mark(self):
        result = await handle_command("?")
        assert result["type"] == "message"

    async def test_help_with_whitespace(self):
        result = await handle_command("  help  ")
        assert result["type"] == "message"

    @pytest.mark.skip(reason="handle_command uses async_session_factory -> real PostgreSQL, not test SQLite")
    async def test_health_command(self):
        result = await handle_command("health")
        assert result["type"] == "message"

    @pytest.mark.skip(reason="handle_command uses async_session_factory -> real PostgreSQL, not test SQLite")
    async def test_health_case_insensitive(self):
        result = await handle_command("HEALTH")
        assert result["type"] == "message"

    @pytest.mark.skip(reason="handle_command uses async_session_factory -> real PostgreSQL, not test SQLite")
    async def test_attendance_today(self, db: AsyncSession, sample_employee):
        from datetime import datetime, timezone
        ev = AccessEvent(event_id="bot:att:001", employee_id=sample_employee.id, event_type="entry", timestamp=datetime.now(timezone.utc))
        db.add(ev)
        await db.flush()
        from app.services.attendance_service import process_event_for_attendance
        await process_event_for_attendance(db, ev)
        await db.commit()

        result = await handle_command("attendance")
        assert result["type"] == "message"

    @pytest.mark.skip(reason="handle_command uses async_session_factory -> real PostgreSQL, not test SQLite")
    async def test_attendance_with_date(self, db: AsyncSession, sample_employee):
        result = await handle_command("attendance 2026-06-19")
        assert result["type"] == "message"

    @pytest.mark.skip(reason="handle_command uses async_session_factory -> real PostgreSQL, not test SQLite")
    async def test_attendance_with_employee_name(self, db: AsyncSession, sample_employee):
        result = await handle_command("attendance Test User")
        assert result["type"] == "message"

    @pytest.mark.skip(reason="handle_command uses async_session_factory -> real PostgreSQL, not test SQLite")
    async def test_attendance_with_employee_number(self, db: AsyncSession, sample_employee):
        result = await handle_command("attendance EMP001")
        assert result["type"] == "message"

    @pytest.mark.skip(reason="handle_command uses async_session_factory -> real PostgreSQL, not test SQLite")
    async def test_employee_not_found(self):
        result = await handle_command("employee NONEXISTENT")
        assert result["type"] == "message"

    @pytest.mark.skip(reason="handle_command uses async_session_factory -> real PostgreSQL, not test SQLite")
    async def test_employee_found(self, db: AsyncSession, sample_employee):
        result = await handle_command("employee EMP001")
        assert result["type"] == "message"

    @pytest.mark.skip(reason="handle_command uses async_session_factory -> real PostgreSQL, not test SQLite")
    async def test_employee_by_name(self, db: AsyncSession, sample_employee):
        result = await handle_command("employee Test User")
        assert result["type"] == "message"

    @pytest.mark.skip(reason="handle_command uses async_session_factory -> real PostgreSQL, not test SQLite")
    async def test_employee_requires_arg(self):
        result = await handle_command("employee")
        assert result["type"] == "message"

    @pytest.mark.skip(reason="handle_command uses async_session_factory -> real PostgreSQL, not test SQLite")
    async def test_access_today(self, db: AsyncSession, sample_employee):
        from datetime import datetime, timezone
        ev = AccessEvent(event_id="bot:acc:001", employee_id=sample_employee.id, event_type="entry", timestamp=datetime.now(timezone.utc))
        db.add(ev)
        await db.flush()
        await db.commit()

        result = await handle_command("access")
        assert result["type"] == "message"

    @pytest.mark.skip(reason="handle_command uses async_session_factory -> real PostgreSQL, not test SQLite")
    async def test_access_with_limit(self, db: AsyncSession, sample_employee):
        result = await handle_command("access -n 5")
        assert result["type"] == "message"

    @pytest.mark.skip(reason="handle_command uses async_session_factory -> real PostgreSQL, not test SQLite")
    async def test_access_with_date_and_limit(self, db: AsyncSession, sample_employee):
        result = await handle_command("access 2026-06-19 -n 10")
        assert result["type"] == "message"

    @pytest.mark.skip(reason="handle_command uses async_session_factory -> real PostgreSQL, not test SQLite")
    async def test_late_no_data(self):
        result = await handle_command("late")
        assert result["type"] == "message"

    async def test_unknown_command(self):
        result = await handle_command("blahblah")
        assert result["type"] == "message"
        # Should return an error card (or help fallback)
        assert "attachments" in result

    async def test_empty_text(self):
        result = await handle_command("")
        assert result["type"] == "message"
