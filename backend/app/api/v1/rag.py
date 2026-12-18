import json
import logging
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from app.api.deps import get_current_user, get_rag_service
from app.core.config import settings
from app.models.user import User
from app.schemas.rag import SearchHit, SearchRequest
from app.services.rag_service import AnswerStream, RagService
from app.repositories.chunk import SearchResult
from app.schemas.ask import AskRequest, AskResponse


logger = logging.getLogger(__name__)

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
    _user: User = Depends(get_current_user),
    rag: RagService = Depends(get_rag_service),
):
    results = await rag.search(body.question, k=body.k, crop=body.crop)
    return [to_search_hit(r) for r in results]

@router.post("/ask", response_model=AskResponse)
async def ask(
    body: AskRequest,
    _user: User = Depends(get_current_user),
    rag: RagService = Depends(get_rag_service),
):
    answer = await rag.ask(body.question, k=settings.rag_top_k, crop=body.crop)
    return AskResponse(
        answer=answer.text,
        sources=[to_search_hit(r) for r in answer.sources]
    )


def sse(event: str, data: object) -> str:
    # em JSON, as quebras de linha da resposta não se confundem com as do protocolo SSE
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


async def answer_events(answer: AnswerStream) -> AsyncIterator[str]:
    yield sse("sources", [to_search_hit(r).model_dump() for r in answer.sources])
    try:
        async for text in answer.chunks:
            yield sse("token", {"text": text})
    except Exception:
        # o status 200 já foi enviado: só resta avisar o cliente por um evento
        logger.exception("Falha durante o streaming da resposta")
        yield sse("error", {"detail": "A resposta foi interrompida, tente novamente"})
        return
    yield sse("done", {})


@router.post(
    "/ask/stream",
    response_class=StreamingResponse,
    responses={200: {"content": {"text/event-stream": {}}}},
)
async def ask_stream(
    body: AskRequest,
    _user: User = Depends(get_current_user),
    rag: RagService = Depends(get_rag_service),
):
    """Mesma resposta do /ask, em Server-Sent Events.

    Ordem dos eventos: `sources`, vários `token` e, no fim, `done` ou `error`.
    """
    answer = await rag.ask_stream(body.question, k=settings.rag_top_k, crop=body.crop)
    return StreamingResponse(
        answer_events(answer),
        media_type="text/event-stream",
        # X-Accel-Buffering evita que o nginx segure os pedaços
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
