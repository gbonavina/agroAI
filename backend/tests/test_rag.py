import json
from collections.abc import AsyncIterator, Iterator
from typing import Any

import httpx
import pytest
from httpx import AsyncClient
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessageChunk, BaseMessage, ToolMessage
from langchain_core.outputs import ChatGenerationChunk
from openai import APIConnectionError, AsyncOpenAI
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.llm import OpenAILLMProvider
from app.api.deps import get_chat_model, get_embedding_provider, get_scope_filter
from app.core.security import create_access_token
from app.main import app
from app.models.document import Document
from app.models.document_chunk import EMBEDDING_DIM, DocumentChunk
from app.models.enum import Crop
from app.models.user import User

URL = "/api/v1/rag/ask"
STREAM_URL = f"{URL}/stream"
QUESTION = {"question": "Como controlar a broca-do-café?"}
ANSWER = "Controle com 3% de frutos brocados [1]."


def vector(x: float, y: float) -> list[float]:
    return [x, y] + [0.0] * (EMBEDDING_DIM - 2)


class FakeEmbedder:
    model = "fake"
    dimensions = EMBEDDING_DIM

    async def embed(self, texts: list[str]) -> list[list[float]]:
        return [vector(1, 0) for _ in texts]


class FakeScopeFilter:
    def __init__(self, allowed: bool = True) -> None:
        self.allowed = allowed

    async def allows(self, question: str, history: Any) -> bool:
        return self.allowed


class FakeLLM(BaseChatModel):
    """Pede uma ferramenta (por padrão, a busca com a pergunta) e depois responde."""

    tool_call: tuple[str, dict[str, Any]] | None = None
    always_call_tool: bool = False
    prompts: list[str] = []  # o que cada ferramenta devolveu ao modelo
    received: list[list[BaseMessage]] = []  # as mensagens de cada chamada
    error: Exception | None = None
    error_midway: Exception | None = None

    @property
    def _llm_type(self) -> str:
        return "fake"

    def bind_tools(self, tools: Any, **kwargs: Any) -> Any:
        return self.bind(**kwargs)

    def _generate(self, *args: Any, **kwargs: Any) -> Any:
        raise NotImplementedError

    async def _astream(
        self, messages: list[BaseMessage], *args: Any, tool_choice: str | None = None, **kwargs: Any
    ) -> AsyncIterator[ChatGenerationChunk]:
        self.received.append(messages)
        if self.error:
            raise self.error
        last = messages[-1]
        if isinstance(last, ToolMessage):
            self.prompts.append(str(last.content))
        if tool_choice != "none" and (self.always_call_tool or not isinstance(last, ToolMessage)):
            name, args_ = self.tool_call or ("search_publications", {"query": last.content})
            call = {"name": name, "args": json.dumps(args_), "id": f"c{len(messages)}", "index": 0}
            yield ChatGenerationChunk(message=AIMessageChunk("", tool_call_chunks=[call]))
            return
        yield ChatGenerationChunk(message=AIMessageChunk(ANSWER[:10]))
        if self.error_midway:
            raise self.error_midway
        yield ChatGenerationChunk(message=AIMessageChunk(ANSWER[10:]))


@pytest.fixture
def llm() -> Iterator[FakeLLM]:
    fake = FakeLLM()
    app.dependency_overrides[get_embedding_provider] = FakeEmbedder
    app.dependency_overrides[get_chat_model] = lambda: fake
    app.dependency_overrides[get_scope_filter] = lambda: FakeScopeFilter()
    yield fake
    app.dependency_overrides.pop(get_embedding_provider, None)
    app.dependency_overrides.pop(get_chat_model, None)
    app.dependency_overrides.pop(get_scope_filter, None)


@pytest.fixture
async def headers(db_session: AsyncSession) -> dict[str, str]:
    user = User(email="produtor@example.com", hashed_password="nao-usado", is_active=True)
    db_session.add(user)
    await db_session.commit()
    return {"Authorization": f"Bearer {create_access_token(user.id)}"}


async def add_chunk(
    session: AsyncSession, crop: Crop, embedding: list[float], count: int = 1
) -> None:
    doc_id = f"{crop.value}-doc"
    session.add(
        Document(
            id=doc_id, crop=crop, title="Manejo", series="Circular Técnica 8", year=2024,
            unit="Embrapa", item_url="https://example.com", pdf_url="https://example.com/a.pdf",
        )
    )
    await session.flush()
    for i in range(count):
        session.add(
            DocumentChunk(
                chunk_id=f"{doc_id}-{i}", doc_id=doc_id, crop=crop, section_path="Pragas",
                page=3, text=f"texto {crop.value} {i}", token_count=3, embed_input="x",
                embedding=embedding,
            )
        )
    await session.commit()


async def test_answers_with_numbered_sources(
    client: AsyncClient, db_session: AsyncSession, headers: dict[str, str], llm: FakeLLM
) -> None:
    await add_chunk(db_session, Crop("cafe"), vector(1, 0), count=7)

    response = await client.post(URL, json=QUESTION, headers=headers)

    assert response.status_code == 200
    body = response.json()
    assert body["answer"] == "Controle com 3% de frutos brocados [1]."
    assert len(body["sources"]) == 5
    [prompt] = llm.prompts
    # o [n] citado na resposta é a posição da fonte na lista
    for n, source in enumerate(body["sources"], start=1):
        block = prompt.split(f"[{n}] ")[1].split("\n\n")[0]
        assert source["text"] in block


