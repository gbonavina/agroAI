from datetime import date
from typing import Any

import httpx
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.agent import tools
from app.ai.agent.graph import MAX_TOOL_CALLS
from app.integrations.open_meteo import DailyForecast
from app.models.enum import Crop
from tests.test_fields import auth, create_farm, create_field, create_user
from tests.test_rag import ANSWER, QUESTION, URL, FakeLLM, add_chunk, headers, llm, vector  # noqa: F401


@pytest.fixture
def forecast(monkeypatch: pytest.MonkeyPatch) -> list[tuple[float, float]]:
    """Troca a Open-Meteo; devolve as coordenadas pedidas."""
    calls: list[tuple[float, float]] = []

    async def fake(lat: float, lon: float) -> list[DailyForecast]:
        calls.append((lat, lon))
        return [DailyForecast(date(2026, 12, 20), 61, 6.1, 90, 21, 33, 13)]

    monkeypatch.setattr(tools, "get_daily_forecast", fake)
    return calls


async def add_field(client: AsyncClient, headers: dict[str, str]) -> int:  # noqa: F811
    farm_id = await create_farm(client, headers)
    return (await create_field(client, headers, farm_id))["id"]


async def ask(client: AsyncClient, headers: dict[str, str]) -> dict[str, Any]:  # noqa: F811
    response = await client.post(URL, json=QUESTION, headers=headers)
    assert response.status_code == 200
    return response.json()


async def test_answers_with_the_forecast_of_the_field(
    client: AsyncClient,
    headers: dict[str, str],  # noqa: F811
    llm: FakeLLM,  # noqa: F811
    forecast: list[tuple[float, float]],
) -> None:
    field_id = await add_field(client, headers)
    llm.tool_call = ("get_weather_forecast", {"field_id": field_id})

    body = await ask(client, headers)

    assert (body["answer"], body["sources"]) == (ANSWER, [])
    [(lat, lon)] = forecast
    assert (lat, lon) == pytest.approx((-12.545, -55.715), abs=1e-3)
    assert "chuva 6.1 mm (prob. 90%)" in llm.prompts[0]


async def test_does_not_reveal_fields_of_other_users(
    client: AsyncClient,
    db_session: AsyncSession,
    headers: dict[str, str],  # noqa: F811
    llm: FakeLLM,  # noqa: F811
    forecast: list[tuple[float, float]],
) -> None:
    other = auth(await create_user(db_session, "outro@example.com"))
    field_id = await add_field(client, other)

    llm.tool_call = ("get_weather_forecast", {"field_id": field_id})
    await ask(client, headers)
    llm.tool_call = ("list_my_fields", {})
    await ask(client, headers)

    assert forecast == []
    assert "não encontrado" in llm.prompts[0]
    assert llm.prompts[1] == "O usuário ainda não cadastrou nenhum talhão."


async def test_weather_service_down_is_told_to_the_model(
    client: AsyncClient,
    headers: dict[str, str],  # noqa: F811
    llm: FakeLLM,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def down(lat: float, lon: float) -> None:
        raise httpx.ConnectError("fora do ar")

    monkeypatch.setattr(tools, "get_daily_forecast", down)
    field_id = await add_field(client, headers)
    llm.tool_call = ("get_weather_forecast", {"field_id": field_id})

    await ask(client, headers)

    assert "indisponível" in llm.prompts[0]


async def test_stops_calling_tools_and_does_not_repeat_sources(
    client: AsyncClient,
    db_session: AsyncSession,
    headers: dict[str, str],  # noqa: F811
    llm: FakeLLM,  # noqa: F811
) -> None:
    await add_chunk(db_session, Crop("cafe"), vector(1, 0), count=2)
    llm.always_call_tool = True

    body = await ask(client, headers)

    assert body["answer"] == ANSWER
    assert len(llm.prompts) == MAX_TOOL_CALLS
    # a mesma busca repetida mantém os números [n]
    assert len(body["sources"]) == 2
    assert len(set(llm.prompts)) == 1


async def test_remembers_only_the_same_conversation(
    client: AsyncClient,
    db_session: AsyncSession,
    headers: dict[str, str],  # noqa: F811
    llm: FakeLLM,  # noqa: F811
) -> None:
    await add_chunk(db_session, Crop("cafe"), vector(1, 0))
    conversation_id = (await ask(client, headers))["conversation_id"]

    async def seen(**body: Any) -> list[str]:
        """O que o modelo recebe, depois das instruções do sistema."""
        llm.received.clear()
        response = await client.post(URL, json=body, headers=headers)
        assert response.status_code == 200
        return [str(m.content) for m in llm.received[0][1:]]

    # sem o [1], que se confundiria com as fontes da resposta nova
    previous = [QUESTION["question"], "Controle com 3% de frutos brocados."]
    follow_up = await seen(question="e no milho?", conversation_id=conversation_id)
    assert follow_up == [*previous, "e no milho?"]
    assert await seen(question="outro assunto") == ["outro assunto"]


async def test_remembers_only_recent_messages(
    client: AsyncClient,
    headers: dict[str, str],  # noqa: F811
    llm: FakeLLM,  # noqa: F811
) -> None:
    conversation_id = None
    for i in range(7):
        llm.received.clear()
        body = {"question": f"pergunta {i}", "conversation_id": conversation_id}
        conversation_id = (await client.post(URL, json=body, headers=headers)).json()[
            "conversation_id"
        ]

    questions = [m.content for m in llm.received[0] if m.type == "human"]
    assert questions == [f"pergunta {i}" for i in range(1, 7)]
