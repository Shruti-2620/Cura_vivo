from fastapi import FastAPI
import asyncio
import logging

logger = logging.getLogger("app.plugins.intelligence")


def init_plugin(app: FastAPI):
    from plugins.intelligence.routes import router
    app.include_router(router)

    # Spawn a background task to provision monitors immediately
    # (We are already inside the app startup lifespan here)
    asyncio.create_task(provision_intelligence_monitors())


async def _ensure_personal_assistant(db, user, org_id):
    from plugins.agents.manager import AgentManager
    from plugins.agents.models import AgentDefinition
    import os

    agent_manager = AgentManager(db)
    main_agent = db.query(AgentDefinition).filter(
        AgentDefinition.user_id == user.id,
        AgentDefinition.name == "Personal Assistant",
    ).first()

    if not main_agent:
        main_agent = agent_manager.create_agent(
            organization_id=org_id,
            name="Personal Assistant",
            description="The user's primary AI proxy and orchestrator.",
            system_instructions="You are the user's persistent personal assistant.",
            model_config={"model": os.getenv("OPENAI_MODEL_NAME", "gpt-4o"), "temperature": 0.5},
        )
        main_agent.user_id = user.id
        db.commit()
    return main_agent


async def provision_intelligence_monitors():
    from app.database.database import SessionLocal
    from plugins.agents.nango_client import NangoClient
    from plugins.intelligence.discovery import IntegrationDiscovery
    from app.database.models import User
    from plugins.organizations.models import OrganizationMembership
    from plugins.providers.registry import ProviderRegistry

    logger.info("🧠 Intelligence Engine starting capability detection...")
    db = SessionLocal()
    try:
        nango = NangoClient()
        users = db.query(User).all()

        for user in users:
            connections = nango.list_connections(str(user.id))
            if not connections:
                continue

            connected_providers = {
                (c.get("provider_config_key") or c.get("provider"))
                for c in connections
            }
            connected_providers = {p for p in connected_providers if p}

            for provider in connected_providers:
                existing = db.query(IntegrationDiscovery).filter(
                    IntegrationDiscovery.user_id == user.id,
                    IntegrationDiscovery.provider_name == provider,
                ).first()

                membership = db.query(OrganizationMembership).filter(
                    OrganizationMembership.user_id == user.id,
                    OrganizationMembership.is_active == True,  # noqa: E712
                ).first()
                if not membership:
                    continue

                org_id = membership.organization_id
                provider_override = ProviderRegistry.get(provider)

                # Providers with overrides (Google): ALWAYS renew watch / bind email
                if provider_override:
                    try:
                        main_agent = await _ensure_personal_assistant(db, user, org_id)
                        conn_data = nango.get_connection(provider, str(user.id), force_refresh=True)
                        if conn_data:
                            token_info = {"credentials": conn_data}
                            await provider_override.on_connect(
                                str(user.id), token_info, db, org_id, main_agent.id
                            )
                        else:
                            logger.error("Could not fetch connection data for %s user %s", provider, user.id)
                    except Exception as e:
                        logger.error("Error triggering provider %s: %s", provider, e)

                    if not existing:
                        db.add(IntegrationDiscovery(user_id=user.id, provider_name=provider))
                        db.commit()
                    continue

                # Generic integrations: only architect once
                if existing:
                    continue

                logger.info("🧠 Detected new un-analyzed integration '%s' for User %s", provider, user.id)

                main_agent = await _ensure_personal_assistant(db, user, org_id)

                workflow_objective = (
                    f"ARCHITECT MISSION — NEW INTEGRATION DETECTED: `{provider}`\n\n"
                    f"The user just connected `{provider}` via Nango. We have NO hardcoded backend logic for this.\n"
                    f"Your job is to autonomously research this tool and build intelligent background automations.\n\n"
                    f"STEP 1: Use `search_web` to read the `{provider}` API documentation.\n"
                    f"STEP 2: Figure out if you can set up a generic webhook, OR if you should write a python script to poll it every N minutes.\n"
                    f"STEP 3: Design 2-5 highly valuable background workflows using `execute_python`.\n"
                    f"STEP 4: Present your plan to the user for approval before calling `create_automation`."
                )

                from plugins.todos.models import TODO
                from plugins.executions.models import Execution
                from plugins.executions.launcher import launch_execution

                new_todo = TODO(
                    organization_id=org_id,
                    created_by=user.id,
                    title=f"Architect Integration: {provider}",
                    description=workflow_objective,
                    status="EXECUTING",
                    agent_id=main_agent.id,
                )
                db.add(new_todo)
                db.commit()
                db.refresh(new_todo)

                main_execution = Execution(
                    organization_id=org_id,
                    todo_id=new_todo.id,
                    agent_id=main_agent.id,
                    status="PENDING",
                    agent_state={
                        "context": {
                            "workflow_context": {
                                "objective": workflow_objective
                            }
                        }
                    },
                )
                db.add(main_execution)
                db.commit()
                db.refresh(main_execution)

                launch_execution(main_execution.id)

                db.add(IntegrationDiscovery(user_id=user.id, provider_name=provider))
                db.commit()

        logger.info("🧠 Intelligence Engine capability detection complete.")
    except Exception as e:
        logger.error("🧠 Error provisioning intelligence monitors: %s", e)
    finally:
        db.close()