async def test_filters_by_crop(
    client: AsyncClient, db_session: AsyncSession, headers: dict[str, str], llm: FakeLLM
) -> None:
    await add_chunk(db_session, Crop("cafe"), vector(1, 0))
    await add_chunk(db_session, Crop("milho"), vector(1, 0.1))

    response = await client.post(URL, json={**QUESTION, "crop": "milho"}, headers=headers)

    assert [s["chunk_id"] for s in response.json()["sources"]] == ["milho-doc-0"]


@pytest.mark.parametrize("has_distant_chunk", [False, True])
async def test_without_relevant_source_tells_the_model(
    client: AsyncClient,
    db_session: AsyncSession,
    headers: dict[str, str],
    llm: FakeLLM,
    has_distant_chunk: bool,
) -> None:
    if has_distant_chunk:
        await add_chunk(db_session, Crop("cafe"), vector(0, 1))

    response = await client.post(URL, json=QUESTION, headers=headers)

    assert response.status_code == 200
    assert response.json()["sources"] == []
    [prompt] = llm.prompts
    assert prompt.startswith("Nenhum trecho relevante")


async def test_openai_failure_returns_503(
    client: AsyncClient, db_session: AsyncSession, headers: dict[str, str], llm: FakeLLM
) -> None:
    await add_chunk(db_session, Crop("cafe"), vector(1, 0))
    llm.error = APIConnectionError(request=httpx.Request("POST", "https://example.com"))

    response = await client.post(URL, json=QUESTION, headers=headers)

    assert response.status_code == 503


async def test_requires_authentication(client: AsyncClient, llm: FakeLLM) -> None:
    assert (await client.post(URL, json=QUESTION)).status_code == 401


@pytest.mark.parametrize("body", [{}, {"question": "oi"}, {**QUESTION, "crop": "banana"}])
async def test_invalid_body_returns_422(
    client: AsyncClient, headers: dict[str, str], llm: FakeLLM, body: dict[str, str]
) -> None:
    assert (await client.post(URL, json=body, headers=headers)).status_code == 422


def parse_events(body: str) -> list[tuple[str, Any]]:
    events = []
    for block in body.strip().split("\n\n"):
        event, data = block.split("\n")
        events.append((event.removeprefix("event: "), json.loads(data.removeprefix("data: "))))
    return events


async def test_stream_delivers_same_answer_as_ask(
    client: AsyncClient, db_session: AsyncSession, headers: dict[str, str], llm: FakeLLM
) -> None:
    await add_chunk(db_session, Crop("cafe"), vector(1, 0), count=2)

    complete = (await client.post(URL, json=QUESTION, headers=headers)).json()
    response = await client.post(STREAM_URL, json=QUESTION, headers=headers)

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    events = parse_events(response.text)
    assert [name for name, _ in events] == [
        "conversation", "sources", "token", "token", "done"
    ]
    assert events[1][1] == complete["sources"]
    assert "".join(d["text"] for name, d in events if name == "token") == complete["answer"]
    assert llm.prompts[0] == llm.prompts[1]


async def test_stream_without_relevant_source_sends_no_sources(
    client: AsyncClient, headers: dict[str, str], llm: FakeLLM
) -> None:
    response = await client.post(STREAM_URL, json=QUESTION, headers=headers)

    events = parse_events(response.text)
    assert events[1] == ("sources", [])
    assert events[-1][0] == "done"


async def test_stream_failure_before_first_token_returns_503(
    client: AsyncClient, db_session: AsyncSession, headers: dict[str, str], llm: FakeLLM
) -> None:
    await add_chunk(db_session, Crop("cafe"), vector(1, 0))
    llm.error = APIConnectionError(request=httpx.Request("POST", "https://example.com"))

    response = await client.post(STREAM_URL, json=QUESTION, headers=headers)

    assert response.status_code == 503


async def test_stream_failure_midway_ends_with_error_event(
    client: AsyncClient, db_session: AsyncSession, headers: dict[str, str], llm: FakeLLM
) -> None:
    await add_chunk(db_session, Crop("cafe"), vector(1, 0))
    llm.error_midway = APIConnectionError(request=httpx.Request("POST", "https://example.com"))

    response = await client.post(STREAM_URL, json=QUESTION, headers=headers)

    assert [name for name, _ in parse_events(response.text)] == [
        "conversation", "sources", "token", "error"
    ]


async def test_stream_requires_authentication(client: AsyncClient, llm: FakeLLM) -> None:
    assert (await client.post(STREAM_URL, json=QUESTION)).status_code == 401


def openai_streaming(contents: list[str | None]) -> OpenAILLMProvider:
    """Provider real, com a resposta HTTP da OpenAI simulada."""
    base = {"id": "x", "object": "chat.completion.chunk", "created": 0, "model": "m"}
    chunks: list[dict[str, Any]] = [
        {**base, "choices": [{"index": 0, "delta": {"content": c}, "finish_reason": None}]}
        for c in contents
    ]
    chunks.append({**base, "choices": []})  # o pedaço de uso vem sem choices
    body = "".join(f"data: {json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n"
    transport = httpx.MockTransport(
        lambda _: httpx.Response(200, text=body, headers={"content-type": "text/event-stream"})
    )
    client = AsyncOpenAI(api_key="x", http_client=httpx.AsyncClient(transport=transport))
    return OpenAILLMProvider(client, "m", "low")


async def test_openai_provider_streams_only_text() -> None:
    chunks = await openai_streaming(["", "Olá", None, " mundo"]).generate_stream("s", "u")

    assert [c async for c in chunks] == ["Olá", " mundo"]


async def test_openai_provider_rejects_empty_stream() -> None:
    chunks = await openai_streaming([None]).generate_stream("s", "u")

    with pytest.raises(RuntimeError):
        [c async for c in chunks]
