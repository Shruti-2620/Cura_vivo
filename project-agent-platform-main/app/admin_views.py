from sqladmin import ModelView
from app.database.models import User, UserProfile, OTP, TempFCM, AuditLog
from passlib.context import CryptContext

# Import Plugin Models
from plugins.organizations.models import Organization, OrganizationRole, OrganizationMembership
from plugins.knowledge.models import KnowledgeBase, KnowledgeDocument
from plugins.todos.models import TODO
from plugins.agents.models import AgentDefinition, AgentToolPermission, AgentKnowledgePermission
from plugins.agents.tool_models import ToolRegistry, ComposioConnection
from plugins.executions.models import Execution, ExecutionStep, ExecutionCheckpoint

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

class UserAdmin(ModelView, model=User):
    # Columns to display in the list view (like Django's list_display)
    column_list = [User.id, User.username, User.email, User.is_active, User.is_admin, User.created_at]
    
    # Columns you can search by (like Django's search_fields)
    column_searchable_list = [User.username, User.email]
    
    # Columns you can sort by
    column_sortable_list = [User.id, User.username, User.created_at]
    
    # Fields to exclude from the edit/create form (like Django's exclude)
    form_excluded_columns = [User.created_at]
    
    # Detail view exclusions
    column_details_exclude_list = [User.password]

    # Default sort
    column_default_sort = [(User.id, True)] # True = descending

    name = "User"
    name_plural = "Users"
    category = "Database Input"
    icon = "fa-solid fa-user"
    can_create = True
    can_edit = True
    can_delete = True
    can_view_details = True
    can_export = True
    
    async def on_model_change(self, data, model, is_created, request):
        if "password" in data and data["password"]:
            # Only hash if it's not already a bcrypt hash
            if not data["password"].startswith("$2b$"):
                data["password"] = pwd_context.hash(data["password"])
        return data


class UserProfileAdmin(ModelView, model=UserProfile):
    column_list = [UserProfile.id, UserProfile.user_id, UserProfile.full_name, UserProfile.gender]
    column_searchable_list = [UserProfile.full_name]
    column_sortable_list = [UserProfile.id, UserProfile.user_id]
    
    name = "User Profile"
    name_plural = "User Profiles"
    category = "Database Input"
    icon = "fa-solid fa-id-card"
    can_create = True
    can_edit = True
    can_delete = True
    can_view_details = True
    can_export = True
    
class OTPAdmin(ModelView, model=OTP):
    column_list = [OTP.id, OTP.phone_number, OTP.email, OTP.otp_code, OTP.is_used, OTP.created_at, OTP.expires_at]
    column_searchable_list = [OTP.phone_number, OTP.email, OTP.otp_code]
    column_sortable_list = [OTP.id, OTP.created_at, OTP.expires_at]
    
    name = "OTP Log"
    name_plural = "OTP Logs"
    category = "Database Input"
    icon = "fa-solid fa-key"
    can_create = True
    can_edit = True
    can_delete = True
    can_view_details = True
    can_export = True

class TempFCMAdmin(ModelView, model=TempFCM):
    column_list = [TempFCM.id, TempFCM.phone_number, TempFCM.fcm_token, TempFCM.created_at]
    column_searchable_list = [TempFCM.phone_number]
    column_sortable_list = [TempFCM.id, TempFCM.created_at]
    
    name = "Temp FCM"
    name_plural = "Temp FCMs"
    category = "Database Input"
    icon = "fa-solid fa-mobile-screen"
    can_create = True
    can_edit = True
    can_delete = True
    can_view_details = True
    can_export = True

class AuditLogAdmin(ModelView, model=AuditLog):
    column_list = [AuditLog.id, AuditLog.user_id, AuditLog.username, AuditLog.action, AuditLog.ip_address, AuditLog.timestamp]
    column_searchable_list = [AuditLog.username, AuditLog.action, AuditLog.ip_address]
    column_sortable_list = [AuditLog.id, AuditLog.timestamp]
    
    name = "Audit Log"
    name_plural = "Audit Logs"
    category = "Database Input"
    icon = "fa-solid fa-clipboard-list"
    can_create = True
    can_edit = True
    can_delete = True
    can_view_details = True
    can_export = True



