from collections.abc import Sequence
from typing import Protocol

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from app.ai.prompts import SCOPE_SYSTEM_PROMPT, build_scope_message
from app.models.message import Message

# Bastam as últimas trocas para entender uma continuação, como "e no milho?".
HISTORY_MESSAGES = 4


class ScopeDecision(BaseModel):
    """Se a mensagem do usuário está no escopo do assistente."""

    in_scope: bool = Field(description="true se a mensagem está no escopo do assistente")


class ScopeFilter(Protocol):
    async def allows(self, question: str, history: Sequence[Message]) -> bool: ...


class LLMScopeFilter:
    """Classifica a pergunta antes do agente, que assim nem chega a ver o que é de fora.

    Não usa a distância dos trechos: perguntas sobre o clima, os talhões ou a conversa
    anterior ficam longe das publicações e seriam recusadas.
    """

    def __init__(self, llm: BaseChatModel):
        self.llm = llm

    async def allows(self, question: str, history: Sequence[Message]) -> bool:
        decision = await self.llm.with_structured_output(ScopeDecision).ainvoke(
            [
                SystemMessage(SCOPE_SYSTEM_PROMPT),
                HumanMessage(build_scope_message(question, history[-HISTORY_MESSAGES:])),
            ]
        )
        # sem uma decisão clara (por exemplo, se o modelo se recusar), não libera
        return isinstance(decision, ScopeDecision) and decision.in_scope
