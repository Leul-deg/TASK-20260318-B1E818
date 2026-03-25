import asyncio
import os
from collections.abc import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./test_api.db")
os.environ.setdefault("SECRET_KEY", "test-secret-key")
os.environ.setdefault("ENCRYPTION_KEY", "2uGlfRzH5fW6P7W_ZC_hPImz4leYfRj7b2owP8ut5Cc=")
os.environ.setdefault("ACCESS_TOKEN_EXPIRE_MINUTES", "30")

from src.dependencies import get_db
from src.main import app
from src.models import Base
from src.models.user import User, UserRole
from src.utils.security import hash_password

TEST_DB_URL = "sqlite+aiosqlite:///./test_api.db"

pytestmark = pytest.mark.asyncio


@pytest_asyncio.fixture(scope="function")
async def test_engine():
    engine = create_async_engine(TEST_DB_URL, echo=False, future=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture(scope="function")
async def test_session_factory(test_engine):
    return async_sessionmaker(bind=test_engine, expire_on_commit=False)


@pytest_asyncio.fixture
async def client(test_session_factory) -> AsyncGenerator[AsyncClient, None]:
    engine = test_session_factory.kw["bind"]
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    async def override_get_db():
        async with test_session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as test_client:
        yield test_client

    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def create_admin_and_login(client, test_session_factory):
    async def _create_admin_and_login(username: str, password: str = "password123") -> str:
        async with test_session_factory() as session:
            session.add(
                User(
                    username=username,
                    hashed_password=hash_password(password),
                    role=UserRole.admin,
                    is_active=True,
                    is_locked=False,
                    failed_login_attempts=0,
                )
            )
            await session.commit()

        login = await client.post("/api/auth/login", json={"username": username, "password": password})
        assert login.status_code == 200
        return login.json()["access_token"]

    return _create_admin_and_login