# New Admin Views for Project Agent Platform
class OrganizationAdmin(ModelView, model=Organization):
    column_list = [Organization.id, Organization.name, Organization.is_active, Organization.created_at]
    category = "Project Agent"
    icon = "fa-solid fa-building"

class OrganizationRoleAdmin(ModelView, model=OrganizationRole):
    column_list = [OrganizationRole.id, OrganizationRole.name, OrganizationRole.organization_id]
    category = "Project Agent"

class OrganizationMembershipAdmin(ModelView, model=OrganizationMembership):
    column_list = [OrganizationMembership.id, OrganizationMembership.user_id, OrganizationMembership.organization_id, OrganizationMembership.role_id]
    category = "Project Agent"

class KnowledgeBaseAdmin(ModelView, model=KnowledgeBase):
    column_list = [KnowledgeBase.id, KnowledgeBase.name, KnowledgeBase.organization_id]
    category = "Project Agent"

class KnowledgeDocumentAdmin(ModelView, model=KnowledgeDocument):
    column_list = [KnowledgeDocument.id, KnowledgeDocument.title, KnowledgeDocument.status, KnowledgeDocument.knowledge_base_id]
    category = "Project Agent"

class TODOAdmin(ModelView, model=TODO):
    column_list = [TODO.id, TODO.title, TODO.status, TODO.organization_id, TODO.agent_id]
    category = "Project Agent"
    icon = "fa-solid fa-list-check"

class AgentDefinitionAdmin(ModelView, model=AgentDefinition):
    column_list = [AgentDefinition.id, AgentDefinition.name, AgentDefinition.is_active, AgentDefinition.organization_id]
    category = "Project Agent"
    icon = "fa-solid fa-robot"

class AgentToolPermissionAdmin(ModelView, model=AgentToolPermission):
    column_list = [AgentToolPermission.id, AgentToolPermission.agent_id, AgentToolPermission.tool_id]
    category = "Project Agent"

class AgentKnowledgePermissionAdmin(ModelView, model=AgentKnowledgePermission):
    column_list = [AgentKnowledgePermission.id, AgentKnowledgePermission.agent_id, AgentKnowledgePermission.knowledge_base_id]
    category = "Project Agent"

class ToolRegistryAdmin(ModelView, model=ToolRegistry):
    column_list = [ToolRegistry.id, ToolRegistry.name, ToolRegistry.provider, ToolRegistry.is_active]
    category = "Project Agent"
    icon = "fa-solid fa-wrench"

class ComposioConnectionAdmin(ModelView, model=ComposioConnection):
    column_list = [ComposioConnection.id, ComposioConnection.app_name, ComposioConnection.user_id, ComposioConnection.organization_id]
    category = "Project Agent"

class ExecutionAdmin(ModelView, model=Execution):
    column_list = [Execution.id, Execution.status, Execution.todo_id, Execution.agent_id]
    category = "Project Agent"
    icon = "fa-solid fa-play"

class ExecutionStepAdmin(ModelView, model=ExecutionStep):
    column_list = [ExecutionStep.id, ExecutionStep.step_type, ExecutionStep.status, ExecutionStep.execution_id]
    category = "Project Agent"

class ExecutionCheckpointAdmin(ModelView, model=ExecutionCheckpoint):
    column_list = [ExecutionCheckpoint.id, ExecutionCheckpoint.execution_id, ExecutionCheckpoint.created_at]
    category = "Project Agent"

# List of all views to easily register them later
admin_views = [
    UserAdmin, UserProfileAdmin, OTPAdmin, TempFCMAdmin, AuditLogAdmin,
    OrganizationAdmin, OrganizationRoleAdmin, OrganizationMembershipAdmin,
    KnowledgeBaseAdmin, KnowledgeDocumentAdmin,
    TODOAdmin,
    AgentDefinitionAdmin, AgentToolPermissionAdmin, AgentKnowledgePermissionAdmin,
    ToolRegistryAdmin, ComposioConnectionAdmin,
    ExecutionAdmin, ExecutionStepAdmin, ExecutionCheckpointAdmin
]
