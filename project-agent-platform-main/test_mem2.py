import sys
sys.path.append('d:\\PROJECT AGENT\\backend')
from app.database.database import SessionLocal
from plugins.memory.models import AgentMemory
db = SessionLocal()
memories = db.query(AgentMemory).all()
for m in memories:
    print(f"Memory: {m.content}")
