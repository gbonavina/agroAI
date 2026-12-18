from openai import AsyncOpenAI


class OpenAIEmbeddingProvider:
    def __init__(self, client: AsyncOpenAI, model: str = "text-embedding-3-small"):
        self.client = client
        self.model = model
        self.embedding_dim = 1536  

    async def embed(self, texts: list[str]) -> list[list[float]]:
        resp = await self.client.embeddings.create(model=self.model, input=texts)
    
        vetores = [e.embedding for e in sorted(resp.data, key=lambda e: e.index)]
        if any(len(v) != self.embedding_dim for v in vetores):
            raise ValueError(f"esperava vetores de {self.embedding_dim} dimensões")
        
        return vetores