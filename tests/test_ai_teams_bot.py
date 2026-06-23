import pytest
from unittest.mock import patch, AsyncMock

from app.teams_bot.bot import handle_command


class TestAITeamsBotFallback:
    @pytest.mark.asyncio
    async def test_unknown_command_returns_error_when_ai_disabled(self):
        with patch("app.teams_bot.bot.settings.ai_enabled", False):
            result = await handle_command("something random")
            assert "Unknown command" in str(result)

    @pytest.mark.asyncio
    async def test_unknown_command_falls_back_to_ai_when_enabled(self):
        with (
            patch("app.teams_bot.bot.settings.ai_enabled", True),
            patch("app.services.ai_service.build_provider", return_value=AsyncMock()),
            patch("app.services.ai_service._get_db_settings", return_value={}),
            patch("app.services.ai_service.process_query", return_value="AI says hello"),
        ):
            result = await handle_command("what is the weather")
            assert "AI Response" in str(result) or "AI says hello" in str(result)

    @pytest.mark.asyncio
    async def test_known_commands_still_work_with_ai_enabled(self):
        with (
            patch("app.teams_bot.bot.settings.ai_enabled", True),
            patch("app.services.health_service.check_health", return_value={"status": "ok", "health_percentage": 100, "device_online": True}),
        ):
            result = await handle_command("health")
            assert "Device" in str(result) or "health" in str(result)

    @pytest.mark.asyncio
    async def test_ai_fallback_shows_error_when_ai_raises(self):
        with (
            patch("app.teams_bot.bot.settings.ai_enabled", True),
            patch("app.services.ai_service.build_provider", return_value=AsyncMock()),
            patch("app.services.ai_service._get_db_settings", return_value={}),
            patch("app.services.ai_service.process_query", side_effect=RuntimeError("API down")),
        ):
            result = await handle_command("random query")
            assert "unavailable" in str(result)
