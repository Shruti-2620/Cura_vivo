import sys
sys.path.append('d:\\PROJECT AGENT\\backend')
from app.database.database import SessionLocal
from plugins.todos.models import TODO
from plugins.executions.models import Execution

db = SessionLocal()
print(f"Deleting {db.query(Execution).count()} executions...")
db.query(Execution).delete()
print(f"Deleting {db.query(TODO).count()} todos...")
db.query(TODO).delete()
db.commit()
print('All chats deleted.')
