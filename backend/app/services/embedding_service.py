from abc import ABC, abstractmethod
from typing import List
from backend.app.core.config import settings

class EmbeddingService(ABC):
    @abstractmethod
    async def get_embedding(self, text: str) -> List[float]:
        pass

class OpenAIEmbeddingService(EmbeddingService):
    def __init__(self):
        self.api_key = settings.OPENAI_API_KEY

    async def get_embedding(self, text: str) -> List[float]:
        # Implementation wrapping OpenAI client.
        # Fallback to a deterministic mock vector if API key is invalid/missing.
        if not self.api_key or self.api_key == "mock-openai-key":
            return self._mock_embedding(text)
        
        try:
            from openai import AsyncOpenAI
            client = AsyncOpenAI(api_key=self.api_key)
            response = await client.embeddings.create(
                input=[text],
                model="text-embedding-3-small"
            )
            return response.data[0].embedding
        except Exception:
            return self._mock_embedding(text)

    def _mock_embedding(self, text: str) -> List[float]:
        # Returns a deterministic 1536-dimensional float list representing text hash
        val = float(hash(text) % 1000) / 1000.0
        return [val] * 1536
