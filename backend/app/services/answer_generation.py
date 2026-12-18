import asyncio
import logging
from collections.abc import AsyncIterator
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.enum import MessageStatus
from app.repositories.conversation_repository import ConversationRepository
from app.services.exceptions import AnswerGenerationFailed, AnswerGenerationStopped

logger = logging.getLogger(__name__)

# Sem ninguém conectado para desistir, é este limite que encerra uma geração travada.
GENERATION_TIMEOUT_SECONDS = 120

StreamItem = str | AnswerGenerationFailed | AnswerGenerationStopped | None


@dataclass
class _Running:
    collecting: asyncio.Task[None]  # lê os pedaços do modelo; é o que o stop cancela
    finishing: asyncio.Task[None]  # espera a leitura acabar e grava o resultado


# Gerações deste processo, pelo id da mensagem. Também mantém as tarefas vivas: o event
# loop só guarda referência fraca, e sem isto elas podem sumir no meio.
_running: dict[int, _Running] = {}


class AnswerGeneration:
    """Gera a resposta em uma tarefa à parte, que continua se o cliente desconectar."""

    def __init__(
        self,
        sessions: async_sessionmaker[AsyncSession],
        timeout: float = GENERATION_TIMEOUT_SECONDS,
    ):
        self.sessions = sessions
        self.timeout = timeout

    def start(self, message_id: int, chunks: AsyncIterator[str]) -> AsyncIterator[str]:
        """Começa a gerar e devolve o texto em pedaços, para quem estiver ouvindo.

        Quando a leitura acaba, a resposta já está gravada. A leitura levanta
        AnswerGenerationFailed se a geração falhar e AnswerGenerationStopped se for parada.
        """
        queue: asyncio.Queue[StreamItem] = asyncio.Queue()
        parts: list[str] = []
        collecting = asyncio.create_task(self._collect(chunks, parts, queue))
        finishing = asyncio.create_task(self._finish(message_id, collecting, parts, queue))
        _running[message_id] = _Running(collecting, finishing)
        finishing.add_done_callback(lambda _: _running.pop(message_id, None))
        return self._read(queue)

    async def stop(self, message_id: int) -> None:
        """Para a geração e espera o texto parcial ser gravado."""
        if running := _running.get(message_id):
            running.collecting.cancel()
            # wait, e não await: se esta requisição cair, a gravação continua
            await asyncio.wait({running.finishing})
            return

        # não está rodando aqui: o servidor reiniciou no meio, ou ela acabou de terminar
        async with self.sessions() as session:
            await ConversationRepository(session).stop_if_generating(message_id)

    async def _read(self, queue: asyncio.Queue[StreamItem]) -> AsyncIterator[str]:
        while (item := await queue.get()) is not None:
            if isinstance(item, Exception):
                raise item
            yield item

    async def _collect(
        self, chunks: AsyncIterator[str], parts: list[str], queue: asyncio.Queue[StreamItem]
    ) -> None:
        async with asyncio.timeout(self.timeout):
            async for text in chunks:
                parts.append(text)
                queue.put_nowait(text)

    async def _finish(
        self,
        message_id: int,
        collecting: asyncio.Task[None],
        parts: list[str],
        queue: asyncio.Queue[StreamItem],
    ) -> None:
        await asyncio.wait({collecting})

        status = MessageStatus.COMPLETE
        last_item: StreamItem = None
        if collecting.cancelled():
            status, last_item = MessageStatus.STOPPED, AnswerGenerationStopped()
        elif error := collecting.exception():
            logger.error("Falha ao gerar a resposta da mensagem %s", message_id, exc_info=error)
            status, last_item = MessageStatus.FAILED, AnswerGenerationFailed()

        try:
            # sessão própria: a da requisição pode já ter sido fechada
            async with self.sessions() as session:
                await ConversationRepository(session).finish_answer(
                    message_id, "".join(parts), status
                )
        except Exception:
            logger.exception("Falha ao gravar a resposta da mensagem %s", message_id)
            last_item = AnswerGenerationFailed()
        queue.put_nowait(last_item)
