from plugins.tools.base import BaseTool
from typing import Any, Dict
import traceback

class SaveMemoryTool(BaseTool):
    def __init__(self, db=None, user_id=None, execution_id=None):
        self.db = db
        self.user_id = user_id
        self.execution_id = execution_id
        
    @property
    def name(self) -> str:
        return "save_memory"
        
    @property
    def description(self) -> str:
        return (
            "Permanently save an important fact to Vector Long-Term Memory. "
            "work_criteria (fingerprint + rules) → always PRIVATE to this owner. "
            "Platform mistakes any twin would hit the same way "
            "(ImportError, share-before-send, get_secret token shape) → "
            "category=mistake_lesson_global + is_global=true. "
            "Owner prefs / tone / personal corrections → category=mistake_lesson (private)."
        )
        
    @property
    def parameters(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "content": {
                    "type": "string",
                    "description": (
                        "Fact to remember. Be specific. "
                        "For lessons include what failed and the correct approach."
                    ),
                },
                "category": {
                    "type": "string",
                    "description": (
                        "e.g. work_criteria | mistake_lesson (private) | "
                        "mistake_lesson_global (org-wide platform) | preference | api_docs"
                    ),
                },
                "is_global": {
                    "type": "boolean",
                    "description": (
                        "true only for org-wide platform rules "
                        "(sandbox imports, sharing, auth). Never for work_criteria or owner prefs."
                    ),
                },
            },
            "required": ["content"],
        }
        
    def execute(self, content: str = None, category: str = None, is_global: bool = False, **kwargs) -> str:
        if not content:
            return "[SYSTEM: MEMORY ERROR]\nMissing content."
            
        if not self.db or not self.execution_id or not self.user_id:
            return "[SYSTEM: MEMORY ERROR]\nDatabase or Execution context missing."
            
        try:
            from plugins.executions.models import Execution
            from plugins.memory.service import MemoryService
            
            exec_obj = self.db.query(Execution).filter(Execution.id == self.execution_id).first()
            if not exec_obj or not exec_obj.organization_id:
                return "[SYSTEM: MEMORY ERROR]\nCould not resolve organization context."

            cat = (category or "").strip().lower()
            text = content or ""

            # Always private: owner criteria / prefs (never org-wide)
            force_private = cat in (
                "work_criteria",
                "assignment_rubric",
                "rubric",
                "criteria",
                "policy",
                "grading",
                "counterparty",
                "preference",
            ) or any(
                k in text.lower()[:120]
                for k in ("work_criteria", "assignment_rubric", "i prefer", "for me only")
            )

            force_global = cat == "mistake_lesson_global"
            # Classify lesson-ish categories (and bare content) into platform vs owner
            if not force_private and cat in ("", "mistake_lesson", "mistake_lesson_global"):
                try:
                    from plugins.executions.lessons import classify_lesson_scope
                    scoped_global, kind = classify_lesson_scope(text)
                    if kind in ("owner_pref", "owner_correction"):
                        force_private = True
                        force_global = False
                    elif scoped_global:
                        force_global = True
                except Exception:
                    pass

            if force_private:
                is_global = False
                if cat == "mistake_lesson_global":
                    category = "mistake_lesson"
            elif force_global:
                is_global = True
                category = "mistake_lesson_global"
            elif is_global and cat not in ("mistake_lesson_global", "api_docs", "code", ""):
                is_global = False

            if is_global and (category or "").strip().lower() in ("", "mistake_lesson"):
                category = "mistake_lesson_global"
            if not is_global and (category or "").strip().lower() == "mistake_lesson_global":
                category = "mistake_lesson"

            service = MemoryService(self.db)
            memory = service.save_memory(
                organization_id=exec_obj.organization_id,
                user_id=None if is_global else self.user_id,
                content=content,
                category=category,
            )
                
            scope = "GLOBAL (Organization-wide)" if is_global else "PRIVATE (Personal)"
            return f"[SYSTEM: MEMORY SAVED]\nSuccessfully committed to {scope} Vector Memory (ID: {memory.id})."
        except Exception as e:
            return f"[SYSTEM: MEMORY ERROR]\n{traceback.format_exc()}"
