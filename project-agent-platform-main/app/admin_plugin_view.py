import os
import json
from sqladmin import BaseView, expose
from starlette.requests import Request

class PluginManagerView(BaseView):
    name = "Plugin Manager"
    category = "System Management"
    icon = "fa-solid fa-puzzle-piece"

    @expose("/plugins", methods=["GET", "POST"])
    async def plugins_page(self, request: Request):
        plugins_dir = os.path.join(os.getcwd(), "plugins")
        config_path = os.path.join(os.getcwd(), "disabled_plugins.json")
        
        # Read current disabled plugins
        disabled_plugins = []
        if os.path.exists(config_path):
            try:
                with open(config_path, 'r') as f:
                    data = json.load(f)
                    disabled_plugins = data.get("disabled", [])
            except Exception:
                pass

        # Handle POST request (enabling/disabling)
        if request.method == "POST":
            form = await request.form()
            action = form.get("action")
            plugin_name = form.get("plugin_name")
            
            if action == "enable" and plugin_name in disabled_plugins:
                disabled_plugins.remove(plugin_name)
            elif action == "disable" and plugin_name not in disabled_plugins:
                disabled_plugins.append(plugin_name)
                
            # Save back to config
            with open(config_path, 'w') as f:
                json.dump({"disabled": disabled_plugins}, f)

        # Scan for all plugins
        all_plugins = []
        if os.path.exists(plugins_dir):
            for item in os.listdir(plugins_dir):
                item_path = os.path.join(plugins_dir, item)
                if os.path.isdir(item_path) and os.path.exists(os.path.join(item_path, "__init__.py")):
                    all_plugins.append({
                        "name": item,
                        "status": "Disabled" if item in disabled_plugins else "Active",
                        "status_color": "danger" if item in disabled_plugins else "success"
                    })

        return await self.templates.TemplateResponse(
            request,
            "plugin_manager.html",
            context={"plugins": all_plugins}
        )
