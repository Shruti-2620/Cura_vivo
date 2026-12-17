from fastapi import FastAPI
from plugins.organizations.models import *
from plugins.organizations.routes import router

def init_plugin(app: FastAPI):
    app.include_router(router, prefix="/api/v1")
