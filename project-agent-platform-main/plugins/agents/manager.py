import os
from sqlalchemy.orm import Session
from plugins.agents.models import AgentDefinition, AgentToolPermission, AgentKnowledgePermission
from fastapi import HTTPException

class AgentManager:
    def __init__(self, db: Session):
        self.db = db

    def create_agent(self, organization_id: int, name: str, description: str, system_instructions: str, model_config: dict = None) -> AgentDefinition:
        agent = AgentDefinition(
            organization_id=organization_id,
            name=name,
            description=description,
            system_instructions=system_instructions,
            model_config=model_config or {"model": os.getenv("OPENAI_MODEL_NAME", "gpt-4o"), "temperature": 0.0}
        )
        self.db.add(agent)
        self.db.commit()
        self.db.refresh(agent)
        return agent
        
    def get_agent(self, agent_id: int, organization_id: int) -> AgentDefinition:
        agent = self.db.query(AgentDefinition).filter(
            AgentDefinition.id == agent_id,
            AgentDefinition.organization_id == organization_id
        ).first()
        
        if not agent:
            raise HTTPException(status_code=404, detail="Agent not found in this organization")
        return agent

    def assign_tools(self, agent_id: int, organization_id: int, tool_ids: list[str]):
        agent = self.get_agent(agent_id, organization_id)
        
        self.db.query(AgentToolPermission).filter(AgentToolPermission.agent_id == agent.id).delete()
        
        for t_id in tool_ids:
            perm = AgentToolPermission(agent_id=agent.id, tool_id=t_id)
            self.db.add(perm)
            
        self.db.commit()

    def assign_knowledge(self, agent_id: int, organization_id: int, knowledge_base_ids: list[int]):
        agent = self.get_agent(agent_id, organization_id)
        
        self.db.query(AgentKnowledgePermission).filter(AgentKnowledgePermission.agent_id == agent.id).delete()
        
        for kb_id in knowledge_base_ids:
            perm = AgentKnowledgePermission(agent_id=agent.id, knowledge_base_id=kb_id)
            self.db.add(perm)
            
        self.db.commit()
