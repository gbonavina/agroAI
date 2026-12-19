import pytest

from app.core.config import Settings


def build(**urls: str) -> Settings:
    return Settings(_env_file=None, secret_key="x", openai_api_key="x", **urls)


@pytest.mark.parametrize("scheme", ["postgres", "postgresql"])
def test_neon_url_is_adapted_to_asyncpg(scheme: str):
    url = f"{scheme}://u:p%40ss@ep-x-pooler.neon.tech/db?sslmode=require&channel_binding=require"

    s = build(database_url=url, database_url_unpooled=url)

    expected = "postgresql+asyncpg://u:p%40ss@ep-x-pooler.neon.tech/db?ssl=require"
    assert s.database_url == expected
    assert s.database_url_unpooled == expected


def test_local_url_is_unchanged():
    url = "postgresql+asyncpg://u:p@localhost:5432/db"

    assert build(database_url=url).database_url == url
