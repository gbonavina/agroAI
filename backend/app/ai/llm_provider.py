from collections.abc import AsyncIterator
from typing import Protocol

class LLMProvider(Protocol):
    model: str
    reasoning_effort: str
    
    async def generate(self, system: str, user: str) -> str:
        ...

    async def generate_stream(self, system: str, user: str) -> AsyncIterator[str]:
        ...
