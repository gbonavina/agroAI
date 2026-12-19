import json
from typing import Any

import httpx
import pytest
from httpx import AsyncClient
from langchain_core.runnables import RunnableLambda
from openai import APIConnectionError

from app.ai.prompts import OUT_OF_SCOPE_ANSWER
from app.ai.scope import HISTORY_MESSAGES, LLMScopeFilter, ScopeDecision
from app.api.deps import get_scope_filter
from app.main import app
from app.models.enum import MessageRole
from app.models.message import Message
from tests.test_rag import (  # noqa: F401
    STREAM_URL,
    URL,
    FakeLLM,
    FakeScopeFilter,
    headers,
    llm,
    parse_events,
)

OFF_TOPIC = {"question": "Qual é a capital da França?"}


class FakeClassifier:
    def __init__(self, decision: Any) -> None:
        self.decision = decision
        self.received: list[Any] = []

    def with_structured_output(self, schema: Any) -> Any:
        def decide(messages: list[Any]) -> Any:
            self.received = messages
            return self.decision

        return RunnableLambda(decide)


@pytest.mark.parametrize("stream", [False, True])
async def test_off_topic_question_does_not_reach_the_agent(
    client: AsyncClient,
    headers: dict[str, str],  # noqa: F811
    llm: FakeLLM,  # noqa: F811
    stream: bool,
) -> None:
    app.dependency_overrides[get_scope_filter] = lambda: FakeScopeFilter(allowed=False)

    response = await client.post(STREAM_URL if stream else URL, json=OFF_TOPIC, headers=headers)

    assert response.status_code == 200
    if stream:
        events = parse_events(response.text)
        assert [name for name, _ in events] == ["conversation", "sources", "token", "done"]
        conversation_id = events[0][1]["conversation_id"]
        answer, sources = events[2][1]["text"], events[1][1]
    else:
        body = response.json()
        conversation_id, answer, sources = (
            body["conversation_id"], body["answer"], body["sources"]
        )
    assert (answer, sources) == (OUT_OF_SCOPE_ANSWER, [])
    assert llm.received == []
    saved = (await client.get(f"/api/v1/conversations/{conversation_id}", headers=headers)).json()
    assert [m["content"] for m in saved["messages"]] == [
        OFF_TOPIC["question"], OUT_OF_SCOPE_ANSWER
    ]


async def test_filter_failure_returns_503_without_answering(
    client: AsyncClient,
    headers: dict[str, str],  # noqa: F811
    llm: FakeLLM,  # noqa: F811
) -> None:
    class Down:
        async def allows(self, question: str, history: Any) -> bool:
            raise APIConnectionError(request=httpx.Request("POST", "https://example.com"))

    app.dependency_overrides[get_scope_filter] = lambda: Down()

    assert (await client.post(URL, json=OFF_TOPIC, headers=headers)).status_code == 503
    assert llm.received == []


@pytest.mark.parametrize(
    ("decision", "allowed"),
    [(ScopeDecision(in_scope=True), True), (ScopeDecision(in_scope=False), False), (None, False)],
)
async def test_only_a_clear_decision_allows(decision: Any, allowed: bool) -> None:
    assert await LLMScopeFilter(FakeClassifier(decision)).allows("pergunta", []) is allowed  # type: ignore[arg-type]


async def test_classifier_sees_the_recent_conversation() -> None:
    classifier = FakeClassifier(ScopeDecision(in_scope=True))
    history = [Message(role=MessageRole.USER, content=f"m{i}") for i in range(6)]

    await LLMScopeFilter(classifier).allows("e no milho?", history)  # type: ignore[arg-type]

    data = json.loads(classifier.received[1].content)
    assert data["ultima_mensagem"] == "e no milho?"
    assert [m["texto"] for m in data["conversa_anterior"]] == ["m2", "m3", "m4", "m5"]
    assert HISTORY_MESSAGES == 4
