from typing import Protocol


class EmbeddingProvider(Protocol):
    model: str
    dimensions:int 
    
    async def embed(self, texts: list[str]) -> list[list[float]]:
        ...