import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from httpx import AsyncClient
from openai import APIConnectionError
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.security import create_access_token
from app.models.conversation import Conversation
from app.models.enum import Crop, MessageRole, MessageStatus
from app.models.message import Message
from app.services import answer_generation
from app.services.answer_generation import AnswerGeneration
from app.services.exceptions import AnswerGenerationFailed, AnswerGenerationStopped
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
        conversation_id, sources = events[0][1]["conversation_id"], events[1][1]
    else:
        answer = await ask(client, headers, body["question"])
        conversation_id, sources = answer["conversation_id"], answer["sources"]

    await db_session.rollback()
    detail = (await client.get(f"{URL}/{conversation_id}", headers=headers)).json()
    assert detail["title"] == "Como controlar a broca?"
    assert [(m["role"], m["status"], m["content"], m["sources"]) for m in detail["messages"]] == [
        ("user", "complete", body["question"], []),
        ("assistant", "complete", "Controle com 3% de frutos brocados [1].", sources),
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


async def test_failure_before_the_answer_saves_nothing(
    client: AsyncClient, db_session: AsyncSession, headers: dict[str, str], llm: FakeLLM
) -> None:
    await add_chunk(db_session, Crop("cafe"), vector(1, 0))
    error = APIConnectionError(request=httpx.Request("POST", "https://example.com"))
    body = {"question": "pergunta"}

    llm.error = error
    for url in (ASK_URL, STREAM_URL):
        assert (await client.post(url, json=body, headers=headers)).status_code == 503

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


async def test_failure_midway_keeps_partial_answer_as_failed(
    client: AsyncClient, db_session: AsyncSession, headers: dict[str, str], llm: FakeLLM
) -> None:
    await add_chunk(db_session, Crop("cafe"), vector(1, 0))
    llm.error_midway = APIConnectionError(request=httpx.Request("POST", "https://example.com"))

    response = await client.post(STREAM_URL, json={"question": "pergunta"}, headers=headers)

    conversation_id = parse_events(response.text)[0][1]["conversation_id"]
    detail = (await client.get(f"{URL}/{conversation_id}", headers=headers)).json()
    assert [(m["status"], m["content"]) for m in detail["messages"]] == [
        ("complete", "pergunta"),
        ("failed", "Controle c"),
    ]


async def create_pending_answer(session: AsyncSession) -> Message:
    user = await create_user(session, "gerando@example.com")
    conversation = Conversation(user_id=user.id, title="t")
    session.add(conversation)
    await session.flush()
    message = Message(
        conversation_id=conversation.id,
        role=MessageRole.ASSISTANT,
        status=MessageStatus.GENERATING,
        content="",
        sources=[],
    )
    session.add(message)
    await session.commit()
    return message


async def stored(session: AsyncSession, message: Message) -> tuple[MessageStatus, str]:
    # Sessão nova: um rollback na do teste, que divide a conexão, desfaria também o que a
    # geração gravou. Sem commit, a sessão da geração já teria descartado tudo ao fechar.
    async with async_sessionmaker(
        session.bind, join_transaction_mode="create_savepoint"
    )() as fresh:
        saved = await fresh.get_one(Message, message.id)
        return saved.status, saved.content


def generation(session: AsyncSession, timeout: float = 5) -> AnswerGeneration:
    sessions = async_sessionmaker(session.bind, join_transaction_mode="create_savepoint")
    return AnswerGeneration(sessions, timeout)


async def test_generation_continues_after_client_disconnects(db_session: AsyncSession) -> None:
    message = await create_pending_answer(db_session)
    client_left = asyncio.Event()

    async def chunks() -> AsyncIterator[str]:
        yield "Olá"
        await client_left.wait()
        yield " mundo"

    reader = generation(db_session).start(message.id, chunks())
    assert await anext(reader) == "Olá"
    await reader.aclose()
    client_left.set()
    await asyncio.gather(*(r.finishing for r in answer_generation._running.values()))

    assert await stored(db_session, message) == (MessageStatus.COMPLETE, "Olá mundo")


async def test_stuck_generation_times_out(db_session: AsyncSession) -> None:
    message = await create_pending_answer(db_session)

    async def chunks() -> AsyncIterator[str]:
        yield "Olá"
        await asyncio.Event().wait()

    reader = generation(db_session, timeout=0.05).start(message.id, chunks())
    with pytest.raises(AnswerGenerationFailed):
        [c async for c in reader]

    assert await stored(db_session, message) == (MessageStatus.FAILED, "Olá")


@pytest.mark.parametrize("age, expected", [(1, "generating"), (10, "failed")])
async def test_answer_abandoned_by_server_restart_is_marked_failed(
    client: AsyncClient, db_session: AsyncSession, age: int, expected: str
) -> None:
    message = await create_pending_answer(db_session)
    created_at = datetime.now(UTC) - timedelta(minutes=age)
    await db_session.execute(update(Message).values(created_at=created_at))
    await db_session.commit()
    conversation = await db_session.get(Conversation, message.conversation_id)
    assert conversation is not None
    owner = {"Authorization": f"Bearer {create_access_token(conversation.user_id)}"}

    detail = (await client.get(f"{URL}/{conversation.id}", headers=owner)).json()

    assert [m["status"] for m in detail["messages"]] == [expected]


async def owner_headers(session: AsyncSession, message: Message) -> dict[str, str]:
    conversation = await session.get(Conversation, message.conversation_id)
    assert conversation is not None
    return {"Authorization": f"Bearer {create_access_token(conversation.user_id)}"}


async def test_stop_cancels_generation_and_keeps_partial_text(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    message = await create_pending_answer(db_session)
    owner = await owner_headers(db_session, message)
    other = auth(await create_user(db_session, "outro@example.com"))
    url = f"{URL}/{message.conversation_id}/stop"
    model_closed = False

    async def chunks() -> AsyncIterator[str]:
        nonlocal model_closed
        try:
            yield "Olá"
            await asyncio.Event().wait()
        finally:
            model_closed = True

    reader = generation(db_session).start(message.id, chunks())
    assert await anext(reader) == "Olá"

    response = await client.post(url, headers=other)
    assert (response.status_code, response.json()) == (404, NOT_FOUND)
    assert not model_closed

    assert (await client.post(url, headers=owner)).status_code == 204
    assert model_closed
    with pytest.raises(AnswerGenerationStopped):
        await anext(reader)
    assert await stored(db_session, message) == (MessageStatus.STOPPED, "Olá")


async def test_stop_after_server_restart_marks_answer_as_stopped(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    message = await create_pending_answer(db_session)
    owner = await owner_headers(db_session, message)

    response = await client.post(f"{URL}/{message.conversation_id}/stop", headers=owner)

    assert response.status_code == 204
    assert await stored(db_session, message) == (MessageStatus.STOPPED, "")


async def test_stop_does_not_change_finished_answer(
    client: AsyncClient, headers: dict[str, str], llm: FakeLLM
) -> None:
    conversation_id = (await ask(client, headers, "pergunta"))["conversation_id"]

    response = await client.post(f"{URL}/{conversation_id}/stop", headers=headers)

    assert response.status_code == 204
    detail = (await client.get(f"{URL}/{conversation_id}", headers=headers)).json()
    assert [m["status"] for m in detail["messages"]] == ["complete", "complete"]


async def test_stop_requires_authentication(client: AsyncClient) -> None:
    assert (await client.post(f"{URL}/1/stop")).status_code == 401


async def test_renames_without_changing_the_order(
    client: AsyncClient, headers: dict[str, str], llm: FakeLLM
) -> None:
    ids = [(await ask(client, headers, f"pergunta {i}"))["conversation_id"] for i in range(2)]

    response = await client.patch(f"{URL}/{ids[0]}", json={"title": "  Broca "}, headers=headers)

    assert (response.status_code, response.json()["title"]) == (200, "Broca")
    items = (await client.get(URL, headers=headers)).json()["items"]
    assert [(c["id"], c["title"]) for c in items] == [(ids[1], "pergunta 1"), (ids[0], "Broca")]


@pytest.mark.parametrize("body", [{}, {"title": "   "}, {"title": "a" * 121}, {"title": None}])
async def test_invalid_title_returns_422(
    client: AsyncClient, headers: dict[str, str], llm: FakeLLM, body: dict[str, Any]
) -> None:
    conversation_id = (await ask(client, headers, "pergunta"))["conversation_id"]

    response = await client.patch(f"{URL}/{conversation_id}", json=body, headers=headers)

    assert response.status_code == 422


async def test_deletes_only_the_chosen_conversation(
    client: AsyncClient, db_session: AsyncSession, headers: dict[str, str], llm: FakeLLM
) -> None:
    ids = [(await ask(client, headers, f"pergunta {i}"))["conversation_id"] for i in range(2)]

    assert (await client.delete(f"{URL}/{ids[0]}", headers=headers)).status_code == 204

    response = await client.get(f"{URL}/{ids[0]}", headers=headers)
    assert (response.status_code, response.json()) == (404, NOT_FOUND)
    assert [c["id"] for c in (await client.get(URL, headers=headers)).json()["items"]] == [ids[1]]
    assert await count(db_session, Message) == 2


async def test_delete_stops_the_answer_being_generated(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    message = await create_pending_answer(db_session)
    owner = await owner_headers(db_session, message)
    url = f"{URL}/{message.conversation_id}"

    async def chunks() -> AsyncIterator[str]:
        yield "Olá"
        await asyncio.Event().wait()

    reader = generation(db_session).start(message.id, chunks())
    assert await anext(reader) == "Olá"

    assert (await client.delete(url, headers=owner)).status_code == 204
    with pytest.raises(AnswerGenerationStopped):
        await anext(reader)
    assert (await client.get(url, headers=owner)).status_code == 404


async def test_only_the_owner_renames_and_deletes(
    client: AsyncClient, db_session: AsyncSession, headers: dict[str, str], llm: FakeLLM
) -> None:
    url = f"{URL}/{(await ask(client, headers, 'pergunta'))['conversation_id']}"
    other = auth(await create_user(db_session, "outro@example.com"))

    for response in [
        await client.patch(url, json={"title": "invadida"}, headers=other),
        await client.delete(url, headers=other),
    ]:
        assert (response.status_code, response.json()) == (404, NOT_FOUND)
    assert (await client.patch(url, json={"title": "x"})).status_code == 401
    assert (await client.delete(url)).status_code == 401
    assert (await client.get(url, headers=headers)).json()["title"] == "pergunta"
