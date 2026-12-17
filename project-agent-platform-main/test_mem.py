import sys
sys.path.append('d:\\PROJECT AGENT\\backend')
from app.database.database import SessionLocal
from plugins.memory.models import AgentMemory

db = SessionLocal()
mems = db.query(AgentMemory).all()
print(f'Found {len(mems)} memories')
for m in mems:
    print(f'ID: {m.id}, User: {m.user_id}, Content: {m.content}')
