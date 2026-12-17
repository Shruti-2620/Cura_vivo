from plugins.tools.base import BaseTool
from typing import Any, Dict
import json

class WriteDocumentTool(BaseTool):
    def __init__(self, db=None, execution_id=None):
        self.db = db
        self.execution_id = execution_id

    @property
    def name(self) -> str:
        return "write_document"
        
    @property
    def description(self) -> str:
        return "CRITICAL: Write or create a formatted document (Markdown, Code, or Plain Text) to present to the user. This will render the document in a beautiful, dedicated viewer alongside the chat. Use this whenever the user asks you to 'write a document', 'draft a proposal', 'write code', or generate any large artifact."
        
    @property
    def parameters(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "title": {"type": "string", "description": "The title of the document."},
                "content_type": {"type": "string", "enum": ["markdown", "code", "text", "html"], "description": "The type of the content."},
                "content": {"type": "string", "description": "The actual content of the document."}
            },
            "required": ["title", "content_type", "content"]
        }
        
    def execute(self, title: str = None, content_type: str = "markdown", content: str = None, **kwargs) -> str:
        title = title or kwargs.get("name") or kwargs.get("filename")
        content = content or kwargs.get("body") or kwargs.get("text") or kwargs.get("markdown")
        if not title or not content:
            return (
                "[SYSTEM: DOCUMENT ERROR]\nTitle and content are required. "
                "Call write_document with title and content both filled. Do not call complete."
            )
            
        doc_data = {
            "title": title,
            "content_type": content_type,
            "content": content
        }
        
        # We return a specially formatted string that the runtime will parse
        # to extract the document and inject it into the state.
        return f"[SYSTEM: DOCUMENT SAVED]\n{json.dumps(doc_data)}"
