from plugins.tools.base import BaseTool
from typing import Any, Dict

class SearchWebTool(BaseTool):
    @property
    def name(self) -> str:
        return "search_web"

    @property
    def effect(self) -> str:
        return "read"
        
    @property
    def description(self) -> str:
        return "Search the live internet for API documentation, context, or missing information."
        
    @property
    def parameters(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "The search query, e.g. 'Notion API create page python example'"}
            },
            "required": ["query"]
        }
        
    def execute(self, query: str = None, **kwargs) -> str:
        if not query:
            return "[SYSTEM: SEARCH ERROR]\nMissing 'query' field in search_web payload."
            
        from plugins.tools.websearch import search

        results, error = search(query)
        if error:
            return f"[SYSTEM: SEARCH ERROR]\n{error}"
        if not results:
            return f"[SYSTEM: SEARCH RESULTS]\nNo results found for '{query}'"

        out = f"[SYSTEM: SEARCH RESULTS for '{query}']\n"
        for item in results:
            out += (
                f"\nTitle: {item.get('title')}\nURL: {item.get('url')}\n"
                f"Snippet: {(item.get('content') or '')[:500]}\n---"
            )
        return out
