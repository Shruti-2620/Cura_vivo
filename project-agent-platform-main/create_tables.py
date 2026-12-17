import sys
sys.path.append('d:\\PROJECT AGENT\\backend')
from app.database.database import Base, engine
import app.database.models
import plugins.memory.models
import plugins.skills.models

print('Creating missing tables...')
Base.metadata.create_all(bind=engine)
print('Done.')
