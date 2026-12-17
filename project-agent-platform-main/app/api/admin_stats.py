from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database.database import get_db
from app.database.models import User
import os
import json

router = APIRouter(prefix="/admin-api", tags=["admin"])

@router.get("/stats")
def get_dashboard_stats(db: Session = Depends(get_db)):
    # 1. Total Users
    total_users = db.query(User).count()
    
    # 2. Plugins
    plugins_dir = os.path.join(os.getcwd(), "plugins")
    config_path = os.path.join(os.getcwd(), "disabled_plugins.json")
    
    disabled_plugins = []
    if os.path.exists(config_path):
        try:
            with open(config_path, 'r') as f:
                data = json.load(f)
                disabled_plugins = data.get("disabled", [])
        except Exception:
            pass

    total_plugins = 0
    active_plugins = 0
    if os.path.exists(plugins_dir):
        for item in os.listdir(plugins_dir):
            item_path = os.path.join(plugins_dir, item)
            if os.path.isdir(item_path) and os.path.exists(os.path.join(item_path, "__init__.py")):
                total_plugins += 1
                if item not in disabled_plugins:
                    active_plugins += 1

    return {
        "total_users": total_users,
        "total_plugins": total_plugins,
        "active_plugins": active_plugins
    }
