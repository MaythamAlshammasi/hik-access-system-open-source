import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password, verify_password, create_access_token, decode_access_token
from app.services.auth_service import authenticate, bootstrap_admin


class TestPasswordHashing:
    def test_hash_and_verify(self):
        hashed = hash_password("test123")
        assert verify_password("test123", hashed)
        assert not verify_password("wrong", hashed)


class TestJWT:
    def test_create_and_decode(self):
        token = create_access_token({"sub": "admin", "role": "ADMIN"})
        payload = decode_access_token(token)
        assert payload is not None
        assert payload["sub"] == "admin"
        assert payload["role"] == "ADMIN"

    def test_invalid_token(self):
        assert decode_access_token("invalid.token.here") is None


class TestAuthentication:
    async def test_authenticate_valid(self, db: AsyncSession, admin_user):
        result = await authenticate(db, "admin", "admin123")
        assert result is not None
        assert "access_token" in result
        assert result["role"] == "ADMIN"

    async def test_authenticate_invalid_password(self, db: AsyncSession, admin_user):
        result = await authenticate(db, "admin", "wrong")
        assert result is None

    async def test_authenticate_nonexistent(self, db: AsyncSession):
        result = await authenticate(db, "nobody", "pass")
        assert result is None

    async def test_bootstrap_admin_creates(self, db: AsyncSession, monkeypatch):
        monkeypatch.setattr("app.services.auth_service.settings.bootstrap_admin_password", "testpass")
        result = await bootstrap_admin(db)
        assert result is not None
        assert result.username == "admin"

    async def test_bootstrap_admin_skips_if_exists(self, db: AsyncSession, monkeypatch):
        monkeypatch.setattr("app.services.auth_service.settings.bootstrap_admin_password", "testpass")
        # admin from test_bootstrap_admin_creates may already be committed
        result = await bootstrap_admin(db)
        assert result is None
