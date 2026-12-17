from fastapi import FastAPI
from plugins.agents.models import *
from plugins.agents.tool_models import *
from plugins.agents.routes import router

def init_plugin(app: FastAPI):
    app.include_router(router, prefix="/api/v1")
