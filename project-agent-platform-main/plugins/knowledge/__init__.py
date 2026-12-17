from fastapi import FastAPI
from plugins.knowledge.models import *

def init_plugin(app: FastAPI):
    from .routes import router
    app.include_router(router, prefix="/api/v1/knowledge", tags=["Knowledge Base"])
