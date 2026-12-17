import sys
sys.path.append('d:\\PROJECT AGENT\\backend')
from app.database.database import SessionLocal
from plugins.cron.models import CronJob

db = SessionLocal()
count = db.query(CronJob).count()
print(f"Found {count} cron jobs. Deleting...")
db.query(CronJob).delete()
db.commit()
print("All cron jobs deleted.")
