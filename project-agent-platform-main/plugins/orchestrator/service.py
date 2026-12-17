import os
import json
from openai import OpenAI
from sqlalchemy.orm import Session
from plugins.agents.manager import AgentManager

class OrchestratorService:
    @staticmethod
    def generate_plan(organization_id: int, todo_title: str, todo_description: str, user_timezone: str = "UTC", user_id: int = None, db_session=None) -> dict:
        """
        Calls OpenAI to dynamically generate a Plan (containing task decomposition and required Agent Personas).
        Returns the Plan as a dictionary (does NOT save to DB yet).
        """
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            return OrchestratorService._fallback_heuristic_plan(todo_title)
            
        client = OpenAI(
            api_key=api_key,
            base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
        )
        
        from datetime import datetime
        import zoneinfo
        try:
            tz = zoneinfo.ZoneInfo(user_timezone)
        except Exception:
            tz = zoneinfo.ZoneInfo("UTC")
        current_time = datetime.now(tz).strftime("%Y-%m-%d %I:%M %p %Z")
        
        memory_context = ""
        if db_session and user_id:
            try:
                from plugins.memory.service import MemoryService
                memory_service = MemoryService(db_session)
                memories = memory_service.search_memories(organization_id, user_id, todo_title, limit=3)
                if memories:
                    memory_context = "\nUSER CONTEXT (from memory):\n" + "\n".join([f"- {m.content}" for m in memories]) + "\n"
            except Exception as e:
                print(f"Failed to fetch Orchestrator memory: {e}")
        
        connected = "unknown — assume only what the runtime reports as connected"
        try:
            from plugins.executions.workspace_scope import load_capabilities
            connected = load_capabilities(user_id, db_session).summary()
        except Exception as e:
            print(f"[Orchestrator] capability lookup skipped: {e}")

        prompt = f"""Plan how to actually finish this. Think about the outcome, not about job titles.

Title: {todo_title}
Description: {todo_description or "No description provided."}
Current time: {current_time} ({user_timezone})
Connected capabilities: {connected}
{memory_context}

How to plan:
- Start from the end state: what must be true in the real world, and for whom, when this is done.
- Every step is a real action whose result can be checked. Name in the step what proves it
  (an id, a link, a status, a value read back). Drop any step that produces nothing the next step needs.
- Use only the connected capabilities above. If nothing connected can do it, say that in
  workflow_summary instead of inventing a step.
- Producing something for another person is not done until they can reach it: store it where they
  can open it, give them access, then deliver the link.
- Only ask the user when the answer cannot be discovered by a tool and a wrong guess is expensive.
  Prefer looking it up over asking. Never ask for API keys or credentials.
- One agent unless genuinely separate skills are needed. Agents are cheap to add and expensive to run.
- Extract NEW personal facts only if shared in this message (not from memory above).
- Keep system_prompt for each agent under 400 characters.

Return ONLY a valid JSON object with these keys:
- "intent_extracted": what the user actually wants, in one line
- "memory_fact": new personal fact to remember (null if none)
- "workflow_summary": one sentence on the approach and what will prove it worked
- "steps": ordered array of strings, each an action plus the evidence it must return
- "agents": array of {{name, description, system_prompt}}
- "required_inputs": array of {{key, question}} — only for things no tool can discover"""

        planner_model = os.getenv("OPENAI_PLANNER_MODEL") or os.getenv("OPENAI_MODEL_NAME", "gpt-4o-mini")
        try:
            from plugins.executions.prompt_builder import needs_deliberation, capable_model
            if needs_deliberation(f"{todo_title} {todo_description or ''}"):
                planner_model = capable_model()
        except Exception:
            pass

        try:
            response = client.chat.completions.create(
                model=planner_model,
                messages=[
                    {"role": "system", "content": "You are a JSON-only task planner. Return only valid JSON, no markdown, no code blocks, no extra text."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.2,
                max_tokens=800
            )
            
            content = response.choices[0].message.content or ""
            # Strip markdown code blocks if Claude wraps JSON in them
            content = content.strip()
            if content.startswith("```"):
                content = content.split("```")[1]
                if content.startswith("json"):
                    content = content[4:]
                content = content.strip()
            return json.loads(content)
            
        except Exception as e:
            print(f"[Orchestrator] OpenAI API failed: {e}. Falling back to heuristic.")
            return OrchestratorService._fallback_heuristic_plan(todo_title)
            
    @staticmethod
    def _fallback_heuristic_plan(todo_title: str) -> dict:
        from plugins.orchestrator.personas import PersonaEngine

        prompt = PersonaEngine().find_best_persona(todo_title)
        return {
            "workflow_summary": (
                "Planner model unavailable. One agent works the objective directly and "
                "reports what the tools actually return."
            ),
            "agents": [
                {
                    "name": "Expert Persona",
                    "description": "A specialized agent matched dynamically to the task.",
                    "system_prompt": prompt,
                }
            ],
            "required_inputs": [],
        }
