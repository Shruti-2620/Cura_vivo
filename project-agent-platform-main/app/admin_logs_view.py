import os
from sqladmin import BaseView, expose
from starlette.requests import Request

class ServerLogsView(BaseView):
    name = "Server Logs"
    category = "System Management"
    icon = "fa-solid fa-terminal"

    @expose("/logs", methods=["GET"])
    async def logs_page(self, request: Request):
        log_file_path = os.path.join(os.getcwd(), "logs", "app_log.log")
        
        logs = []
        if os.path.exists(log_file_path):
            try:
                # Read last 1000 lines
                with open(log_file_path, "r", encoding="utf-8") as f:
                    # A quick way to get last N lines without reading the whole file in memory 
                    # if the file isn't massive. For simplicity, we'll read lines and slice.
                    all_lines = f.readlines()
                    logs = all_lines[-1000:]
            except Exception as e:
                logs = [f"Error reading log file: {str(e)}"]
        else:
            logs = ["Log file not found at logs/app_log.log"]

        return await self.templates.TemplateResponse(
            request,
            "server_logs.html",
            context={"logs": logs}
        )
