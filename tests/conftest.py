"""Фикстуры: у каждого теста своя временная БД (SQLite-файл в tmp_path)."""
import asyncio

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

import app.models  # noqa: F401  (регистрирует таблицы)
from app.database import Base, get_db
from app.main import app


@pytest.fixture()
def client(tmp_path):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'test.db'}", poolclass=NullPool)

    async def create_tables() -> None:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    asyncio.run(create_tables())
    TestSession = async_sessionmaker(engine, expire_on_commit=False)

    async def override_get_db():
        async with TestSession() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db  # подменяем боевую БД на временную
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    asyncio.run(engine.dispose())


def login(client: TestClient, username: str = "miron") -> dict:
    """Регистрирует пользователя, входит и возвращает заголовок с токеном."""
    client.post("/auth/register", json={"username": username, "password": "secret123"})
    token = client.post("/auth/login", json={"username": username, "password": "secret123"}).json()
    return {"Authorization": f"Bearer {token['access_token']}"}


@pytest.fixture()
def headers(client):
    return login(client)
