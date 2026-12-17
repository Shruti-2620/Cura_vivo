import os
import io
import uuid
import tempfile
from typing import List, Dict, Optional
from sqlalchemy.orm import Session
from fastapi import UploadFile, HTTPException

from plugins.knowledge.models import KnowledgeBase, KnowledgeDocument
from pymilvus import MilvusClient

# Lazy-load OpenAI
import openai

MILVUS_DB_PATH = os.path.join(os.path.dirname(__file__), "knowledge_milvus.db")

class KnowledgeService:
    def __init__(self, db: Session):
        self.db = db
        milvus_uri = os.getenv("MILVUS_URI")
        if milvus_uri:
            self.milvus = MilvusClient(uri=milvus_uri)
        else:
            self.milvus = MilvusClient(MILVUS_DB_PATH)
        
        # Ensure collection exists
        if not self.milvus.has_collection("knowledge_chunks"):
            self.milvus.create_collection(
                collection_name="knowledge_chunks",
                dimension=1536,  # OpenAI text-embedding-3-small dimension
                auto_id=True,
                enable_dynamic_field=True
            )
            try:
                index_params = self.milvus.prepare_index_params()
                index_params.add_index(field_name="user_id", index_type="INVERTED")
                self.milvus.create_index(
                    collection_name="knowledge_chunks",
                    index_params=index_params,
                )
            except Exception as e:
                # Scalar index is optional. A bad index call must not block uploads.
                print(f"knowledge_chunks index skipped: {e}")

    async def create_knowledge_base(self, organization_id: int, user_id: int, name: str, description: Optional[str] = None) -> KnowledgeBase:
        kb = KnowledgeBase(
            organization_id=organization_id,
            user_id=user_id,
            name=name,
            description=description
        )
        self.db.add(kb)
        self.db.commit()
        self.db.refresh(kb)
        return kb

    async def upload_document(
        self,
        user_id: int,
        organization_id: int,
        file: UploadFile,
        kb_id: Optional[int] = None,
        execution_id: Optional[str] = None,
    ) -> Dict:
        # Verify ownership if kb_id is provided
        if kb_id:
            kb = self.db.query(KnowledgeBase).filter(
                KnowledgeBase.id == kb_id,
                KnowledgeBase.user_id == user_id,
                KnowledgeBase.organization_id == organization_id
            ).first()
            if not kb:
                raise HTTPException(status_code=403, detail="Knowledge base not found or access denied")

        filename = file.filename or "upload.bin"
        ext = os.path.splitext(filename)[1].lower()
        if ext not in {".pdf", ".docx", ".txt", ".md", ".csv"}:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported file type '{ext}'. Use PDF, DOCX, TXT, MD, or CSV.",
            )

        doc = KnowledgeDocument(
            knowledge_base_id=kb_id,
            execution_id=execution_id,
            user_id=user_id,
            title=filename,
            file_type=file.content_type,
            status="PROCESSING",
        )
        self.db.add(doc)
        self.db.commit()
        self.db.refresh(doc)

        with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
            content = await file.read()
            if not content:
                doc.status = "FAILED"
                self.db.commit()
                raise HTTPException(status_code=400, detail="Empty file")
            tmp.write(content)
            tmp_path = tmp.name

        md_text = ""
        chunks: List[str] = []
        try:
            md_text = self._extract_text(tmp_path, ext)
            chunks = self._chunk_text(md_text)

            if not chunks:
                doc.status = "FAILED"
                self.db.commit()
                raise HTTPException(status_code=400, detail="No extractable text in file")

            api_key = os.getenv("OPENAI_API_KEY")
            client = openai.AsyncOpenAI(
                api_key=api_key,
                base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
            )

            resp = await client.embeddings.create(
                input=chunks,
                model=os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small"),
            )
            embeddings = [data.embedding for data in resp.data]

            milvus_data = []
            for i, chunk in enumerate(chunks):
                milvus_data.append({
                    "organization_id": organization_id,
                    "user_id": user_id,
                    "kb_id": kb_id if kb_id else 0,
                    "execution_id": execution_id if execution_id else "",
                    "document_id": doc.id,
                    "chunk_index": i,
                    "text": chunk,
                    "vector": embeddings[i],
                })

            self.milvus.insert(collection_name="knowledge_chunks", data=milvus_data)

            doc.status = "COMPLETED"
            self.db.commit()
        except HTTPException:
            raise
        except Exception as e:
            print(f"Error processing document: {e}")
            doc.status = "FAILED"
            self.db.commit()
            raise HTTPException(status_code=500, detail=f"Failed to process document: {e}")
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

        preview_limit = int(os.getenv("KNOWLEDGE_UPLOAD_PREVIEW_CHARS", "12000"))
        return {
            "document": doc,
            "text_preview": (md_text or "")[:preview_limit],
            "char_count": len(md_text or ""),
            "chunk_count": len(chunks),
        }

    @staticmethod
    def _chunk_text(text: str, chunk_size: int = 1000, overlap: int = 100) -> List[str]:
        cleaned = (text or "").strip()
        if not cleaned:
            return []
        if len(cleaned) <= chunk_size:
            return [cleaned]
        chunks: List[str] = []
        step = max(1, chunk_size - overlap)
        i = 0
        while i < len(cleaned):
            chunks.append(cleaned[i : i + chunk_size])
            i += step
        return chunks

    def _extract_text(self, file_path: str, ext: str) -> str:
        if ext == ".pdf":
            import fitz  # PyMuPDF

            pdf = fitz.open(file_path)
            try:
                parts = []
                for page in pdf:
                    parts.append(page.get_text("text") or "")
                return "\n\n".join(p.strip() for p in parts if p and p.strip())
            finally:
                pdf.close()
        if ext == ".docx":
            import docx

            document = docx.Document(file_path)
            return "\n\n".join(p.text for p in document.paragraphs if p.text and p.text.strip())
        if ext in {".txt", ".md", ".csv"}:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                return f.read()
        raise ValueError(f"Unsupported file type: {ext}")
