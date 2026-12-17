import sys
import os
import asyncio

backend_dir = os.path.abspath(r"d:\PROJECT AGENT\backend")
sys.path.insert(0, backend_dir)

from app.database.database import SessionLocal
from plugins.executions.manager import ExecutionManager

async def run():
    db = SessionLocal()
    try:
        from plugins.executions.models import Execution
        exec_obj = db.query(Execution).order_by(Execution.created_at.desc()).first()

        if not exec_obj:
            print("No execution found to test.")
            return

        print(f"Testing execution ID: {exec_obj.id}")
        exec_obj.status = "PENDING"
        db.commit()

        engine = ExecutionManager(db)
        await engine.execute(exec_obj.id)

        db.refresh(exec_obj)
        print("\n--- STATUS ---")
        print(exec_obj.status)
        print("\n--- OUTPUT ---")
        print(exec_obj.output)

    finally:
        db.close()

if __name__ == "__main__":
    asyncio.run(run())
