from app.database.database import Base, engine, SessionLocal, get_db
from app.database.models import User, UserProfile, OTP, TempFCM, AuditLog

# Import plugin models so SQLAlchemy registry maps them correctly
from plugins.organizations.models import Organization, OrganizationRole, OrganizationMembership
from plugins.todos.models import TODO
from plugins.agents.models import AgentDefinition, AgentToolPermission, AgentKnowledgePermission
from plugins.agents.tool_models import ToolRegistry, ComposioConnection
from plugins.knowledge.models import KnowledgeBase, KnowledgeDocument
from plugins.executions.models import Execution, ExecutionStep, ExecutionCheckpoint
from plugins.security.models import Credential
from plugins.memory.models import AgentMemory as VectorAgentMemory
from plugins.skills.models import AgentMemory as SkillsAgentMemory
from plugins.tools.models import Tool
from plugins.intelligence.models import Signal
from plugins.intelligence.discovery import IntegrationDiscovery
from plugins.providers.google.models import GoogleWatchChannel
__all__ = [
    "Base", "engine", "SessionLocal", "get_db",
    "User", "UserProfile", "OTP", "TempFCM", "AuditLog",
    "GoogleWatchChannel",
]
