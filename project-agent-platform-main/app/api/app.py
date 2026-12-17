from fastapi import FastAPI, Request, Response
from contextlib import asynccontextmanager
from fastapi.responses import JSONResponse, HTMLResponse
from fastapi.security import OAuth2PasswordBearer
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
load_dotenv()
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from typing import List
import asyncio
import os
import logging
# from app.database.models import Timetable
from app.database.database import Base, engine, SessionLocal, get_db
from sqlalchemy.orm import Session
from fastapi import Depends, HTTPException
from app.api.auth.auth import auth_router, get_current_user
from app.api.auth.email_auth import email_auth_router
from app.api.auth.otp_actions import router as otp_actions_router
from app.api.users import users_router
from app.api.admin_stats import router as admin_stats_router
from app.api.auth.google_oauth import google_oauth_router
from app.api.fcm.fcm_api import router as fcm_router
# Import all models to ensure they are registered with Base.metadata
from app.database import *
from app.database.models import User
from plugins.cron.models import CronJob
import httpx

client = httpx.AsyncClient(timeout=60)
# ---------------------------------------------
# LOGGING SETUP
# ---------------------------------------------
import logging.handlers

# 1. Setup Formatter
formatter = logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")

# 2. Setup Handlers
stream_handler = logging.StreamHandler()
stream_handler.setFormatter(formatter)

LOG_DIR = "logs"
os.makedirs(LOG_DIR, exist_ok=True)

# Support Blue-Green deployment Slots (e.g. app_blue.log)
# Fallback to app_log.log for local/standalone execution
slot = os.getenv("APP_SLOT")
log_filename = f"app_{slot}.log" if slot else "app_log.log"
LOG_FILE = os.path.join(LOG_DIR, log_filename)

# On Windows, multi-process access to the same file via RotatingFileHandler 
# can cause "WinError 32". Using a single handler instance here.
file_handler = logging.handlers.RotatingFileHandler(
    LOG_FILE, maxBytes=10*1024*1024, backupCount=5, encoding='utf-8', delay=True
)
file_handler.setFormatter(formatter)

# 3. Configure Root Logger (Centralized control)
root_logger = logging.getLogger()
root_logger.setLevel(logging.INFO)
# Clear existing handlers to avoid duplicates during reloads
root_logger.handlers = []
root_logger.addHandler(stream_handler)
root_logger.addHandler(file_handler)

# 4. Configure Application Logger
logger = logging.getLogger("app")
logger.setLevel(logging.INFO)
logger.propagate = True # Let it bubble up to root handlers

# 5. Connect Uvicorn loggers to root handlers implicitly
# By setting propagate=True and removing their specific handlers, 
# they will use the root's handlers defined above.
for logger_name in ["uvicorn", "uvicorn.access", "uvicorn.error"]:
    ulogger = logging.getLogger(logger_name)
    ulogger.handlers = []
    ulogger.propagate = True

# ---------------------------------------------
# ENV + DB INIT
# ---------------------------------------------

# NOTE: create_all is called here for core tables.
try:
    Base.metadata.create_all(bind=engine)
except Exception as e:
    # When multiple Uvicorn workers start simultaneously with SQLite, they race to create tables.
    # This catches the 'table already exists' OperationalError and allows workers to start.
    if "already exists" not in str(e).lower():
        print(f"Warning during DB init: {e}")

# ✅ Security Headers Middleware
from app.auth.security import add_security_headers

# OAuth2 Scheme (for docs)
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login")

TARGET_TIMES: List[str] = ["22:30", "07:15"]
_sent_cache = set()

# ---------------------------------------------
# UTILITY FUNCTIONS
# ---------------------------------------------

