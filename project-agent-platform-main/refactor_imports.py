import os

replacements = {
    "app.database.organization_models": "plugins.organizations.models",
    "app.database.agent_models": "plugins.agents.models",
    "app.database.todo_models": "plugins.todos.models",
    "app.database.knowledge_models": "plugins.knowledge.models",
    "app.database.tool_models": "plugins.agents.tool_models",
    "app.database.execution_models": "plugins.executions.models",
    "app.api.organizations": "plugins.organizations.routes",
    "app.api.agents": "plugins.agents.routes",
    "app.api.audit": "plugins.audit.service",
    "app.api.auth.authorization": "plugins.organizations.authorization",
    "app.agent.agent_manager": "plugins.agents.manager",
    "app.agent.agent_runtime": "plugins.agents.runtime",
    "app.agent.composio_client": "plugins.agents.composio",
    "app.agent.execution_engine": "plugins.executions.engine",
    "app.agent.events": "plugins.executions.events",
    "app.agent.queue": "plugins.executions.queue",
    "app.agent.worker": "plugins.executions.worker"
}

def process_file(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
        
    original = content
    for old, new in replacements.items():
        content = content.replace(old, new)
        
    if content != original:
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)
        print(f"Updated {filepath}")

plugins_dir = "plugins"
for root, dirs, files in os.walk(plugins_dir):
    for file in files:
        if file.endswith(".py"):
            process_file(os.path.join(root, file))

print("Refactoring complete.")
