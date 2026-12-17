import os
import importlib
import logging
from fastapi import FastAPI

logger = logging.getLogger("app.plugin_loader")

import json

class PluginLoader:
    """
    Dynamically loads plugins from the 'plugins' directory.
    Each plugin should be a directory with an '__init__.py' file.
    The '__init__.py' should contain an 'init_plugin(app: FastAPI)' function.
    """
    
    @staticmethod
    def get_disabled_plugins():
        config_path = os.path.join(os.getcwd(), "disabled_plugins.json")
        if os.path.exists(config_path):
            try:
                with open(config_path, 'r') as f:
                    data = json.load(f)
                    return data.get("disabled", [])
            except Exception as e:
                logger.error(f"Error reading disabled_plugins.json: {e}")
        return []

    @staticmethod
    def load_plugins(app: FastAPI):
        plugins_dir = os.path.join(os.getcwd(), "plugins")
        
        if not os.path.exists(plugins_dir):
            logger.warning(f"Plugins directory not found at {plugins_dir}")
            return

        logger.info("🔌 Loading plugins...")
        disabled_plugins = PluginLoader.get_disabled_plugins()
        
        # Scan the plugins directory in alphabetical order
        for item in sorted(os.listdir(plugins_dir)):
            item_path = os.path.join(plugins_dir, item)
            
            if item in disabled_plugins:
                logger.info(f"⏭️  Skipping disabled plugin '{item}'")
                continue
                
            # Check if it's a directory and has an __init__.py
            if os.path.isdir(item_path) and os.path.exists(os.path.join(item_path, "__init__.py")):
                try:
                    # Import the plugin module
                    module_name = f"plugins.{item}"
                    module = importlib.import_module(module_name)
                    
                    # Call init_plugin if it exists
                    if hasattr(module, "init_plugin"):
                        module.init_plugin(app)
                        logger.info(f"✅ Plugin '{item}' loaded successfully")
                    else:
                        logger.warning(f"⚠️ Plugin '{item}' missing 'init_plugin' function")
                        
                except Exception as e:
                    logger.error(f"❌ Failed to load plugin '{item}': {e}")
                    
        logger.info("🔌 Plugin loading complete.")
