import sys
sys.path.append('d:\\PROJECT AGENT\\backend')
from app.database.database import SessionLocal
from plugins.todos.models import TODO
db = SessionLocal()
todo = db.query(TODO).order_by(TODO.id.desc()).first()
print(f'TODO ID: {todo.id}')
print(f'Plan Data: {type(todo.plan_data)} - {todo.plan_data}')
