import sqlite3
import os

db_path = os.path.join(os.path.dirname(__file__), 'app.db')
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

def add_column(table, col_name, col_type):
    try:
        cursor.execute(f"ALTER TABLE {table} ADD COLUMN {col_name} {col_type}")
        print(f"Added {col_name} to {table}")
    except sqlite3.OperationalError as e:
        if "duplicate column name" in str(e):
            pass
        else:
            print(f"Error adding {col_name} to {table}: {e}")

# AgentDefinition columns
add_column("agent_definitions", "user_id", "INTEGER REFERENCES users(id) ON DELETE CASCADE")
add_column("agent_definitions", "purpose", "TEXT")
add_column("agent_definitions", "system_instructions", "TEXT")
add_column("agent_definitions", "capabilities", "JSON")
add_column("agent_definitions", "tools", "JSON")
add_column("agent_definitions", "permissions", "JSON")
add_column("agent_definitions", "memory_config", "JSON")
add_column("agent_definitions", "learning_config", "JSON")
add_column("agent_definitions", "execution_config", "JSON")

# Execution columns
add_column("executions", "workflow_id", "VARCHAR")
add_column("executions", "workflow_version_id", "VARCHAR")
add_column("executions", "trigger_type", "VARCHAR")
add_column("executions", "input", "JSON")
add_column("executions", "output", "JSON")
add_column("executions", "error_code", "VARCHAR")
add_column("executions", "retry_of_execution_id", "INTEGER REFERENCES executions(id) ON DELETE SET NULL")
add_column("executions", "duration", "INTEGER")

# ExecutionStep columns
add_column("execution_steps", "workflow_step_id", "VARCHAR")
add_column("execution_steps", "step_version", "VARCHAR")
add_column("execution_steps", "requires_human", "BOOLEAN DEFAULT 0")
add_column("execution_steps", "human_intervention_type", "VARCHAR")
add_column("execution_steps", "human_intervention_status", "VARCHAR")
add_column("execution_steps", "human_input", "JSON")
add_column("execution_steps", "retry_count", "INTEGER DEFAULT 0")
add_column("execution_steps", "max_retries", "INTEGER DEFAULT 3")
add_column("execution_steps", "error_code", "VARCHAR")
add_column("execution_steps", "error_type", "VARCHAR")
add_column("execution_steps", "error_message", "TEXT")
add_column("execution_steps", "duration", "INTEGER")

# IntegrationProvider columns
add_column("integration_providers", "aliases", "JSON")

conn.commit()
conn.close()

# Also, create tables for the new security models and tool models
from app.database.database import engine, Base
from plugins.security.models import Permission, Role, RolePermission, Credential
from plugins.tools.models import Tool, ToolVersion, ToolPermission

Base.metadata.create_all(bind=engine)
print("Migration completed.")
