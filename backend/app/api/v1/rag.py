import json
from collections.abc import AsyncIterator
from typing import Any

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from app.api.deps import (
    get_answer_generation,
    get_assistant_service,
    get_conversation_service,
    get_current_user,
    get_question_limiter,
    get_rag_service,
)
from app.core.config import settings
from app.models.user import User
from app.schemas.rag import SearchHit, SearchRequest
from app.services.answer_generation import AnswerGeneration
from app.services.assistant_service import AssistantService
from app.services.conversation_service import ConversationService
from app.services.exceptions import AnswerGenerationFailed, AnswerGenerationStopped
from app.services.question_limiter import QuestionLimiter
from app.services.rag_service import RagService
from app.repositories.chunk import SearchResult
from app.schemas.ask import AskRequest, AskResponse


router = APIRouter(prefix="/rag", tags=["rag"])

def to_search_hit(r: SearchResult) -> SearchHit:
    return SearchHit(
        chunk_id=r.chunk.chunk_id,
        document_title=r.document.title,
        series=r.document.series,
        year=r.document.year,
        page=r.chunk.page,
        section_path=r.chunk.section_path,
        text=r.chunk.text,
        distance=r.distance,
        pdf_url=r.document.pdf_url,
    )

@router.post("/search", response_model=list[SearchHit])
async def search(
    body: SearchRequest,
    current_user: User = Depends(get_current_user),
    rag: RagService = Depends(get_rag_service),
    limiter: QuestionLimiter = Depends(get_question_limiter),
):
    await limiter.check(current_user.id)
    results = await rag.search(body.question, k=body.k, crop=body.crop)
    return [to_search_hit(r) for r in results]

@router.post("/ask", response_model=AskResponse)
async def ask(
    body: AskRequest,
    current_user: User = Depends(get_current_user),
    assistant: AssistantService = Depends(get_assistant_service),
    limiter: QuestionLimiter = Depends(get_question_limiter),
    conversations: ConversationService = Depends(get_conversation_service),
):
    conversation = await conversations.get_or_start(
        body.conversation_id, current_user.id, body.question
    )
    await limiter.check(current_user.id)
    history = await conversations.history(conversation)
    answer = await assistant.ask(
        current_user, body.question, history, k=settings.rag_top_k, crop=body.crop
    )
    sources = [to_search_hit(r) for r in answer.sources]
    message = await conversations.save_exchange(
        conversation, body.question, answer.text, [s.model_dump() for s in sources]
    )
    return AskResponse(conversation_id=message.conversation_id, answer=answer.text, sources=sources)


def sse(event: str, data: object) -> str:
    # em JSON, as quebras de linha da resposta não se confundem com as do protocolo SSE
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


async def answer_events(
    conversation_id: int, sources: list[dict[str, Any]], chunks: AsyncIterator[str]
) -> AsyncIterator[str]:
    yield sse("conversation", {"conversation_id": conversation_id})
    yield sse("sources", sources)
    try:
        async for text in chunks:
            yield sse("token", {"text": text})
    except AnswerGenerationStopped:
        yield sse("stopped", {"conversation_id": conversation_id})
        return
    except AnswerGenerationFailed:
        # o status 200 já foi enviado: só resta avisar o cliente por um evento
        yield sse("error", {"detail": "A resposta foi interrompida, tente novamente"})
        return
    yield sse("done", {"conversation_id": conversation_id})


@router.post(
    "/ask/stream",
    response_class=StreamingResponse,
    responses={200: {"content": {"text/event-stream": {}}}},
)
async def ask_stream(
    body: AskRequest,
    current_user: User = Depends(get_current_user),
    assistant: AssistantService = Depends(get_assistant_service),
    limiter: QuestionLimiter = Depends(get_question_limiter),
    conversations: ConversationService = Depends(get_conversation_service),
    generation: AnswerGeneration = Depends(get_answer_generation),
):
    """Mesma resposta do /ask, em Server-Sent Events.

    Ordem dos eventos: `conversation`, `sources`, vários `token` e, no fim, `done`,
    `error` ou `stopped` (parada por `POST /conversations/{id}/stop`).

    Se o cliente desconectar, a geração continua e a resposta fica no histórico. Enquanto
    isso, a mensagem aparece em `GET /conversations/{id}` com `status` `generating`.
    """
    conversation = await conversations.get_or_start(
        body.conversation_id, current_user.id, body.question
    )
    await limiter.check(current_user.id)
    history = await conversations.history(conversation)
    answer = await assistant.ask_stream(
        current_user, body.question, history, k=settings.rag_top_k, crop=body.crop
    )
    sources = [to_search_hit(r).model_dump() for r in answer.sources]
    message = await conversations.start_exchange(conversation, body.question, sources)
    chunks = generation.start(message.id, answer.chunks)
    return StreamingResponse(
        answer_events(message.conversation_id, sources, chunks),
        media_type="text/event-stream",
        # X-Accel-Buffering evita que o nginx segure os pedaços
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
