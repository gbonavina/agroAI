from typing import Any

import httpx
import pytest
from httpx import AsyncClient
from openai import APIConnectionError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation import Conversation
from app.models.enum import Crop
from app.models.message import Message
from tests.test_farms import auth, create_user
from tests.test_rag import STREAM_URL, FakeLLM, add_chunk, headers, llm, parse_events, vector  # noqa: F401
from tests.test_rag import URL as ASK_URL

URL = "/api/v1/conversations"
NOT_FOUND = {"detail": "Conversa nao encontrada"}


async def ask(
    client: AsyncClient, headers: dict[str, str], question: str, **extra: Any
) -> dict[str, Any]:
    response = await client.post(ASK_URL, json={"question": question, **extra}, headers=headers)
    assert response.status_code == 200
    return response.json()


async def count(session: AsyncSession, model: type) -> int:
    # O rollback descarta o que não teve commit: só contamos o que foi de fato gravado.
    await session.rollback()
    return await session.scalar(select(func.count()).select_from(model)) or 0


@pytest.mark.parametrize("stream", [False, True])
async def test_saves_question_and_answer_with_sources(
    client: AsyncClient,
    db_session: AsyncSession,
    headers: dict[str, str],
    llm: FakeLLM,
    stream: bool,
) -> None:
    await add_chunk(db_session, Crop("cafe"), vector(1, 0), count=2)
    body = {"question": "Como controlar\n a broca?"}

    if stream:
        events = parse_events((await client.post(STREAM_URL, json=body, headers=headers)).text)
        conversation_id, sources = events[-1][1]["conversation_id"], events[0][1]
    else:
        answer = await ask(client, headers, body["question"])
        conversation_id, sources = answer["conversation_id"], answer["sources"]

    await db_session.rollback()
    detail = (await client.get(f"{URL}/{conversation_id}", headers=headers)).json()
    assert detail["title"] == "Como controlar a broca?"
    assert [(m["role"], m["content"], m["sources"]) for m in detail["messages"]] == [
        ("user", body["question"], []),
        ("assistant", "Controle com 3% de frutos brocados [1].", sources),
    ]
    assert len(sources) == 2


async def test_continues_existing_conversation(
    client: AsyncClient, db_session: AsyncSession, headers: dict[str, str], llm: FakeLLM
) -> None:
    first = await ask(client, headers, "primeira")
    second = await ask(client, headers, "segunda", conversation_id=first["conversation_id"])

    assert second["conversation_id"] == first["conversation_id"]
    detail = (await client.get(f"{URL}/{first['conversation_id']}", headers=headers)).json()
    assert detail["title"] == "primeira"
    assert [m["content"] for m in detail["messages"]][::2] == ["primeira", "segunda"]
    assert await count(db_session, Conversation) == 1


async def test_lists_most_recent_first(
    client: AsyncClient, headers: dict[str, str], llm: FakeLLM
) -> None:
    ids = [(await ask(client, headers, f"pergunta {i}"))["conversation_id"] for i in range(3)]
    # uma mensagem nova traz a conversa antiga de volta ao topo
    await ask(client, headers, "voltando", conversation_id=ids[0])

    page = (await client.get(URL, headers=headers)).json()
    assert [c["id"] for c in page["items"]] == [ids[0], ids[2], ids[1]]
    assert page["total"] == 3

    page = (await client.get(URL, params={"limit": 1, "offset": 1}, headers=headers)).json()
    assert [c["id"] for c in page["items"]] == [ids[2]]
    assert page["total"] == 3


async def test_user_only_accesses_own_conversations(
    client: AsyncClient, db_session: AsyncSession, headers: dict[str, str], llm: FakeLLM
) -> None:
    await add_chunk(db_session, Crop("cafe"), vector(1, 0))
    conversation_id = (await ask(client, headers, "pergunta"))["conversation_id"]
    other = auth(await create_user(db_session, "outro@example.com"))
    llm.prompts.clear()

    assert (await client.get(URL, headers=other)).json()["items"] == []
    assert (await client.get(URL, headers=other)).json()["total"] == 0
    body = {"question": "invadindo", "conversation_id": conversation_id}
    for response in [
        await client.get(f"{URL}/{conversation_id}", headers=other),
        await client.post(ASK_URL, json=body, headers=other),
        await client.post(STREAM_URL, json=body, headers=other),
    ]:
        assert (response.status_code, response.json()) == (404, NOT_FOUND)
    assert llm.prompts == []
    assert await count(db_session, Message) == 2


async def test_failed_answers_are_not_saved(
    client: AsyncClient, db_session: AsyncSession, headers: dict[str, str], llm: FakeLLM
) -> None:
    await add_chunk(db_session, Crop("cafe"), vector(1, 0))
    error = APIConnectionError(request=httpx.Request("POST", "https://example.com"))
    body = {"question": "pergunta"}

    llm.error_midway = error
    await client.post(STREAM_URL, json=body, headers=headers)
    llm.error = error
    assert (await client.post(ASK_URL, json=body, headers=headers)).status_code == 503

    assert await count(db_session, Conversation) == 0
    assert await count(db_session, Message) == 0


async def test_title_is_truncated(
    client: AsyncClient, headers: dict[str, str], llm: FakeLLM
) -> None:
    await ask(client, headers, "a" * 500)

    [item] = (await client.get(URL, headers=headers)).json()["items"]
    assert item["title"] == "a" * 120


@pytest.mark.parametrize("path", [URL, f"{URL}/1"])
async def test_requires_authentication(client: AsyncClient, path: str) -> None:
    assert (await client.get(path)).status_code == 401


async def test_id_above_integer_range_returns_422(
    client: AsyncClient, headers: dict[str, str], llm: FakeLLM
) -> None:
    body = {"question": "pergunta", "conversation_id": 2**31}
    assert (await client.get(f"{URL}/{2**31}", headers=headers)).status_code == 422
    assert (await client.post(ASK_URL, json=body, headers=headers)).status_code == 422
