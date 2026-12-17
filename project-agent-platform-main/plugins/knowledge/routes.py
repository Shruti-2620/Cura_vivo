from fastapi import APIRouter, Depends, Header, HTTPException, UploadFile, File, Form
from sqlalchemy.orm import Session
from typing import List, Optional

from app.database.database import get_db
from plugins.organizations.models import OrganizationMembership
from app.api.auth.auth import get_current_user
from app.database.models import User

from plugins.knowledge.models import KnowledgeBase, KnowledgeDocument
from plugins.knowledge.service import KnowledgeService

router = APIRouter()

@router.post("/bases")
async def create_knowledge_base(
    name: str = Form(...),
    description: Optional[str] = Form(None),
    x_organization_id: int = Header(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    membership = db.query(OrganizationMembership).filter(
        OrganizationMembership.user_id == current_user.id,
        OrganizationMembership.organization_id == x_organization_id,
        OrganizationMembership.is_active == True
    ).first()
    
    if not membership:
        raise HTTPException(status_code=403, detail="Not authorized")
        
    service = KnowledgeService(db)
    kb = await service.create_knowledge_base(
        organization_id=x_organization_id,
        user_id=current_user.id,
        name=name,
        description=description
    )
    
    return {"status": "success", "kb_id": kb.id}

@router.get("/bases")
async def list_knowledge_bases(
    x_organization_id: int = Header(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    kbs = db.query(KnowledgeBase).filter(
        KnowledgeBase.organization_id == x_organization_id,
        KnowledgeBase.user_id == current_user.id
    ).all()
    
    return [
        {
            "id": kb.id,
            "name": kb.name,
            "description": kb.description,
            "created_at": kb.created_at
        } for kb in kbs
    ]

@router.post("/documents")
async def upload_document(
    file: UploadFile = File(...),
    kb_id: Optional[int] = Form(None),
    execution_id: Optional[str] = Form(None),
    todo_id: Optional[str] = Form(None),
    x_organization_id: int = Header(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Chat uploads may pass todo_id; knowledge page passes kb_id.
    scoped_id = execution_id or (f"todo:{todo_id}" if todo_id else None)
    if not kb_id and not scoped_id:
        raise HTTPException(status_code=400, detail="Either kb_id, execution_id, or todo_id must be provided")

    service = KnowledgeService(db)
    result = await service.upload_document(
        user_id=current_user.id,
        organization_id=x_organization_id,
        file=file,
        kb_id=kb_id,
        execution_id=scoped_id,
    )
    doc = result["document"]

    return {
        "status": "success",
        "document_id": doc.id,
        "document_status": doc.status,
        "text_preview": result.get("text_preview", ""),
        "char_count": result.get("char_count", 0),
        "chunk_count": result.get("chunk_count", 0),
    }
