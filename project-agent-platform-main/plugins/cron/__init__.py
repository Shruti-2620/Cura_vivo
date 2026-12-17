from fastapi import FastAPI

def init_plugin(app: FastAPI):
    from plugins.cron.routes import router
    app.include_router(router)
    
    from plugins.cron.scheduler import start_scheduler
    start_scheduler()
