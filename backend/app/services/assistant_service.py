import re
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langgraph.graph.state import CompiledStateGraph
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.agent.graph import build_agent
from app.ai.agent.tools import make_search_tool, make_tools
from app.ai.prompts import AGENT_SYSTEM_PROMPT, OUT_OF_SCOPE_ANSWER
from app.ai.scope import ScopeFilter
from app.models.enum import Crop, MessageRole
from app.models.message import Message
from app.models.user import User
from app.repositories.chunk import SearchResult
from app.services.rag_service import RagService

WEEKDAYS = ("segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo")
CITATION = re.compile(r"\s*\[\d+(?:\s*,\s*\d+)*\]")


@dataclass
class Answer:
    text: str
    sources: list[SearchResult]


@dataclass
class AnswerStream:
    chunks: AsyncIterator[str]
    sources: list[SearchResult]


class AssistantService:
    """Responde com o agente, que consulta os talhões, o clima e as publicações."""

    def __init__(
        self,
        llm: BaseChatModel,
        scope: ScopeFilter,
        rag: RagService,
        session: AsyncSession,
        redis: Redis,
    ):
        self.llm = llm
        self.scope = scope
        self.rag = rag
        self.session = session
        self.redis = redis

    async def ask(
        self,
        user: User,
        question: str,
        history: Sequence[Message],
        k: int,
        crop: Crop | None = None,
    ) -> Answer:
        answer = await self.ask_stream(user, question, history, k=k, crop=crop)
        text = "".join([chunk async for chunk in answer.chunks])
        return Answer(text=text, sources=answer.sources)

    async def ask_stream(
        self,
        user: User,
        question: str,
        history: Sequence[Message],
        k: int,
        crop: Crop | None = None,
    ) -> AnswerStream:
        """Devolve a resposta em pedaços.

        Espera o primeiro pedaço: até lá o agente já fez as consultas, então as fontes estão
        completas e, se algo falhar, a rota ainda pode responder com um status de erro.
        """
        if not await self.scope.allows(question, history):
            return AnswerStream(chunks=_single_chunk(OUT_OF_SCOPE_ANSWER), sources=[])

        sources: list[SearchResult] = []
        tools = [
            *make_tools(user, self.session, self.redis),
            make_search_tool(self.rag, k, crop, sources),
        ]
        chunks = self._run(build_agent(tools, self.llm), question, history)

        first = await anext(chunks, None)
        if first is None:
            raise RuntimeError("esperava resposta do modelo, mas não houve conteúdo")
        return AnswerStream(chunks=_prepend(first, chunks), sources=sources)

    async def _run(
        self, agent: CompiledStateGraph, question: str, history: Sequence[Message]
    ) -> AsyncIterator[str]:
        today = datetime.now(ZoneInfo("America/Sao_Paulo"))
        system = f"{AGENT_SYSTEM_PROMPT}\nHoje é {WEEKDAYS[today.weekday()]}, {today:%d/%m/%Y}."
        inputs = {
            "messages": [
                SystemMessage(system),
                *(_to_langchain(m) for m in history),
                HumanMessage(question),
            ]
        }
        async for message, metadata in agent.astream(inputs, stream_mode="messages"):
            # o modo "messages" também traz o retorno das ferramentas
            if metadata["langgraph_node"] == "agent" and isinstance(message, AIMessage):
                if text := message.text:
                    yield text


def _to_langchain(message: Message) -> BaseMessage:
    if message.role == MessageRole.USER:
        return HumanMessage(message.content)
    # os números [n] eram das fontes daquela resposta; na nova, a contagem recomeça
    return AIMessage(CITATION.sub("", message.content))


async def _single_chunk(text: str) -> AsyncIterator[str]:
    yield text


async def _prepend(first: str, rest: AsyncIterator[str]) -> AsyncIterator[str]:
    yield first
    async for text in rest:
        yield text
