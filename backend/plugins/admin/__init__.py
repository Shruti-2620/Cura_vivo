from fastapi import FastAPI


def init_plugin(app: FastAPI):
    from plugins.admin.routes import router
    app.include_router(router)
