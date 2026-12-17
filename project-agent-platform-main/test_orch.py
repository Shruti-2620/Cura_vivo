import sys
sys.path.append('d:\\PROJECT AGENT\\backend')
from plugins.orchestrator.service import OrchestratorService
import json
import asyncio

plan = OrchestratorService.generate_plan(1, 'send a mail about me to forunknowsacc@gmail.com', '')
print(json.dumps(plan, indent=2))
