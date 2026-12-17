import os
from typing import Dict, Any, Type
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from plugins.tools.base import BaseTool
from pymilvus import MilvusClient

class SearchKnowledgeInput(BaseModel):
    query: str = Field(..., description="The semantic search query to find information in the user's knowledge base")

_milvus_client = None

def get_milvus_client():
    global _milvus_client
    if _milvus_client is None:
        milvus_uri = os.getenv("MILVUS_URI")
        if milvus_uri:
            _milvus_client = MilvusClient(uri=milvus_uri)
        else:
            db_path = os.path.join(os.path.dirname(__file__), "..", "knowledge", "knowledge_milvus.db")
            _milvus_client = MilvusClient(db_path)
    return _milvus_client

class SearchKnowledgeTool(BaseTool):
    def __init__(self, db: Session, user_id: int, execution_id: str = None):
        self.db = db
        self.user_id = user_id
        self.execution_id = execution_id
        self.milvus = get_milvus_client()
        
    @property
    def name(self) -> str:
        return "search_knowledge"

    @property
    def effect(self) -> str:
        return "read"
        
    @property
    def description(self) -> str:
        return "Searches the user's private knowledge base documents (PDFs, Word files, etc.) for information. ALWAYS use this tool when the user asks questions about their uploaded files or manuals."
        
    @property
    def parameters(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "The search query to match against document contents."}
            },
            "required": ["query"]
        }
        
    def execute(self, query: str = None, **kwargs) -> str:
        if not query:
            return "Error: query parameter is required."
            
        if not self.milvus.has_collection("knowledge_chunks"):
            return "The knowledge base is currently empty or uninitialized."
            
        import openai
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            return "Error: OPENAI_API_KEY is not configured."
            
        try:
            client = openai.OpenAI(
                api_key=api_key,
                base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
            )
            resp = client.embeddings.create(
                input=[query],
                model=os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")
            )
            query_vector = resp.data[0].embedding
            
            # Per-user isolation only — chat uploads + knowledge bases are both searchable
            search_expr = f"user_id == {self.user_id}"
            
            # pymilvus 2.6+ uses filter= (expr= collides and raises
            # "got multiple values for argument 'expr'")
            results = self.milvus.search(
                collection_name="knowledge_chunks",
                data=[query_vector],
                limit=5,
                output_fields=["text", "document_id"],
                filter=search_expr,
            )
            
            if not results or not results[0]:
                return f"No matching documents found in the knowledge base for: {query}"
                
            out = "Knowledge Base Search Results:\n\n"
            for hit in results[0]:
                text = hit["entity"].get("text", "")
                doc_id = hit["entity"].get("document_id", "Unknown")
                out += f"[Document ID: {doc_id}]\n{text}\n\n---\n"
                
            return out
        except Exception as e:
            return f"Error executing knowledge search: {str(e)}"
