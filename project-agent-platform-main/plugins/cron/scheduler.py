import asyncio
from datetime import datetime, timezone
# pyrefly: ignore [missing-import]
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from app.database.database import SessionLocal
from plugins.cron.models import CronJob
from plugins.cron.timezone_utils import compute_next_run
from plugins.todos.models import TODO
from plugins.executions.models import Execution
from plugins.agents.manager import AgentManager
from plugins.executions.launcher import launch_execution

scheduler = AsyncIOScheduler()


async def check_and_trigger_jobs():
    """Runs every minute to check for pending cron jobs and executes them autonomously"""
    db = SessionLocal()
    try:
        now = datetime.now(timezone.utc)

        due_jobs = db.query(CronJob).filter(
            CronJob.is_active == True,
            CronJob.next_run <= now
        ).all()

        for job in due_jobs:
            print(f"[CRON] Triggering Job ID {job.id}: {job.title}")

            new_todo = TODO(
                organization_id=job.organization_id,
                created_by=job.created_by,
                title=job.title,
                description=job.description,
                status="EXECUTING",
                plan_data={"source": "cron", "user_timezone": job.user_timezone}
            )
            db.add(new_todo)
            db.commit()
            db.refresh(new_todo)

            import os
            agent_manager = AgentManager(db)

            from plugins.agents.models import AgentDefinition
            main_agent = db.query(AgentDefinition).filter(
                AgentDefinition.user_id == job.created_by,
                AgentDefinition.name == "Personal Assistant"
            ).first()

            if not main_agent:
                main_agent = agent_manager.create_agent(
                    organization_id=job.organization_id,
                    name="Personal Assistant",
                    description="The user's primary AI proxy and orchestrator.",
                    system_instructions="You are the user's persistent personal assistant.",
                    model_config={"model": os.getenv("OPENAI_MODEL_NAME", "gpt-4o"), "temperature": 0.5}
                )
                main_agent.user_id = job.created_by
                db.commit()

            new_todo.agent_id = main_agent.id
            db.commit()

            workflow_objective = (
                f"[AUTONOMOUS CRON EXECUTION]\nObjective: {job.title}\n"
                f"Description: {job.description or ''}\n\n"
                "INSTRUCTION: You have been woken up by the Cron Engine. "
                "Check for NEW/UNREAD data if this is a polling task, perform the necessary "
                "actions autonomously, and use the 'complete' tool when finished."
            )

            agent_state_dict = {
                "context": {
                    "workflow_context": {
                        "objective": workflow_objective
                    }
                }
            }

            main_execution = Execution(
                organization_id=job.organization_id,
                todo_id=new_todo.id,
                agent_id=main_agent.id,
                status="PENDING",
                parent_execution_id=None,
                agent_state=agent_state_dict
            )
            db.add(main_execution)
            db.commit()

            launch_execution(main_execution.id)

            # Advance schedule in the user's local timezone, store UTC
            job.last_run = now
            job.next_run = compute_next_run(job.cron_expression, job.user_timezone, after=now)
            db.commit()

    except Exception as e:
        print(f"[CRON] Error in check_and_trigger_jobs: {e}")
    finally:
        db.close()


def start_scheduler():
    scheduler.add_job(check_and_trigger_jobs, 'interval', minutes=1)
    scheduler.start()
    print("[CRON] Background scheduler started.")
