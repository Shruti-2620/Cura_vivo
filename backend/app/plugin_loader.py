"""Loads every package in plugins/ that exposes init_plugin(app) (same pattern as the original platform)."""
import importlib
import logging

from fastapi import FastAPI

from app.config import BASE

logger = logging.getLogger("cura.plugins")


def load_plugins(app: FastAPI) -> None:
    for item in sorted((BASE / "plugins").iterdir()):
        if (item / "__init__.py").exists():
            # A broken plugin must stop startup: silently missing access rules are worse than a crash
            module = importlib.import_module(f"plugins.{item.name}")
            if hasattr(module, "init_plugin"):
                module.init_plugin(app)
                logger.info("Plugin '%s' loaded", item.name)
