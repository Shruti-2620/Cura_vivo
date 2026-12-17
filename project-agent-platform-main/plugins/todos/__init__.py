from fastapi import FastAPI
from plugins.todos.models import *
from plugins.todos.routes import router

def init_plugin(app: FastAPI):
    app.include_router(router, prefix="/api/v1")
