from fastapi import FastAPI
from plugins.chat.routes import router

def init_plugin(app: FastAPI):
    app.include_router(router)
