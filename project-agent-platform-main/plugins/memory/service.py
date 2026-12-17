import openai
import os
from sqlalchemy.orm import Session
from sqlalchemy import select
from typing import List, Optional

from plugins.memory.models import AgentMemory

class MemoryService:
    def __init__(self, db: Session):
        self.db = db
        self.api_key = os.getenv("OPENAI_API_KEY")
        if not self.api_key:
            raise ValueError("OPENAI_API_KEY environment variable is missing for MemoryService")
        self.client = openai.OpenAI(
            api_key=self.api_key,
            base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
        )
        self.model = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")

    def _get_embedding(self, text: str) -> List[float]:
        """Fetch embedding vector from OpenAI for a given text."""
        # Replace newlines as recommended by OpenAI
        text = text.replace("\n", " ")
        response = self.client.embeddings.create(
            input=[text],
            model=self.model
        )
        return response.data[0].embedding

    def save_memory(self, organization_id: int, content: str, category: Optional[str] = None, user_id: Optional[int] = None) -> AgentMemory:
        """Embed and save a new memory to the database."""
        vector = self._get_embedding(content)
        
        memory = AgentMemory(
            organization_id=organization_id,
            user_id=user_id,
            content=content,
            category=category,
            embedding=vector
        )
        self.db.add(memory)
        self.db.commit()
        self.db.refresh(memory)
        return memory

    def search_memories(self, organization_id: int, user_id: int, query: str, limit: int = 5) -> List[AgentMemory]:
        """Search for memories semantically similar to the query using Python math."""
        import math
        from sqlalchemy import or_
        
        # Fast-path: skip embedding API call if no memories exist yet
        memories = self.db.query(AgentMemory).filter(
            AgentMemory.organization_id == organization_id,
            or_(AgentMemory.user_id == user_id, AgentMemory.user_id == None)
        ).all()
        
        if not memories:
            return []
        
        # 1. Embed the search query (only if memories exist)
        query_vector = self._get_embedding(query)
        
        if not memories:
            return []
            
        def cosine_similarity(v1, v2):
            dot_product = sum(a * b for a, b in zip(v1, v2))
            mag1 = math.sqrt(sum(a * a for a in v1))
            mag2 = math.sqrt(sum(b * b for b in v2))
            if mag1 == 0 or mag2 == 0:
                return 0.0
            return dot_product / (mag1 * mag2)
            
        # 3. Score and sort (higher similarity is better)
        scored_memories = []
        for m in memories:
            sim = cosine_similarity(query_vector, m.embedding)
            scored_memories.append((sim, m))
            
        scored_memories.sort(key=lambda x: x[0], reverse=True)
        
        # Return top N results
        return [m for sim, m in scored_memories[:limit]]
