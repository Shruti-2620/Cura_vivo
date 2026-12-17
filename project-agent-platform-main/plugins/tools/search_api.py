from plugins.tools.base import BaseTool
from typing import Any, Dict

class SearchApiDocsTool(BaseTool):
    @property
    def name(self) -> str:
        return "search_api_docs"

    @property
    def effect(self) -> str:
        return "read"
        
    @property
    def description(self) -> str:
        return "Search for the OpenAPI specification or API reference for a specific application and operation (e.g. 'hubspot', 'create contact'). Use this to dynamically learn how to interact with obscure APIs."
        
    @property
    def parameters(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "provider": {"type": "string", "description": "The application provider name (e.g. hubspot, linear, zoom)"},
                "operation": {"type": "string", "description": "The specific operation you need to perform (e.g. create a contact, list meetings)"}
            },
            "required": ["provider", "operation"]
        }
        
    def execute(self, provider: str = None, operation: str = None, **kwargs) -> str:
        if not provider or not operation:
            return "[SYSTEM: SEARCH ERROR]\nMissing provider or operation."
            
        from plugins.tools.websearch import search

        query = f"{provider} API {operation} endpoint request body example"
        results, error = search(query)
        if error:
            return f"[SYSTEM: API DOCS SEARCH ERROR]\n{error}"
        if not results:
            return (
                f"[SYSTEM: API DOCS SEARCH RESULTS for '{provider}' - '{operation}']\n"
                "No results. Try different wording, e.g. the exact endpoint path or the error message."
            )

        out = f"[SYSTEM: API DOCS SEARCH RESULTS for '{provider}' - '{operation}']\n"
        for item in results:
            out += (
                f"- Title: {item.get('title')}\n"
                f"  Snippet: {(item.get('content') or '')[:500]}\n"
                f"  URL: {item.get('url')}\n\n"
            )
        return out
