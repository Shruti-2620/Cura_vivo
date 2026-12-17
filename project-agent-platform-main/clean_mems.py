import sys
sys.path.append('d:\\PROJECT AGENT\\backend')
from app.database.database import SessionLocal
from plugins.memory.models import AgentMemory

db = SessionLocal()
memories = db.query(AgentMemory).all()

seen_content = set()
for m in memories:
    if m.content in seen_content:
        print(f"Deleting duplicate: {m.id}")
        db.delete(m)
    else:
        seen_content.add(m.content)

db.commit()
print("Duplicates cleaned up.")
