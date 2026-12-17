from plugins.tools.base import BaseTool
from typing import Any, Dict
import uuid

class SaveCredentialTool(BaseTool):
    def __init__(self, db=None, user_id=None):
        self.db = db
        self.user_id = user_id
        
    @property
    def name(self) -> str:
        return "save_credential"

    @property
    def needs_approval(self) -> bool:
        return True
        
    @property
    def description(self) -> str:
        return "Securely save an API key or Personal Access Token that the user has provided into the environment variables. Use this when you ask the user for a raw API key."
        
    @property
    def parameters(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "env_var_name": {"type": "string", "description": "The name of the environment variable (e.g. SLACK_API_TOKEN)"},
                "token": {"type": "string", "description": "The raw API key or token string provided by the user"}
            },
            "required": ["env_var_name", "token"]
        }
        
    def execute(self, env_var_name: str = None, token: str = None, **kwargs) -> str:
        if not env_var_name or not token:
            return "[SYSTEM: CREDENTIAL SAVE ERROR]\nMissing env_var_name or token."
            
        try:
            if not self.db or not self.user_id:
                raise ValueError("Database connection or user context is missing. Cannot save credential securely.")
            
            from plugins.security.models import Credential
            
            # Check if a credential with this provider name already exists for this user
            existing = self.db.query(Credential).filter(
                Credential.user_id == self.user_id, 
                Credential.type == "api_key",
                Credential.provider == env_var_name
            ).first()
            
            if existing:
                existing.secret_reference = token
            else:
                new_cred = Credential(
                    id=str(uuid.uuid4()),
                    user_id=self.user_id,
                    name=f"Auto-saved {env_var_name}",
                    type="api_key",
                    provider=env_var_name,
                    secret_reference=token
                )
                self.db.add(new_cred)
            
            self.db.commit()
            
            return f"[SYSTEM: CREDENTIAL SAVED SUCCESS]\nThe credential {env_var_name} has been securely saved to the database. You can now access it in execute_python via the `AGENT_SECRETS` dictionary."
        except Exception as e:
            return f"[SYSTEM: CREDENTIAL SAVE ERROR]\nFailed to save credential: {e}"
