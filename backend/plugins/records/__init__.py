from fastapi import FastAPI


def init_plugin(app: FastAPI):
    from plugins.records.routes import router
    app.include_router(router)