# ---------------------------------------------
# LIFESPAN (STARTUP / SHUTDOWN)
# ---------------------------------------------
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan event handler for startup and shutdown"""
    
    # --- STARTUP ---
    logger.info("🚀 APP BACKEND - STARTING UP")
    
    # Log registered core routes
    logger.info("📋 REGISTERED CORE ROUTES: /auth/*, /fcm/*")
    
    services_status = []
    
    # 1. Database Status
    try:
        from sqlalchemy import text
        db = SessionLocal()
        db.execute(text("SELECT 1"))
        db.close()
        logger.info("✅ Database: Connected successfully")
        services_status.append(("Database", "✅ Connected"))
    except Exception as e:
        logger.error(f"❌ Database: Connection failed - {str(e)}")
        services_status.append(("Database", f"❌ Failed: {str(e)}"))

    
    # 3. API Routes Status (Core Only)
    registered_routes = [
        ("Auth API", auth_router),
        ("Google OAuth API", google_oauth_router),
    ]
    
    for route_name, router in registered_routes:
        route_count = len(router.routes)
        logger.info(f"✅ {route_name}: {route_count} endpoints registered")
        services_status.append((route_name, f"✅ {route_count} endpoints"))
    
    # 4. Scheduler & execution workers (shared queue so many users can run at once)
    try:
        from plugins.agents.worker import sync_nango_providers
        asyncio.create_task(sync_nango_providers())
        logger.info("🟢 Workers: Nango Sync Worker started")
        services_status.append(("Background Workers", "🟢 Active"))
    except Exception as e:
        logger.error(f"❌ Workers: Failed to create sync task - {str(e)}")
        services_status.append(("Background Workers", f"❌ Failed: {str(e)}"))

    try:
        import os
        start_workers = os.getenv("AGENT_START_WORKERS", "true").lower() in ("1", "true", "yes")
        if start_workers:
            from plugins.executions.worker import start_worker_pool
            n = start_worker_pool()
            if n:
                logger.info("🟢 Execution workers: %s concurrent slots", n)
                services_status.append(("Execution workers", f"🟢 {n} slots"))
            else:
                logger.warning("⚠️ Execution workers: Redis unavailable, jobs use fallback pool")
                services_status.append(("Execution workers", "⚠️ Redis down — fallback pool"))
        else:
            logger.info("Execution workers not started in API (AGENT_START_WORKERS=false)")
            services_status.append(("Execution workers", "⏸️ External"))
    except Exception as e:
        logger.error(f"❌ Execution workers failed to start - {str(e)}")
        services_status.append(("Execution workers", f"❌ Failed: {str(e)}"))
    
    # 5. Load Plugins
    try:
        from app.plugin_loader import PluginLoader
        PluginLoader.load_plugins(app)
        services_status.append(("Plugin System", "✅ Active"))
    except Exception as e:
        logger.error(f"❌ Plugin System: Initialization failed - {str(e)}")
        services_status.append(("Plugin System", f"❌ Failed: {str(e)}"))

    async def _probe(label: str, fn, timeout: float = 4.0):
        """Optional dependency checks must not hang lifespan / leave the API dead."""
        try:
            await asyncio.wait_for(asyncio.to_thread(fn), timeout=timeout)
            return True, None
        except asyncio.TimeoutError:
            logger.error(f"❌ {label}: timed out after {timeout}s")
            services_status.append((label, f"❌ Timed out ({timeout}s)"))
            return False, "timeout"
        except Exception as e:
            logger.error(f"❌ {label}: Connection failed - {str(e)}")
            services_status.append((label, f"❌ Failed: {str(e)}"))
            return False, str(e)

    # 6. Milvus Vector DB Status
    try:
        import os
        milvus_uri = os.getenv("MILVUS_URI")
        if milvus_uri:
            def _milvus():
                from pymilvus import MilvusClient
                client = MilvusClient(uri=milvus_uri, timeout=3)
                client.close()

            ok, _ = await _probe("Milvus Vector DB", _milvus, timeout=5.0)
            if ok:
                logger.info("✅ Milvus Vector DB: Connected to standalone server")
                services_status.append(("Milvus Vector DB", "✅ Connected (Standalone)"))
        else:
            logger.info("⚠️  Milvus Vector DB: Using local file database (milvus-lite)")
            services_status.append(("Milvus Vector DB", "⚠️  Local File Database"))
    except Exception as e:
        logger.error(f"❌ Milvus Vector DB: Connection failed - {str(e)}")
        services_status.append(("Milvus Vector DB", f"❌ Failed: {str(e)}"))

    # 7. Docker Daemon Status
    try:
        import os

        def _docker():
            import docker
            docker_client = docker.from_env(timeout=3)
            docker_client.ping()

        ok, _ = await _probe("Docker Engine", _docker, timeout=5.0)
        if ok:
            docker_host = os.getenv("DOCKER_HOST", "local socket")
            logger.info(f"✅ Docker Daemon: Connected successfully ({docker_host})")
            services_status.append(("Docker Engine", f"✅ Connected ({docker_host})"))
    except Exception as e:
        logger.error(f"❌ Docker Daemon: Connection failed - {str(e)}")
        services_status.append(("Docker Engine", f"❌ Failed: {str(e)}"))

    # 8. AI Engine Status
    try:
        from openai import AsyncOpenAI
        import os
        
        api_key = os.getenv("OPENAI_API_KEY")
        base_url = os.getenv("OPENAI_BASE_URL")
        model_name = os.getenv("OPENAI_MODEL_NAME", "claude-3-5-sonnet-20240620")
        
        if not api_key or api_key == "your_virtual_key_here":
            logger.warning("⚠️  AI Engine: OPENAI_API_KEY is not configured")
            services_status.append(("AI Engine", "⚠️  Missing API Key"))
        else:
            ai_client = AsyncOpenAI(api_key=api_key, base_url=base_url, timeout=3.0)
            try:
                await asyncio.wait_for(ai_client.models.list(), timeout=5.0)
                provider_str = "LiteLLM Gateway" if base_url else "OpenAI Native"
                logger.info(f"✅ AI Engine: Connected to {provider_str} [Model: {model_name}]")
                services_status.append(("AI Engine", f"✅ Connected ({provider_str})"))
            except asyncio.TimeoutError:
                logger.error("❌ AI Engine: models.list timed out after 5s — continuing startup")
                services_status.append(("AI Engine", "❌ Timed out (5s)"))
            except Exception as e:
                logger.error(f"❌ AI Engine: Connection failed - {str(e)}")
                services_status.append(("AI Engine", f"❌ Failed: {str(e)}"))
    except Exception as e:
        logger.error(f"❌ AI Engine: Connection failed - {str(e)}")
        services_status.append(("AI Engine", f"❌ Failed: {str(e)}"))
    logger.info("📊 SERVICES STATUS SUMMARY")
    
    for service_name, status in services_status:
        # Handle separator lines
        if "===" in service_name:
            logger.info(f"{service_name:.<45} {status}")
            continue
        logger.info(f"{service_name:.<45} {status}")
    
    all_critical_ok = all(
        "✅" in status for name, status in services_status 
        if name in ["Database", "Auth API"]
    )
    
    if all_critical_ok:
        logger.info("🎉 STARTUP COMPLETE - All critical services operational!")
    else:
        logger.warning("⚠️  STARTUP COMPLETE - Some services have issues (check above)")
    logger.info(f"🌐 API Documentation: http://localhost:8000/docs")
    logger.info(f"🔍 Health Check: http://localhost:8000/fcm/health")

    yield # --- Server Running ---

    # --- SHUTDOWN ---
    logger.info("🔻 FastAPI server shutting down...")
    try:
        from plugins.executions.worker import stop_worker_pool
        stop_worker_pool()
    except Exception:
        pass


app = FastAPI(title="App API", version="1.0.0", lifespan=lifespan)

# Register routers
app.include_router(auth_router)
app.include_router(email_auth_router)
app.include_router(otp_actions_router)
app.include_router(google_oauth_router)
app.include_router(fcm_router)
app.include_router(users_router)
app.include_router(admin_stats_router)

from plugins.agents.integrations_router import router as integrations_router
app.include_router(integrations_router)

# Load all feature modules as plugins (Black Box model)
# Note: PluginLoader is now called inside lifespan for better tracking, 
# but keeping a secondary call here is fine if not using lifespan-only loading.
# Actually, let's keep it consistent.

# ✅ Setup Admin Panel
from sqladmin import Admin
from app.admin_views import admin_views
from app.admin_plugin_view import PluginManagerView
from app.admin_logs_view import ServerLogsView
from app.admin_auth import authentication_backend
from starlette.middleware.sessions import SessionMiddleware
from app.auth.authentication import SECRET_KEY

# sqladmin with authentication requires SessionMiddleware, but Admin adds it automatically 
# if authentication_backend is provided. We also configure templates_dir for custom views.
import os
templates_dir = os.path.join(os.path.dirname(__file__), "..", "..", "templates")
admin = Admin(app, engine, authentication_backend=authentication_backend, templates_dir=templates_dir)

# Register database models
for view in admin_views:
    admin.add_view(view)

# Register custom Plugin Manager view
admin.add_view(PluginManagerView)

# Register custom Server Logs view
admin.add_view(ServerLogsView)

# ✅ CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # Allow all origins for general use
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

app.middleware("http")(add_security_headers)

# ---------------------------------------------
# ROUTES
# ---------------------------------------------
@app.get("/")
async def home():
    logger.info("GET / called — API initialised")
    return JSONResponse({"status": "success", "message": "API successfully initialised"})


@app.get("/documentation", response_class=HTMLResponse)
async def documentation():
    """
    Serve the API documentation page.
    Beautiful HTML documentation with:
    - System architecture diagrams
    - All API endpoints
    - Authentication flows
    - Encryption details
    - Database schema
    """
    import os
    template_path = os.path.join(
        os.path.dirname(__file__), 
        "..", 
        "templates", 
        "documentation.html"
    )
    
    try:
        with open(template_path, "r", encoding="utf-8") as f:
            html_content = f.read()
        return HTMLResponse(content=html_content)
    except FileNotFoundError:
        return HTMLResponse(
            content="<h1>Documentation not found</h1><p>Please ensure documentation.html exists in templates/</p>",
            status_code=404
        )




