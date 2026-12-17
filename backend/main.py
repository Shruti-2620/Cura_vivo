"""CURA API. Run with: python main.py"""
import logging
import sys
from contextlib import asynccontextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pymongo.errors import PyMongoError

from app import config
from app.database import db, ensure_indexes
from app.plugin_loader import load_plugins

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(_: FastAPI):
    ensure_indexes()
    yield


app = FastAPI(title="CURA API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_methods=["*"], allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["Referrer-Policy"] = "same-origin"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, exc: RequestValidationError):
    first = exc.errors()[0]
    field = str(first["loc"][-1]).replace("_", " ")
    msg = first["msg"].removeprefix("Value error, ")
    return JSONResponse({"detail": f"{field.capitalize()}: {msg}"}, status_code=422)


@app.exception_handler(PyMongoError)
async def database_error(_: Request, exc: PyMongoError):
    logging.getLogger("cura").error("Database error: %s", exc)
    return JSONResponse({"detail": "The database is not reachable right now."}, status_code=503)


@app.get("/api/health")
def health():
    db.command("ping")
    return {"status": "ok"}


load_plugins(app)


class Frontend(StaticFiles):
    """Next.js asks for __next.a.b.txt, but an export built on Windows stores it as __next.a/b.txt."""

    def lookup_path(self, path: str):
        found = super().lookup_path(path)
        folder, _, name = path.replace("\\", "/").rpartition("/")
        if found[1] is None and name.startswith("__next.") and name.endswith(".txt"):
            parts = name.removesuffix(".txt").split(".")
            return super().lookup_path("/".join(filter(None, [folder, ".".join(parts[:2]), *parts[2:]])) + ".txt")
        return found


# The built React app is served from the same port, so a demo needs one process
FRONTEND = config.BASE.parent / "frontend" / "out"
if FRONTEND.is_dir():
    app.mount("/", Frontend(directory=FRONTEND, html=True), name="frontend")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=config.PORT)
