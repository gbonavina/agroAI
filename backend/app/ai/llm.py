from collections.abc import AsyncIterator

from openai import AsyncOpenAI, AsyncStream
from openai.types.chat import ChatCompletionChunk


class OpenAILLMProvider:
    def __init__(self, client: AsyncOpenAI, model: str, reasoning_effort: str):
        self.client = client
        self.model = model
        self.reasoning_effort = reasoning_effort

    async def generate(self, system: str, user: str) -> str:
        resp = await self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            reasoning_effort=self.reasoning_effort
        )
        content = resp.choices[0].message.content

        if content is None:
            raise RuntimeError("esperava resposta do modelo, mas não houve conteúdo")
        return content

    async def generate_stream(self, system: str, user: str) -> AsyncIterator[str]:
        """Como generate, mas devolve o texto em pedaços.

        A chamada à OpenAI é feita aqui, antes do primeiro pedaço: se ela falhar,
        a rota ainda pode responder com um status de erro.
        """
        stream = await self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            reasoning_effort=self.reasoning_effort,
            stream=True,
        )
        return self._read_stream(stream)

    async def _read_stream(self, stream: AsyncStream[ChatCompletionChunk]) -> AsyncIterator[str]:
        has_content = False
        # o async with fecha a conexão se o cliente desistir no meio da resposta
        async with stream:
            async for chunk in stream:
                if chunk.choices and (content := chunk.choices[0].delta.content):
                    has_content = True
                    yield content

        if not has_content:
            raise RuntimeError("esperava resposta do modelo, mas não houve conteúdo")
